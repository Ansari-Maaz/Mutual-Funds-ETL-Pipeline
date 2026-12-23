import test from 'node:test';
import assert from 'node:assert/strict';
import { request, resolveApiBase, waitForDatabase } from '../src/api.js';

test('API base prefers configured host and removes trailing slashes', () => {
  assert.equal(resolveApiBase('https://api.example.test///', 'http://localhost:5173'), 'https://api.example.test');
  assert.equal(resolveApiBase('', 'http://localhost:5173/'), 'http://localhost:5173');
});

test('request sends JSON headers, preserves caller headers, and parses JSON', async () => {
  const originalFetch = globalThis.fetch;
  let observed;
  globalThis.fetch = async (url, options) => {
    observed = { url, options };
    return { ok: true, status: 200, json: async () => ({ data: [{ id: 12 }] }) };
  };

  try {
    const result = await request('/api/v1/funds', { method: 'POST', body: '{}', headers: { 'X-API-Key': 'test-key' } });
    assert.equal(observed.url, 'http://localhost/api/v1/funds');
    assert.equal(observed.options.headers['Content-Type'], 'application/json');
    assert.equal(observed.options.headers['X-API-Key'], 'test-key');
    assert.deepEqual(result.body, { data: [{ id: 12 }] });
    assert.equal(result.response.status, 200);
    assert.equal(Number.isFinite(result.elapsed), true);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test('request returns a null body for non-JSON error responses', async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => ({ ok: false, status: 503, json: async () => { throw new SyntaxError('bad JSON'); } });
  try {
    const result = await request('/api/v1/stats');
    assert.equal(result.response.status, 503);
    assert.equal(result.body, null);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test('plain GET does not require a JSON CORS preflight', async () => {
  const originalFetch = globalThis.fetch;
  let observed;
  globalThis.fetch = async (url, options) => {
    observed = options;
    return { ok: true, status: 200, json: async () => ({ status: 'ok' }) };
  };
  try { await request('/api/v1/health'); assert.equal(observed.headers['Content-Type'], undefined); }
  finally { globalThis.fetch = originalFetch; }
});

test('cold start is retried until database readiness, with one shared probe', async () => {
  let calls = 0;
  const pauses = [];
  const options = {
    delays: [0, 5, 10, 15],
    wait: async ms => pauses.push(ms),
    fetchHealth: async () => {
      calls++;
      if (calls === 1) throw new TypeError('Failed to fetch');
      if (calls === 2) return { response: { status: 200, ok: true }, body: null };
      if (calls === 3) return { response: { status: 503, ok: false }, body: {} };
      return { response: { status: 200, ok: true }, body: { database: 'connected' } };
    }
  };
  const first = waitForDatabase(options), second = waitForDatabase(options);
  assert.equal(first, second);
  assert.equal((await first).body.database, 'connected');
  assert.equal(calls, 4);
  assert.deepEqual(pauses, [5, 10, 15]);
});

test('readiness retries end after the configured limit', async () => {
  let calls = 0;
  await assert.rejects(waitForDatabase({
    delays: [0, 1],
    wait: async () => {},
    fetchHealth: async () => { calls++; throw new TypeError('Failed to fetch'); }
  }), /still waking up/);
  assert.equal(calls, 2);
});
