# 🌾 KisanMitra

> **Smart Crop Planning, Market Price Intelligence & Oversupply Risk Platform for Karnataka Farmers**

KisanMitra is an agricultural market intelligence platform built for farmers and agricultural administrators in Karnataka. It combines **60-day mandi price forecasting**, **district-level sowing saturation tracking**, **bilingual (English + Kannada) Farmer & Admin web dashboards**, **AI-assisted agronomy advisory (pgvector + Gemini RAG)**, and a live **Telegram Bot (`@KisanMitraAssistBot`)**.

---

## ✨ Key Capabilities

1. **60-Day Mandi Price Terminal (`TerminalView`)**
   - Random Forest (`v2.2.0-rf`, 16-feature pan-Karnataka model) forecasts across **9 trained crops** (`Brinjal`, `Cabbage`, `Capsicum`, `Groundnut`, `Maize`, `Onion`, `Potato`, `Ragi`, `Tomato`) and **145 markets**.
   - Interactive spline forecast chart with **15–85th percentile risk bounds**, **T+60 Projected Spot**, **Net Structural Shift**, **per-crop MAPE reliability badges**, **MSP floor comparison**, and **what-if scenario simulation**.
   - **Active Forecasts** bar highlighting all fresh market–crop pairs backed by recent AGMARKNET arrivals.
2. **Sowing Saturation Choropleth Map (`InsightsView`)**
   - Live district-level Karnataka GeoJSON choropleth map coloured by saturation risk tier (`LOW < 40%`, `MEDIUM 40–70%`, `HIGH ≥ 70%`, or `DATA N/A`).
   - Resolves APMC market names and legacy district spellings (e.g. `Belgaum APMC` → `Belagavi`, `Shimoga` → `Shivamogga`) to canonical districts.
   - Season-aware queries (`Rabi 2026-2027`, `Kharif`, `Zaid`) with explicit fallback disclosure.
3. **Bilingual Farmer & Admin PWA (`frontend/`)**
   - Dynamic **English / Kannada (`EN` / `ಕನ್ನಡ`)** translation across all farmer workspace views (`Advisory`, `Weather`, `Declare Sowing`, `Market Prices`, `Saturation Index`, `Crop Calendar`), persisted in `localStorage`.
   - Live **10-crop AGMARKNET price marquee** with day-over-day deltas and staleness indicators.
4. **Deterministic Intent Guardrails + RAG Agronomy Advisory**
   - Price, sowing declaration, and saturation queries **bypass the LLM** and query PostgreSQL / ML pipelines directly to prevent hallucinated numbers.
   - Pest, soil, and crop management queries route through **pgvector + Gemini RAG** (`knowledge_chunks`).
5. **Telegram Bot (`@KisanMitraAssistBot`) & Automated Data Refresh**
   - Supports slash commands (`/price`, `/saturation`, `/declare`, `/advisory`, `/mycrops`) and natural-language / Kanglish queries over FastAPI webhooks (`/webhook/telegram`).
   - Automated **2× daily AGMARKNET price ingestion** via GitHub Actions (`.github/workflows/daily-price-refresh.yml`).

---

## 🏗️ Tech Stack

| Layer | Technologies |
|---|---|
| **Backend API** | FastAPI (Python 3.12+), SQLAlchemy (asyncpg), Pydantic v2 |
| **Database** | Neon PostgreSQL + `pgvector` |
| **Machine Learning** | `scikit-learn` `RandomForestRegressor` (`v2.2.0-rf`), `pandas`, `numpy` |
| **Bot & Messaging** | `aiogram 3` (webhook & polling), WhatsApp Cloud webhook |
| **Frontend PWA** | React 18, Vite 8, TailwindCSS, Recharts, React-Leaflet, `i18next` |
| **CI/CD & Hosting** | GitHub Actions (`ci.yml`, `cd.yml`, `daily-price-refresh.yml`), Render (API), Neon (DB), Cloudflare Pages (PWA) |

---

## 📂 Repository Structure

```text
kisanmitra/
├── backend/                     # FastAPI REST API & services
│   ├── core/                    # Config, async DB engine, ORM models, agronomic dates, request guard
│   ├── routers/                 # API routes (prices, farmers, conversation, system, webhooks, auth)
│   └── services/                # ML inference, price ingestion/freshness, saturation, RAG, NLU
├── telegram_bot/                # Aiogram 3 Telegram bot handlers, formatters & middleware
├── frontend/                    # Vite + React 18 PWA (Farmer & Admin workspaces)
│   ├── src/pages/               # TerminalView, InsightsView, AdvisoryView, WeatherView, DeclareView, etc.
│   ├── src/components/          # Layout (marquee, sidebar, i18n toggle), shared UI primitives
│   └── tests/                   # Node test suite for frontend logic & API resilience
├── scripts/                     # DB init, AGMARKNET ingestion, model training, RAG & synthetic seeding
├── tests/                       # Pytest backend, NLU, ML provenance & security test suite
├── docs/                        # Deployment runbooks, audit plans & academic evaluation notes
├── artifacts/                   # Tracked benchmark & E2E audit reports
├── deploy/                      # Dockerfiles, Nginx/Caddy & environment templates
├── .github/workflows/           # CI, CD, load-test & daily AGMARKNET refresh workflows
├── render.yaml                  # Render blueprint configuration
└── requirements.txt             # Python dependencies
```

---

## 🚀 Local Development

### 1. Environment Setup
```bash
cp .env.example .env
# Fill in DATABASE_URL, SECRET_KEY, GEMINI_API_KEY, TELEGRAM_BOT_TOKEN, DATA_GOV_API_KEY
```

### 2. Backend API (FastAPI)
```bash
source venv/bin/activate
pip install -r requirements.txt
venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

### 3. Frontend PWA (Vite + React)
```bash
cd frontend
npm install
npm run dev
```
Open **http://localhost:5173** in your browser.

---

## 🚀 Deployment Architecture

| Component | Platform | Notes |
|---|---|---|
| **Backend API & Telegram Webhook** | Render (Docker) | Blueprint in [`render.yaml`](render.yaml); model tarball fetched via `MODEL_URL` + `MODEL_SHA256` |
| **Database** | Neon PostgreSQL + `pgvector` | Stores `mandi_prices`, `crop_declarations`, `knowledge_chunks`, `chat_history` |
| **Frontend PWA** | Cloudflare Pages | Auto-built from `frontend/` (`npm run build`) |
| **Data Pipeline** | GitHub Actions | [`daily-price-refresh.yml`](.github/workflows/daily-price-refresh.yml) runs twice daily |

See [`docs/RENDER_NEON_CLOUDFLARE_DEPLOYMENT.md`](docs/RENDER_NEON_CLOUDFLARE_DEPLOYMENT.md) and [`docs/DEPLOYMENT_RUNBOOK.md`](docs/DEPLOYMENT_RUNBOOK.md) for full instructions.

---

## 🛡️ Testing

Run the backend test suite:
```bash
PYTHONPATH=. venv/bin/pytest tests/ -q
```

Run the frontend test suite and production build:
```bash
cd frontend && npm test && npm run build
```

---

## 📜 License
Distributed under the MIT License.
