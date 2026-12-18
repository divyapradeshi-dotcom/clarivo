from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database.app_db import app_engine
from app.database.business_db import business_engine
from app.routes.ask import router as ask_router
from app.routes.clarification import router as clarification_router
from app.routes.conversation import router as conversation_router
from app.routes.health import router as health_router
from app.routes.intent import router as intent_router
from app.routes.schema import router as schema_router
from app.routes.sql import router as sql_router

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Dispose database connection pools on application shutdown."""
    yield
    business_engine.dispose()
    app_engine.dispose()


app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(dict.fromkeys([
        settings.FRONTEND_ORIGIN,
        "https://frontend-nine-rose-42.vercel.app",
        "http://localhost:3000",
        "http://localhost:5173",
    ])),
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

app.include_router(health_router)
app.include_router(ask_router)
app.include_router(schema_router)
app.include_router(intent_router)
app.include_router(clarification_router)
app.include_router(conversation_router)
app.include_router(sql_router)
