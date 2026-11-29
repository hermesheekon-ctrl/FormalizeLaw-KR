"""Differential auditing of external open-source Korean tax calculators against Lean 4.

Compares:
  1. UpstageAI/korean-tax-calc-mcp (Python):
     - Year-end settlement (Art. 47 / Art. 55 / Art. 59 / Art. 59-2, card=0)
     - Financial income comparative taxation (Art. 62 via `dividend_tax_credit`)
     - Real estate capital gains tax (Art. 89 / 95 / 103 via `capital_gains_income`)
     - Minimum tax & carryforward (STCL Art. 132 via `calc_cit.min_tax_adjust`)
  2. pchuri/korean-capital-gains-tax-mcp (TypeScript / Node.js):
     - Real estate capital gains tax (`BaseCalculator.calculateCapitalGainsTax`)

against our compiled Lean 4 evaluator (`formalizelaw-kr-eval --batch`).
"""

from __future__ import annotations

import argparse
import importlib.abc
import importlib.machinery
import json
import random
import subprocess
import sys
import types
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Sequence

from formalizelaw_kr.diff_test import harness
from formalizelaw_kr.diff_test.reference import truncate10

DEFAULT_CASES_PER_DOMAIN = 150
DEFAULT_SEED = 20261130


class MismatchCategory:
    """Canonical classification labels for Lean 4 vs external calculator discrepancies."""

    EXACT_MATCH = "EXACT_MATCH"
    GENUINE_BUG = "GENUINE_BUG"
    OUTDATED_PARAMETER = "OUTDATED_PARAMETER"
    ROUNDING_DIFFERENCE = "ROUNDING_DIFFERENCE"
    SCOPE_DIFFERENCE = "SCOPE_DIFFERENCE"


ALL_CATEGORIES = (
    MismatchCategory.EXACT_MATCH,
    MismatchCategory.GENUINE_BUG,
    MismatchCategory.OUTDATED_PARAMETER,
    MismatchCategory.ROUNDING_DIFFERENCE,
    MismatchCategory.SCOPE_DIFFERENCE,
)


@dataclass(frozen=True)
class AuditCaseResult:
    """Single differential audit comparison between Lean 4 and an external tool."""

    case_index: int
    tool: str
    domain: str
    input_summary: str
    lean_output: str
    external_output: str
    category: str
    reason: str


@dataclass(frozen=True)
class DomainAuditSummary:
    """Aggregated audit statistics for one (tool, domain) pair."""

    tool: str
    domain: str
    total: int
    exact_matches: int
    normalized_matches: int
    counts_by_category: dict[str, int]
    sample_mismatches: list[AuditCaseResult]


@dataclass(frozen=True)
class ExternalAuditReport:
    """Complete external calculator audit report."""

    upstage_commit: str | None
    pchuri_commit: str | None
    summaries: list[DomainAuditSummary]

    def to_dict(self) -> dict[str, Any]:
        return {
            "upstage_commit": self.upstage_commit,
            "pchuri_commit": self.pchuri_commit,
            "summaries": [
                {
                    "tool": s.tool,
                    "domain": s.domain,
                    "total": s.total,
                    "exact_matches": s.exact_matches,
                    "normalized_matches": s.normalized_matches,
                    "counts_by_category": s.counts_by_category,
                    "sample_mismatches": [asdict(m) for m in s.sample_mismatches],
                }
                for s in self.summaries
            ],
        }


def normalize_local_tax(total_tax_with_local: int) -> int:
    """Strip 10% local income tax when an external tool bundles national + local tax."""
    return (total_tax_with_local * 10) // 11


