# Validation report

Evidence reviewed November 30, 2026. This document distinguishes executed checks, historical records and pending
acceptance work. It is not client sign-off. Reproduction instructions are maintained in the [root README](../README.md).

## 1. Reference and evidence provenance

Current documentation was reviewed against commit **`4ca217d`**. Reference input fingerprints are in
[data_manifest.json](../data_manifest.json); reference dependencies are in
[requirements-lock.txt](../requirements-lock.txt) and the frontend lock file.

The November 30 fresh-plan run recorded parent commit **`58b11b4`**, with the README, dependency/data manifests
and reproduction scripts uncommitted while they were being prepared. Those changes became `4ca217d`; planning
engine/configuration code did not change between them. This is documented local verification, not a clean tagged
release installation. The recorded configuration SHA-256 was:
`e273dd9c4b90df22a921b26baad9d40108b28cefe0da11ddcbe165360349c5bb`.

Local evidence is under `outputs/reproduction/` and is intentionally excluded from Git. The procedures and
reference input hashes are shared; raw client records, generated client outputs, credentials and saved decisions
are not. Reproduce the outputs before making a new release claim.

## 2. Executed checks

| Check | Recorded result | Scope and limitation |
|---|---|---|
| Reference inputs | All nine CSV hashes and row counts matched | Establishes the exact local input version |
| Verification failure handling | Altered and missing test files were rejected | Small temporary examples; no client input modified |
| Python dependencies | `pip check` passed; pinned snapshot matched the installed reference environment | A fresh Python environment installation was not independently performed |
| Fresh automatic replay | All 100 runs completed; accounting PASSED; zero rule violations | New temporary cache; no saved planner decisions |
| Five-analysis notebook | All cells executed in a fresh project kernel | Executed copy saved locally; original notebook unchanged; this does not establish causal conclusions |
| Frontend installation/build | Isolated `npm ci` and production build passed | Temporary directory; existing app environment untouched |
| Assistant backend/API checks | 26 focused mocked tests passed | No live OpenAI call; no provider credits consumed |
| Local delay parser | Phrase tests passed | Supported fixed delay wording only |
| Assistant browser flow | Customer resolution, ambiguity handling, switch inputs, missing-lot rejection, closure preparation and analysis navigation passed with mocked endpoints | No implicit save/drill request; not a full real-data end-to-end acceptance run |

The attempted broader suite stopped after 128 passing tests; it did **not** complete. Do not quote this as a full
current-suite pass. An existing Starlette/httpx deprecation warning remains; frontend build output also reports
large chunks. Neither warning was treated as proof of a failed accounting check.

## 3. Fresh automatic-plan accounting

The verified run used 25,141 PRs containing **17,554,643 units**. Each PR has exactly one current outcome.

| Final outcome | PRs | Units |
|---|---:|---:|
| BOUGHT | 8,335 | 6,481,756 |
| PLANNER_REVIEW | 8,630 | 5,654,877 |
| FUTURE_FORECAST | 6,416 | 4,336,027 |
| OPEN | 1,686 | 1,052,852 |
| UNRESOLVED_MOQ | 29 | 5,383 |
| UNRESOLVED_MPQ | 45 | 23,748 |
| **Total** | **25,141** | **17,554,643** |

The report passed: one outcome per PR; no PR in two bought lots; bought PRs match purchase lots; outstanding
review requests have current decision rows; purchases occur only in buying windows; no factory-week overload;
quantities reconcile; and lot quantities match their PRs. Rule-violation count was zero.

These totals describe the final automatic replay, not the number of visible historical review rows summed
across runs. They do not prove that all requested demand can be purchased or delivered on time.

## 4. Historical analytical and optimizer results

The [October core/forecast record](archive/2026-11-30/core_forecast_release.md) preserves the original backtest,
seasonality evidence and limitations. The [November 5 optimizer record](archive/2026-11-30/optimizer_benchmark_release.md)
preserves dated weight selection, comparisons, trade-offs and the then-recorded 159-test validation.

