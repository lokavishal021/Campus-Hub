"""Idempotent seed data derived directly from ``origin/Front-end`` mockData.js."""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Callable

from app.interfaces import mongo_repository

_DAY_ORDER: dict[str, int] = {
    "Monday": 1,
    "Tuesday": 2,
    "Wednesday": 3,
    "Thursday": 4,
    "Friday": 5,
    "Saturday": 6,
    "Sunday": 7,
}

SEED_RESOURCES: tuple[dict[str, Any], ...] = (
    {
        "seedId": "RES_CN_U1",
        "isSeed": True,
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
        "description": (
            "Detailed lecture notes covering physical topologies, OSI 7-layer "
            "architecture, TCP/IP protocol suite, and packet encapsulation diagrams."
        ),
        "previewHighlights": [
            "Comparison between OSI 7-layer and TCP/IP 4-layer models",
            "Circuit Switching vs. Packet Switching latency breakdown",
            "Protocol Data Units (Frame, Packet, Segment) flow",
        ],
    },
    {
        "seedId": "RES_CN_U2",
        "isSeed": True,
        "cacheKey": "CN_UNIT2",
        "title": "Computer Networks — Unit 2: Data Link & MAC Protocols",
        "subject": "Computer Networks",
        "subjectCode": "CS401",
        "semester": "Sem 4",
        "unit": "Unit 2",
        "type": "Notes",
        "fileType": "PDF",
        "fileSize": "3.1 MB",
        "pages": 41,
        "author": "Prof. K. Sharma",
        "uploadedAt": "2026-10-18",
        "accessCount": 112,
        "tags": ["CRC", "Sliding Window", "CSMA/CD"],
        "accent": "blue",
        "description": (
            "Error detection (CRC, Hamming), flow control (Stop-and-Wait, "
            "Go-Back-N, Selective Repeat), and Ethernet MAC sublayer protocols."
        ),
        "previewHighlights": [
            "CRC polynomial division solved examples",
            "Sliding Window efficiency derivation",
            "ALOHA & CSMA/CA collision avoidance timing",
        ],
    },
    {
        "seedId": "RES_AI_U1",
        "isSeed": True,
        "cacheKey": "AI_UNIT1",
        "title": "Artificial Intelligence — Unit 1: Heuristic Search & A*",
        "subject": "Artificial Intelligence",
        "subjectCode": "CS502",
        "semester": "Sem 5",
        "unit": "Unit 1",
        "type": "Notes",
        "fileType": "PDF",
        "fileSize": "2.8 MB",
        "pages": 29,
        "author": "Dr. R. Nair",
        "uploadedAt": "2026-11-02",
        "accessCount": 176,
        "tags": ["A* Search", "Heuristics", "BFS/DFS"],
        "accent": "violet",
        "description": (
            "Uninformed vs. informed search strategies, admissibility & "
            "consistency of heuristics, A* optimality proof, and minimax "
            "alpha-beta pruning."
        ),
        "previewHighlights": [
            "A* evaluation function f(n) = g(n) + h(n)",
            "8-Puzzle & graph traversal trace tables",
            "Alpha-Beta pruning cutoff conditions",
        ],
    },
    {
        "seedId": "RES_DBMS_U1",
        "isSeed": True,
        "cacheKey": "DBMS_UNIT1",
        "title": "Database Systems — Unit 1: Normalization & B+ Trees",
        "subject": "Database Management Systems",
        "subjectCode": "CS403",
        "semester": "Sem 4",
        "unit": "Unit 1",
        "type": "Notes",
        "fileType": "PDF",
        "fileSize": "1.9 MB",
        "pages": 26,
        "author": "Prof. M. Iyer",
        "uploadedAt": "2026-10-24",
        "accessCount": 134,
        "tags": ["BCNF", "3NF", "Indexing"],
        "accent": "emerald",
        "description": (
            "Functional dependencies, lossless-join decomposition, 1NF through "
            "BCNF normalization steps, and B+ tree index insertion/deletion."
        ),
        "previewHighlights": [
            "Canonical cover computation algorithm",
            "BCNF vs. 3NF dependency preservation trade-off",
            "B+ Tree node splitting step-by-step trace",
        ],
    },
    {
        "seedId": "RES_JAVA_LAB",
        "isSeed": True,
        "cacheKey": "JAVA_LAB",
        "title": "Object-Oriented Programming in Java — Complete Lab Manual",
        "subject": "Java Programming",
        "subjectCode": "CS304",
        "semester": "Sem 3",
        "unit": "All Units",
        "type": "Lab Manual",
        "fileType": "PDF",
        "fileSize": "4.5 MB",
        "pages": 68,
        "author": "Lab Dept — CSE",
        "uploadedAt": "2026-09-29",
        "accessCount": 205,
        "tags": ["Collections", "Multithreading", "JDBC"],
        "accent": "amber",
        "description": (
            "14 verified lab experiments covering inheritance, custom exceptions, "
            "generics, Collections framework, multithreading, and JDBC connectivity."
        ),
        "previewHighlights": [
            "Experiment 1–5: Classes, Inheritance & Interfaces",
            "Experiment 6–10: Thread synchronization & Producer-Consumer",
            "Experiment 11–14: HashMap internals & File I/O",
        ],
    },
    {
        "seedId": "RES_OS_PYQ",
        "isSeed": True,
        "cacheKey": "OS_PYQ25",
        "title": "Operating Systems — Previous Year Question Papers (2022–2025)",
        "subject": "Operating Systems",
        "subjectCode": "CS402",
        "semester": "Sem 4",
        "unit": "All Units",
        "type": "Question Paper",
        "fileType": "PDF",
        "fileSize": "3.7 MB",
        "pages": 52,
        "author": "Exam Cell Archive",
        "uploadedAt": "2026-11-18",
        "accessCount": 264,
        "tags": ["PYQ", "Deadlocks", "Page Replacement"],
        "accent": "rose",
        "description": (
            "Solved university question papers covering CPU scheduling, Banker’s "
            "deadlock avoidance, virtual memory, and page replacement algorithms."
        ),
        "previewHighlights": [
            "FIFO vs. LRU Page Replacement numericals (Belady’s Anomaly)",
            "Banker’s safety sequence past exam solutions",
            "Disk scheduling (SSTF, SCAN, C-SCAN) worked problems",
        ],
    },
    {
        "seedId": "RES_DSA_U3",
        "isSeed": True,
        "cacheKey": "DSA_UNIT3",
        "title": "Data Structures & Algorithms — Trees, Heaps & Hashing",
        "subject": "Data Structures",
        "subjectCode": "CS301",
        "semester": "Sem 3",
        "unit": "Unit 3",
        "type": "Notes",
        "fileType": "PDF",
        "fileSize": "2.2 MB",
        "pages": 38,
        "author": "Dr. A. Verma",
        "uploadedAt": "2026-10-08",
        "accessCount": 189,
        "tags": ["AVL Tree", "HashMap", "Doubly Linked List"],
        "accent": "cyan",
        "description": (
            "AVL rotations, binary heaps, open addressing vs. chaining in "
            "HashMaps, and O(1) Doubly Linked List node manipulation."
        ),
        "previewHighlights": [
            "O(1) HashMap + Doubly Linked List pattern for LRU Cache",
            "AVL LL, RR, LR, RL rotation balancing cases",
            "Load factor & rehashing amortized complexity",
        ],
    },
    {
        "seedId": "RES_DAA_ASG",
        "isSeed": True,
        "cacheKey": "DAA_ASG2",
        "title": "Algorithm Design — Assignment 2: Greedy & Dynamic Programming",
        "subject": "Algorithm Design",
        "subjectCode": "CS501",
        "semester": "Sem 5",
        "unit": "Unit 2",
        "type": "Assignment",
        "fileType": "PDF",
        "fileSize": "1.1 MB",
        "pages": 12,
        "author": "Prof. S. Kulkarni",
        "uploadedAt": "2026-11-28",
        "accessCount": 94,
        "tags": ["DP", "Complexity", "Practice"],
        "accent": "indigo",
        "description": (
            "Problem set covering amortized analysis, knapsack variants, optimal "
            "substructure proofs, and recurrence relations."
        ),
        "previewHighlights": [
            "Master Theorem edge cases & recursion trees",
            "Amortized potential method analysis",
            "Submission rubric and test case constraints",
        ],
    },
    {
        "seedId": "RES_DBMS_PYQ",
        "isSeed": True,
        "cacheKey": "DBMS_PYQ25",
        "title": "Database Systems — Mid-Sem & End-Sem Solved Papers",
        "subject": "Database Management Systems",
        "subjectCode": "CS403",
        "semester": "Sem 4",
        "unit": "All Units",
        "type": "Question Paper",
        "fileType": "PDF",
        "fileSize": "2.9 MB",
        "pages": 44,
        "author": "Exam Cell Archive",
        "uploadedAt": "2026-11-22",
        "accessCount": 158,
        "tags": ["SQL", "Transactions", "2PL"],
        "accent": "emerald",
        "description": (
            "Annotated solutions for SQL joins, conflict serializability "
            "precedence graphs, and two-phase locking."
        ),
        "previewHighlights": [
            "Conflict vs. View Serializability solved questions",
            "ACID properties & Write-Ahead Logging recovery",
            "Complex nested SQL & Relational Algebra queries",
        ],
    },
)


