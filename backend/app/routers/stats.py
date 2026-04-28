from typing import List, Optional
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.models import Issue, Blocker, TimelineEntry, IssueStatus


router = APIRouter(prefix="/stats", tags=["复盘统计"])


@router.get("/overview")
async def get_overview_stats(
    db: AsyncSession = Depends(get_db),
):
    total_result = await db.execute(select(func.count()).select_from(Issue))
    total = total_result.scalar_one()

    pending_result = await db.execute(
        select(func.count()).select_from(Issue).where(Issue.status == IssueStatus.PENDING)
    )
    pending = pending_result.scalar_one()

    in_progress_result = await db.execute(
        select(func.count()).select_from(Issue).where(Issue.status == IssueStatus.IN_PROGRESS)
    )
    in_progress = in_progress_result.scalar_one()

    blocked_result = await db.execute(
        select(func.count()).select_from(Issue).where(Issue.status == IssueStatus.BLOCKED)
    )
    blocked = blocked_result.scalar_one()

    resolved_result = await db.execute(
        select(func.count()).select_from(Issue).where(Issue.status == IssueStatus.RESOLVED)
    )
    resolved = resolved_result.scalar_one()

    closed_result = await db.execute(
        select(func.count()).select_from(Issue).where(Issue.status == IssueStatus.CLOSED)
    )
    closed = closed_result.scalar_one()

    critical_result = await db.execute(
        select(func.count()).select_from(Issue).where(
            Issue.urgency == "critical",
            ~Issue.status.in_([IssueStatus.RESOLVED, IssueStatus.CLOSED]),
        )
    )
    critical = critical_result.scalar_one()

    blocker_count_result = await db.execute(select(func.count()).select_from(Blocker))
    blocker_count = blocker_count_result.scalar_one()

    today = datetime.utcnow().date()
    today_start = datetime.combine(today, datetime.min.time())

    today_resolved_result = await db.execute(
        select(func.count()).select_from(Issue).where(
            Issue.status.in_([IssueStatus.RESOLVED, IssueStatus.CLOSED]),
            Issue.resolved_at >= today_start,
        )
    )
    today_resolved = today_resolved_result.scalar_one()

    total_actual_hours_result = await db.execute(
        select(func.sum(Issue.actual_hours)).select_from(Issue).where(
            Issue.actual_hours.isnot(None),
            Issue.status.in_([IssueStatus.RESOLVED, IssueStatus.CLOSED]),
        )
    )
    total_actual_hours = total_actual_hours_result.scalar_one() or 0

    total_estimated_hours_result = await db.execute(
        select(func.sum(Issue.estimated_hours)).select_from(Issue).where(
            Issue.estimated_hours.isnot(None),
            Issue.status.in_([IssueStatus.RESOLVED, IssueStatus.CLOSED]),
        )
    )
    total_estimated_hours = total_estimated_hours_result.scalar_one() or 0

    completion_rate = (resolved + closed) / total * 100 if total > 0 else 0
    avg_resolution_time = total_actual_hours / (resolved + closed) if (resolved + closed) > 0 else 0

    return {
        "total_issues": total,
        "by_status": {
            "pending": pending,
            "in_progress": in_progress,
            "blocked": blocked,
            "resolved": resolved,
            "closed": closed,
        },
        "critical_issues": critical,
        "blocker_relationships": blocker_count,
        "today_resolved": today_resolved,
        "completion_rate": round(completion_rate, 2),
        "avg_resolution_hours": round(avg_resolution_time, 2),
        "total_actual_hours": round(total_actual_hours, 2),
        "total_estimated_hours": round(total_estimated_hours, 2),
    }


@router.get("/weekly")
async def get_weekly_stats(
    weeks: int = Query(4, ge=1, le=12, description="统计最近 N 周"),
    db: AsyncSession = Depends(get_db),
):
    now = datetime.utcnow()
    start_date = now - timedelta(weeks=weeks)

    weeks_data = []
    for i in range(weeks):
        week_end = now - timedelta(weeks=i)
        week_start = week_end - timedelta(weeks=1)

        resolved_this_week_result = await db.execute(
            select(func.count()).select_from(Issue).where(
                Issue.status.in_([IssueStatus.RESOLVED, IssueStatus.CLOSED]),
                Issue.resolved_at >= week_start,
                Issue.resolved_at < week_end,
            )
        )
        resolved = resolved_this_week_result.scalar_one()

        created_this_week_result = await db.execute(
            select(func.count()).select_from(Issue).where(
                Issue.created_at >= week_start,
                Issue.created_at < week_end,
            )
        )
        created = created_this_week_result.scalar_one()

        hours_this_week_result = await db.execute(
            select(func.sum(Issue.actual_hours)).select_from(Issue).where(
                Issue.actual_hours.isnot(None),
                Issue.resolved_at >= week_start,
                Issue.resolved_at < week_end,
            )
        )
        hours = hours_this_week_result.scalar_one() or 0

        weeks_data.append({
            "week_number": i + 1,
            "start_date": week_start.date(),
            "end_date": week_end.date(),
            "issues_created": created,
            "issues_resolved": resolved,
            "total_hours_spent": round(hours, 2),
        })

    return {
        "period_weeks": weeks,
        "start_date": start_date.date(),
        "end_date": now.date(),
        "weekly_data": list(reversed(weeks_data)),
    }


