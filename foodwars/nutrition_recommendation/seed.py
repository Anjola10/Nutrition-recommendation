"""
Seed database: admin, foods/exercises from CSV, synthetic CF files, sample users.
Run from project root: python seed.py
"""
from __future__ import annotations

import csv
import random
from pathlib import Path

from sqlalchemy.orm import Session

import models  # noqa: F401 — register metadata
from auth import hash_password
from database import Base, SessionLocal, engine
from models import Exercise, Food, User, UserProfile
from services import collaborative
from services.health_calculator import compute_profile_metrics

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"


GOALS = ["lose_weight", "maintain_weight", "gain_muscle", "improve_fitness"]
DIETS = ["no_restriction", "vegetarian", "vegan", "pescatarian", "gluten_free", "dairy_free"]
ACTIVITIES = ["sedentary", "lightly_active", "moderately_active", "very_active", "extra_active"]

N_CF_USERS = 80
N_INTERACTIONS = 1000


def _clear_db(db: Session) -> None:
    from models import ExerciseRecommendation, MealRecommendation, ProgressLog

    db.query(MealRecommendation).delete()
    db.query(ExerciseRecommendation).delete()
    db.query(ProgressLog).delete()
    db.query(UserProfile).delete()
    db.query(Food).delete()
    db.query(Exercise).delete()
    db.query(User).delete()
    db.commit()


def _load_foods(db: Session) -> None:
    path = DATA_DIR / "foods.csv"
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            db.add(
                Food(
                    name=row["name"].strip(),
                    description=row.get("description", "").strip(),
                    calories=float(row["calories"]),
                    protein_g=float(row["protein_g"]),
                    carbs_g=float(row["carbs_g"]),
                    fat_g=float(row["fat_g"]),
                    fiber_g=float(row["fiber_g"]),
                    tags=row.get("tags", "").strip(),
                    meal_type=row["meal_type"].strip(),
                    ingredients=_food_ingredients(row["name"].strip(), row["meal_type"].strip()),
                    recipe_steps=_food_recipe_steps(row["name"].strip(), row["meal_type"].strip()),
                )
            )
    db.commit()


def _load_exercises(db: Session) -> None:
    path = DATA_DIR / "exercises.csv"
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            db.add(
                Exercise(
                    name=row["name"].strip(),
                    description=row.get("description", "").strip(),
                    category=row["category"].strip(),
                    calories_burned_per_hour=float(row["calories_burned_per_hour"]),
                    difficulty=row["difficulty"].strip(),
                    muscle_groups=row.get("muscle_groups", "").strip(),
                    sets_reps=_exercise_sets_reps(row["category"].strip(), row["difficulty"].strip()),
                    instructions=_exercise_instructions(row["name"].strip(), row["category"].strip()),
                )
            )
    db.commit()


def _food_ingredients(name: str, meal_type: str) -> str:
    base = {
        "breakfast": "main ingredient, fresh fruit or vegetables, herbs, and a light seasoning",
        "lunch": "main ingredient, greens or grains, aromatics, and a balanced sauce or dressing",
        "dinner": "main ingredient, vegetables, herbs, and a finishing garnish",
        "snack": "small serving ingredients, optional nuts or fruit, and a light seasoning",
    }.get(meal_type, "main ingredient, vegetables, herbs, and seasoning")
    return f"{name}: {base}"


def _food_recipe_steps(name: str, meal_type: str) -> str:
    steps = {
        "breakfast": [
            f"Prep the ingredients for {name}.",
            "Cook or assemble gently until warm and ready to serve.",
            "Finish with the suggested toppings or garnish.",
        ],
        "lunch": [
            f"Prepare the main base for {name}.",
            "Cook the grains, protein, or vegetables until tender.",
            "Combine, season, and plate with a fresh side.",
        ],
        "dinner": [
            f"Gather the ingredients for {name}.",
            "Cook the main components until flavorful and fully done.",
            "Serve hot with vegetables, herbs, or a light sauce.",
        ],
        "snack": [
            f"Prepare a small portion of {name}.",
            "Keep the prep quick and light.",
            "Serve immediately as a simple snack or side.",
        ],
    }.get(
        meal_type,
        [
            f"Prepare the ingredients for {name}.",
            "Cook or assemble to taste.",
            "Serve fresh and enjoy.",
        ],
    )
    return "\n".join(f"{idx + 1}. {step}" for idx, step in enumerate(steps))