Those calculations were not rerun for the documentation consolidation. They must retain their dates, settings
and populations. Do not replace them with older whole-history optimization figures or claim they are fresh
November 30 results. Stage-average forecasting remains configured; the earlier selection winner did not beat
that default on the reported final period.

For any new comparison, record commit, input hashes, configuration, PR population, timing assumptions, run/season
scope, chosen weight, fallback status and evidence location. Report:

- Eligible units = on-time planned units + late planned units + unbought units.
- Production cost and cost per bought unit together with purchase coverage.
- Capacity compliance, quantity checks and backup use.
- Forecast WAPE, fit/fallback status and range coverage for the stated evaluation periods.

Plan coverage and optimizer benchmark do not share an automatically identical denominator. Baseline weekly PO
dates differ from formal MID/EOM engine dates. Lower spending with fewer purchases is not demonstrated efficiency;
more on-time units is not proof of profit improvement. Simulated results are not observed deliveries.

## 5. Remaining acceptance work

These items have **no completed current-version acceptance record here**. Existing automated tests may cover
parts of them; that does not fill in the missing manual evidence.

| Acceptance case | Expected result | Current record |
|---|---|---|
| Clean Python setup on another laptop | Lock-based installation, correct data and documented commands work | Pending; Windows/Linux unvalidated |
| Full current acceptance suite | Record passes, failures and skips separately | Pending complete run |
| Save Buy / No-Go / Delay and undo | Correct PR scope, later-run behavior and restored plan | Pending current-version real-data record |
| Hold and release one account | Independent accounts unaffected; quantity checks and later-window scope correct | Pending current-version real-data record |
| Switch factory and undo | Certification, both factories' load/MPQ and export remain correct | Pending current-version real-data record |
| Restart with saved decisions | Decisions persist and replay consistently | Pending current-version real-data record |
| CSV/XLSX and all-run exports | Effective purchases match the app after decisions; no duplicate PR purchases | Pending current-version real-data record |
| Pull-forward acceptance | Source/destination checks, scheduled commitment and reversion reconcile | Pending current-version real-data record |
| Delay settings | Requested early/late assumptions appear in output and affect estimates appropriately | Earlier targeted evidence exists; record a versioned end-to-end case before sign-off |
| Closure drill | Correct scenario/dates, navigation retention and rule/optimizer validation | Earlier feature evidence exists; record a current-version real-data case before sign-off |
| Live OpenAI interpretation | Configured provider accepts the model/request and returns usable proposals | Pending; use authorized credentials/usage allowance |
| Client review | Planner understands results, limitations and intended decisions | Pending recorded acceptance |

Core rule cases should include: unconfirmed wholesale exclusion; release-date arithmetic; the 15-day boundary;
MOQ after a hold; apparel/footwear MPQ; 285-versus-284 MOQ piggyback boundary; uncertified target rejection; and
800 existing + 300 proposed units against capacity 1,000 giving an infeasible 110% load. A last-chance case
must not waive the hard ceiling. These are test requirements, not additional passed results.

## 6. Record a completed acceptance case

Use this small record instead of duplicating several blank checklists:

| Field | Record |
|---|---|
| Case / date / reviewer | Name, execution date and reviewer |
| Version | Commit, input manifest, configuration and environment |
| Scenario | Run, exact PR/lot IDs, saved decisions and user steps |
| Expected / actual | Both outcomes, relevant quantities/dates/checks |
| Result | Pass, Fail, Blocked or Not applicable, with reason |
| Evidence / follow-up | Approved local evidence location, issue/fix and retest |

Use an isolated decision store/test copy. Reconcile both the automatic reference and effective plan after
manual changes. Do not publish private rows in public issues. Do not mark a case passed merely because the
feature is present, a previous version passed, or this document was reorganized.
