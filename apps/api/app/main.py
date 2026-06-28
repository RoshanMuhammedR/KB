from fastapi import FastAPI

from app.api.v1.router import api_router
from app.config.settings import settings
from app.core.exception_handlers import register_exception_handlers
from app.core.logging import configure_logging, request_log_middleware


def create_app() -> FastAPI:
    configure_logging()
    app = FastAPI(title=settings.app_name)
    app.middleware("http")(request_log_middleware)
    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.api_v1_prefix)
    return app


app = create_app()

