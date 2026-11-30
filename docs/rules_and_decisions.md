# Rules and decisions

Reviewed November 30, 2026 against code `4ca217d` and the client clarification excerpts supplied to the team.
This records current policy separately from implementation defaults. It is not a new client approval.
Runtime values live in [config/thresholds.yaml](../config/thresholds.yaml); verify them when changing a scenario.

## 1. Client-specified requirements reflected in the implementation

| Topic | Requirement and current handling |
|---|---|
| Demand visibility | Only PRs received by the selected run; process runs chronologically. Same PR ID means the same demand. |
| Analysis period | Use the supplied 100 weeks. |
| Buying schedule | Use MID/EOM windows. The client's explicit examples are PO dates Oct 28, Nov 11, Nov 25 and Dec 9, 2026; the corresponding go/no-go dates precede them. The earlier once-monthly interpretation is superseded. |
| Production commitment | Manufacturing starts from formal PO execution, not the MRP trigger. Allocate quantity proportionally by weekdays in the manufacturing interval. |
| Lead times | PR-specific times are operative at the supplied assigned factory. At another factory without specific values use arithmetic factory-range midpoints and label them estimated. Article defaults support demand projections. |
| Certification/routing | Certification is mandatory at every factory-chain step. Follow the chain from the primary when considering backup routing; escalate if no certified option is feasible. |
| Capacity | 85% is the soft routing threshold; 100% is the hard planning ceiling. Include prior purchases and proposed reservations. Never invent overtime. |
| Priority | Last-chance demand first, then earliest required release, earliest original RDD, highest NSV, order backing; stable PR identity is an implementation tie-break. |
| Customer holds | Apply to the exact customer ID. Own channels and key accounts remain independent. |
| MOQ | A market must meet 300 units independently; do not combine countries to satisfy it. Current lots also separate articles. |
| MPQ window labels | The client initially instructed using each PR's `buying_window` field. When late-arriving/source-window mismatches were raised, he asked the team to propose the best method; that is not a blanket approval of every grouping option. |
| MPQ thresholds | Apparel 1,200; footwear 2,400. Client's detailed combining explanation requires the same article and factory with a 15-day original-RDD grouping span. See the window-scope decision below. |
| Forecast exclusion | Ordinary unconfirmed wholesale demand is held/excluded, subject to the Early Buy rule; last-chance/confirmation conflicts must remain visible for review. |
| Last chance | Prioritize outstanding seasonal demand and surface conflicts. This does not waive certification, confirmation eligibility or the 100% ceiling. Quantity shortfalls may carry explicit warnings. |
| Pull-forward | Known demand only, at most four buying windows; check certification, MOQ, MPQ, timing, destination utilization below 85% and a valid run-log window. Preserve the scheduled source run ID. |
| Baseline | Supplied `assigned_factory` and `backup_triggered` are the reference. Compare the same PR population/quantity and rebuild capacity consistently. |

The client explained that `units_consumed` includes demand being planned, with no extra existing-commitment layer.
Do not add it on top of the same requests. The engine starts the synthetic simulation with no additional hidden
prehistory and rebuilds committed production from PR decisions. This is not a claim that real factories were idle.

## 2. Team defaults and implemented interpretations

These describe the current reproducible system; they are not all explicitly approved client rules.

| Choice | Current default | Why the distinction matters |
|---|---|---|
| Complete date formula | Latest Wednesday on/before the 15th, and last Wednesday of the month; require a matching run-log record | Matches the four supplied examples, but does not prove every date was approved |
| Draft visibility | Intermediate weeks preview the next buying run without committing | Team workflow for weekly visibility |
| Date arithmetic | Calendar-day manufacturing/transport duration; `[start, completion)` allocation; weekdays only, no holidays; retain fractional midpoint times | Explicit convention; not a validated public-holiday or workday-duration model |
| Lot lead times | Maximum manufacturing and maximum transit times among member PRs for the selected factory | Conservative consolidation choice |
| RDD grouping | Earliest-to-latest span at most 15 calendar days; no chaining | Strict anchor interpretation |
| MPQ purchase scope | `mpq_scope: rdd_band`: same article, factory, actual dated purchase window and compatible 15-day band | Current approach; source labels alone do not identify a globally unique purchase date |
| Capacity fallback | If no chain option is below 85%, consider the least-loaded certified chain option up to 100% with warning; otherwise review | A soft threshold does not make 85–100% automatically infeasible |
| Late retry handling | Outstanding retried demand past its release date stays in review rather than being automatically bought late | A higher purchased-only on-time percentage is not proof of improved overall coverage |
| Hold/Delay scope | One buying window; No-Go cancels until reverted | Do not imply a permanent customer block |
| Quantity waiting | Defer a shortfall when the next window can still meet timing; otherwise keep it unresolved/reviewable | Do not silently drop demand |
| Forecast default | Stage-seasonal intake estimate, 17-week horizon; buying-stage metadata assumed available in advance | Forecasted intake is not an additional purchase authorization |
| Forecast load fallback | Use observed known-demand release lags; 13-week fallback when eligible history is absent | Label missing-history assumptions |
| Delay distribution | Triangular variation, 20,000 factory draws, seed 7; default early/late shares 0.25/0.50 of range width | Scenario assumptions, not fitted delivery probabilities |
| Optimizer recommendation | Earlier-season marginal-cost heuristic selects a weight; test seasons do not select it | Not a client-approved profit function |
| Disruption visibility | Closure is known from the start of the historical replay | Does not represent a surprise live shutdown |

Piggyback's scheduled source window is different from the PR's intake run. Member PR IDs preserve intake traceability.
A source label such as MID must not be treated as the same purchase window across different months.

## 3. Decisions still worth reviewing

- **MPQ window grouping:** the client asked the team to propose the best approach after the mismatch between source
  `buying_window` labels and actual purchase dates was raised. The current dated purchase-window/RDD-band approach
  is an implemented interpretation. Broader pooling (`mpq_scope: purchase`) remains an alternative, not an approved
  default or proof of optimizer superiority. Bring a concrete comparison if asking for policy acceptance.
- **Full buying calendar:** retain the explicit four examples as confirmed evidence. Review the complete formula
  if the client needs operational dates beyond those examples or wants holiday adjustments.
- **Real planner review:** use real cases if supplied to assess exception handling and usability. Label team-created
  cases as examples. Their absence does not prevent running the synthetic planning model.

Do not reopen already clarified questions about independent customer accounts, certification, hard capacity or
using future unknown PRs. Request a new decision only for a concrete remaining policy choice.

## 4. Superseded interpretations

The following are historical and must not be described as current: once-monthly third-week-only buying;
last-chance overload purchases; revenue before original RDD for equal release dates; anonymous DTC as one universal
customer; whole-history optimizer admission using future requests; forecasts reserving real capacity; and treating
$21/unit as measured financial loss.

## 5. Updating this record

For a changed decision, record the client message/meeting date or mark it a team proposal, the chosen behavior,
configuration/code affected and verification evidence. Keep source correspondence through the authorized team
channel. Archive superseded explanations rather than leaving conflicting “current” sections in several documents.
