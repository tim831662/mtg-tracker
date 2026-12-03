import { useEffect, useState } from 'react';
import { Link, Route, Routes, useLocation, useParams } from 'react-router-dom';
import {
  getDashboardSummary, getDecks, getDeckDetail, getMatchupWinRates,
  getMetagame, getTournamentDetail, getTournaments,
} from './api.js';
import { additionalTournamentNames, sampleDecks, sampleEvents, sampleMeta } from './sampleData.js';

const screens = [
  ['/', 'Dashboard', 'overview'], ['/decks', 'Deck Browser', 'decks'],
  ['/decks/preview', 'Deck Details', 'detail'], ['/tournaments', 'Tournament & Matchup Statistics', 'results'],
];

const eventDate = new Intl.DateTimeFormat(undefined, {
  month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC',
});
const demoEvents = sampleEvents.map(([name, date, player_count]) => ({ name, date, player_count }));
const listedTournamentPrefix = 'listed:';
const seriesColors = ['#3b654f', '#ad7648', '#527683', '#76678d', '#697540', '#a05851'];
const deckMetadata = [['player', 'Player'], ['event', 'Event'], ['record', 'Record'], ['finish', 'Finish']];

function formatEventDate(value) {
  if (!value) return '—';
  return /^\d{4}-\d{2}-\d{2}$/.test(value) ? eventDate.format(new Date(value)) : value;
}

function Panel({ title, note, children, className = '' }) {
  return <section className={`panel ${className}`}>
    <div className="panel-heading"><h2>{title}</h2>{note && <span>{note}</span>}</div>
    {children}
  </section>;
}

function Dashboard() {
  const [stats, setStats] = useState(null);
  const [recentTournaments, setRecentTournaments] = useState([]);
  const [meta, setMeta] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    const timeout = setTimeout(() => controller.abort(), 8000);

    Promise.all([
      getDashboardSummary({ signal: controller.signal }),
      getTournaments({ signal: controller.signal }),
      getMetagame({ signal: controller.signal }),
    ])
      .then(([summary, tournamentsData, archetypes]) => {
        if (!active) return;
        setRecentTournaments(tournamentsData.items.slice(0, 5));
        setStats(summary);
        setMeta(archetypes.map(item => [item.archetype, item.share * 100]));
        setError('');
      })
      .catch(err => {
        if (!active) return;
        setError(err.message);
      })
      .finally(() => { if (active) setLoading(false); clearTimeout(timeout); });

    return () => { active = false; clearTimeout(timeout); controller.abort(); };
  }, []);

  const summary = error ? { tournament_count: 48, decklist_count: 1284 } : stats;
  const events = error ? demoEvents : recentTournaments;
  const archetypes = error ? sampleMeta : meta;
  const totals = [
    ['Tournaments', summary?.tournament_count],
    ['Decklists', summary?.decklist_count],
    ['Completed matches', summary?.match_count],
  ];
  const shareRows = archetypes.map(([name, percent], index) => ({
    name, percent,
    color: name === 'Unclassified' ? '#b9c0ae' : seriesColors[index % seriesColors.length],
  }));

  return <>
    <section className="dashboard-hero">
      <div className="hero-copy">
        <h1>Dashboard</h1>
        <p>Explore tournament results, decklists, and the competitive metagame.</p>
        <Link className="hero-link" to="/decks">Browse decklists <span aria-hidden="true">→</span></Link>
      </div>
    </section>
    {loading && <p className="notice" role="status">Loading dashboard…</p>}
    {error && <p className="notice notice-warning" role="status">{error} Showing sample data.</p>}
    <div className="summary-grid">
      {totals.map(([label, value]) =>
        <section className="summary" key={label}><h2>{label}</h2><strong>{value?.toLocaleString() ?? '—'}</strong></section>,
      )}
    </div>
    <div className="dashboard-panels">
      <Panel title="Recent tournaments" note={<Link className="text-link" to="/tournaments">All tournaments <span aria-hidden="true">→</span></Link>}>
        {events.length > 0 ? (
          <ul className="event-list">{events.map(event => (
            <li key={event.id || `${event.name}-${event.date}`}>
              <div>
                {event.id ? <Link className="event-name" to="/tournaments" state={{ tournamentId: event.id }}>{event.name}</Link> : <strong className="event-name">{event.name}</strong>}
                <span className="event-meta">{event.format && `${event.format} · `}{formatEventDate(event.date)}</span>
              </div>
              <span className="event-count"><strong>{event.player_count.toLocaleString()}</strong> players</span>
            </li>
          ))}</ul>
        ) : !loading && <p className="empty">No tournaments available.</p>}
      </Panel>
      <Panel title="Archetype share" note={error ? 'Sample data' : 'Share of decklists'}>
        {shareRows.length > 0 ? (
          <div className="meta-list">
            <div className="share-bar" aria-hidden="true">{shareRows.map(({ name, percent, color }) => (
              <span key={name} style={{ width: `${percent}%`, backgroundColor: color }} />
            ))}</div>
            <ul className="share-legend" aria-label="Archetype shares" tabIndex={shareRows.length > 12 ? 0 : undefined}>{shareRows.map(({ name, percent, color }) => (
              <li className="meta-row" key={name}>
                <span className="share-key" aria-hidden="true" style={{ backgroundColor: color }} />
                <span>{name}</span><strong>{percent.toFixed(1)}%</strong>
              </li>
            ))}</ul>
          </div>
        ) : !loading && <p className="empty">No decklists available.</p>}
      </Panel>
    </div>
  </>;
}

