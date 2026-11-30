import { useEffect, useState } from 'react';
import { Link, Route, Routes, useLocation, useNavigate, useParams } from 'react-router-dom';
import {
  getDashboardSummary, getDecks, getDeckDetail, getMatchupWinRates,
  getMetagame, getTournamentDetail, getTournaments,
} from './api.js';
import { sampleDecks, sampleEvents, sampleMeta } from './sampleData.js';

const screens = [
  ['/', 'Dashboard'], ['/decks', 'Deck Browser'],
  ['/decks/preview', 'Deck Details'], ['/tournaments', 'Tournament & Matchup Statistics'],
];

function Panel({ title, note, children }) {
  return <section className="panel">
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
        setRecentTournaments(tournamentsData.items.slice(0, 5).map(t => [t.name, t.date, t.player_count]));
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
  const events = error ? sampleEvents : recentTournaments;
  const archetypes = error ? sampleMeta : meta;
  const totals = [
    ['Tournaments', summary?.tournament_count, 'Tracked events'],
    ['Decklists', summary?.decklist_count, 'Saved decklists'],
    ['Matches', summary?.match_count, 'Completed matches with two players'],
  ];

  return <>
    <h1>Dashboard</h1>
    <p className="subtitle">Overview of recent tournament activity and the competitive metagame.</p>
    {loading && <p className="notice" role="status">Loading dashboard…</p>}
    {error && <p className="notice">Backend connection issue: {error}. Showing sample data.</p>}
    <div className="summary-grid">
      {totals.map(([label, value, hint]) =>
        <section className="summary" key={label}><h2>{label}</h2><strong>{value?.toLocaleString() ?? '—'}</strong><p>{hint}</p></section>,
      )}
    </div>
    <div className="two-columns">
      <Panel title="Most played deck archetypes" note={error ? 'Sample meta share' : 'Share of decklists'}>
        <div className="meta-list">{archetypes.map(([name, percent]) =>
          <div className="meta-row" key={name}><span>{name}</span><div className="bar-track"><div style={{ width: `${percent}%` }} /></div><strong>{percent.toFixed(1)}%</strong></div>,
        )}</div>
        {!loading && archetypes.length === 0 && <p className="empty">No decklists available.</p>}
      </Panel>
      <Panel title="Recent tournaments" note={<Link to="/tournaments">View tournaments →</Link>}>
        <div className="table-scroll"><table><thead><tr><th>Tournament</th><th>Date</th><th>Players</th></tr></thead>
          <tbody>{events.map(([name, date, players]) => <tr key={`${name}-${date}`}><td>{name}</td><td>{date}</td><td>{players}</td></tr>)}</tbody>
        </table></div>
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

  return <>
    <h1>Browse Decklists</h1>
    <p className="subtitle">Find decks used by competitors in recent tournaments.</p>
    <div className="filters">
      <label>Search decks<input type="search" placeholder="Deck, archetype, or player…" value={query} onChange={event => { setQuery(event.target.value); setOffset(0); }} /></label>
      <label>Format<select value={format} onChange={event => { setFormat(event.target.value); setOffset(0); }}>
        <option value="">All formats</option>{['Standard', 'Modern', 'Pioneer', 'Legacy', 'Vintage', 'Pauper', 'Commander'].map(name => <option key={name}>{name}</option>)}
      </select></label>
      <button onClick={() => setAttempt(value => value + 1)} disabled={loading}>Reload API</button>
    </div>
    {loading ? <p className="notice" role="status">Loading decks from the backend…</p> : <>
      <p className="notice" role="status">{error
        ? `${error} Showing sample decks, not database records. Start the backend and database, then reload.`
        : 'Connected to the backend API. Player, event, and result fields are not part of the list endpoint yet.'}</p>
      <Panel title="Tournament decklists" note={error ? `${decks.length} sample results` : `${decks.length} shown · ${result.total} total`}>
        <div className="table-scroll"><table>
          <thead><tr><th>Deck / archetype</th><th>Player</th><th>Event</th><th>Record</th><th>Finish</th><th><span className="sr-only">Details</span></th></tr></thead>
          <tbody>{decks.map(deck => <tr key={deck.id}>
            <td><strong>{deck.name}</strong><small>{deck.format} · {deck.archetype || 'Unclassified'}</small></td>
            <td>{deck.player || '—'}</td><td>{deck.event || '—'}</td><td>{deck.record || '—'}</td><td>{deck.finish || '—'}</td>
            <td><Link to={`/decks/${deck.id}`} state={{ deck }}>View →</Link></td>
          </tr>)}</tbody>
        </table></div>
        {decks.length === 0 && <p className="empty">No decks found. Try another search or format.</p>}
      </Panel>
      {!error && <div className="pagination">
        <button disabled={offset === 0} onClick={() => setOffset(value => Math.max(0, value - 20))}>Previous</button>
        <span>Page {Math.floor(offset / 20) + 1}</span>
        <button disabled={offset + 20 >= result.total} onClick={() => setOffset(value => value + 20)}>Next</button>
      </div>}
    </>}
  </>;
}

