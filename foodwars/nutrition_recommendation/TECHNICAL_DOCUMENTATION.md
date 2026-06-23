# Technical Documentation: Personalized Nutrition & Lifestyle Recommendation System

**Date Created:** April 30, 2026  
**Project:** Web-Based Personalized Nutrition & Lifestyle Recommendation System  
**Purpose:** This document provides comprehensive technical details for project documentation and defense.

---

## Question 1: Technologies Used (Frontend, Backend, Database)

### **Backend**
- **Framework:** FastAPI (Python 3.10+)
- **Server:** Uvicorn (ASGI)
- **Authentication:** JWT (python-jose with cryptography), PBKDF2-HMAC-SHA256 password hashing

### **Frontend**
- **HTML/CSS/JavaScript:** Vanilla HTML, CSS, JavaScript (no frameworks like React)
- **Templating:** Jinja2 (server-side template rendering)
- **Charting:** Chart.js (CDN-based for progress visualization)
- **UI Features:** Bootstrap-compatible responsive design with collapsible cards

### **Database**
- **Primary:** PostgreSQL (production environment)
- **Default:** SQLite (development/testing when DATABASE_URL not set)
- **ORM:** SQLAlchemy (Python)
- **Migrations:** Alembic (database versioning)

### **Key Libraries (ML/Data Science)**
- **scikit-learn:** TF-IDF Vectorizer, Cosine Similarity, TruncatedSVD
- **pandas:** CSV data handling, DataFrame operations
- **numpy:** Numerical operations, matrix operations

---

## Question 2: System Type - Hybrid Recommendation System

**Answer: YES, the system implements a HYBRID recommendation system.**

The system combines **both collaborative filtering AND content-based filtering** with an explicit hybrid score calculation. This is NOT rule-based logic exclusively; it incorporates ML techniques.

**Evidence:**
- **Database Model:** `MealRecommendation` table has three distinct score fields:
  - `content_score` (content-based)
  - `cf_score` (collaborative filtering)
  - `hybrid_score` (weighted combination)

- **Service File:** `services/hybrid.py` explicitly runs both algorithms and blends them.

---

## Question 3: Hybrid Implementation Details

### **3A: Collaborative Filtering Implementation**

**Algorithm:** TruncatedSVD (Matrix Factorization)

**Process:**
1. **Data Loading:** Reads `user_food_interactions.csv` containing (user_id, food_id, rating)
2. **Matrix Creation:** Builds user-item matrix (rows=users, columns=foods, values=ratings)
3. **SVD Decomposition:** Applies scikit-learn's `TruncatedSVD` with n_components=min(50, n_users-1, n_items-1)
4. **Profile Encoding:** Current user's profile (health_goal, dietary_preference, activity_level) is one-hot encoded
5. **Similarity Matching:** Uses cosine similarity to find closest training user
6. **Score Reconstruction:** 
   - Transforms nearest training user's ratings to latent space
   - Reconstructs predicted ratings for all foods
   - Min-max normalizes to [0, 1] range

**Code Location:** [`services/collaborative.py`](services/collaborative.py)

**Datasets Used:**
- `data/cf_train_users.csv`: 80 synthetic training user profiles with (user_id, health_goal, dietary_preference, activity_level)
- `data/user_food_interactions.csv`: 1000+ simulated user-food ratings

**New User Handling:** If user not in training data, defaults to 0.5 score; matches to closest training user by profile similarity.

---

### **3B: Content-Based Filtering Implementation**

**Algorithm:** TF-IDF with Cosine Similarity

**Process for Meals:**
1. **Food Feature Extraction:** Concatenates name + description + tags + meal_type into text blob
2. **Dietary Filtering:** Filters out foods violating user's dietary preference:
   - Vegan: removes all meat/fish/eggs/dairy
   - Vegetarian: removes meat/fish
   - Pescatarian: removes non-fish meat
   - Gluten-free: removes wheat/bread/pasta
   - Dairy-free: removes milk/cheese/yogurt
3. **Allergy Filtering:** Removes foods containing user-specified allergens (nuts, dairy, gluten, shellfish, eggs, soy)
4. **Calorie Budgeting:** Keeps only foods within per-meal DCR budget:
   - Breakfast: 25% of DCR
   - Lunch: 35% of DCR
   - Dinner: 30% of DCR
   - Snack: 10% of DCR
