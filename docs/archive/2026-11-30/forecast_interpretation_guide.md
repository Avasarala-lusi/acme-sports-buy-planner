> **Archived reference — moved November 30, 2026.**
> This file is historical material or an uncompleted template, not the current release contract.
> Use the [current documentation index](../../README.md). Original wording and results follow unchanged.

# Reading Demand and Capacity Forecasts

## Purpose

Help planners interpret forecast results without confusing estimates
with committed purchasing decisions.

This guide describes the release reviewed at commit f9b47f5.
For the detailed release contract, see core_forecast_release.md.

## Known demand and forecast demand

Known demand consists of purchase requests available at the selected run.

Forecast demand estimates requests that have not arrived yet.

Forecasts do not create purchases or reserve factory capacity.
Saved planning decisions determine operational commitments.

## Two different horizons

The configured demand forecast extends 17 weeks ahead.

The planning pressure view considers four buying windows.
With a semi-monthly calendar, four windows cover roughly eight weeks.
They should not be described as four months or as a fixed number of days.

## Interpreting the range

A forecast range communicates uncertainty around estimated demand.

P10-P90 describes a nominal central 80% prediction range.
Actual demand can fall outside it. Check measured coverage in the
evaluation report rather than assuming the range achieves its target.

## Preview method versus decision warnings

The Forecast page lets a user preview another forecasting method.

Changing that selector does not change the configured method used
for decision warnings. Those warnings use forecast.model.

Record both methods when documenting a comparison.

## Fallbacks and incomplete results

A method may have insufficient training history or fail to fit.

Check the displayed fallback and range status before interpreting its
output. A fallback result should not be presented as a successful fit
of the originally selected method.

Do not rank an incomplete evaluation as the winning method.

## How to discuss a pressure warning

A useful explanation is:

"The forecast suggests possible pressure in this period. We should
inspect the known commitments, forecast range and feasible alternatives
before changing the buying plan."

A warning alone does not establish that a factory will be overloaded.

## What a validation record should include

- Planning run and repository commit
- Configured forecasting method
- Preview method, if different
- Forecast horizon
- Fallback or fit-warning status
- Range availability
- Known commitments and estimated additional load
- Evaluation results and limitations

## Limits of the current release

Optimizer, simulated on-time risk, planner benchmark, disruption drill
and data-health extensions are experimental and disabled by default.

Do not present their retained code as validated core functionality.

## Implementation references

- README.md
- config/thresholds.yaml: forecast and features
- docs/core_forecast_release.md
