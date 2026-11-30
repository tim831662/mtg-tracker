// Matches docs/api-contract.md. Keep the backend's pagination and filters.
export async function getDecks({ format = '', offset = 0, query = '', signal } = {}) {
  const params = new URLSearchParams({ limit: '20', offset: String(offset) });
  if (format) params.set('format', format);
  if (query.trim()) params.set('q', query.trim());
  const response = await fetch(`/api/decks?${params}`, { signal });
  if (!response.ok) throw new Error(`Deck API returned HTTP ${response.status}.`);
  const data = await response.json();
  if (!Array.isArray(data.items) || !Number.isInteger(data.total)) {
    throw new Error('Deck API returned an unexpected response.');
  }
  return data;
}

export async function getDashboardSummary({ signal } = {}) {
  const response = await fetch('/api/analytics/summary', { signal });
  if (!response.ok) throw new Error(`Dashboard API returned HTTP ${response.status}.`);
  const data = await response.json();
  const fields = ['tournament_count', 'decklist_count', 'player_count', 'match_count'];
  if (!fields.every(field => Number.isInteger(data?.[field]))) {
    throw new Error('Dashboard API returned an unexpected response.');
  }
  return data;
}

export async function getMetagame({ signal } = {}) {
  const response = await fetch('/api/analytics/meta', { signal });
  if (!response.ok) throw new Error(`Metagame API returned HTTP ${response.status}.`);
  const data = await response.json();
  if (!Array.isArray(data?.items)) {
    throw new Error('Metagame API returned an unexpected response.');
  }
  return data.items;
}

export async function getDeckDetail(deckId, { signal } = {}) {
  const response = await fetch(`/api/decks/${deckId}`, { signal });
  if (!response.ok) {
    if (response.status === 404) throw new Error(`Deck ${deckId} not found.`);
    throw new Error(`Deck API returned HTTP ${response.status}.`);
  }
  const data = await response.json();
  if (!data.id || !data.name || !Array.isArray(data.cards) || !Array.isArray(data.appearances)) {
    throw new Error('Deck detail API returned an unexpected response.');
  }
  return data;
}

export async function getTournaments({ format = '', offset = 0, signal } = {}) {
  const params = new URLSearchParams({ limit: '20', offset: String(offset) });
  if (format) params.set('format', format);
  const response = await fetch(`/api/tournaments?${params}`, { signal });
  if (!response.ok) throw new Error(`Tournament API returned HTTP ${response.status}.`);
  const data = await response.json();
  if (!Array.isArray(data.items) || !Number.isInteger(data.total)) {
    throw new Error('Tournament API returned an unexpected response.');
  }
  return data;
}

export async function getTournamentDetail(tournamentId, { signal } = {}) {
  const response = await fetch(`/api/tournaments/${tournamentId}`, { signal });
  if (!response.ok) {
    if (response.status === 404) throw new Error(`Tournament ${tournamentId} not found.`);
    throw new Error(`Tournament API returned HTTP ${response.status}.`);
  }
  const data = await response.json();
  if (!data.id || !data.name || !Array.isArray(data.standings)) {
    throw new Error('Tournament detail API returned an unexpected response.');
  }
  return data;
}

export async function getMatchupWinRates({ format = '', tournamentId = '', minMatches = 1, signal } = {}) {
  const params = new URLSearchParams({ min_matches: String(minMatches) });
  if (format) params.set('format', format);
  if (tournamentId) params.set('tournament_id', tournamentId);
  const response = await fetch(`/api/analytics/matchups?${params}`, { signal });
  if (!response.ok) throw new Error(`Analytics API returned HTTP ${response.status}.`);
  const data = await response.json();
  if (!Array.isArray(data.items)) {
    throw new Error('Analytics API returned an unexpected response.');
  }
  return data;
}
