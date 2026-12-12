from fastapi import APIRouter
from backend.api.v1 import consultations, curation, documents, tax_periods, users

api_router = APIRouter()
api_router.include_router(documents.router)
api_router.include_router(consultations.router)
api_router.include_router(curation.router)
api_router.include_router(tax_periods.router)
api_router.include_router(users.router)