5. **User Preference Text:** Generates text blob from goal + diet + activity level + specific keywords:
   - "lose_weight" → adds "low_carb", "high_fiber", "low_fat", "lean", "vegetables"
   - "gain_muscle" → adds "high_protein", "high_calorie", "protein", "strength"
   - "improve_fitness" → adds "cardio", "strength", "endurance"
6. **TF-IDF Vectorization:** Fits TfidfVectorizer (stop_words='english', min_df=1) on corpus (food blobs + user blob)
7. **Cosine Similarity:** Computes similarity between user vector and each food vector
8. **Ranking:** Sorts by meal_type then by score descending

**Process for Exercises:**
1. **Goal Mapping:**
   - "lose_weight" → prefers "cardio"
   - "gain_muscle" → prefers "strength"
   - "improve_fitness" → accepts both "cardio" and "strength"
   - Others → "flexibility", "balance"
2. **Activity Mapping:** Maps activity_level to allowed difficulty:
   - sedentary → beginner
   - lightly_active → beginner, intermediate
   - moderately_active → intermediate
   - very_active → intermediate, advanced
   - extra_active → advanced
3. **Scoring:** score = (category_match ? 1.0 : 0.0) + (difficulty_match ? 1.0 : 0.0) + 0.001 × calories_burned_per_hour
4. **Top-N Selection:** Returns top 5 exercises

**Code Location:** [`services/content_based.py`](services/content_based.py)

---

### **3C: Hybrid Combination Formula & Method**

**Weighting Formula:**
```
hybrid_score = 0.6 × content_score_normalized + 0.4 × cf_score_normalized
```

**Normalization:** Both scores are independently min-max normalized to [0, 1] before weighting.

**Implementation:**
1. Content-based scores generated for all food candidates
2. Collaborative filtering scores generated for same candidates
3. Both score lists normalized separately (handles different scales)
4. Weighted combination: 60% content-based + 40% collaborative
5. Final ranking by hybrid_score descending

**Rationale:** 
- 60% content-based weights user's explicit preferences (diet, allergies, goal) heavily
- 40% collaborative filters based on similar users' preferences
- Balances personalization with social/behavioral signals

**Code Location:** [`services/hybrid.py` lines 23-34](services/hybrid.py)

---

## Question 4: Not Applicable
Since the system IS hybrid (not rule-based), this question does not apply.

---

## Question 5: BMI and TDEE Calculations - YES, Included

### **Formulas Used:**

**BMI (Body Mass Index):**
```
BMI = weight_kg / (height_m)²
where height_m = height_cm / 100
```

**BMR (Basal Metabolic Rate) - Mifflin-St Jeor Equation:**
```
For Males:   BMR = (10 × weight_kg) + (6.25 × height_cm) - (5 × age) + 5
For Females: BMR = (10 × weight_kg) + (6.25 × height_cm) - (5 × age) - 161
```

**TDEE (Total Daily Energy Expenditure):**
```
TDEE = BMR × Activity Multiplier

Activity Multipliers:
- Sedentary (little/no exercise):     1.2
- Lightly Active (1-3 days/week):     1.375
- Moderately Active (3-5 days/week):  1.55
- Very Active (6-7 days/week):        1.725
- Extra Active (physical job/2x/day):  1.9
```

**DCR (Daily Calorie Recommendation) - Goal-Adjusted:**
```
For Lose Weight:  DCR = TDEE - 500 (500 kcal deficit)
For Gain Muscle:  DCR = TDEE + 300 (300 kcal surplus)
For Others:       DCR = TDEE (maintenance)
```

**BMI Categories:**
- Underweight: BMI < 18.5
- Normal: 18.5 ≤ BMI < 25
- Overweight: 25 ≤ BMI < 30
- Obese: BMI ≥ 30

**Code Location:** [`services/health_calculator.py`](services/health_calculator.py)

**Storage:** Computed and stored in `UserProfile` table:
- `bmi` (float)
- `tdee` (float)
- `dcr` (float)

**Recalculation:** BMI/TDEE/DCR are recomputed whenever user updates their profile.

---

## Question 6: Dataset Used - YES, Multiple

### **6A: Food Dataset**

**File:** `data/foods.csv`

**Scope:** ~40-50 foods (loaded from CSV during seeding)

**Features per food:**
- `name` (text): Food name
- `description` (text): Short description
- `calories` (float): kcal per serving
- `protein_g` (float): Grams of protein
- `carbs_g` (float): Grams of carbohydrates
- `fat_g` (float): Grams of fat
- `fiber_g` (float): Grams of dietary fiber
- `tags` (text): Comma-separated categories (e.g., "vegetarian", "high-protein", "nigerian")
- `meal_type` (string): breakfast, lunch, dinner, or snack

