# Technical Documentation

See [rules and decisions](rules_and_decisions.md) for planning policies, [validation report](validation_report.md) for verification results, and the [root README](../README.md) for setup and reproduction commands.

## 1. Purpose and Scope

The Acme Sports Buy Planner converts incoming weekly MRP purchase requisitions into feasible buying recommendations: what to buy, when to buy it, and which certified factory should produce it. It provides decision support for planners; it does not transmit live purchase orders to ERP systems.

The application comprises a chronological rule engine, a FastAPI service, a React web interface, a five-analysis historical notebook, demand and load forecasting, read-only optimization and benchmark comparisons, scenario tools, and an optional AI planning agent across all 100 MRP runs and six factories.

## 2. Architecture and Data Flow

```mermaid
flowchart LR
    A[Input CSVs] --> B[Loader & Validation]
    B --> C[Chronological Rule Engine]
    C --> D[Automatic Reference Plan]
    D --> E[Replay Saved Planner Decisions]
    E --> F[FastAPI & React App]
    F --> G[CSV & Excel Exports]
    D --> H[Optimizer, Benchmark & Simulations]
    B --> I[Historical Analyses & Forecasts]
    I --> F
```

The automatic reference plan is cached in `outputs/`. Saved planner overrides live separately in `outputs/overrides.json` and trigger a chronological replay across subsequent runs rather than patching individual rows. `scripts/reproduce_plan.py` always runs in a clean temporary cache without reading overrides.

| Module | Responsibility |
|---|---|
| `engine/data_loader.py` | Load the nine CSV tables and record input validation findings |
| `engine/calendar.py`, `engine/capacity.py` | Buying windows and business-day-weighted capacity reservations |
| `engine/planner.py`, `engine/rules/` | Chronological demand intake, six-rule cascade, routing, quantities, and review backlog |
| `engine/overrides.py` | Validate, persist, and replay manual planner decisions |
| `engine/output.py`, `engine/accounting.py`, `engine/metrics.py` | Deliverable writers, accounting checks, rule validation, and baseline KPIs |
| `engine/pull_forward.py`, `sim/scenarios.py` | Capacity-driven pull-forward recommendations and what-if scenario previews |
| `engine/forecast.py` | Past-only intake forecasts, four-window load projections, seasonality tests, and backtesting |
| `engine/optimizer.py`, `engine/benchmark.py` | Per-window rolling MILP factory assignment and matched-population benchmark |
| `engine/impact.py`, `engine/risk.py`, `engine/drill.py` | Plan coverage, Monte Carlo delay simulation, and factory-closure drills |
| `api/main.py` | HTTP endpoints |
| `agent/tools.py`, `agent/loop.py` | Planning agent tools, model loop and answer checks |
| `evals/` | Agent accuracy test |
| `frontend/src/` | Planner web interface |
| `notebooks/trend_analysis.ipynb` | Five 100-week historical analyses |

## 3. Inputs and Outputs

Input filenames, row counts, and SHA-256 reference fingerprints are tracked in [data_manifest.json](../data_manifest.json). Primary inputs include PR quantities/dates/customers, MRP run logs, article master attributes, factory capacities/lead-time ranges, article-factory certification, and sales orders.

`fact_factory_utilization.units_consumed` serves as a static run-load reference and is not layered on top of PR reservations; operational capacity is rebuilt solely from committed engine assignments, and baseline comparisons rebuild supplied assignments under the same allocation method.

The core output table (`fact_buy_plan_suggestions.csv`) contains committed purchase recommendations with columns:
`suggestion_id`, `run_id`, `article_id`, `market_destination`, `consolidated_qty`, `suggested_rdd`, `assigned_factory`, `is_piggyback_applied`, and `piggyback_source_window`.
Detailed outputs preserve member PRs, rule reasons, lead-time sources, and weekly capacity reservations. Production cost is computed as `quantity × article unit cost × assigned factory cost multiplier`.

## 4. Planning Workflow

Runs are processed in `week_number` order using only PRs received by that run:

