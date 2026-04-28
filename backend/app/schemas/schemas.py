from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field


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


class IssueBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    category: Optional[str] = Field(None, max_length=100)
    tags: Optional[List[str]] = Field(default_factory=list)
    urgency: str = Field(default=UrgencyLevel.MEDIUM)
    impact: str = Field(default=ImpactScope.TEAM)
    cost_estimate: int = Field(default=5, ge=1)
    assigned_to: Optional[str] = None
    reporter: Optional[str] = None
    estimated_hours: Optional[float] = Field(None, ge=0)


class IssueCreate(IssueBase):
    pass


class IssueUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    category: Optional[str] = Field(None, max_length=100)
    tags: Optional[List[str]] = None
    urgency: Optional[str] = None
    impact: Optional[str] = None
    cost_estimate: Optional[int] = Field(None, ge=1)
    status: Optional[str] = None
    assigned_to: Optional[str] = None
    reporter: Optional[str] = None
    estimated_hours: Optional[float] = Field(None, ge=0)
    actual_hours: Optional[float] = Field(None, ge=0)


class IssueResponse(IssueBase):
    id: int
    status: str
    priority_score: float
    created_at: datetime
    updated_at: datetime
    resolved_at: Optional[datetime] = None
    actual_hours: Optional[float] = None

    class Config:
        from_attributes = True


class PriorityIssue(BaseModel):
    id: int
    title: str
    priority_score: float
    urgency: str
    impact: str
    cost_estimate: int
    status: str
    is_blocked: bool
    has_blockers: bool
    is_blocking_others: bool


class IssueListResponse(BaseModel):
    items: List[IssueResponse]
    total: int
    skip: int
    limit: int


class CommentBase(BaseModel):
    content: str = Field(..., min_length=1)
    created_by: Optional[str] = None
    parent_id: Optional[int] = None


class CommentCreate(CommentBase):
    issue_id: int


class CommentUpdate(BaseModel):
    content: Optional[str] = Field(None, min_length=1)


class CommentResponse(BaseModel):
    id: int
    issue_id: int
    parent_id: Optional[int] = None
    content: str
    created_by: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    is_resolved: int
    resolved_at: Optional[datetime] = None
    resolved_by: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    replies: List["CommentResponse"] = Field(default_factory=list)

    class Config:
        from_attributes = True


class CommentListResponse(BaseModel):
    items: List[CommentResponse]
    total: int


class AttachmentBase(BaseModel):
    description: Optional[str] = None


class AttachmentResponse(BaseModel):
    id: int
    issue_id: int
    filename: str
    original_filename: str
    file_size: int
    file_type: Optional[str] = None
    description: Optional[str] = None
    uploaded_by: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class AttachmentListResponse(BaseModel):
    items: List[AttachmentResponse]
    total: int


class TimelineEntryBase(BaseModel):
    entry_type: str = Field(default="resolution")
    title: str = Field(..., min_length=1, max_length=255)
    content: Optional[str] = None
    duration_hours: Optional[float] = Field(0, ge=0)
    improvement: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict)
    created_by: Optional[str] = None


class TimelineEntryCreate(TimelineEntryBase):
    issue_id: int


class TimelineEntryResponse(TimelineEntryBase):
    id: int
    issue_id: int
    created_at: datetime

    class Config:
        from_attributes = True


class TimelineListResponse(BaseModel):
    items: List[TimelineEntryResponse]
    total: int
    skip: int
    limit: int


class OverviewStats(BaseModel):
    total_issues: int
    by_status: Dict[str, int]
    critical_issues: int
    blocker_relationships: int
    today_resolved: int
    completion_rate: float
    avg_resolution_hours: float
    total_actual_hours: float
    total_estimated_hours: float


CommentResponse.model_rebuild()
