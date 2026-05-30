from sqlalchemy.orm import Session
from sqlalchemy import desc
from typing import Optional, List
import uuid

from app.database.models.rfq import RFQ, RFQStatus, FeasibilityVerdict


class RFQRepository:
    """
    Handles all database operations for RFQ records.
    The rest of the app talks to this class, not directly to the DB.
    """

    def __init__(self, db: Session):
        self.db = db

    def create(self, company_id: str, material: str, quantity: int,
               surface_finish: Optional[str] = None,
               delivery_days: Optional[int] = None,
               notes: Optional[str] = None) -> RFQ:
        rfq = RFQ(
            company_id=company_id,
            material=material,
            quantity=quantity,
            surface_finish=surface_finish,
            delivery_days=delivery_days,
            notes=notes,
        )
        self.db.add(rfq)
        self.db.commit()
        self.db.refresh(rfq)
        return rfq

    def get_by_id(self, rfq_id: str) -> Optional[RFQ]:
        return self.db.query(RFQ).filter(RFQ.id == uuid.UUID(rfq_id)).first()

    def list_all(self, company_id: str, limit: int = 50) -> List[RFQ]:
        return (
            self.db.query(RFQ)
            .filter(RFQ.company_id == company_id)
            .order_by(desc(RFQ.created_at))
            .limit(limit)
            .all()
        )

    def update_file_paths(self, rfq_id: str, step_path: Optional[str] = None,
                          drawing_path: Optional[str] = None) -> Optional[RFQ]:
        rfq = self.get_by_id(rfq_id)
        if not rfq:
            return None
        if step_path:
            rfq.step_file_path = step_path
        if drawing_path:
            rfq.drawing_file_path = drawing_path
        self.db.commit()
        self.db.refresh(rfq)
        return rfq

    def update_status(self, rfq_id: str, status: RFQStatus,
                      error_message: Optional[str] = None) -> Optional[RFQ]:
        rfq = self.get_by_id(rfq_id)
        if not rfq:
            return None
        rfq.status = status
        if error_message:
            rfq.error_message = error_message
        self.db.commit()
        self.db.refresh(rfq)
        return rfq

    def update_geometry(self, rfq_id: str, geometry_data: dict,
                        features_data: dict) -> Optional[RFQ]:
        rfq = self.get_by_id(rfq_id)
        if not rfq:
            return None
        rfq.geometry_data = geometry_data
        rfq.features_data = features_data
        self.db.commit()
        self.db.refresh(rfq)
        return rfq

    def update_feasibility(self, rfq_id: str, verdict: FeasibilityVerdict,
                           reasons: List[str],
                           recommended_machine: Optional[str] = None) -> Optional[RFQ]:
        rfq = self.get_by_id(rfq_id)
        if not rfq:
            return None
        rfq.feasibility_verdict = verdict
        rfq.feasibility_reasons = reasons
        rfq.recommended_machine = recommended_machine
        rfq.status = RFQStatus.COMPLETE
        self.db.commit()
        self.db.refresh(rfq)
        return rfq
