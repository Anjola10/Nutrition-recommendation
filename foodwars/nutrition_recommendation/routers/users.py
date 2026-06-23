from __future__ import annotations

import json
from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from pathlib import Path

from fastapi.templating import Jinja2Templates
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload
from starlette.concurrency import run_in_threadpool

from auth import get_current_user
from database import SessionLocal, get_db
from models import Food, MealRecommendation, ProgressLog, User, UserProfile
from schemas import LogExerciseBody, LogMealBody, LogWeightBody, ProfileCreate
from services import health_calculator, hybrid, progress
from services.health_calculator import bmi_category

router = APIRouter(prefix="/user", tags=["user"])
_TPL = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(_TPL))


def _food_dict(f: Food) -> dict[str, Any]:
    return {
        "id": f.id,
        "name": f.name,
        "description": f.description,
        "calories": f.calories,
        "protein_g": f.protein_g,
        "carbs_g": f.carbs_g,
        "fat_g": f.fat_g,
        "fiber_g": f.fiber_g,
        "tags": f.tags,
        "meal_type": f.meal_type,
        "ingredients": f.ingredients,
        "recipe_steps": f.recipe_steps,
    }


def _serialize_recommendations(raw: dict[str, Any]) -> dict[str, Any]:
    if raw.get("error"):
        return raw
    meals = {}
    for mt, rows in (raw.get("meals_by_type") or {}).items():
        meals[mt] = []
        for r in rows:
            meals[mt].append(
                {
                    "food_id": r["food_id"],
                    "content_score": r["content_score"],
                    "cf_score": r["cf_score"],
                    "hybrid_score": r["hybrid_score"],
                    "meal_type": r["meal_type"],
                    "food": _food_dict(r["food"]),
                }
            )
    ex_list = []
    for item in raw.get("exercises") or []:
        ex = item["exercise"]
        ex_list.append(
            {
                "exercise_id": ex.id,
                "score": item["score"],
                "exercise": {
                    "id": ex.id,
                    "name": ex.name,
                    "description": ex.description,
                    "category": ex.category,
                    "calories_burned_per_hour": ex.calories_burned_per_hour,
                    "difficulty": ex.difficulty,
                    "muscle_groups": ex.muscle_groups,
                    "sets_reps": ex.sets_reps,
                    "instructions": ex.instructions,
                },
            }
        )
    return {
        "meals_by_type": meals,
        "exercises": ex_list,
        "bmi": raw.get("bmi"),
        "tdee": raw.get("tdee"),
        "dcr": raw.get("dcr"),
    }


def _run_hybrid_worker(user_id: int) -> dict[str, Any]:
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return {"error": "User not found"}
        return hybrid.run_hybrid_for_user(db, user)
    finally:
        db.close()


def _refresh_recommendations(db: Session, user: User) -> None:
    hybrid.run_hybrid_for_user(db, user)


@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role == "admin":
        return RedirectResponse("/admin", status_code=status.HTTP_303_SEE_OTHER)
    prof = user.profile
    if not prof:
        return RedirectResponse("/user/profile?new=1", status_code=status.HTTP_303_SEE_OTHER)
    cat = bmi_category(prof.bmi) if prof.bmi else None
    today = date.today()
    today_consumed = (
        db.query(func.coalesce(func.sum(ProgressLog.calories_consumed), 0.0))
        .filter(ProgressLog.user_id == user.id, ProgressLog.log_date == today)
        .scalar()
    )
    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "user": user,
            "profile": prof,
            "bmi_category": cat,
            "today_consumed": float(today_consumed or 0),
        },
    )


@router.get("/recommendations")
async def get_recommendations(user: User = Depends(get_current_user)):
    if user.role != "user":
        raise HTTPException(403, "Users only")
    if not user.profile or user.profile.dcr is None:
        return JSONResponse({"error": "Complete your profile first"}, status_code=400)
    raw = await run_in_threadpool(_run_hybrid_worker, user.id)
    return JSONResponse(_serialize_recommendations(raw))


@router.get("/profile", response_class=HTMLResponse)
async def profile_page(request: Request, user: User = Depends(get_current_user)):
    if user.role == "admin":
        return RedirectResponse("/admin", status_code=status.HTTP_303_SEE_OTHER)
    allergy_tokens: list[str] = []
    if user.profile and user.profile.allergies:
        allergy_tokens = [x.strip() for x in user.profile.allergies.split(",") if x.strip()]
    return templates.TemplateResponse(
        request,
        "profile.html",
        {
            "user": user,
            "profile": user.profile,
            "error": None,
            "allergy_tokens": allergy_tokens,
        },
    )


