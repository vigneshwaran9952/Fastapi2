from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from core.database import get_db
from core.config import settings
from guest import models, schemas
from fastapi.staticfiles import StaticFiles
from guest.utils import (
    is_email_well_formed,
    check_limit,
    update_usage,
    get_llm_response
)
import time

router = APIRouter(tags=["Guest User"])

# -----------------------------
# 1️⃣ Validate Email
# -----------------------------
@router.post("/validate-email/")
def validate_email(data: schemas.ValidateEmailSchema,
                   db: Session = Depends(get_db)):

    email = data.email

    if not is_email_well_formed(email):
        raise HTTPException(status_code=400,
                            detail="Invalid email")

    user_data = check_limit(email)

    existing = db.query(models.GuestEmail)\
                 .filter_by(email=email).first()

    if not existing:
        db.add(models.GuestEmail(email=email))
        db.commit()

    return {
        "status": "success",
        "is_valid": True,
        "user_type": "guest",
        "email": email,
        "usage_data": user_data
    }


# -----------------------------
# 2️⃣ Save Settings
# -----------------------------
@router.post("/save-settings/")
def save_settings(data: schemas.SaveSettingsSchema,
                  db: Session = Depends(get_db)):

    user = db.query(models.UserSettings)\
             .filter_by(email=data.email).first()

    if user:
        user.country = data.country
        user.sector = data.sector
    else:
        user = models.UserSettings(
            email=data.email,
            country=data.country,
            sector=data.sector
        )
        db.add(user)

    db.commit()

    return {
        "status": "success",
        "email": data.email,
        "country": data.country,
        "sector": data.sector,
        "saved_in_db": True,
        "new_entry": True
    }


# -----------------------------
# 3️⃣ Get Settings
# -----------------------------
@router.get("/get_settings/")
def get_settings(email: str,
                 db: Session = Depends(get_db)):

    user = db.query(models.UserSettings)\
             .filter_by(email=email).first()

    if not user:
        raise HTTPException(status_code=404,
                            detail="Settings not found")

    return {
        "success": True,
        "email": email,
        "settings": {
        "country": user.country,
        "sector": user.sector
    }
    }

# -----------------------------
# 4️⃣ Usage Limit
# -----------------------------
@router.get("/usage-limit/")
def get_usage_limit(email: str):

    user_data = check_limit(email)
    usage = user_data.get("usage_count", 0)

    response = {
        "status":"success",
        "usage_count": usage,
        "max_questions": settings.MAX_QUESTIONS,
        "remaining_questions":
            max(0, settings.MAX_QUESTIONS - usage),
        "limit_reached":
            usage >= settings.MAX_QUESTIONS
    }

    if usage >= settings.MAX_QUESTIONS and user_data.get("first_use_timestamp"):
        remaining = settings.COOLDOWN_HOURS - (
            time.time() -
            user_data["first_use_timestamp"]
        )
        if remaining > 0:
            response["cooldown_remaining_Hours"] = int(remaining)

    return response


# -----------------------------
# 5️⃣ Send Message
# -----------------------------
@router.post("/send-message/")
def send_message(data: schemas.SendMessageSchema,
                 db: Session = Depends(get_db)):

    user = db.query(models.UserSettings)\
             .filter_by(email=data.email).first()

    if not user:
        raise HTTPException(status_code=404,
                            detail="User settings not found")

    user_data = check_limit(data.email)

    if user_data.get("usage_count", 0) >= settings.MAX_QUESTIONS:
        raise HTTPException(status_code=429,
                            detail="Usage limit reached")

    answer = get_llm_response(
        data.question,
        user.country,
        user.sector
    )

    update_usage(data.email)

    return {
        "status": "success",
        "answer": answer
    }


# -----------------------------
# 6️⃣ Config
# -----------------------------
@router.get("/config/")
def get_config():
    allowed_sectors = [
        "Banking",
        "Finance",
        "Environment",
        "Healthcare"
    ]

    return {
        "status": "success",
        "countries": settings.COUNTRIES,
        "sectors": allowed_sectors,
        "max_questions": settings.MAX_QUESTIONS,
        "cooldown_hours": settings.COOLDOWN_SECONDS / 3600
    }


# -----------------------------
# 7️⃣ Features
# -----------------------------
@router.get("/features/")
def get_features():
    return {
        "status": "success",
        "features": [
            {"id": 1, "title": "Global Access"},
            {"id": 2, "title": "Chat History"},
            {"id": 3, "title": "Expert Mode"},
        ]
    }


# -----------------------------
# 8️⃣ Login Redirect
# -----------------------------
@router.post("/login-redirect/")
def login_redirect(data: schemas.LoginRedirectSchema):

    if not is_email_well_formed(data.email):
        raise HTTPException(status_code=400,
                            detail="Invalid email")

    return {
        "status": "success",
        "message":"Redirecting to login portal...",
        "redirect_url": "/login",
        "email":data.email
    }