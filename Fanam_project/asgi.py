"""
ASGI entry point for Fanam Guard - FastAPI version
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from Fanam_project.urls import api_router
import os

app = FastAPI(
    title="Fanam Guard API",
    version="1.0.0"
)

# ===============================
# CORS
# ===============================

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Change in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ===============================
# INCLUDE ROUTES
# ===============================

app.include_router(api_router)

# ===============================
# MEDIA FILE SERVING
# ===============================

MEDIA_DIR = "data"

if not os.path.exists(MEDIA_DIR):
    os.makedirs(MEDIA_DIR)

app.mount("/data", StaticFiles(directory=MEDIA_DIR), name="media")


# ===============================
# CREATE TABLES (IMPORTANT)
# ===============================

from core.database import Base, engine
import business.models
import guest.models

Base.metadata.create_all(bind=engine)
# ===============================
# FOR AZURE (optional)
# ===============================

application = app