1. Carry forward open demand and retain prior committed reservations in the rolling ledger.
2. Apply wholesale confirmation exclusion (Rule 5) and last-chance handling (Rule 6) on arrival.
3. Calculate release dates and filter due demand for the current buying window (Rule 1).
4. Group compatible article-market PRs within a strict 15-day RDD span (Rule 2).
5. Evaluate MOQ (Rule 3) and apply automatic piggyback within the 5% tolerance (Rule 4).
6. Route each lot through certified factories using projected load against the 85% threshold and 100% hard ceiling.
7. Verify category/factory MPQ (Rule 3 + Rule 4) and reserve feasible purchases in buying runs.

Formal purchases commit only in MID/EOM buying runs. Intermediate weeks generate read-only drafts that reserve no capacity. Unresolved or overdue exceptions remain visible in subsequent runs for planner review.

## 5. Forecasting

Forecasts target weekly eligible PR intake per primary factory over a **17-week** horizon using past-only demand and buying-stage metadata. Forecasts are advisory and never create purchases or reserve capacity.

Eight methods share the same live and backtest pipeline: stage average (`stage_seasonal`, default), seasonal naive, 4-week moving average, Extra Trees, Random Forest, XGBoost, Histogram Gradient Boosting, and SARIMAX (AR(1) with stage regressors). Tree models predict corrections relative to the stage baseline.

Backtesting evaluates complete past-only 17-week horizons at origins 40, 44, 48, 52, 56, 60, and 64, holding out weeks 84–100 from week 83. Uncertainty ranges (P10–P90) are calibrated from each model's historical forecast errors, with explicit fallback status when history is short.

The load view spans **four future buying windows**, separating committed purchases, known-open demand pressure, and forecasted pressure. Hypothetical forecast production starts no earlier than the predicted intake date and next available buying window.

## 6. Optimizer and Benchmark

While the rule engine walks the primary/backup chain sequentially, the rolling optimizer (`RollingOptimizer`) assigns all certified factories jointly **within each formal buying window** while preserving prior commitments and shared eligibility, grouping, MOQ, and MPQ rules.

Within each window, lexicographic MILP blocks fix purchase admissions in strict priority order before optimizing factory selection across a normalized trade-off between production cost (`weight = 0`) and planned late units (`weight = 1`), with primary factory preference as a final tie-break.

The benchmark compares supplied assignments, the rule engine, and the rolling optimizer on the same eligible PR population (including unbought demand). Weight selection uses tuning seasons (`FW25`, `SS26`) only and reports out-of-sample performance on `FW26` and `SS27`. Supplied assignments start on their intake run's weekly PO date, whereas rules and optimizer use formal MID/EOM buying dates.

## 7. Plan Coverage, Delay Simulation, and Disruption Drill

- **Plan coverage (`engine/impact.py`):** Summarizes historical automatic on-time, late, and unbought firm demand against the supplied reference baseline across markets, product lines, channels, customers, factories, and articles.
- **Delay simulation (`engine/risk.py`):** Perturbs planned manufacturing and transit lead times using triangular variation (20,000 draws/factory, seed `7`, default bounds −25% / +50% of published range width) to estimate on-time probability and probability-weighted sales value at risk.
- **Disruption drill (`engine/drill.py`):** Replays both the rule engine and rolling optimizer over a chosen inclusive factory-closure period, reducing weekly capacity by one fifth per closed weekday. Session state persists across in-app navigation during a run.

## 8. Planning Agent and System Boundaries

The optional agent (`POST /agent/ask`) uses the OpenAI Responses API to choose among 14 tools that read the plan or run a scenario. Tool results become numbered evidence. Numbers in the answer are compared with that evidence; a mismatch is sent back to the model once and then flagged in the app. `propose_change` validates and prepares one change but cannot save it: the web app calls the existing decision endpoints only after a planner approves. Questions, recent messages and tool results are sent to OpenAI with `store: false`. Accuracy results are in [evals/README.md](../evals/README.md).

Customer names and lot IDs are resolved locally against the selected run. The model never computes plan numbers or saves decisions; every proposal requires explicit planner approval.

Key system boundaries: the model operates on synthetic planning data without observed delivery-date labels, inventory holding-cost curves, live ERP order transmission, or automated human exception resolution.
