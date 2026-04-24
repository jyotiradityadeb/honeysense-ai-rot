import React, {useEffect, useMemo, useState} from 'react';
import {
  SafeAreaView,
  View,
  Text,
  TouchableOpacity,
  StyleSheet,
  ScrollView,
  ActivityIndicator,
} from 'react-native';
import {
  armHoneytrap,
  disarmHoneytrap,
  evaluateProtectedAction,
  emitAppFlow,
  emitHumanKey,
  emitHumanTouch,
  getApiBase,
  getEvents,
  getHoneytrapStatus,
  getSecurityMetrics,
  getProtectionDecisions,
  getRisk,
  generateSocReport,
  honeytrapContact,
  resetSession,
  runScenario,
  triggerHoneypot,
} from './src/lib/api';

const LEVEL_STYLES = {
  LOW: '#2EED96',
  MEDIUM: '#F6B83D',
  HIGH: '#FF7A59',
  CRITICAL: '#FF365E',
};

const SCENARIOS = [
  {id: 'normal_human', label: 'Normal Human Flow'},
  {id: 'suspicious_bot', label: 'Suspicious Bot Flow'},
  {id: 'stealth_bot', label: 'Stealth Bot Evasion'},
  {id: 'honeypot_trigger', label: 'Trigger Honeypot'},
  {id: 'appflow_anomaly', label: 'Appflow Anomaly'},
  {id: 'risk_escalation', label: 'Full Escalation'},
];

function withTimeout(promise, timeoutMs, label) {
  let timeoutId;
  const timeoutPromise = new Promise((_, reject) => {
    timeoutId = setTimeout(() => reject(new Error(`${label} timed out after ${timeoutMs}ms`)), timeoutMs);
  });
  return Promise.race([promise, timeoutPromise]).finally(() => clearTimeout(timeoutId));
}

function prettyTs(ts) {
  try {
    return new Date(ts).toLocaleTimeString();
  } catch (e) {
    return ts;
  }
}

