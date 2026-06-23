"""
Health metrics derived from profile fields.
BMI uses metric formula; TDEE uses Mifflin-St Jeor; DCR adjusts TDEE by goal.
"""


def bmi_category(bmi: float) -> str:
    if bmi < 18.5:
        return "underweight"
    if bmi < 25:
        return "normal"
    if bmi < 30:
        return "overweight"
    return "obese"


def compute_bmi(weight_kg: float, height_cm: float) -> float:
    height_m = height_cm / 100.0
    return weight_kg / (height_m**2)


def _activity_multiplier(activity_level: str) -> float:
    return {
        "sedentary": 1.2,
        "lightly_active": 1.375,
        "moderately_active": 1.55,
        "very_active": 1.725,
        "extra_active": 1.9,
    }[activity_level]


def compute_bmr(weight_kg: float, height_cm: float, age: int, gender: str) -> float:
    base = (10 * weight_kg) + (6.25 * height_cm) - (5 * age)
    return base + 5 if gender == "male" else base - 161


def compute_tdee(weight_kg: float, height_cm: float, age: int, gender: str, activity_level: str) -> float:
    bmr = compute_bmr(weight_kg, height_cm, age, gender)
    return bmr * _activity_multiplier(activity_level)


def compute_dcr(tdee: float, health_goal: str) -> float:
    if health_goal == "lose_weight":
        return tdee - 500
    if health_goal == "gain_muscle":
        return tdee + 300
    return tdee


def compute_profile_metrics(
    weight_kg: float,
    height_cm: float,
    age: int,
    gender: str,
    activity_level: str,
    health_goal: str,
) -> tuple[float, float, float]:
    bmi = compute_bmi(weight_kg, height_cm)
    tdee = compute_tdee(weight_kg, height_cm, age, gender, activity_level)
    dcr = compute_dcr(tdee, health_goal)
    return bmi, tdee, dcr