**Food Categories Represented:**
- Nigerian dishes (Jollof Rice, Egusi Soup, Moi Moi, Pounded Yam, Ofada Rice, etc.)
- Western meals (Grilled Chicken Salad, Tuna Sandwich, Brown Rice and Beans)
- Dietary variants (vegan, vegetarian, pescatarian, gluten-free options)
- Macro-focused (high-protein, high-fiber, low-calorie)

---

### **6B: Exercise Dataset**

**File:** `data/exercises.csv`

**Scope:** ~20-30 exercises

**Features per exercise:**
- `name` (text): Exercise name
- `description` (text): Short description
- `category` (string): cardio, strength, flexibility, or balance
- `calories_burned_per_hour` (float): kcal burned per 60 minutes
- `difficulty` (string): beginner, intermediate, or advanced
- `muscle_groups` (text): Comma-separated target areas (e.g., "chest, triceps")

---

### **6C: Collaborative Filtering Datasets**

**Training Data: `data/cf_train_users.csv`**
- 80 synthetic user profiles
- Fields: user_id, health_goal, dietary_preference, activity_level
- Generated during `seed.py` execution

**Interactions Data: `data/user_food_interactions.csv`**
- 1000+ synthetic ratings
- Fields: user_id (1-80), food_id, rating (1-5 scale)
- Simulated ratings based on user goals/preferences matching food attributes
- Generated during `seed.py` execution

**Rating Simulation Logic:**
- Base score: random integer 2-4
- Bonuses applied based on goal + food match:
  - "lose_weight" goal + low-calorie food (< 380 kcal) + high fiber (≥ 4g) → +1
  - "gain_muscle" goal + high protein (≥ 18g) → +1
  - "improve_fitness" goal + moderate calories (300-550 kcal) → +1
  - Vegan user + vegan food → +1
  - Vegetarian user + vegetarian food → +1
  - Pescatarian user + fish food → +1
  - Nigerian cuisine tags → +1 (for cultural preference)
- Final rating clamped to [1, 5]

**Why Synthetic Data:** No real user-food interaction data was collected; training data is synthetically generated for demonstration and algorithm validation.

---

## Question 7: Machine Learning Models - Partially

**Answer: No pre-trained models are stored. ML techniques are used in-memory during runtime.**

### **ML Techniques Used:**
1. **TruncatedSVD** (scikit-learn): Matrix factorization for collaborative filtering
   - Fitted at runtime on user-item matrix
   - Not pre-trained or persisted
   - Refitted each time recommendations are generated

2. **TF-IDF Vectorizer** (scikit-learn): Text feature extraction for content-based
   - Fitted at runtime on food text corpus
   - Not persisted
   - Created fresh for each recommendation run

3. **Cosine Similarity** (scikit-learn): Distance metric for both algorithms

### **No Pre-Trained Models:**
- No `.pkl`, `.joblib`, or `.h5` files in the project
- No pickle-serialized models loaded at startup
- All models are dynamically created and destroyed per request

---

## Question 8: ML Libraries Used - YES

**scikit-learn:**
- `TruncatedSVD`: Matrix factorization (collaborative filtering)
- `TfidfVectorizer`: Text feature extraction (content-based)
- `cosine_similarity`: Distance metric for recommendations

**pandas:**
- `read_csv()`: Load food/exercise/interaction data
- `DataFrame.pivot_table()`: Build user-item matrix
- Data aggregation and manipulation

**numpy:**
- `ndarray`: Array operations
- `argmax()`: Find best matching user
- `min()`, `max()`: Min-max normalization
- Linear algebra operations for SVD

**Python Standard Library:**
- `csv`: Read/write CSV files
- `pathlib`: File path handling
- `random`: Generate synthetic ratings
- `collections.defaultdict`: Aggregate daily totals

---

## Question 9: Main Modules of the System

### **Core Application Modules:**

1. **`main.py`** — FastAPI app initialization, static file serving, login/register page routing

2. **`models.py`** — SQLAlchemy ORM models:
   - User, UserProfile, Food, Exercise, MealRecommendation, ExerciseRecommendation, ProgressLog

3. **`database.py`** — Database engine setup, session management (PostgreSQL or SQLite)

4. **`auth.py`** — JWT token handling, password hashing (PBKDF2), get_current_user dependency

5. **`schemas.py`** — Pydantic validation schemas for requests/responses

