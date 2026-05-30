"""
Upload Route
============
POST /api/upload

Accepts:
  - step_file  (multipart, required)
  - drawing    (multipart, optional in Phase 1)
  - material   (form field)
  - quantity   (form field)
  - surface_finish (form field, optional)
  - delivery_days  (form field, optional)
  - notes          (form field, optional)

Returns: the created RFQ record with its ID.
         The frontend uses the ID to poll /api/rfq/{id} for results.
"""

from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from typing import Optional
import uuid

from app.database.postgres import get_db
from app.database.repositories.rfq_repository import RFQRepository
from app.database.models.rfq import RFQStatus
from app.ingestion.file_manager import FileManager
from app.core.exceptions import FileValidationError

router = APIRouter()
file_manager = FileManager()


def _run_analysis(rfq_id: str, step_path: str, material: str,
                  tightest_tolerance_mm: Optional[float], db: Session):
    """
    Background task: parse the STEP file and run feasibility analysis.
    Runs after the HTTP response has already been sent to the user.
    """
    from app.cad_engine.parsers.step_parser import STEPParser
    from app.cad_engine.feature_recognition.recognizer import FeatureRecognizer
    from app.manufacturing_knowledge.machines.machine_capability_engine import MachineCapabilityEngine
    from app.database.models.rfq import FeasibilityVerdict

    repo = RFQRepository(db)
    repo.update_status(rfq_id, RFQStatus.PROCESSING)

    try:
        # Step 1: Parse geometry
        parser = STEPParser()
        geometry = parser.parse(step_path)

        # Step 2: Recognize features
        recognizer = FeatureRecognizer()
        features = recognizer.recognize(step_path)

        # Save parsed data
        repo.update_geometry(rfq_id, geometry.to_dict(), features.to_dict())

        # Step 3: Check machine capability
        engine = MachineCapabilityEngine(company_id="default_company")
        result = engine.check(
            geometry=geometry,
            features=features,
            material=material,
            tightest_tolerance_mm=tightest_tolerance_mm,
        )

        # Map string verdict to enum
        verdict_map = {
            "feasible": FeasibilityVerdict.FEASIBLE,
            "conditional": FeasibilityVerdict.CONDITIONAL,
            "not_feasible": FeasibilityVerdict.NOT_FEASIBLE,
        }
        verdict_enum = verdict_map.get(result.verdict, FeasibilityVerdict.CONDITIONAL)

        repo.update_feasibility(
            rfq_id,
            verdict_enum,
            result.reasons,
            result.recommended_machine,
        )

    except Exception as e:
        repo.update_status(rfq_id, RFQStatus.FAILED, error_message=str(e))


@router.post("/upload", summary="Upload a STEP file and start analysis")
async def upload_rfq(
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    step_file: UploadFile = File(..., description="STEP file (.step or .stp)"),
    drawing: Optional[UploadFile] = File(None, description="2D drawing PDF (optional in Phase 1)"),
    material: str = Form(..., description="Material, e.g. 'aluminum', 'mild_steel'"),
    quantity: int = Form(1, description="Number of parts"),
    surface_finish: Optional[str] = Form(None, description="e.g. 'Ra 1.6'"),
    delivery_days: Optional[int] = Form(None),
    tightest_tolerance_mm: Optional[float] = Form(None, description="e.g. 0.05 for ±0.05 mm"),
    notes: Optional[str] = Form(None),
):
    # 1. Create the RFQ record immediately
    repo = RFQRepository(db)
    rfq = repo.create(
        company_id="default_company",
        material=material,
        quantity=quantity,
        surface_finish=surface_finish,
        delivery_days=delivery_days,
        notes=notes,
    )
    rfq_id = str(rfq.id)

    # 2. Save the STEP file
    try:
        step_path = await file_manager.save_step_file(step_file, rfq_id)
    except FileValidationError as e:
        repo.update_status(rfq_id, RFQStatus.FAILED, str(e))
        raise HTTPException(status_code=400, detail=str(e))

    # 3. Optionally save drawing
    drawing_path = None
    if drawing and drawing.filename:
        try:
            drawing_path = await file_manager.save_drawing_file(drawing, rfq_id)
        except FileValidationError as e:
            # Drawing is optional — don't fail, just warn
            pass

    repo.update_file_paths(rfq_id, step_path=step_path, drawing_path=drawing_path)

    # 4. Queue analysis as a background task (non-blocking)
    background_tasks.add_task(
        _run_analysis, rfq_id, step_path, material, tightest_tolerance_mm, db
    )

    return {
        "rfq_id": rfq_id,
        "status": "queued",
        "message": "Upload successful. Analysis running in background.",
        "poll_url": f"/api/rfq/{rfq_id}",
    }
