from fastapi import APIRouter

from app.api.v1 import after_sales, auth, cases, customers, guides, leads, reports

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(customers.router)
api_router.include_router(cases.router)
api_router.include_router(leads.router)
api_router.include_router(guides.router)
api_router.include_router(after_sales.router)
api_router.include_router(reports.router)
