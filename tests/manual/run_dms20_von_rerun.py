#!/usr/bin/env python3
"""Run one freshly approved Von row on the frozen DMS-20 corpus."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import resource
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable

from run_dms14_transfer import run_rows

ROOT = Path(__file__).resolve().parents[2]
EVALUATION = ROOT / "specs/decision-model-support/evaluation"
MATRIX_PATH = EVALUATION / "dms20-von-cpu-rerun-matrix-2026-10-25.json"
APPROVAL_PATH = EVALUATION / "dms20-von-cpu-rerun-approval-2026-10-25.json"
PREFLIGHT_PATH = EVALUATION / "dms20-von-cpu-rerun-preflight-2026-10-25.json"
CORPUS_PATH = EVALUATION / "dms14-corpus-manifest.json"
INPUTS_PATH = Path("/private/tmp/dms20-corpus/normalized-inputs.jsonl")
LABELS_PATH = Path("/private/tmp/dms20-corpus/gold-labels.jsonl")
SOURCE_PATH = Path("/private/tmp/dms06-von-source")
MODEL_PATH = Path(
    "/private/tmp/dms06-von-cache/wfzyx-von-5df8185a4f2327ad0a7cd117cc4f701ac557b9ae"
)
OUTPUT_PATH = EVALUATION / "dms20-von-cpu-rerun-2026-10-25"
_RUNNER_FILES = (
    "tests/manual/run_dms20_von_rerun.py",
    "tests/manual/run_dms14_transfer.py",
    "tests/manual/run_von_dms06.py",
    "scripts/evaluate_decision_transfer.py",
)


class RerunError(RuntimeError):
    """Raised when the fresh Von rerun's approval or material gate fails."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_run_gate(
    matrix: dict[str, Any],
    approval: dict[str, Any],
    preflight: dict[str, Any],
    *,
    matrix_sha256: str,
) -> None:
    rows = matrix.get("rows")
    if (
        not isinstance(rows, list)
        or len(rows) != 1
        or rows[0].get("id") != "von-1.2.0-cpu"
        or rows[0].get("disposition") != "selected"
        or rows[0].get("inference_disposition", "").startswith("Fresh inference")
        is False
    ):
        raise RerunError("matrix does not select the exact fresh Von row")
    if (
        approval.get("approved") is not True
        or approval.get("matrix_sha256") != matrix_sha256
        or approval.get("runnable_cohort") != ["von-1.2.0-cpu"]
        or approval.get("prior_predictions_reuse") is not False
    ):
        raise RerunError("approval does not bind this fresh Von rerun matrix")
    if (
        preflight.get("matrix_sha256") != matrix_sha256
        or preflight.get("corpus_manifest_sha256")
        != matrix.get("corpus_manifest_sha256")
        or preflight.get("inference_allowed") is not True
        or preflight.get("model_artifact_hashes_verified") is not True
        or preflight.get("tokenizer_hashes_verified") is not True
    ):
        raise RerunError("preflight does not allow this exact inference run")


def _verify_frozen_files(
    matrix: dict[str, Any], approval: dict[str, Any], preflight: dict[str, Any]
) -> dict[str, Any]:
    matrix_sha = _sha256(MATRIX_PATH)
    verify_run_gate(matrix, approval, preflight, matrix_sha256=matrix_sha)
    if approval.get("approval_scope") != matrix.get("approval_scope"):
        raise RerunError("approval scope differs from the frozen matrix")
    if _sha256(CORPUS_PATH) != matrix.get("corpus_manifest_sha256"):
        raise RerunError("DMS-20 corpus manifest differs from matrix")
    for path, digest in (
        (INPUTS_PATH, matrix.get("normalized_input_sha256")),
        (LABELS_PATH, matrix.get("gold_label_sha256")),
    ):
        if not path.is_file() or _sha256(path) != digest:
            raise RerunError("frozen DMS-20 input or label digest differs")
    _verify_harness_files(matrix)
    row = matrix["rows"][0]
    _verify_runtime(row)
    _verify_source(row)
    _verify_materials(row)
    return row


def _verify_harness_files(matrix: dict[str, Any]) -> None:
    for item in matrix.get("harness_files", []):
        path = ROOT / item["path"]
        if not path.is_file() or _sha256(path) != item.get("sha256"):
            raise RerunError("approved Von rerun harness differs")


def _verify_source(row: dict[str, Any]) -> None:
    source_revision = subprocess.run(
        ["git", "-C", str(SOURCE_PATH), "rev-parse", "HEAD"],
        capture_output=True,
        check=True,
        text=True,
        timeout=5,
    ).stdout.strip()
    if source_revision != row["source"]["revision"]:
        raise RerunError("Von source revision differs from matrix")


