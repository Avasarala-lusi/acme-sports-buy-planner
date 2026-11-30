> **Archived reference — moved November 30, 2026.**
> This file is historical material or an uncompleted template, not the current release contract.
> Use the [current documentation index](../../README.md). Original wording and results follow unchanged.

# How the Planner Prioritizes Orders

## Purpose

Explain how the current planner orders competing demand before checking
whether it can be assigned to a factory.

This guide describes the implementation reviewed at commit f9b47f5.
It does not replace the client decision log.

## Current priority order

With priority.tie_break set to rdd_then_revenue, the planner considers:

1. Last-chance demand first.
2. Earliest required release date at the primary factory.
3. Earliest requested delivery date when release dates match.
4. Highest net sales value when delivery dates also match.
5. Demand with a matching sales order when the preceding values match.
6. PR identifier as a deterministic final tie-breaker.

A consolidated lot inherits the priority of its highest-priority PR.

## Worked examples

These examples illustrate ordering only. They are not executed test results.

| Situation | Expected ordering |
|---|---|
| A is last chance; B is not | A first |
| Both have the same last-chance status; A has an earlier release date | A first |
| Release dates match; A has an earlier delivery date | A first |
| Release and delivery dates match; B has higher net sales value | B first |
| All preceding values match; A has a sales order and B does not | A first |

## Priority does not guarantee a purchase

A higher-priority request must still pass the applicable feasibility checks.

- The factory must be certified for the product.
- The proposed assignment must respect the capacity ceiling.
- Minimum quantities and their permitted exceptions still apply.
- Eligibility and timing rules remain relevant.

A last-chance order cannot use priority to bypass the 100% capacity ceiling.

## Configuration distinction

The older revenue_then_rdd option remains in the code and uses a different
tie-breaking sequence. Record the selected configuration when comparing
results between teammates.

## Review checklist

- Confirm the current configuration before explaining an allocation.
- Inspect the PRs contributing to a consolidated lot.
- Separate the priority explanation from the feasibility explanation.
- Record any mismatch between the agreed rule and observed behavior.

## Implementation references

- engine/planner.py: Planner.priority_key
- config/thresholds.yaml: priority.tie_break