export default function App() {
  const [risk, setRisk] = useState(0);
  const [riskLevel, setRiskLevel] = useState('LOW');
  const [scores, setScores] = useState({});
  const [factors, setFactors] = useState([]);
  const [contributions, setContributions] = useState({});
  const [ablation, setAblation] = useState({});
  const [recommendation, setRecommendation] = useState('');
  const [defenseMode, setDefenseMode] = useState('monitor');
  const [evidenceHash, setEvidenceHash] = useState('');
  const [decisions, setDecisions] = useState([]);
  const [metrics, setMetrics] = useState({});
  const [lastReportId, setLastReportId] = useState('');
  const [honeytrap, setHoneytrap] = useState({status: 'idle', armed: false});
  const [events, setEvents] = useState([]);
  const [busy, setBusy] = useState(false);
  const [lastAction, setLastAction] = useState('System ready');
  const [error, setError] = useState('');

  const riskPct = (risk * 100).toFixed(1);
  const accent = LEVEL_STYLES[riskLevel] || LEVEL_STYLES.LOW;

  const sortedScores = useMemo(
    () =>
      Object.entries(scores)
        .sort((a, b) => b[1] - a[1])
        .map(([k, v]) => ({name: k, value: Math.round(v * 100)})),
    [scores],
  );
  const sortedContrib = useMemo(
    () =>
      Object.entries(contributions)
        .sort((a, b) => b[1] - a[1])
        .map(([k, v]) => ({name: k, value: Math.round(v * 1000) / 10})),
    [contributions],
  );

  async function refresh() {
    try {
      const [riskData, eventData, decisionData, honeyData, securityData] = await withTimeout(
        Promise.all([getRisk(), getEvents(18), getProtectionDecisions(8), getHoneytrapStatus(), getSecurityMetrics()]),
        7000,
        'refresh',
      );
      setRisk(riskData.risk || 0);
      setRiskLevel(riskData.risk_level || 'LOW');
      setScores(riskData.scores || {});
      setFactors(riskData.top_factors || []);
      setContributions(riskData.contributions || {});
      setAblation(riskData.ablation || {});
      setRecommendation(riskData.recommendation || '');
      setDefenseMode(riskData.defense_mode || 'monitor');
      setEvidenceHash(riskData.evidence_hash || '');
      setEvents(eventData || []);
      setDecisions(decisionData || []);
      setHoneytrap((honeyData && honeyData.status) || {status: 'idle', armed: false});
      setMetrics((securityData && securityData.metrics) || {});
      setError('');
    } catch (e) {
      setError(`Backend unavailable at ${getApiBase()}. Start HoneySense API at this URL.`);
    }
  }

  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, 1200);
    return () => clearInterval(timer);
  }, []);

  async function runAndRefresh(actionText, fn) {
    if (busy) {
      return;
    }
    setBusy(true);
    try {
      await withTimeout(fn(), 7000, actionText);
      setLastAction(actionText);
      await withTimeout(refresh(), 7000, 'post-action refresh');
    } catch (e) {
      setError(`Action failed: ${e?.message || 'unknown error'}`);
    } finally {
      setBusy(false);
    }
  }

  async function runJudgeWowMode() {
    await runAndRefresh('Judge Wow Mode: reset', () => resetSession());
    for (const step of ['normal_human', 'stealth_bot', 'honeypot_trigger', 'risk_escalation']) {
      await new Promise(resolve => setTimeout(resolve, 700));
      await runAndRefresh(`Judge Wow Mode: ${step}`, () => runScenario(step));
    }
  }

  return (
    <SafeAreaView style={styles.root}>
      <View style={styles.backgroundGlowTop} />
      <View style={styles.backgroundGlowBottom} />
      <ScrollView contentContainerStyle={styles.container}>
        <Text style={styles.eyebrow}>HONEY SENSE SECURITY OPERATIONS</Text>
        <Text style={styles.title}>Behavioral Threat Dashboard</Text>
        <Text style={styles.subtitle}>API: {getApiBase()}</Text>
        <Text style={styles.subtitle}>Defense mode: {defenseMode}</Text>
        <Text style={styles.subtitle}>Honeytrap: {honeytrap.armed ? `ARMED (${honeytrap.status})` : 'DISARMED'}</Text>
        <Text style={styles.subtitle}>Prevented loss: ₹{Number(metrics.prevented_loss_blocked || 0).toFixed(2)}</Text>
        <Text style={styles.subtitle}>Mitigated exposure: ₹{Number(metrics.mitigated_exposure_total || 0).toFixed(2)}</Text>

        <View style={styles.riskCard}>
          <View style={styles.riskHeader}>
            <Text style={styles.riskLabel}>Live Risk</Text>
            <View style={[styles.levelBadge, {borderColor: accent}]}> 
              <Text style={[styles.levelText, {color: accent}]}>{riskLevel}</Text>
            </View>
          </View>
          <Text style={[styles.riskValue, {color: accent}]}>{riskPct}%</Text>
          <View style={styles.progressTrack}>
            <View style={[styles.progressFill, {width: `${riskPct}%`, backgroundColor: accent}]} />
          </View>
          <Text style={styles.cardHint}>Top factors: {factors.join(' | ') || 'Collecting telemetry...'}</Text>
        </View>

        <View style={styles.panel}>
          <Text style={styles.panelTitle}>Agent Signals</Text>
          {sortedScores.map(item => (
            <View key={item.name} style={styles.scoreRow}>
              <Text style={styles.scoreName}>{item.name}</Text>
              <Text style={styles.scoreValue}>{item.value}%</Text>
            </View>
          ))}
        </View>

        <View style={styles.panel}>
          <Text style={styles.panelTitle}>Demo Controls</Text>
          <View style={styles.buttonGrid}>
            {SCENARIOS.map(s => (
              <TouchableOpacity
                key={s.id}
                style={[styles.actionButton, busy ? styles.disabledButton : null]}
                disabled={busy}
                onPress={() => runAndRefresh(`Scenario: ${s.label}`, () => runScenario(s.id))}>
                <Text style={styles.buttonText}>{s.label}</Text>
              </TouchableOpacity>
            ))}
          </View>

          <TouchableOpacity
            style={[styles.actionButton, styles.safeButton, busy ? styles.disabledButton : null]}
            disabled={busy}
            onPress={() =>
              runAndRefresh('Manual safe interaction', async () => {
                await emitHumanTouch(152, 412);
                await emitHumanKey(175);
                await emitAppFlow('com.chat');
              })
            }>
            <Text style={styles.buttonText}>Manual Safe Interaction</Text>
          </TouchableOpacity>

          <TouchableOpacity
            style={[styles.actionButton, styles.alertButton, busy ? styles.disabledButton : null]}
            disabled={busy}
            onPress={() => runAndRefresh('Honeypot manually triggered', () => triggerHoneypot())}>
            <Text style={styles.buttonText}>Force Honeypot Trigger</Text>
          </TouchableOpacity>

          <TouchableOpacity
            style={[styles.actionButton, styles.resetButton, busy ? styles.disabledButton : null]}
            disabled={busy}
            onPress={() => runAndRefresh('Session reset', () => resetSession())}>
            <Text style={styles.buttonText}>Reset Session</Text>
          </TouchableOpacity>

          <TouchableOpacity
            style={[styles.actionButton, styles.wowButton, busy ? styles.disabledButton : null]}
            disabled={busy}
            onPress={runJudgeWowMode}>
            <Text style={styles.buttonText}>Judge Wow Mode (Auto)</Text>
          </TouchableOpacity>

          <TouchableOpacity
            style={[styles.actionButton, styles.protectButton, busy ? styles.disabledButton : null]}
            disabled={busy}
            onPress={() =>
              runAndRefresh('Protected transfer evaluation', () =>
                evaluateProtectedAction('bank_transfer', 25000, {source: 'phone-dashboard'}),
              )
            }>
            <Text style={styles.buttonText}>Simulate Protected $25k Transfer</Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={[styles.actionButton, styles.reportButton, busy ? styles.disabledButton : null]}
            disabled={busy}
            onPress={() =>
              runAndRefresh('SOC report generated', async () => {
                const report = await generateSocReport();
                setLastReportId(report.report_id || '');
              })
            }>
            <Text style={styles.buttonText}>Generate SOC Incident Report</Text>
          </TouchableOpacity>

          <Text style={styles.lastAction}>Last action: {lastAction}</Text>
          {!!lastReportId && <Text style={styles.lastAction}>Last SOC report: {lastReportId}</Text>}
        </View>

        <View style={styles.panel}>
          <Text style={styles.panelTitle}>Security Explainability</Text>
          <Text style={styles.explainText}>Recommendation: {recommendation || 'Collecting evidence...'}</Text>
          {sortedContrib.map(item => (
            <Text key={item.name} style={styles.explainText}>
              Contribution {item.name}: {item.value}%
            </Text>
          ))}
          <Text style={styles.explainText}>
            Honeypot risk delta: {Math.round((ablation.honeypot || 0) * 1000) / 10}%
          </Text>
          <Text style={styles.hashText}>
            Evidence hash: {evidenceHash ? `${evidenceHash.slice(0, 20)}...` : 'pending'}
          </Text>
        </View>

        <View style={styles.panel}>
          <Text style={styles.panelTitle}>Scammer Honeytrap</Text>
          <Text style={styles.explainText}>
            Lure ID: {honeytrap.lure_id || 'not armed'} | Engagements: {honeytrap.engagement_count || 0}
          </Text>
          <TouchableOpacity
            style={[styles.actionButton, styles.honeytrapButton, busy ? styles.disabledButton : null]}
            disabled={busy}
            onPress={() => runAndRefresh('Honeytrap armed', () => armHoneytrap('trusting_user', 'chat', 'fake_bank_kyc_portal'))}>
            <Text style={styles.buttonText}>Arm Honeytrap Lure</Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={[styles.actionButton, styles.alertButton, busy ? styles.disabledButton : null]}
            disabled={busy}
            onPress={() => runAndRefresh('Scammer OTP bait simulated', () => honeytrapContact('ask_otp', 'Scammer asks OTP via fake KYC chat'))}>
            <Text style={styles.buttonText}>Simulate Scammer OTP Bait</Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={[styles.actionButton, styles.alertButton, busy ? styles.disabledButton : null]}
            disabled={busy}
            onPress={() => runAndRefresh('Remote access scam simulated', () => honeytrapContact('request_remote_access', 'Scammer pushes remote app install'))}>
            <Text style={styles.buttonText}>Simulate Remote Access Scam</Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={[styles.actionButton, styles.resetButton, busy ? styles.disabledButton : null]}
            disabled={busy}
            onPress={() => runAndRefresh('Honeytrap disarmed', () => disarmHoneytrap())}>
            <Text style={styles.buttonText}>Disarm Honeytrap</Text>
          </TouchableOpacity>
        </View>

        <View style={styles.panel}>
          <Text style={styles.panelTitle}>Event Stream</Text>
          {events.length === 0 && <Text style={styles.emptyText}>No events yet.</Text>}
          {events.map((ev, idx) => (
            <View key={`${ev.ts}-${idx}`} style={styles.eventRow}>
              <Text style={styles.eventTime}>{prettyTs(ev.ts)}</Text>
              <Text style={[styles.eventSeverity, ev.severity === 'ALERT' ? styles.alertSeverity : null]}>{ev.severity}</Text>
              <Text style={styles.eventMessage}>{ev.message}</Text>
            </View>
          ))}
        </View>

        <View style={styles.panel}>
          <Text style={styles.panelTitle}>Protection Decisions</Text>
          {decisions.length === 0 && <Text style={styles.emptyText}>No protected actions yet.</Text>}
          {decisions.map((d, idx) => (
            <View key={`${d.ts}-${idx}`} style={styles.eventRow}>
              <Text style={styles.eventTime}>{prettyTs(d.ts)}</Text>
              <Text style={[styles.eventSeverity, d.decision === 'BLOCK' ? styles.alertSeverity : null]}>
                {d.decision} {d.action} ({d.value})
              </Text>
              <Text style={styles.eventMessage}>{d.reason}</Text>
            </View>
          ))}
        </View>

        {busy && (
          <View style={styles.busyRow}>
            <ActivityIndicator color="#1EE6A8" />
            <Text style={styles.busyText}>Running action...</Text>
          </View>
        )}

        {!!error && <Text style={styles.errorText}>{error}</Text>}
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
    backgroundColor: '#071218',
  },
  backgroundGlowTop: {
    position: 'absolute',
    top: -80,
    right: -70,
    width: 220,
    height: 220,
    borderRadius: 110,
    backgroundColor: '#0C2D3C',
    opacity: 0.75,
  },
  backgroundGlowBottom: {
    position: 'absolute',
    bottom: -120,
    left: -80,
    width: 260,
    height: 260,
    borderRadius: 130,
    backgroundColor: '#122330',
    opacity: 0.8,
  },
  container: {
    paddingHorizontal: 16,
    paddingTop: 16,
    paddingBottom: 28,
  },
  eyebrow: {
    color: '#52BFD7',
    fontSize: 11,
    letterSpacing: 1.1,
    fontWeight: '700',
  },
  title: {
    color: '#F2F8FB',
    fontSize: 28,
    fontWeight: '800',
    marginTop: 6,
  },
  subtitle: {
    color: '#85A8B5',
    marginTop: 6,
    marginBottom: 12,
  },
  riskCard: {
    backgroundColor: '#0D1B24',
    borderRadius: 16,
    padding: 14,
    borderWidth: 1,
    borderColor: '#1E3442',
    marginBottom: 12,
  },
  riskHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  riskLabel: {
    color: '#AFC3CC',
    fontSize: 14,
    fontWeight: '700',
  },
  levelBadge: {
    borderWidth: 1,
    borderRadius: 999,
    paddingHorizontal: 10,
    paddingVertical: 4,
  },
  levelText: {
    fontSize: 12,
    fontWeight: '800',
    letterSpacing: 0.7,
  },
  riskValue: {
    marginTop: 8,
    fontSize: 42,
    fontWeight: '900',
  },
  progressTrack: {
    marginTop: 8,
    height: 8,
    borderRadius: 6,
    backgroundColor: '#19303C',
    overflow: 'hidden',
  },
  progressFill: {
    height: '100%',
  },
  cardHint: {
    color: '#8DA7B1',
    marginTop: 10,
    fontSize: 12,
  },
  panel: {
    backgroundColor: '#0C1922',
    borderRadius: 14,
    borderWidth: 1,
    borderColor: '#1A2F3D',
    padding: 12,
    marginBottom: 12,
  },
  panelTitle: {
    color: '#E8F3F8',
    fontSize: 16,
    fontWeight: '700',
    marginBottom: 8,
  },
  scoreRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingVertical: 5,
    borderBottomColor: '#162C38',
    borderBottomWidth: 1,
  },
  scoreName: {
    color: '#B6CBD4',
    textTransform: 'capitalize',
  },
  scoreValue: {
    color: '#EFF9FD',
    fontWeight: '700',
  },
  buttonGrid: {
    marginBottom: 8,
  },
  actionButton: {
    backgroundColor: '#133040',
    borderRadius: 10,
    borderWidth: 1,
    borderColor: '#245067',
    paddingVertical: 10,
    paddingHorizontal: 12,
    marginBottom: 8,
  },
  buttonText: {
    color: '#EAF7FB',
    fontWeight: '700',
    fontSize: 13,
  },
  safeButton: {
    backgroundColor: '#143425',
    borderColor: '#2A6A4B',
  },
  alertButton: {
    backgroundColor: '#3A1C23',
    borderColor: '#6E2A3B',
  },
  resetButton: {
    backgroundColor: '#242B33',
    borderColor: '#3D4D5E',
  },
  wowButton: {
    backgroundColor: '#3D2A12',
    borderColor: '#6E4A1F',
  },
  honeytrapButton: {
    backgroundColor: '#3a2a4a',
    borderColor: '#6e4da0',
  },
  protectButton: {
    backgroundColor: '#1e2449',
    borderColor: '#3c4b9a',
  },
  reportButton: {
    backgroundColor: '#2f2f10',
    borderColor: '#7d7d30',
  },
  disabledButton: {
    opacity: 0.55,
  },
  lastAction: {
    color: '#89A7B4',
    marginTop: 4,
    fontSize: 12,
  },
  eventRow: {
    borderBottomColor: '#172C39',
    borderBottomWidth: 1,
    paddingVertical: 7,
  },
  eventTime: {
    color: '#809BA8',
    fontSize: 11,
  },
  eventSeverity: {
    color: '#86C0D3',
    fontSize: 11,
    fontWeight: '700',
    marginTop: 2,
  },
  alertSeverity: {
    color: '#FF6E89',
  },
  eventMessage: {
    color: '#D0E1E8',
    marginTop: 2,
    fontSize: 13,
  },
  emptyText: {
    color: '#89A0AA',
    fontSize: 12,
  },
  busyRow: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  busyText: {
    color: '#A3BCC7',
    marginLeft: 8,
  },
  errorText: {
    marginTop: 10,
    color: '#FF839A',
    fontWeight: '700',
  },
  explainText: {
    color: '#BFD3DB',
    marginBottom: 6,
    fontSize: 12,
  },
  hashText: {
    color: '#78D7FF',
    marginTop: 4,
    fontSize: 12,
    fontWeight: '700',
  },
});
