# HoneySense Judge Demo Script

## 1) Startup commands

Backend:
```powershell
cd src/HoneySense/core
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn api.server:app --host 127.0.0.1 --port 8000 --reload
```

Frontend:
```powershell
cd src/HoneySense/mobile_app/react_native
npm install
$env:HONEY_API_BASE='http://127.0.0.1:8000'
npm start
```

Browser fallback (fastest for judges):
```powershell
npm run web
```

Deterministic scenario runner (optional terminal):
```powershell
cd src/HoneySense/core
.\.venv\Scripts\python demo_mode.py
```

## 2) Demo narrative (3-4 minutes)

1. Show `/risk` starts LOW after reset.
2. Run **Normal Human Flow** and explain low agent scores.
3. Run **Suspicious Bot Flow** and show risk increases to MEDIUM/HIGH.
4. Run **Trigger Honeypot** and explain why hidden trap contact is high-confidence malicious behavior.
5. Run **Appflow Anomaly** and show repetitive app transitions increase appflow score.
6. Run **Full Escalation** and show HIGH/CRITICAL fused risk with top factors.
7. Open **Event Stream** and highlight forensic timeline entries.

## 3) Evidence points for judges

- Privacy-first: no external telemetry required; behavior fusion runs on-device pattern logic.
- Multi-agent explainability: touch, typing, appflow, honeypot are independently scored and fused.
- Deterministic reliability: scenario endpoints generate repeatable outcomes for live judging.
- Operational UX: dashboard visualizes level transitions, top factors, and event timeline.
