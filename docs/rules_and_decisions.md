# Rules and Planning Policies

Runtime thresholds and switches live in [config/thresholds.yaml](../config/thresholds.yaml). No business threshold is hardcoded in the engine.

## 1. Core Business Rules

| Topic | Policy |
|---|---|
| Demand visibility | Process MRP runs chronologically by `week_number`; only PRs received by the selected run are visible. A PR ID uniquely identifies a demand request. |
| Analysis horizon | All 100 weekly MRP runs are processed. |
| Buying schedule | Semi-monthly MID/EOM windows: latest PO weekday (Wednesday) on or before the 15th and last PO weekday of the month, committing purchases only when a matching MRP run exists. Intermediate weekly runs display read-only drafts of the next buying window. |
| Production start & allocation | Manufacturing starts on the formal PO execution date. Duration uses calendar days with a start-inclusive, completion-exclusive interval `[start, completion)`, allocated proportionally across weekdays (Mon–Fri, no holiday calendar). |
| Lead times | PR-specific manufacturing and transit lead times apply at the PR's supplied assigned factory. At alternate certified factories, arithmetic midpoints of the factory's published lead-time ranges are used and labeled as estimated. Consolidated lots take the maximum manufacturing and maximum transit lead time among member PRs. |
| Certification & routing | Article-factory certification is mandatory at every routing step. Routing checks the primary factory first, then walks the factory backup chain until finding a certified option below 85% projected load. |
| Capacity limits | Projected load always includes prior reservations plus the candidate lot. 85% is the soft backup-routing threshold; 100% is the hard planning ceiling. If no certified option is below 85%, the least-loaded certified option up to 100% is chosen with a warning; if none fits within 100%, the lot is held for planner review. Overtime is never assumed. |
| Priority order | When capacity is constrained: last-chance demand first, then earliest required release date, earliest original RDD, highest net sales value (NSV), order-backed demand, and stable PR ID tie-break. |
| Customer accounts | Customer holds apply to the exact customer ID. Key accounts and DTC channels are tracked as independent customer accounts. |
| RDD grouping (Rule 2) | Compatible PRs (same article and market) are grouped using a strict anchor window: earliest-to-latest original RDD span of at most 15 calendar days (no chaining). |
| Minimum quantities (Rule 3) | MOQ is 300 units per market (markets are never combined to meet MOQ). MPQ is 1,200 units for apparel and 2,400 units for footwear, evaluated per article, factory, buying window, and 15-day RDD span (`mpq_scope: rdd_band`; `purchase` scope is also configurable). |
| Piggyback (Rule 4) | Lots within 5% of MOQ or MPQ automatically pull eligible future demand forward to meet the threshold while preserving market/RDD rules. |
| Wholesale exclusion (Rule 5) | Unconfirmed wholesale demand (channel `01` with no confirmed sales order) moves to Future unless flagged Early Buy. Conflicting last-chance/unconfirmed wholesale demand is routed to planner review. |
| Last chance (Rule 6) | Last-chance demand receives top allocation priority and may proceed with explicit MOQ/MPQ shortfall warnings, but never waives certification, order-confirmation rules, or the 100% capacity ceiling. |
| Pull-forward | Known demand only, at most 4 buying windows ahead; checks certification, MOQ, MPQ (at both destination and remaining source), timing, destination utilization below 85%, and valid buying windows on a shared trial ledger. Preserves the scheduled source buying run ID. |
| Reference baseline | Supplied `assigned_factory` and `backup_triggered` fields form the reference comparison, evaluated on the same PR population using consistent business-day capacity reconstruction. |

## 2. Operational & Modeling Conventions

| Area | Behavior |
|---|---|
| Capacity ledger initialization | `fact_factory_utilization.units_consumed` is treated as a reference load table rather than an additive commitment layer. The rolling ledger reconstructs committed reservations solely from engine purchase decisions. |
| Retried late demand | Outstanding review or unresolved demand whose release date has already passed remains in planner review rather than being automatically purchased late. |
| Quantity deferral | Lots below MOQ or MPQ wait for the next buying window when they can still start on time; otherwise they are recorded as unresolved/reviewable so demand is never silently dropped. |
| Manual decision scope | Saved Hold and Delay actions apply to a single buying window so deferred demand can re-enter later runs; No-Go cancels selected PRs until reverted. |
| Suggested RDD | Computed as `PO execution date + manufacturing days + transit days`, with signed inventory exposure days reported against each PR's original RDD. |
| Demand forecasting | Default model is stage-seasonal (`stage_seasonal`) over a 17-week intake horizon using past-only demand and buying-stage metadata. Load projections use observed release lags with a 13-week fallback when factory history is absent. Forecasts are advisory only. |
| Delay simulation | Triangular lead-time variation around planned durations (20,000 draws per factory, seed `7`; default bounds −25% / +50% of published range width). Outputs are scenario estimates, not empirically calibrated delivery probabilities. |
| Optimizer & benchmark | Chronological rolling MILP considering all certified factories jointly within each buying window after fixing priority admissions. Recommended weight is selected strictly on earlier tuning seasons (`FW25`, `SS26`) using a marginal-cost rule and evaluated out-of-sample on `FW26` and `SS27`. |
| Disruption drill | Historical closure dates are applied across the replay ledger, reducing weekly factory capacity proportionally by closed weekdays (1/5 per weekday). |
