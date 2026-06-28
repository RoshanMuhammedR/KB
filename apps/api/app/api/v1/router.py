from fastapi import APIRouter

from app.api.v1 import auth, chat, documents, health, providers, retrieval, sources


api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(providers.router)
api_router.include_router(sources.router)
api_router.include_router(documents.router)
api_router.include_router(retrieval.router)
api_router.include_router(chat.router)

