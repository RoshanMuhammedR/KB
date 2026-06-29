from fastapi import APIRouter

from app.api import auth, chat, documents, health, jobs, providers, retrieval, sources


api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(providers.router)
api_router.include_router(sources.router)
api_router.include_router(jobs.router)
api_router.include_router(documents.router)
api_router.include_router(retrieval.router)
api_router.include_router(chat.router)
