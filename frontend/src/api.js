export function resolveApiBase(configuredBase, pageOrigin) {
  return String(configuredBase || pageOrigin || 'http://localhost').replace(/\/+$/, '');
}

const base = resolveApiBase(import.meta.env?.VITE_API_BASE_URL, globalThis.window?.location?.origin);

export async function request(path, options = {}) {
  const started = performance.now();
  const headers = { ...(options.body != null ? { 'Content-Type': 'application/json' } : {}), ...(options.headers || {}) };
  const response = await fetch(`${base}${path}`, { ...options, headers });
  const elapsed = Math.round(performance.now() - started);
  const body = await response.json().catch(() => null);
  return { response, elapsed, body };
}

// Render and the free database can both hibernate. Use one foreground
// readiness check for the dashboard, not parallel retries or background pings.
// Never repeat writes, and stop after a bounded cold-start window.
let readiness;
export function waitForDatabase({ wait = ms => new Promise(resolve => setTimeout(resolve, ms)), delays = [0, 5000, 10000, 15000, 20000, 25000, 30000], fetchHealth = () => request('/api/v1/health/database', { signal: AbortSignal.timeout(15000), cache: 'no-store' }) } = {}) {
  if (readiness) return readiness;
  readiness = (async () => {
    for (const delay of delays) {
      if (delay) await wait(delay);
      let result;
      try { result = await fetchHealth(); } catch { continue; }
      if (result.response.ok && result.body?.database === 'connected') return result;
      const status = result.response.status;
      if (!(result.response.ok || [429, 502, 503, 504].includes(status))) {
        throw new Error(result.body?.error?.message || `API request failed (${status})`);
      }
      // If the platform asks us to wait longer, respect its instruction.
      const retryAfter = result.response.headers?.get('Retry-After');
      if (retryAfter) {
        const seconds = Number(retryAfter);
        const ms = Number.isFinite(seconds) ? seconds * 1000 : Date.parse(retryAfter) - Date.now();
        if (ms > 30000) break;
        if (ms > 0) await wait(ms);
      }
    }
    throw new Error('The data service is still waking up or temporarily unavailable. Please try Refresh shortly.');
  })().finally(() => { readiness = undefined; });
  return readiness;
}

export { base as apiBase };
