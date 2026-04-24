# Architecture

```
React Native Dashboard --HTTP--> FastAPI Core
                                 |-- Touch Agent (repetition + movement monotony)
                                 |-- Typing Agent (cadence + jitter anomaly)
                                 |-- AppFlow Agent (transition repetition/looping)
                                 |-- Honeypot Agent (trap trigger escalation)
                                 '-- Risk Coordinator (weighted fusion + risk level)
```

## Runtime flow
- Dashboard emits telemetry (`/event/touch`, `/event/key`, `/event/appflow`) and polls `/risk` + `/events`.
- Agents compute deterministic anomaly scores in `[0,1]`.
- Coordinator fuses scores into a single risk value and maps to levels:
  - `LOW` < 0.30
  - `MEDIUM` < 0.55
  - `HIGH` < 0.80
  - `CRITICAL` >= 0.80
- Event timeline captures telemetry, honeypot hits, and scenario execution.

## Demo mode
- `POST /demo/scenario` executes deterministic scenarios:
  - `normal_human`
  - `suspicious_bot`
  - `honeypot_trigger`
  - `appflow_anomaly`
  - `risk_escalation`
- `POST /reset` clears all agent state and event history for repeatable judge runs.

## Privacy model
- No cloud dependency is required for scoring or demo operation.
- Telemetry and scoring are processed locally in-session.