# MTG Tracker

A class project for exploring Magic: The Gathering decks, tournaments, and match results.

## Requirements

Install Git, Python 3.12+, [uv](https://docs.astral.sh/uv/getting-started/installation/),
Node.js 22.12+ (includes npm), and Docker Desktop. Open Docker Desktop before setup
or startup. The commands below use Windows PowerShell.

## Set up the project

If you have a copy from before the schema update, stop the app and save any local
work or backups outside that folder. In the old project folder, run
`docker compose down --volumes` to remove its local database, then close the
project and delete its folder using File Explorer. This gives you a fresh local
setup and deletes the old local database records.

Open PowerShell in the folder where you keep your projects and run:

```powershell
git clone https://github.com/tim831662/mtg-tracker.git
cd mtg-tracker
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

The setup file installs dependencies, creates `.env`, starts PostgreSQL, creates
or updates the tables, and loads two sample tournaments with six decks. Wait for
**Setup complete**. For the presentation, [load the Calgary demo data](#load-real-card-and-tournament-data)
before starting the app. You can rerun the setup command
if it stops with an error or after pulling updates. Existing `.env` settings
and database records are preserved when rerunning setup.

## Run the app

If you already completed setup, start here. With Docker Desktop running, open
PowerShell in the `mtg-tracker` folder and run:

```powershell
docker compose up -d --wait db
uv run python -m uvicorn mtg_tracker.main:app --app-dir backend
```

Keep that terminal running. Open a second PowerShell terminal in the same project folder:

```powershell
cd frontend
npm run dev
```

Open the URL Vite prints, usually **http://127.0.0.1:5173**.
For the Calgary demo, search for **Randall Litman** in Deck Browser and open
his deck.
API documentation is at http://127.0.0.1:8000/docs.

Use these same commands each time you start the app. Stop each server with
**Ctrl+C**. To stop PostgreSQL and keep its data, run `docker compose stop db`
from the project folder.

To get updates, stop the app and save or commit your work, then run these from
the project folder before starting the app again:

```powershell
git pull --ff-only
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

## Troubleshooting

- **Setup stops** — Read the error above “Setup stopped”, fix it, then rerun setup.
  Check that Docker Desktop is running and all requirements are installed.
- **Database port error** — In `.env`, change `POSTGRES_PORT` and the port in
  `DATABASE_URL` to the same available port, such as `55432`. Keep the database
  host as `127.0.0.1`, then rerun setup.
- **Deck Browser says “Showing sample decks”** — Check that the backend started
  successfully and setup finished. Click **Reload API**.

## Load real card and tournament data

Run these commands after setup to load Calgary for the presentation. Import the
Scryfall catalog first so the event importer can match decklist cards by name.

```powershell
uv run python -m mtg_tracker.importers.scryfall import database/snapshots/scryfall-cards.json
git clone https://github.com/fbettega/MTG_decklistcache data/mtg_decklistcache
uv run python -m mtg_tracker.importers.decklistcache data/mtg_decklistcache/Tournaments/MTGmelee/2024/11/16/calgary-round-7-regional-championship-pioneer-124117-2024-11-16.json
uv run python -m mtg_tracker.importers.archetypes database/seeds/calgary_archetypes.json
```

The data and label commands can be rerun safely. If Calgary is already loaded,
pull `main` and rerun only the final command to fill the missing archetype labels.

A fresh demo database contains Calgary and the two sample tournaments. The
Dashboard shows **3 tournaments**, **384 decklists**, and **1,578 completed
matches**. Calgary Statistics shows Izzet Phoenix at **42.1% over 38 matches**
against Rakdos Demons. [Schema integration](docs/schema-integration.md) ·
[Import checks](database/queries/verify_calgary_rc.sql) ·
[Matchup verification](docs/calgary-matchup-verification.md)

### Optional Ottawa import

After the catalog is loaded, add Ottawa if you want a second real event for
decklists and standings.

```powershell
uv run python -m mtg_tracker.importers.decklistcache data/mtg_decklistcache/Tournaments/MTGmelee/2026/05/16/ottawa-round-12-regional-championship-standard-416522-2026-05-16.json
```

## Current progress

The Dashboard shows live event, deck, and match totals and archetype share. Deck
Browser searches the full database and opens full decklists from its results.
Each tournament appearance opens that event's standings and matchup statistics.
Matchup rates use matches between labeled decks.

## Development checks

From the project folder:

```powershell
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

From `frontend`:

```powershell
npm test
npm run build
```

See the [API contract](docs/api-contract.md),
[database details](docs/schema-integration.md),
[architecture](docs/architecture.md), and [contribution guide](CONTRIBUTING.md).
Teammates picking up remaining sections: start with [docs/handoff.md](docs/handoff.md).
Older Task 3 checklist files predate the current schema. Use these linked documents
for the current setup and API.