def _build_seed_subjects() -> tuple[dict[str, Any], ...]:
    """Derive unique subjects directly from ``SEED_RESOURCES``."""
    subjects: list[dict[str, Any]] = []
    seen_codes: set[str] = set()
    for resource in SEED_RESOURCES:
        code = resource["subjectCode"]
        if code in seen_codes:
            continue
        seen_codes.add(code)
        subjects.append(
            {
                "seedId": f"SUB_{code}",
                "isSeed": True,
                "name": resource["subject"],
                "code": code,
                "semester": resource["semester"],
            }
        )
    return tuple(subjects)


SEED_SUBJECTS: tuple[dict[str, Any], ...] = _build_seed_subjects()

SEED_TIMETABLE: tuple[dict[str, Any], ...] = (
    {
        "seedId": "TT_1",
        "isSeed": True,
        "day": "Monday",
        "day_order": _DAY_ORDER["Monday"],
        "time": "09:00 AM - 09:55 AM",
        "subjectCode": "CS401",
        "subject": "Computer Networks",
        "room": "Block C · 304",
        "faculty": "Prof. K. Sharma",
        "type": "Lecture",
    },
    {
        "seedId": "TT_2",
        "isSeed": True,
        "day": "Monday",
        "day_order": _DAY_ORDER["Monday"],
        "time": "10:00 AM - 10:55 AM",
        "subjectCode": "CS403",
        "subject": "Database Management Systems",
        "room": "Block C · 304",
        "faculty": "Prof. M. Iyer",
        "type": "Lecture",
    },
    {
        "seedId": "TT_3",
        "isSeed": True,
        "day": "Monday",
        "day_order": _DAY_ORDER["Monday"],
        "time": "11:15 AM - 01:00 PM",
        "subjectCode": "CS304",
        "subject": "Java Programming Lab",
        "room": "Programming Lab 2",
        "faculty": "Dr. R. Nair",
        "type": "Lab",
    },
    {
        "seedId": "TT_4",
        "isSeed": True,
        "day": "Tuesday",
        "day_order": _DAY_ORDER["Tuesday"],
        "time": "09:00 AM - 09:55 AM",
        "subjectCode": "CS502",
        "subject": "Artificial Intelligence",
        "room": "Block B · 201",
        "faculty": "Dr. R. Nair",
        "type": "Lecture",
    },
    {
        "seedId": "TT_5",
        "isSeed": True,
        "day": "Tuesday",
        "day_order": _DAY_ORDER["Tuesday"],
        "time": "10:00 AM - 10:55 AM",
        "subjectCode": "CS402",
        "subject": "Operating Systems",
        "room": "Block B · 201",
        "faculty": "Prof. S. Kulkarni",
        "type": "Lecture",
    },
    {
        "seedId": "TT_6",
        "isSeed": True,
        "day": "Wednesday",
        "day_order": _DAY_ORDER["Wednesday"],
        "time": "09:00 AM - 09:55 AM",
        "subjectCode": "CS301",
        "subject": "Data Structures & Algorithms",
        "room": "Block A · 108",
        "faculty": "Dr. A. Verma",
        "type": "Lecture",
    },
    {
        "seedId": "TT_7",
        "isSeed": True,
        "day": "Wednesday",
        "day_order": _DAY_ORDER["Wednesday"],
        "time": "02:00 PM - 03:50 PM",
        "subjectCode": "CS403",
        "subject": "DBMS Query & Indexing Lab",
        "room": "Database Lab 1",
        "faculty": "Prof. M. Iyer",
        "type": "Lab",
    },
    {
        "seedId": "TT_8",
        "isSeed": True,
        "day": "Thursday",
        "day_order": _DAY_ORDER["Thursday"],
        "time": "10:00 AM - 10:55 AM",
        "subjectCode": "CS501",
        "subject": "Algorithm Design",
        "room": "Block C · 302",
        "faculty": "Prof. S. Kulkarni",
        "type": "Lecture",
    },
    {
        "seedId": "TT_9",
        "isSeed": True,
        "day": "Friday",
        "day_order": _DAY_ORDER["Friday"],
        "time": "09:00 AM - 09:55 AM",
        "subjectCode": "CS401",
        "subject": "Computer Networks",
        "room": "Block C · 304",
        "faculty": "Prof. K. Sharma",
        "type": "Tutorial",
    },
)

