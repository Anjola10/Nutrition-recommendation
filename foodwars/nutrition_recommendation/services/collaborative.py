"""
Collaborative filtering with TruncatedSVD on user–food ratings.
New users are matched to the closest training user by profile cosine similarity.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.decomposition import TruncatedSVD
from sklearn.metrics.pairwise import cosine_similarity

from models import UserProfile

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
INTERACTIONS_PATH = DATA_DIR / "user_food_interactions.csv"
TRAIN_USERS_PATH = DATA_DIR / "cf_train_users.csv"

GOALS = ["lose_weight", "maintain_weight", "gain_muscle", "improve_fitness"]
DIETS = ["no_restriction", "vegetarian", "vegan", "pescatarian", "gluten_free", "dairy_free"]
ACTIVITIES = ["sedentary", "lightly_active", "moderately_active", "very_active", "extra_active"]


def _encode_profile(health_goal: str, dietary: str, activity: str) -> np.ndarray:
    v = np.zeros(len(GOALS) + len(DIETS) + len(ACTIVITIES), dtype=float)
    if health_goal in GOALS:
        v[GOALS.index(health_goal)] = 1.0
    if dietary in DIETS:
        v[len(GOALS) + DIETS.index(dietary)] = 1.0
    if activity in ACTIVITIES:
        v[len(GOALS) + len(DIETS) + ACTIVITIES.index(activity)] = 1.0
    return v.reshape(1, -1)


def _load_train_profiles() -> tuple[pd.DataFrame, np.ndarray]:
    if not TRAIN_USERS_PATH.exists():
        return pd.DataFrame(), np.zeros((0, len(GOALS) + len(DIETS) + len(ACTIVITIES)))
    df = pd.read_csv(TRAIN_USERS_PATH)
    rows = []
    for _, r in df.iterrows():
        vec = _encode_profile(str(r["health_goal"]), str(r["dietary_preference"]), str(r["activity_level"]))
        rows.append(vec.flatten())
    mat = np.vstack(rows) if rows else np.zeros((0, len(GOALS) + len(DIETS) + len(ACTIVITIES)))
    return df, mat


def _load_interactions_matrix() -> tuple[pd.DataFrame, pd.DataFrame, TruncatedSVD | None]:
    """
    Build user-item matrix, fit TruncatedSVD. Returns pivot, interactions df, fitted svd.
    """
    if not INTERACTIONS_PATH.exists():
        empty = pd.DataFrame()
        return empty, empty, None
    inter = pd.read_csv(INTERACTIONS_PATH)
    if inter.empty:
        return pd.DataFrame(), inter, None
    pivot = inter.pivot_table(index="user_id", columns="food_id", values="rating", aggfunc="mean", fill_value=0)
    n_users, n_items = pivot.shape
    n_comp = min(50, n_users - 1, n_items - 1)
    if n_comp < 2:
        return pivot, inter, None
    svd = TruncatedSVD(n_components=n_comp, random_state=42)
    svd.fit(pivot.values)
    return pivot, inter, svd


_pivot_cache: pd.DataFrame | None = None
_svd_cache: TruncatedSVD | None = None
_train_users_df_cache: pd.DataFrame | None = None
_train_vecs_cache: np.ndarray | None = None


def _ensure_loaded():
    global _pivot_cache, _svd_cache, _train_users_df_cache, _train_vecs_cache
    if _pivot_cache is None:
        pivot, _inter, svd = _load_interactions_matrix()
        _pivot_cache = pivot
        _svd_cache = svd
    if _train_users_df_cache is None:
        df, mat = _load_train_profiles()
        _train_users_df_cache = df
        _train_vecs_cache = mat


def invalidate_cf_cache():
    global _pivot_cache, _svd_cache, _train_users_df_cache, _train_vecs_cache
    _pivot_cache = None
    _svd_cache = None
    _train_users_df_cache = None
    _train_vecs_cache = None


def predict_food_scores(profile: UserProfile, food_ids: list[int]) -> list[tuple[int, float]]:
    """
    1) Load interactions CSV and build pivot (users x foods).
    2) Fit TruncatedSVD on the matrix.
    3) Encode current profile; find nearest training user by cosine sim on profile vectors.
    4) Transform that user's rating row to latent space and reconstruct all item scores.
    5) Min-max normalize predicted ratings to [0, 1] for requested food_ids.
    """
    _ensure_loaded()
    pivot = _pivot_cache
    svd = _svd_cache
    train_df = _train_users_df_cache
    train_mat = _train_vecs_cache

    if pivot is None or pivot.empty or svd is None or train_df is None or train_mat is None or len(train_mat) == 0:
        return [(fid, 0.5) for fid in food_ids]

    user_vec = _encode_profile(profile.health_goal, profile.dietary_preference, profile.activity_level)
    sims = cosine_similarity(user_vec, train_mat).flatten()
    best_idx = int(np.argmax(sims))
    train_user_id = int(train_df.iloc[best_idx]["user_id"])

    if train_user_id not in pivot.index:
        return [(fid, 0.5) for fid in food_ids]

    row = pivot.loc[[train_user_id]].values
    latent = svd.transform(row)
    reconstructed = latent @ svd.components_
    scores = reconstructed.flatten()
    cols = list(pivot.columns)
    col_to_score = {int(cols[i]): float(scores[i]) for i in range(len(cols))}

    raw = [col_to_score.get(int(fid), 0.0) for fid in food_ids]
    arr = np.array(raw, dtype=float)
    lo, hi = arr.min(), arr.max()
    if hi - lo < 1e-9:
        norm = np.full_like(arr, 0.5)
    else:
        norm = (arr - lo) / (hi - lo)
    out = [(int(fid), float(norm[i])) for i, fid in enumerate(food_ids)]
    out.sort(key=lambda x: x[1], reverse=True)
    return out
