# CampusHub — Backend & Database Handoff Guide (For Teammates & Their AI)

The **Frontend UI** (`frontend/`) is complete and verified.
Follow this guide + [API_CONTRACT.md](./API_CONTRACT.md) to build and connect the **Python + FastAPI + FIFO/LRU/LFU Engine** and **MongoDB Database** without needing to modify any frontend UI code.

---

## 1. Quick Start: Run the Frontend Locally

```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`. By default it runs in **Frontend Preview Mode** (local JS adapter) so you can inspect every screen before the backend is ready.

---

## 2. How to Connect Your FastAPI Backend to This Frontend

1. Start FastAPI on port `8000`:
   ```bash
   uvicorn main:app --reload --port 8000
   ```
2. **Enable CORS** in FastAPI for the React dev server (and your deployed Vercel URL later):
   ```python
   from fastapi.middleware.cors import CORSMiddleware

   app.add_middleware(
       CORSMiddleware,
       allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "*"],
       allow_credentials=True,
       allow_methods=["*"],
       allow_headers=["*"],
   )
   ```
3. In the running CampusHub UI, click the **`Preview Mode`** pill in the top-right header (or sidebar footer) → enter `http://localhost:8000` → click **Test** → switch to **Live FastAPI Backend** → click **Apply Mode**.

---

## 3. MongoDB Schemas Expected by the Frontend

### Collection 1: `resources`
Every academic document returned by `GET /api/resources`, `GET /api/resources/{id}`, and `POST /api/resources` should include these fields:

```json
{
  "id": "RES_CN_U1",
  "cacheKey": "CN_UNIT1",
  "title": "Computer Networks — Unit 1: OSI & TCP/IP Layers",
  "subject": "Computer Networks",
  "subjectCode": "CS401",
  "semester": "Sem 4",
  "unit": "Unit 1",
  "type": "Notes",
  "fileType": "PDF",
  "fileSize": "2.4 MB",
  "pages": 34,
  "author": "Prof. K. Sharma",
  "uploadedAt": "2026-10-12",
  "accessCount": 148,
  "tags": ["OSI Model", "TCP/IP", "Encapsulation"],
  "accent": "indigo",
  "description": "Detailed lecture notes covering OSI and TCP/IP layers.",
  "fileUrl": "http://localhost:8000/uploads/cn_unit1.pdf",
  "previewHighlights": [
    "Comparison between OSI 7-layer and TCP/IP 4-layer models"
  ]
}
```
- **Important for PDF Viewing & Uploads (`POST /api/resources`):**
  - Save uploaded files (e.g. in `./uploads/`) and mount static serving in FastAPI (`app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")`).
  - Return the full accessible `fileUrl` (e.g. `http://localhost:8000/uploads/<filename>.pdf`) so the frontend's `ResourceViewerModal` renders the real PDF in an `<iframe>`.

### Collection 2: `timetable`
Returned by `GET /api/timetable` as `{ "classes": [ ... ] }`:
```json
{
  "id": "TT_1",
  "day": "Monday",
  "time": "09:00 AM - 09:55 AM",
  "subjectCode": "CS401",
  "subject": "Computer Networks",
  "room": "Block C · 304",
  "faculty": "Prof. K. Sharma",
  "type": "Lecture"
}
```

### Collection 3: `announcements`
Returned by `GET /api/announcements` as `{ "announcements": [ ... ] }`:
```json
{
  "id": "ANN_1",
  "title": "End-Semester Exam Question Bank Uploaded",
  "category": "Exams",
  "date": "2026-12-12",
  "priority": "high",
  "summary": "OS and DBMS previous year solved papers are now available.",
  "author": "Examination Cell"
}
```

---

## 4. Required Cache Engine Behavior (`FIFO`, `LRU`, `LFU`)

1. **`GET /api/resources/{id}` MUST go through the active cache engine** (`FIFO`, `LRU`, or `LFU`) before querying MongoDB:
   - On **HIT**: return cached resource + `"status": "HIT"`, increment hit counter, update recency/frequency.
   - On **MISS**: fetch from MongoDB, insert into cache (evicting if full), return `"status": "MISS"` and `"evictedKey"`.
2. **LFU Tie-Breaker Decision:** When multiple cached keys share the minimum frequency, evict the **least recently used** key among them.
3. **Endpoints to implement** (full schemas in [API_CONTRACT.md](./API_CONTRACT.md)):
   - `GET /api/resources`
   - `GET /api/resources/{id}`
   - `POST /api/resources` (`multipart/form-data` file upload)
   - `GET /api/timetable`
   - `GET /api/announcements`
   - `GET /api/cache/stats`
   - `POST /api/cache/policy`
   - `POST /api/cache/reset`
   - `POST /api/cache/simulate`
   - `POST /api/benchmarks/run` (runs genuine Recency-Biased & Zipfian workloads and returns measured hit rates, evictions, execution time, and capacity-scaling data)

---

## 5. Copy-Paste Prompt for Your Teammates' AI

Share the `frontend/` folder with your teammates and paste this prompt into their AI assistant:

> **Prompt:**  
> "Read `frontend/TEAM_BACKEND_HANDOFF.md` and `frontend/API_CONTRACT.md`.  
> Using Python + FastAPI + MongoDB, implement:  
> 1. Genuine O(1) FIFO (HashMap + Queue), O(1) LRU (HashMap + Doubly Linked List), and O(1) amortized LFU (HashMap + Frequency Buckets with LRU tie-breaker) cache classes in `backend/algorithms/`.  
> 2. MongoDB models and seed data for `resources`, `timetable`, and `announcements` matching `TEAM_BACKEND_HANDOFF.md`.  
> 3. FastAPI endpoints matching every path and JSON response in `frontend/API_CONTRACT.md`, including multipart PDF upload (`POST /api/resources`) with static `/uploads` serving and CORS enabled for `http://localhost:5173`.  
> 4. Benchmark scripts comparing FIFO, LRU, and LFU on Recency-Biased and Zipfian workloads wired to `POST /api/benchmarks/run`."
