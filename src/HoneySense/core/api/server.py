from collections import deque
from datetime import datetime, timezone
import hashlib
import threading
import time
import uuid
from fastapi import BackgroundTasks, Body, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from typing import Deque, Dict

from honeysense_core.agents import AppFlowAgent, HoneypotAgent, TouchAgent, TypingAgent
from honeysense_core.coordinator import RiskCoordinator

app = FastAPI(title="HoneySense API", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

coord = RiskCoordinator()
touch = TouchAgent()
typing_agent = TypingAgent()
appflow = AppFlowAgent()
honeypot = HoneypotAgent()
event_log: Deque[Dict] = deque(maxlen=300)
protection_log: Deque[Dict] = deque(maxlen=120)

SCENARIOS = {
    "normal_human",
    "suspicious_bot",
    "stealth_bot",
    "honeypot_trigger",
    "appflow_anomaly",
    "risk_escalation",
}

ATTACK_PROFILES = {
    "credential_takeover": [
        ("Recon", "Adversary maps normal behavior baseline."),
        ("Bot Burst", "Automated touch and typing burst starts."),
        ("Stealth Mutation", "Bot introduces jitter to evade naive detectors."),
        ("Honeypot Contact", "Automation hits invisible trap controls."),
        ("Takeover Attempt", "High-value action sequence begins."),
    ],
    "overlay_fraud": [
        ("Recon", "Malicious flow monitors app transitions."),
        ("Appflow Loop", "Victim redirected between wallet and browser repeatedly."),
        ("Input Automation", "Injected event stream mimics user actions."),
        ("Honeypot Contact", "Overlay script taps hidden trap region."),
        ("Fraud Execution", "Unauthorized payment sequence initiated."),
    ],
}

attack_state = {
    "running": False,
    "campaign_id": "",
    "profile": "",
    "target": "",
    "phase": "Idle",
    "started_at": "",
    "completed_at": "",
    "stop_requested": False,
    "timeline": [],
}
attack_lock = threading.Lock()

honeytrap_state = {
    "armed": False,
    "persona": "",
    "channel": "",
    "lure_type": "",
    "lure_id": "",
    "engagement_count": 0,
    "last_actor": "",
    "last_action": "",
    "status": "idle",
    "started_at": "",
}

security_metrics = {
    "evaluated_actions": 0,
    "blocked_actions": 0,
    "stepped_up_actions": 0,
    "throttled_actions": 0,
    "prevented_loss_blocked": 0.0,
    "mitigated_exposure_total": 0.0,
    "last_decision_ts": "",
}


class TouchEvent(BaseModel):
    x: float
    y: float


class KeyEvent(BaseModel):
    dt: float  # inter-key interval ms


class AppFlowEvent(BaseModel):
    app: str


class ScenarioRequest(BaseModel):
    name: str


class AttackLaunchRequest(BaseModel):
    profile: str
    target: str = "phone-session-01"
    reset_first: bool = True


class ProtectedActionRequest(BaseModel):
    action: str
    value: float = 0.0
    metadata: Dict | None = None


class HoneytrapArmRequest(BaseModel):
    persona: str = "senior_citizen"
    channel: str = "chat"
    lure_type: str = "fake_bank_kyc_portal"


class HoneytrapContactRequest(BaseModel):
    actor: str = "scammer"
    action: str = "open_lure"
    detail: str = ""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _log_event(event_type: str, message: str, severity: str = "INFO", data: Dict | None = None):
    event_log.appendleft(
        {
            "ts": _utc_now(),
            "type": event_type,
            "severity": severity,
            "message": message,
            "data": data or {},
        }
    )


def _reset_state():
    touch.history = []
    typing_agent.iks = []
    appflow.flow.clear()
    honeypot.reset()
    event_log.clear()
    protection_log.clear()
    honeytrap_state["armed"] = False
    honeytrap_state["persona"] = ""
    honeytrap_state["channel"] = ""
    honeytrap_state["lure_type"] = ""
    honeytrap_state["lure_id"] = ""
    honeytrap_state["engagement_count"] = 0
    honeytrap_state["last_actor"] = ""
    honeytrap_state["last_action"] = ""
    honeytrap_state["status"] = "idle"
    honeytrap_state["started_at"] = ""
    security_metrics["evaluated_actions"] = 0
    security_metrics["blocked_actions"] = 0
    security_metrics["stepped_up_actions"] = 0
    security_metrics["throttled_actions"] = 0
    security_metrics["prevented_loss_blocked"] = 0.0
    security_metrics["mitigated_exposure_total"] = 0.0
    security_metrics["last_decision_ts"] = ""
    _log_event("system", "Session reset", "INFO")


def _scores() -> Dict[str, float]:
    return {
        "touch": touch.score(),
        "typing": typing_agent.score(),
        "appflow": appflow.score(),
        "honeypot": honeypot.score(),
    }


def _snapshot() -> Dict:
    scores = _scores()
    risk = coord.fuse(scores)
    total_weight = sum(coord.weights.values()) or 1.0
    contributions = {
        k: round((coord.weights.get(k, 0.0) * max(0.0, min(1.0, v))) / total_weight, 4)
        for k, v in scores.items()
    }
    ablation = {}
    for k in scores.keys():
        reduced = dict(scores)
        reduced[k] = 0.0
        ablation[k] = round(max(0.0, risk - coord.fuse(reduced)), 4)

    chain = "GENESIS"
    for ev in reversed(list(event_log)):
        payload = f"{chain}|{ev.get('ts','')}|{ev.get('type','')}|{ev.get('severity','')}|{ev.get('message','')}"
        chain = hashlib.sha256(payload.encode("utf-8")).hexdigest()

    level = coord.level(risk)
    if level == "LOW":
        recommendation = "No action needed. Continue passive monitoring."
    elif level == "MEDIUM":
        recommendation = "Enable step-up verification and monitor session."
    elif level == "HIGH":
        recommendation = "Throttle risky actions and challenge user presence."
    else:
        recommendation = "Block high-value actions and isolate session immediately."

    return {
        "risk": risk,
        "risk_level": level,
        "scores": scores,
        "contributions": contributions,
        "ablation": ablation,
        "evidence_hash": chain,
        "recommendation": recommendation,
        "defense_mode": _defense_mode(level),
        "top_factors": coord.explain(scores),
        "ts": _utc_now(),
    }


def _defense_mode(level: str) -> str:
    if level == "LOW":
        return "monitor"
    if level == "MEDIUM":
        return "step_up_auth"
    if level == "HIGH":
        return "throttle_and_challenge"
    return "hard_block_and_isolate"


def _evaluate_protected_action(action: str, value: float, metadata: Dict | None = None) -> Dict:
    snap = _snapshot()
    level = snap["risk_level"]
    risk = snap["risk"]
    honeypot_score = snap["scores"].get("honeypot", 0.0)
    decision = "ALLOW"
    reason = "Behavior appears normal."
    sensitive_actions = {
        "bank_transfer",
        "upi_payment",
        "account_recovery_reset",
        "wallet_withdrawal",
        "crypto_send",
    }

    # Hard policy override: if honeypot is triggered, sensitive actions are blocked regardless of fused score.
    if honeypot_score >= 0.6 and action in sensitive_actions:
        decision = "BLOCK"
        reason = "Hard honeypot policy: sensitive action blocked after trap engagement."
    if level == "MEDIUM":
        if decision != "BLOCK":
            decision = "STEP_UP"
            reason = "Extra verification required before sensitive action."
    elif level == "HIGH":
        if decision != "BLOCK":
            decision = "THROTTLE"
            reason = "Action throttled; suspicious automation indicators present."
    elif level == "CRITICAL":
        decision = "BLOCK"
        reason = "Action blocked due to critical fraud risk."

    rec = {
        "ts": _utc_now(),
        "action": action,
        "value": value,
        "risk": risk,
        "risk_level": level,
        "decision": decision,
        "reason": reason,
        "top_factors": snap["top_factors"],
        "metadata": metadata or {},
    }
    protection_log.appendleft(rec)
    security_metrics["evaluated_actions"] += 1
    security_metrics["last_decision_ts"] = rec["ts"]
    if decision == "BLOCK":
        security_metrics["blocked_actions"] += 1
        security_metrics["prevented_loss_blocked"] += max(0.0, value)
        security_metrics["mitigated_exposure_total"] += max(0.0, value)
    elif decision == "THROTTLE":
        security_metrics["throttled_actions"] += 1
        security_metrics["mitigated_exposure_total"] += max(0.0, value) * 0.5
    elif decision == "STEP_UP":
        security_metrics["stepped_up_actions"] += 1
        security_metrics["mitigated_exposure_total"] += max(0.0, value) * 0.2
    sev = "INFO" if decision == "ALLOW" else ("WARN" if decision in {"STEP_UP", "THROTTLE"} else "ALERT")
    _log_event("protection", f"{decision} {action} (value={value:.2f})", sev, {"reason": reason})
    return rec


def _arm_honeytrap(persona: str, channel: str, lure_type: str) -> Dict:
    lure_id = str(uuid.uuid4())[:10]
    honeytrap_state["armed"] = True
    honeytrap_state["persona"] = persona
    honeytrap_state["channel"] = channel
    honeytrap_state["lure_type"] = lure_type
    honeytrap_state["lure_id"] = lure_id
    honeytrap_state["engagement_count"] = 0
    honeytrap_state["last_actor"] = ""
    honeytrap_state["last_action"] = ""
    honeytrap_state["status"] = "armed_waiting"
    honeytrap_state["started_at"] = _utc_now()
    _log_event(
        "honeytrap",
        f"Honeytrap armed: persona={persona}, channel={channel}, lure={lure_type}, lure_id={lure_id}",
        "INFO",
    )
    return dict(honeytrap_state)


def _handle_honeytrap_contact(actor: str, action: str, detail: str = "") -> Dict:
    if not honeytrap_state["armed"]:
        _log_event("honeytrap", "Contact attempt ignored: honeytrap not armed.", "WARN")
        return {"status": "ignored", "message": "Honeytrap not armed.", "state": dict(honeytrap_state)}

    honeytrap_state["engagement_count"] += 1
    honeytrap_state["last_actor"] = actor
    honeytrap_state["last_action"] = action
    honeytrap_state["status"] = "engaged"
    _log_event("honeytrap", f"Actor={actor} action={action} detail={detail or '-'}", "ALERT")

    suspicious_actions = {"open_lure", "ask_otp", "submit_code", "tap_decoy", "request_remote_access"}
    if action in suspicious_actions:
        honeypot.trigger()
        if action in {"submit_code", "tap_decoy", "request_remote_access"}:
            honeypot.trigger()
        _evaluate_protected_action(
            "account_recovery_reset",
            50000.0,
            {
                "source": "honeytrap",
                "actor": actor,
                "action": action,
                "lure_id": honeytrap_state["lure_id"],
            },
        )

    return {"status": "engaged", "state": dict(honeytrap_state), "snapshot": _snapshot()}


def _disarm_honeytrap() -> Dict:
    honeytrap_state["armed"] = False
    honeytrap_state["status"] = "disarmed"
    _log_event("honeytrap", "Honeytrap disarmed by operator.", "INFO")
    return dict(honeytrap_state)


def _simulate_normal_human():
    for i in range(18):
        touch.update({"x": 120 + (i * 23) % 180, "y": 300 + (i * 31) % 220})
        typing_agent.update({"dt": 90 + (i % 7) * 35})
        appflow.update(["com.chat", "com.maps", "com.mail", "com.shop"][i % 4])


def _simulate_suspicious_bot():
    for _ in range(96):
        touch.update({"x": 420, "y": 860})
        typing_agent.update({"dt": 42})
        appflow.update("com.target.app")


def _simulate_honeypot_trigger():
    honeypot.trigger()


def _simulate_stealth_bot():
    # Evasive bot: jittered taps + very consistent typing + repetitive app loops.
    x = 380
    y = 780
    for i in range(48):
        jitter_x = ((i % 5) - 2) * 3
        jitter_y = ((i % 7) - 3) * 2
        touch.update({"x": x + jitter_x, "y": y + jitter_y})
        typing_agent.update({"dt": 63})
        appflow.update("com.wallet" if i % 2 == 0 else "com.sms")


def _simulate_appflow_anomaly():
    for i in range(30):
        appflow.update("com.target.app" if i % 2 == 0 else "com.browser")


def _simulate_risk_escalation():
    _simulate_normal_human()
    _simulate_suspicious_bot()
    for _ in range(2):
        _simulate_honeypot_trigger()
    _simulate_appflow_anomaly()


def _run_scenario(name: str):
    if name == "normal_human":
        _simulate_normal_human()
    elif name == "suspicious_bot":
        _simulate_suspicious_bot()
    elif name == "stealth_bot":
        _simulate_stealth_bot()
    elif name == "honeypot_trigger":
        _simulate_honeypot_trigger()
    elif name == "appflow_anomaly":
        _simulate_appflow_anomaly()
    elif name == "risk_escalation":
        _simulate_risk_escalation()
    else:
        raise ValueError(f"Unknown scenario: {name}")


def _attack_mark(campaign_id: str, phase: str, message: str, severity: str = "ALERT", data: Dict | None = None):
    stamp = _utc_now()
    with attack_lock:
        if attack_state["campaign_id"] != campaign_id:
            return
        attack_state["phase"] = phase
        attack_state["timeline"].append(
            {"ts": stamp, "phase": phase, "message": message, "severity": severity, "data": data or {}}
        )
    _log_event("attack", f"[{phase}] {message}", severity, data)


def _attack_apply_phase(profile: str, phase: str):
    if phase == "Recon":
        _simulate_normal_human()
    elif phase == "Bot Burst":
        _simulate_suspicious_bot()
    elif phase == "Stealth Mutation":
        _simulate_stealth_bot()
    elif phase == "Honeypot Contact":
        _simulate_honeypot_trigger()
    elif phase == "Takeover Attempt":
        _simulate_risk_escalation()
        _evaluate_protected_action("bank_transfer", 25000.0, {"source": "credential_takeover"})
    elif phase == "Appflow Loop":
        _simulate_appflow_anomaly()
    elif phase == "Input Automation":
        _simulate_stealth_bot()
    elif phase == "Fraud Execution":
        _simulate_risk_escalation()
        _evaluate_protected_action("upi_payment", 14999.0, {"source": "overlay_fraud"})


def _execute_attack_campaign(campaign_id: str, profile: str):
    phases = ATTACK_PROFILES[profile]
    try:
        for phase, msg in phases:
            with attack_lock:
                if attack_state["stop_requested"] or attack_state["campaign_id"] != campaign_id:
                    _attack_mark(campaign_id, "Stopped", "Campaign interrupted by operator.", "WARN")
                    return
            _attack_mark(campaign_id, phase, msg)
            _attack_apply_phase(profile, phase)
            time.sleep(1.2)
        _attack_mark(campaign_id, "Containment", "Autonomous policy recommends containment and action gating.", "ALERT")
    finally:
        with attack_lock:
            if attack_state["campaign_id"] == campaign_id:
                attack_state["running"] = False
                attack_state["completed_at"] = _utc_now()
                attack_state["stop_requested"] = False


_reset_state()


@app.get("/health")
def health():
    return {"ok": True, "service": "HoneySense API", "mode": "on-device-demo"}


@app.post("/event/touch")
def post_touch(ev: TouchEvent):
    touch.update(ev.model_dump())
    _log_event("touch", f"Touch event at ({ev.x:.0f}, {ev.y:.0f})")
    return {"status": "ok"}


@app.post("/event/key")
def post_key(ev: KeyEvent):
    typing_agent.update(ev.model_dump())
    _log_event("typing", f"Inter-key interval {ev.dt:.1f}ms")
    return {"status": "ok"}


@app.post("/event/appflow")
def post_appflow(ev: AppFlowEvent):
    appflow.update(ev.app)
    _log_event("appflow", f"App focus changed to {ev.app}")
    return {"status": "ok"}


@app.post("/honeypot/trigger")
def honeypot_trigger(payload: Dict = Body(default={})):
    honeypot.trigger()
    _log_event("honeypot", "Behavioral honeypot was triggered", "ALERT", payload)
    return {"status": "trapped"}


@app.get("/risk")
def get_risk():
    return _snapshot()


@app.get("/events")
def get_events(limit: int = 60):
    safe_limit = max(1, min(200, limit))
    return {"events": list(event_log)[:safe_limit]}


@app.get("/protection/decisions")
def protection_decisions(limit: int = 20):
    safe_limit = max(1, min(100, limit))
    return {"decisions": list(protection_log)[:safe_limit]}


@app.get("/security/metrics")
def security_metrics_view():
    return {
        "metrics": dict(security_metrics),
        "snapshot": _snapshot(),
    }


@app.post("/protected-action")
def protected_action(req: ProtectedActionRequest):
    return {"status": "ok", "result": _evaluate_protected_action(req.action, req.value, req.metadata)}


@app.get("/soc/report")
def soc_report():
    report_id = f"SOC-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{str(uuid.uuid4())[:6].upper()}"
    snap = _snapshot()
    decisions = list(protection_log)[:25]
    events = list(event_log)[:80]
    high_sev = [e for e in events if e.get("severity") in {"ALERT", "WARN"}]
    report = {
        "report_id": report_id,
        "generated_at": _utc_now(),
        "summary": {
            "risk": snap["risk"],
            "risk_level": snap["risk_level"],
            "defense_mode": snap["defense_mode"],
            "recommendation": snap["recommendation"],
            "prevented_loss_blocked": round(security_metrics["prevented_loss_blocked"], 2),
            "mitigated_exposure_total": round(security_metrics["mitigated_exposure_total"], 2),
        },
        "top_factors": snap["top_factors"],
        "evidence_hash": snap["evidence_hash"],
        "security_metrics": dict(security_metrics),
        "honeytrap_state": dict(honeytrap_state),
        "attack_state": {
            "running": attack_state["running"],
            "campaign_id": attack_state["campaign_id"],
            "profile": attack_state["profile"],
            "phase": attack_state["phase"],
            "timeline": list(attack_state["timeline"][-30:]),
        },
        "protection_decisions": decisions,
        "alerts_and_warnings": high_sev,
        "recent_events": events,
    }
    _log_event("soc", f"SOC report generated: {report_id}", "INFO")
    return report


@app.get("/honeytrap/status")
def honeytrap_status():
    return {"status": dict(honeytrap_state), "snapshot": _snapshot()}


@app.post("/honeytrap/arm")
def honeytrap_arm(req: HoneytrapArmRequest):
    return {"status": "armed", "honeytrap": _arm_honeytrap(req.persona, req.channel, req.lure_type), "snapshot": _snapshot()}


@app.post("/honeytrap/contact")
def honeytrap_contact(req: HoneytrapContactRequest):
    return _handle_honeytrap_contact(req.actor, req.action, req.detail)


@app.post("/honeytrap/disarm")
def honeytrap_disarm():
    return {"status": "disarmed", "honeytrap": _disarm_honeytrap(), "snapshot": _snapshot()}


@app.post("/reset")
def reset():
    with attack_lock:
        attack_state["stop_requested"] = True
        attack_state["running"] = False
        attack_state["phase"] = "Idle"
        attack_state["completed_at"] = _utc_now()
    _reset_state()
    return {"status": "reset", "snapshot": _snapshot()}


@app.get("/attack/profiles")
def attack_profiles():
    return {"profiles": sorted(ATTACK_PROFILES.keys())}


@app.get("/attack/status")
def attack_status():
    with attack_lock:
        state = dict(attack_state)
        state["timeline"] = list(attack_state["timeline"][-20:])
    return {"status": state, "snapshot": _snapshot()}


@app.post("/attack/stop")
def attack_stop():
    with attack_lock:
        attack_state["stop_requested"] = True
        attack_state["phase"] = "Stopping"
    _log_event("attack", "Operator requested campaign stop.", "WARN")
    return {"status": "stopping"}


@app.post("/attack/launch")
def attack_launch(req: AttackLaunchRequest, bg: BackgroundTasks):
    if req.profile not in ATTACK_PROFILES:
        return {"status": "error", "message": "Unknown attack profile", "valid": sorted(ATTACK_PROFILES.keys())}

    with attack_lock:
        if attack_state["running"]:
            return {"status": "error", "message": "Attack campaign already running", "campaign_id": attack_state["campaign_id"]}

        campaign_id = str(uuid.uuid4())[:8]
        attack_state["running"] = True
        attack_state["campaign_id"] = campaign_id
        attack_state["profile"] = req.profile
        attack_state["target"] = req.target
        attack_state["phase"] = "Initializing"
        attack_state["started_at"] = _utc_now()
        attack_state["completed_at"] = ""
        attack_state["stop_requested"] = False
        attack_state["timeline"] = []

    if req.reset_first:
        _reset_state()

    _attack_mark(campaign_id, "Initializing", f"Campaign {campaign_id} targeting {req.target}")
    bg.add_task(_execute_attack_campaign, campaign_id, req.profile)
    return {"status": "launched", "campaign_id": campaign_id, "profile": req.profile, "target": req.target}


@app.get("/admin", response_class=HTMLResponse)
def admin_console():
    return """
<!doctype html>
<html>
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>HoneySense Admin Attack Console</title>
  <style>
    body{font-family:ui-sans-serif,system-ui;background:#06131d;color:#e8f2f7;margin:0;padding:24px}
    h1{margin:0 0 8px;font-size:28px}
    .grid{display:grid;grid-template-columns:1.2fr 1fr;gap:16px}
    .card{background:#0d1e2a;border:1px solid #1c3b4c;border-radius:14px;padding:14px}
    button{background:#17384b;color:#eaf4f8;border:1px solid #2e6078;border-radius:10px;padding:10px 12px;margin:6px 6px 0 0;cursor:pointer}
    button:hover{filter:brightness(1.12)}
    .danger{background:#47202a;border-color:#7b3043}
    .wow{background:#4a3516;border-color:#8e6630}
    .kv{margin:6px 0;color:#9ec2d1}
    .big{font-size:34px;font-weight:900}
    .low{color:#2eed96}.medium{color:#f6b83d}.high{color:#ff7a59}.critical{color:#ff365e}
    #events,#timeline,#decisions{max-height:280px;overflow:auto;white-space:pre-wrap;font-size:12px;line-height:1.35;background:#081722;padding:10px;border-radius:8px}
  </style>
</head>
<body>
  <h1>HoneySense Admin Attack Console</h1>
  <div class="kv">Use this panel to simulate adversary campaigns against the phone session in real time.</div>
  <div class="grid">
    <div class="card">
      <h3>Attack Orchestration</h3>
      <button class="wow" onclick="launch('credential_takeover')">Launch Credential Takeover</button>
      <button class="wow" onclick="launch('overlay_fraud')">Launch Overlay Fraud</button>
      <button onclick="scenario('stealth_bot')">Inject Stealth Bot</button>
      <button onclick="scenario('honeypot_trigger')">Trigger Honeypot</button>
      <button onclick="scenario('risk_escalation')">Run Full Escalation</button>
      <button class="danger" onclick="simulateProtectedAction()">Simulate $25k Transfer</button>
      <button class="wow" onclick="armHoneytrap()">Arm Scammer Honeytrap</button>
      <button class="danger" onclick="simulateScammer('ask_otp')">Simulate Scammer OTP Bait</button>
      <button class="danger" onclick="simulateScammer('request_remote_access')">Simulate Remote Access Scam</button>
      <button onclick="disarmHoneytrap()">Disarm Honeytrap</button>
      <button class="wow" onclick="downloadSocReport()">One-Click SOC Report</button>
      <button onclick="resetSession()">Reset Session</button>
      <button class="danger" onclick="stopAttack()">Stop Campaign</button>
      <div class="kv" id="attackMeta">Campaign: idle</div>
      <h4>Attack Timeline</h4>
      <div id="timeline">No campaign events yet.</div>
    </div>
    <div class="card">
      <h3>Live Risk Telemetry</h3>
      <div class="big" id="risk">0.0%</div>
      <div class="kv" id="level">LOW</div>
      <div class="kv" id="rec">Recommendation: waiting...</div>
      <div class="kv" id="defense">Defense mode: -</div>
      <div class="kv" id="loss">Prevented loss (blocked): ₹0.00</div>
      <div class="kv" id="mitigated">Mitigated exposure total: ₹0.00</div>
      <div class="kv" id="report">Last SOC report: -</div>
      <div class="kv" id="hash">Evidence hash: -</div>
      <h4>Recent Events</h4>
      <div id="events">No events yet.</div>
      <h4>Protection Decisions</h4>
      <div id="decisions">No decisions yet.</div>
    </div>
  </div>
  <script>
    async function j(url, opt){const r=await fetch(url,opt);return r.json();}
    function cls(level){return (level||'LOW').toLowerCase();}
    async function refresh(){
      const [risk, ev, st, pd, sm] = await Promise.all([
        j('/risk'),
        j('/events?limit=12'),
        j('/attack/status'),
        j('/protection/decisions?limit=8'),
        j('/security/metrics'),
      ]);
      const pct=(risk.risk*100).toFixed(1)+'%';
      const level=(risk.risk_level||'LOW');
      const riskEl=document.getElementById('risk');
      riskEl.textContent=pct;
      riskEl.className='big '+cls(level);
      document.getElementById('level').textContent='Level: '+level;
      document.getElementById('rec').textContent='Recommendation: '+(risk.recommendation||'-');
      document.getElementById('defense').textContent='Defense mode: '+(risk.defense_mode||'-');
      document.getElementById('hash').textContent='Evidence hash: '+((risk.evidence_hash||'').slice(0,24)+'...');
      const m=(sm.metrics||{});
      document.getElementById('loss').textContent='Prevented loss (blocked): ₹'+Number(m.prevented_loss_blocked||0).toFixed(2);
      document.getElementById('mitigated').textContent='Mitigated exposure total: ₹'+Number(m.mitigated_exposure_total||0).toFixed(2);
      document.getElementById('events').textContent=(ev.events||[]).map(x=>`[${x.severity}] ${x.type} :: ${x.message}`).join('\\n')||'No events yet.';
      document.getElementById('decisions').textContent=(pd.decisions||[]).map(x=>`[${x.decision}] ${x.action} ${x.value} @ ${x.risk_level} :: ${x.reason}`).join('\\n')||'No decisions yet.';
      const s=st.status||{};
      document.getElementById('attackMeta').textContent=`Campaign ${s.campaign_id||'idle'} | ${s.profile||'-'} | ${s.phase||'Idle'} | running=${!!s.running}`;
      document.getElementById('timeline').textContent=(s.timeline||[]).map(x=>`[${x.severity}] ${x.phase}: ${x.message}`).join('\\n')||'No campaign events yet.';
    }
    async function launch(profile){ await j('/attack/launch',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({profile,target:'judge-demo-phone',reset_first:false})}); await refresh(); }
    async function stopAttack(){ await j('/attack/stop',{method:'POST'}); await refresh(); }
    async function scenario(name){ await j('/demo/scenario',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name})}); await refresh(); }
    async function resetSession(){ await j('/reset',{method:'POST'}); await refresh(); }
    async function simulateProtectedAction(){
      await j('/protected-action',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'bank_transfer',value:25000,metadata:{source:'admin-console'}})});
      await refresh();
    }
    async function armHoneytrap(){
      await j('/honeytrap/arm',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({persona:'trusting_user',channel:'chat',lure_type:'fake_bank_kyc_portal'})});
      await refresh();
    }
    async function simulateScammer(action){
      await j('/honeytrap/contact',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({actor:'scammer',action,detail:'admin-console simulation'})});
      await refresh();
    }
    async function disarmHoneytrap(){
      await j('/honeytrap/disarm',{method:'POST'});
      await refresh();
    }
    async function downloadSocReport(){
      const report = await j('/soc/report');
      const id = report.report_id || 'soc-report';
      document.getElementById('report').textContent='Last SOC report: '+id;
      const blob = new Blob([JSON.stringify(report,null,2)], {type:'application/json'});
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${id}.json`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      await refresh();
    }
    setInterval(refresh,1200); refresh();
  </script>
</body>
</html>
"""


@app.get("/demo/scenarios")
def demo_scenarios():
    return {"scenarios": sorted(SCENARIOS)}


@app.post("/demo/scenario")
def run_demo_scenario(req: ScenarioRequest):
    if req.name not in SCENARIOS:
        return {
            "status": "error",
            "message": f"Unknown scenario '{req.name}'",
            "valid": sorted(SCENARIOS),
        }
    _run_scenario(req.name)
    _log_event("scenario", f"Scenario executed: {req.name}", "INFO")
    return {"status": "ok", "scenario": req.name, "snapshot": _snapshot()}
