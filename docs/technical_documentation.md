# Technical documentation

Reviewed November 30, 2026 against code `4ca217d`. See [rules and decisions](rules_and_decisions.md)
for policy details and [validation](validation_report.md) for evidence. Setup is maintained in the [root README](../README.md).

## 1. Purpose and delivered scope

ACME needs to turn incoming purchase requests into a feasible buying plan: what to buy, when to buy it,
and which certified factory should make it. The application supports a planner; it does not transmit real
purchase orders or simulate a human resolving every exception automatically.

The system contains a chronological rules engine, a React planner interface, a FastAPI backend, five historical
analyses, demand/load forecasting, read-only planning comparisons and scenario tools. Its six factories are
supplied in the private V5 dataset. All 100 MRP runs are used.

| Capability | Current implementation status |
|---|---|
| Buy plan, review backlog, manual decisions, exports | Available |
| Holds, production delays, factory switches, pull-forward, capacity and network views | Available |
| Demand/load forecast | Available; advisory only |
| Cost vs service and planner benchmark | Enabled read-only comparisons |
| Plan coverage and delay simulation | Separate available pages |
| Disruption drill | Enabled historical scenario comparison |
| Floating plain-English assistant | Available; broader interpretation requires OpenAI configuration |
| Additional data-health monitoring | Retained prototype; disabled by `features.experimental: false` |

Availability is not a statement that every manual acceptance case has passed.

## 2. Architecture and data flow

```mermaid
flowchart LR
    A[Private V5 CSVs] --> B[Loader and validation]
    B --> C[Chronological rules engine]
    C --> D[Automatic reference plan]
    D --> E[Replay saved planner decisions]
    E --> F[FastAPI and React app]
    F --> G[CSV and Excel exports]
    D --> H[Read-only comparisons and simulations]
    B --> I[Historical analyses and intake forecasts]
    I --> F
```

The automatic reference is cached. Saved decisions are stored separately in `outputs/overrides.json`;
replay recomputes subsequent demand and capacity rather than patching one displayed row. The reproducibility
runner builds an automatic plan independently of saved decisions and existing planner caches.

| Code area | Responsibility |
|---|---|
| `engine/data_loader.py` | Load nine tables and report input issues |
| `engine/calendar.py`, `engine/capacity.py` | Buying dates and proportional production-week reservations |
| `engine/planner.py`, `engine/rules/` | Demand intake, six-rule cascade, routing, quantities and backlog |
| `engine/overrides.py` | Validate and replay saved decisions |
| `engine/output.py`, `engine/accounting.py`, `engine/metrics.py` | Deliverables, accounting, rule checks and measures |
| `engine/pull_forward.py`, `sim/scenarios.py` | Earlier-purchase recommendations and what-if previews |
| `engine/forecast.py` | Past-only intake forecasts, load projections and retrospective evaluation |
| `engine/optimizer.py`, `engine/benchmark.py` | Rolling factory allocation and matched-population comparison |
| `engine/impact.py`, `engine/risk.py`, `engine/drill.py` | Coverage, assumed delay variation and closure scenarios |
| `api/main.py`, `api/plain_english.py` | HTTP endpoints and structured language interpretation |
| `frontend/src/` | Planner interface and scenario confirmations |
| `notebooks/trend_analysis.ipynb` | Five historical analyses |

## 3. Inputs and outputs

The nine input filenames, row counts and reference hashes are in [data_manifest.json](../data_manifest.json).
The primary inputs are PR quantities/dates/customer IDs, run dates, article defaults, factory capacities,
article-factory certification and sales-order backing/value. The supplied assigned factories form a reference
baseline; they are not mandatory final assignments for our engine.

`fact_factory_utilization.units_consumed` is a supplied run-load reference. It is not added as an independent
existing-commitment layer on top of the same PRs. Operational reservations are rebuilt from the engine's
committed assignments; baseline comparisons rebuild the supplied assignments using the same production allocation.

The generated suggestions table contains purchase recommendations, not evidence of a real supplier transaction:
`suggestion_id`, `run_id`, `article_id`, `market_destination`, `consolidated_qty`, `suggested_rdd`,
`assigned_factory`, `is_piggyback_applied`, and `piggyback_source_window`. Detailed outputs preserve member PRs,
reasons, lead-time sources and production reservations. Production cost is quantity × article unit cost × assigned-factory cost multiplier; it is not calculated from manufacturing duration. Output files and reproduction metadata are listed in the root README.

## 4. Planning workflow

Process runs in `week_number` order. Only received PRs are visible. Bring forward open demand, preserve earlier
confirmed purchases in the ledger, apply eligibility and last-chance handling, calculate release dates, group
compatible requests, check quantities, choose certified factories, and reserve feasible purchases.

Formal purchases use the configured MID/EOM calendar and matching run-log PO dates. Intermediate runs show
read-only drafts. Drafts do not commit purchases or reserve capacity. Unresolved or overdue exceptions remain
visible in subsequent runs and require a planner decision; they are not automatically converted into late purchases.