6. **`seed.py`** — Database initialization, load CSVs, generate synthetic CF data, create demo users

### **Recommendation Engine (Services):**

7. **`services/health_calculator.py`**
   - `compute_bmi()` — Calculate BMI
   - `compute_bmr()` — Calculate basal metabolic rate (Mifflin-St Jeor)
   - `compute_tdee()` — Calculate total daily energy expenditure
   - `compute_dcr()` — Calculate goal-adjusted daily calories
   - `bmi_category()` — Classify BMI range

8. **`services/collaborative.py`**
   - `predict_food_scores()` — TruncatedSVD-based collaborative filtering
   - `_encode_profile()` — One-hot encode user profile
   - `_load_interactions_matrix()` — Build and fit SVD model
   - Caching mechanism for training data

9. **`services/content_based.py`**
   - `recommend_meals_content()` — TF-IDF based meal recommendations
   - `recommend_exercises_content()` — Rule-based exercise recommendations
   - Dietary preference checking (vegan, vegetarian, etc.)
   - Allergy checking
   - Calorie budgeting per meal type

10. **`services/hybrid.py`**
    - `run_hybrid_for_user()` — Main orchestrator
    - Calls both CF and content-based
    - Combines scores with 0.6/0.4 weighting
    - Persists results to database

11. **`services/progress.py`**
    - `log_meal()` — Record food consumption
    - `log_exercise()` — Record exercise with duration
    - `log_weight()` — Record weight entry
    - `build_progress_payload()` — Generate weekly stats and charts

### **API Routes:**

12. **`routers/auth.py`**
    - POST `/auth/register` — User registration
    - POST `/auth/login` — User login
    - POST `/auth/logout` — Logout

13. **`routers/users.py`**
    - GET `/user/dashboard` — User dashboard HTML page
    - GET `/user/recommendations` — JSON API for recommendations
    - POST `/user/profile` — Create/update health profile
    - POST `/user/log-meal` — Log food consumption
    - POST `/user/log-exercise` — Log exercise
    - POST `/user/log-weight` — Log weight
    - GET `/user/progress` — Retrieve progress stats

14. **`routers/admin.py`**
    - GET `/admin/dashboard` — Admin panel HTML
    - CRUD operations for foods/exercises/users
    - Statistics and analytics

### **Frontend:**

15. **`templates/` (Jinja2 HTML)**
    - `base.html` — Layout template
    - `login.html`, `register.html` — Auth pages
    - `dashboard.html` — Main user dashboard
    - `profile.html` — Profile management
    - `progress.html` — Progress charts
    - `admin_*.html` — Admin management pages

16. **`static/`**
    - `style.css` — Styling
    - `script.js` — Client-side interactivity

---

## Question 10: System Outputs for Users

### **For Regular Users:**

1. **Dashboard Display**
   - Personalized meal recommendations (5 per meal type: breakfast/lunch/dinner/snack)
   - Each meal card shows:
     - Food name and description
     - Nutritional info: calories, protein, carbs, fat, fiber
     - Match score (hybrid score as 0-100% bar)
     - Content score and CF score components (for transparency)
   - Exercise recommendations (top 5)
     - Exercise name, description, difficulty, category
     - Calories burned per hour
     - Muscle groups targeted
     - Match score

2. **Health Metrics Display**
   - BMI and BMI category (underweight/normal/overweight/obese)
   - TDEE (daily calorie needs)
   - DCR (daily calorie recommendation based on goal)

3. **Progress Tracking**
   - Weekly calorie consumption chart (actual vs. recommended)
   - Weight trend chart
   - Daily calories consumed/burned breakdown
   - Surplus/deficit analysis
   - Logged meals and exercises timeline

4. **Profile Management**
   - Health metrics input form
   - Dietary preference selector
   - Health goal selector
   - Activity level selector
   - Allergy checkbox list
   - Auto-recalculated BMI/TDEE/DCR on save

### **For Administrators:**

1. **Admin Dashboard**
   - User statistics (total users, recent registrations)
   - System statistics (recommendations generated, foods in system)
   - Recent meal recommendations across all users

2. **Food Management**
   - View all foods with nutritional data
   - Create new food entries
   - Edit existing foods
   - Delete foods

3. **Exercise Management**
   - View all exercises
   - Create new exercises
   - Edit exercises
   - Delete exercises

4. **User Management**
   - View all user accounts
   - Access user profiles
   - View user recommendations
   - Delete users

### **API Response Format**

