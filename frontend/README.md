# CampusHub — Frontend UI (`frontend/`)

Smart Campus Resource Management System & **CachePolicyAnalyzer** UI built with **React**, **Tailwind CSS**, **Framer Motion**, **Lucide Icons**, and **Recharts**.

## Features Included

### Part A — Student Resource Portal
- **Overview Dashboard:** Academic metrics, active cache hit-rate KPIs, Today's Classes, Popular Resources, Academic Milestones, and Announcements.
- **Academic Resource Library:** Subject tabs, search bar, semester/unit/type/sort filters, cached-status badges, **Drag-and-Drop PDF/Resource Upload**, and **Live Resource Viewer** (renders uploaded PDFs directly in-browser and triggers live cache events).
- **Timetable & Announcements:** Interactive day tabs and category-filtered notices.
- *Per faculty guidelines, login/signup/authentication is intentionally excluded.*

### Part B — CachePolicyAnalyzer Dashboard
- **Cache Intelligence:** Live **FIFO / LRU / LFU** policy switcher, configurable cache capacity (`2–8`), animated cache slot visualizer (MRU head, Next-Evict indicators, LFU frequencies), and real-time HIT/MISS event stream.
- **Policy Comparison:** Side-by-side execution of FIFO, LRU, and LFU on identical sequences (including Faculty PDF presets & custom sequences) with a step-by-step state debugger.
- **Benchmark Results:** Workload A (Recency-Biased) vs. Workload B (Skewed / Zipfian) comparison charts, capacity scaling line chart, and JSON export.

## Quick Start

```bash
npm install
npm run dev
```

## Connecting the FastAPI + MongoDB Backend

1. Review [TEAM_BACKEND_HANDOFF.md](./TEAM_BACKEND_HANDOFF.md) and [API_CONTRACT.md](./API_CONTRACT.md) for the exact MongoDB schemas, endpoint specifications, and a ready-to-use teammate AI prompt.
2. Start your FastAPI backend (default `http://localhost:8000`) with CORS enabled for the frontend origin.
3. Click the **Preview Mode / FastAPI Live** pill in the top bar (or sidebar footer), enter your backend URL, test `/api/cache/stats`, and switch to **Live FastAPI Backend**.
4. You can also preconfigure it via `.env`:
   ```env
   VITE_API_BASE_URL=http://localhost:8000
   ```
