from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func, or_, and_
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.models import Issue, Blocker, IssueStatus
from app.schemas.schemas import (
    IssueCreate,
    IssueUpdate,
    IssueResponse,
    PriorityIssue,
    IssueListResponse,
)

router = APIRouter(prefix="/issues", tags=["问题管理"])


@router.get("/", response_model=IssueListResponse)
async def list_issues(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    status: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    urgency: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    sort_by: str = Query("priority", enum=["priority", "created_at", "updated_at", "urgency"]),
    sort_order: str = Query("desc", enum=["asc", "desc"]),
    db: AsyncSession = Depends(get_db),
):
    query = select(Issue).options(
        selectinload(Issue.blockers),
        selectinload(Issue.blocking),
    )

    if status:
        query = query.where(Issue.status == status)
    if category:
        query = query.where(Issue.category == category)
    if urgency:
        query = query.where(Issue.urgency == urgency)
    if search:
        query = query.where(
            or_(
                Issue.title.contains(search),
                Issue.description.contains(search),
            )
        )

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar_one()

    sort_column = {
        "priority": Issue.priority_score,
        "created_at": Issue.created_at,
        "updated_at": Issue.updated_at,
        "urgency": Issue.urgency,
    }[sort_by]

    if sort_order == "desc":
        sort_column = sort_column.desc()
    else:
        sort_column = sort_column.asc()

    query = query.order_by(sort_column).offset(skip).limit(limit)
    result = await db.execute(query)
    issues = result.scalars().all()

    return IssueListResponse(
        items=[IssueResponse.model_validate(issue) for issue in issues],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/prioritized", response_model=List[PriorityIssue])
async def get_prioritized_issues(
    limit: int = Query(20, ge=1, le=100),
    include_blocked: bool = Query(False),
    db: AsyncSession = Depends(get_db),
):
    async with db.begin():
        issues_result = await db.execute(
            select(Issue).options(
                selectinload(Issue.blockers),
                selectinload(Issue.blocking),
            )
        )
        all_issues = issues_result.scalars().all()

        for issue in all_issues:
            issue.priority_score = issue.calculate_priority()

        await db.flush()

    query = select(Issue).options(
        selectinload(Issue.blockers),
        selectinload(Issue.blocking),
    )

    if not include_blocked:
        query = query.where(
            ~Issue.status.in_([IssueStatus.BLOCKED, IssueStatus.RESOLVED, IssueStatus.CLOSED])
        )
    else:
        query = query.where(~Issue.status.in_([IssueStatus.RESOLVED, IssueStatus.CLOSED]))

    query = query.order_by(Issue.priority_score.desc()).limit(limit)

    result = await db.execute(query)
    issues = result.scalars().all()

    return [
        PriorityIssue(
            id=issue.id,
            title=issue.title,
            priority_score=issue.priority_score,
            urgency=issue.urgency,
            impact=issue.impact,
            cost_estimate=issue.cost_estimate,
            status=issue.status,
            is_blocked=issue.status == IssueStatus.BLOCKED,
            has_blockers=len(issue.blockers) > 0,
            is_blocking_others=len(issue.blocking) > 0,
        )
        for issue in issues
    ]


@router.get("/critical", response_model=List[IssueResponse])
async def get_critical_issues(
    db: AsyncSession = Depends(get_db),
):
    query = select(Issue).options(
        selectinload(Issue.blockers),
        selectinload(Issue.blocking),
    ).where(
        Issue.urgency == "critical",
        ~Issue.status.in_([IssueStatus.RESOLVED, IssueStatus.CLOSED]),
    ).order_by(Issue.priority_score.desc())

    result = await db.execute(query)
    issues = result.scalars().all()

    return [IssueResponse.model_validate(issue) for issue in issues]


@router.get("/{issue_id}", response_model=IssueResponse)
async def get_issue(
    issue_id: int,
    db: AsyncSession = Depends(get_db),
):
    query = select(Issue).options(
        selectinload(Issue.blockers),
        selectinload(Issue.blocking),
        selectinload(Issue.timeline),
    ).where(Issue.id == issue_id)

    result = await db.execute(query)
    issue = result.scalar_one_or_none()

    if not issue:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Issue with id {issue_id} not found",
        )

    return IssueResponse.model_validate(issue)


@router.post("/", response_model=IssueResponse, status_code=status.HTTP_201_CREATED)
async def create_issue(
    issue_data: IssueCreate,
    db: AsyncSession = Depends(get_db),
):
    issue = Issue(
        title=issue_data.title,
        description=issue_data.description,
        category=issue_data.category,
        tags=issue_data.tags or [],
        urgency=issue_data.urgency,
        impact=issue_data.impact,
        cost_estimate=issue_data.cost_estimate,
        status=issue_data.status or IssueStatus.PENDING,
        assigned_to=issue_data.assigned_to,
        reporter=issue_data.reporter,
        estimated_hours=issue_data.estimated_hours,
    )

    issue.priority_score = issue.calculate_priority()

    db.add(issue)
    await db.commit()
    await db.refresh(issue)

    return IssueResponse.model_validate(issue)


@router.put("/{issue_id}", response_model=IssueResponse)
async def update_issue(
    issue_id: int,
    issue_data: IssueUpdate,
    db: AsyncSession = Depends(get_db),
):
    query = select(Issue).where(Issue.id == issue_id)
    result = await db.execute(query)
    issue = result.scalar_one_or_none()

    if not issue:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Issue with id {issue_id} not found",
        )

    update_data = issue_data.model_dump(exclude_unset=True)

    for key, value in update_data.items():
        setattr(issue, key, value)

    issue.priority_score = issue.calculate_priority()

    if issue.status in [IssueStatus.RESOLVED, IssueStatus.CLOSED] and not issue.resolved_at:
        issue.resolved_at = datetime.utcnow()

    await db.commit()
    await db.refresh(issue)

    result = await db.execute(
        select(Issue).options(
            selectinload(Issue.blockers),
            selectinload(Issue.blocking),
            selectinload(Issue.timeline),
        ).where(Issue.id == issue_id)
    )
    issue = result.scalar_one()

    return IssueResponse.model_validate(issue)


@router.patch("/{issue_id}/status", response_model=IssueResponse)
async def update_issue_status(
    issue_id: int,
    new_status: str = Query(..., description="新的状态"),
    actual_hours: Optional[float] = Query(None, description="实际耗时（小时）"),
    db: AsyncSession = Depends(get_db),
):
    query = select(Issue).where(Issue.id == issue_id)
    result = await db.execute(query)
    issue = result.scalar_one_or_none()

    if not issue:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Issue with id {issue_id} not found",
        )

    issue.status = new_status

    if new_status in [IssueStatus.RESOLVED, IssueStatus.CLOSED]:
        if not issue.resolved_at:
            issue.resolved_at = datetime.utcnow()
        if actual_hours is not None:
            issue.actual_hours = actual_hours

    await db.commit()
    await db.refresh(issue)

    return IssueResponse.model_validate(issue)


@router.delete("/{issue_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_issue(
    issue_id: int,
    db: AsyncSession = Depends(get_db),
):
    query = select(Issue).where(Issue.id == issue_id)
    result = await db.execute(query)
    issue = result.scalar_one_or_none()

    if not issue:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Issue with id {issue_id} not found",
        )

    await db.execute(delete(Blocker).where(
        or_(Blocker.issue_id == issue_id, Blocker.blocked_issue_id == issue_id)
    ))

    await db.delete(issue)
    await db.commit()
