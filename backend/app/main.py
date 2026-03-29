import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app import routes, worker, context, database

@asynccontextmanager
async def lifespan(app: FastAPI):
    context.set_loop(asyncio.get_running_loop())
    Path("data").mkdir(exist_ok=True)
    await database.init_db()
    worker.start()
    yield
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
