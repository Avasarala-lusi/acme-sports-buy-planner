# Acme Sports Buy Planner

Acme Sports sells footwear and apparel but owns no factories. Every week it must decide which purchase requests to buy, when, in what quantity, and at which of six contract factories, with lead times of two to four months. Firm demand is higher than total factory capacity in 59 of 131 delivery weeks, so not everything can be bought on time.

This project is a planning engine, web app and AI agent that makes those decisions and explains each one. It applies the client's six buying rules, never overloads a factory automatically, and sends purchases that don't fit to a human planner. All planning data is synthetic.

![Buy plan page showing lots to buy, units, production cost and on-time share for one buying run](docs/images/buy-plan.png)

## Results

| Measure | Result |
|---|---|
| Purchase requests replayed | 25,141 (17.55M units) across 100 weekly runs |
| Requests traced to exactly one outcome | 100% |
| Factory-weeks pushed above 100% capacity by automatic purchases | 0 |
| Demand forecast error (WAPE) on the final held-out period | 22.5%, the lowest of eight methods compared |
| Eligible units planned on time | 38.8% with the rule engine, 44.3% with the optimizer |
| Production cost per unit bought | $89.55 with the rule engine, $86.44 with the optimizer |
| AI agent answers correct, on weeks not used for tuning | 152 of 153, at 1.8 s and about $0.0001 each ([how it was tested](evals/README.md)) |
| Automated tests | 203, run on every push |

The optimizer's gain has a price: it buys 12% more units, raises total production spending from $580.5M to $628.2M, and places 59% of units at backup factories, up from 11.5%. On the two later seasons that were not used to tune it, on-time units rose from 33.6% to 36.6%. It is a read-only comparison and does not change the plan. The [project handbook](docs/handbook/Acme_Sports_Buy_Planner_Handbook.pdf) covers the method and limitations.

## A closer look

**Ask the plan a question.** The agent picks from 14 planning tools, so the engine calculates the numbers and the model explains them. Each claim links to the result behind it. It can prepare a change, but only a planner can approve and save it.

![Planning assistant explaining why a lot moved to Indonesia and what would happen if that factory closed, with two pieces of evidence](docs/images/planning-agent.png)

**Every purchase comes with its reasons.** Here the primary factory would have passed the 85% threshold, so the engine moved the lot to a certified backup and warned that it would arrive one day late.

<img src="docs/images/purchase-explanation.png" alt="Explanation panel for one purchase, listing each rule applied, the factory choice and two lateness warnings" width="480">

**Factory load stays within the limit.** Planned weekly load for all six factories, against the 85% backup threshold and the 100% ceiling.

![Line chart of weekly load for six factories, all at or below the 100% limit](docs/images/capacity.png)

**Built with:** Python, pandas, FastAPI, XGBoost, OpenAI Responses API, React and TypeScript.

## Capabilities

