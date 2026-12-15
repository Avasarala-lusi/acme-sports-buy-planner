# Planner User Guide

Start the application using the commands in the [root README](../README.md). For business rule details see [rules and decisions](rules_and_decisions.md); for architecture and limits see [technical documentation](technical_documentation.md).

## Finding Your Way Around

The sidebar has five sections. Tabs at the top of a section switch between its tools.

| Section | Tabs |
|---|---|
| Plan | Buy plan, Export |
| Scenarios | Test a change, Delay simulation, Disruption drill |
| Capacity | Factory load, Pull-forward, Network |
| Forecast | (single page) |
| Optimizer | Cost vs service, Benchmark, Plan coverage |

**Data & checks** sits at the bottom of the sidebar. Press `⌘K` or `Ctrl+K` to jump to any tool, week, or lot.

## 1. Selecting an MRP Run

Use the run selector in the top bar to pick a weekly MRP run. Each run plans strictly using requisitions received up to that point, combined with earlier committed purchases and open exceptions.

- **Draft week (`DRAFT`):** Previews the next buying window using currently known demand. Reserves no capacity and does not allow saving buying decisions.
- **Buying run (`BUYING`):** Commits purchases at the window's formal PO execution date and allows saving manual Go/No-Go decisions.

## 2. Reading the Buy Plan

A lot groups compatible PRs (same article and market within a 15-day RDD span). The summary cards display bought lots, units, production cost, and planned on-time share of purchased units. Use **Plan coverage** or **Benchmark** to evaluate total demand including unbought requests.

| Tab | Meaning | Recommended action |
|---|---|---|
| Purchases / Draft purchases | Feasible automatic or saved purchase recommendations | Review quantities, assigned factory, dates, and warnings |
| Needs planner review | Outstanding exceptions awaiting a decision, including prior undecided requests | Inspect **Why**, **Requisitions**, and **Decision** |
| Unresolved | Quantity shortfalls below MOQ/MPQ that cannot wait on time | Review the corresponding PR in the review list and decide |
| Moved to Future | Unconfirmed wholesale forecast demand excluded under Rule 5 | Kept separate from purchases and capacity reservations |
| Waiting | Known demand not yet due, carried into future runs | Monitor release dates |
| Delayed / cancelled | History of saved Delay or No-Go actions | Verify action scope or revert if needed |

Select any lot to open the detail drawer:
- **Why:** Rule trace, lateness, and capacity utilization before/after the lot.
- **Requisitions:** Member PRs, sizes, customer IDs, NSV, and signed exposure days.
- **Decision:** Save an override (`Buy`, `No-Go`, or `Delay`), change the certified factory, add a note, or revert to the automatic plan.

| Action | Effect |
|---|---|
| Buy | Re-validates eligibility, certification, quantities, and the 100% capacity ceiling before committing |
| No-Go | Cancels selected demand until reverted |
| Delay | Defers selected demand for one buying window so it re-enters later |
| Revert | Removes the override and replays remaining decisions |

## 3. Testing Scenarios (`Scenarios` → `Test a change`)

All scenarios run on a copy of the selected run. In a buying run, holds and factory switches offer a separate **Apply** control to save the change.

- **Hold a customer:** Select an exact account (key accounts and DTC channels are independent), inspect removed volume, NSV at risk, and MOQ/MPQ recovery checks, then apply or release the hold.
- **Delay production:** Choose a factory and a fixed delay (1–60 days) to inspect shifted arrivals, late units, and impacted customers.
- **Switch factories:** Select a lot and a certified target factory to check arrival dates, cost delta, capacity impact, and MPQ at both factories.

Saved changes persist in `outputs/overrides.json` and replay into later runs. Use **Revert to automatic plan** in the sidebar to undo a week's manual edits.

## 4. Capacity, Pull-Forward, and Network Views

