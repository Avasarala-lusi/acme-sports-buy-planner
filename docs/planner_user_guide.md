# Planner user guide

Reviewed November 30, 2026 against code `4ca217d`. Start the app using the [root README](../README.md).
For policy details see [rules and decisions](rules_and_decisions.md); for technical limits see
[technical documentation](technical_documentation.md).

## 1. Start with a run

Choose a weekly MRP run at the top of the app. It means “plan using requests received by this point,” not
“use all future data.” Earlier saved purchases and undecided requests can affect this run.

A **draft** previews the next purchase using known demand. It reserves no capacity and cannot save buying decisions.
A **buying run** allows formal planning decisions at its configured PO date. BOUGHT is a simulation outcome;
it does not mean this application sent a real purchase order to a factory.

## 2. Read the Buy plan

A lot groups compatible PRs for planning. The top cards show purchase-lot count, units, production cost and
planned on-time share of the purchased units. That percentage does not include every unbought request.
Use Plan coverage or Benchmark when assessing complete demand coverage.

| Tab | Meaning | What to do |
|---|---|---|
| Purchases / draft purchases | Feasible automatic or saved purchase recommendations; a draft remains a preview | Inspect quantities, factory, dates and warnings |
| Needs planner review | Outstanding exceptions with decision controls, including older undecided demand | Open Why, Requisitions and Decision |
| Unresolved | Quantity shortfalls that cannot simply wait on time | Locate the same PR in review and decide; this is not additional demand |
| Moved to Future | Ordinary wholesale forecast demand excluded without a confirmed order, except applicable eligibility exceptions | Keep distinct from purchased demand and capacity reservations |
| Waiting | Known demand not yet due, carried into later runs | Inspect release dates; do not buy it again merely because it reappears |
| Delayed / cancelled | Saved Delay or No-Go decision history | Check the saved action and its scope |

Read **Why** for failed rules, lateness and capacity reasons. Read **Requisitions** for the underlying requests.
In **Decision**, select the proposed action/factory and inspect the checks before saving. Search can use a PR ID,
article or lot ID. Review-only rows reserve no capacity; the same historical request can be visible across runs
without being purchased twice.

| Saved action | Effect |
|---|---|
| Buy | Attempts a purchase after rechecking eligibility, certification, quantities and capacity; rejection or review remains visible |
| No-Go | Cancels the selected demand until the decision is reverted |
| Delay | Defers this buying window; the demand can return later |
| Revert | Removes that saved override and replays the remaining decisions |

An overdue eligible PR may be approved explicitly with its late arrival shown. Approval cannot waive the hard
capacity ceiling or confirmation eligibility. Do not assume an unresolved PR will be automatically bought when
capacity becomes free. Exact current behavior and team defaults are listed in the rules record.

## 3. Test a change

Scenarios are previews. Saved changes require the separate **Apply** action in a buying run.

- **Hold a customer:** select the exact account, inspect removed quantities/value and minimum-quantity checks,
  then apply or release the hold. KEY-AMAZON, KEY-COSTCO and ACME own channels are independent accounts.
- **Delay production:** select a factory and 1–60 days. Inspect shifted arrivals, late units and affected customers.
  This is a chosen fixed delay for the selected run, different from the uncertain-delay simulation page. It has no Apply action; use a factory switch or a saved buying decision to respond.
- **Switch factories:** select an exact lot and target factory. Inspect certification, arrival, cost, capacity
  and minimum checks at both factories. A preview is not authorization to bypass a failed rule.

Saved decisions can change later demand and capacity. Revert a test decision when finished if it should not remain
in the demonstration. Local saved decisions persist in `outputs/overrides.json`.

## 4. Check capacity and earlier-purchase options

**Capacity** shows the engine's production-week reservations. 85% is a routing threshold; 100% is the purchase
ceiling. A window peak is its busiest production week. Peaks or averages across overlapping windows are not additive.

**Pull-forward** proposes moving eligible known demand to an earlier purchase window, within the four-window limit.
It checks source/destination quantities, certification, timing and destination headroom on a shared trial ledger.
Inspect the source and target and failed checks. Acceptance saves a scheduled decision; the target run rechecks
feasibility before committing. The page cannot use a PR that was unknown at the selected run.

**Network** visualizes factory/market assignments for the selected run. It is not the optimizer control page.

## 5. Understand forecasts and planning comparisons

