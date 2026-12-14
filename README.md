# Smart Campus Hub

### A Centralized Academic Resource Management Platform with Intelligent Cache Optimization

Smart Campus Hub is a full-stack academic resource management application designed to simplify the way students access, organize and manage learning materials.

The platform combines academic resource management with intelligent caching techniques to improve resource retrieval and evaluate the performance of different cache replacement algorithms.

Built using React, Python FastAPI and MongoDB, the application provides a centralized platform for managing academic resources while demonstrating practical implementations of FIFO, LRU and LFU cache replacement algorithms.

---

## Project Overview

Students frequently access academic materials such as lecture notes, presentations, documents and reference files.

Managing these resources across different locations can be inconvenient.

Smart Campus Hub addresses this problem by providing a centralized academic resource library with features for uploading, viewing, downloading, updating and deleting resources.

The application also includes a cache intelligence module that implements and compares three commonly used cache replacement policies:

- First In, First Out (FIFO)
- Least Recently Used (LRU)
- Least Frequently Used (LFU)

The platform provides simulations, performance metrics and benchmarking to help understand how these policies behave under different workloads.

---

## Key Features

### 1. Academic Resource Library

- Centralized academic resource management.
- Upload academic materials.
- View and download resources.
- Edit resource information.
- Delete resources.
- Filter resources by semester, subject and unit.
- Support multiple document and media formats.

### 2. Multi-Format File Support

The application supports 13 file extensions.

| Category | Supported Formats |
|---|---|
| Documents | PDF, DOC, DOCX |
| Presentations | PPT, PPTX |
| Spreadsheets | XLS, XLSX |
| Images | JPG, JPEG, PNG, WEBP |
| Text and Data | TXT, CSV |

Maximum file size: 25 MB.

### 3. Resource Preview and Download

- PDF preview inside the application.
- Image preview.
- Text and CSV content display.
- Download support for uploaded resources.
- External opening or downloading for formats not rendered directly by the viewer.

### 4. Intelligent Cache Management

The platform implements three cache replacement algorithms.

**FIFO — First In, First Out**

Removes the resource that has been stored in the cache for the longest time.

**LRU — Least Recently Used**

Removes the resource that has not been accessed for the longest time.

**LFU — Least Frequently Used**

Removes the resource with the lowest access frequency.

### 5. Cache Policy Comparison

- Compare FIFO, LRU and LFU.
- Execute identical resource access sequences.
- Configure cache capacity.
- Identify differences in resource eviction.
- Analyze cache hits and misses.

### 6. Cache Simulation

- Execute predefined workload sequences.
- Enter custom resource access sequences.
- Track cache hits and misses.
- Observe cache evictions.
- Analyze cache performance.

### 7. Benchmark Results

- Run benchmarks through the Python backend.
- Compare cache replacement policies.
- Evaluate cache performance using different workloads.
- View performance metrics and visual comparisons.

### 8. Timetable and Announcements

The application also provides academic timetable and announcement sections for campus-related information.

---

## Technology Stack

### Frontend

| Technology | Purpose |
|---|---|
| React | User interface |
| Vite | Frontend development and build tool |
| JavaScript | Application logic |
| CSS | Styling |
| Recharts | Data visualization |
| Framer Motion | UI animations |
| Lucide React | Icons |

### Backend

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| FastAPI | REST API development |
| Uvicorn | ASGI server |
| PyMongo | MongoDB integration |
| Python Unittest | Backend testing |

### Database

**MongoDB Atlas**

Used for persistent storage of academic resource metadata and other supported application data.

### Core Computer Science Concepts

- FIFO cache replacement.
- LRU cache replacement.
- LFU cache replacement.
- Cache hits and misses.
- Cache eviction.
- Performance benchmarking.
- Workload simulation.

---

## System Architecture

```text
             STUDENT
                |
                v
       REACT FRONTEND
         VITE SERVER
                |
                | REST API
                v
       PYTHON FASTAPI
          BACKEND
                |
        +-------+--------+
        |                |
        v                v
  CACHE ENGINE       RESOURCE
 FIFO / LRU / LFU    MANAGEMENT
        |                |
        v                v
  SIMULATION        FILE STORAGE
  BENCHMARKS             |
        |                |
        +-------+--------+
                |
                v
           MONGODB
            ATLAS
```

