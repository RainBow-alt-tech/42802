from enum import Enum
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Float, JSON
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base


class IssueStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    RESOLVED = "resolved"
    CLOSED = "closed"


class UrgencyLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ImpactScope(str, Enum):
    INDIVIDUAL = "individual"
    TEAM = "team"
    PROJECT = "project"
    ORGANIZATION = "organization"


class Issue(Base):
    __tablename__ = "issues"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False, index=True)
    description = Column(Text)
    category = Column(String(100))
    tags = Column(JSON, default=list)

    urgency = Column(String(50), default=UrgencyLevel.MEDIUM)
    impact = Column(String(50), default=ImpactScope.TEAM)
    cost_estimate = Column(Integer, default=5)

    status = Column(String(50), default=IssueStatus.PENDING)
    priority_score = Column(Float, default=0.0)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    resolved_at = Column(DateTime, nullable=True)
    estimated_hours = Column(Float, nullable=True)
    actual_hours = Column(Float, nullable=True)

    assigned_to = Column(String(255), nullable=True)
    reporter = Column(String(255), nullable=True)

    blockers = relationship(
        "Blocker",
        foreign_keys="Blocker.issue_id",
        back_populates="issue"
    )
    blocking = relationship(
        "Blocker",
        foreign_keys="Blocker.blocked_issue_id",
        back_populates="blocked_issue"
    )
    timeline = relationship("TimelineEntry", back_populates="issue")
    comments = relationship("Comment", back_populates="issue", order_by="Comment.created_at")
    attachments = relationship("Attachment", back_populates="issue")

    @property
    def urgency_value(self) -> int:
        mapping = {
            UrgencyLevel.LOW: 1,
            UrgencyLevel.MEDIUM: 2,
            UrgencyLevel.HIGH: 3,
            UrgencyLevel.CRITICAL: 4
        }
        return mapping.get(self.urgency, 2)

    @property
    def impact_value(self) -> int:
        mapping = {
            ImpactScope.INDIVIDUAL: 1,
            ImpactScope.TEAM: 2,
            ImpactScope.PROJECT: 3,
            ImpactScope.ORGANIZATION: 4
        }
        return mapping.get(self.impact, 2)

    def calculate_priority(self) -> float:
        if self.cost_estimate <= 0:
            return 0.0
        return (self.urgency_value * self.impact_value) / self.cost_estimate


class Blocker(Base):
    __tablename__ = "blockers"

    id = Column(Integer, primary_key=True, index=True)
    issue_id = Column(Integer, ForeignKey("issues.id"), nullable=False)
    blocked_issue_id = Column(Integer, ForeignKey("issues.id"), nullable=False)
    reason = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

    issue = relationship("Issue", foreign_keys=[issue_id], back_populates="blockers")
    blocked_issue = relationship("Issue", foreign_keys=[blocked_issue_id], back_populates="blocking")


class TimelineEntry(Base):
    __tablename__ = "timeline"

    id = Column(Integer, primary_key=True, index=True)
    issue_id = Column(Integer, ForeignKey("issues.id"), nullable=False)
    entry_type = Column(String(50), nullable=False)
    title = Column(String(255), nullable=False)
    content = Column(Text)
    duration_hours = Column(Float, default=0)
    improvement = Column(Text)
    metadata = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)
    created_by = Column(String(255), nullable=True)

    issue = relationship("Issue", back_populates="timeline")


class Comment(Base):
    __tablename__ = "comments"

    id = Column(Integer, primary_key=True, index=True)
    issue_id = Column(Integer, ForeignKey("issues.id"), nullable=False, index=True)
    parent_id = Column(Integer, ForeignKey("comments.id"), nullable=True, index=True)

    content = Column(Text, nullable=False)
    created_by = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    is_resolved = Column(Integer, default=0)
    resolved_at = Column(DateTime, nullable=True)
    resolved_by = Column(String(255), nullable=True)

    metadata = Column(JSON, default=dict)

    issue = relationship("Issue", back_populates="comments")
    replies = relationship(
        "Comment",
        backref="parent",
        remote_side=[id],
        cascade="all, delete-orphan"
    )


class Attachment(Base):
    __tablename__ = "attachments"

    id = Column(Integer, primary_key=True, index=True)
    issue_id = Column(Integer, ForeignKey("issues.id"), nullable=False, index=True)

    filename = Column(String(500), nullable=False)
    original_filename = Column(String(500), nullable=False)
    file_path = Column(String(1000), nullable=False)
    file_size = Column(Integer, default=0)
    file_type = Column(String(100))

    description = Column(Text)

    uploaded_by = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    issue = relationship("Issue", back_populates="attachments")
