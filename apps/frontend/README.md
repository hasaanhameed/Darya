# Darya frontend

The Next.js dashboard: a map of the river network, a schematic of the river system, active alerts and per-reach details.
Read `DESIGN.md` before any UI work. Stack decisions are ADR-010 to ADR-016 in `docs/DECISIONS.md`.

## Setup
You need Node.js 22 or newer. npm comes with it.

```bash
cd apps/frontend
npm install
cp .env.example .env.local     # Windows PowerShell: Copy-Item .env.example .env.local
```

## Commands
| Task | Command |
|---|---|
| Run the dev server | `npm run dev`, then open http://localhost:3000 |
| Unit tests | `npm test` |
| Lint | `npm run lint` |
| Production build | `npm run build`, then `npm start` |

## Data: real API or sample data
The dashboard only reads from the FastAPI backend, at `NEXT_PUBLIC_API_BASE_URL`.
- **Real data:** start the API first (`uvicorn app.main:app` in `apps/backend`; see `apps/backend/CLAUDE.md`). It replays the 2022 flood season (7 Jul – 31 Oct), so the day slider covers those days. If the API is down, the page says so.
- **To preview with made-up values,** set `NEXT_PUBLIC_USE_SAMPLE_DATA=true` in `.env.local` and restart `npm run dev`.
  - A dark banner at the top says the data is sample data.
  - The sample lives in `src/lib/api/sample.ts`. The node list, FFD flood limits and river shapes (`sampleReachPaths.json`) in it are real (from `docs/DATA.md`). Every flow, forecast, rainfall, flood area and alert is made up.
  - Never turn it on for a shared or deployed build.

## API the frontend expects
The response types are in `src/lib/api/types.ts`. All times are UTC, and units are part of the field names.
Once the backend publishes `/openapi.json`, the hand-written types get replaced by a generated client (ADR-012).

`day` is the day to show, as `YYYY-MM-DD`. Answers must use only what was known on that day, except `outcome`.

| Method | Path | Returns | Used for |
|---|---|---|---|
| GET | `/timeline` | `Timeline` (first and last day that can be shown) | Day slider |
| GET | `/network` | `RiverNetwork` (nodes with FFD limits, reaches with their river path) | Map lines and markers, schematic |
| GET | `/state?day=` | `NodeState[]` (inflow, outflow, level per node, each marked measured or modelled) | Schematic flows, panel values |
| GET | `/risk?day=` | `ReachRisk[]` (category, forecast peak, range, reasons). Reaches that can't be assessed are left out | Reach colors, reach panel |
| GET | `/alerts?status=active&day=` | `Alert[]` | Active alerts list |
| GET | `/water?day=` | `ReachWater[]` (latest satellite pass per reach) | Flood water on the map |
| GET | `/reaches/{reach_id}/water?day=` | `ReachWater[]` (every pass up to that day, oldest first) | Reach panel flood water |
| GET | `/nodes/{node_id}/series?day=` | `NodeSeries` (14 days of flow and rain, 3-day forecast, what happened, and the forecast's measured skill) | Panel charts and staff |

Reach ids match the backend's `reaches` table: `<upstream>_<downstream>`, e.g. `taunsa_guddu`.

## Layout
```
src/
  app/            routes, layout, global styles and design tokens (globals.css)
  components/
    dashboard/    the map page: resizable rail + map + panel + day slider
    timeline/     the day slider
    legend/       the map key
    map/          MapLibre map (client-only) and node marker shapes
    schematic/    the river line diagram in the left rail
    alerts/       alert list
    reach/        reach panel, risk badge, satellite flood water
    station/      station panel, and the readings shared with the reach panel (staff, charts)
    charts/       flow and forecast chart with uncertainty band, small bar chart
    layout/       header, navigation, disclaimer line, sample-data banner, text page frame
    ui/           small shared pieces (skeleton, collapsible section, detail panel)
  lib/
    api/          types, the fetch client, query hooks, sample data
    format/       units and PKT time formatting
    risk/         flood categories, labels, colors
    network.ts    reach names and upstream-to-downstream ordering
```
Unit tests sit next to the code they test (`*.test.ts`).

## Known limits
- `/results` and `/sources` hold real figures typed in by hand. Update them when the experiments or `docs/DATA.md` change.
- Not built yet: the `/alerts`, `/terms` and `/privacy` pages, and a phone layout.
