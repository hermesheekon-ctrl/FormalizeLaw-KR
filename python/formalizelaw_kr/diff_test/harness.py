"""Differential testing harness comparing Python reference models vs Lean 4 evaluator."""

from __future__ import annotations

import argparse
import os
import random
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from formalizelaw_kr.diff_test import reference

MODULES = ("SETTLEMENT", "ART62", "CAPGAINS", "AMT")


@dataclass(frozen=True)
class DiffCase:
    """Single differential test case for one formalized tax module."""

    module: str
    input_line: str
    args: tuple[Any, ...]


@dataclass(frozen=True)
class Mismatch:
    """Single mismatch between Python reference output and Lean 4 output."""

    case_index: int
    module: str
    input_line: str
    expected: str
    actual: str


@dataclass(frozen=True)
class DiffReport:
    """Summary report from running differential tests."""

    total: int
    matched: int
    mismatches: list[Mismatch]


def _default_repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _lean_env() -> dict[str, str]:
    env = dict(os.environ)
    elan_bin = Path.home() / ".elan" / "bin"
    if elan_bin.is_dir():
        env["PATH"] = f"{elan_bin}:{env.get('PATH', '')}"
    return env


def resolve_lean_command(lean_dir: Path | None = None) -> tuple[list[str], Path, dict[str, str]]:
    """Locate the compiled Lean binary, falling back to `lake exe`."""
    resolved_lean_dir = lean_dir or (_default_repo_root() / "lean")
    env = _lean_env()
    binary = resolved_lean_dir / ".lake" / "build" / "bin" / "formalizelaw-kr-eval"
    if binary.is_file() and os.access(binary, os.X_OK):
        return [str(binary), "--batch"], resolved_lean_dir, env

    lake_exe = shutil.which("lake", path=env.get("PATH"))
    if lake_exe is None:
        raise FileNotFoundError(
            f"Neither '{binary}' nor 'lake' executable was found in PATH."
        )
    return [lake_exe, "exe", "--quiet", "formalizelaw-kr-eval", "--batch"], resolved_lean_dir, env


def _settlement_case(
    gross: int,
    exemptions: int,
    social_ins: int,
    credit: int,
    debit: int,
    culture: int,
    market: int,
    transit: int,
    children: int,
) -> DiffCase:
    line = (
        f"SETTLEMENT {gross} {exemptions} {social_ins} "
        f"{credit} {debit} {culture} {market} {transit} {children}"
    )
    return DiffCase(
        module="SETTLEMENT",
        input_line=line,
        args=(gross, exemptions, social_ins, credit, debit, culture, market, transit, children),
    )


def _art62_case(financial: int, other: int, deductions: int) -> DiffCase:
    return DiffCase(
        module="ART62",
        input_line=f"ART62 {financial} {other} {deductions}",
        args=(financial, other, deductions),
    )


def _capgains_case(
    sale: int,
    acq: int,
    hold_yrs: int,
    res_yrs: int,
    one_house: bool,
    reg_multi: bool,
) -> DiffCase:
    one_h = 1 if one_house else 0
    reg_m = 1 if reg_multi else 0
    return DiffCase(
        module="CAPGAINS",
        input_line=f"CAPGAINS {sale} {acq} {hold_yrs} {res_yrs} {one_h} {reg_m}",
        args=(sale, acq, hold_yrs, res_yrs, one_house, reg_multi),
    )


def _amt_case(tax_before: int, amt_floor: int, credit: int) -> DiffCase:
    return DiffCase(
        module="AMT",
        input_line=f"AMT {tax_before} {amt_floor} {credit}",
        args=(tax_before, amt_floor, credit),
    )


