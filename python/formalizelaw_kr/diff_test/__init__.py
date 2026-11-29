"""Differential testing package comparing Python tax reference formulas against Lean 4."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from formalizelaw_kr.diff_test.reference import (
    AmtResult,
    apply_minimum_tax,
    art62_tax,
    basic_tax_progressive,
    compute_capital_gains_tax,
    compute_year_end_settlement,
    truncate10,
)

if TYPE_CHECKING:
    from formalizelaw_kr.diff_test.harness import (
        DiffCase,
        DiffReport,
        Mismatch,
        evaluate_lean_batch,
        evaluate_python_case,
        generate_cases,
        resolve_lean_command,
        run_diff_test,
    )

_HARNESS_EXPORTS = {
    "DiffCase",
    "DiffReport",
    "Mismatch",
    "evaluate_lean_batch",
    "evaluate_python_case",
    "generate_cases",
    "resolve_lean_command",
    "run_diff_test",
}


def __getattr__(name: str) -> Any:
    if name in _HARNESS_EXPORTS:
        from formalizelaw_kr.diff_test import harness

        return getattr(harness, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "AmtResult",
    "DiffCase",
    "DiffReport",
    "Mismatch",
    "apply_minimum_tax",
    "art62_tax",
    "basic_tax_progressive",
    "compute_capital_gains_tax",
    "compute_year_end_settlement",
    "evaluate_lean_batch",
    "evaluate_python_case",
    "generate_cases",
    "resolve_lean_command",
    "run_diff_test",
    "truncate10",
]
