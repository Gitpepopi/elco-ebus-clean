# ELCO Thision Mini: short-cycling investigation

## Research question
Can boiler telemetry and room-level radiator demand help identify and reduce short cycling without replacing the native weather-compensated controller?

Reference installation: gas-fired ELCO Thision Mini, radiator circuit, domestic hot water (DHW), independent SONOFF TRVZB thermostats, separate wall-mounted Zigbee room-temperature sensors, Zigbee2MQTT/MQTT and eBUS. One installation only.

## Problem structure
- Heat production vs. heat absorption: burner startup/minimum output may exceed instantaneous heat absorption while radiator valves restrict flow. This is a plausible explanation, not proof that TRVs caused the original problem.
- Hydraulic readiness: high flow/return temperatures at a restart correlate with short cycles. When circulation stops, sensors at the boiler may not represent the whole circuit. Actual flow rate has not been measured.
- Control interaction: native weather compensation determines the target flow temperature; room demand and valve state are not necessarily known to the boiler. Keep native controls and combustion safety intact.
- Observation quality: cached or delayed eBUS messages, arbitration errors, stale or missing TRV fields, and uncertain CH/DHW classification can distort cycle counts and interpretations.

## Investigated solution: controlled circuit cooling and supervisory safeguards

The historical control experiments explored a heating-request pause when repeated short cycles or insufficient thermal readiness were observed. Instead of treating elapsed time alone as evidence that a restart would be useful, the adaptive approach compared flow and return temperatures with cooling criteria related to the current heating target. Where heat distribution continued, the pause could allow stored heat to be absorbed by the installation and rooms. Actual circulation and heat absorption were not directly measured, and the same criteria are not assumed to be valid across installations.

The approach combined several supervisory constraints:

| Research component | Purpose |
|---|---|
| Thermal readiness | Evaluate cooling relative to the current target, rather than a universal fixed water-temperature threshold. |
| Room comfort | Use independent wall-sensor readings and setpoints to assess whether a continued heating pause is compatible with comfort. |
| Short-cycle detection and timing | Investigate minimum run/rest intervals and repeated short-cycle events to limit unnecessary switching. |
| Bounded blocking | Avoid indefinite supervisory heating suppression; comfort exceptions and maximum blocking duration were investigated. |
| Data quality | Reject stale or inconsistent flow/return and room data; treat unknown state as unknown. |
| Native boiler authority | Keep manufacturer combustion protections, hydraulic requirements and domestic hot water functions outside experimental overrides. |
| MONITOR / SHADOW | Evaluate observations and hypothetical decisions without actuating the boiler. |

These describe research objectives and historical mechanisms, not instructions for configuring a gas boiler. They are not certified safety protections or a claim that the controller eliminates short cycling. The standalone release does not implement these supervisory actions; its dashboard illustrates cooling comparisons with clearly marked synthetic data. The measured observations below cannot isolate the effect of cooling alone from weather, configuration and demand changes.

## Room comfort and demand measurement

The reference installation uses separate wall-mounted temperature sensors as the source of ambient room temperature, not the temperature measured by the radiator heads. The sensors report via Zigbee2MQTT/MQTT. This separates room-level feedback from radiator actuation and reduces the influence of local radiator heat on the comfort assessment. Room temperature relative to the desired setpoint can inform demand assessment; neither a temperature deficit nor a TRV state proves actual hydraulic flow.

This measurement approach is part of the original field research. Independent wall-sensor ingestion is now implemented in the standalone read-only web dashboard; its live deployment with separate sensors still needs field validation. For future comparisons, sensor freshness, placement and room comfort should be assessed alongside burner-cycle statistics.

## Evidence collected (19 Nov–9 Dec 2026)
Historical audit, 342,928 samples: 2,122 complete cycles of all types, 1,485 classified as central heating (CH), 1,177 CH cycles up to 60 s and 107 CH cycles at least 30 min. Short-cycle median return/flow at start: 37.5/40.2 °C; long-cycle median: 30.8/33.5 °C. These are associations, not universal thresholds.

