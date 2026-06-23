from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator


class RegisterUser(BaseModel):
    full_name: str = Field(min_length=1, max_length=255)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class RegisterAdmin(RegisterUser):
    admin_code: str = Field(min_length=1)


class LoginBody(BaseModel):
    email: EmailStr
    password: str


class ProfileCreate(BaseModel):
    age: int = Field(ge=10, le=120)
    gender: str
    weight_kg: float = Field(gt=0, le=500)
    height_cm: float = Field(gt=50, le=280)
    activity_level: str
    dietary_preference: str
    health_goal: str
    allergies: Optional[str] = None

    @field_validator("gender")
    @classmethod
    def gender_ok(cls, v: str) -> str:
        allowed = {"male", "female"}
        if v.lower() not in allowed:
            raise ValueError("Gender must be male or female")
        return v.lower()

    @field_validator("activity_level")
    @classmethod
    def activity_ok(cls, v: str) -> str:
        allowed = {
            "sedentary",
            "lightly_active",
            "moderately_active",
            "very_active",
            "extra_active",
        }
        if v not in allowed:
            raise ValueError("Invalid activity level")
        return v

    @field_validator("dietary_preference")
    @classmethod
    def diet_ok(cls, v: str) -> str:
        allowed = {
            "no_restriction",
            "vegetarian",
            "vegan",
            "pescatarian",
            "gluten_free",
            "dairy_free",
        }
        if v not in allowed:
            raise ValueError("Invalid dietary preference")
        return v

    @field_validator("health_goal")
    @classmethod
    def goal_ok(cls, v: str) -> str:
        allowed = {
            "lose_weight",
            "maintain_weight",
            "gain_muscle",
            "improve_fitness",
        }
        if v not in allowed:
            raise ValueError("Invalid health goal")
        return v


class ProfileOut(BaseModel):
    age: int
    gender: str
    weight_kg: float
    height_cm: float
    activity_level: str
    dietary_preference: str
    health_goal: str
    allergies: Optional[str]
    bmi: Optional[float]
    tdee: Optional[float]
    dcr: Optional[float]

    class Config:
        from_attributes = True


class LogMealBody(BaseModel):
    log_date: date
    food_id: int
    calories_consumed: Optional[float] = None


class LogExerciseBody(BaseModel):
    log_date: date
    exercise_id: int
    duration_minutes: float = Field(default=60, gt=0, le=600)


class LogWeightBody(BaseModel):
    log_date: date
    weight_kg: float = Field(gt=0, le=500)


class FoodAdminCreate(BaseModel):
    name: str
    description: Optional[str] = ""
    calories: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fiber_g: float
    tags: Optional[str] = ""
    meal_type: str
    ingredients: Optional[str] = ""
    recipe_steps: Optional[str] = ""


class ExerciseAdminCreate(BaseModel):
    name: str
    description: Optional[str] = ""
    category: str
    calories_burned_per_hour: float
    difficulty: str
    muscle_groups: Optional[str] = ""
    sets_reps: Optional[str] = ""
    instructions: Optional[str] = ""
