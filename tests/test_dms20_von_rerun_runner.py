from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "manual"))

from run_dms20_von_rerun import (  # noqa: E402
    RerunError,
    run_rows,
    verify_run_gate,
)


def _gate_values() -> tuple[dict[str, object], dict[str, object], dict[str, object]]:
    matrix = {
        "approval_scope": "fresh Von inference",
        "corpus_manifest_sha256": "a" * 64,
        "rows": [{"id": "von-1.2.0-cpu", "disposition": "selected"}],
    }
    approval = {
        "approved": True,
        "matrix_sha256": "b" * 64,
        "runnable_cohort": ["von-1.2.0-cpu"],
        "prior_predictions_reuse": False,
    }
    preflight = {
        "matrix_sha256": "b" * 64,
        "corpus_manifest_sha256": "a" * 64,
        "inference_allowed": True,
    }
    return matrix, approval, preflight


@pytest.mark.parametrize(
    "field,value",
    [
        ("approved", False),
        ("matrix_sha256", "c" * 64),
        ("runnable_cohort", []),
        ("prior_predictions_reuse", True),
    ],
)
def test_run_gate_rejects_unapproved_or_changed_scope(
    field: str, value: object
) -> None:
    matrix, approval, preflight = _gate_values()
    approval[field] = value

    with pytest.raises(RerunError):
        verify_run_gate(matrix, approval, preflight, matrix_sha256="b" * 64)


def test_run_gate_requires_completed_inference_preflight() -> None:
    matrix, approval, preflight = _gate_values()
    preflight["inference_allowed"] = False

    with pytest.raises(RerunError):
        verify_run_gate(matrix, approval, preflight, matrix_sha256="b" * 64)


def test_run_rows_covers_both_orders_and_redacts_input_text() -> None:
    input_rows = [
        {
            "id": "item-1",
            "kind": "decision",
            "state": {"context": "private test text"},
            "question": {
                "id": "choice",
                "text": "Choose",
                "options": [
                    {"id": "a", "label": "A"},
                    {"id": "b", "label": "B"},
                ],
            },
        }
    ]
    seen_orders: list[list[str]] = []

    def infer(row: dict[str, object]) -> dict[str, object]:
        options = row["question"]["options"]
        seen_orders.append([item["id"] for item in options])
        return {"status": "ok", "choice": "a"}

    predictions = run_rows(input_rows, infer)

    assert seen_orders == [["a", "b"], ["b", "a"]]
    assert [row["option_order"] for row in predictions] == ["canonical", "reversed"]
    assert "private test text" not in json.dumps(predictions)
