import asyncio
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.logging_config import setup_logging
from app import routes, worker, context, database

setup_logging()
logger = logging.getLogger("app.main")

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Application starting up")
    context.set_loop(asyncio.get_running_loop())
    Path("data").mkdir(exist_ok=True)
    await database.init_db()
    worker.start()
    yield
    logger.info("Application shutting down")
    await database.close_db()

_allowed_origins = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")

app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(routes.router)
