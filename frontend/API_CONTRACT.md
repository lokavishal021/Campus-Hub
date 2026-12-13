# CampusHub — Frontend ↔ Backend API Contract

This document defines the exact REST API endpoints and JSON payloads expected by the **CampusHub Frontend** (`src/services/api.js`).

By default, set `VITE_API_BASE_URL=http://localhost:8000` in `.env` when running the FastAPI backend. If the backend is unreachable or when running in **Frontend Preview Mode**, the frontend falls back to a clearly badged local preview adapter so UI development and demos remain testable.

---

## 1. Academic Resources (Student Resource Portal)

### `GET /api/resources`
Query parameters (optional):
- `subject`: string (e.g. `"Computer Networks"`)
- `semester`: string (e.g. `"Sem 4"`)
- `unit`: string (e.g. `"Unit 1"`)
- `type`: `"Notes" | "Question Paper" | "Lab Manual" | "Assignment" | "Syllabus"`
- `search`: string
- `sort`: `"recent" | "title" | "popular"`

Response `200 OK`:
```json
{
  "resources": [
    {
      "id": "RES_CN_U1",
      "cacheKey": "resource:CN_UNIT1",
      "title": "Computer Networks — Unit 1: OSI & TCP/IP Models",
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
      "accessCount": 142,
      "tags": ["OSI", "TCP/IP", "Protocols"],
      "description": "Complete unit notes covering layered network architectures and encapsulation.",
      "fileUrl": "/files/cn_unit1.pdf"
    }
  ]
}
```

### `GET /api/resources/:id`
**Important:** Accessing a resource MUST pass through the active **Cache Engine (FIFO / LRU / LFU)** in the backend before querying MongoDB!

Response `200 OK`:
```json
{
  "resource": { "...": "full resource object" },
  "cacheEvent": {
    "key": "resource:CN_UNIT1",
    "policy": "LRU",
    "status": "HIT",
    "evictedKey": null,
    "latencyMs": 0.42,
    "timestamp": "2026-12-13T07:15:00Z"
  }
}
```

### `POST /api/resources` (File Upload — `multipart/form-data`)
FormData fields:
- `file`: Binary PDF/document file
- `title`: string
- `subject`: string
- `subjectCode`: string
- `semester`: string
- `unit`: string
- `type`: string
- `author`: string
- `description`: string
- `tags`: JSON string array

Response `201 Created`:
```json
{
  "resource": { "...": "created resource metadata + fileUrl" }
}
```

---

## 2. Timetable & Announcements

### `GET /api/timetable`
Response `200 OK`:
```json
{
  "classes": [
    {
      "id": "TT_1",
      "day": "Monday",
      "time": "09:00 AM - 09:50 AM",
      "subjectCode": "CS401",
      "subject": "Computer Networks",
      "room": "Block C - 304",
      "faculty": "Prof. K. Sharma",
      "type": "Lecture"
    }
  ]
}
```

### `GET /api/announcements`
Response `200 OK`:
```json
{
  "announcements": [
    {
      "id": "ANN_1",
      "title": "Mid-Semester Examination Schedule Released",
      "category": "Exams",
      "date": "2026-12-10",
      "priority": "high",
      "summary": "Timetable for Sem 4 & Sem 6 mid-semester exams is now live."
    }
  ]
}
```

---

## 3. Cache Intelligence Engine

### `GET /api/cache/stats`
Response `200 OK`:
```json
{
  "policy": "LRU",
  "capacity": 4,
  "hits": 18,
  "misses": 9,
  "hitRate": 66.67,
  "evictions": 5,
  "avgLatencyMs": 1.14,
  "entries": [
    {
      "key": "resource:CN_UNIT1",
      "title": "Computer Networks — Unit 1",
      "frequency": 5,
      "insertedOrder": 1,
      "recencyRank": 1,
      "lastAccessed": "12:40:12"
    }
  ],
  "recentLogs": [
    {
      "step": 27,
      "key": "resource:CN_UNIT1",
      "status": "HIT",
      "evictedKey": null,
      "policy": "LRU",
      "latencyMs": 0.31
    }
  ]
}
```

### `POST /api/cache/policy`
Request:
```json
{
  "policy": "LRU",
  "capacity": 4
}
```
Response `200 OK`: Returns updated `/api/cache/stats` structure.

### `POST /api/cache/reset`
Request: `{ "capacity": 4 }` (optional)
Response `200 OK`: Returns cleared `/api/cache/stats` structure.

### `POST /api/cache/simulate`
Runs a sequence of resource keys on a selected policy (or compares **FIFO, LRU, and LFU** simultaneously on identical input & capacity).

Request:
```json
{
  "capacity": 3,
  "sequence": ["resource:CN_UNIT1", "resource:AI_UNIT1", "resource:CN_UNIT1", "resource:DBMS_UNIT1"],
  "policies": ["FIFO", "LRU", "LFU"]
}
```

Response `200 OK`:
```json
{
  "capacity": 3,
  "totalRequests": 4,
  "results": {
    "FIFO": {
      "hits": 1,
      "misses": 3,
      "hitRate": 25.0,
      "evictions": 1,
      "executionTimeMs": 0.08,
      "trace": [
        { "step": 1, "key": "resource:CN_UNIT1", "status": "MISS", "evicted": null, "state": ["resource:CN_UNIT1"] }
      ]
    },
    "LRU": { "...": "..." },
    "LFU": { "...": "..." }
  }
}
```

---

## 4. Mandatory Benchmarking

### `GET /api/benchmarks` (or `POST /api/benchmarks/run`)
Request (for `POST`):
```json
{
  "capacity": 5,
  "requestCount": 500
}
```
Response `200 OK`:
```json
{
  "capacity": 5,
  "requestCount": 500,
  "workloads": {
    "recencyBiased": {
      "label": "Recency-Biased Workload",
      "description": "Recently accessed academic notes are revisited in bursts (e.g., exam prep per subject).",
      "metrics": {
        "FIFO": { "hits": 195, "misses": 305, "hitRate": 39.0, "evictions": 300, "executionTimeMs": 1.42 },
        "LRU":  { "hits": 365, "misses": 135, "hitRate": 73.0, "evictions": 130, "executionTimeMs": 1.58 },
        "LFU":  { "hits": 270, "misses": 230, "hitRate": 54.0, "evictions": 225, "executionTimeMs": 1.94 }
      }
    },
    "zipfian": {
      "label": "Skewed / Zipfian Workload",
      "description": "A small subset of popular question papers & core notes accounts for ~80% of requests.",
      "metrics": {
        "FIFO": { "hits": 210, "misses": 290, "hitRate": 42.0, "evictions": 285, "executionTimeMs": 1.38 },
        "LRU":  { "hits": 310, "misses": 190, "hitRate": 62.0, "evictions": 185, "executionTimeMs": 1.51 },
        "LFU":  { "hits": 405, "misses": 95,  "hitRate": 81.0, "evictions": 90,  "executionTimeMs": 1.87 }
      }
    }
  },
  "capacityScaling": [
    { "capacity": 2, "FIFO": 22.0, "LRU": 46.0, "LFU": 52.0 },
    { "capacity": 4, "FIFO": 36.0, "LRU": 65.0, "LFU": 73.0 },
    { "capacity": 6, "FIFO": 48.0, "LRU": 78.0, "LFU": 84.0 },
    { "capacity": 8, "FIFO": 58.0, "LRU": 86.0, "LFU": 90.0 }
  ]
}
```
