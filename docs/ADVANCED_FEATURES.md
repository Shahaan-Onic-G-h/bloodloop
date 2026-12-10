# BLOODLOOP — Advanced Layer Specification (Features 7–13)

These features are implemented as an academic coordination simulation. The available workflows use synthetic data and require human review; they are not validated clinical functions or substitutes for approved laboratory, blood-bank, hospital, transport, or regulatory systems.

## 7. Expiry-risk scoring
- Implemented: risk indicators and redistribution suggestions are available in the demo workflows. They do not release, dispose of, or transfer units automatically.
- Score each inventory unit's risk of remaining unused before its recorded expiry.
- Inputs: expiry date, component, bank, stock status, FEFO queue position and demand forecast.
- Show risk band, contributing factors, score timestamp and model/version metadata.
- FEFO means first-expiry-first-out; staff must be able to inspect the queue and override recommendations with a reason.
- Do not automatically dispose, release or transfer a unit based on a model score.

## 8. Demand forecasting by bank, group and component
- Implemented: synthetic weekly request history can train demo forecasts; sparse segments are shown as insufficient data.
- Forecast demand at blood-bank × blood-group × component level.
- Store forecast horizon, generated timestamp, model version, training window and prediction interval where supported.
- Compare forecasts with a documented baseline (for example, seasonal-naive) using MAE and/or WAPE; show sample size and evaluation period.
- Handle sparse history transparently; flag low-confidence estimates rather than presenting false precision.

## 9. Redistribution optimizer
- Implemented: exchange offers and requests use an approval-based workflow with dispatch/receipt tracking in the simulation.
- Recommend candidate movements from projected surplus to projected shortage locations.
- Constraints: professionally approved compatibility rules, component identity, unit status, remaining shelf life, estimated transit time, validated transport conditions and transport cost.
- Require authorized human approval for every transfer. Record rejection/override reasons and the final dispatch/receipt events.
- Never dispatch a unit whose remaining shelf life is inadequate for the route or whose status is not eligible for transfer.

## 10. Smart emergency matching
- Implemented: stock matching is available first, with opt-in donor contact requests as a separate, consent-based simulation path.
- Search verified available stock first. Donor escalation is a separate path when stock is insufficient.
- Rank potential donors only using approved, recorded criteria: verified eligibility status, relevant donation compatibility reviewed by professionals, distance, prior response rate and current availability.
- Escalation ladder: donor → nearby blood bank → wider network, with role and consent checks at every step.
- Mask donor contact details until the donor accepts; log every access and disclosure.
- Matching suggestions do not establish clinical compatibility or donor eligibility. Qualified staff must verify both.

## 11. Cold-chain monitoring
- Implemented for demonstration with simulated readings, alerts, and quarantine records only.
- Development mode: simulated temperature readings clearly labelled as simulated.
- Record sensor/device, storage location, unit/batch association, reading time, thresholds, excursion duration and acknowledgement.
- Generate alerts on excursions and recommend quarantine review of affected units.
- Only authorized blood-bank personnel following validated procedures can determine disposition; do not auto-release or auto-discard stock.

## 12. Donation camp recommender
- Implemented as an advisory recommendation workflow; staff must create and approve camps.
- Recommend candidate locations and dates using forecast deficits, donor catchment, historical collection yield, campaign capacity and operational constraints.
- Explain the reason for each recommendation and show the forecast window and confidence/limitations.
- Staff approve and schedule camps; recommendations do not automatically create public events or contact donors.

## 13. Tamper-evident audit log
- Implemented as an application-level hash chain with a verification command; this does not protect against privileged database rewrites.
- Append-only event records for actions on a blood unit and other critical records.
- Each event includes actor, role, action, entity/unit reference, timestamp, reason/context and previous-event hash.
- Hash-chain each event to the prior event; verify the chain and surface gaps or mismatches.
- Restrict update/delete permissions at the application and database layers; retain backups and exportable verification evidence.
- A hash chain is tamper-evident, not an absolute guarantee against a privileged attacker who can rewrite the whole chain and its keys. Consider signed checkpoints and separately protected backups for stronger assurance.

## Suggested Django app placement

| Capability | Django app |
|---|---|
| Expiry risk scoring | `expiry_rescue` |
| Demand forecast + evaluation | `forecasting` |
| Transfer recommendation workflow | `blood_exchange` + `inventory` |
| Emergency stock/donor matching | `smart_matching` + `emergency` |
| Simulated/real cold-chain readings | `inventory` or dedicated `cold_chain` |
| Camp recommendations | `donations` or dedicated `camp_planning` |
| Hash-chained audit events | `audit` |

## Recommended build order

1. Implement trustworthy core data models and role permissions first.
2. Implement unit lifecycle, FEFO, inventory transactions and audit events.
3. Add forecasting and expiry-risk scoring against baselines.
4. Add human-approved redistribution and exchange workflows.
5. Add emergency matching with donor consent and privacy controls.
6. Add simulated cold-chain monitoring and camp recommendations.
7. Test permissions, race conditions, audit-chain verification and failure handling before demonstrations.