function DeckDetails() {
  const { state } = useLocation();
  const { deckId } = useParams();
  const sample = sampleDecks.find(deck => deck.id === deckId);
  const shouldFetch = deckId !== 'preview' && !sample;
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(shouldFetch);
  const [error, setError] = useState('');
  const navigate = useNavigate();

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
  const cards = detail?.cards || [];
  const appearances = detail?.appearances || [];
  const maindeckSize = detail?.maindeck_size || cards.filter(c => c.zone === 'main').reduce((sum, c) => sum + c.quantity, 0);
  const sideboardSize = detail?.sideboard_size || cards.filter(c => c.zone === 'sideboard').reduce((sum, c) => sum + c.quantity, 0);

  return <>
    <Link to="/decks">← Back to deck browser</Link>
    <h1>{deck?.name || 'Deck Details'}</h1>
    {deck && <p className="subtitle">{deck.format} · {deck.archetype || 'Unclassified'}{sample && ' · Sample deck'}</p>}
    {deckId === 'preview' && <p className="subtitle">Select a deck in the browser to preview its details.</p>}
    {sample && <p className="notice">Sample decks have no card lists or tournament appearances.</p>}

    {loading && <p className="notice" role="status">Loading deck details…</p>}
    {error && <p className="notice">Error loading deck: {error}</p>}

    {detail && <>
      <div className="two-columns">
        <Panel title="Maindeck" note={`${maindeckSize} cards`}>
          <div className="card-list">
            {cards.filter(c => c.zone === 'main').length > 0 ? (
              cards.filter(c => c.zone === 'main').map((card, idx) => (
                <div key={idx} className="card-entry">
                  <strong>{card.quantity}x</strong> {card.name} {card.mana_cost && <small>{card.mana_cost}</small>}
                </div>
              ))
            ) : (
              <p className="empty">No main deck cards loaded.</p>
            )}
          </div>
        </Panel>

        <Panel title="Sideboard" note={`${sideboardSize} cards`}>
          <div className="card-list">
            {cards.filter(c => c.zone === 'sideboard').length > 0 ? (
              cards.filter(c => c.zone === 'sideboard').map((card, idx) => (
                <div key={idx} className="card-entry">
                  <strong>{card.quantity}x</strong> {card.name} {card.mana_cost && <small>{card.mana_cost}</small>}
                </div>
              ))
            ) : (
              <p className="empty">No sideboard cards.</p>
            )}
          </div>
        </Panel>
      </div>

      <Panel title="Tournament Appearances" note={`${appearances.length} events`}>
        {appearances.length > 0 ? (
          <div className="table-scroll"><table>
            <thead><tr><th>Tournament</th><th>Date</th><th>Player</th><th>Placement</th></tr></thead>
            <tbody>{appearances.map((app, idx) => (
              <tr key={idx}>
                <td><button onClick={() => navigate('/tournaments', { state: { tournamentId: app.tournament_id } })} style={{ background: 'none', border: 'none', color: 'inherit', cursor: 'pointer', textDecoration: 'underline' }}>{app.tournament_name}</button></td>
                <td>{app.tournament_date}</td>
                <td>{app.player_name}</td>
                <td>{app.final_placement || '—'}</td>
              </tr>
            ))}</tbody>
          </table></div>
        ) : (
          <p className="empty">No tournament appearances recorded.</p>
        )}
      </Panel>
    </>}
  </>;
}