def _exercise_sets_reps(category: str, difficulty: str) -> str:
    if category == "strength":
        if difficulty == "beginner":
            return "2-3 sets x 8-10 reps"
        if difficulty == "intermediate":
            return "3-4 sets x 10-12 reps"
        return "4-5 sets x 6-8 reps"
    if category == "cardio":
        if difficulty == "beginner":
            return "15-20 minutes steady pace or 2 x 5 min intervals"
        if difficulty == "intermediate":
            return "20-30 minutes steady pace or 4 x 4 min intervals"
        return "25-40 minutes intervals or 8 x 1 min hard efforts"
    if category == "flexibility":
        return "2-4 rounds x 30-45 sec holds"
    return "2-4 rounds x 20-30 sec each side"


def _exercise_instructions(name: str, category: str) -> str:
    steps = {
        "cardio": [
            f"Warm up before starting {name}.",
            "Keep a steady rhythm and maintain good posture.",
            "Cool down and stretch when finished.",
        ],
        "strength": [
            f"Set up for {name} with controlled form.",
            "Move through each repetition without rushing.",
            "Rest briefly between sets and keep breathing steady.",
        ],
        "flexibility": [
            f"Ease into {name} without bouncing.",
            "Hold each position calmly and breathe deeply.",
            "Repeat on both sides where needed.",
        ],
        "balance": [
            f"Find a stable position for {name}.",
            "Move slowly and focus on control.",
            "Reset between rounds if you lose balance.",
        ],
    }.get(
        category,
        [
            f"Follow the form cues for {name}.",
            "Move with control and stay consistent.",
            "Stop if you feel pain or dizziness.",
        ],
    )
    return "\n".join(f"{idx + 1}. {step}" for idx, step in enumerate(steps))


def _animal_heavy(tags: str, name: str) -> bool:
    blob = f"{tags} {name}".lower()
    for w in (
        "chicken",
        "beef",
        "pork",
        "fish",
        "turkey",
        "meat",
        "salmon",
        "tilapia",
        "tuna",
        "shrimp",
        "catfish",
        "goat",
        "assorted",
        "egg",
        "whey",
        "dairy",
        "yogurt",
        "cheese",
    ):
        if w in blob:
            return True
    return False


def _simulated_rating(goal: str, diet: str, food: Food) -> int:
    tags = (food.tags or "").lower()
    name = food.name.lower()
    score = random.randint(2, 4)

    if goal == "lose_weight" and food.calories < 380 and food.fiber_g >= 4:
        score += 1
    if goal == "gain_muscle" and food.protein_g >= 18:
        score += 1
    if goal == "improve_fitness" and 300 <= food.calories <= 550:
        score += 1

    if diet == "vegan" and not _animal_heavy(tags, name):
        score += 1
    elif diet == "vegetarian" and "chicken" not in tags and "beef" not in tags and "fish" not in tags:
        if "egg" not in tags and "whey" not in tags:
            score += 1
        elif "egg" in tags:
            score += 0
    elif diet == "pescatarian" and ("fish" in tags or "pescatarian" in tags or "seafood" in tags):
        score += 1

    if "nigerian" in tags:
        score += 1

    return max(1, min(5, score))