| Metric | 6 Dec | 8 Dec |
|---|---:|---:|
| Counter-derived ignitions | 240 | 48 |
| Short CH cycles | 193 | 30 |
| Long CH cycles | 3 | 11 |
| Burner hours | 12.76 | 12.99 |
| Pump hours | 24.00 | 15.94 |
| Median outdoor temperature °C | -0.3 | 1.9 |

The observed change was -80% ignitions and approximately -84.5% short CH cycles. This was an observational comparison across differing weather and settings, not an isolated effect or proof of gas savings.

## Research approaches and results
| Approach | What was investigated | Evidence status |
|---|---|---|
| Native weather compensation | Baseline; configuration and heat distribution | A revised native-only baseline still needs a controlled comparison |
| MONITOR | Observe boiler cycles, water temperatures and room demand without control | Historical records available; no actuator claim |
| SIMPLE v1.6 | Historical fixed cooling thresholds, demand checks, MQTT TRV polling | 6–8 Dec comparison above; variables changed together |
| Adaptive v1.7.1 | Target-dependent cooling readiness and supervisory heat request | Historical 12 h audit: 31 starts, 4.75 burner hours; 24/28 complete cycles after deployment were MIXED, so CH-only inference is limited |
| AUTO v1.11 | Preventive blocking after CH or short cycling, current TRV demand, fresh water sample checks | Observational before/after comparison below |
| SHADOW | Replay candidate cooling rules against historical measurements without actuating | 19 completed blocks, 14 comparable: modeled +1 K return threshold shortened 7/14 blocks by 17.8 min total; no prospective burner behavior verified |
| v1.12 | Conditional comfort correction informed by SHADOW | Source snapshot exists; long-term field outcome not established |

### AUTO v1.11: 16–17 Dec 2026
| Metric | Before | After |
|---|---:|---:|
| Observation hours | 5.59 | 13.11 |
| Complete CH cycles | 22 | 15 |
| CH cycles/hour | 3.94 | 1.14 |
| Short CH cycles (<60 s) | 19 (86.4%) | 1 (6.7%) |
| Mean CH duration, min | 1.18 | 18.76 |
| Mean outdoor temperature °C | 9.66 | 3.79 |

Observed CH rate change ~-71%; short-cycle share changed by -79.7 percentage points. Colder weather and different observation periods materially confound the comparison. The earlier audit uses <=60 s, the later uses <60 s; do not merge without harmonization.

## Standalone gateway
On 17 Dec 2026: 8/8 software tests (including simulator) and 7/7 real ebusd responses on ELCO Thision Mini. This proves diagnostic interoperability with the existing definitions, not efficacy of an anti-cycling algorithm in this repository.

The historical supervisory controller and Thermal Core are NOT shipped here. The project is read-only and documents the prior research separately.

## Proposed validation protocol
1. Establish a native weather-compensated baseline after installer-approved hydraulic and configuration checks. Keep minimum flow and manufacturer safety measures intact.
2. Collect comparable windows, recording outside temperature, CH/DHW/mixed/unknown states, burner starts and run duration, room comfort, and gas meter readings.
3. Reject cycles spanning gaps or uncertain transitions; report classification coverage and sensor freshness separately from polling timestamps.
4. Compare matched weather and comfort conditions; change one experimental factor at a time. Use MONITOR/SHADOW before evaluating any supervisory intervention.
5. Check failure behavior and independent safety review before any future control functionality. No changes to combustion settings or manufacturer protections.

## Provenance
Derived from the author's research records dated 9, 11 and 17 Dec 2026: burner-history audit 20261209-145335; historical SIMPLE v1.7.1 and v1.11/v1.12 documentation. Raw household data, room names, addresses, configuration and source logs are intentionally excluded. No gas savings or universal compatibility are claimed.
