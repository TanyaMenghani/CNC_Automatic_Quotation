"""
RFQ Route
=========
GET  /api/rfq/{rfq_id}   — fetch a single RFQ with its analysis results
GET  /api/rfq/           — list all RFQs for the company
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.database.postgres import get_db
from app.database.repositories.rfq_repository import RFQRepository

router = APIRouter()


def _rfq_to_dict(rfq) -> dict:
    """Convert an RFQ ORM object to a JSON-serialisable dict."""
    return {
        "id": str(rfq.id),
        "status": rfq.status.value if rfq.status else None,
        "material": rfq.material,
        "quantity": rfq.quantity,
        "surface_finish": rfq.surface_finish,
        "delivery_days": rfq.delivery_days,
        "notes": rfq.notes,
        "step_file_path": rfq.step_file_path,
        "feasibility_verdict": rfq.feasibility_verdict.value if rfq.feasibility_verdict else None,
        "feasibility_reasons": rfq.feasibility_reasons,
        "recommended_machine": rfq.recommended_machine,
        "geometry_data": rfq.geometry_data,
        "features_data": rfq.features_data,
        "error_message": rfq.error_message,
        "created_at": rfq.created_at.isoformat() if rfq.created_at else None,
        "updated_at": rfq.updated_at.isoformat() if rfq.updated_at else None,
    }


@router.get("/rfq/{rfq_id}", summary="Get RFQ analysis results")
def get_rfq(rfq_id: str, db: Session = Depends(get_db)):
    repo = RFQRepository(db)
    rfq = repo.get_by_id(rfq_id)
    if not rfq:
        raise HTTPException(status_code=404, detail=f"RFQ {rfq_id} not found")
    return _rfq_to_dict(rfq)


@router.get("/rfq", summary="List all RFQs")
def list_rfqs(db: Session = Depends(get_db)):
    repo = RFQRepository(db)
    rfqs = repo.list_all(company_id="default_company")
    return [_rfq_to_dict(r) for r in rfqs]
