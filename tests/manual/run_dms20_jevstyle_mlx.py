#!/usr/bin/env python3
"""Run the approved Jev-Style MLX rows on the frozen DMS-20 transfer corpus."""

from __future__ import annotations

import argparse
import gc
import hashlib
import importlib.metadata
import importlib.util
import json
import math
import os
import platform
import resource
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from run_dms20_transfer import _normalized_text, ordered_inputs


ROOT = Path(__file__).resolve().parents[2]
EVALUATION = ROOT / "specs/decision-model-support/evaluation"
MATRIX_PATH = EVALUATION / "dms20-jevstyle-mlx-matrix.json"
APPROVAL_PATH = EVALUATION / "dms20-jevstyle-mlx-approval.json"
CORPUS_PATH = EVALUATION / "dms14-corpus-manifest.json"
INPUTS_PATH = Path("/private/tmp/dms20-corpus/normalized-inputs.jsonl")
LABELS_PATH = Path("/private/tmp/dms20-corpus/gold-labels.jsonl")
MATERIAL_ROOT = Path("/private/tmp/dms20-jevstyle-mlx-cache")
OUTPUT_ROOT = EVALUATION / "dms20-jevstyle-mlx-run-2026-10-24"
_CANDIDATES = {
    "jev-style-2b-v3-mlx-bf16",
    "jev-style-2b-v3-mlx-8bit",
    "jev-style-08b-v3-mlx-8bit",
}


