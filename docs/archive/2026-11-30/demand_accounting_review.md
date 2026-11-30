> **Archived reference — moved November 30, 2026.**
> This file is historical material or an uncompleted template, not the current release contract.
> Use the [current documentation index](../../README.md). Original wording and results follow unchanged.

# Demand Accounting Review

## Purpose

Check that every purchase request remains traceable throughout planning
and that no request is purchased twice.

Status: Review procedure prepared. Execution pending.

## Setup

Record the repository commit, data version, configuration and run ID.

Use the application's actual outcome labels. Do not assume that historical
review records represent the final outcome of a request.

## Checks

1. Identify the distinct PRs known by the selected run.
2. Reconcile their requested quantities with their current planning outcomes.
3. Identify bought, waiting, excluded, cancelled, unresolved and review demand,
   using the outcomes available in the implementation.
4. Confirm that each PR has one current outcome.
5. Check that committed purchases do not contain duplicate PRs.
6. Exclude draft previews from committed purchase totals.
7. Repeat after a saved decision and after undoing it.

## Reconciliation

Known requested units should equal the units in mutually exclusive
current outcome categories.

Group by PR identifier before comparing quantities. A request appearing
in several historical runs must not be counted as new demand each time.

## Evidence

Record:
- Input PR count and units
- Current outcome counts and units
- Duplicate purchase identifiers, if any
- Unexplained quantity difference
- Reproduction steps for discrepancies

## Completion

A review passes when every known PR is accounted for, quantities reconcile,
and no duplicate purchase is unexplained.

Record actual results separately. This procedure is not a passing test report.