**Recommendations JSON:**
```json
{
  "meals_by_type": {
    "breakfast": [
      {
        "food_id": 1,
        "food": { "id": 1, "name": "...", "calories": 320, ... },
        "content_score": 0.85,
        "cf_score": 0.72,
        "hybrid_score": 0.80,
        "meal_type": "breakfast"
      }
    ],
    "lunch": [...],
    "dinner": [...],
    "snack": [...]
  },
  "exercises": [
    {
      "exercise_id": 5,
      "score": 0.88,
      "exercise": { "id": 5, "name": "Running", "category": "cardio", ... }
    }
  ],
  "bmi": 22.5,
  "tdee": 2100.0,
  "dcr": 1800.0
}
```

**Progress JSON:**
```json
{
  "daily_chart": [
    {
      "date": "2026-04-24",
      "consumed": 1850,
      "burned": 450,
      "dcr": 1800,
      "net": 1400,
      "surplus_deficit": 50
    }
  ],
  "weight_series": [
    {"date": "2026-04-20", "weight": 72.5}
  ],
  "weekly_stats": {
    "avg_consumed": 1850,
    "avg_burned": 450,
    "avg_net": 1400,
    "bmi": 22.5,
    "bmi_category": "normal",
    "weight_change_kg": 0.5
  }
}
```

---

## Question 11: System Limitations

### **Current Limitations:**

1. **Synthetic Data Dependency**
   - Training data for collaborative filtering is synthetically generated
   - No real user preferences captured (CF limited by simulated ratings)
   - Real-world performance would improve with actual user interaction data

2. **Limited Collaborative Filtering for New Users**
   - New users must be matched to existing training profile
   - If no suitable match, defaults to 0.5 score
   - Cold-start problem not fully solved

3. **No Personalized Food Ratings**
   - Users cannot explicitly rate foods they consume
   - CF only matches users by demographics (goal/diet/activity)
   - Does not learn individual taste preferences

4. **Simple Exercise Recommendation**
   - Exercise recommendations are rule-based, not hybrid
   - No collaborative exercise filtering
   - Only 5 exercises returned (hardcoded)

5. **Static Calorie Budgeting**
   - Per-meal calorie distribution fixed (25%-35%-30%-10%)
   - No user customization of meal splits
   - Assumes standard meal pattern

6. **Text-Based Matching for Allergies/Diet**
   - Relies on keyword matching in food tags/name/description
   - No structured allergen database
   - May miss foods or false positives with mistagged foods

7. **No Dynamic Adjustment Over Time**
   - System doesn't learn from user behavior across multiple logins
   - Each recommendation run independent
   - No feedback loop to improve future recommendations

8. **Limited Dataset Size**
   - ~40-50 foods in CSV
   - ~20-30 exercises in CSV
   - May not cover diverse user preferences

9. **No Real-Time Updates**
   - Food/Exercise database static unless admin manually adds
   - No integration with external nutrition APIs

10. **No Meal Planning**
    - Recommendations are per-meal-type, not meal plans
    - No weekly meal plan generation
    - No shopping list generation

11. **No Macro-Tracking Over Time**
    - Progress logs track only calories consumed/burned
    - Does not track protein/carbs/fat consumption
    - Cannot optimize for specific macro targets

12. **No Nutrient Adequacy Assessment**
    - Recommends foods for calorie/goal match
    - Does not check if recommendations meet micronutrient needs (vitamins, minerals)
    - No nutritional completeness validation

13. **Security Considerations**
    - Passwords use PBKDF2 (not bcrypt/argon2)
    - JWT tokens stored in httpOnly cookies (good) but no refresh token rotation
    - No rate limiting on API endpoints
    - No input sanitization for admin uploads

14. **Scalability**
    - TruncatedSVD refitted per request (slow with large user base)
    - TF-IDF vectorizer recreated per request
    - No caching of recommendations
    - Would need optimization for production scale (1000s+ users)

15. **No Explanations**
    - System generates recommendations but doesn't explain WHY
    - Users don't understand which factors led to score
    - Transparency lacking for trust-building

---

## Question 12: System Classification

### **DEFINITIVE CLASSIFICATION: "Hybrid ML System with Rule-Based Components"**

**This is NOT a pure rule-based prototype—it IS a working hybrid ML system.**

### **Evidence for Hybrid ML Classification:**