@router.post("/profile")
async def profile_create(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    age: int = Form(...),
    gender: str = Form(...),
    weight_kg: float = Form(...),
    height_cm: float = Form(...),
    activity_level: str = Form(...),
    dietary_preference: str = Form(...),
    health_goal: str = Form(...),
    allergies: str = Form(""),
):
    if user.role != "user":
        raise HTTPException(403)
    try:
        body = ProfileCreate(
            age=age,
            gender=gender,
            weight_kg=weight_kg,
            height_cm=height_cm,
            activity_level=activity_level,
            dietary_preference=dietary_preference,
            health_goal=health_goal,
            allergies=allergies or None,
        )
    except Exception as e:
        allergy_tokens: list[str] = []
        if user.profile and user.profile.allergies:
            allergy_tokens = [x.strip() for x in user.profile.allergies.split(",") if x.strip()]
        return templates.TemplateResponse(
            request,
            "profile.html",
            {
                "user": user,
                "profile": user.profile,
                "error": str(e),
                "allergy_tokens": allergy_tokens,
            },
            status_code=400,
        )
    bmi, tdee, dcr = health_calculator.compute_profile_metrics(
        body.weight_kg,
        body.height_cm,
        body.age,
        body.gender,
        body.activity_level,
        body.health_goal,
    )
    if user.profile:
        p = user.profile
        p.age = body.age
        p.gender = body.gender
        p.weight_kg = body.weight_kg
        p.height_cm = body.height_cm
        p.activity_level = body.activity_level
        p.dietary_preference = body.dietary_preference
        p.health_goal = body.health_goal
        p.allergies = body.allergies
        p.bmi = bmi
        p.tdee = tdee
        p.dcr = dcr
    else:
        p = UserProfile(
            user_id=user.id,
            age=body.age,
            gender=body.gender,
            weight_kg=body.weight_kg,
            height_cm=body.height_cm,
            activity_level=body.activity_level,
            dietary_preference=body.dietary_preference,
            health_goal=body.health_goal,
            allergies=body.allergies,
            bmi=bmi,
            tdee=tdee,
            dcr=dcr,
        )
        db.add(p)
    db.commit()
    _refresh_recommendations(db, user)
    return RedirectResponse("/user/dashboard", status_code=status.HTTP_303_SEE_OTHER)


@router.put("/profile")
async def profile_update_json(body: ProfileCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role != "user":
        raise HTTPException(403)
    bmi, tdee, dcr = health_calculator.compute_profile_metrics(
        body.weight_kg,
        body.height_cm,
        body.age,
        body.gender,
        body.activity_level,
        body.health_goal,
    )
    if not user.profile:
        raise HTTPException(400, "Create profile first")
    p = user.profile
    p.age = body.age
    p.gender = body.gender
    p.weight_kg = body.weight_kg
    p.height_cm = body.height_cm
    p.activity_level = body.activity_level
    p.dietary_preference = body.dietary_preference
    p.health_goal = body.health_goal
    p.allergies = body.allergies
    p.bmi = bmi
    p.tdee = tdee
    p.dcr = dcr
    db.commit()
    _refresh_recommendations(db, user)
    return {"ok": True, "bmi": bmi, "tdee": tdee, "dcr": dcr}


@router.get("/results", response_class=HTMLResponse)
async def results_page(request: Request, user: User = Depends(get_current_user)):
    db = SessionLocal()
    try:
        meals = (
            db.query(MealRecommendation)
            .options(joinedload(MealRecommendation.food))
            .filter(MealRecommendation.user_id == user.id)
            .all()
        )
        by_type: dict[str, list] = {}
        for m in meals:
            by_type.setdefault(m.meal_type, []).append(m)
        has_any = any(by_type.values())
        return templates.TemplateResponse(
            request,
            "results.html",
            {"user": user, "meals_by_type": by_type, "has_any": has_any},
        )
    finally:
        db.close()


@router.post("/progress/log-meal")
async def log_meal_route(body: LogMealBody, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    progress.log_meal(db, user.id, body.log_date, body.food_id, body.calories_consumed)
    return {"ok": True}


@router.post("/progress/log-exercise")
async def log_exercise_route(body: LogExerciseBody, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    progress.log_exercise(db, user.id, body.log_date, body.exercise_id, body.duration_minutes)
    return {"ok": True}


@router.post("/progress/log-weight")
async def log_weight_route(body: LogWeightBody, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    progress.log_weight(db, user.id, body.log_date, body.weight_kg)
    return {"ok": True}


@router.get("/progress", response_class=HTMLResponse)
async def progress_page(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    prof = user.profile
    dcr = float(prof.dcr) if prof and prof.dcr else None
    w = float(prof.weight_kg) if prof else None
    h = float(prof.height_cm) if prof else None
    payload = progress.build_progress_payload(db, user.id, dcr, w, h)
    return templates.TemplateResponse(
        request,
        "progress.html",
        {
            "user": user,
            "data": payload,
            "dcr": dcr,
            "progress_json": json.dumps(payload),
        },
    )
