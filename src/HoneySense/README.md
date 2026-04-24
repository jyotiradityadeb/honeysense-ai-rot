# HoneySense - On-Device Behavioral Honeypots + Multi-Agent Anomaly Detection

HoneySense is a privacy-first behavioral security system that detects suspicious automation, deceptive flow patterns, and honeypot interactions in real time.

## Repository layout
- `core/` - FastAPI backend, anomaly agents, risk coordinator, deterministic demo mode.
- `mobile_app/react_native/` - React Native dashboard for live risk and event stream visualization.
- `scripts/` - Simulation helpers (API-based deterministic scenarios + ADB bot tap script).
- `tests/` - Backend validation tests.

## Backend quick start (Windows PowerShell)
```powershell
cd src/HoneySense/core
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn api.server:app --host 127.0.0.1 --port 8000 --reload
```

Open API docs: <http://127.0.0.1:8000/docs>

## Frontend quick start
```powershell
cd src/HoneySense/mobile_app/react_native
npm install
npm start
```

Run in browser (Expo web):
```powershell
npm run web
```

The dashboard polls the backend every ~1.2s. By default:
- Android emulator uses `http://10.0.2.2:8000`
- iOS / local desktop uses `http://127.0.0.1:8000`

Override with env var:
```powershell
$env:HONEY_API_BASE='http://127.0.0.1:8000'
npm start
```

## Deterministic demo mode
Run repeatable scenarios against the backend:
```powershell
cd src/HoneySense/core
.\.venv\Scripts\python demo_mode.py
```

Or from scripts folder:
```powershell
cd src/HoneySense
..\HoneySense\core\.venv\Scripts\python scripts\simulate_demo_api.py
```

Available scenarios:
- `normal_human`
- `suspicious_bot`
- `honeypot_trigger`
- `appflow_anomaly`
- `risk_escalation`

## API overview
- `GET /health` - Service health and mode
- `POST /event/touch` - Touch telemetry event
- `POST /event/key` - Typing interval event
- `POST /event/appflow` - App focus event
- `POST /honeypot/trigger` - Honeypot hit signal
- `GET /risk` - Fused risk score + level + top factors
- `GET /events?limit=60` - Recent event timeline
- `POST /reset` - Reset session state
- `GET /demo/scenarios` - List deterministic scenarios
- `POST /demo/scenario` - Run deterministic scenario

## Demo flow (judge-friendly)
1. Start backend and dashboard.
2. Press `Reset Session` in the dashboard.
3. Press `Normal Human Flow` and show LOW risk.
4. Press `Suspicious Bot Flow` and show risk jump.
5. Press `Trigger Honeypot` and show HIGH/CRITICAL escalation.
6. Open event stream and explain top factors from each agent.

## Notes
- Model file `core/honeysense_core/models/touch_autoencoder.tflite` remains a placeholder artifact in this version.
- Current scoring pipeline is deterministic heuristic logic tuned for reliable live demonstration.
