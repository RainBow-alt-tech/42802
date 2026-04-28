from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, update
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.models import Comment, Issue
from app.schemas.schemas import (
    CommentCreate,
    CommentUpdate,
    CommentResponse,
    CommentListResponse,
)


router = APIRouter(prefix="/comments", tags=["评论与讨论"])


@router.get("/issue/{issue_id}", response_model=CommentListResponse)
async def list_comments(
    issue_id: int,
    include_replies: bool = Query(True, description="是否包含回复"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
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

    base_query = select(Comment).where(
        Comment.issue_id == issue_id,
        Comment.parent_id.is_(None),
    )

    count_query = select(func.count()).select_from(base_query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar_one()

    query = base_query.options(
        selectinload(Comment.replies),
    ).order_by(
        Comment.created_at.desc()
    ).offset(skip).limit(limit)

    result = await db.execute(query)
    comments = result.scalars().unique().all()

    return CommentListResponse(
        items=[CommentResponse.model_validate(c) for c in comments],
        total=total,
    )


@router.get("/{comment_id}", response_model=CommentResponse)
async def get_comment(
    comment_id: int,
    db: AsyncSession = Depends(get_db),
):
    query = select(Comment).options(
        selectinload(Comment.replies),
    ).where(Comment.id == comment_id)

    result = await db.execute(query)
    comment = result.scalar_one_or_none()

    if not comment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Comment with id {comment_id} not found",
        )

    return CommentResponse.model_validate(comment)


@router.post("/", response_model=CommentResponse, status_code=status.HTTP_201_CREATED)
async def create_comment(
    comment_data: CommentCreate,
    db: AsyncSession = Depends(get_db),
):
    issue_query = select(Issue).where(Issue.id == comment_data.issue_id)
    issue_result = await db.execute(issue_query)
    issue = issue_result.scalar_one_or_none()

    if not issue:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Issue with id {comment_data.issue_id} not found",
        )

    if comment_data.parent_id:
        parent_query = select(Comment).where(
            Comment.id == comment_data.parent_id,
            Comment.issue_id == comment_data.issue_id,
        )
        parent_result = await db.execute(parent_query)
        parent = parent_result.scalar_one_or_none()

        if not parent:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Parent comment with id {comment_data.parent_id} not found",
            )

    comment = Comment(
        issue_id=comment_data.issue_id,
        parent_id=comment_data.parent_id,
        content=comment_data.content,
        created_by=comment_data.created_by,
        is_resolved=0,
    )

    db.add(comment)
    await db.commit()
    await db.refresh(comment)

    result = await db.execute(
        select(Comment).options(
            selectinload(Comment.replies),
        ).where(Comment.id == comment.id)
    )
    comment = result.scalar_one()

    return CommentResponse.model_validate(comment)


@router.put("/{comment_id}", response_model=CommentResponse)
async def update_comment(
    comment_id: int,
    comment_data: CommentUpdate,
    db: AsyncSession = Depends(get_db),
):
    query = select(Comment).where(Comment.id == comment_id)
    result = await db.execute(query)
    comment = result.scalar_one_or_none()

    if not comment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Comment with id {comment_id} not found",
        )

    if comment_data.content is not None:
        comment.content = comment_data.content

    await db.commit()
    await db.refresh(comment)

    result = await db.execute(
        select(Comment).options(
            selectinload(Comment.replies),
        ).where(Comment.id == comment.id)
    )
    comment = result.scalar_one()

    return CommentResponse.model_validate(comment)


@router.patch("/{comment_id}/resolve", response_model=CommentResponse)
async def resolve_comment(
    comment_id: int,
    resolved_by: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    query = select(Comment).where(Comment.id == comment_id)
    result = await db.execute(query)
    comment = result.scalar_one_or_none()

    if not comment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Comment with id {comment_id} not found",
        )

    comment.is_resolved = 1
    comment.resolved_at = datetime.utcnow()
    comment.resolved_by = resolved_by

    await db.commit()
    await db.refresh(comment)

    result = await db.execute(
        select(Comment).options(
            selectinload(Comment.replies),
        ).where(Comment.id == comment.id)
    )
    comment = result.scalar_one()

    return CommentResponse.model_validate(comment)


@router.delete("/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_comment(
    comment_id: int,
    db: AsyncSession = Depends(get_db),
):
    query = select(Comment).where(Comment.id == comment_id)
    result = await db.execute(query)
    comment = result.scalar_one_or_none()

    if not comment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Comment with id {comment_id} not found",
        )

    await db.delete(comment)
    await db.commit()
