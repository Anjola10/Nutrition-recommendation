from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from pathlib import Path

from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from auth import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    ADMIN_REGISTER_SECRET,
    COOKIE_NAME,
    create_access_token,
    hash_password,
    verify_password,
)
from database import get_db
from models import User

router = APIRouter(prefix="/auth", tags=["auth"])
_TPL = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(_TPL))


@router.post("/register")
async def register(
    request: Request,
    full_name: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    admin_code: str = Form(""),
    db: Session = Depends(get_db),
):
    if db.query(User).filter(User.email == email).first():
        return templates.TemplateResponse(
            request,
            "register.html",
            {"error": "Email already registered", "form": {"full_name": full_name, "email": email}},
            status_code=400,
        )
    role = "user"
    if admin_code:
        if admin_code != ADMIN_REGISTER_SECRET:
            return templates.TemplateResponse(
                request,
                "register.html",
                {"error": "Invalid admin code", "form": {"full_name": full_name, "email": email}},
                status_code=403,
            )
        role = "admin"
    user = User(full_name=full_name, email=email, password_hash=hash_password(password), role=role)
    db.add(user)
    db.commit()
    dest = "/admin" if role == "admin" else "/user/profile?new=1"
    resp = RedirectResponse(url=dest, status_code=status.HTTP_303_SEE_OTHER)
    token = create_access_token(user.email, user.role)
    resp.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        max_age=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        samesite="lax",
    )
    return resp


@router.post("/login")
async def login(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(password, user.password_hash):
        return templates.TemplateResponse(
            request,
            "login.html",
            {"error": "Invalid email or password"},
            status_code=401,
        )
    dest = "/admin" if user.role == "admin" else "/user/dashboard"
    resp = RedirectResponse(url=dest, status_code=status.HTTP_303_SEE_OTHER)
    token = create_access_token(user.email, user.role)
    resp.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        max_age=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        samesite="lax",
    )
    return resp


@router.post("/logout")
async def logout():
    resp = RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    resp.delete_cookie(COOKIE_NAME)
    return resp
