from sqlalchemy import Column, String, Float, Integer, Boolean, DateTime, JSON, Text, Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime, timezone
import uuid
import enum

Base = declarative_base()


class RFQStatus(str, enum.Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETE = "complete"
    FAILED = "failed"


class FeasibilityVerdict(str, enum.Enum):
    FEASIBLE = "feasible"
    CONDITIONAL = "conditional"
    NOT_FEASIBLE = "not_feasible"
    PENDING = "pending"


class RFQ(Base):
    __tablename__ = "rfqs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    company_id = Column(String, nullable=False, default="default_company")

    # Customer inputs
    material = Column(String, nullable=False)
    quantity = Column(Integer, nullable=False, default=1)
    surface_finish = Column(String, nullable=True)
    delivery_days = Column(Integer, nullable=True)
    notes = Column(Text, nullable=True)

    # File paths
    step_file_path = Column(String, nullable=True)
    drawing_file_path = Column(String, nullable=True)

    # Status
    status = Column(SAEnum(RFQStatus), default=RFQStatus.QUEUED, nullable=False)
    error_message = Column(Text, nullable=True)

    # Parsed geometry results (stored as JSON)
    geometry_data = Column(JSON, nullable=True)   # bounding box, volume, surface area
    features_data = Column(JSON, nullable=True)   # holes, pockets, slots, etc.

    # Feasibility result
    feasibility_verdict = Column(SAEnum(FeasibilityVerdict), default=FeasibilityVerdict.PENDING)
    feasibility_reasons = Column(JSON, nullable=True)   # list of reason strings
    recommended_machine = Column(String, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))

    def __repr__(self):
        return f"<RFQ id={self.id} status={self.status} material={self.material}>"
