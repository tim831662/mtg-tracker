import assert from 'node:assert/strict';
import { afterEach, test } from 'node:test';
import { getDashboardSummary, getDecks, getMetagame } from './api.js';

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; });

test('reads the backend list contract and sends format and pagination', async () => {
  const data = { items: [{ id: '00000000-0000-0000-0000-000000000001', name: 'Mono Red', format: 'Standard', archetype: 'Aggro' }], total: 21, limit: 20, offset: 20 };
  globalThis.fetch = async url => {
    assert.equal(url, '/api/decks?limit=20&offset=20&format=Standard');
    return Response.json(data);
  };
  assert.deepEqual(await getDecks({ format: 'Standard', offset: 20 }), data);
});

test('an empty database stays empty rather than becoming sample data', async () => {
  globalThis.fetch = async () => Response.json({ items: [], total: 0 });
  assert.deepEqual((await getDecks()).items, []);
});

test('sends a trimmed search before pagination', async () => {
  globalThis.fetch = async url => {
    assert.equal(url, '/api/decks?limit=20&offset=20&format=Pioneer&q=Rakdos+%26+Demons');
    return Response.json({ items: [], total: 0 });
  };
  await getDecks({ format: 'Pioneer', offset: 20, query: ' Rakdos & Demons ' });
});

test('reads live dashboard counts and archetypes', async () => {
  const summary = { tournament_count: 2, decklist_count: 684, player_count: 609, match_count: 2891 };
  const items = [{ archetype: 'Unclassified', deck_count: 1, share: 1 }];
  globalThis.fetch = async url => {
    if (url === '/api/analytics/summary') return Response.json(summary);
    assert.equal(url, '/api/analytics/meta');
    return Response.json({ items });
  };
  assert.deepEqual(await getDashboardSummary(), summary);
  assert.deepEqual(await getMetagame(), items);
});
test('reports HTTP failures and invalid responses for the sample fallback', async () => {
  globalThis.fetch = async () => new Response(null, { status: 500 });
  await assert.rejects(getDecks(), /HTTP 500/);
  globalThis.fetch = async () => Response.json({ detail: 'wrong shape' });
  await assert.rejects(getDecks(), /unexpected response/);
});
