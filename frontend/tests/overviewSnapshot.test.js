import test from 'node:test';
import assert from 'node:assert/strict';
import { makeOverviewSnapshot, readOverviewSnapshot, storeOverviewSnapshot } from '../src/overviewSnapshot.js';

function memoryStorage() {
  let value = null;
  return { getItem: () => value, setItem: (_key, next) => { value = next; } };
}
test('first visit has a timestamped real overview, without contacting API', () => {
  const snapshot = readOverviewSnapshot(memoryStorage());
  assert.ok(Date.parse(snapshot.capturedAt));
  assert.ok(snapshot.stats.fundRecords > 0);
  assert.ok(snapshot.stats.navObservations > 0);
  assert.ok(snapshot.countries.length);
  assert.ok(snapshot.funds.length);
});
test('successful live data replaces the saved cache with whitelisted public fields', () => {
  const storage = memoryStorage();
  const bundled = readOverviewSnapshot(storage);
  const data = { ...bundled, stats: { ...bundled.stats, fundRecords: bundled.stats.fundRecords + 1 },
    runs: [{ id: 'test', status: 'succeeded', source_ids: [], error: 'private error detail' }] };
  const saved = storeOverviewSnapshot(data, storage);
  assert.ok(saved);
  assert.equal(saved.runs[0].error, undefined);
  assert.equal(readOverviewSnapshot(storage).stats.fundRecords, bundled.stats.fundRecords + 1);
});
test('invalid or empty response cannot overwrite existing cache', () => {
  const storage = memoryStorage();
  assert.equal(storeOverviewSnapshot({stats: null}, storage), null);
  assert.ok(readOverviewSnapshot(storage).stats.fundRecords > 0);
  assert.equal(makeOverviewSnapshot({stats: {}}, 'invalid'), null);
});
test('corrupt local storage falls back to bundled snapshot', () => {
  const storage = { getItem: () => 'bad json' };
  assert.ok(readOverviewSnapshot(storage).stats.fundRecords > 0);
});
