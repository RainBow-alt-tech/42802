from typing import List, Optional
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, func, or_, and_
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.models import Issue, Blocker, IssueStatus, TimelineEntry


router = APIRouter(prefix="/blockers", tags=["阻塞关系管理"])


@router.get("/")
async def list_blockers(
    issue_id: Optional[int] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    query = select(Blocker).options(
        selectinload(Blocker.issue),
        selectinload(Blocker.blocked_issue),
    )

    if issue_id:
        query = query.where(
            or_(Blocker.issue_id == issue_id, Blocker.blocked_issue_id == issue_id)
        )

    query = query.order_by(Blocker.created_at.desc())
    result = await db.execute(query)
    blockers = result.scalars().all()

    return {
        "items": [
            {
                "id": b.id,
                "issue_id": b.issue_id,
                "blocked_issue_id": b.blocked_issue_id,
                "reason": b.reason,
                "created_at": b.created_at,
                "issue_title": b.issue.title if b.issue else None,
                "blocked_issue_title": b.blocked_issue.title if b.blocked_issue else None,
            }
            for b in blockers
        ]
    }


@router.get("/chain/{issue_id}")
async def get_blocker_chain(
    issue_id: int,
    db: AsyncSession = Depends(get_db),
):
    async def get_all_blockers(issue_id: int, visited: set = None):
        if visited is None:
            visited = set()
        if issue_id in visited:
            return []
        visited.add(issue_id)

        query = select(Blocker).options(
            selectinload(Blocker.issue),
            selectinload(Blocker.blocked_issue),
        ).where(Blocker.blocked_issue_id == issue_id)

        result = await db.execute(query)
        direct_blockers = result.scalars().all()

        all_blockers = list(direct_blockers)
        for blocker in direct_blockers:
            nested = await get_all_blockers(blocker.issue_id, visited)
            all_blockers.extend(nested)

        return all_blockers

    query = select(Issue).where(Issue.id == issue_id)
    result = await db.execute(query)
    issue = result.scalar_one_or_none()

    if not issue:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Issue with id {issue_id} not found",
        )

    all_blockers = await get_all_blockers(issue_id)

    critical_blockers = []
    for blocker in all_blockers:
        check_query = select(Blocker).where(Blocker.blocked_issue_id == blocker.issue_id)
        check_result = await db.execute(check_query)
        has_blockers = check_result.scalar_one_or_none() is not None

        if not has_blockers:
            critical_blockers.append(blocker)

    return {
        "issue_id": issue_id,
        "issue_title": issue.title,
        "status": issue.status,
        "direct_blockers_count": len([b for b in all_blockers if b.blocked_issue_id == issue_id]),
        "total_blockers_chain": len(all_blockers),
        "critical_issues": [
            {
                "issue_id": b.issue_id,
                "title": b.issue.title if b.issue else None,
                "reason": b.reason,
                "status": b.issue.status if b.issue else None,
            }
            for b in critical_blockers
        ],
        "blocker_chain": [
            {
                "id": b.id,
                "issue_id": b.issue_id,
                "blocked_issue_id": b.blocked_issue_id,
                "reason": b.reason,
                "issue_title": b.issue.title if b.issue else None,
                "blocked_title": b.blocked_issue.title if b.blocked_issue else None,
            }
            for b in all_blockers
        ],
    }


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_blocker(
    issue_id: int = Query(..., description="阻塞问题的 ID（该问题被依赖）"),
    blocked_issue_id: int = Query(..., description="被阻塞问题的 ID（该问题依赖于 issue_id）"),
    reason: Optional[str] = Query(None, description="阻塞原因"),
    db: AsyncSession = Depends(get_db),
):
    if issue_id == blocked_issue_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An issue cannot block itself",
        )

    query = select(Issue).where(Issue.id.in_([issue_id, blocked_issue_id]))
    result = await db.execute(query)
    issues = result.scalars().all()

    issue_ids = {i.id for i in issues}
    if issue_id not in issue_ids:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Issue with id {issue_id} not found",
        )
    if blocked_issue_id not in issue_ids:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Issue with id {blocked_issue_id} not found",
        )

    existing_query = select(Blocker).where(
        Blocker.issue_id == issue_id,
        Blocker.blocked_issue_id == blocked_issue_id,
    )
    existing_result = await db.execute(existing_query)
    existing = existing_result.scalar_one_or_none()

    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Blocker relationship already exists",
        )

    blocker = Blocker(
        issue_id=issue_id,
        blocked_issue_id=blocked_issue_id,
        reason=reason,
    )

    db.add(blocker)

    blocked_issue = next((i for i in issues if i.id == blocked_issue_id), None)
    if blocked_issue:
        blocked_issue.status = IssueStatus.BLOCKED

    await db.commit()
    await db.refresh(blocker)

    return {
        "id": blocker.id,
        "issue_id": blocker.issue_id,
        "blocked_issue_id": blocker.blocked_issue_id,
        "reason": blocker.reason,
        "created_at": blocker.created_at,
    }


@router.delete("/{blocker_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_blocker(
    blocker_id: int,
    db: AsyncSession = Depends(get_db),
):
    query = select(Blocker).options(
        selectinload(Blocker.blocked_issue),
    ).where(Blocker.id == blocker_id)
    result = await db.execute(query)
    blocker = result.scalar_one_or_none()

    if not blocker:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Blocker with id {blocker_id} not found",
        )

    blocked_issue = blocker.blocked_issue

    await db.delete(blocker)

    if blocked_issue:
        remaining_query = select(Blocker).where(Blocker.blocked_issue_id == blocked_issue.id)
        remaining_result = await db.execute(remaining_query)
        has_remaining = remaining_result.scalar_one_or_none() is not None

        if not has_remaining:
            if blocked_issue.status == IssueStatus.BLOCKED:
                blocked_issue.status = IssueStatus.PENDING

    await db.commit()


@router.delete("/")
async def remove_blocker_relationship(
    issue_id: int = Query(..., description="阻塞问题的 ID"),
    blocked_issue_id: int = Query(..., description="被阻塞问题的 ID"),
    db: AsyncSession = Depends(get_db),
):
    query = select(Blocker).options(
        selectinload(Blocker.blocked_issue),
    ).where(
        Blocker.issue_id == issue_id,
        Blocker.blocked_issue_id == blocked_issue_id,
    )
    result = await db.execute(query)
    blocker = result.scalar_one_or_none()

    if not blocker:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Blocker relationship not found",
        )

    blocked_issue = blocker.blocked_issue

    await db.delete(blocker)

    if blocked_issue:
        remaining_query = select(Blocker).where(Blocker.blocked_issue_id == blocked_issue.id)
        remaining_result = await db.execute(remaining_query)
        has_remaining = remaining_result.scalar_one_or_none() is not None

        if not has_remaining:
            if blocked_issue.status == IssueStatus.BLOCKED:
                blocked_issue.status = IssueStatus.PENDING

    await db.commit()

    return {"message": "Blocker relationship removed"}
