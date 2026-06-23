"""
Content-based recommendation for meals (TF-IDF + cosine similarity) and exercises (rules).
"""
from __future__ import annotations

import re
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from models import Exercise, Food, UserProfile

# --- Meal: dietary / allergy helpers ---

MEAT_KEYWORDS = (
    "beef",
    "pork",
    "lamb",
    "chicken",
    "turkey",
    "meat",
    "bacon",
    "sausage",
    "steak",
    "fish",
    "salmon",
    "tilapia",
    "tuna",
    "shrimp",
    "seafood",
    "catfish",
    "pepper soup",
    "goat",
    "assorted",
)
FISH_KEYWORDS = ("fish", "salmon", "tilapia", "tuna", "shrimp", "seafood", "catfish", "prawn", "crab")
EGG_KEYWORDS = ("egg", "eggs")
DAIRY_KEYWORDS = ("milk", "cheese", "yogurt", "butter", "cream", "dairy", "whey")
GLUTEN_KEYWORDS = ("wheat", "bread", "pasta", "gluten", "semolina", "flour")


def _norm_text(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").lower()).strip()


def _food_text_blob(food: Food) -> str:
    parts = [
        food.name,
        food.description or "",
        food.tags or "",
        food.meal_type or "",
        getattr(food, "ingredients", "") or "",
        getattr(food, "recipe_steps", "") or "",
    ]
    return " ".join(_norm_text(p) for p in parts)


def _violates_diet(food: Food, dietary: str) -> bool:
    blob = _food_text_blob(food)
    tags = {_norm_text(t) for t in (food.tags or "").split(",") if t.strip()}
    tags_l = " ".join(tags)

    if dietary == "vegan":
        if "vegan" in tags or "vegan" in tags_l:
            return False
        for w in MEAT_KEYWORDS + FISH_KEYWORDS + EGG_KEYWORDS + DAIRY_KEYWORDS:
            if w in blob:
                return True
        return False

    if dietary == "vegetarian":
        if "vegetarian" in tags or "vegan" in tags:
            return False
        for w in MEAT_KEYWORDS + FISH_KEYWORDS:
            if w in blob:
                return True
        return False

    if dietary == "pescatarian":
        if "pescatarian" in tags:
            return False
        meat_no_fish = tuple(k for k in MEAT_KEYWORDS if k not in FISH_KEYWORDS) + (
            "chicken",
            "beef",
            "pork",
            "goat",
        )
        for w in meat_no_fish:
            if w in blob and w not in FISH_KEYWORDS:
                return True
        return False

    if dietary == "gluten_free":
        if "gluten_free" in tags or "gluten-free" in blob:
            return False
        for w in GLUTEN_KEYWORDS:
            if w in blob:
                return True
        return False

    if dietary == "dairy_free":
        if "dairy_free" in tags:
            return False
        for w in DAIRY_KEYWORDS:
            if w in blob:
                return True
        return False

    return False


ALLERGY_MAP = {
    "nuts": ("nut", "almond", "groundnut", "peanut", "cashew", "walnut"),
    "dairy": DAIRY_KEYWORDS,
    "gluten": GLUTEN_KEYWORDS,
    "shellfish": ("shrimp", "prawn", "crab", "lobster", "shellfish"),
    "eggs": EGG_KEYWORDS,
    "soy": ("soy", "tofu", "tempeh", "edamame"),
}


def _violates_allergies(food: Food, allergies_csv: str | None) -> bool:
    if not allergies_csv:
        return False
    parts = {_norm_text(a) for a in allergies_csv.split(",") if a.strip()}
    if "none" in parts:
        return False
    blob = _food_text_blob(food)
    for key in parts:
        key = key.replace(" ", "_")
        if key not in ALLERGY_MAP:
            continue
        for w in ALLERGY_MAP[key]:
            if w in blob:
                return True
    return False


def _meal_calorie_budget(dcr: float, meal_type: str) -> float:
    frac = {"breakfast": 0.25, "lunch": 0.35, "dinner": 0.30, "snack": 0.10}[meal_type]
    return dcr * frac


def _user_preference_text(profile: UserProfile) -> str:
    goal = profile.health_goal
    diet = profile.dietary_preference
    chunks = [goal, diet, profile.activity_level]

    if goal == "lose_weight":
        chunks += ["low_carb", "high_fiber", "low_fat", "low calorie", "lean", "vegetables"]
    elif goal == "gain_muscle":
        chunks += ["high_protein", "high_calorie", "protein", "strength", "muscle"]
    elif goal == "improve_fitness":
        chunks += ["cardio", "strength", "endurance", "balanced"]
    else:
        chunks += ["balanced", "maintenance", "flexibility", "wellness"]

    if diet == "vegan":
        chunks += ["plant", "vegan", "legumes"]
    elif diet == "vegetarian":
        chunks += ["vegetarian", "plant", "dairy"]
    elif diet == "pescatarian":
        chunks += ["fish", "seafood", "vegetables"]

    return " ".join(chunks)


def recommend_meals_content(
    foods: list[Food],
    profile: UserProfile,
    dcr: float,
) -> list[dict[str, Any]]:
    """
    1) Load foods (caller passes DB list).
    2) Filter by dietary preference and allergies.
    3) Concatenate name+description+tags+meal_type per food.
    4) Build user preference string from goal/diet/macro hints.
    5) TF-IDF on corpus = all food blobs + user string; cosine user vs each food.
    7) Keep only foods with calories <= per-meal DCR budget for that meal_type.
    8) Return list of dicts with food_id, score, meal_type sorted desc within each meal_type.
    """
    filtered: list[Food] = []
    for f in foods:
        if _violates_diet(f, profile.dietary_preference):
            continue
        if _violates_allergies(f, profile.allergies):
            continue
        budget = _meal_calorie_budget(dcr, f.meal_type)
        if f.calories > budget:
            continue
        filtered.append(f)

    if not filtered:
        return []

    food_blobs = [_food_text_blob(f) for f in filtered]
    user_blob = _user_preference_text(profile)
    corpus = food_blobs + [user_blob]

    # Step 5–6: vectorize full corpus so user row shares vocabulary with foods
    vectorizer = TfidfVectorizer(stop_words="english", min_df=1)
    tfidf = vectorizer.fit_transform(corpus)
    user_vec = tfidf[-1]
    food_vecs = tfidf[:-1]
    sims = cosine_similarity(user_vec, food_vecs).flatten()

    out: list[dict[str, Any]] = []
    for food, score in zip(filtered, sims, strict=True):
        out.append({"food_id": food.id, "score": float(score), "meal_type": food.meal_type})

    meal_order = {"breakfast": 0, "lunch": 1, "dinner": 2, "snack": 3}
    out.sort(key=lambda x: (meal_order.get(x["meal_type"], 9), -x["score"]))
    # Within each meal_type, scores descending
    from collections import defaultdict

    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in out:
        buckets[row["meal_type"]].append(row)
    for k in buckets:
        buckets[k].sort(key=lambda r: r["score"], reverse=True)
    flat: list[dict[str, Any]] = []
    for mt in ["breakfast", "lunch", "dinner", "snack"]:
        flat.extend(buckets.get(mt, []))
    return flat


def _goal_categories(goal: str) -> set[str]:
    if goal == "lose_weight":
        return {"cardio"}
    if goal == "gain_muscle":
        return {"strength"}
    if goal == "improve_fitness":
        return {"cardio", "strength"}
    return {"flexibility", "balance"}


def _activity_difficulty_allowed(activity: str) -> set[str]:
    if activity == "sedentary":
        return {"beginner"}
    if activity == "lightly_active":
        return {"beginner", "intermediate"}
    if activity == "moderately_active":
        return {"intermediate"}
    if activity == "very_active":
        return {"intermediate", "advanced"}
    return {"advanced"}


def _body_size_bonus(profile: UserProfile, ex: Exercise) -> float:
    """Lightly bias recommendations toward sustainable options for larger body size."""
    bmi = float(profile.bmi or 0.0)
    weight = float(profile.weight_kg or 0.0)
    score = 0.0

    if bmi >= 30 or weight >= 95:
        if ex.category in {"cardio", "flexibility", "balance"}:
            score += 0.45
        if ex.difficulty == "beginner":
            score += 0.2
        if ex.difficulty == "advanced":
            score -= 0.25
    elif bmi >= 25 or weight >= 80:
        if ex.category == "cardio":
            score += 0.25
        if ex.difficulty == "advanced":
            score -= 0.1

    return score


def recommend_exercises_content(
    exercises: list[Exercise],
    profile: UserProfile,
    top_n: int = 5,
) -> list[dict[str, Any]]:
    """
    Map health_goal -> preferred categories; activity_level -> allowed difficulties.
    Score = category match (1) + difficulty match (1) + body-size bias, tie-break by calories_burned_per_hour.
    """
    want_cat = _goal_categories(profile.health_goal)
    allow_diff = _activity_difficulty_allowed(profile.activity_level)

    scored: list[tuple[float, Exercise]] = []
    for ex in exercises:
        cat_hit = 1.0 if ex.category in want_cat else 0.0
        diff_hit = 1.0 if ex.difficulty in allow_diff else 0.0
        score = cat_hit + diff_hit + _body_size_bonus(profile, ex) + 0.001 * (ex.calories_burned_per_hour or 0)
        scored.append((score, ex))

    scored.sort(key=lambda x: x[0], reverse=True)
    top = scored[:top_n]
    return [{"exercise_id": ex.id, "score": float(s)} for s, ex in top]


def min_max_norm(values: list[float]) -> list[float]:
    if not values:
        return []
    arr = np.array(values, dtype=float)
    lo, hi = arr.min(), arr.max()
    if hi - lo < 1e-9:
        return [0.5 for _ in values]
    return ((arr - lo) / (hi - lo)).tolist()
