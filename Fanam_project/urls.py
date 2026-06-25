"""
Fanam Project - FastAPI URL Router
"""

from fastapi import APIRouter
from business.router import router as business_router
from guest.router import router as guest_router

api_router = APIRouter()

# Include Business Routes (prefix already defined inside router)
api_router.include_router(business_router)

# Include Guest Routes (prefix already defined inside router)
api_router.include_router(guest_router)

# Root Endpoint
@api_router.get("/")
async def root():
    return {"message": "Fanam Guard API Running 🚀"}

# Health Check
@api_router.get("/health")
async def health():
    return {"status": "healthy"}