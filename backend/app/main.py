from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.endpoints import auth, catalog, circulation, users
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.exceptions import AppError
from app.services.auth_service import seed_admin
from app.services.catalog import ensure_branch
from app.services.platform import seed_settings

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    db = SessionLocal()
    try:
        seed_settings(db)
        seed_admin(db)
        ensure_branch(db)
    finally:
        db.close()
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AppError)
def app_error_handler(_: Request, exc: AppError):
    return JSONResponse(status_code=exc.status_code, content={"code": exc.code, "message": exc.message, "details": exc.details})


@app.get("/health")
def health():
    return {"status": "ok"}


prefix = "/api/v1"
app.include_router(auth.router, prefix=prefix)
app.include_router(users.router, prefix=prefix)
app.include_router(catalog.router, prefix=prefix)
app.include_router(circulation.router, prefix=prefix)
