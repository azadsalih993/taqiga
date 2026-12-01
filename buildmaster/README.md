# BuildMaster AI — v1.0

Construction project management web app for companies running multiple residential and commercial projects:
companies → projects → towers → floors → zones → disciplines → activities → BOQ items, plus contracts, payments,
scheduling, materials, documents and an AI assistant. UI in **English, Kurdish Sorani and Arabic** with full RTL/LTR.

**Stack:** Next.js 14 (App Router) + TypeScript, Tailwind CSS, Supabase (PostgreSQL, Auth, Storage), Recharts,
ExcelJS (Excel import/export), OpenAI API (server-side route).

## Quick start

```bash
cd buildmaster
npm install
cp .env.example .env.local   # optional – see below
npm run dev                  # http://localhost:3000
```

With the Supabase variables empty the app runs in **demo mode**: a realistic sample dataset (2 active projects,
3 towers, ~40 floors, 425 BOQ items, 10 contracts, payments, materials) is generated in the browser's localStorage
and any email/password signs you in. Settings → *Reset demo data* restores it.

## Connecting Supabase (production)

1. Create a Supabase project.
2. Run `supabase/migrations/0001_init.sql` in the SQL editor (or `supabase db push`). It creates all tables,
   row-level security (every row is scoped to a company; users only see companies they are members of),
   the `documents` storage bucket and its policies, and triggers that
   - derive `company_id` from `project_id` on every project child table,
   - add the creator as `owner` of a new company,
   - keep `boq_items.executed_qty` in sync with `progress_entries`.
3. Set in `.env.local`:
   ```
   NEXT_PUBLIC_SUPABASE_URL=https://xxxx.supabase.co
   NEXT_PUBLIC_SUPABASE_ANON_KEY=...
   ```
4. Sign up in the app, create a company, then projects.

Member roles: `owner`, `admin`, `engineer` (read/write) and `viewer` (read-only), stored in `company_members`.

## AI assistant

Set `OPENAI_API_KEY` (and optionally `OPENAI_MODEL`, default `gpt-4o-mini`) on the server. The browser sends a
numbers-only snapshot of the selected scope (progress, delays, contracts, stock) to `/api/ai`; the key never
reaches the client. The assistant answers in the language of the question.

## Modules

| Module | Highlights |
|---|---|
| Dashboard | 12 KPIs, planned-vs-actual S-curve, monthly executed value, financial performance per project, material consumption, contractor performance (progress, SPI, delays), stock summary, delayed & upcoming activities; filter by company / project / tower / date range |
| Companies | companies, contractors, disciplines |
| Projects | budgets & dates, towers with automatic floor generation (basements, ground, typical, roof + elevations), floors, zones, project documents |
| BOQ | all item fields, live calculations, filters, sort, search, totals, item details with dated progress entries, Excel template / import (upsert by item code) / export |
| Contracts | contract register, linked BOQ items, variations (only approved ones revise the value), advance / progress / final payments with automatic retention and advance-recovery, outstanding balance, contract documents |
| Schedule | activities with planned/actual dates, weights, predecessors (auto-shift start), Gantt with today line and delay highlighting, table view, Excel export |
| Materials | materials, receipts/issues, running balance, stock value, low-stock alerts (issues cannot exceed balance) |
| Documents | drawings, specifications, contracts, reports in Supabase Storage (signed URLs) |

### Calculation rules (`src/lib/calc.ts`, mirrored as generated columns in SQL)

- Remaining Qty = Approved Qty − Executed Qty
- Executed Value = Executed Qty × Unit Rate
- Remaining Value = Remaining Qty × Unit Rate
- Progress % = Executed Qty / Approved Qty × 100
- Revised Contract Value = Original (or sum of linked BOQ) + approved variations
- Outstanding = Revised − net paid
- Planned % of an activity is linear between planned start and end; project progress is weight-averaged;
  an activity is *delayed* when planned − actual > 5 %.

## Scripts

`npm run dev` · `npm run build` · `npm start` · `npm run lint` · `npm run typecheck` · `npm test` (calculation unit tests)

## Windows desktop app (.exe)

The desktop build is the same app in an Electron window, running in demo mode (data saved on the PC under
`%APPDATA%\buildmaster-ai`). It doesn't need Supabase.

- **BuildMaster-AI-Setup-x.y.z.exe**: per-user installer (no admin rights). Creates Desktop and Start-menu
  shortcuts and registers an uninstaller in *Apps & features*.
- **BuildMaster-AI-Portable-x.y.z.exe**: single file, runs without installing.

AI assistant on desktop: **File → AI settings (OpenAI key)…** opens `config.json`. Put your key in
`openaiApiKey`, save, then reload the window with **View → Reload**.

Building:
- On GitHub: Actions → *Build BuildMaster AI (Windows)* → Run workflow → download the artifacts.
- Locally (Windows, Linux or macOS with NSIS `makensis` on PATH): `npm run dist:win` writes both files to `dist/`.
  `npm run desktop` builds and opens the app without packaging it.

The installers aren't code-signed, so Windows SmartScreen may show "Windows protected your PC". Click
**More info → Run anyway**.