def _git_head_commit(repo_dir: Path | None) -> str | None:
    if repo_dir is None or not repo_dir.exists():
        return None
    proc = subprocess.run(
        ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode == 0:
        return proc.stdout.strip()
    return None


def _run_lean_lines(lines: Sequence[str], lean_dir: Path | None = None) -> list[str]:
    if not lines:
        return []
    cmd, cwd, env = harness.resolve_lean_command(lean_dir)
    proc = subprocess.run(
        cmd,
        input="\n".join(lines) + "\n",
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    out = proc.stdout.strip().splitlines()
    if len(out) != len(lines):
        raise RuntimeError(
            f"Lean batch output line count mismatch: expected {len(lines)}, got {len(out)}"
        )
    return out


# ---------------------------------------------------------------------------
# Classification helpers (pure & unit-testable without .cache/)
# ---------------------------------------------------------------------------


def classify_settlement_mismatch(lean_tax: int, ext_tax: int) -> tuple[str, str]:
    """Classify a year-end settlement tax mismatch."""
    if ext_tax == lean_tax:
        return MismatchCategory.EXACT_MATCH, "exact match"
    if truncate10(ext_tax) == lean_tax:
        return (
            MismatchCategory.ROUNDING_DIFFERENCE,
            "1-won calculation value vs Lean truncate10 (국세기본법 제86조 10원 미만 절사)",
        )
    return (
        MismatchCategory.GENUINE_BUG,
        f"settlement tax discrepancy beyond 10-won truncation (lean={lean_tax}, ext={ext_tax})",
    )


def classify_art62_mismatch(
    financial: int,
    other: int,
    deductions: int,
    lean_tax: int,
    ext_tax: int | None,
    error_msg: str | None = None,
) -> tuple[str, str]:
    """Classify an Art. 62 financial income comparative tax mismatch."""
    if error_msg is not None:
        if other < deductions:
            return (
                MismatchCategory.SCOPE_DIFFERENCE,
                "unsupported negative other_base (deductions > otherComprehensiveIncome)",
            )
        return MismatchCategory.GENUINE_BUG, f"unexpected error: {error_msg}"
    assert ext_tax is not None
    if ext_tax == lean_tax:
        return MismatchCategory.EXACT_MATCH, "exact match"
    if truncate10(ext_tax) == lean_tax:
        return (
            MismatchCategory.ROUNDING_DIFFERENCE,
            "1-won output vs 10-won truncation",
        )
    return (
        MismatchCategory.GENUINE_BUG,
        f"Art. 62 mismatch (fin={financial}, other={other}, ded={deductions}: lean={lean_tax}, ext={ext_tax})",
    )


def classify_capgains_upstage_mismatch(
    sale_price: int,
    acq_price: int,
    hold_years: int,
    res_years: int,
    is_one_house_exempt: bool,
    is_regulated_multi_home: bool,
    transfer_date: str,
    lean_tax: int,
    ext_tax: int | None,
    error_msg: str | None = None,
) -> tuple[str, str]:
    """Classify a Capital Gains discrepancy for UpstageAI capital_gains_income."""
    if error_msg is not None:
        if is_one_house_exempt and hold_years < 2:
            return (
                MismatchCategory.SCOPE_DIFFERENCE,
                "UpstageAI enforces statutory >=2yr holding for 1-house exemption",
            )
        return MismatchCategory.GENUINE_BUG, f"unexpected error: {error_msg}"

    assert ext_tax is not None
    if ext_tax == lean_tax:
        return MismatchCategory.EXACT_MATCH, "exact match"

    if not is_one_house_exempt and hold_years < 2:
        return (
            MismatchCategory.SCOPE_DIFFERENCE,
            "UpstageAI applies Art. 104(1)2~3 short-term housing rate (60%/70%) vs Lean basic progressive rate",
        )

    if not is_one_house_exempt and is_regulated_multi_home:
        if "2022-05-10" <= transfer_date <= "2026-05-09":
            return (
                MismatchCategory.SCOPE_DIFFERENCE,
                "temporary multi-home surcharge/LTCD suspension (2022.5.10~2026.5.9, Decree Art. 167-3(1)12의2)",
            )
        return (
            MismatchCategory.SCOPE_DIFFERENCE,
            "post-suspension Art. 104(7) +20%p multi-home surcharge vs Lean basic progressive rate",
        )

    if truncate10(ext_tax) == lean_tax:
        return (
            MismatchCategory.ROUNDING_DIFFERENCE,
            "1-won 산출세액 vs Lean truncate10 (국세기본법 제86조 10원 미만 절사)",
        )

    if is_one_house_exempt and sale_price > 1_200_000_000 and hold_years >= 3:
        if abs(truncate10(ext_tax) - lean_tax) <= 10:
            return (
                MismatchCategory.ROUNDING_DIFFERENCE,
                "high-value proration single-floor (Enforcement Decree Art. 160(1)) vs Lean two-step floor + truncate10",
            )

    return (
        MismatchCategory.GENUINE_BUG,
        f"unexpected CapGains discrepancy (lean={lean_tax}, ext={ext_tax})",
    )


def classify_capgains_pchuri_mismatch(
    sale_price: int,
    acq_price: int,
    hold_years: int,
    res_years: int,
    is_one_house_exempt: bool,
    is_regulated_multi_home: bool,
    transfer_date: str,
    lean_tax: int,
    ext_tax: int | None,
    error_msg: str | None = None,
) -> tuple[str, str]:
    """Classify a Capital Gains discrepancy for pchuri BaseCalculator."""
    if error_msg is not None:
        return MismatchCategory.SCOPE_DIFFERENCE, f"validation error: {error_msg}"

    assert ext_tax is not None
    if ext_tax == lean_tax:
        return MismatchCategory.EXACT_MATCH, "exact match"

    if is_one_house_exempt and hold_years < 2:
        return (
            MismatchCategory.SCOPE_DIFFERENCE,
            "pchuri enforces >=2yr holding for 1-house exemption (exogenous flag in Lean)",
        )

    if not is_one_house_exempt and hold_years < 2:
        return (
            MismatchCategory.OUTDATED_PARAMETER,
            "pchuri applies outdated 50%/40% short-term rate (post-2021.6.1 housing rate is 70%/60%)",
        )

    if not is_one_house_exempt and is_regulated_multi_home:
        if transfer_date > "2026-05-09" or transfer_date < "2022-05-10":
            return (
                MismatchCategory.GENUINE_BUG,
                "pchuri applies flat (marginal+20%) rate to entire taxableIncome without progressive deduction (누진공제 누락)",
            )
        return (
            MismatchCategory.GENUINE_BUG,
            "temporary surcharge suspension (2022.5.10~2026.5.9) combined with wrong Table 1 LTCD rates (10~40%)",
        )

    if truncate10(ext_tax) == lean_tax:
        return (
            MismatchCategory.ROUNDING_DIFFERENCE,
            "1-won floor vs Lean truncate10 (국세기본법 제86조 10원 미만 절사)",
        )

    if is_one_house_exempt and sale_price > 1_200_000_000 and hold_years >= 3 and res_years >= 2:
        return (
            MismatchCategory.GENUINE_BUG,
            "pchuri Table 2 LTCD ignores exact residenceYears and uses wrong fixed table (22~52% vs statutory 20~80%)",
        )

    if hold_years >= 3:
        return (
            MismatchCategory.GENUINE_BUG,
            "pchuri Table 1 LTCD uses wrong rates (10~40% over 3~11yr vs statutory 6~30% over 3~15yr)",
        )

    return (
        MismatchCategory.GENUINE_BUG,
        f"CapGains discrepancy (lean={lean_tax}, ext={ext_tax})",
    )


def classify_amt_mismatch(lean_out: str, ext_out: str) -> tuple[str, str]:
    """Classify an AMT triple (taxAfterAmt,appliedCredit,disallowedCarryforward) mismatch."""
    if ext_out == lean_out:
        return MismatchCategory.EXACT_MATCH, "exact match"
    l_after, l_app, l_dis = (int(x) for x in lean_out.split(","))
    e_after, e_app, e_dis = (int(x) for x in ext_out.split(","))
    if abs(e_after - l_after) == 1 and abs(e_app - l_app) == 1 and abs(e_dis - l_dis) == 1:
        return (
            MismatchCategory.GENUINE_BUG,
            "internal inconsistency in UpstageAI calc_cit._min_tax_amount using won() half-up rounding instead of min_tax() floor truncation",
        )
    return (
        MismatchCategory.GENUINE_BUG,
        f"AMT discrepancy (lean={lean_out}, ext={ext_out})",
    )


# ---------------------------------------------------------------------------
# External tool loaders & batch adapters
# ---------------------------------------------------------------------------


class _UpstageStubModule(types.ModuleType):
    """Minimal stub for optional MCP/Pydantic/Excel/PDF packages when importing server.py."""

    def __init__(self, name: str) -> None:
        super().__init__(name)
        self.__path__ = []

    def __getattr__(self, item: str) -> Any:
        if item == "BaseModel":
            class _BaseModel:
                model_config: dict[str, Any] = {}

                def __init__(self, **kwargs: Any) -> None:
                    self.__dict__.update(kwargs)

                def model_dump(self, **kwargs: Any) -> dict[str, Any]:
                    return dict(self.__dict__)

            return _BaseModel
        if item == "MCPServer":
            class _MCPServer:
                def __init__(self, *args: Any, **kwargs: Any) -> None:
                    self._tool_manager = types.SimpleNamespace(_tools={})

                def tool(self, *args: Any, **kwargs: Any) -> Any:
                    return lambda fn: fn

            return _MCPServer
        if item in ("Field", "ToolAnnotations"):
            return lambda *args, **kwargs: None
        return type(item, (), {"__init__": lambda *args, **kwargs: None})


class _UpstageStubFinder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    PREFIXES = ("mcp", "pydantic", "openpyxl", "pypdf")

    def find_spec(
        self,
        fullname: str,
        path: Sequence[str] | None,
        target: types.ModuleType | None = None,
    ) -> importlib.machinery.ModuleSpec | None:
        if fullname.split(".")[0] in self.PREFIXES:
            return importlib.machinery.ModuleSpec(fullname, self, is_package=True)
        return None

    def create_module(self, spec: importlib.machinery.ModuleSpec) -> types.ModuleType:
        return _UpstageStubModule(spec.name)

    def exec_module(self, module: types.ModuleType) -> None:
        return None


def _load_upstage(upstage_dir: Path) -> tuple[Any, Any, Any]:
    """Import UpstageAI `server`, `calc_income`, and `calc_cit` from `upstage_dir`."""
    resolved = str(upstage_dir.resolve())
    if resolved not in sys.path:
        sys.path.insert(0, resolved)

    # Install stub finder only for missing optional packages
    missing = [
        pkg for pkg in _UpstageStubFinder.PREFIXES if pkg not in sys.modules
    ]
    if missing:
        for pkg in missing:
            try:
                __import__(pkg)
            except ImportError:
                pass
        if not any(isinstance(f, _UpstageStubFinder) for f in sys.meta_path):
            sys.meta_path.append(_UpstageStubFinder())

    from korean_tax_calc_mcp import server
    from korean_tax_calc_mcp.engine import calc_cit, calc_income

    return server, calc_income, calc_cit


def _acq_date_for_holding_years(transfer_date: str, holding_years: int) -> str:
    tr = date.fromisoformat(transfer_date)
    if holding_years <= 0:
        return (tr - timedelta(days=180)).isoformat()
    try:
        return tr.replace(year=tr.year - holding_years).isoformat()
    except ValueError:
        return tr.replace(year=tr.year - holding_years, day=28).isoformat()


def _run_pchuri_batch(pchuri_dir: Path, payload: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Run pchuri's compiled `BaseCalculator` in a single Node.js batch invocation."""
    dist_calc = (pchuri_dir / "dist" / "calculators" / "base-calculator.js").resolve()
    if not dist_calc.is_file():
        raise FileNotFoundError(
            f"Compiled pchuri calculator not found at '{dist_calc}'. Run 'npm run build' in {pchuri_dir}."
        )

    node_script = f"""
import {{ BaseCalculator }} from {json.dumps(dist_calc.as_uri())};
import fs from "fs";
const inputs = JSON.parse(fs.readFileSync(0, "utf8"));
const calc = new BaseCalculator();
const out = inputs.map(c => {{
  const p = {{
    type: "house",
    acquisitionPrice: c.acq,
    acquisitionDate: c.acqDate,
    location: {{
      city: "서울특별시",
      district: "강남구",
      isAdjustmentTargetArea: c.isAdj,
    }},
    area: {{ totalArea: 84, exclusiveArea: 84 }},
  }};
  const t = {{
    transferPrice: c.sale,
    transferDate: c.trDate,
    necessaryExpenses: {{}},
  }};
  const o = c.oneHouse
    ? {{
        householdType: "1household1house",
        residencePeriod: c.resYears > 0 ? {{ start: c.resStart, end: c.resEnd }} : undefined,
      }}
    : {{ householdType: "2houses" }};
  const res = calc.calculateCapitalGainsTax(p, t, o);
  return res.success
    ? {{ ok: true, tax: res.data.finalTax, ltcd: res.data.longTermDeduction, rate: res.data.applicableTaxRate }}
    : {{ ok: false, err: res.error?.message || "ERROR" }};
}});
console.log(JSON.stringify(out));
"""
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", node_script],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


# ---------------------------------------------------------------------------
# Case generators & Domain auditors
# ---------------------------------------------------------------------------


def _summarize(
    tool: str,
    domain: str,
    results: list[AuditCaseResult],
    max_samples_per_category: int = 3,
) -> DomainAuditSummary:
    counts = {cat: 0 for cat in ALL_CATEGORIES}
    for r in results:
        counts[r.category] = counts.get(r.category, 0) + 1
    exact = counts[MismatchCategory.EXACT_MATCH]
    normalized = exact + counts[MismatchCategory.ROUNDING_DIFFERENCE]

    samples: list[AuditCaseResult] = []
    seen_per_cat: Counter[str] = Counter()
    for r in results:
        if r.category == MismatchCategory.EXACT_MATCH:
            continue
        if seen_per_cat[r.category] < max_samples_per_category:
            samples.append(r)
            seen_per_cat[r.category] += 1

    return DomainAuditSummary(
        tool=tool,
        domain=domain,
        total=len(results),
        exact_matches=exact,
        normalized_matches=normalized,
        counts_by_category=counts,
        sample_mismatches=samples,
    )


def _generate_settlement_cases(n: int, seed: int) -> list[tuple[int, int, int, int]]:
    rng = random.Random(seed)
    cases: list[tuple[int, int, int, int]] = []
    for c in harness._curated_settlement_cases():
        g, ex, soc, *_cards, ch = c.args
        cases.append((g, ex, soc, ch))
    while len(cases) < n:
        c = harness._random_settlement_case(rng)
        g, ex, soc, *_cards, ch = c.args
        cases.append((g, ex, soc, ch))
    return cases[:n]


def _generate_art62_cases(n: int, seed: int) -> list[tuple[int, int, int]]:
    rng = random.Random(seed + 1)
    cases: list[tuple[int, int, int]] = [c.args for c in harness._curated_art62_cases()]
    while len(cases) < n:
        cases.append(harness._random_art62_case(rng).args)
    return cases[:n]


def _generate_capgains_cases(n: int, seed: int) -> list[tuple[int, int, int, int, bool, bool]]:
    rng = random.Random(seed + 2)
    cases: list[tuple[int, int, int, int, bool, bool]] = [
        c.args for c in harness._curated_capgains_cases()
    ]
    while len(cases) < n:
        cases.append(harness._random_capgains_case(rng).args)
    return cases[:n]


def _generate_amt_cases(
    calc_cit: Any, n: int, seed: int
) -> list[tuple[int, bool, int, int, int]]:
    rng = random.Random(seed + 3)
    cases: list[tuple[int, bool, int, int, int]] = []
    for sme in (True, False):
        for base in (50_000_000, 100_000_000, 150_000_000, 200_000_000, 300_000_000, 500_000_000, 1_000_000_000):
            t = calc_cit.corp_tax(base, 2025)
            m = calc_cit.min_tax(base, sme=sme, year=2025)
            for cred in (0, max(0, t - m) // 2, max(0, t - m), max(0, t - m) + 1, t + 5_000_000):
                cases.append((base, sme, t, m, cred))
    while len(cases) < n:
        base = rng.randint(10_000_000, 5_000_000_000)
        sme = rng.choice((True, False))
        t = calc_cit.corp_tax(base, 2025)
        m = calc_cit.min_tax(base, sme=sme, year=2025)
        cred = rng.randint(0, t + 10_000_000)
        cases.append((base, sme, t, m, cred))
    return cases[:n]


def audit_upstage_settlement(
    calc_income: Any,
    n_cases: int = DEFAULT_CASES_PER_DOMAIN,
    seed: int = DEFAULT_SEED,
    lean_dir: Path | None = None,
) -> DomainAuditSummary:
    cases = _generate_settlement_cases(n_cases, seed)
    lean_lines = [f"SETTLEMENT {g} {ex} {soc} 0 0 0 0 0 {ch}" for g, ex, soc, ch in cases]
    lean_outs = _run_lean_lines(lean_lines, lean_dir)

    results: list[AuditCaseResult] = []
    for idx, ((g, ex, soc, ch), lo) in enumerate(zip(cases, lean_outs)):
        eid = calc_income.earned_deduction(g, 2025)
        base = max(0, (g - eid) - 1_500_000 * ex - soc)
        calc_tax = calc_income.income_tax(base, 2025)
        eitc = calc_income.earned_tax_credit(calc_tax, g, year=2025)
        ctc = (
            calc_income.child_tax_credit(
                2025, [{"age": 10, "basic_deduction": True} for _ in range(ch)]
            )["결과"]["자녀세액공제"]
            if ch > 0
            else 0
        )
        ext_tax = max(0, calc_tax - (eitc + ctc))
        lean_tax = int(lo)
        cat, reason = classify_settlement_mismatch(lean_tax, ext_tax)
        results.append(
            AuditCaseResult(
                case_index=idx,
                tool="upstage",
                domain="SETTLEMENT",
                input_summary=f"gross={g}, ex={ex}, soc={soc}, children={ch} (card=0)",
                lean_output=str(lean_tax),
                external_output=str(ext_tax),
                category=cat,
                reason=reason,
            )
        )
    return _summarize("upstage", "SETTLEMENT", results)


def audit_upstage_art62(
    server: Any,
    n_cases: int = DEFAULT_CASES_PER_DOMAIN,
    seed: int = DEFAULT_SEED,
    lean_dir: Path | None = None,
) -> DomainAuditSummary:
    cases = _generate_art62_cases(n_cases, seed)
    lean_outs = _run_lean_lines([f"ART62 {f} {o} {d}" for f, o, d in cases], lean_dir)

    results: list[AuditCaseResult] = []
    for idx, ((f, o, d), lo) in enumerate(zip(cases, lean_outs)):
        if o >= d:
            res = server.dividend_tax_credit(year=2025, other_base=o - d, financial_14=f)
        else:
            res = server.dividend_tax_credit(
                year=2025, taxable_base=max(0, f + o - d), financial_14=f
            )
        lean_tax = int(lo)
        if "error" in res:
            err = "; ".join(res.get("문제", [res["error"]]))
            cat, reason = classify_art62_mismatch(f, o, d, lean_tax, None, error_msg=err)
            ext_out = f"ERROR: {err}"
        else:
            ext_tax = int(res["결과"]["종합소득산출세액"])
            cat, reason = classify_art62_mismatch(f, o, d, lean_tax, ext_tax)
            ext_out = str(ext_tax)
        results.append(
            AuditCaseResult(
                case_index=idx,
                tool="upstage",
                domain="ART62",
                input_summary=f"fin={f}, other={o}, ded={d}",
                lean_output=str(lean_tax),
                external_output=ext_out,
                category=cat,
                reason=reason,
            )
        )
    return _summarize("upstage", "ART62", results)


def audit_upstage_capgains(
    server: Any,
    transfer_date: str = "2025-06-01",
    domain_label: str | None = None,
    n_cases: int = DEFAULT_CASES_PER_DOMAIN,
    seed: int = DEFAULT_SEED,
    lean_dir: Path | None = None,
) -> DomainAuditSummary:
    domain = domain_label or f"CAPGAINS ({transfer_date})"
    cases = _generate_capgains_cases(n_cases, seed)
    lean_lines = [
        f"CAPGAINS {s} {a} {h} {r} {1 if oh else 0} {1 if rm else 0}"
        for s, a, h, r, oh, rm in cases
    ]
    lean_outs = _run_lean_lines(lean_lines, lean_dir)

    results: list[AuditCaseResult] = []
    for idx, ((s, a, h, r, oh, rm), lo) in enumerate(zip(cases, lean_outs)):
        acq_date = _acq_date_for_holding_years(transfer_date, h)
        kwargs: dict[str, Any] = {
            "asset_type": "주택",
            "acquisition_date": acq_date,
            "transfer_date": transfer_date,
            "transfer_price": s,
            "acquisition_price": a,
            "registered": True,
            "one_house": oh,
            "apply_basic_deduction": True,
        }
        if oh:
            kwargs["exempt_met"] = True
            kwargs["residence_years"] = r
        else:
            kwargs["houses_count"] = 2
            kwargs["adjusted_area"] = rm
            kwargs["heavy_multi_home"] = rm

        res = server.capital_gains_income(**kwargs)
        lean_tax = int(lo)
        if "error" in res:
            err = "; ".join(res.get("문제", [res["error"]]))
            cat, reason = classify_capgains_upstage_mismatch(
                s, a, h, r, oh, rm, transfer_date, lean_tax, None, error_msg=err
            )
            ext_out = f"ERROR: {err}"
        else:
            ext_tax = int(res["결과"]["산출세액"])
            cat, reason = classify_capgains_upstage_mismatch(
                s, a, h, r, oh, rm, transfer_date, lean_tax, ext_tax
            )
            ext_out = str(ext_tax)
        results.append(
            AuditCaseResult(
                case_index=idx,
                tool="upstage",
                domain=domain,
                input_summary=f"sale={s}, acq={a}, hold={h}, res={r}, 1H={oh}, regM={rm}, tr={transfer_date}",
                lean_output=str(lean_tax),
                external_output=ext_out,
                category=cat,
                reason=reason,
            )
        )
    return _summarize("upstage", domain, results)


def audit_upstage_amt(
    calc_cit: Any,
    n_cases: int = DEFAULT_CASES_PER_DOMAIN,
    seed: int = DEFAULT_SEED,
    lean_dir: Path | None = None,
) -> DomainAuditSummary:
    cases = _generate_amt_cases(calc_cit, n_cases, seed)
    lean_outs = _run_lean_lines(
        [f"AMT {t} {m} {cred}" for _, _, t, m, cred in cases], lean_dir
    )

    results: list[AuditCaseResult] = []
    for idx, ((base, sme, t, m, cred), lo) in enumerate(zip(cases, lean_outs)):
        res = calc_cit.min_tax_adjust(
            2025,
            sme=sme,
            net_income=base,
            income_add=0,
            income_deduct=0,
            credits=[{"code": "13W", "current": cred}],
        )
        dis = sum(x["금액"] for x in res["이월_미공제"])
        ext_out = f"{res['차감세액']},{res['공제감면세액_총계']},{dis}"
        cat, reason = classify_amt_mismatch(lo, ext_out)
        results.append(
            AuditCaseResult(
                case_index=idx,
                tool="upstage",
                domain="AMT",
                input_summary=f"corpBase={base}, sme={sme}, taxBefore={t}, floor={m}, credit={cred}",
                lean_output=lo,
                external_output=ext_out,
                category=cat,
                reason=reason,
            )
        )
    return _summarize("upstage", "AMT", results)


def audit_pchuri_capgains(
    pchuri_dir: Path,
    transfer_date: str = "2025-06-01",
    domain_label: str | None = None,
    n_cases: int = DEFAULT_CASES_PER_DOMAIN,
    seed: int = DEFAULT_SEED,
    lean_dir: Path | None = None,
) -> DomainAuditSummary:
    domain = domain_label or f"CAPGAINS ({transfer_date})"
    cases = _generate_capgains_cases(n_cases, seed)
    lean_lines = [
        f"CAPGAINS {s} {a} {h} {r} {1 if oh else 0} {1 if rm else 0}"
        for s, a, h, r, oh, rm in cases
    ]
    lean_outs = _run_lean_lines(lean_lines, lean_dir)

    payload: list[dict[str, Any]] = []
    for s, a, h, r, oh, rm in cases:
        acq_date = _acq_date_for_holding_years(transfer_date, h)
        res_start = "2010-01-01"
        res_end = f"{2010 + r:04d}-01-01"
        payload.append(
            {
                "sale": s,
                "acq": a,
                "acqDate": acq_date,
                "trDate": transfer_date,
                "resYears": r,
                "resStart": res_start,
                "resEnd": res_end,
                "oneHouse": oh,
                "isAdj": False if oh else rm,
            }
        )

    ext_outs = _run_pchuri_batch(pchuri_dir, payload)
    results: list[AuditCaseResult] = []
    for idx, ((s, a, h, r, oh, rm), lo, eo) in enumerate(zip(cases, lean_outs, ext_outs)):
        lean_tax = int(lo)
        if not eo["ok"]:
            cat, reason = classify_capgains_pchuri_mismatch(
                s, a, h, r, oh, rm, transfer_date, lean_tax, None, error_msg=eo["err"]
            )
            ext_out = f"ERROR: {eo['err']}"
        else:
            ext_tax = int(eo["tax"])
            cat, reason = classify_capgains_pchuri_mismatch(
                s, a, h, r, oh, rm, transfer_date, lean_tax, ext_tax
            )
            ext_out = str(ext_tax)
        results.append(
            AuditCaseResult(
                case_index=idx,
                tool="pchuri",
                domain=domain,
                input_summary=f"sale={s}, acq={a}, hold={h}, res={r}, 1H={oh}, regM={rm}, tr={transfer_date}",
                lean_output=str(lean_tax),
                external_output=ext_out,
                category=cat,
                reason=reason,
            )
        )
    return _summarize("pchuri", domain, results)


def run_external_audit(
    upstage_dir: Path | None = None,
    pchuri_dir: Path | None = None,
    cases_per_domain: int = DEFAULT_CASES_PER_DOMAIN,
    seed: int = DEFAULT_SEED,
    lean_dir: Path | None = None,
) -> ExternalAuditReport:
    """Run all configured external differential audits against the Lean 4 evaluator."""
    summaries: list[DomainAuditSummary] = []

    if upstage_dir is not None:
        server, calc_income, calc_cit = _load_upstage(upstage_dir)
        summaries.append(audit_upstage_settlement(calc_income, cases_per_domain, seed, lean_dir))
        summaries.append(audit_upstage_art62(server, cases_per_domain, seed, lean_dir))
        summaries.append(
            audit_upstage_capgains(
                server, "2025-06-01", "CAPGAINS (2025-06-01)", cases_per_domain, seed, lean_dir
            )
        )
        summaries.append(
            audit_upstage_capgains(
                server, "2026-06-01", "CAPGAINS (2026-06-01)", cases_per_domain, seed, lean_dir
            )
        )
        summaries.append(audit_upstage_amt(calc_cit, cases_per_domain, seed, lean_dir))

    if pchuri_dir is not None:
        summaries.append(
            audit_pchuri_capgains(
                pchuri_dir, "2025-06-01", "CAPGAINS (2025-06-01)", cases_per_domain, seed, lean_dir
            )
        )
        summaries.append(
            audit_pchuri_capgains(
                pchuri_dir, "2026-06-01", "CAPGAINS (2026-06-01)", cases_per_domain, seed, lean_dir
            )
        )

    return ExternalAuditReport(
        upstage_commit=_git_head_commit(upstage_dir),
        pchuri_commit=_git_head_commit(pchuri_dir),
        summaries=summaries,
    )


def _format_report_text(report: ExternalAuditReport) -> str:
    lines = [
        "External Korean Tax Calculator Audit (vs Lean 4 formalizelaw-kr-eval)",
        f"  UpstageAI commit: {report.upstage_commit or 'N/A'}",
        f"  pchuri commit:    {report.pchuri_commit or 'N/A'}",
        "",
    ]
    header = (
        f"{'Tool':<9} {'Domain':<22} {'Total':>5} {'Exact':>5} {'Norm10':>6} "
        f"{'Bug':>4} {'Outd':>4} {'Rnd':>4} {'Scope':>5}"
    )
    lines.append(header)
    lines.append("-" * len(header))
    for s in report.summaries:
        c = s.counts_by_category
        lines.append(
            f"{s.tool:<9} {s.domain:<22} {s.total:>5} {s.exact_matches:>5} {s.normalized_matches:>6} "
            f"{c[MismatchCategory.GENUINE_BUG]:>4} "
            f"{c[MismatchCategory.OUTDATED_PARAMETER]:>4} "
            f"{c[MismatchCategory.ROUNDING_DIFFERENCE]:>4} "
            f"{c[MismatchCategory.SCOPE_DIFFERENCE]:>5}"
        )
    return "\n".join(lines)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Differential audit of external Korean tax calculators vs Lean 4 evaluator."
    )
    parser.add_argument(
        "--upstage",
        type=Path,
        default=None,
        help="Path to cloned UpstageAI/korean-tax-calc-mcp repository",
    )
    parser.add_argument(
        "--pchuri",
        type=Path,
        default=None,
        help="Path to cloned pchuri/korean-capital-gains-tax-mcp repository",
    )
    parser.add_argument(
        "--cases",
        type=int,
        default=DEFAULT_CASES_PER_DOMAIN,
        help="Number of test vectors per domain (default: 150)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=DEFAULT_SEED,
        help="Deterministic PRNG seed",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit full structured JSON audit report",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    if args.upstage is None and args.pchuri is None:
        parser.error("At least one of --upstage or --pchuri must be provided.")
    if args.upstage is not None and not args.upstage.is_dir():
        parser.error(f"Upstage directory not found: {args.upstage}")
    if args.pchuri is not None and not args.pchuri.is_dir():
        parser.error(f"pchuri directory not found: {args.pchuri}")

    report = run_external_audit(
        upstage_dir=args.upstage,
        pchuri_dir=args.pchuri,
        cases_per_domain=args.cases,
        seed=args.seed,
    )
    if args.json:
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(_format_report_text(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