def _curated_settlement_cases() -> list[DiffCase]:
    return [
        # Worked examples from Settlement.lean
        _settlement_case(24_000_000, 1, 2_160_000, 4_000_000, 2_000_000, 0, 0, 0, 0),
        _settlement_case(60_000_000, 3, 5_400_000, 15_000_000, 8_000_000, 1_000_000, 0, 0, 1),
        _settlement_case(150_000_000, 4, 10_000_000, 50_000_000, 10_000_000, 5_000_000, 2_000_000, 1_000_000, 2),
        _settlement_case(50_000_000, 5, 4_500_020, 22_500_000, 5_000_000, 5_000_000, 5_000_000, 2_500_000, 3),
        # Boundary / cliff cases
        _settlement_case(0, 1, 0, 0, 0, 0, 0, 0, 0),
        _settlement_case(5_000_000, 1, 450_000, 1_250_000, 0, 0, 0, 0, 0),
        _settlement_case(15_000_000, 2, 1_000_000, 3_750_000, 1, 0, 0, 0, 1),
        _settlement_case(33_000_000, 1, 3_000_000, 8_250_000, 3_000_000, 1_500_000, 500_000, 500_000, 0),
        _settlement_case(70_000_000, 2, 6_000_000, 10_000_000, 10_000_000, 5_000_000, 3_000_000, 2_000_000, 2),
        _settlement_case(70_000_001, 2, 6_000_000, 10_000_000, 10_000_000, 5_000_000, 3_000_000, 2_000_000, 2),
        _settlement_case(100_000_000, 1, 8_000_000, 40_000_000, 0, 2_000_000, 1_000_000, 1_000_000, 4),
        _settlement_case(120_000_000, 1, 9_000_000, 30_000_000, 5_000_000, 0, 2_000_000, 2_000_000, 0),
        _settlement_case(1_200_000_000, 2, 20_000_000, 100_000_000, 50_000_000, 10_000_000, 10_000_000, 10_000_000, 3),
        # Saturating deductions & credits (tax = 0)
        _settlement_case(10_000_000, 10, 5_000_000, 0, 0, 0, 0, 0, 5),
        _settlement_case(30_000_000, 1, 2_000_000, 0, 0, 0, 0, 0, 10),
    ]


def _curated_art62_cases() -> list[DiffCase]:
    return [
        # Worked examples from Art62.lean
        _art62_case(15_000_000, 30_000_000, 3_000_000),
        _art62_case(21_000_000, 0, 1_500_000),
        _art62_case(100_000_000, 50_000_000, 5_000_000),
        # Threshold and saturation boundaries
        _art62_case(0, 0, 0),
        _art62_case(20_000_000, 0, 0),
        _art62_case(20_000_001, 0, 0),
        _art62_case(20_000_000, 50_000_000, 10_000_000),
        _art62_case(20_000_001, 50_000_000, 10_000_000),
        _art62_case(25_000_000, 10_000_000, 30_000_000),
        _art62_case(1_500_000_000, 200_000_000, 20_000_000),
    ]


def _curated_capgains_cases() -> list[DiffCase]:
    return [
        # Residence 2-year cliff witness from HighValueHome.lean
        _capgains_case(2_000_000_000, 1_000_000_000, 10, 1, True, False),
        _capgains_case(2_000_000_000, 1_000_000_000, 10, 2, True, False),
        # 12억 threshold cliff
        _capgains_case(1_200_000_000, 500_000_000, 5, 5, True, False),
        _capgains_case(1_200_000_001, 500_000_000, 5, 5, True, False),
        # Loss / break-even / basic deduction edge cases
        _capgains_case(800_000_000, 900_000_000, 5, 5, False, False),
        _capgains_case(500_000_000, 497_500_000, 0, 0, False, False),
        _capgains_case(500_000_000, 497_499_990, 0, 0, False, False),
        # Holding/residence caps & regulated multi-home 0% LTCD
        _capgains_case(3_000_000_000, 1_000_000_000, 20, 20, True, False),
        _capgains_case(1_500_000_000, 800_000_000, 15, 0, False, True),
        _capgains_case(1_500_000_000, 800_000_000, 15, 0, False, False),
        _capgains_case(1_500_000_000, 800_000_000, 2, 2, True, False),
    ]