def _write_cf_files(db: Session) -> None:
    foods = db.query(Food).order_by(Food.id).all()
    food_by_id = {f.id: f for f in foods}
    food_ids = list(food_by_id.keys())
    if not food_ids:
        return

    cf_profiles: list[dict] = []
    random.seed(42)
    for uid in range(1, N_CF_USERS + 1):
        cf_profiles.append(
            {
                "user_id": uid,
                "health_goal": random.choice(GOALS),
                "dietary_preference": random.choice(DIETS),
                "activity_level": random.choice(ACTIVITIES),
            }
        )

    interactions_path = DATA_DIR / "user_food_interactions.csv"
    train_path = DATA_DIR / "cf_train_users.csv"

    with train_path.open("w", newline="", encoding="utf-8") as tf:
        w = csv.DictWriter(
            tf,
            fieldnames=["user_id", "health_goal", "dietary_preference", "activity_level"],
        )
        w.writeheader()
        w.writerows(cf_profiles)

    rows = []
    profile_by_id = {p["user_id"]: p for p in cf_profiles}
    for uid in range(1, N_CF_USERS + 1):
        for _ in range(3):
            fid = random.choice(food_ids)
            food = food_by_id.get(fid)
            if not food:
                continue
            pr = profile_by_id[uid]
            r = _simulated_rating(pr["health_goal"], pr["dietary_preference"], food)
            rows.append({"user_id": uid, "food_id": fid, "rating": r})
    for _ in range(N_INTERACTIONS - len(rows)):
        uid = random.randint(1, N_CF_USERS)
        fid = random.choice(food_ids)
        food = food_by_id.get(fid)
        if not food:
            continue
        pr = profile_by_id[uid]
        r = _simulated_rating(pr["health_goal"], pr["dietary_preference"], food)
        rows.append({"user_id": uid, "food_id": fid, "rating": r})

    with interactions_path.open("w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=["user_id", "food_id", "rating"])
        wr.writeheader()
        wr.writerows(rows)

    collaborative.invalidate_cf_cache()


def _create_admin(db: Session) -> None:
    if db.query(User).filter(User.email == "admin@nutritionsystem.com").first():
        return
    u = User(
        full_name="System Admin",
        email="admin@nutritionsystem.com",
        password_hash=hash_password("admin123"),
        role="admin",
    )
    db.add(u)
    db.commit()


def _sample_users(db: Session) -> None:
    combos = [
        ("lose_weight", "no_restriction", "lightly_active", 32, "male", 88, 178),
        ("gain_muscle", "no_restriction", "very_active", 26, "male", 75, 182),
        ("maintain_weight", "vegetarian", "moderately_active", 29, "female", 62, 165),
        ("improve_fitness", "vegan", "moderately_active", 24, "female", 58, 160),
        ("lose_weight", "pescatarian", "sedentary", 41, "female", 82, 162),
        ("gain_muscle", "no_restriction", "extra_active", 22, "male", 70, 175),
        ("maintain_weight", "gluten_free", "lightly_active", 35, "female", 68, 170),
        ("improve_fitness", "dairy_free", "very_active", 28, "male", 78, 180),
        ("lose_weight", "vegetarian", "moderately_active", 31, "female", 72, 168),
        ("gain_muscle", "no_restriction", "moderately_active", 27, "male", 82, 176),
        ("maintain_weight", "no_restriction", "sedentary", 45, "male", 92, 175),
        ("improve_fitness", "pescatarian", "lightly_active", 33, "female", 65, 158),
        ("lose_weight", "vegan", "very_active", 23, "female", 60, 163),
        ("gain_muscle", "dairy_free", "extra_active", 25, "male", 85, 185),
        ("maintain_weight", "vegetarian", "moderately_active", 38, "female", 70, 172),
        ("improve_fitness", "gluten_free", "moderately_active", 30, "male", 80, 178),
        ("lose_weight", "no_restriction", "very_active", 29, "male", 90, 182),
        ("gain_muscle", "pescatarian", "very_active", 26, "female", 64, 170),
        ("maintain_weight", "vegan", "lightly_active", 36, "female", 66, 164),
        ("improve_fitness", "no_restriction", "extra_active", 21, "male", 72, 176),
    ]
    for i, (goal, diet, act, age, gender, w, h) in enumerate(combos):
        email = f"user{i+1}@demo.com"
        if db.query(User).filter(User.email == email).first():
            continue
        user = User(
            full_name=f"Demo User {i+1}",
            email=email,
            password_hash=hash_password("user123"),
            role="user",
        )
        db.add(user)
        db.flush()
        bmi, tdee, dcr = compute_profile_metrics(w, h, age, gender, act, goal)
        db.add(
            UserProfile(
                user_id=user.id,
                age=age,
                gender=gender,
                weight_kg=w,
                height_cm=h,
                activity_level=act,
                dietary_preference=diet,
                health_goal=goal,
                allergies="none",
                bmi=bmi,
                tdee=tdee,
                dcr=dcr,
            )
        )
    db.commit()


def main() -> None:
    print("Seeding (clear DB, load CSVs, write CF files, hash passwords with PBKDF2)…")
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        _clear_db(db)
        _load_foods(db)
        _load_exercises(db)
        print("Writing collaborative-filtering CSVs (no extra DB round-trips per row)…")
        _write_cf_files(db)
        print("Creating admin + demo users…")
        _create_admin(db)
        _sample_users(db)
        print("Seed complete. Admin: admin@nutritionsystem.com / admin123")
        print("Demo users: user1@demo.com .. user20@demo.com / user123")
    finally:
        db.close()


if __name__ == "__main__":
    main()
