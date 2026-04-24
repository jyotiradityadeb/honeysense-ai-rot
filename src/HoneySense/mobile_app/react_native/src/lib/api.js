
import axios from 'axios';
import {NativeModules, Platform} from 'react-native';

function detectBundlerHost() {
  const scriptURL = NativeModules?.SourceCode?.scriptURL || '';
  const m = scriptURL.match(/^https?:\/\/([^/:]+)/i);
  return m ? m[1] : '';
}

const configuredBase =
  (global?.process?.env?.EXPO_PUBLIC_API_BASE || global?.process?.env?.HONEY_API_BASE || '').trim();
const detectedHost = detectBundlerHost();
const fallbackBase = detectedHost
  ? `http://${detectedHost}:8000`
  : Platform.OS === 'android'
    ? 'http://10.0.2.2:8000'
    : 'http://127.0.0.1:8000';
const BASE = configuredBase || fallbackBase;

const api = axios.create({
  baseURL: BASE,
  timeout: 5000,
});

export async function getRisk() {
  const r = await api.get('/risk');
  return r.data;
}

export async function triggerHoneypot() {
  await api.post('/honeypot/trigger', {});
}

export async function getEvents(limit = 50) {
  const r = await api.get('/events', {params: {limit}});
  return r.data.events;
}

export async function runScenario(name) {
  const r = await api.post('/demo/scenario', {name});
  return r.data;
}

export async function resetSession() {
  const r = await api.post('/reset', {});
  return r.data;
}

export async function emitHumanTouch(x, y) {
  await api.post('/event/touch', {x, y});
}

export async function emitHumanKey(dt) {
  await api.post('/event/key', {dt});
}

export async function emitAppFlow(app) {
  await api.post('/event/appflow', {app});
}

export async function getProtectionDecisions(limit = 10) {
  const r = await api.get('/protection/decisions', {params: {limit}});
  return r.data.decisions;
}

export async function getSecurityMetrics() {
  const r = await api.get('/security/metrics');
  return r.data;
}

export async function generateSocReport() {
  const r = await api.get('/soc/report');
  return r.data;
}

export async function evaluateProtectedAction(action, value, metadata = {}) {
  const r = await api.post('/protected-action', {action, value, metadata});
  return r.data.result;
}

export async function getHoneytrapStatus() {
  const r = await api.get('/honeytrap/status');
  return r.data;
}

export async function armHoneytrap(persona = 'trusting_user', channel = 'chat', lureType = 'fake_bank_kyc_portal') {
  const r = await api.post('/honeytrap/arm', {persona, channel, lure_type: lureType});
  return r.data;
}

export async function honeytrapContact(action, detail = '') {
  const r = await api.post('/honeytrap/contact', {actor: 'scammer', action, detail});
  return r.data;
}

export async function disarmHoneytrap() {
  const r = await api.post('/honeytrap/disarm', {});
  return r.data;
}

export function getApiBase() {
  return BASE;
}