@router.get("/monthly")
async def get_monthly_stats(
    months: int = Query(6, ge=1, le=24, description="统计最近 N 月"),
    db: AsyncSession = Depends(get_db),
):
    now = datetime.utcnow()
    start_date = now - timedelta(days=months * 30)

    months_data = []
    for i in range(months):
        month_end = now - timedelta(days=i * 30)
        month_start = month_end - timedelta(days=30)

        resolved_this_month_result = await db.execute(
            select(func.count()).select_from(Issue).where(
                Issue.status.in_([IssueStatus.RESOLVED, IssueStatus.CLOSED]),
                Issue.resolved_at >= month_start,
                Issue.resolved_at < month_end,
            )
        )
        resolved = resolved_this_month_result.scalar_one()

        created_this_month_result = await db.execute(
            select(func.count()).select_from(Issue).where(
                Issue.created_at >= month_start,
                Issue.created_at < month_end,
            )
        )
        created = created_this_month_result.scalar_one()

        hours_this_month_result = await db.execute(
            select(func.sum(Issue.actual_hours)).select_from(Issue).where(
                Issue.actual_hours.isnot(None),
                Issue.resolved_at >= month_start,
                Issue.resolved_at < month_end,
            )
        )
        hours = hours_this_month_result.scalar_one() or 0

        avg_hours = hours / resolved if resolved > 0 else 0

        months_data.append({
            "month_number": i + 1,
            "start_date": month_start.date(),
            "end_date": month_end.date(),
            "issues_created": created,
            "issues_resolved": resolved,
            "total_hours_spent": round(hours, 2),
            "avg_hours_per_issue": round(avg_hours, 2),
        })

    return {
        "period_months": months,
        "start_date": start_date.date(),
        "end_date": now.date(),
        "monthly_data": list(reversed(months_data)),
    }


@router.get("/categories")
async def get_category_stats(
    db: AsyncSession = Depends(get_db),
):
    category_query = select(
        Issue.category,
        func.count().label("count"),
        func.avg(Issue.priority_score).label("avg_priority"),
    ).where(
        Issue.category.isnot(None)
    ).group_by(Issue.category)

    result = await db.execute(category_query)
    categories = result.all()

    status_by_category = []
    for row in categories:
        category = row.category

        pending_result = await db.execute(
            select(func.count()).select_from(Issue).where(
                Issue.category == category,
                Issue.status == IssueStatus.PENDING,
            )
        )
        pending = pending_result.scalar_one()

        resolved_result = await db.execute(
            select(func.count()).select_from(Issue).where(
                Issue.category == category,
                Issue.status.in_([IssueStatus.RESOLVED, IssueStatus.CLOSED]),
            )
        )
        resolved = resolved_result.scalar_one()

        hours_result = await db.execute(
            select(func.avg(Issue.actual_hours)).select_from(Issue).where(
                Issue.category == category,
                Issue.actual_hours.isnot(None),
            )
        )
        avg_hours = hours_result.scalar_one() or 0

        status_by_category.append({
            "category": category,
            "total": row.count,
            "pending": pending,
            "resolved": resolved,
            "avg_priority": round(row.avg_priority, 2),
            "avg_resolution_hours": round(avg_hours, 2),
        })

    return {
        "categories": status_by_category,
    }


@router.get("/time-distribution")
async def get_time_distribution(
    weeks: int = Query(8, ge=1, le=24),
    db: AsyncSession = Depends(get_db),
):
    now = datetime.utcnow()
    start_date = now - timedelta(weeks=weeks)

    hour_buckets = {
        "under_1": 0,
        "1_to_4": 0,
        "4_to_8": 0,
        "8_to_24": 0,
        "over_24": 0,
    }

    issues_result = await db.execute(
        select(Issue).where(
            Issue.actual_hours.isnot(None),
            Issue.status.in_([IssueStatus.RESOLVED, IssueStatus.CLOSED]),
            Issue.resolved_at >= start_date,
        )
    )
    issues = issues_result.scalars().all()

    for issue in issues:
        hours = issue.actual_hours
        if hours < 1:
            hour_buckets["under_1"] += 1
        elif hours < 4:
            hour_buckets["1_to_4"] += 1
        elif hours < 8:
            hour_buckets["4_to_8"] += 1
        elif hours < 24:
            hour_buckets["8_to_24"] += 1
        else:
            hour_buckets["over_24"] += 1

    total = len(issues)
    distribution = []
    for bucket, count in hour_buckets.items():
        percentage = (count / total * 100) if total > 0 else 0
        distribution.append({
            "bucket": bucket,
            "count": count,
            "percentage": round(percentage, 2),
        })

    return {
        "period_weeks": weeks,
        "total_issues_analyzed": total,
        "time_distribution": distribution,
    }


@router.get("/urgency-impact-analysis")
async def get_urgency_impact_analysis(
    db: AsyncSession = Depends(get_db),
):
    urgency_result = await db.execute(
        select(Issue.urgency, func.count().label("count")).group_by(Issue.urgency)
    )
    urgency_stats = {}
    for row in urgency_result.all():
        urgency_stats[row.urgency] = row.count

    impact_result = await db.execute(
        select(Issue.impact, func.count().label("count")).group_by(Issue.impact)
    )
    impact_stats = {}
    for row in impact_result.all():
        impact_stats[row.impact] = row.count

    matrix_result = await db.execute(
        select(
            Issue.urgency,
            Issue.impact,
            func.count().label("count"),
            func.avg(Issue.priority_score).label("avg_priority"),
        ).group_by(Issue.urgency, Issue.impact)
    )

    matrix = []
    for row in matrix_result.all():
        matrix.append({
            "urgency": row.urgency,
            "impact": row.impact,
            "count": row.count,
            "avg_priority": round(row.avg_priority, 2) if row.avg_priority else 0,
        })

    return {
        "by_urgency": urgency_stats,
        "by_impact": impact_stats,
        "urgency_impact_matrix": matrix,
    }
