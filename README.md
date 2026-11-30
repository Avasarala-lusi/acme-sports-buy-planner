# Acme Sports Buy Planner

Team Vantage (University at Buffalo) × Globant. A buy-planning engine and app for the Acme Sports
supply-chain challenge: weekly visibility, MID/EOM purchases. Runs on the client's data v5.

## Current capabilities
- **Rule engine:** the six buy-plan rules, factory certification and capacity, with a reason for every lot.
  Purchases are committed in configured MID/EOM buying runs; intervening weeks preview the next window.
  Capacity is checked with each new lot included, and lots that fit no certified factory go to planner review.
  Under the provisional calendar there are 46 buying runs in the 100 MRP runs.
  Exact cutoff-to-PO dates remain configurable assumptions, not a newly confirmed client calendar.
- **Web app** (`frontend/`): buy plan with rule explanations and Go/No-Go decisions, what-if scenarios, pull-forward, capacity, demand and load forecast, factory network map, export and data checks.
- **What-if scenarios:** hold a customer, check minimums, delay production, switch factories.
- **Go/No-Go decisions:** saved changes replay later demand and capacity. Hold/Delay applies to one window;
  No-Go cancels selected PRs. Approvals and last-chance status never bypass the 100% ceiling.
- **Pull-forward analysis:** capacity-driven, across the next four buying windows; moves are tested together on one ledger with MOQ and MPQ checks.
- **Demand and load forecast:** 17-week intake estimates with explicit fallback/range status; saved-decision load and four-window pressure warnings beside purchase decisions. Eight methods run under past-only tests with a separate final period. Forecasts do not create purchases or reserve capacity.
- **Plan coverage:** simulated on-time, late and unbought demand by market, product line, article, factory and customer. Report these together; this page does not present an assumed $21/unit loss.
- **Trend notebook** (`notebooks/trend_analysis.ipynb`): the five required analyses over 100 weeks: seasonal demand, factory utilisation and backup triggers, pull-forward opportunities, forecast vs confirmed-order coverage, and sales value by market and credit rating.
- **Validation:** accounting and rule checks, automated scenario coverage, and baseline evaluation. See the [validation report](docs/validation_report.md) for recorded results and manual acceptance checks still pending.
- **Documentation:** start with the [documentation index](docs/README.md): current system design, planner instructions, rules/decisions and validation evidence. Older examples and releases are clearly archived.

## Planning comparisons and simulations

Current rule configuration: [config/thresholds.yaml](config/thresholds.yaml); policy status: [rules and decisions](docs/rules_and_decisions.md). Archived examples and numerical comparisons are historical and must be reviewed or regenerated before reuse. `suggested_rdd` is the single proposed arrival date.