def _verify_runtime(row: dict[str, Any]) -> None:
    runtime = row["runtime"]
    if sys.version.split()[0] != runtime["python_version"]:
        raise RerunError("Python version differs from matrix")
    if _sha256(SOURCE_PATH / "uv.lock") != runtime["lock_sha256"]:
        raise RerunError("Von runtime lock differs from matrix")
    for name, expected in runtime["packages"].items():
        if importlib.metadata.version(name) != expected:
            raise RerunError("Von runtime package differs from matrix")


def _verify_materials(row: dict[str, Any]) -> None:
    for item in row["artifact_files"] + row["tokenizer_files"]:
        path = MODEL_PATH / item["path"]
        if (
            not path.is_file()
            or path.stat().st_size != item["size_bytes"]
            or _sha256(path) != item["sha256"]
        ):
            raise RerunError("pinned Von material is absent or changed")


def _load_local_backend() -> tuple[Any, Any, bool]:
    sys.path.insert(0, str(SOURCE_PATH / "src"))
    from von.backends.option_marker_backend import OptionMarkerBackend
    from von.types import Choice

    backend = OptionMarkerBackend(checkpoint_dir=str(MODEL_PATH), device="cpu")
    model = backend._get_model()
    return backend, Choice, bool(model.digit_split)


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def run_fresh_inference(
    matrix: dict[str, Any], output_path: Path, *, load_backend: Callable[..., Any]
) -> dict[str, Any]:
    from run_von_dms06 import score_input_rows

    started_load = time.perf_counter()
    backend, choice_factory, digit_split = load_backend()
    cold_load_ms = (time.perf_counter() - started_load) * 1000
    input_rows = _read_jsonl(INPUTS_PATH)
    if len(input_rows) != matrix["item_count"]:
        raise RerunError("DMS-20 input count differs from frozen matrix")
    latencies: list[float] = []

    def infer(row: dict[str, Any]) -> dict[str, Any]:
        predictions, _token_counts, timings, _oom = score_input_rows(
            [row],
            backend=backend,
            choice_factory=choice_factory,
            tokenizer=backend._model.tokenizer,
            digit_split=digit_split,
        )
        latencies.extend(timings)
        return predictions[0]

    predictions = run_rows(input_rows, infer)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        "".join(json.dumps(item, sort_keys=True) + "\n" for item in predictions),
        encoding="utf-8",
    )
    peak_rss = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    if sys.platform != "darwin":
        peak_rss *= 1024
    return {
        "candidate_id": "von-1.2.0-cpu",
        "fresh_inference": True,
        "previous_predictions_reused": False,
        "model": matrix["rows"][0]["model"],
        "source": matrix["rows"][0]["source"],
        "runtime": matrix["rows"][0]["runtime"],
        "device": "cpu",
        "precision": "fp32",
        "prediction_count": len(predictions),
        "failures": sum(item["status"] != "ok" for item in predictions),
        "mean_per_decision_latency_ms": sum(latencies) / len(latencies),
        "median_per_decision_latency_ms": sorted(latencies)[len(latencies) // 2],
        "cold_load_ms": cold_load_ms,
        "peak_rss_bytes": peak_rss,
        "host_platform": platform.platform(),
        "matrix_sha256": _sha256(MATRIX_PATH),
        "input_sha256": matrix["normalized_input_sha256"],
        "gold_label_sha256": matrix["gold_label_sha256"],
        "predictions_sha256": _sha256(output_path),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matrix", type=Path, default=MATRIX_PATH)
    parser.add_argument("--approval", type=Path, default=APPROVAL_PATH)
    parser.add_argument("--preflight", type=Path, default=PREFLIGHT_PATH)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_PATH)
    arguments = parser.parse_args()
    try:
        matrix = json.loads(arguments.matrix.read_text(encoding="utf-8"))
        approval = json.loads(arguments.approval.read_text(encoding="utf-8"))
        preflight = json.loads(arguments.preflight.read_text(encoding="utf-8"))
        row = _verify_frozen_files(matrix, approval, preflight)
        os.environ["HF_HOME"] = str(MODEL_PATH / "hf-home")
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        measurements = run_fresh_inference(
            matrix,
            arguments.output_dir / "predictions.jsonl",
            load_backend=_load_local_backend,
        )
        measurements["model_materials"] = [
            {"path": item["path"], "sha256": item["sha256"]}
            for item in row["artifact_files"] + row["tokenizer_files"]
        ]
        (arguments.output_dir / "measurements.json").write_text(
            json.dumps(measurements, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        return 0
    except Exception:
        print("DMS-20 Von fresh inference failed; details omitted.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
