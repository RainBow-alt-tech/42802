from typing import List, Optional
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_, and_
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.models import Issue, Blocker, IssueStatus, UrgencyLevel, ImpactScope
from app.schemas.schemas import IssueResponse, IssueListResponse


router = APIRouter(prefix="/search", tags=["搜索与筛选"])


@router.get("/issues", response_model=IssueListResponse)
async def search_issues(
    query: Optional[str] = Query(None, description="搜索关键词（标题、描述）"),
    status: Optional[List[str]] = Query(None, description="状态筛选（多选）"),
    category: Optional[str] = Query(None, description="分类筛选"),
    urgency: Optional[List[str]] = Query(None, description="紧急程度筛选（多选）"),
    impact: Optional[List[str]] = Query(None, description="影响范围筛选（多选）"),
    tags: Optional[List[str]] = Query(None, description="标签筛选（多选，任意匹配）"),
    assigned_to: Optional[str] = Query(None, description="负责人筛选"),
    reporter: Optional[str] = Query(None, description="报告人筛选"),
    priority_min: Optional[float] = Query(None, ge=0, description="最小优先级"),
    priority_max: Optional[float] = Query(None, ge=0, description="最大优先级"),
    created_from: Optional[str] = Query(None, description="创建时间开始 (YYYY-MM-DD)"),
    created_to: Optional[str] = Query(None, description="创建时间结束 (YYYY-MM-DD)"),
    resolved_from: Optional[str] = Query(None, description="解决时间开始 (YYYY-MM-DD)"),
    resolved_to: Optional[str] = Query(None, description="解决时间结束 (YYYY-MM-DD)"),
    has_blockers: Optional[bool] = Query(None, description="是否有阻塞关系"),
    has_attachments: Optional[bool] = Query(None, description="是否有附件"),
    has_comments: Optional[bool] = Query(None, description="是否有评论"),
    sort_by: str = Query("priority_score", enum=["priority_score", "created_at", "updated_at", "resolved_at", "urgency"]),
    sort_order: str = Query("desc", enum=["asc", "desc"]),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: AsyncSession = Depends(get_db),
):
    base_query = select(Issue).options(
        selectinload(Issue.blockers),
        selectinload(Issue.blocking),
        selectinload(Issue.attachments),
        selectinload(Issue.comments),
    )

    conditions = []

    if query:
        conditions.append(
            or_(
                Issue.title.contains(query),
                Issue.description.contains(query),
            )
        )

    if status and len(status) > 0:
        conditions.append(Issue.status.in_(status))

    if category:
        conditions.append(Issue.category == category)

    if urgency and len(urgency) > 0:
        conditions.append(Issue.urgency.in_(urgency))

    if impact and len(impact) > 0:
        conditions.append(Issue.impact.in_(impact))

    if assigned_to:
        conditions.append(Issue.assigned_to == assigned_to)

    if reporter:
        conditions.append(Issue.reporter == reporter)

    if priority_min is not None:
        conditions.append(Issue.priority_score >= priority_min)

    if priority_max is not None:
        conditions.append(Issue.priority_score <= priority_max)

    if created_from:
        try:
            from_dt = datetime.strptime(created_from, "%Y-%m-%d")
            conditions.append(Issue.created_at >= from_dt)
        except ValueError:
            pass

    if created_to:
        try:
            to_dt = datetime.strptime(created_to, "%Y-%m-%d") + timedelta(days=1)
            conditions.append(Issue.created_at < to_dt)
        except ValueError:
            pass

    if resolved_from:
        try:
            from_dt = datetime.strptime(resolved_from, "%Y-%m-%d")
            conditions.append(Issue.resolved_at >= from_dt)
        except ValueError:
            pass

    if resolved_to:
        try:
            to_dt = datetime.strptime(resolved_to, "%Y-%m-%d") + timedelta(days=1)
            conditions.append(Issue.resolved_at < to_dt)
        except ValueError:
            pass

    if conditions:
        base_query = base_query.where(and_(*conditions))

    count_query = select(func.count()).select_from(base_query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar_one()

    sort_column = {
        "priority_score": Issue.priority_score,
        "created_at": Issue.created_at,
        "updated_at": Issue.updated_at,
        "resolved_at": Issue.resolved_at,
        "urgency": Issue.urgency,
    }[sort_by]

    if sort_order == "desc":
        sort_column = sort_column.desc()
    else:
        sort_column = sort_column.asc()

    final_query = base_query.order_by(sort_column).offset(skip).limit(limit)
    result = await db.execute(final_query)
    issues = result.scalars().unique().all()

    if has_blockers is not None:
        if has_blockers:
            issues = [i for i in issues if len(i.blockers) > 0]
            total = len(issues)
        else:
            issues = [i for i in issues if len(i.blockers) == 0]
            total = len(issues)

    if has_attachments is not None:
        if has_attachments:
            issues = [i for i in issues if len(i.attachments) > 0]
            total = len(issues)
        else:
            issues = [i for i in issues if len(i.attachments) == 0]
            total = len(issues)

    if has_comments is not None:
        if has_comments:
            issues = [i for i in issues if len(i.comments) > 0]
            total = len(issues)
        else:
            issues = [i for i in issues if len(i.comments) == 0]
            total = len(issues)

    if tags and len(tags) > 0:
        issues = [
            i for i in issues
            if any(tag in (i.tags or []) for tag in tags)
        ]
        total = len(issues)

    return IssueListResponse(
        items=[IssueResponse.model_validate(i) for i in issues],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/quick")
async def quick_search(
    q: str = Query(..., description="搜索关键词"),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    query = select(Issue).options(
        selectinload(Issue.blockers),
    ).where(
        or_(
            Issue.title.contains(q),
            Issue.description.contains(q),
            Issue.id == int(q) if q.isdigit() else False,
        ),
        ~Issue.status.in_([IssueStatus.CLOSED]),
    ).order_by(
        Issue.priority_score.desc(),
        Issue.updated_at.desc(),
    ).limit(limit)

    result = await db.execute(query)
    issues = result.scalars().unique().all()

    return {
        "query": q,
        "results": [
            {
                "id": i.id,
                "title": i.title,
                "status": i.status,
                "priority_score": i.priority_score,
                "urgency": i.urgency,
                "has_blockers": len(i.blockers) > 0,
            }
            for i in issues
        ],
        "count": len(issues),
    }


@router.get("/filters")
async def get_available_filters(
    db: AsyncSession = Depends(get_db),
):
    statuses = [
        {"value": "pending", "label": "待处理"},
        {"value": "in_progress", "label": "进行中"},
        {"value": "blocked", "label": "阻塞中"},
        {"value": "resolved", "label": "已解决"},
        {"value": "closed", "label": "已关闭"},
    ]

    urgencies = [
        {"value": "low", "label": "低"},
        {"value": "medium", "label": "中"},
        {"value": "high", "label": "高"},
        {"value": "critical", "label": "紧急"},
    ]

    impacts = [
        {"value": "individual", "label": "个人"},
        {"value": "team", "label": "团队"},
        {"value": "project", "label": "项目"},
        {"value": "organization", "label": "组织"},
    ]

    categories_result = await db.execute(
        select(Issue.category).where(Issue.category.isnot(None)).group_by(Issue.category)
    )
    categories = [row[0] for row in categories_result.all()]

    assignees_result = await db.execute(
        select(Issue.assigned_to).where(Issue.assigned_to.isnot(None)).group_by(Issue.assigned_to)
    )
    assignees = [row[0] for row in assignees_result.all()]

    reporters_result = await db.execute(
        select(Issue.reporter).where(Issue.reporter.isnot(None)).group_by(Issue.reporter)
    )
    reporters = [row[0] for row in reporters_result.all()]

    all_tags = set()
    tags_result = await db.execute(select(Issue.tags).where(Issue.tags.isnot(None)))
    for row in tags_result.all():
        if row[0]:
            all_tags.update(row[0])

    return {
        "statuses": statuses,
        "urgencies": urgencies,
        "impacts": impacts,
        "categories": categories,
        "assignees": assignees,
        "reporters": reporters,
        "tags": sorted(list(all_tags)),
    }
