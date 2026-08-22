# Deploy: Vercel (frontend) + Render (backend)

Local `npm run dev` is unchanged. Vite still proxies `/api` to `http://127.0.0.1:8000` when `VITE_API_BASE_URL` is empty.

Production split:

- **Frontend** → Vercel (`frontend/`)
- **API** → Render (`backend/`) + Render Postgres

Deploy the API first. The Vercel build bakes the API URL in at build time.

## 1. Push the repo to GitHub

Vercel and Render both pull from GitHub.

## 2. Backend on Render

1. Open [https://dashboard.render.com](https://dashboard.render.com) and sign in with GitHub.
2. **New** → **Blueprint** and select this repo (uses `render.yaml`), **or** create resources by hand:

   **Postgres**

   - New → PostgreSQL
   - Name: `reroute-db`
   - Copy the **Internal Database URL** later

   **Web service**

   - New → Web Service → this repo
   - **Root Directory:** `backend`
   - **Runtime:** Python 3
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path:** `/health`

3. Environment variables on the web service:

   | Key | Value |
   | --- | --- |
   | `APP_ENV` | `production` |
   | `SEED_ON_START` | `true` |
   | `AUTH_REQUIRED` | `false` |
   | `DATA_SOURCE` | `synthetic` |
   | `LLM_PROVIDER` | `none` (or `anthropic` / `openai` plus a real key) |
   | `DATABASE_URL` | From the Render Postgres addon (Internal Database URL). `postgres://` is rewritten automatically. |
   | `CORS_ORIGINS` | Your Vercel origin, e.g. `https://reroute.vercel.app` (no trailing slash) |
   | `CORS_ORIGIN_REGEX` | `https://([a-z0-9-]+\.)*vercel\.app` (covers preview deploys) |
   | `JWT_SECRET` | A long random string (Render can generate this) |
   | `DEMO_PASSWORD` | Keep `RerouteDemo!2026` for the hackathon, or rotate it |

4. Deploy. First boot creates tables and seeds Helios Brands demo data (`SEED_ON_START=true` skips if already seeded).
5. Open `https://<your-service>.onrender.com/health` and `/docs`. Save the origin, for example `https://reroute-api.onrender.com`.

Free Render web services **spin down** after idle. The first request after sleep can take 30–60s.

Do **not** use SQLite on Render. The disk is ephemeral and the demo data would vanish on every deploy.

## 3. Frontend on Vercel

1. Open [https://vercel.com](https://vercel.com) → **Add New** → **Project** → this GitHub repo.
2. **Root Directory:** `frontend` (Edit → `frontend`).
3. Framework Preset: Vite. Build `npm run build`, output `dist`.
4. Environment variable (Production **and** Preview):

   | Key | Value |
   | --- | --- |
   | `VITE_API_BASE_URL` | Render origin with **no trailing slash**, e.g. `https://reroute-api.onrender.com` |

5. Deploy.
6. Copy the Vercel URL (and any custom domain). Put it in Render `CORS_ORIGINS`, then **redeploy the API** (or restart) so CORS picks it up.

If you change `VITE_API_BASE_URL`, trigger a **new Vercel deploy**. It is compile-time, not runtime.

## 4. Smoke test

1. `https://<vercel-app>.vercel.app` — landing page
2. `https://<vercel-app>.vercel.app/app` — control tower
3. Browser DevTools → Network: `/api/dashboard` should go to Render and return 200
4. Run **Singapore Port Closure** and approve

If the UI loads but APIs fail:

- CORS: Vercel origin missing from `CORS_ORIGINS` (and not a `*.vercel.app` preview)
- Wrong `VITE_API_BASE_URL` (trailing slash is stripped; `http` vs `https` still matters)
- Render service asleep — wait and retry `/health`

## 5. Local still works

```powershell
cd backend
.\.venv\Scripts\activate
uvicorn app.main:app --reload --port 8000

cd frontend
npm run dev
```

Leave `VITE_API_BASE_URL` unset so the Vite proxy is used.