- **Rule engine (`engine/`):** Applies all six buy-plan rules, factory certification, and rolling weekly capacity constraints with lot-level explanations. Purchases commit in configured MID/EOM buying runs (46 buying runs across 100 weekly MRP runs); intervening weeks show read-only drafts of the next buying window. Capacity checks always include the proposed lot, and lots that fit no certified factory are routed to planner review.
- **Planner web app (`frontend/`):** Five sections (Plan, Scenarios, Capacity, Forecast, Optimizer) covering an interactive buy plan with rule explanations and Go/No-Go decisions, what-if scenario previews, pull-forward recommendations, capacity charts, demand and load forecasting, factory network map, plan coverage, optimizer/benchmark comparisons, delay simulation, disruption drills, exports, and validation checks.
- **What-if scenarios (`sim/`):** Preview customer holds (with MOQ/MPQ recovery checks), fixed production delays, and certified factory switches without mutating the baseline plan.
- **Manual Go/No-Go decisions:** Saved changes persist in `outputs/overrides.json` and replay chronologically across subsequent demand and capacity. Hold and Delay apply to one buying window; No-Go cancels selected PRs until reverted. Approvals and last-chance priority never bypass the 100% capacity ceiling.
- **Pull-forward analysis:** Capacity-driven recommendations across the next four buying windows, evaluated sequentially on a shared capacity ledger with MOQ, MPQ, and certification checks.
- **Demand and load forecast:** 17-week intake forecasts across eight methods with past-only backtesting, calibration ranges, and four-window factory load warnings alongside purchase decisions. Forecasts are advisory and never create purchases or reserve capacity.
- **Plan coverage, optimizer, and simulations:**
  - **Plan coverage:** Compares planned on-time, late, and unbought demand against the reference assignments by market, product line, article, factory, and customer.
  - **Cost vs service & Benchmark:** Read-only chronological rolling optimizer that fixes priority admissions before trading production cost against planned on-time service across all certified factories, evaluated on out-of-sample seasons.
  - **Delay simulation:** Monte Carlo lead-time variation simulation (20,000 draws per factory, adjustable early/late range shares) for automatic purchases.
  - **Disruption drill:** Compares the rule engine and rolling optimizer across a historical factory closure (each closed weekday removes one fifth of that week's capacity).
- **Planning agent (`agent/`):** Answers questions about the plan, runs what-if scenarios and prepares changes using 14 tools over the engine. Numbers in an answer are checked against the tool results, sent back once for correction if they do not match, and flagged in the app if they still do not.
- **Trend notebook (`notebooks/trend_analysis.ipynb`):** Five 100-week analyses covering seasonal demand, factory utilization and backup triggers, pull-forward opportunities, forecast vs. confirmed-order coverage, and sales value by market and credit rating.

## Documentation

| Guide | Contents |
|---|---|
| [Documentation index](docs/README.md) | Overview and navigation across project documentation |
| [Technical documentation](docs/technical_documentation.md) | Architecture, planning workflow, forecasting, optimizer, and system boundaries |
| [Planner user guide](docs/planner_user_guide.md) | App walkthrough, review decisions, scenarios, assistant, and exports |
| [Rules and decisions](docs/rules_and_decisions.md) | Business rules, configuration parameters, and modeling conventions |
| [Validation report](docs/validation_report.md) | Automated verification, accounting checks, and test results |

## Setup

Requires **Python 3.12** and **Node.js 20+**. On macOS, install the OpenMP runtime for XGBoost first: `brew install libomp`.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-lock.txt
python -m pip check
```

On Windows, create the environment with `py -3.12 -m venv .venv` and activate with `.venv\Scripts\activate` (Command Prompt) or `.venv\Scripts\Activate.ps1` (PowerShell). `requirements-lock.txt` pins exact reference versions; `requirements.txt` lists minimum supported ranges.

Build the frontend from the repository root:

```bash
cd frontend
npm ci
npm run build
cd ..
```

## Input data verification

The nine data-v5 input CSVs are included in `data/raw/` (committed for the course submission):

| File | Expected rows |
|---|---:|
| `dim_factory_master.csv` | 6 |
| `dim_factory_article_matrix.csv` | 240 |
| `dim_article_master.csv` | 40 |
| `dim_customer_master.csv` | 67 |
| `fact_mrp_run_log.csv` | 100 |
| `fact_purchase_requisitions.csv` | 25,141 |
| `fact_factory_utilization.csv` | 600 |
| `fact_sales_orders.csv` | 17,845 |
| `fact_buy_plan_suggestions.csv` | 0 (header-only template) |

Verify file integrity and row counts against `data_manifest.json`:

```bash
python scripts/verify_inputs.py
```

Expected output: `Input verification PASSED: all 9 CSV files match the reference hashes and row counts.`

## Reproducing the automatic plan and running tests

From the repository root with the virtual environment activated:

```bash
python scripts/reproduce_plan.py
python -m pytest
```

`scripts/reproduce_plan.py` verifies the inputs, rebuilds all 100 runs in a fresh temporary cache (ignoring `outputs/overrides.json`), and writes deliverables to `outputs/reproduction/`:

| Output | Purpose |
|---|---|
| `fact_buy_plan_suggestions.csv` | Committed automatic purchase recommendations |
| `buy_plan_lot_details.csv` | Lot decisions, capacity figures, and rule explanations |
| `pr_outcomes.csv` | Final outcome for every PR |
| `capacity_ledger.csv` | Reserved capacity by factory and production week |
| `comparison_vs_as_is.csv` | Automatic-plan KPIs versus supplied reference assignments |
| `accounting_report.json` | Complete accounting and rule-violation checks |
| `config_used.yaml` | Exact planning configuration used |
| `reproduction_info.json` | Git commit, environment versions, input hashes, and check results |

### Running the trend notebook

Register the environment as a Jupyter kernel and run from `notebooks/`:

```bash
python -m ipykernel install --user --name acme-buy --display-name "ACME Buy Planner (Python 3.12)"
cd notebooks
jupyter notebook trend_analysis.ipynb
```

To execute a non-destructive copy from the command line:

```bash
cd notebooks
jupyter nbconvert --to notebook --execute trend_analysis.ipynb \
  --ExecutePreprocessor.kernel_name=acme-buy \
  --ExecutePreprocessor.timeout=600 \
  --output trend_analysis.executed.ipynb \
  --output-dir ../outputs/reproduction
cd ..
```

## Starting the application

```bash
python -m uvicorn api.main:app --port 8000
```

Open **http://localhost:8000/ui** (or check **http://localhost:8000/health**). For frontend development with live reload, run `cd frontend && npm run dev` in a second terminal and open **http://localhost:5173**.

- Saved manual decisions live in `outputs/overrides.json`. To start a clean automatic-only UI session, stop the API, back up or remove `outputs/overrides.json`, and restart.
- The API caches the automatic plan in `outputs/`. Optimizer and benchmark replays evaluate five weights and can take 15–25 minutes on a cold cache; completed weights are cached automatically.
- Delay simulations use 20,000 draws per factory with seed `7`; tree forecast models use `random_state=0`.

## Planning agent configuration (optional)

The planning engine, forecasts and simulations work without an API key. The agent needs an OpenAI key:

1. Copy `.env.example` to `.env` in the repository root.
2. Set `OPENAI_API_KEY`, `OPENAI_MODEL`, and optionally `OPENAI_PROJECT_ID`.
3. Restart the API server.

The question, recent messages and the plan results needed to answer it (such as lots, customers and costs) are sent to OpenAI, with response storage turned off. The data in this repository is synthetic; review this before using real data. Run the mocked tests with `pytest -q tests/test_agent.py`, and see [evals/README.md](evals/README.md) for the paid accuracy test.

## Running it in a container

The container has the plan already calculated, so it starts in seconds. It runs in demo mode: each visitor's changes are private and temporary, AI questions are limited per visitor and per day, and the slow disruption drill is turned off.

```bash
docker build -t buy-planner .
docker run --rm --memory 2g -p 8080:8080 buy-planner
```

Open **http://localhost:8080**. To turn on the agent, pass `OPENAI_API_KEY` and `OPENAI_MODEL` as environment variables. `DEMO_DAILY_QUESTIONS` (200) and `DEMO_VISITOR_QUESTIONS` (20) set the limits. The counts reset when the server restarts, so also set a spending limit on the OpenAI project.

After changing the engine, settings or input data, run `python scripts/prepare_demo.py --save` to refresh the stored optimizer result; the build stops if it is out of date.

## Troubleshooting

| Symptom | Fix |
|---|---|
| App looks out of date or `/ui` is missing | Run `cd frontend && npm ci && npm run build`, restart the API, and hard-refresh |
| Input verification fails | Confirm all nine CSVs in `data/raw/` match `data_manifest.json` hashes and row counts |
| Notebook cannot import `engine` | Launch Jupyter from `notebooks/` and select the `acme-buy` kernel |
| XGBoost fails to load on macOS | Install OpenMP via `brew install libomp` |
| Port 8000 is already in use | Use `--port 8001` and set `API_PROXY_TARGET=http://localhost:8001` in `frontend/.env` for dev mode |
| Invalid HTTP request error | Use `http://localhost:8000/ui` rather than `https://` |

## Repository layout

| Path | Contents |
|---|---|
| `config/` | `thresholds.yaml`: business rules, thresholds, and feature settings |
| `engine/` | Data loader, rule cascade, capacity ledger, planner, accounting, metrics, pull-forward, forecast, optimizer, benchmark, risk, drill, and output writers |
| `sim/` | What-if scenario simulations |
| `agent/` | Planning agent: tools, model loop and answer checks |
| `evals/` | 51-question accuracy test for the agent, with results |
| `api/` | FastAPI service |
| `frontend/` | React + TypeScript web application (see [frontend/README.md](frontend/README.md)) |
| `notebooks/` | Five-part 100-week trend analysis notebook |
| `Dockerfile`, `.github/` | Container for the live demo, and the checks that run on every push |
| `scripts/` | CLI scripts for input verification, plan execution, and clean reproduction |
| `tests/` | Automated unit, integration, and API test suite |
| `docs/` | System, planner, policy, and validation documentation |
| `data/raw/` | Synthetic input CSVs (included in Git) |
| `outputs/` | Generated artifacts (excluded from Git) |

## Team

Akshay Revankar · Lusi Zhang · Dilip Nallamasa
