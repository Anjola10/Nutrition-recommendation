from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from auth import get_current_user
from database import get_db
from models import Exercise, Food, MealRecommendation, User
from schemas import ExerciseAdminCreate, FoodAdminCreate

router = APIRouter(prefix="/admin", tags=["admin"])
_TPL = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(_TPL))


def _admin_user(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin only")
    return user


@router.get("", response_class=HTMLResponse)
@router.get("/dashboard", response_class=HTMLResponse)
async def admin_dashboard(request: Request, db: Session = Depends(get_db), admin: User = Depends(_admin_user)):
    users_count = db.query(func.count(User.id)).scalar() or 0
    rec_count = db.query(func.count(MealRecommendation.id)).scalar() or 0
    foods_count = db.query(func.count(Food.id)).scalar() or 0
    ex_count = db.query(func.count(Exercise.id)).scalar() or 0
    return templates.TemplateResponse(
        request,
        "admin_dashboard.html",
        {
            "admin": admin,
            "users_count": users_count,
            "rec_count": rec_count,
            "foods_count": foods_count,
            "ex_count": ex_count,
        },
    )


@router.get("/users", response_class=HTMLResponse)
async def admin_users(request: Request, db: Session = Depends(get_db), admin: User = Depends(_admin_user)):
    rows = db.query(User).options(joinedload(User.profile)).order_by(User.created_at.desc()).all()
    return templates.TemplateResponse(
        request,
        "admin_users.html",
        {"admin": admin, "users": rows},
    )


@router.get("/foods", response_class=HTMLResponse)
async def admin_foods_page(request: Request, db: Session = Depends(get_db), admin: User = Depends(_admin_user)):
    foods = db.query(Food).order_by(Food.name).all()
    return templates.TemplateResponse(
        request,
        "admin_foods.html",
        {"admin": admin, "foods": foods},
    )


@router.post("/foods")
async def admin_foods_create(
    body: FoodAdminCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(_admin_user),
):
    f = Food(
        name=body.name,
        description=body.description or "",
        calories=body.calories,
        protein_g=body.protein_g,
        carbs_g=body.carbs_g,
        fat_g=body.fat_g,
        fiber_g=body.fiber_g,
        tags=body.tags or "",
        meal_type=body.meal_type,
        ingredients=body.ingredients or "",
        recipe_steps=body.recipe_steps or "",
    )
    db.add(f)
    db.commit()
    db.refresh(f)
    return {"ok": True, "id": f.id}


@router.put("/foods/{food_id}")
async def admin_foods_update(
    food_id: int,
    body: FoodAdminCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(_admin_user),
):
    f = db.query(Food).filter(Food.id == food_id).first()
    if not f:
        raise HTTPException(404)
    f.name = body.name
    f.description = body.description or ""
    f.calories = body.calories
    f.protein_g = body.protein_g
    f.carbs_g = body.carbs_g
    f.fat_g = body.fat_g
    f.fiber_g = body.fiber_g
    f.tags = body.tags or ""
    f.meal_type = body.meal_type
    f.ingredients = body.ingredients or ""
    f.recipe_steps = body.recipe_steps or ""
    db.commit()
    return {"ok": True}


@router.delete("/foods/{food_id}")
async def admin_foods_delete(food_id: int, db: Session = Depends(get_db), admin: User = Depends(_admin_user)):
    f = db.query(Food).filter(Food.id == food_id).first()
    if not f:
        raise HTTPException(404)
    db.delete(f)
    db.commit()
    return {"ok": True}


@router.get("/exercises", response_class=HTMLResponse)
async def admin_exercises_page(request: Request, db: Session = Depends(get_db), admin: User = Depends(_admin_user)):
    exercises = db.query(Exercise).order_by(Exercise.name).all()
    return templates.TemplateResponse(
        request,
        "admin_exercises.html",
        {"admin": admin, "exercises": exercises},
    )


@router.post("/exercises")
async def admin_exercises_create(
    body: ExerciseAdminCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(_admin_user),
):
    ex = Exercise(
        name=body.name,
        description=body.description or "",
        category=body.category,
        calories_burned_per_hour=body.calories_burned_per_hour,
        difficulty=body.difficulty,
        muscle_groups=body.muscle_groups or "",
        sets_reps=body.sets_reps or "",
        instructions=body.instructions or "",
    )
    db.add(ex)
    db.commit()
    db.refresh(ex)
    return {"ok": True, "id": ex.id}


@router.put("/exercises/{exercise_id}")
async def admin_exercises_update(
    exercise_id: int,
    body: ExerciseAdminCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(_admin_user),
):
    ex = db.query(Exercise).filter(Exercise.id == exercise_id).first()
    if not ex:
        raise HTTPException(404)
    ex.name = body.name
    ex.description = body.description or ""
    ex.category = body.category
    ex.calories_burned_per_hour = body.calories_burned_per_hour
    ex.difficulty = body.difficulty
    ex.muscle_groups = body.muscle_groups or ""
    ex.sets_reps = body.sets_reps or ""
    ex.instructions = body.instructions or ""
    db.commit()
    return {"ok": True}


@router.delete("/exercises/{exercise_id}")
async def admin_exercises_delete(
    exercise_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(_admin_user),
):
    ex = db.query(Exercise).filter(Exercise.id == exercise_id).first()
    if not ex:
        raise HTTPException(404)
    db.delete(ex)
    db.commit()
    return {"ok": True}


@router.get("/recommendations", response_class=HTMLResponse)
async def admin_recommendations(request: Request, db: Session = Depends(get_db), admin: User = Depends(_admin_user)):
    q = (
        db.query(MealRecommendation)
        .options(joinedload(MealRecommendation.user), joinedload(MealRecommendation.food))
        .order_by(MealRecommendation.created_at.desc())
        .limit(100)
        .all()
    )
    return templates.TemplateResponse(
        request,
        "admin_recommendations.html",
        {"admin": admin, "rows": q},
    )