- **Factory load:** Shows weekly committed factory utilization from the rolling ledger against the 85% routing threshold and 100% hard ceiling.
- **Pull-forward:** Projects load across the next four buying windows and proposes moving eligible known demand out of overloaded windows onto earlier windows with spare headroom, verifying MOQ, MPQ, certification, and timing on a shared trial ledger. Accepting a move schedules it for the target buying run.
- **Network:** Interactive globe and table summarizing factory-to-market routes for the selected run.

## 5. Forecasts, Coverage, and Planning Comparisons

| Page | Purpose | Notes |
|---|---|---|
| Forecast | 17-week intake forecast and four-window factory load pressure | Advisory only; switching the preview model does not alter configured decision warnings |
| Plan coverage | Automatic plan vs. reference baseline on-time, late, and unbought coverage | Historical automatic plan across firm demand |
| Cost vs service | Compare rolling optimizer weights from cost focus (`0`) to planned service (`1`) | Read-only comparison; does not edit the Buy plan |
| Benchmark | Season-by-season comparison of reference assignments, rule engine, and optimizer | Same eligible PR population; weight tuned on earlier seasons only |
| Delay simulation | Estimate on-time share under adjustable lead-time variation | Evaluates automatic purchases for all runs or the selected run |
| Disruption drill | Compare rule engine and rolling optimizer during a factory closure | Historical replay; does not alter saved buy-plan decisions |

## 6. Running a Delay Simulation

Set **Maximum earlier** and **Maximum later** as percentages of each factory's published lead-time **range width** (e.g., for a 30–40 day range, width is 10 days, so 50% later allows up to +5 days relative to planned duration). Manufacturing and transit draws are simulated independently and summed.

Select **Run simulation** or pick a preset to inspect estimated on-time share, lots planned on time with simulated share below 80%, and probability-weighted sales value at risk.

## 7. Running a Disruption Drill

Choose a factory, inclusive start and end dates, and an optimizer weight, then click **Run drill**. You may navigate to other pages while the replay runs; results remain in session state until cleared or replaced.

## 8. Using the Plain-English Assistant

Click the assistant button in the bottom-right corner and ask one action at a time:

| Example | Behavior |
|---|---|
| *"What if Vietnam is four days late?"* | Prepares a production-delay preview for the selected run |
| *"What if we hold KEY-AMAZON?"* | Resolves the account and opens a hold preview |
| *"Move lot FULL-LOT-ID to China"* | Checks lot membership and certification, then opens a switch preview |
| *"Close Vietnam from 2026-09-01 to 2026-10-31"* | Populates the Disruption drill form (start the drill manually) |
| *"Show the forecast"* or *"Compare planners"* | Navigates to the corresponding analysis page |

Review the interpretation summary and click confirm. Familiar delay phrases work locally; other requests use OpenAI when configured in `.env`. Changing the selected run clears pending proposals.

## 9. Exporting and Data Checks

- **Export:** Download the effective buy plan (including saved manual decisions) as CSV or single-run multi-sheet Excel (`buy_plan`, `lot_details`, `decisions`), or export all weeks as CSV.
- **Data & checks:** Inspect full-run accounting checks, unit reconciliation by outcome, active planning settings, input data findings, and reference baseline comparisons.

## Glossary

| Term | Definition |
|---|---|
| **PR** | Purchase requisition specifying article, market, quantity, and requested delivery date |
| **PO execution date** | Formal buying date used to start production and reserve capacity |
| **Go / No-Go date** | Planner decision checkpoint preceding PO execution |
| **RDD** | Requested delivery date |
| **Release date** | Original RDD minus manufacturing and transit lead times |
| **MOQ / MPQ** | Minimum order quantity (per market) / minimum production quantity (per article, factory, window, and 15-day RDD span) |
| **Piggyback** | Pulling whole eligible future PRs forward into an earlier lot to satisfy MOQ/MPQ |
| **NSV** | Net sales value from linked confirmed sales orders |