SEED_NOTICES: tuple[dict[str, Any], ...] = (
    {
        "seedId": "ANN_1",
        "isSeed": True,
        "title": "End-Semester Exam Question Bank Uploaded",
        "category": "Exams",
        "date": "2026-12-12",
        "priority": "high",
        "summary": (
            "OS and DBMS previous year solved papers (2022–2025) are now "
            "available in the Academic Resource Library."
        ),
        "author": "Examination Cell",
    },
    {
        "seedId": "ANN_2",
        "isSeed": True,
        "title": "Y24 Phase 2 Project Expo — CachePolicyAnalyzer Demo",
        "category": "Academic",
        "date": "2026-12-11",
        "priority": "high",
        "summary": (
            "Teams must demonstrate real-time FIFO, LRU, and LFU cache "
            "comparisons along with Recency vs. Zipfian benchmarks."
        ),
        "author": "Department of CSE",
    },
    {
        "seedId": "ANN_3",
        "isSeed": True,
        "title": "Java Lab Internal Assessment Schedule",
        "category": "Lab",
        "date": "2026-12-08",
        "priority": "medium",
        "summary": (
            "Experiments 1–10 from the Java Lab Manual will be evaluated next "
            "Monday in Programming Lab 2."
        ),
        "author": "Lab Coordinator",
    },
    {
        "seedId": "ANN_4",
        "isSeed": True,
        "title": "Updated Computer Networks Unit 2 Slides",
        "category": "Resources",
        "date": "2026-12-05",
        "priority": "low",
        "summary": (
            "Added extra CRC & Sliding Window worked examples to CN_UNIT2 PDF."
        ),
        "author": "Prof. K. Sharma",
    },
)