Production begins at formal PO execution. Calendar-day manufacturing duration defines completion;
quantity is allocated proportionally over weekdays within `[start, completion)`. Every affected factory-week
includes earlier reservations and the proposed lot. The 85% threshold guides routing; 100% is the hard ceiling.
The [rules record](rules_and_decisions.md) defines quantity exceptions, priorities and remaining team defaults.

## 5. Forecasting

The target is eligible PR intake per primary factory per week, with a **17-week** horizon. Inputs use past
known demand and buying-stage metadata assumed available in advance. Actual future intake is for retrospective
evaluation only. Forecasts create no purchases and reserve no operational capacity.

Eight methods are implemented: stage average (configured default), seasonal naive, four-week moving average,
Extra Trees, Random Forest, XGBoost, histogram gradient boosting and SARIMAX. Tree methods learn a correction
to the stage baseline. SARIMAX uses AR(1) with stage regressors; it is not a fitted 52-week seasonal ARIMA model.
With only 100 weeks, evidence for repeated annual seasonality is limited.

Evaluation uses complete, past-only 17-week selection horizons at origins 40, 44, 48, 52, 56, 60 and 64;
weeks 84–100 are held out for a forecast from week 83. Models share targets and WAPE. Incomplete evaluations,
fit failures and fallbacks must be visible. Do not tune on the final period and then describe its winner as unseen.
Historical numerical results remain dated in the archive; they were not rerun for this documentation update.

Ranges use the method's available past errors; short-history assumptions are labelled. Nominal P10–P90 coverage
is not guaranteed. Adding marginal bounds across factories produces a scenario, not a calibrated network interval.
The page's method selector is a preview; decision warnings use configured `forecast.model`.

The load view covers **four future buying windows**, distinct from the intake horizon. It separates committed
purchases, known-open demand pressure and estimated future demand. Pressure may exceed capacity; committed purchases
may not. Hypothetical forecast production cannot start before forecast intake or an available buying date.

## 6. Optimizer and benchmark

The rule engine follows the primary/backup chain. The rolling optimizer considers all certified factories
jointly **within each formal buying window**, while preserving prior commitments. It inherits the shared
eligibility, timing, grouping and quantity checks. It does not optimize all future windows in one solve.

Priority admission comes before preferences. Once admission is fixed, the slider trades normalized production
cost against planned late units: 0 emphasizes cost, 1 emphasizes planned service. It is not an observed delivery
probability or a profit calculation. Time limits, conservative quantity partitions and fallback routing mean a
solution must not be described as a globally optimal six-rule plan.

The benchmark compares the supplied assignments, rules and optimizer on the same eligible population, including
unbought demand. Settings are selected from earlier seasons before later demand is processed. Supplied assignments
use their intake run's PO date, including weekly dates; rules and optimizer use formal MID/EOM dates. This timing
difference and baseline overloads must be disclosed. More purchases can increase total spending even when unit cost falls.

## 7. Coverage, delay and closure scenarios

**Plan coverage** reports historical automatic on-time, late and unbought units. It excludes live manual scenarios
and does not claim observed deliveries. Its population differs from the optimizer benchmark, so percentages from
the two pages must not be compared without checking denominators. The UI no longer displays the $21 exposure estimate;
a legacy price parameter remains in the backend and is not an actual loss model.

**Delay simulation** varies planned manufacturing and transit times with assumed triangular variation. Defaults:
20,000 draws per factory, seed 7, maximum earlier 25% and maximum later 50% of each published lead-time range's width.
The output is an estimated on-time share under those assumptions, not a calibrated forecast of actual delivery outcomes.
Sales value at risk is the sum of PR-linked net sales value multiplied by simulated late probability; it is not a loss.

**Disruption drill** compares normal/disrupted rules and optimizer plans for a chosen inclusive closure period.
Each closed weekday removes one fifth of that production week's capacity. The weekly model assumes the closure
is known from the start; it is not a live mid-production rescheduling system. Drill state persists during page navigation,
but browser refresh/server restart persistence is not promised. A new drill can take several minutes.

## 8. Assistant and boundaries

Familiar delay wording is parsed locally. Other questions use the configured OpenAI Responses API to propose
one production delay, customer hold, lot factory switch, closure drill, or allowlisted analysis page. Customer and
lot references are resolved against local data. Ambiguous or missing inputs require clarification.

The model does not calculate the plan or directly apply purchases. Interpretation requires confirmation; holds
and switches then use the existing preview and separate Apply action. Closure questions prepare the drill form;
the planner starts the drill. Only the typed question, interpretation instructions and factory IDs/countries are
sent for language interpretation, not complete client tables. Typed customer details are still sent as part of the question.
API eligibility, billing and live model availability are external requirements, separate from core reproducibility.

The application uses synthetic planning data, has no observed-delivery training labels, no storage-cost model,
no real supplier submission, and no automatic human exception-resolution simulation. Refer to validation for what
was actually checked; implementation alone is not acceptance evidence.
