from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.router import router as auth_router
from app.db import get_db
from app.integrations.router import router as integrations_router
from app.org.router import departments_router, roles_router
from app.setup.router import router as setup_router
from app.users.router import router as users_router

CSRF_HEADER = "x-requested-with"
CSRF_VALUE = "hareket-ai"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def create_app() -> FastAPI:
    app = FastAPI(title="Hareket AI")

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request: Request, exc: RequestValidationError):
        return JSONResponse({"detail": "invalid_input"}, status_code=422)

    @app.middleware("http")
    async def csrf_guard(request: Request, call_next):
        if (
            request.url.path.startswith("/api/")
            and request.method not in SAFE_METHODS
            and request.headers.get(CSRF_HEADER) != CSRF_VALUE
        ):
            return JSONResponse({"detail": "csrf"}, status_code=403)
        return await call_next(request)

    app.include_router(auth_router)
    app.include_router(setup_router)
    app.include_router(departments_router)
    app.include_router(roles_router)
    app.include_router(users_router)
    app.include_router(integrations_router)

    @app.get("/api/health")
    async def health(db: AsyncSession = Depends(get_db)) -> dict[str, str]:
        await db.execute(text("SELECT 1"))
        return {"status": "ok", "db": "ok"}

    return app


app = create_app()
