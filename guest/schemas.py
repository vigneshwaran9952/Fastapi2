from pydantic import BaseModel, EmailStr
from typing import List


class ValidateEmailSchema(BaseModel):
    email: EmailStr


class SaveSettingsSchema(BaseModel):
    email: EmailStr
    country: str
    sector: str


class SendMessageSchema(BaseModel):
    email: EmailStr
    question: str


class LoginRedirectSchema(BaseModel):
    email: EmailStr


class ConfigResponseSchema(BaseModel):
    status: str
    countries: List[str]
    sectors: List[str]
    max_questions: int
    cooldown_hours: float


class FeatureSchema(BaseModel):
    id: int
    title: str


class FeaturesResponseSchema(BaseModel):
    status: str
    features: List[FeatureSchema]