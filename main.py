from fastapi import FastAPI, Form, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.requests import Request
from pydantic import BaseModel
from icicilogin import BreezeLogin
from data_downloader import download_data
from breeze_connect import BreezeConnect
import pandas as pd
import requests
from sse_starlette.sse import EventSourceResponse
import asyncio
import os

app = FastAPI()

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

breeze_login = BreezeLogin()

class DownloadRequest(BaseModel):
    from_date: str
    to_date: str
    security_type: str
    overwrite: bool
    equity_universe: str | None = None
    options_underlying: str | None = None
    options_atm: bool | None = None
    options_otm: int | None = None
    options_itm: int | None = None
    futures_underlying: str | None = None
    futures_expiry: str | None = None

@app.get("/")
async def read_root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/api/database-exists")
async def database_exists():
    return {"exists": os.path.exists("breeze_nifty.db")}

async def progress_generator(request: DownloadRequest, background_tasks: BackgroundTasks):
    pass

@app.post("/download")
async def download(request: DownloadRequest, background_tasks: BackgroundTasks):
    if not request.overwrite and os.path.exists("breeze_nifty.db"):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        os.rename("breeze_nifty.db", f"breeze_nifty_{timestamp}.db")

    return await progress_generator(request, background_tasks)
