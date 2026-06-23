"""
Progress summaries: daily totals and weekly aggregates for charts and stats.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import Any

from sqlalchemy.orm import Session

from models import Exercise, Food, ProgressLog, UserProfile


def log_meal(
    db: Session,
    user_id: int,
    log_date: date,
    food_id: int,
    calories_override: float | None,
) -> ProgressLog:
    food = db.query(Food).filter(Food.id == food_id).first()
    cal = calories_override if calories_override is not None else (food.calories if food else 0.0)
    row = ProgressLog(
        user_id=user_id,
        log_date=log_date,
        food_id=food_id,
        exercise_id=None,
        calories_consumed=cal,
        calories_burned=None,
        weight_kg=None,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def log_exercise(
    db: Session,
    user_id: int,
    log_date: date,
    exercise_id: int,
    duration_minutes: float,
) -> ProgressLog:
    ex = db.query(Exercise).filter(Exercise.id == exercise_id).first()
    per_h = ex.calories_burned_per_hour if ex else 0.0
    burned = per_h * (duration_minutes / 60.0)
    row = ProgressLog(
        user_id=user_id,
        log_date=log_date,
        food_id=None,
        exercise_id=exercise_id,
        calories_consumed=None,
        calories_burned=burned,
        weight_kg=None,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def log_weight(db: Session, user_id: int, log_date: date, weight_kg: float) -> ProgressLog:
    row = ProgressLog(
        user_id=user_id,
        log_date=log_date,
        food_id=None,
        exercise_id=None,
        calories_consumed=None,
        calories_burned=None,
        weight_kg=weight_kg,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _daily_totals(logs: list[ProgressLog]) -> tuple[dict[date, dict[str, float]], dict[date, float]]:
    by_day: dict[date, dict[str, float]] = defaultdict(lambda: {"consumed": 0.0, "burned": 0.0})
    weights: dict[date, float] = {}
    for lg in logs:
        if lg.calories_consumed is not None:
            by_day[lg.log_date]["consumed"] += float(lg.calories_consumed)
        if lg.calories_burned is not None:
            by_day[lg.log_date]["burned"] += float(lg.calories_burned)
        if lg.weight_kg is not None:
            weights[lg.log_date] = float(lg.weight_kg)
    return by_day, weights


def build_progress_payload(
    db: Session,
    user_id: int,
    dcr: float | None,
    profile_weight: float | None,
    profile_height_cm: float | None,
) -> dict[str, Any]:
    logs = (
        db.query(ProgressLog)
        .filter(ProgressLog.user_id == user_id)
        .order_by(ProgressLog.log_date.asc())
        .all()
    )
    by_day, weights = _daily_totals(logs)

    today = date.today()
    start_week = today - timedelta(days=6)
    week_days = [start_week + timedelta(days=i) for i in range(7)]

    calendar_marks = sorted({lg.log_date.isoformat() for lg in logs})

    daily_chart = []
    for d in week_days:
        c = by_day.get(d, {"consumed": 0.0, "burned": 0.0})
        daily_chart.append(
            {
                "date": d.isoformat(),
                "consumed": c["consumed"],
                "burned": c["burned"],
                "dcr": float(dcr) if dcr else 0.0,
                "net": c["consumed"] - c["burned"],
                "surplus_deficit": c["consumed"] - (float(dcr) if dcr else 0.0),
            }
        )

    weight_series = [{"date": k.isoformat(), "weight": v} for k, v in sorted(weights.items())]

    consumed_sum = sum(by_day.get(d, {"consumed": 0})["consumed"] for d in week_days)
    burned_sum = sum(by_day.get(d, {"consumed": 0, "burned": 0})["burned"] for d in week_days)
    n_days = max(1, len([d for d in week_days if d in by_day or any(lg.log_date == d for lg in logs)]))
    # simpler: avg over 7 days
    avg_in = consumed_sum / 7.0
    avg_burned = burned_sum / 7.0
    avg_net = avg_in - avg_burned

    # BMI from latest weight log or profile
    latest_w = None
    if weights:
        latest_d = max(weights.keys())
        latest_w = weights[latest_d]
    elif profile_weight:
        latest_w = profile_weight

    bmi = None
    if latest_w and profile_height_cm:
        h = profile_height_cm / 100.0
        bmi = latest_w / (h * h)

    return {
        "calendar_marks": calendar_marks,
        "daily_chart": daily_chart,
        "weight_series": weight_series,
        "weekly": {
            "avg_calories_consumed": avg_in,
            "avg_calories_burned": avg_burned,
            "avg_net_calories": avg_net,
            "current_bmi": bmi,
        },
    }
