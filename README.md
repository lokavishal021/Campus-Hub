# Smart Campus Hub — Backend

A Python FastAPI backend for Smart Campus Hub, an academic resource management application with intelligent cache management using FIFO, LRU and LFU replacement algorithms.

## Overview

The Smart Campus Hub backend provides REST APIs for managing academic resources, handling file uploads, maintaining cache policies, simulating cache operations and benchmarking cache performance.

It uses FastAPI for API development and MongoDB Atlas for persistent data storage.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Backend programming language |
| FastAPI | REST API framework |
| MongoDB Atlas | Database |
| PyMongo | MongoDB connectivity |
| Uvicorn | ASGI server |
| Unittest | Backend testing |

## Core Features

### 1. Academic Resource Management

- Upload academic resources.
- Retrieve resource information.
- Update resource details.
- Delete resources.
- Download uploaded files.
- Organize resources by semester, subject and unit.
- Support multiple academic file formats.

### 2. Multi-Format File Upload

Supported extensions:

- **Documents:** PDF, DOC, DOCX
- **Presentations:** PPT, PPTX
- **Spreadsheets:** XLS, XLSX
- **Images:** JPG, JPEG, PNG, WEBP
- **Text and Data:** TXT, CSV

Maximum upload size: 25 MB.

The backend validates file extensions, MIME types and file signatures before accepting uploads.

### 3. Intelligent Cache Management

Three cache replacement algorithms are implemented:

**FIFO — First In, First Out**
- Evicts the resource that entered the cache first.

**LRU — Least Recently Used**
- Evicts the resource that has not been accessed for the longest time.

**LFU — Least Frequently Used**
- Evicts the resource with the lowest access frequency.

### 4. Cache Simulation

- Execute resource access sequences.
- Track cache hits and misses.
- Monitor evictions.
- Calculate hit and miss ratios.
- Compare different cache replacement policies.

### 5. Benchmarking

- Execute cache benchmarks through the backend.
- Compare FIFO, LRU and LFU.
- Evaluate cache performance using workload sequences.
- Retrieve benchmark results through APIs.

## Project Structure

```text
backend/
├── app/
│   ├── api/
│   │   └── routes/
│   │       ├── resources.py
│   │       └── ...
│   ├── schemas/
│   │   └── resource.py
│   ├── services/
│   │   ├── file_storage.py
│   │   └── resource_service.py
│   ├── ...
│   └── main.py
├── tests/
├── uploads/
├── .env.example
├── requirements.txt
└── ...
```

## Installation and Setup

### Prerequisites

- Python 3.10 or later (use a version compatible with the project's dependencies).
- MongoDB Atlas account or compatible MongoDB deployment.
- Git.

### 1. Clone the repository

```bash
git clone https://github.com/lokavishal021/Campus-Hub.git
cd Campus-Hub
git switch Backend
```

### 2. Create a virtual environment

Windows:

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file inside the backend directory.

Configure the MongoDB connection using the variable names expected by the project's settings and `.env.example`.

Never commit your actual MongoDB connection string or database credentials.

### 5. Start the backend

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Backend URL:

`http://127.0.0.1:8000`

## API Documentation

FastAPI automatically generates interactive API documentation.

- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`
- OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/health` | Backend health check |
| GET | `/api/resources` | Retrieve resources |
| POST | `/api/resources` | Upload a resource |
| GET | `/api/resources/{resource_id}` | Retrieve one resource |
| PUT | `/api/resources/{resource_id}` | Update a resource |
| PATCH | `/api/resources/{resource_id}` | Partially update a resource |
| DELETE | `/api/resources/{resource_id}` | Delete a resource |
| GET | `/api/timetable` | Retrieve timetable |
| GET | `/api/announcements` | Retrieve announcements |
| GET | `/api/cache/stats` | Retrieve cache statistics |
| POST | `/api/cache/policy` | Configure cache policy |
| POST | `/api/cache/reset` | Reset cache |
| POST | `/api/cache/simulate` | Run cache simulation |
| POST | `/api/benchmarks/run` | Execute benchmarks |
| GET | `/api/benchmarks` | Retrieve benchmark results |

Uploaded files are served through the `/uploads/` static file path.

## Running Tests

From the backend directory:

```bash
python -m unittest discover -s tests -v
```

The integrated backend has previously passed 87 tests.

## Cache Performance Metrics

The backend tracks cache performance through metrics such as:

- Cache hits
- Cache misses
- Evictions
- Hit ratio
- Miss ratio
- Execution performance

## Environment and Security

- Store credentials in environment variables.
- Keep `.env` out of version control.
- Validate uploaded files before saving.
- Avoid exposing database credentials in API responses or logs.
- Do not upload sensitive documents to public repositories.

## Git Branch

Backend development branch:

`Backend`

Main repository:

https://github.com/lokavishal021/Campus-Hub

## License

This project was developed as an academic project. No separate open-source license is specified yet.
