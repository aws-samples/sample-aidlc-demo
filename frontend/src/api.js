const API = '/api';

// API key is injected at build time via VITE_API_KEY. When absent, calls are
// unauthenticated — the backend also permits this if its API_KEY env is unset.
const API_KEY = import.meta.env.VITE_API_KEY || '';

function authHeaders(extra = {}) {
  return API_KEY ? { 'X-API-Key': API_KEY, ...extra } : { ...extra };
}

async function authedFetch(url, init = {}) {
  const headers = authHeaders(init.headers || {});
  return fetch(url, { ...init, headers });
}

export async function fetchRequirements() {
  const res = await authedFetch(`${API}/requirements`);
  return res.json();
}

export async function createRequirement(data) {
  const res = await authedFetch(`${API}/requirements`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  return res.json();
}

export async function startPipeline(reqId) {
  const res = await authedFetch(`${API}/requirements/${reqId}/start`, {
    method: 'POST',
  });
  return res.json();
}

export async function startGrooming(reqId) {
  const res = await authedFetch(`${API}/requirements/${reqId}/groom`, {
    method: 'POST',
  });
  return res.json();
}

export async function groomBatch(reqIds) {
  const res = await authedFetch(`${API}/groom-batch`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ requirement_ids: reqIds }),
  });
  return res.json();
}

export async function startDevelopment(reqId) {
  const res = await authedFetch(`${API}/requirements/${reqId}/develop`, {
    method: 'POST',
  });
  return res.json();
}

export async function approveStage(reqId, stage, approved, feedback = '') {
  const res = await authedFetch(`${API}/approve`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      requirement_id: reqId,
      stage,
      approved,
      feedback,
    }),
  });
  return res.json();
}

export async function fetchPersonas() {
  const res = await authedFetch(`${API}/personas`);
  return res.json();
}

export async function generateRequirement(idea) {
  const res = await authedFetch(`${API}/generate-requirement`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ idea }),
  });
  return res.json();
}

export function connectWebSocket(onMessage) {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  // Browser WebSocket API cannot set custom headers, so pass the key via
  // query string. Always serve /ws over WSS in production to protect it.
  const qs = API_KEY ? `?api_key=${encodeURIComponent(API_KEY)}` : '';
  const ws = new WebSocket(`${protocol}//${window.location.host}/ws${qs}`);
  ws.onopen = () => console.log('WebSocket connected');
  ws.onmessage = (e) => onMessage(JSON.parse(e.data));
  ws.onerror = () => {}; // suppress console errors
  ws.onclose = () => setTimeout(() => connectWebSocket(onMessage), 3000);
  return ws;
}

export async function resetBoard() {
  const res = await authedFetch(`${API}/reset-board`, { method: 'POST' });
  return res.json();
}

export async function triggerCleanup() {
  const res = await authedFetch(`${API}/cleanup`, { method: 'POST' });
  return res.json();
}
