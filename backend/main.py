"""FastAPI app serving TikTok Trend Tracker API and frontend."""

import json
from fastapi import FastAPI, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from backend.config import BASE_DIR, REGIONS
from backend.database import (
    init_db,
    get_latest_hashtags,
    get_latest_music,
    get_latest_creators,
    get_hashtag_history,
    get_stats,
)

app = FastAPI(title="TikTok Trend Tracker", root_path="")

init_db()


@app.get("/api/trending/hashtags")
def trending_hashtags(region: str = Query("TH"), limit: int = Query(50)):
    data = get_latest_hashtags(region, limit)
    for item in data:
        if isinstance(item.get("trend_values"), str):
            item["trend_values"] = json.loads(item["trend_values"])
    return {"data": data, "region": region}


@app.get("/api/trending/music")
def trending_music(region: str = Query("TH"), limit: int = Query(50)):
    data = get_latest_music(region, limit)
    for item in data:
        if isinstance(item.get("trend_values"), str):
            item["trend_values"] = json.loads(item["trend_values"])
    return {"data": data, "region": region}


@app.get("/api/trending/creators")
def trending_creators(region: str = Query("TH"), limit: int = Query(50)):
    data = get_latest_creators(region, limit)
    return {"data": data, "region": region}


@app.get("/api/history/hashtag/{name}")
def hashtag_history(name: str, days: int = Query(30)):
    data = get_hashtag_history(name, days)
    return {"data": data, "name": name, "days": days}


@app.get("/api/stats")
def stats():
    return get_stats()


@app.get("/api/regions")
def regions():
    return {"data": REGIONS}


# Serve frontend
app.mount("/static", StaticFiles(directory=f"{BASE_DIR}/frontend"), name="static")


@app.get("/")
def index():
    return FileResponse(f"{BASE_DIR}/frontend/index.html")