---

## Project Structure

```text
Campus-Hub/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   └── routes/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── ...
│   │   └── main.py
│   │
│   ├── tests/
│   ├── uploads/
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── utils/
│   │   └── App.jsx
│   │
│   ├── public/
│   ├── package.json
│   └── index.html
│
└── README.md
```

---

## Getting Started

### Prerequisites

Install the following before running the project:

- Git
- Python 3.10 or later, compatible with project dependencies
- Node.js and npm
- MongoDB Atlas account

### 1. Clone the Repository

```bash
git clone https://github.com/lokavishal021/Campus-Hub.git
cd Campus-Hub
git switch main
```

### 2. Backend Setup

Open a terminal:

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Configure MongoDB:

Create a `.env` file inside the `backend` directory and configure the MongoDB connection using the variable names documented in `.env.example`.

Do not commit database credentials.

Start the backend:

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Backend runs at:

`http://127.0.0.1:8000`

### 3. Frontend Setup

Open another terminal:

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at:

`http://localhost:5173`

The frontend communicates with the FastAPI backend through its configured API base URL.

---

## API Documentation

FastAPI provides interactive API documentation.

| Documentation | URL |
|---|---|
| Swagger UI | http://127.0.0.1:8000/docs |
| ReDoc | http://127.0.0.1:8000/redoc |
| Health Check | http://127.0.0.1:8000/api/v1/health |

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/health` | Check backend health |
| GET | `/api/resources` | List academic resources |
| POST | `/api/resources` | Upload resource |
| GET | `/api/resources/{resource_id}` | Retrieve resource |
| PUT | `/api/resources/{resource_id}` | Update resource |
| PATCH | `/api/resources/{resource_id}` | Partially update resource |
| DELETE | `/api/resources/{resource_id}` | Delete resource |
| GET | `/api/timetable` | Retrieve timetable |
| GET | `/api/announcements` | Retrieve announcements |
| GET | `/api/cache/stats` | Cache statistics |
| POST | `/api/cache/policy` | Configure cache policy |
| POST | `/api/cache/reset` | Reset cache |
| POST | `/api/cache/simulate` | Run cache simulation |
| POST | `/api/benchmarks/run` | Run benchmarks |
| GET | `/api/benchmarks` | Retrieve benchmark results |

---

## Testing

### Backend Tests

Navigate to the backend directory:

```bash
cd backend
python -m unittest discover -s tests -v
```

The integrated backend has previously passed:

- 87 automated tests.
- 0 failures.
- 0 errors.

### Frontend Production Build

Navigate to the frontend directory:

```bash
cd frontend
npm install
npm run build
```

The frontend production build has previously completed successfully.

---

## Cache Algorithms — Example

Consider a cache with a capacity of two resources.

Access sequence:

```text
A → B → A → C
```

The replacement policies can behave differently.

| Algorithm | Resource Evicted |
|---|---|
| FIFO | A |
| LRU | B |

This example demonstrates how resource access history affects cache replacement decisions.

The application allows users to experiment with different sequences and compare policy behaviour.

---

## Database

MongoDB Atlas is used to persist application data.

The backend manages resource metadata and file references while uploaded files are stored through the backend file-storage implementation.

Database credentials are configured using environment variables.

---

## Git Branches

The repository contains separate development branches:

| Branch | Purpose |
|---|---|
| `main` | Integrated full-stack application |
| `Backend` | Backend development |
| `Front-end` | Original frontend development |

The latest integrated application is available on the `main` branch.

---

## Future Enhancements

Potential future improvements include:

- Student authentication and role-based access.
- Advanced search and filtering.
- Improved document preview support.
- Personalized resource recommendations.
- Advanced cache performance analytics.
- Cloud deployment.
- More detailed academic administration features.

---

## Contributors

Developed as an academic full-stack project by the Campus Hub team.

## Repository

GitHub: https://github.com/lokavishal021/Campus-Hub

## License

This project is developed for academic purposes. No separate open-source license is specified yet.
