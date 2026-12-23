import bundledSnapshot from './dashboardSnapshot.json' with { type: 'json' };

const KEY = 'fundflow-public-overview-v1';
const statsFields = ['fundRecords', 'totalFunds', 'navObservations', 'configuredCountries', 'registeredSources', 'integratedSources', 'lastSuccessfulRunAt'];
const pick = (row, keys) => Object.fromEntries(keys.map(key => [key, row?.[key] ?? null]));

export function makeOverviewSnapshot({ stats, sources, countries, runs, funds }, capturedAt = new Date().toISOString()) {
  if (!Number.isFinite(Date.parse(capturedAt)) || !stats ||
      !['fundRecords','navObservations','configuredCountries','registeredSources','integratedSources'].every(key => Number.isFinite(stats[key])) ||
      ![sources, countries, runs, funds].every(Array.isArray) ||
      !countries.length || !sources.length || !funds.length) return null;
  return {
    capturedAt,
    stats: pick(stats, statsFields),
    sources: sources.map(row => ({
      ...pick(row, ['assignmentScope','fund_count']),
      latest_check: { status: row.latest_check?.status ?? null }
    })),
    countries: countries.map(row => pick(row, ['code','name','region','assignmentScope','fund_count'])),
    runs: runs.slice(0, 8).map(row => ({
      ...pick(row, ['id','status','requested_at','finished_at']),
      source_ids: Array.isArray(row.source_ids) ? row.source_ids.map(String) : []
    })),
    funds: funds.slice(0, 6).map(row => pick(row, ['id','name','country','sourceId','currency'])),
  };
}

export function readOverviewSnapshot(storage = globalThis.localStorage) {
  const bundled = makeOverviewSnapshot(bundledSnapshot, bundledSnapshot.capturedAt);
  try {
    const raw = JSON.parse(storage?.getItem(KEY) ?? 'null');
    const cached = raw && makeOverviewSnapshot(raw, raw.capturedAt);
    return cached && Date.parse(cached.capturedAt) >= Date.parse(bundled?.capturedAt ?? '') ? cached : bundled;
  } catch { return bundled; }
}

export function storeOverviewSnapshot(data, storage = globalThis.localStorage) {
  const snapshot = makeOverviewSnapshot(data);
  if (!snapshot) return null;
  try { storage?.setItem(KEY, JSON.stringify(snapshot)); } catch { /* optional browser cache */ }
  return snapshot;
}