function Statistics() {
  const { state } = useLocation();
  const [tournaments, setTournaments] = useState([]);
  const [selectedTournament, setSelectedTournament] = useState(state?.tournamentId || '');
  const [standings, setStandings] = useState([]);
  const [matchups, setMatchups] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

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
    if (!selectedTournament) return;

    const controller = new AbortController();
    let active = true;
    const timeout = setTimeout(() => controller.abort(), 8000);

    Promise.all([
      getTournamentDetail(selectedTournament, { signal: controller.signal }),
      getMatchupWinRates({ tournamentId: selectedTournament, signal: controller.signal }),
    ])
      .then(([tournamentData, matchupData]) => {
        if (!active) return;
        setStandings(tournamentData.standings || []);
        setMatchups(matchupData.items || []);
      })
      .catch(err => {
        if (!active) return;
        setError(err.message);
        setStandings([]);
        setMatchups([]);
      })
      .finally(() => clearTimeout(timeout));

    return () => { active = false; clearTimeout(timeout); controller.abort(); };
  }, [selectedTournament]);

  return <>
    <h1>Tournament &amp; Matchup Statistics</h1>
    <p className="subtitle">Explore tournament standings and how deck archetypes perform against each other.</p>
    
    {loading && <p className="notice" role="status">Loading tournaments…</p>}
    {error && <p className="notice">Error loading data: {error}</p>}

    {tournaments.length > 0 && (
      <div className="filters">
        <label>Select Tournament<select value={selectedTournament} onChange={e => setSelectedTournament(e.target.value)}>
          {tournaments.map(t => <option key={t.id} value={t.id}>{t.name} ({t.date})</option>)}
        </select></label>
      </div>
    )}

    <div className="two-columns">
      <Panel title="Final standings">
        {standings.length > 0 ? (
          <div className="table-scroll"><table>
            <thead><tr><th>Placement</th><th>Player</th><th>Deck</th><th>Archetype</th></tr></thead>
            <tbody>{standings.map((entry, idx) => (
              <tr key={idx}>
                <td><strong>{entry.final_placement || '—'}</strong></td>
                <td>{entry.player_name}</td>
                <td>{entry.deck_name}</td>
                <td>{entry.archetype || '—'}</td>
              </tr>
            ))}</tbody>
          </table></div>
        ) : (
          <p className="empty">No standings recorded for this tournament.</p>
        )}
      </Panel>

      <Panel title="Matchup win rates">
        {matchups.length > 0 ? (
          <div className="table-scroll"><table>
            <thead><tr><th>Archetype A</th><th>Archetype B</th><th>Matches</th><th>A Wins</th><th>B Wins</th><th>Draws</th><th>Win Rate A</th></tr></thead>
            <tbody>{matchups.map((m, idx) => (
              <tr key={idx}>
                <td>{m.archetype_a}</td>
                <td>{m.archetype_b}</td>
                <td>{m.matches_played}</td>
                <td>{m.wins_a}</td>
                <td>{m.wins_b}</td>
                <td>{m.draws}</td>
                <td>{(m.win_rate_a * 100).toFixed(1)}%</td>
              </tr>
            ))}</tbody>
          </table></div>
        ) : (
          <p className="empty">No matchup data available for this tournament.</p>
        )}
      </Panel>
    </div>
  </>;
}

export default function App() {
  const { pathname } = useLocation();
  const title = pathname.startsWith('/decks/') ? 'Deck Details' : screens.find(([path]) => path === pathname)?.[1] || 'Page not found';
  useEffect(() => { document.title = `${title} | MTG Tracker`; }, [title]);
  return <div className="app-shell">
    <a className="skip-link" href="#main-content">Skip to content</a>
    <aside>
      <div className="brand"><span className="brand-mark">M</span><div><strong>MTG Tracker</strong><small>Tournament analytics</small></div></div>
      <p className="nav-label">Navigation</p>
      <nav aria-label="Main navigation">{screens.map(([path, name]) => <Link key={path} to={path} className={title === name ? 'active' : ''} aria-current={title === name ? 'page' : undefined}>{name}</Link>)}</nav>
      <p className="sidebar-note">Frontend implementation<br />Work in progress</p>
    </aside>
    <div className="workspace">
      <header><span>Magic: The Gathering / <strong>{title}</strong></span><span className="badge">Implementation preview</span></header>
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