function DeckBrowser() {
  const [result, setResult] = useState({ items: [], total: 0 });
  const [format, setFormat] = useState('');
  const [query, setQuery] = useState('');
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    const timeout = setTimeout(() => controller.abort(), 8000);
    setLoading(true);
    setError('');
    getDecks({ format, offset, query, signal: controller.signal })
      .then(data => { if (active) setResult(data); })
      .catch(err => {
        if (!active) return;
        setError(err.name === 'AbortError' ? 'The deck API timed out.' : err.message);
      })
      .finally(() => { if (active) setLoading(false); clearTimeout(timeout); });
    return () => { active = false; clearTimeout(timeout); controller.abort(); };
  }, [format, offset, query, attempt]);

  const sampleQuery = query.trim().toLowerCase();
  const decks = error ? sampleDecks.filter(deck =>
    (!format || deck.format === format) && [deck.name, deck.archetype, deck.player].some(
      value => value?.toLowerCase().includes(sampleQuery),
    ),
  ) : result.items;
  const metadata = deckMetadata.filter(([field]) => decks.some(deck => deck[field]));

  return <>
    <div className="page-heading">
      <h1>Browse decklists</h1>
      <p className="subtitle">Find a deck by name, archetype, or player.</p>
    </div>
    <div className="filters">
      <label className="search-label">Search decks<input type="search" placeholder="e.g. Randall Litman" value={query} onChange={event => { setQuery(event.target.value); setOffset(0); }} /></label>
      <label>Format<select value={format} onChange={event => { setFormat(event.target.value); setOffset(0); }}>
        <option value="">All formats</option>{['Standard', 'Modern', 'Pioneer', 'Legacy', 'Vintage', 'Pauper', 'Commander'].map(name => <option key={name}>{name}</option>)}
      </select></label>
      <button className="button-secondary" onClick={() => setAttempt(value => value + 1)} disabled={loading}>Refresh</button>
    </div>
    {loading ? <p className="notice" role="status">Loading decks from the backend…</p> : <>
      {error && <p className="notice notice-warning" role="status">{error} Showing sample decks. Start the backend and database, then refresh.</p>}
      <Panel title="Tournament decklists" note={<span role="status">{error ? `${decks.length} sample results` : `${decks.length} shown · ${result.total.toLocaleString()} total`}</span>}>
        <div className="table-scroll" role="region" aria-label="Decklist results" tabIndex={0}><table className="deck-table">
          <thead><tr><th>Deck</th><th>Format</th><th>Archetype</th>{metadata.map(([field, label]) => <th key={field}>{label}</th>)}<th><span className="sr-only">Details</span></th></tr></thead>
          <tbody>{decks.map(deck => <tr key={deck.id}>
            <td><strong>{deck.name}</strong></td>
            <td>{deck.format}</td>
            <td><span className={deck.archetype ? 'archetype-label' : 'archetype-label unclassified'}>{deck.archetype || 'Unclassified'}</span></td>
            {metadata.map(([field]) => <td key={field}>{deck[field] || '—'}</td>)}
            <td className="row-action"><Link className="text-link" to={`/decks/${deck.id}`} state={{ deck }}>View <span aria-hidden="true">→</span></Link></td>
          </tr>)}</tbody>
        </table></div>
        {decks.length === 0 && <p className="empty">No decks found. Try another search or format.</p>}
      </Panel>
      {!error && <div className="pagination">
        <button className="button-secondary" disabled={offset === 0} onClick={() => setOffset(value => Math.max(0, value - 20))}>Previous</button>
        <span>Page {Math.floor(offset / 20) + 1}</span>
        <button className="button-secondary" disabled={offset + 20 >= result.total} onClick={() => setOffset(value => value + 20)}>Next</button>
      </div>}
    </>}
  </>;
}

