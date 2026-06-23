"""
Hybrid meal scores: weighted blend of content-based and collaborative signals.
Persists recommendations to the database.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from models import Exercise, ExerciseRecommendation, Food, MealRecommendation, User, UserProfile
from services import content_based, collaborative


def run_hybrid_for_user(db: Session, user: User) -> dict[str, Any]:
    profile = db.query(UserProfile).filter(UserProfile.user_id == user.id).first()
    if not profile or profile.dcr is None:
        return {"meals_by_type": {}, "exercises": [], "error": "Profile incomplete"}

    foods = db.query(Food).all()
    exercises = db.query(Exercise).all()

    content_rows = content_based.recommend_meals_content(foods, profile, float(profile.dcr))
    content_by_food = {r["food_id"]: r["score"] for r in content_rows}

    food_ids = sorted(content_by_food.keys())
    if not food_ids:
        cf_list = []
    else:
        cf_list = collaborative.predict_food_scores(profile, food_ids)
    cf_by_food = {fid: sc for fid, sc in cf_list}

    c_vals = [content_by_food.get(fid, 0.0) for fid in food_ids]
    cf_vals = [cf_by_food.get(fid, 0.0) for fid in food_ids]
    c_norm = content_based.min_max_norm(c_vals)
    cf_norm_list = content_based.min_max_norm(cf_vals)
    cf_norm_map = {fid: cf_norm_list[i] for i, fid in enumerate(food_ids)}

    hybrid_rows: list[dict[str, Any]] = []
    for i, fid in enumerate(food_ids):
        c_sc = c_norm[i]
        cf_sc = cf_norm_map.get(fid, 0.0)
        hybrid = 0.6 * c_sc + 0.4 * cf_sc
        mt = next((f.meal_type for f in foods if f.id == fid), "snack")
        hybrid_rows.append(
            {
                "food_id": fid,
                "content_score": float(c_sc),
                "cf_score": float(cf_sc),
                "hybrid_score": float(hybrid),
                "meal_type": mt,
            }
        )

    hybrid_rows.sort(key=lambda x: x["hybrid_score"], reverse=True)

    meal_order = ["breakfast", "lunch", "dinner", "snack"]
    meals_by_type: dict[str, list[dict[str, Any]]] = {m: [] for m in meal_order}
    for row in hybrid_rows:
        mt = row["meal_type"]
        if mt in meals_by_type and len(meals_by_type[mt]) < 5:
            meals_by_type[mt].append(row)

    db.query(MealRecommendation).filter(MealRecommendation.user_id == user.id).delete()
    db.query(ExerciseRecommendation).filter(ExerciseRecommendation.user_id == user.id).delete()

    for mt in meal_order:
        for r in meals_by_type[mt]:
            db.add(
                MealRecommendation(
                    user_id=user.id,
                    food_id=r["food_id"],
                    content_score=r["content_score"],
                    cf_score=r["cf_score"],
                    hybrid_score=r["hybrid_score"],
                    meal_type=mt,
                )
            )

    ex_content = content_based.recommend_exercises_content(exercises, profile, top_n=5)
    for row in ex_content:
        db.add(
            ExerciseRecommendation(
                user_id=user.id,
                exercise_id=row["exercise_id"],
                hybrid_score=float(row["score"]),
            )
        )

    db.commit()

    ex_out = []
    for row in ex_content:
        ex = db.query(Exercise).filter(Exercise.id == row["exercise_id"]).first()
        if ex:
            ex_out.append({"exercise": ex, "score": row["score"]})

    meal_cards: dict[str, list[dict[str, Any]]] = {}
    for mt in meal_order:
        meal_cards[mt] = []
        for r in meals_by_type[mt]:
            food = db.query(Food).filter(Food.id == r["food_id"]).first()
            if food:
                meal_cards[mt].append({**r, "food": food})

    return {
        "meals_by_type": meal_cards,
        "exercises": ex_out,
        "bmi": profile.bmi,
        "tdee": profile.tdee,
        "dcr": profile.dcr,
    }
