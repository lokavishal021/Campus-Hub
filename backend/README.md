# Smart Campus Hub — FastAPI Backend

Modular FastAPI backend for **Smart Campus Hub**, built to demonstrate and benchmark **FIFO**, **LRU**, and **LFU** cache replacement algorithms on student resource metadata and file references.

## Current Status (Stage 1)
- Core FastAPI application setup (`app/main.py`)
- Environment-based configuration with configurable CORS origins (`app/core/config.py`)
- Health-check endpoint (`GET /api/v1/health`)
- Approved modular folder structure prepared for upcoming stages

## Installation

From inside `E:\Campus-Hub\backend`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

*(Or, if `fastapi` and `uvicorn` are already installed in your Python environment, you can run directly.)*

## Configuration

Copy `.env.example` to `.env` if you want to customize settings such as `CORS_ORIGINS`:

```powershell
Copy-Item .env.example .env
```

Default CORS origins allow React dev servers at `http://localhost:3000` and `http://localhost:5173`.

## Running the Server

From inside `E:\Campus-Hub\backend`:

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

## Testing the Health Endpoint

In a browser or another terminal:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

Interactive Swagger docs are also available at:
- `http://127.0.0.1:8000/docs`