| Page | Main question | Scope and caution |
|---|---|---|
| Forecast | What requests and additional factory pressure might arrive? | 17-week intake forecast and four-window pressure view; forecasts do not reserve capacity |
| Plan coverage | How much historical demand is planned on time, late or remains unbought? | Automatic historical plan versus supplied reference, not the current manual scenario |
| Cost vs service | How do alternative factory choices change cost and planned service? | Read-only chronological comparison; slider does not edit Buy plan |
| Benchmark | How do supplied assignments, rules and optimizer compare? | Same eligible population within this benchmark; inspect tuning/test seasons and denominator |
| Delay simulation | How does assumed lead-time variation affect purchases? | Automatic purchases, all history or selected run; estimates depend on the chosen assumptions |
| Disruption drill | What if a factory loses capacity for a period? | Historical normal/disrupted comparison, not a saved purchase decision |

Forecast ranges are uncertain scenarios, not promises. Read fallback/fit status. Changing the forecast method
selector changes the preview, not the method configured for operational warnings. Known-open demand and forecast
pressure may exceed capacity; that does not mean the engine committed an overloaded purchase.

The optimizer slider is a preference: **0** emphasizes cost, **1** emphasizes planned service, with values such
as **0.25** between them. Mandatory priority and feasibility checks come first. A recommended weight reflects
a team selection heuristic on earlier data, not a universal optimum or client-approved profit calculation.
Optimizer and benchmark calculations may take 15–25 minutes when uncached.

## 6. Run a delay simulation

Enter **Maximum earlier** and **Maximum later** as percentages of the factory's published lead-time **range width**.
If the range is 30–40 days, its width is 10 days. A 50% later setting allows up to 5 extra days relative to the
planned lead time, not 50% of the planned duration and not exactly 5 extra days on every draw.
Manufacturing and transit variation are simulated separately and added.

Select **Run simulation**, or use a comparison preset. Read “Estimated on-time share under these assumptions.”
“Planned on time with simulated share below 80%” counts lots that appear on time in the fixed schedule but have
less than 80% simulated on-time share. Sales value at risk is probability-weighted value, not a measured loss.
This page does not reschedule purchases or reserve extra factory capacity.

## 7. Run a closure drill

Choose the factory, inclusive start/end dates and optimizer weight, then select **Run drill**. It compares normal
and closed-factory rules/optimizer results. You can navigate away and return while it runs; session state is
retained during navigation. Do not assume it survives a browser refresh. Check the completed scenario's dates
and validation/fallback status before presenting its results.

## 8. Use the floating assistant

Open the robot icon. Ask one action at a time, review its interpretation, then confirm.

| Example | What it does |
|---|---|
| “What if Vietnam is four days late?” | Prepares a selected-run production-delay preview |
| “What if we hold KEY-AMAZON?” | Resolves the account and opens its hold preview |
| “Move lot FULL-LOT-ID to China” | Checks the current lot/certified target and opens the switch preview |
| “Close Vietnam from 2026-09-01 to 2026-10-31” | Fills the historical drill form; you still select Run drill |
| “Show the forecast” or “Compare planners” | Opens the existing analysis page; does not invent a numerical answer |

Use an exact ID if a name is ambiguous. Missing dates, unsupported actions or multiple actions need clarification.
Familiar delay phrases work locally. Broader wording/actions require the optional OpenAI configuration; requests
can incur provider charges. Interpretation never saves the plan. Holds/switches retain a separate Apply step.
Changing the selected run clears the assistant's proposal.

## 9. Export and inspect data

**Export** provides the effective purchase recommendations, including saved decisions, rather than every unresolved
request as if it were bought. CSV and single-run Excel are available. Record the run, saved decisions and code/data
version alongside a shared export. Current manual app/export acceptance checks are listed in the validation report.

**Data & checks** exposes input/configuration and validation information. The additional **Data health** prototype
is disabled; its retained code is not a released monitoring feature.

## Terms used on these pages

| Term | Meaning |
|---|---|
| PR | Purchase requisition: requested product, quantity, market and delivery date |
| PO execution date | Formal purchase date used to start production/reserve the plan |
| Go/no-go date | Decision checkpoint before PO execution; not the manufacturing start date |
| Factory confirm deadline | Supplier confirmation checkpoint; not an independently modelled capacity start |
| RDD | Requested delivery date |
| PR release date | RDD minus manufacturing and transit lead times: latest required start to meet delivery |
| Lead time | Time needed for manufacturing or transportation |
| MOQ | Minimum quantity per article/market lot |
| MPQ | Minimum production quantity under the configured article/factory/purchase-window and RDD-band scope |
| Piggyback | Pulling whole eligible future requests into an earlier lot to meet a minimum |
| NSV | Net sales value associated with the request's sales-order backing |
