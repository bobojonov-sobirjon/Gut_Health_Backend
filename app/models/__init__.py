"""SQLAlchemy models registered with the application metadata."""

from app.models.analytics import ProductEvent
from app.models.catalog import CatalogItem
from app.models.device import UserDevice
from app.models.diary import BowelMovement, DiaryEntry, FoodDrinkLog
from app.models.onboarding import OnboardingProfile
from app.models.report import AiReport
from app.models.survey import SurveyAnswer, SurveyOption, SurveyQuestion
from app.models.user import EmailLoginCode, RefreshToken, UploadedFile, User

__all__ = [
    "AiReport",
    "BowelMovement",
    "CatalogItem",
    "DiaryEntry",
    "EmailLoginCode",
    "FoodDrinkLog",
    "OnboardingProfile",
    "ProductEvent",
    "RefreshToken",
    "SurveyAnswer",
    "SurveyOption",
    "SurveyQuestion",
    "UploadedFile",
    "User",
    "UserDevice",
]