class JevStyleRunError(RuntimeError):
    """Raised when the frozen Jev-Style evaluation contract differs."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def _verify_matrix() -> dict[str, Any]:
    matrix = json.loads(MATRIX_PATH.read_text(encoding="utf-8"))
    corpus = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
    approval = json.loads(APPROVAL_PATH.read_text(encoding="utf-8"))
    rows = matrix["rows"]
    dispositions = {row["id"]: row["disposition"] for row in rows}
    runnable = [row["id"] for row in rows if row["disposition"] == "selected"]
    if set(dispositions) != _CANDIDATES or any(
        disposition != "selected" for disposition in dispositions.values()
    ):
        raise JevStyleRunError("matrix must select the exact three Jev-Style rows")
    if (
        _sha256(CORPUS_PATH) != matrix["corpus_manifest_sha256"]
        or matrix["normalized_input_sha256"] != corpus["normalized_input_sha256"]
        or matrix["gold_label_sha256"] != corpus["gold_label_sha256"]
    ):
        raise JevStyleRunError("corpus manifest or content digest differs")
    for item in matrix["input_files"].values():
        path = Path(item["path"])
        if not path.is_file() or _sha256(path) != item["sha256"]:
            raise JevStyleRunError("approved DMS-20 corpus input is absent or differs")
    for item in matrix["harness_files"]:
        path = ROOT / item["path"]
        if not path.is_file() or _sha256(path) != item["sha256"]:
            raise JevStyleRunError("evaluation harness digest differs")
    if (
        approval.get("approved") is not True
        or approval.get("matrix_sha256") != _sha256(MATRIX_PATH)
        or approval.get("corpus_manifest_sha256") != _sha256(CORPUS_PATH)
        or approval.get("approval_scope") != matrix["approval_scope"]
        or approval.get("dispositions") != dispositions
        or approval.get("runnable_cohort") != runnable
    ):
        raise JevStyleRunError("approval receipt does not bind the complete matrix")
    return matrix


def _check_runtime(row: dict[str, Any]) -> None:
    runtime = row["runtime"]
    lock = ROOT / runtime["lock_path"]
    if _sha256(lock) != runtime["lock_sha256"]:
        raise JevStyleRunError("runtime lock digest differs")
    if sys.version.split()[0] != runtime["python_version"]:
        raise JevStyleRunError("Python version differs from the frozen runtime")
    for package, version in runtime["packages"].items():
        if importlib.metadata.version(package) != version:
            raise JevStyleRunError(f"runtime package differs: {package}")
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        raise JevStyleRunError("MLX evaluation requires Apple silicon macOS")
    import mlx.core as mx

    if mx.default_device().type != mx.DeviceType.gpu:
        raise JevStyleRunError("MLX GPU device is unavailable")


def _check_resources(row: dict[str, Any], *, before_stage: bool) -> dict[str, int]:
    floors = row["resource_floor"]
    pressure = subprocess.run(
        ["memory_pressure"], capture_output=True, check=True, text=True, timeout=5
    ).stdout
    marker = "System-wide memory free percentage:"
    line = next(
        (value for value in pressure.splitlines() if value.startswith(marker)), None
    )
    if line is None:
        raise JevStyleRunError("could not read current macOS memory pressure")
    percent = int(line.removeprefix(marker).strip().rstrip("%"))
    physical = int(os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE"))
    free_memory = physical * percent // 100
    disk_path = MATERIAL_ROOT if MATERIAL_ROOT.exists() else MATERIAL_ROOT.parent
    free_disk = shutil.disk_usage(disk_path).free
    disk_floor = floors[
        "minimum_free_disk_before_stage_bytes"
        if before_stage
        else "minimum_free_disk_after_stage_bytes"
    ]
    if free_memory < floors["minimum_free_memory_bytes"] or free_disk < disk_floor:
        raise JevStyleRunError(
            "current free memory or disk is below the frozen row floor"
        )
    return {"free_memory_bytes_estimate": free_memory, "free_disk_bytes": free_disk}


def _snapshot(repository: str, revision: str) -> Path:
    return (
        MATERIAL_ROOT
        / f"models--{repository.replace('/', '--')}"
        / "snapshots"
        / revision
    )


def _row_artifacts(row: dict[str, Any], matrix: dict[str, Any]) -> list[dict[str, Any]]:
    artifact_set = matrix["artifact_sets"][row["model"]["id"]]
    if artifact_set["revision"] != row["model"]["revision"]:
        raise JevStyleRunError("artifact set revision differs from the model row")
    by_path = {artifact["path"]: artifact for artifact in artifact_set["files"]}
    paths = row["artifact_paths"]
    if len(paths) != len(set(paths)) or any(path not in by_path for path in paths):
        raise JevStyleRunError("row artifact paths are malformed")
    return [by_path[path] for path in paths]


def _stage(row: dict[str, Any], matrix: dict[str, Any]) -> tuple[Path, dict[str, Any]]:
    from huggingface_hub import snapshot_download

    before = _check_resources(row, before_stage=True)
    repo, revision = row["model"]["id"], row["model"]["revision"]
    artifacts = _row_artifacts(row, matrix)
    snapshot_download(
        repo,
        revision=revision,
        cache_dir=str(MATERIAL_ROOT),
        allow_patterns=[artifact["path"] for artifact in artifacts],
    )
    model_dir = _snapshot(repo, revision)
    for artifact in artifacts:
        path = model_dir / artifact["path"]
        if (
            not path.is_file()
            or path.stat().st_size != artifact["size_bytes"]
            or _sha256(path) != artifact["sha256"]
        ):
            raise JevStyleRunError(f"pinned artifact differs: {artifact['path']}")
    after = _check_resources(row, before_stage=False)
    receipt = {
        "candidate_id": row["id"],
        "repository": repo,
        "revision": revision,
        "verified_artifacts": artifacts,
        "resource_preflight": {"before_stage": before, "after_stage": after},
    }
    output = OUTPUT_ROOT / row["id"]
    output.mkdir(parents=True, exist_ok=True)
    (output / "stage-receipt.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return model_dir, receipt["resource_preflight"]


def _load_model(row: dict[str, Any], model_dir: Path) -> tuple[Any, Any, Any]:
    module_path = model_dir / "jev_style_decision_mlx.py"
    spec = importlib.util.spec_from_file_location(f"_jev_{row['id']}", module_path)
    if spec is None or spec.loader is None:
        raise JevStyleRunError("pinned Jev-Style MLX runtime is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    model = module.JevStyleDecisionMLX(
        model_dir,
        precision=row["precision"],
        verify=True,
        compute_dtype="release",
    )
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(
        str(model_dir / row["precision"] / "tokenizer.json")
    )
    return model, tokenizer, module


def _option_map(item: dict[str, Any]) -> dict[str, str]:
    return {option["id"]: option["label"] for option in item["question"]["options"]}


def _state_text(item: dict[str, Any]) -> str:
    return json.dumps(item["state"], ensure_ascii=False, sort_keys=True)


def _prepare_inputs(
    input_rows: list[dict[str, Any]],
    tokenizer: Any,
    module: Any,
    model: Any,
    matrix: dict[str, Any],
) -> tuple[dict[tuple[str, str], str], int, int]:
    statuses: dict[tuple[str, str], str] = {}
    max_content_tokens = 0
    max_prompt_tokens = 0
    content_limit = matrix["protocol"]["normalized_content_token_limit"]
    prompt_limit = matrix["protocol"]["model_prompt_token_limit"]
    for order in ("canonical", "reversed"):
        for item in ordered_inputs(input_rows, order):
            key = (item["id"], order)
            content_tokens = len(
                tokenizer.encode(_normalized_text(item), add_special_tokens=False).ids
            )
            max_content_tokens = max(max_content_tokens, content_tokens)
            prompt = module.make_question(
                item["question"]["text"], _option_map(item), qtype="choice"
            )
            rendered = model.renderer.render(_state_text(item), prompt)
            prompt_tokens = len(rendered.ids)
            max_prompt_tokens = max(max_prompt_tokens, prompt_tokens)
            if content_tokens > content_limit or prompt_tokens > prompt_limit:
                statuses[key] = "oversize"
    return statuses, max_content_tokens, max_prompt_tokens


def _run_rows(
    row: dict[str, Any],
    input_rows: list[dict[str, Any]],
    model: Any,
    token_statuses: dict[tuple[str, str], str],
) -> tuple[list[dict[str, Any]], list[float]]:
    predictions: list[dict[str, Any]] = []
    latencies: list[float] = []
    total = len(input_rows) * 2
    for order in ("canonical", "reversed"):
        for item in ordered_inputs(input_rows, order):
            key = (item["id"], order)
            if token_statuses.get(key) == "oversize":
                predictions.append(
                    {"id": item["id"], "option_order": order, "status": "oversize"}
                )
                latencies.append(0.0)
                continue
            started = time.perf_counter()
            try:
                options = _option_map(item)
                result = model.decide(
                    _state_text(item),
                    item["question"]["text"],
                    options=options,
                    qtype="choice",
                )
                choice = result["answer"]
                scores = result["probabilities"]
                if (
                    set(scores) != set(options)
                    or choice not in options
                    or scores[choice] != max(scores.values())
                    or any(
                        not isinstance(value, (int, float))
                        or isinstance(value, bool)
                        or not math.isfinite(value)
                        or not 0 <= value <= 1
                        for value in scores.values()
                    )
                    or not math.isclose(sum(scores.values()), 1.0, abs_tol=1e-4)
                ):
                    raise ValueError("invalid choice probabilities")
                predictions.append(
                    {
                        "id": item["id"],
                        "option_order": order,
                        "status": "ok",
                        "choice": choice,
                        "scores": {key: float(value) for key, value in scores.items()},
                        "score_semantics": "probability",
                        "latency_ms": (time.perf_counter() - started) * 1000,
                    }
                )
            except Exception as exc:  # Model exception strings can contain input text.
                predictions.append(
                    {
                        "id": item["id"],
                        "option_order": order,
                        "status": "invalid" if isinstance(exc, ValueError) else "error",
                        "error_type": type(exc).__name__,
                    }
                )
            latencies.append((time.perf_counter() - started) * 1000)
            print(f"progress {len(predictions)}/{total}", file=sys.stderr, flush=True)
    return predictions, latencies


def run_candidate(candidate_id: str) -> dict[str, Any]:
    matrix = _verify_matrix()
    row = next((item for item in matrix["rows"] if item["id"] == candidate_id), None)
    if row is None or row["disposition"] != "selected":
        raise JevStyleRunError("candidate is not selected in the approved matrix")
    _check_runtime(row)
    model_dir, resource_checks = _stage(row, matrix)
    inputs = _read_jsonl(INPUTS_PATH)
    model = None
    try:
        started = time.perf_counter()
        model, tokenizer, module = _load_model(row, model_dir)
        cold_load_ms = (time.perf_counter() - started) * 1000
        token_statuses, max_content_tokens, max_prompt_tokens = _prepare_inputs(
            inputs, tokenizer, module, model, matrix
        )
        started = time.perf_counter()
        predictions, latencies = _run_rows(row, inputs, model, token_statuses)
        elapsed_ms = (time.perf_counter() - started) * 1000
        import mlx.core as mx

        output = OUTPUT_ROOT / candidate_id
        output.mkdir(parents=True, exist_ok=True)
        (output / "predictions.jsonl").write_text(
            "".join(json.dumps(item, sort_keys=True) + "\n" for item in predictions),
            encoding="utf-8",
        )
        measurements = {
            "candidate_id": candidate_id,
            "model": row["model"],
            "precision": row["precision"],
            "runtime": row["runtime"],
            "item_count": len(inputs),
            "prediction_count": len(predictions),
            "failed_outputs": sum(item["status"] != "ok" for item in predictions),
            "oversize_outputs": sum(
                item["status"] == "oversize" for item in predictions
            ),
            "elapsed_inference_ms": elapsed_ms,
            "mean_prediction_latency_ms": sum(latencies) / len(latencies),
            "cold_load_ms": cold_load_ms,
            "peak_rss_bytes": int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
            "mlx_active_memory_bytes": int(mx.get_active_memory()),
            "mlx_peak_memory_bytes": int(mx.get_peak_memory()),
            "max_normalized_content_tokens": max_content_tokens,
            "max_rendered_prompt_tokens": max_prompt_tokens,
            "resource_preflight": resource_checks,
            "matrix_sha256": _sha256(MATRIX_PATH),
            "corpus_manifest_sha256": _sha256(CORPUS_PATH),
            "host_platform": platform.platform(),
        }
        (output / "measurements.json").write_text(
            json.dumps(measurements, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        return measurements
    finally:
        if model is not None:
            model.close()
        gc.collect()
        try:
            import mlx.core as mx

            mx.clear_cache()
        except ImportError:
            pass


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", choices=sorted(_CANDIDATES), required=True)
    args = parser.parse_args()
    try:
        result = run_candidate(args.candidate)
    except (JevStyleRunError, OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
