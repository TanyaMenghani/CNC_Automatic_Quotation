# AI CNC Intelligence Platform

Automated feasibility analysis, process planning, and quotation for CNC machine shops.

Upload a STEP file → get back a feasibility verdict, feature breakdown, and machine recommendation in seconds.

---

## What's Built (Phase 1 MVP)

| Capability | Status |
|---|---|
| Upload STEP file via API | ✅ |
| Parse geometry (bounding box, volume, face/edge/vertex counts) | ✅ |
| Feature recognition (holes, pockets, slots, threads, undercuts) | ✅ |
| Machine capability matching (3-axis mill, 5-axis mill, lathe) | ✅ |
| Feasibility verdict: Feasible / Conditional / Not Feasible | ✅ |
| Rule-based reasons for verdict | ✅ |
| REST API with auto-generated Swagger docs | ✅ |
| Database persistence (PostgreSQL) | ✅ |
| Background processing (non-blocking upload) | ✅ |

**Not yet in Phase 1 (coming in Phase 2):**
Drawing/PDF parsing, process planning, cost estimation, LLM agents.

---

## Project Structure

```
ai-cnc-platform/
├── app/
│   ├── main.py                          # FastAPI app entry point
│   ├── core/
│   │   ├── config.py                    # Settings (reads from .env)
│   │   └── exceptions.py               # Custom error types
│   ├── database/
│   │   ├── postgres.py                  # DB connection & session
│   │   ├── models/rfq.py               # RFQ table definition
│   │   └── repositories/rfq_repository.py  # DB operations
│   ├── ingestion/
│   │   └── file_manager.py             # File upload & validation
│   ├── cad_engine/
│   │   ├── parsers/step_parser.py      # Reads .step files → geometry
│   │   └── feature_recognition/
│   │       └── recognizer.py           # Detects holes, pockets, etc.
│   ├── manufacturing_knowledge/
│   │   └── machines/
│   │       └── machine_capability_engine.py  # Feasibility rules
│   └── api/routes/
│       ├── upload.py                   # POST /api/upload
│       └── rfq.py                      # GET /api/rfq/{id}
├── configs/
│   └── company_profiles/
│       └── default_company/
│           └── machines.json           # ← Edit this to add your machines
├── data/uploads/                       # Uploaded files (auto-created)
├── tests/                              # Pytest test suite
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── .env.example
```

---

## Quickstart (Local, without Docker)

### Prerequisites
- Python 3.11+
- PostgreSQL running locally

### 1. Clone and set up

```bash
# Clone the repo
git clone <your-repo-url>
cd ai-cnc-platform

# Create a virtual environment
python -m venv venv
source venv/bin/activate        # Mac/Linux
# venv\Scripts\activate         # Windows

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
# Edit .env and set DATABASE_URL to your local Postgres
```

### 3. Run the API

```bash
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs — you'll see the interactive API explorer.

---

## Quickstart (Docker — recommended)

```bash
# Start PostgreSQL + API together
docker-compose up --build

# API is at http://localhost:8000/docs
```

---

## Using the API

### Upload a STEP file

```bash
curl -X POST http://localhost:8000/api/upload \
  -F "step_file=@/path/to/your/part.step" \
  -F "material=aluminum" \
  -F "quantity=10" \
  -F "tightest_tolerance_mm=0.05"
```

Response:
```json
{
  "rfq_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "queued",
  "message": "Upload successful. Analysis running in background.",
  "poll_url": "/api/rfq/550e8400-e29b-41d4-a716-446655440000"
}
```

### Get results

```bash
curl http://localhost:8000/api/rfq/550e8400-e29b-41d4-a716-446655440000
```

Response (when complete):
```json
{
  "id": "550e8400-...",
  "status": "complete",
  "feasibility_verdict": "feasible",
  "recommended_machine": "3-Axis CNC Mill",
  "feasibility_reasons": [
    "Part can be produced on: 3-Axis CNC Mill, 5-Axis CNC Mill",
    "Part fits in work envelope (100.0×80.0×40.0 mm)",
    "Material 'aluminum' is supported"
  ],
  "geometry_data": {
    "bounding_box": { "x_min": 0, "x_max": 100, ... },
    "face_count": 12,
    "estimated_volume_mm3": 192000
  },
  "features_data": {
    "holes": [{ "feature_type": "hole", "count": 4 }],
    "complexity_score": 3
  }
}
```

---

## Configuring Your Machines

Edit `configs/company_profiles/default_company/machines.json` to add your actual machines.

Each machine has:
- `envelope_x/y/z_mm` — work volume
- `tightest_tolerance_mm` — e.g. `0.025` for ±0.025 mm
- `surface_finish_ra_min` — minimum Ra achievable
- `materials_supported` — list of material keys
- `can_do_undercuts` — true for 5-axis, false for 3-axis
- `hourly_rate_usd` — used in Phase 2 cost estimation

---

## Running Tests

```bash
pytest tests/ -v
```

Expected: 13 passed.

---

## Roadmap

| Phase | Goal | Key Components |
|---|---|---|
| **Phase 1 (now)** | STEP → Feasibility verdict | Parser, feature recognition, capability rules |
| **Phase 2** | + Drawing parsing + Process plan + Rule-based cost estimate | OCR, GD&T parser, LLM process planning agent, costing engine |
| **Phase 3** | + XGBoost cycle time prediction + RAG | Historical job data, ML models, vector DB |

---

## Key Design Decisions

**Why separate rules / ML / LLM?**
LLMs hallucinate machine specs and tolerance numbers. All LLM outputs in Phase 2+ are validated against the rule engine before reaching the user. See `app/llm_agents/guardrails/`.

**Why background tasks?**
STEP parsing can take 5–30 seconds for complex parts. The upload endpoint returns immediately with an RFQ ID; the frontend polls for results.

**Why company profiles in JSON?**
Each shop has different machines. The system is multi-tenant: every record has a `company_id`. Adding a new shop = adding a new JSON file.