def _seed_collection(
    *,
    seed_items: tuple[dict[str, Any], ...],
    existing_items: list[dict[str, Any]],
    key_fn: Callable[[dict[str, Any]], Any],
    add_fn: Callable[[dict[str, Any]], str],
    dry_run: bool,
) -> dict[str, int]:
    """Insert missing seed items without modifying or deleting existing records."""
    existing_seed_ids = {
        doc["seedId"] for doc in existing_items if doc.get("seedId")
    }
    existing_keys = {key_fn(doc) for doc in existing_items}

    inserted = 0
    skipped = 0
    for item in seed_items:
        seed_id = item.get("seedId")
        natural_key = key_fn(item)
        if (seed_id and seed_id in existing_seed_ids) or natural_key in existing_keys:
            skipped += 1
            continue

        if not dry_run:
            add_fn(deepcopy(item))
        if seed_id:
            existing_seed_ids.add(seed_id)
        existing_keys.add(natural_key)
        inserted += 1

    return {
        "total_seed": len(seed_items),
        "inserted": inserted,
        "skipped": skipped,
    }


def get_seed_summary() -> dict[str, int]:
    """Return the exact counts of seed records per collection."""
    return {
        "resources": len(SEED_RESOURCES),
        "subjects": len(SEED_SUBJECTS),
        "timetable": len(SEED_TIMETABLE),
        "announcements": len(SEED_NOTICES),
        "total": (
            len(SEED_RESOURCES)
            + len(SEED_SUBJECTS)
            + len(SEED_TIMETABLE)
            + len(SEED_NOTICES)
        ),
    }


def seed_database(
    repo: Any = mongo_repository,
    *,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Idempotently seed resources, subjects, notices, and timetable entries."""
    resources_result = _seed_collection(
        seed_items=SEED_RESOURCES,
        existing_items=repo.get_all_resources(),
        key_fn=lambda doc: doc.get("cacheKey") or doc.get("title"),
        add_fn=repo.add_resource,
        dry_run=dry_run,
    )
    subjects_result = _seed_collection(
        seed_items=SEED_SUBJECTS,
        existing_items=repo.get_subjects(),
        key_fn=lambda doc: (doc.get("code"), doc.get("name")),
        add_fn=repo.add_subject,
        dry_run=dry_run,
    )
    notices_result = _seed_collection(
        seed_items=SEED_NOTICES,
        existing_items=repo.get_notices(),
        key_fn=lambda doc: (doc.get("title"), doc.get("date")),
        add_fn=repo.add_notice,
        dry_run=dry_run,
    )
    timetable_result = _seed_collection(
        seed_items=SEED_TIMETABLE,
        existing_items=repo.get_timetable(),
        key_fn=lambda doc: (
            doc.get("day"),
            doc.get("time"),
            doc.get("subjectCode"),
        ),
        add_fn=repo.add_timetable,
        dry_run=dry_run,
    )

    return {
        "dry_run": dry_run,
        "resources": resources_result,
        "subjects": subjects_result,
        "notices": notices_result,
        "timetable": timetable_result,
    }
