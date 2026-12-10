# NL2SQL Query Engine

**Query any database in plain English. Ask a question, get a chart.**

Powered by **Gemini 1.5 Flash** · **FastAPI** · **React** · **Redis** · **SQLAlchemy**

[![CI](https://github.com/piyush-jaloniya/NL2SQL/actions/workflows/ci.yml/badge.svg)](https://github.com/piyush-jaloniya/NL2SQL/actions)
![Python](https://img.shields.io/badge/Python-3.12-blue)
![React](https://img.shields.io/badge/React-19-61dafb)
[![Tests](https://img.shields.io/badge/tests-166%20passed-brightgreen)](https://github.com/piyush-jaloniya/NL2SQL/actions/runs/48519842026)

---

## What it does

Type *"Show top 10 customers by revenue last quarter"* — the engine converts it to SQL using Gemini 1.5 Flash, executes it against your database, and returns an interactive chart. No SQL required.

**Features:** NL→SQL · Multi-turn refinement · Ambiguity clarification · SQL explainer · Query optimizer · **Visual BI Explorer (Tableau-like)** · **Query Recommendations** · Auto-charts · CSV/PNG export · Redis caching · JWT auth · Rate limiting · Encrypted credentials · Dialect awareness · Query Audit Log

## Example query

“Which countries generated the most revenue?”

![NL2SQL workspace showing the question, its SQL query, and a bar chart ranking Canada, Germany, and Brazil by invoice revenue](docs/images/nl2sql-query-demo.jpg)

The screenshot shows a demo SQL response executed against the bundled Chinook SQLite database.

```sql
SELECT
  BillingCountry AS country,
  ROUND(SUM(Total), 2) AS revenue
FROM Invoice
GROUP BY BillingCountry
ORDER BY revenue DESC;
```

Canada leads the sample with 5.94 in invoice revenue, followed by Germany (3.96) and Brazil (1.98).

---

## Architecture

```
Browser (React + Vite + Tailwind)
  │  Axios + JWT
  ▼
FastAPI Backend
  ├─ Rate limit (Redis)
  ├─ Schema introspect (Redis cache → DB)
  ├─ Smart context trim (relevance scoring)
  ├─ Gemini 1.5 Flash → SQL
  ├─ SQL validation (SELECT-only + injection block)
  ├─ Result cache (Redis)
  ├─ **Type inference (Categorical/Measure)**
  └─ Execute on user's DB (SQLAlchemy)
       │                    │
  SQLite/Postgres         User's DB
  (app metadata)    (PostgreSQL/MySQL/SQLite)
```

---

## Quick start

```bash
# 1. Clone
git clone https://github.com/piyush-jaloniya/NL2SQL.git && cd NL2SQL

# 2. Configure backend
cp backend/.env.example backend/.env
# Fill in: GEMINI_API_KEY, SECRET_KEY, FERNET_KEY

# 3. Start Redis
docker run -d -p 6379:6379 redis:7-alpine

# 4. Start backend
cd backend && pip install -r requirements.txt "pydantic[email]"
uvicorn app.main:app --reload --port 8000

# 5. Start frontend
cd ../frontend && npm install && npm run dev
# → http://localhost:5173
```

**First use:** Register → Add SQLite connection (`./demo/chinook.db`) → Ask a question.

---

## Docker Compose

```bash
# 1) Create root Docker env file
cp .env.example .env

# 2) Start all services
docker compose up --build
# Frontend → http://localhost:3000
# Backend  → http://localhost:8000/docs
```

PowerShell (Windows) alternative to create `.env`:

```powershell
Copy-Item .env.example .env
docker compose up --build
```

---

## Deploy to Render.com

1. Fork repo on GitHub
2. **Render Dashboard → New → Blueprint** → connect your fork
3. Render reads `render.yaml` and creates API + Redis + static frontend automatically
4. Set `GEMINI_API_KEY`, `FERNET_KEY`, `ALLOWED_ORIGINS` in dashboard

> **Free tier cold starts:** Use [UptimeRobot](https://uptimerobot.com) to ping `/health` every 10 min.
> **Always-on:** Upgrade backend to Starter plan ($7/mo).

---

## Tests

```bash
cd backend

# Fast unit tests (no external deps)
pytest tests/test_sql_validation.py tests/test_schema_service.py \
       tests/test_query_executor.py tests/test_phase5_advanced.py -v

# Auth integration tests (needs Redis)
pytest tests/test_auth.py -v

# Full suite
pytest tests/ --ignore=tests/test_golden_queries.py -q
# → 166 passed
```

| File | Tests | Covers |
|---|---|---|
| test_sql_validation | 22 | SELECT/block/LIMIT/chart inference |
| test_schema_service | 18 | Introspection, URL builder, context |
| test_query_executor | 33 | Execution, limits, 17 injection patterns |
| test_auth | 16 | Register, login, JWT, refresh |
| test_phase5_advanced | 17 | Smart trimming, FK propagation, sessions |
| test_golden_queries | 20 | E2E NL→SQL (needs `GEMINI_API_KEY`) |

---

## API reference

Full docs at `http://localhost:8000/docs`

| Endpoint | Description |
|---|---|
| `POST /api/auth/register` | Create account |
| `POST /api/auth/login` | JWT token |
| `POST /api/auth/refresh` | Silent token renewal |
| `GET  /api/connections/{id}/schema` | Introspect schema |
| `POST /api/query/ask` | NL → SQL → execute |
| `POST /api/query/clarify` | Answer clarification question |
| `POST /api/query/refine` | Multi-turn: modify previous query |
| `POST /api/query/run-sql` | Manual SQL execution |
| `POST /api/query/explain` | SQL → plain English |
| `POST /api/query/optimize` | Performance suggestions |
| `POST /api/query/recommendations` | AI-powered query suggestions |
| `GET  /api/analytics/stats` | Usage stats |

---

## Visual BI Explorer (New!)

The project now includes a **Tableau-inspired discovery interface** for deeper data analysis:

- **Dimensions & Measures:** Automatic categorization of columns into categorical (dimensions) and numeric (measures).
- **Show Me panel:** Dynamic chart recommendations (Bar, Line, Pie, Scatter, Table) based on selected axes.
- **Interactive Filters:** Real-time client-side filtering by any categorical dimension.
- **Drill-down:** Seamlessly refine queries by clicking on chart elements.

---

## Security

- **SQL injection:** `sqlglot` Abstract Syntax Tree (AST) parsing enforces SELECT-only and schema-aware UNION protection, plus a heuristic regex blocklist for DML/Commands.
- **Credentials:** Fernet AES-128 encryption at rest
- **Auth:** JWT Bearer on all endpoints; bcrypt (cost 12) passwords
- **Rate limits:** 20 queries/min per user via Redis
- **Row limit:** LIMIT 1000 auto-injected

---

## Demo queries (Chinook database)

- *"Top 5 artists by track count"*
- *"Total revenue by country"*
- *"Show monthly sales for 2010"*
- *"Which customers spent the most?"*
- *"How many tracks per genre?"*

---

## License

MIT
