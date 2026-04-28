from typing import List, Optional
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, func, or_, and_
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.models import Issue, TimelineEntry, IssueStatus
from app.schemas.schemas import TimelineEntryCreate, TimelineEntryResponse, TimelineListResponse


router = APIRouter(prefix="/timeline", tags=["补丁时间线"])


@router.get("/", response_model=TimelineListResponse)
async def list_timeline(
    issue_id: Optional[int] = Query(None, description="按问题筛选"),
    entry_type: Optional[str] = Query(None, description="按类型筛选"),
    start_date: Optional[str] = Query(None, description="开始日期 YYYY-MM-DD"),
    end_date: Optional[str] = Query(None, description="结束日期 YYYY-MM-DD"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: AsyncSession = Depends(get_db),
):
    query = select(TimelineEntry).options(
        selectinload(TimelineEntry.issue),
    )

    if issue_id:
        query = query.where(TimelineEntry.issue_id == issue_id)
    if entry_type:
        query = query.where(TimelineEntry.entry_type == entry_type)
    if start_date:
        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        query = query.where(TimelineEntry.created_at >= start_dt)
    if end_date:
        end_dt = datetime.strptime(end_date, "%Y-%m-%d") + timedelta(days=1)
        query = query.where(TimelineEntry.created_at < end_dt)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar_one()

    query = query.order_by(TimelineEntry.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    entries = result.scalars().all()

    return TimelineListResponse(
        items=[TimelineEntryResponse.model_validate(e) for e in entries],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/resolved", response_model=TimelineListResponse)
async def get_resolved_timeline(
    weeks: Optional[int] = Query(None, ge=1, description="最近 N 周"),
    months: Optional[int] = Query(None, ge=1, description="最近 N 月"),
    db: AsyncSession = Depends(get_db),
):
    query = select(TimelineEntry).options(
        selectinload(TimelineEntry.issue),
    ).where(
        TimelineEntry.entry_type == "resolution"
    )

    if weeks:
        start_date = datetime.utcnow() - timedelta(weeks=weeks)
        query = query.where(TimelineEntry.created_at >= start_date)
    elif months:
        start_date = datetime.utcnow() - timedelta(days=months * 30)
        query = query.where(TimelineEntry.created_at >= start_date)

    query = query.order_by(TimelineEntry.created_at.desc())
    result = await db.execute(query)
    entries = result.scalars().all()

    return TimelineListResponse(
        items=[TimelineEntryResponse.model_validate(e) for e in entries],
        total=len(entries),
        skip=0,
        limit=len(entries),
    )


@router.get("/{entry_id}", response_model=TimelineEntryResponse)
async def get_timeline_entry(
    entry_id: int,
    db: AsyncSession = Depends(get_db),
):
    query = select(TimelineEntry).options(
        selectinload(TimelineEntry.issue),
    ).where(TimelineEntry.id == entry_id)

    result = await db.execute(query)
    entry = result.scalar_one_or_none()

    if not entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Timeline entry with id {entry_id} not found",
        )

    return TimelineEntryResponse.model_validate(entry)


@router.post("/", response_model=TimelineEntryResponse, status_code=status.HTTP_201_CREATED)
async def create_timeline_entry(
    entry_data: TimelineEntryCreate,
    db: AsyncSession = Depends(get_db),
):
    issue_query = select(Issue).where(Issue.id == entry_data.issue_id)
    issue_result = await db.execute(issue_query)
    issue = issue_result.scalar_one_or_none()

    if not issue:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Issue with id {entry_data.issue_id} not found",
        )

    entry = TimelineEntry(
        issue_id=entry_data.issue_id,
        entry_type=entry_data.entry_type,
        title=entry_data.title,
        content=entry_data.content,
        duration_hours=entry_data.duration_hours or 0,
        improvement=entry_data.improvement,
        metadata=entry_data.metadata or {},
        created_by=entry_data.created_by,
    )

    db.add(entry)

    if entry_data.entry_type == "resolution":
        if issue.status not in [IssueStatus.RESOLVED, IssueStatus.CLOSED]:
            issue.status = IssueStatus.RESOLVED
        if not issue.resolved_at:
            issue.resolved_at = datetime.utcnow()
        if entry_data.duration_hours:
            issue.actual_hours = (issue.actual_hours or 0) + entry_data.duration_hours

    await db.commit()
    await db.refresh(entry)

    result = await db.execute(
        select(TimelineEntry).options(
            selectinload(TimelineEntry.issue),
        ).where(TimelineEntry.id == entry.id)
    )
    entry = result.scalar_one()

    return TimelineEntryResponse.model_validate(entry)


@router.post("/resolve-issue/{issue_id}", response_model=TimelineEntryResponse, status_code=status.HTTP_201_CREATED)
async def resolve_issue_and_create_entry(
    issue_id: int,
    title: str = Query(..., description="修复标题"),
    content: Optional[str] = Query(None, description="修复内容描述"),
    improvement: Optional[str] = Query(None, description="改善结果描述"),
    duration_hours: Optional[float] = Query(None, ge=0, description="实际耗时（小时）"),
    created_by: Optional[str] = Query(None, description="创建者"),
    db: AsyncSession = Depends(get_db),
):
    issue_query = select(Issue).where(Issue.id == issue_id)
    issue_result = await db.execute(issue_query)
    issue = issue_result.scalar_one_or_none()

    if not issue:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Issue with id {issue_id} not found",
        )

    if issue.status in [IssueStatus.RESOLVED, IssueStatus.CLOSED]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Issue is already {issue.status}",
        )

    entry = TimelineEntry(
        issue_id=issue_id,
        entry_type="resolution",
        title=title,
        content=content,
        duration_hours=duration_hours or 0,
        improvement=improvement,
        metadata={
            "previous_status": issue.status,
            "resolved_via": "timeline_entry",
        },
        created_by=created_by,
    )

    issue.status = IssueStatus.RESOLVED
    issue.resolved_at = datetime.utcnow()
    if duration_hours:
        issue.actual_hours = duration_hours

    db.add(entry)
    await db.commit()
    await db.refresh(entry)

    result = await db.execute(
        select(TimelineEntry).options(
            selectinload(TimelineEntry.issue),
        ).where(TimelineEntry.id == entry.id)
    )
    entry = result.scalar_one()

    return TimelineEntryResponse.model_validate(entry)


@router.put("/{entry_id}", response_model=TimelineEntryResponse)
async def update_timeline_entry(
    entry_id: int,
    title: Optional[str] = Query(None),
    content: Optional[str] = Query(None),
    improvement: Optional[str] = Query(None),
    duration_hours: Optional[float] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    query = select(TimelineEntry).options(
        selectinload(TimelineEntry.issue),
    ).where(TimelineEntry.id == entry_id)

    result = await db.execute(query)
    entry = result.scalar_one_or_none()

    if not entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Timeline entry with id {entry_id} not found",
        )

    if title is not None:
        entry.title = title
    if content is not None:
        entry.content = content
    if improvement is not None:
        entry.improvement = improvement
    if duration_hours is not None:
        entry.duration_hours = duration_hours

    await db.commit()
    await db.refresh(entry)

    return TimelineEntryResponse.model_validate(entry)


@router.delete("/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_timeline_entry(
    entry_id: int,
    db: AsyncSession = Depends(get_db),
):
    query = select(TimelineEntry).where(TimelineEntry.id == entry_id)
    result = await db.execute(query)
    entry = result.scalar_one_or_none()

    if not entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Timeline entry with id {entry_id} not found",
        )

    await db.delete(entry)
    await db.commit()