1. ✅ **Implements both CF and content-based filtering** (algorithmic hybrid)
2. ✅ **Uses scikit-learn ML algorithms** (TruncatedSVD, TF-IDF, cosine similarity)
3. ✅ **Explicit hybrid score formula** (0.6/0.4 weighted combination)
4. ✅ **Persists component scores to database** (content_score, cf_score, hybrid_score)
5. ✅ **Dynamically adapts** based on user profile features (health goal, dietary preference, activity level)
6. ✅ **Loads and processes training data** (CF training profiles, interaction matrix)
7. ✅ **Matrix factorization decomposition** (TruncatedSVD reduces dimensionality)
8. ✅ **Vector space similarity** (TF-IDF creates semantic feature vectors)

### **Hybrid, Not Pure ML:**

- **Rule-based components included:**
  - Dietary preference filtering (deterministic rules for vegan/vegetarian/etc.)
  - Allergy filtering (keyword matching)
  - Calorie budgeting per meal type (fixed percentages)
  - Exercise recommendations (goal/activity mapping)
  - Exercise difficulty constraints

- **Why this is appropriate:**
  - Hard constraints (allergies, dietary restrictions) require rule-based logic
  - Calorie budgeting is deterministic business logic, not ML
  - Combines best of both: ML flexibility + rule-based reliability

### **Why NOT "Prototype with Future ML Integration":**

- ❌ Not a prototype—it's a complete, working system
- ❌ Not waiting for future ML—ML is already integrated and functional
- ❌ Collaborative filtering is implemented and running
- ❌ Content-based filtering uses ML (TF-IDF)
- ❌ Hybrid blending is active

### **Recommended Statement for Your Defense:**

> "This is a **hybrid recommendation system that combines collaborative filtering (TruncatedSVD matrix factorization) with content-based filtering (TF-IDF similarity)**, weighted 60/40 in a hybrid score formula. The system incorporates rule-based logic for hard constraints (allergies, dietary restrictions, calorie budgeting) but the core recommendation engine uses machine learning algorithms from scikit-learn. It is a fully functional hybrid ML system, not a prototype."

---

## Summary Table

| Question | Answer | Classification |
|----------|--------|-----------------|
| 1. Technologies | FastAPI (backend), HTML/CSS/JS (frontend), PostgreSQL/SQLite (DB), scikit-learn (ML) | Clear |
| 2. Hybrid System? | **YES** — explicit collaborative + content-based with hybrid score | ✅ Confirmed |
| 3. Hybrid Details | CF: TruncatedSVD; CB: TF-IDF + cosine; Formula: 0.6×CB + 0.4×CF | ✅ Detailed |
| 4. Rule-based? | N/A — not rule-based only | N/A |
| 5. BMI/TDEE? | **YES** — Mifflin-St Jeor formula, BMI, DCR included | ✅ Confirmed |
| 6. Dataset? | **YES** — Foods (~40), Exercises (~30), CF synthetic (80 users, 1000+ ratings) | ✅ Detailed |
| 7. ML Models? | No pre-trained; ML algorithms fitted at runtime (TruncatedSVD, TF-IDF) | ✅ Clarified |
| 8. ML Libraries? | **YES** — scikit-learn, pandas, numpy | ✅ Confirmed |
| 9. Main Modules | 16 core modules: app setup, ORM, auth, 5 services, 3 routers, 2 frontend layers | ✅ Detailed |
| 10. User Outputs | Dashboard with recommendations, health metrics, progress charts, admin panel | ✅ Detailed |
| 11. Limitations | Synthetic data, cold-start CF, text-based allergy matching, scalability concerns, no macro tracking | ✅ 15 listed |
| 12. Classification | **Hybrid ML System** (not prototype; not pure rule-based) | ✅ Definitive |

---

## Conclusion

Your system is a **fully-implemented hybrid recommendation system** that intelligently combines machine learning techniques (collaborative filtering via matrix factorization and content-based filtering via TF-IDF) with rule-based constraints for dietary and allergy management. The integration of BMI/TDEE/DCR calculations provides a data-driven health profiling layer, and the progress tracking with visualizations offers users actionable feedback.

**For your defense, emphasize:**
1. The presence of TWO distinct ML algorithms (CF + CB)
2. The explicit hybrid score formula and weighted combination
3. The use of scikit-learn for real ML techniques (not just heuristics)
4. The sophisticated health metric calculations
5. The layered approach: ML for personalization + rules for safety/constraints

This positions your project as a meaningful hybrid ML system rather than a simple prototype, demonstrating both technical depth and practical consideration of user needs.

---

**Document Version:** 1.0  
**Generated:** 2026-04-30  
**For:** Project Defense & Documentation
