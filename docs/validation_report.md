# Validation Report

This document summarizes the automated verification checks, accounting invariants, and comparison methodology for the Acme Sports Buy Planner. Reproduction commands live in the [root README](../README.md).

## 1. Automated Verification Suite

The test suite verifies both synthetic edge cases (independent of local CSVs) and full 100-week integration behavior:

| Area | Test module(s) | What is verified |
|---|---|---|
| Input integrity | `scripts/verify_inputs.py`, `tests/test_data_loader.py` | SHA-256 hashes, row counts, schema normalization, and input findings across all 9 CSVs |
| Core rules & edge cases | `tests/test_rules.py`, `tests/test_business_rules.py` | MID/EOM calendar, business-day capacity weighting, fractional lead times, priority order, 15-day RDD grouping, MOQ/MPQ, piggyback, hard-ceiling enforcement, and override replay |
| Full 100-week plan | `tests/test_planner.py`, `tests/test_review_backlog.py` | Complete PR accounting, zero rule violations, draft isolation, hard-ceiling compliance, and backlog visibility |
| Overrides & scenarios | `tests/test_overrides.py`, `tests/test_scenarios.py` | Reversible Go/No-Go/Delay decisions, customer holds with MOQ/MPQ checks, delays, and certified factory swaps |
| Forecasting | `tests/test_forecast.py`, `tests/test_forecast_workflow.py` | Zero look-ahead leakage, 8-method backtesting, seasonality checks, and advisory load warnings |
| Optimizer, coverage, risk & drills | `tests/test_optimizer_release.py`, `tests/test_impact.py`, `tests/test_risk_release.py`, `tests/test_drill.py` | Lexicographic priority admission, tuning/test split, firm-demand coverage, adjustable delay distributions, and partial/full factory closures |
| API & assistant | `tests/test_api.py`, `tests/test_agent.py`, `tests/test_demo.py` | HTTP contract, CSV/XLSX exports, agent tools, answer checks and approval rules with a mocked model, demo visitor separation and question limits, and validation errors |

## 2. Full-Plan Accounting Invariants

Every full automatic plan run (`scripts/reproduce_plan.py`) executes `accounting_report()` and `rule_violations()` across all **25,141 PRs (17,554,643 units)** and requires all eight invariants to pass with **0 rule violations**:

1. Every PR seen has exactly one final outcome.
2. No PR appears in more than one bought lot.
3. Bought PRs match committed purchase lots exactly.
4. All outstanding exceptions have visible review rows in the active run.
5. Purchases commit exclusively in configured MID/EOM buying runs.
6. Every factory production week respects the 100% hard capacity ceiling.
7. Total units reconcile across all outcomes with zero loss or double-counting.
8. Every lot's consolidated quantity equals the sum of its member PR quantities.

### Reference Automatic-Plan Outcome Breakdown

| Final outcome | PRs | Units |
|---|---:|---:|
| `BOUGHT` | 8,335 | 6,481,756 |
| `PLANNER_REVIEW` | 8,630 | 5,654,877 |
| `FUTURE_FORECAST` | 6,416 | 4,336,027 |
| `OPEN` | 1,686 | 1,052,852 |
| `UNRESOLVED_MOQ` | 29 | 5,383 |
| `UNRESOLVED_MPQ` | 45 | 23,748 |
| **Total** | **25,141** | **17,554,643** |

## 3. Analytical & Benchmark Evaluation Standards

When comparing planning policies, forecasts, or scenarios:

- **Population consistency:** Eligible units always decompose cleanly as `on-time planned + late planned + unbought`. Plan coverage and optimizer benchmark use distinct populations (firm demand vs. all confirmation-eligible demand) and should not be compared without matching denominators.
- **Timing transparency:** Reference baseline assignments start on their intake run's weekly PO date, whereas the rule engine and rolling optimizer commit on formal MID/EOM dates; both are evaluated on identical business-day production ledgers.
- **Out-of-sample discipline:** Forecast model selection uses complete past-only rolling origins (weeks 40–64) with weeks 84–100 held out; optimizer weight selection uses tuning seasons (`FW25`, `SS26`) only with out-of-sample reporting on `FW26` and `SS27`.
- **Simulation interpretation:** Delay simulation and disruption drill metrics reflect scenario assumptions rather than observed historical delivery logs.