def _curated_amt_cases() -> list[DiffCase]:
    return [
        # Worked example from MinimumTax.lean
        _amt_case(100_000_000, 70_000_000, 10_000_000),
        # Boundary cases
        _amt_case(0, 0, 0),
        _amt_case(50_000_000, 50_000_000, 10_000_000),
        _amt_case(40_000_000, 50_000_000, 10_000_000),
        _amt_case(100_000_000, 70_000_000, 30_000_000),
        _amt_case(100_000_000, 70_000_000, 30_000_001),
        _amt_case(100_000_000, 0, 150_000_000),
        _amt_case(500_000_000, 350_000_000, 0),
    ]


def _random_settlement_case(rng: random.Random) -> DiffCase:
    gross = rng.choice([0, rng.randint(1_000_000, 250_000_000), rng.randint(250_000_000, 1_500_000_000)])
    exemptions = rng.randint(1, 6)
    children = rng.randint(0, 4)
    social_ins = rng.randint(0, max(1, gross // 8))
    credit = rng.randint(0, max(1, gross))
    debit = rng.randint(0, max(1, gross // 2))
    culture = rng.randint(0, 8_000_000)
    market = rng.randint(0, 8_000_000)
    transit = rng.randint(0, 6_000_000)
    return _settlement_case(gross, exemptions, social_ins, credit, debit, culture, market, transit, children)


def _random_art62_case(rng: random.Random) -> DiffCase:
    financial = rng.choice([
        rng.randint(0, 20_000_000),
        rng.randint(20_000_001, 100_000_000),
        rng.randint(100_000_000, 1_200_000_000),
    ])
    other = rng.randint(0, 400_000_000)
    deductions = rng.randint(0, 30_000_000)
    return _art62_case(financial, other, deductions)


def _random_capgains_case(rng: random.Random) -> DiffCase:
    sale = rng.choice([
        rng.randint(100_000_000, 1_200_000_000),
        rng.randint(1_200_000_001, 4_000_000_000),
    ])
    acq = rng.randint(50_000_000, sale + 200_000_000)
    hold_yrs = rng.randint(0, 22)
    res_yrs = rng.randint(0, hold_yrs)
    one_house = rng.choice([True, False])
    reg_multi = False if one_house else rng.choice([True, False])
    return _capgains_case(sale, acq, hold_yrs, res_yrs, one_house, reg_multi)


def _random_amt_case(rng: random.Random) -> DiffCase:
    tax_before = rng.randint(0, 1_000_000_000)
    amt_floor = rng.randint(0, tax_before + 100_000_000)
    credit = rng.randint(0, tax_before + 100_000_000)
    return _amt_case(tax_before, amt_floor, credit)


def generate_cases(total_cases: int = 1000, seed: int = 20261130) -> list[DiffCase]:
    """Generate deterministic boundary + randomized test cases across all 4 modules."""
    if total_cases < 0:
        raise ValueError(f"total_cases must be non-negative, got {total_cases}")

    rng = random.Random(seed)
    base, rem = divmod(total_cases, len(MODULES))
    quotas = {
        mod: base + (1 if idx < rem else 0)
        for idx, mod in enumerate(MODULES)
    }

    curated_builders = {
        "SETTLEMENT": _curated_settlement_cases,
        "ART62": _curated_art62_cases,
        "CAPGAINS": _curated_capgains_cases,
        "AMT": _curated_amt_cases,
    }
    random_builders = {
        "SETTLEMENT": _random_settlement_case,
        "ART62": _random_art62_case,
        "CAPGAINS": _random_capgains_case,
        "AMT": _random_amt_case,
    }

    cases: list[DiffCase] = []
    for mod in MODULES:
        quota = quotas[mod]
        curated = curated_builders[mod]()[:quota]
        cases.extend(curated)
        for _ in range(quota - len(curated)):
            cases.append(random_builders[mod](rng))
    return cases


def evaluate_python_case(
    case: DiffCase,
    reference_overrides: Mapping[str, Callable[..., Any]] | None = None,
) -> str:
    """Evaluate a single `DiffCase` using the Python reference implementation."""
    overrides = reference_overrides or {}
    if case.module == "SETTLEMENT":
        fn = overrides.get("SETTLEMENT", reference.compute_year_end_settlement)
        return str(fn(*case.args))
    if case.module == "ART62":
        fn = overrides.get("ART62", reference.art62_tax)
        return str(fn(*case.args))
    if case.module == "CAPGAINS":
        fn = overrides.get("CAPGAINS", reference.compute_capital_gains_tax)
        return str(fn(*case.args))
    if case.module == "AMT":
        fn = overrides.get("AMT", reference.apply_minimum_tax)
        res = fn(*case.args)
        return f"{res[0]},{res[1]},{res[2]}"
    raise ValueError(f"Unsupported module: {case.module}")


def evaluate_lean_batch(
    cases: Sequence[DiffCase],
    lean_dir: Path | None = None,
) -> list[str]:
    """Run all `cases` through the Lean 4 `--batch` evaluator in one subprocess."""
    if not cases:
        return []

    cmd, cwd, env = resolve_lean_command(lean_dir=lean_dir)
    stdin_payload = "\n".join(c.input_line for c in cases) + "\n"
    proc = subprocess.run(
        cmd,
        input=stdin_payload,
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"Lean evaluator failed (exit {proc.returncode}):\n"
            f"CMD: {' '.join(cmd)}\n"
            f"STDERR: {proc.stderr.strip()}\n"
            f"STDOUT: {proc.stdout.strip()}"
        )

    lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    if len(lines) != len(cases):
        raise RuntimeError(
            f"Lean evaluator line count mismatch: expected {len(cases)}, got {len(lines)}"
        )
    return lines


def run_diff_test(
    total_cases: int = 1000,
    seed: int = 20261130,
    lean_dir: Path | None = None,
    cases: Sequence[DiffCase] | None = None,
    reference_overrides: Mapping[str, Callable[..., Any]] | None = None,
) -> DiffReport:
    """Execute differential testing between Python reference and Lean 4 evaluator."""
    selected_cases = list(cases) if cases is not None else generate_cases(total_cases, seed)
    lean_outputs = evaluate_lean_batch(selected_cases, lean_dir=lean_dir)

    mismatches: list[Mismatch] = []
    matched = 0
    for idx, (case, actual) in enumerate(zip(selected_cases, lean_outputs)):
        expected = evaluate_python_case(case, reference_overrides=reference_overrides)
        if expected == actual:
            matched += 1
        else:
            mismatches.append(
                Mismatch(
                    case_index=idx,
                    module=case.module,
                    input_line=case.input_line,
                    expected=expected,
                    actual=actual,
                )
            )
    return DiffReport(total=len(selected_cases), matched=matched, mismatches=mismatches)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="formalizelaw_kr.diff_test.harness",
        description="Run differential testing between Python tax reference formulas and Lean 4 evaluator.",
    )
    parser.add_argument(
        "--cases",
        type=int,
        default=1000,
        help="Total number of test cases across all 4 modules (default: 1000).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=20261130,
        help="Deterministic PRNG seed (default: 20261130).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = run_diff_test(total_cases=args.cases, seed=args.seed)
    print(
        f"Differential test complete: total={report.total}, "
        f"matched={report.matched}, mismatches={len(report.mismatches)}"
    )
    for m in report.mismatches[:10]:
        print(
            f"  [#{m.case_index} {m.module}] input='{m.input_line}' "
            f"expected={m.expected} actual={m.actual}",
            file=sys.stderr,
        )
    return 0 if not report.mismatches else 1


if __name__ == "__main__":
    raise SystemExit(main())
