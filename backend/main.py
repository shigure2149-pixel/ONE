"""FastAPI application for the review analysis dashboard.

Run with:
    uvicorn backend.main:app --reload

Then open http://127.0.0.1:8000/ in a browser.
"""

from __future__ import annotations

import io
from pathlib import Path
from typing import Optional

import pandas as pd
from fastapi import FastAPI, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.analysis import compute_summary, load_reviews, prepare_reviews

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = BASE_DIR / "data" / "sample_reviews.csv"
FRONTEND_DIR = BASE_DIR / "frontend"

app = FastAPI(title="レビュー分析ダッシュボード API")

# In-memory dataset. Replaced wholesale by /api/upload.
_state: dict[str, pd.DataFrame] = {"reviews": load_reviews(DATA_PATH)}


def _filtered(product: Optional[str], sentiment: Optional[str]) -> pd.DataFrame:
    df = _state["reviews"]
    if product:
        df = df[df["product"] == product]
    if sentiment:
        df = df[df["sentiment"] == sentiment]
    return df


@app.get("/api/products")
def get_products() -> list[str]:
    return sorted(_state["reviews"]["product"].unique().tolist())


@app.get("/api/summary")
def get_summary(product: Optional[str] = Query(default=None)) -> dict:
    df = _filtered(product, sentiment=None)
    return compute_summary(df)


@app.get("/api/reviews")
def get_reviews(
    product: Optional[str] = Query(default=None),
    sentiment: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> dict:
    df = _filtered(product, sentiment).sort_values("date", ascending=False)
    total = len(df)
    page = df.iloc[offset : offset + limit]
    records = page.assign(date=page["date"].dt.strftime("%Y-%m-%d")).to_dict(
        orient="records"
    )
    return {"total": total, "limit": limit, "offset": offset, "reviews": records}


@app.post("/api/upload")
async def upload_reviews(file: UploadFile) -> dict:
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="CSVファイルをアップロードしてください。")
    raw = await file.read()
    try:
        df = pd.read_csv(io.BytesIO(raw))
        df = prepare_reviews(df)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # pragma: no cover - defensive
        raise HTTPException(status_code=400, detail=f"CSVの読み込みに失敗しました: {exc}") from exc

    if df.empty:
        raise HTTPException(status_code=400, detail="有効なレビュー行がありませんでした。")

    _state["reviews"] = df
    return {"message": "アップロードが完了しました。", "total_reviews": int(len(df))}


@app.post("/api/reset")
def reset_reviews() -> dict:
    _state["reviews"] = load_reviews(DATA_PATH)
    return {"message": "サンプルデータに戻しました。", "total_reviews": int(len(_state["reviews"]))}


# --- Static frontend -------------------------------------------------------

app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")