function DeckCards({ title, cards, count, className }) {
  return <Panel title={title} note={`${count} cards`} className={className}>
    {cards.length ? <ul className="card-list">{cards.map(card => (
      <li className="card-entry" key={card.name}>
        <strong className="card-quantity">{card.quantity}×</strong>
        <span>{card.name}</span>
        {card.mana_cost && <small>{card.mana_cost}</small>}
      </li>
    ))}</ul> : <p className="empty">No cards listed.</p>}
  </Panel>;
}

function DeckDetails() {
  const { state } = useLocation();
  const { deckId } = useParams();
  const sample = sampleDecks.find(deck => deck.id === deckId);
  const shouldFetch = deckId !== 'preview' && !sample;
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(shouldFetch);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!shouldFetch) return;

    const controller = new AbortController();
    let active = true;
    const timeout = setTimeout(() => controller.abort(), 8000);

    getDeckDetail(deckId, { signal: controller.signal })
      .then(data => { if (active) setDetail(data); })
      .catch(err => { if (active) setError(err.message); })
      .finally(() => { if (active) setLoading(false); clearTimeout(timeout); });

    return () => { active = false; clearTimeout(timeout); controller.abort(); };
  }, [deckId, shouldFetch]);

  const deck = detail || state?.deck || sample;
  const mainCards = detail?.cards.filter(card => card.zone === 'main') ?? [];
  const sideCards = detail?.cards.filter(card => card.zone === 'sideboard') ?? [];
  const appearances = detail?.appearances || [];

  return <>
    <div className="page-heading deck-heading">
      <Link className="text-link back-link" to="/decks"><span aria-hidden="true">←</span> Back to deck browser</Link>
      <h1>{deck?.name || 'Deck details'}</h1>
      {deck && <p className="subtitle">{deck.format} · {deck.archetype || 'Unclassified'}{sample && ' · Sample deck'}</p>}
      {deckId === 'preview' && <p className="subtitle">Choose a deck from the browser to see its card list and tournament appearances.</p>}
    </div>
    {sample && <p className="notice">Sample decks have no card lists or tournament appearances.</p>}

    {loading && <p className="notice" role="status">Loading deck details…</p>}
    {error && <p className="notice notice-warning" role="status">Error loading deck. {error}</p>}

    {detail && <div className="deck-columns">
      <Panel title="Tournament appearances" className="deck-appearances">
        {appearances.length > 0 ? (
          <ul className="event-list appearance-list">{appearances.map(appearance => (
            <li key={`${appearance.tournament_id}-${appearance.player_name}`}>
              <div>
                <Link className="event-name" to="/tournaments" state={{ tournamentId: appearance.tournament_id }}>
                  {appearance.tournament_name} <span aria-hidden="true">→</span>
                </Link>
                <span className="event-meta">{appearance.player_name} · {formatEventDate(appearance.tournament_date)}</span>
              </div>
              {appearance.final_placement && <span className="event-count"><strong>#{appearance.final_placement}</strong> finish</span>}
            </li>
          ))}</ul>
        ) : <p className="empty">No tournament appearances recorded.</p>}
      </Panel>
      <DeckCards title="Main deck" cards={mainCards} count={detail.maindeck_size} className="deck-main" />
      <DeckCards title="Sideboard" cards={sideCards} count={detail.sideboard_size} className="deck-sideboard" />
    </div>}
  </>;
}

