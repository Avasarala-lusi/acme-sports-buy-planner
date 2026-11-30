> **Archived reference — moved November 30, 2026.**
> This file is historical material or an uncompleted template, not the current release contract.
> Use the [current documentation index](../../README.md). Original wording and results follow unchanged.

# Baseline Comparison Protocol

## Purpose

Compare planning recommendations with a reference plan without mistaking
lower fulfillment for better performance.

Status: Evaluation procedure prepared. Results pending.

## Record the comparison setup

- Repository commit and data version
- Configuration
- Reference-plan definition
- Planning horizon
- PR selection criteria
- Automatic or planner-adjusted plan
- Timing and lead-time assumptions

## Matched-demand comparison

Compare the same PRs and quantities when reporting:

- Production cost
- Cost per unit
- Units arriving by the requested date
- Factory assignments
- Factory-weeks exceeding capacity

State which requests were excluded and why.

## Full-demand reporting

Alongside matched-demand metrics, report the complete demand picture:

- Total requested units
- Purchased units
- On-time purchased units
- Waiting and unresolved units
- Units requiring planner review
- Excluded and cancelled units

Use the actual mutually exclusive outcome categories from the implementation.

## Interpretation rules

- Lower total cost alone does not establish efficiency.
- Lower purchased volume must remain visible.
- State the denominator for every percentage.
- Distinguish on-time share of purchased units from on-time share
  of all requested units.
- Report infeasible assignments and exceptions.
- Identify estimated costs and illustrative exposure values.
- Separate automatic results from results after manual decisions.

## Review

Ask a teammate to reproduce selected calculations.

Publish conclusions only after recording the inputs, calculations,
results and limitations. Do not promise an improvement before evaluation.