Cost/service planning and planner benchmark use a read-only chronological replay: client priority and quantity/
capacity checks come before cost versus planned on-time service. They compare the full eligible population,
with earlier-period setting selection and separately reported later results. They do not change saved purchases.
See [current technical documentation](docs/technical_documentation.md#6-optimizer-and-benchmark) and the [validation report](docs/validation_report.md) for scope and dated evidence.

Under **Optimise**, **Delay simulation** reports the estimated on-time share under adjustable
early/late lead-time assumptions for purchases in the automatic plan. These are simulated estimates, not measured
delivery probabilities. **Disruption drill** compares the rule engine and rolling optimizer with and
without a factory closure. Each closed weekday removes one fifth of the affected week's capacity. A new
drill replays the supplied history and can take several minutes. Data-health extensions remain disabled.

## Documentation

Start with the [documentation index](docs/README.md), then choose the guide you need:

| Guide | Contents |
|---|---|
| [Technical documentation](docs/technical_documentation.md) | Architecture, planning workflow, forecasts, optimizer and limitations |
| [Planner user guide](docs/planner_user_guide.md) | Pages, review decisions, scenarios, assistant and exports |
| [Rules and decisions](docs/rules_and_decisions.md) | Client requirements, team defaults and remaining policy choices |
| [Validation report](docs/validation_report.md) | Executed checks, evidence, dated results and pending acceptance work |

Earlier releases, worked examples and original checklists are preserved in the [archive](docs/archive/README.md).
They are not current instructions. A feature being implemented does not mean every acceptance check has passed.
Setup and reproducibility commands are maintained below rather than duplicated across the guides.

## Set up from a fresh clone

Requires **Python 3.12** and **Node.js 20+**. The reference environment is macOS arm64,
Python **3.12.15**, Node **26.12.0**, npm **11.20.0**. Windows/Linux installation has not
been independently validated. On macOS, install the OpenMP runtime for XGBoost first:
`brew install libomp`.

```bash
git clone --branch main https://github.com/AkshayRevankarDev/acme-sports-buy-copilot.git
cd acme-sports-buy-copilot
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-lock.txt
python -m pip check
```

On Windows, use `py -3.12 -m venv .venv`, then activate with `.venv\Scripts\activate`
in Command Prompt or `.venv\Scripts\Activate.ps1` in PowerShell. Continue using `python`
for subsequent Python commands. The lock file pins the reference environment's project
dependencies; other operating systems may install additional platform-specific dependencies.
`requirements.txt` records supported ranges, rather than the exact reference versions.

From the repository root, build the frontend using its committed lock file:

```bash
cd frontend
npm ci
npm run build
cd ..
```

The frontend build is not committed. Rebuild after pulling frontend changes.

## Obtain and verify the private data

Obtain the matching V5 dataset through the authorized client/team channel; repository access
alone does not provide the data. Place these nine CSVs directly in `data/raw/`:

| File | Reference data rows |
|---|---:|
| `dim_factory_master.csv` | 6 |
| `dim_factory_article_matrix.csv` | 240 |
| `dim_article_master.csv` | 40 |
| `dim_customer_master.csv` | 67 |
| `fact_mrp_run_log.csv` | 100 |
| `fact_purchase_requisitions.csv` | 25,141 |
| `fact_factory_utilization.csv` | 600 |
| `fact_sales_orders.csv` | 17,845 |
| `fact_buy_plan_suggestions.csv` | 0 (header-only output template) |

```bash
python scripts/verify_inputs.py
```

Expected: **Input verification PASSED: all 9 CSV files match the reference hashes and row counts.**
`data_manifest.json` contains filenames, SHA-256 hashes and row counts, not raw records.
Even a newline/encoding change changes the hash. If verification fails, obtain the matching
files or explicitly document a new data version; do not overwrite the manifest just to pass.

## Reproduce the automatic plan

From the repository root with the environment activated:

```bash
python scripts/reproduce_plan.py
python -m pytest -m "not experimental"
node frontend/tests/delayQuestion.test.mjs
```

The reproduction command uses a **fresh temporary planner cache**, processes all 100 runs,
and writes to `outputs/reproduction/`. A fresh replay can take several minutes.
It does not read or modify saved planner decisions.
Expected terminal result: **Accounting: PASSED; rule violations: 0**. A failed check returns
a nonzero exit code. Inspect these deliverables:

| Output | Purpose |
|---|---|
| `fact_buy_plan_suggestions.csv` | Committed automatic purchase recommendations |
| `buy_plan_lot_details.csv` | Lot decisions and explanations |
| `pr_outcomes.csv` | Outcome for every PR |
| `capacity_ledger.csv` | Reserved capacity by factory and production week |
| `comparison_vs_as_is.csv` | Automatic-plan comparison with the supplied baseline |
| `accounting_report.json` | Accounting and rule checks |
| `config_used.yaml` | Exact planning configuration used |
| `reproduction_info.json` | Git commit, working-tree status, Python/package versions, input hashes and check results |

The current `main` branch changes over time. Use the **same recorded commit**, data hashes,
configuration and dependencies when comparing results. A nonempty `working_tree_status` in
the metadata means uncommitted changes were present. The test suite may take several minutes;
client-data tests are skipped if the private inputs are absent, so skipped tests do not prove
that the full client workflow passes. `python -m pytest -m experimental` runs deferred prototypes
and is separate from current acceptance checks.

### Reproduce the five notebook analyses

Register the activated environment as a notebook kernel:

```bash
python -m ipykernel install --user --name acme-buy --display-name "ACME Buy Planner (Python 3.12)"
cd notebooks
jupyter notebook trend_analysis.ipynb
```

Choose **ACME Buy Planner (Python 3.12)**, restart the kernel, and run all cells from the top.
Launch from `notebooks/`: the first cell adds its parent directory to Python's import path.
Do not rely on saved outputs or variables from an earlier session. To execute a copy without
changing the original notebook, run from `notebooks/` after generating the plan outputs:

```bash
jupyter nbconvert --to notebook --execute trend_analysis.ipynb --ExecutePreprocessor.kernel_name=acme-buy --ExecutePreprocessor.timeout=600 --output trend_analysis.executed.ipynb --output-dir ../outputs/reproduction
```

Return to the repository root with `cd ..` before running the commands below.

## Start the app

```bash
python -m uvicorn api.main:app --port 8000
```

Open **http://localhost:8000/ui**; check **http://localhost:8000/health** for the API.
Use HTTP, not HTTPS. Stop the server with **Ctrl+C**. In a second terminal, `cd frontend`
and `npm run dev` starts live reload at http://localhost:5173 while the API runs on port 8000.

The web app's saved manual decisions live in `outputs/overrides.json` and can change what
teammates see. Keep that file for a manual-scenario demonstration. For a clean automatic-only
UI demonstration, stop the API, **back up and move that file out of `outputs/`**, then restart.
Restore it with the API stopped to recover the decisions. The reproduction command above
already ignores this file; no reset is needed for the automatic-plan deliverables.

The normal API caches its automatic plan in `outputs/`; manual decisions use a separate replay.
Optimizer/benchmark calculations replay five settings and may take **15–25 minutes** on a cold
laptop. Completed settings are cached. Historical comparisons exclude saved manual scenarios.
To compare numerical results, also use the same selected run, slider weight, date range and
simulation assumptions. Model preview choices do not change `forecast.model` decision warnings.

### Randomness and external services

- Delay simulation uses **20,000 draws per factory**, seed **7**, with the current defaults
  in `config/thresholds.yaml`. Record any UI assumption changes with your result.
- Tree/boosting forecast factories default to `random_state=0`; model, horizon and evaluation
  settings are recorded in the configuration. Small floating-point differences can occur across platforms.
- Optimizer time limits can produce different feasible solutions on different machines. Record
  the weight and solver/fallback status; identical objective values or timing are not guaranteed.
- **No OpenAI key is needed** for the core plan, forecasts, numerical simulations or mocked assistant tests.
  Broader plain-English interpretation is optional; configure it below. Live model wording is not
  guaranteed identical between requests, and complimentary API usage is not guaranteed by this code.

## Updating to the latest version

With a clean working tree and the environment activated:

```bash
git switch main
git pull --ff-only
python -m pip install -r requirements-lock.txt
python scripts/verify_inputs.py
cd frontend
npm ci
npm run build
cd ..
```

Restart the API and hard-refresh the browser (Cmd+Shift+R on macOS, Ctrl+Shift+R on Windows).
If Git reports local changes or divergent commits, preserve and reconcile them before updating;
do not force-reset. `git log -1 --oneline` identifies your code version.

## Troubleshooting

| Symptom | Fix |
|---|---|
| App looks out of date, or `/ui` is missing | Run `npm ci` and `npm run build` in `frontend/`, restart the API and refresh |
| Input verification fails | Obtain the exact reference V5 files; inspect filenames, hashes and row counts |
| Results differ | Compare commit, input hashes, configuration, installed versions, saved decisions and page settings |
| Notebook cannot import `engine` | Launch from `notebooks/` and select the registered project kernel |
| XGBoost cannot load on macOS | Install OpenMP with `brew install libomp` |
| Port 8000 is occupied | Stop the earlier server or use `--port 8001`; for frontend development also set `API_PROXY_TARGET=http://localhost:8001` in `frontend/.env` |
| Invalid HTTP request | Open `http://localhost:8000/ui`, not `https://localhost:8000/ui` |

## Layout
| Folder | Contents |
|---|---|
| `config/` | `thresholds.yaml`: every threshold and client decision |
| `engine/` | data loader, rules, capacity ledger, planner, accounting, metrics, pull-forward, outputs |
| `sim/` | what-if scenarios |
| `api/` | FastAPI service |
| `frontend/` | React web app (see frontend/README.md) |
| `notebooks/` | trend analysis notebook (five analyses) |
| `scripts/` | command-line runner and worked-examples generator |
| `tests/` | pytest suite |
| `docs/` | four maintained guides, an index and clearly separated historical archives |
| `data/raw/`, `outputs/` | local only, not committed |

## Team
Akshay Revankar · Lusi Zhang · Dilip Nallamasa


## Plain-English planning assistant

Select the floating **Ask in plain English** assistant button at the bottom right
of any page. The panel keeps your question and result when you close and reopen it. Example questions
include “What if Vietnam is two weeks late?” and “Delay production at ACME-VN01
by 14 days.” Review the factory, delay and selected run, then confirm the simulation.
The assistant supports:
- Production delay: “What if Vietnam is four days late?” (one factory, 1–60 days).
- Customer hold: “What if we hold KEY-AMAZON?” (one matching account in the selected run).
- Factory switch: “Switch lot FULL-LOT-ID to China.” (copy the exact lot ID; certification is checked).
- Closure drill: “Close Vietnam from 2026-09-01 to 2026-10-31.” This prepares the historical drill; select Run drill on that page to start it.
- Analysis navigation: “Show the forecast”, “Open plan coverage”, “Compare planners”, or “Show data checks”. Results are shown by the existing page, not invented by the assistant.

Review and confirm each interpretation. Holds and switches open the existing preview with its separate Apply control. Nothing is bought, cancelled or saved by interpreting a question. Missing or ambiguous inputs prompt clarification. Changing the selected run clears the proposal. Familiar delay phrases work locally without an API key; other requests use OpenAI when configured. Customer names/IDs are resolved against local data; the customer directory is never sent to the model. A typed customer name is still part of the question sent to OpenAI.

Run the phrase-matching tests with `node frontend/tests/delayQuestion.test.mjs`.


## Private backend API settings

A local `.env` file beside `requirements.txt` holds your API settings. Copy
`.env.example` to `.env` on another laptop, then fill in `OPENAI_API_KEY` using
a key from your enrolled OpenAI project. `OPENAI_PROJECT_ID` is optional and
accepts the project ID (`proj_...`). Set `OPENAI_MODEL` to the exact model
identifier used by the assistant. The example selects `gpt-6-luna`, a model listed
in the complimentary-token offer at the time of this integration.

The backend loads this file at startup, including when started from another
directory. Existing terminal or hosting environment settings take priority.
Restart the backend after changing the file. Git ignores `.env` and local
variants such as `.env.local`; `.env.example` contains blank placeholders
and can be committed.

For unfamiliar wording, the frontend calls `POST /ask/interpret`. The backend sends
the question, instructions, and available factory IDs/countries to OpenAI's Responses
API. Client tables, requests, sales values and simulation results stay in the backend.
Anything the user types into the question is sent as part of that request. Supported
phrases still work locally without an API call. Interpretations always require
planner confirmation before a simulation runs.

Use a key created inside the project enrolled in input/output sharing. The backend
passes `OPENAI_PROJECT_ID` as the project header when provided. Enrollment and
complimentary allowance are managed by OpenAI. This code cannot verify eligibility
or remaining allowance, and exceeding that allowance may incur charges. API errors
receive no automatic retries, and each interpretation caps output at 500 tokens.
The app does not automatically switch models.

Run mocked integration tests with `pytest -q tests/test_plain_english.py`.
These tests make no paid API calls.