function Statistics() {
  const { state } = useLocation();
  const [tournaments, setTournaments] = useState([]);
  const [selectedTournament, setSelectedTournament] = useState(state?.tournamentId || '');
  const [results, setResults] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const isUnloadedTournament = selectedTournament.startsWith(listedTournamentPrefix);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    const timeout = setTimeout(() => controller.abort(), 8000);
    setLoading(true);

    getTournaments({ signal: controller.signal })
      .then(data => {
        if (!active) return;
        setTournaments(data.items);
        if (state?.tournamentId) {
          setSelectedTournament(state.tournamentId);
        } else if (data.items.length > 0) {
          setSelectedTournament(data.items[0].id);
        }
      })
      .catch(err => { if (!active) return; setError(err.message); })
      .finally(() => { if (active) setLoading(false); clearTimeout(timeout); });

    return () => { active = false; clearTimeout(timeout); controller.abort(); };
  }, [state?.tournamentId]);

  useEffect(() => {
    if (!selectedTournament || isUnloadedTournament) return;

    const controller = new AbortController();
    let active = true;
    const timeout = setTimeout(() => controller.abort(), 8000);

    Promise.all([
      getTournamentDetail(selectedTournament, { signal: controller.signal }),
      getMatchupWinRates({ tournamentId: selectedTournament, signal: controller.signal }),
    ])
      .then(([tournamentData, matchupData]) => {
        if (!active) return;
        setResults({
          tournamentId: selectedTournament,
          standings: tournamentData.standings || [],
          matchups: matchupData.items || [],
        });
      })
      .catch(err => {
        if (!active) return;
        setError(err.message);
        setResults(null);
      })
      .finally(() => clearTimeout(timeout));

    return () => { active = false; clearTimeout(timeout); controller.abort(); };
  }, [selectedTournament, isUnloadedTournament]);

  const selectedEvent = tournaments.find(tournament => tournament.id === selectedTournament);
  const loadedNames = new Set(tournaments.map(tournament => tournament.name.trim().toLowerCase()));
  const unimportedNames = additionalTournamentNames.filter(name => !loadedNames.has(name.toLowerCase()));
  const { standings, matchups } = results?.tournamentId === selectedTournament
    ? results
    : { standings: [], matchups: [] };

  return <>
    <div className="page-heading">
      <h1>Tournament statistics</h1>
      <p className="subtitle">Final standings and head-to-head archetype results.</p>
    </div>

    {loading && <p className="notice" role="status">Loading tournaments…</p>}
    {error && <p className="notice notice-warning" role="status">Error loading data. {error}</p>}

    {tournaments.length > 0 && (
      <div className="filters tournament-filter">
        <label>Select Tournament<select value={selectedTournament} onChange={e => {
          setError('');
          setSelectedTournament(e.target.value);
        }}>
          {tournaments.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}
          {unimportedNames.map(name => <option key={name} value={`${listedTournamentPrefix}${name}`}>{name}</option>)}
        </select></label>
        {selectedEvent && <p className="event-meta">{selectedEvent.format} · {formatEventDate(selectedEvent.date)} · {selectedEvent.player_count.toLocaleString()} players</p>}
      </div>
    )}

    {isUnloadedTournament && <p className="notice" role="status">Results haven’t been imported for this tournament.</p>}

    {!isUnloadedTournament && <div className="statistics-panels">
      <Panel title="Matchup win rates" note="Completed matches between labeled decks">
        {matchups.length > 0 ? (
          <div className="table-scroll matchup-scroll" role="region" aria-label="Matchup results" tabIndex={0}><table className="matchup-table">
            <thead><tr><th>Archetype A</th><th>Archetype B</th><th className="numeric">Matches</th><th className="numeric">A wins</th><th className="numeric">B wins</th><th className="numeric">Draws</th><th className="numeric">Win rate A</th></tr></thead>
            <tbody>{matchups.map(m => (
              <tr key={JSON.stringify([m.archetype_a, m.archetype_b])}>
                <td>{m.archetype_a}</td>
                <td>{m.archetype_b}</td>
                <td className="numeric">{m.matches_played}</td>
                <td className="numeric">{m.wins_a}</td>
                <td className="numeric">{m.wins_b}</td>
                <td className="numeric">{m.draws}</td>
                <td className="numeric"><span className="win-rate">{(m.win_rate_a * 100).toFixed(1)}%</span></td>
              </tr>
            ))}</tbody>
          </table></div>
        ) : (
          <p className="empty">No matchup data available for this tournament.</p>
        )}
      </Panel>

      <Panel title="Final standings" note={standings.length ? `${standings.length.toLocaleString()} players` : null}>
        {standings.length > 0 ? (
          <div className="table-scroll standings-scroll" role="region" aria-label="Final standings table" tabIndex={0}><table className="standings-table">
            <thead><tr><th>Place</th><th>Player</th><th>Deck</th><th>Archetype</th></tr></thead>
            <tbody>{standings.map((entry, idx) => (
              <tr key={idx}>
                <td><strong className="placement">{entry.final_placement || '—'}</strong></td>
                <td><strong>{entry.player_name}</strong></td>
                <td>{entry.deck_name}</td>
                <td>{entry.archetype || '—'}</td>
              </tr>
            ))}</tbody>
          </table></div>
        ) : (
          <p className="empty">No standings recorded for this tournament.</p>
        )}
      </Panel>

    </div>}
  </>;
}

