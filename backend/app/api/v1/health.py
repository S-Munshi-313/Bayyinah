
# from fastapi import APIRouter, HTTPException
# from pydantic import BaseModel
# from sqlalchemy import text
# from sqlalchemy.exc import SQLAlchemyError

# from app.core.config import settings
# from app.db.session import engine


# router = APIRouter()


# class HealthResponse(BaseModel):
#     status: str
#     application: str
#     version: str


# @router.get("/health", response_model=HealthResponse)
# async def health_check():
#     return HealthResponse(
#         status="ok",
#         application=settings.app_name,
#         version=settings.app_version,
#     )


# @router.get("/health/database", tags=["Database"])
# def database_health_check():
#     try:
#         with engine.connect() as connection:
#             connection.execute(text("SELECT 1"))

#         return {
#             "status": "connected",
#             "database": "available",
#         }

#     except SQLAlchemyError:
#         raise HTTPException(
#             status_code=503,
#             detail={
#                 "status": "unavailable",
#                 "database": "connection_failed",
#             },
#         )

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db


router = APIRouter()


class HealthResponse(BaseModel):
    status: str
    application: str
    version: str


@router.get("/health", response_model=HealthResponse)
async def health_check():
    return HealthResponse(
        status="ok",
        application=settings.app_name,
        version=settings.app_version,
    )


@router.get("/health/database", tags=["Database"])
def database_health_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))

        return {
            "status": "connected",
            "database": "available",
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed",
        )