export default function App() {
  const { pathname } = useLocation();
  const title = pathname.startsWith('/decks/') ? 'Deck Details' : screens.find(([path]) => path === pathname)?.[1] || 'Page not found';
  useEffect(() => { document.title = `${title} | MTG Tracker`; }, [title]);
  return <div className="app-shell">
    <a className="skip-link" href="#main-content">Skip to content</a>
    <aside className="sidebar">
      <Link className="brand" to="/" aria-label="MTG Tracker home">
        <span className="brand-mark" aria-hidden="true" />
        <span><strong>MTG Tracker</strong><small>Tournament analytics</small></span>
      </Link>
      <nav aria-label="Main navigation">{screens.map(([path, name, icon]) => (
        <Link key={path} to={path} className={title === name ? 'active' : ''} aria-current={title === name ? 'page' : undefined}>
          <span className={`nav-icon nav-${icon}`} aria-hidden="true" />{name}
        </Link>
      ))}</nav>
    </aside>
    <div className="workspace">
      <header className="workspace-header"><Link to="/">MTG Tracker</Link><span aria-hidden="true">/</span><span>{title}</span></header>
      <main id="main-content" key={pathname} tabIndex={-1}><Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/decks" element={<DeckBrowser />} />
        <Route path="/decks/:deckId" element={<DeckDetails />} />
        <Route path="/tournaments" element={<Statistics />} />
        <Route path="*" element={<><h1>Page not found</h1><Link to="/">Back to Dashboard</Link></>} />
      </Routes></main>
    </div>
  </div>;
}
