from contextlib import asynccontextmanager
from typing import Optional, List

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

from app.db import get_conn, init_db
from app.recommender import recommend


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Lean In - Circle Recommendations API",
    version="1.0.0",
    lifespan=lifespan,
)


class CircleRecommendation(BaseModel):
    rank: int
    circle_id: int
    name: str
    description: Optional[str] = None
    topic: Optional[str] = None
    format: str
    member_count: int
    score: float
    reason: str


class CircleRecommendationDebug(CircleRecommendation):
    score_breakdown: dict = {}


class RecommendationResponse(BaseModel):
    user_id: int
    total: int
    recommendations: List[CircleRecommendation]


class RecommendationDebugResponse(BaseModel):
    user_id: int
    total: int
    recommendations: List[CircleRecommendationDebug]


def _check_user_exists(user_id: int) -> None:
    conn = get_conn()
    row = conn.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    if row is None:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found.")


def _build_response(user_id: int, limit: int, debug: bool):
    _check_user_exists(user_id)
    conn = get_conn()
    try:
        results = recommend(user_id, conn, limit=limit)
    finally:
        conn.close()

    if debug:
        recs = [
            CircleRecommendationDebug(
                rank=i + 1,
                circle_id=r.circle_id,
                name=r.name,
                description=r.description,
                topic=r.topic,
                format=r.format,
                member_count=r.member_count,
                score=r.score,
                reason=r.reason,
                score_breakdown=r.score_breakdown,
            )
            for i, r in enumerate(results)
        ]
        return RecommendationDebugResponse(user_id=user_id, total=len(recs), recommendations=recs)
    else:
        recs = [
            CircleRecommendation(
                rank=i + 1,
                circle_id=r.circle_id,
                name=r.name,
                description=r.description,
                topic=r.topic,
                format=r.format,
                member_count=r.member_count,
                score=r.score,
                reason=r.reason,
            )
            for i, r in enumerate(results)
        ]
        return RecommendationResponse(user_id=user_id, total=len(recs), recommendations=recs)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/recommendations/{user_id}", response_model=RecommendationResponse)
def get_recommendations(
    user_id: int,
    limit: int = Query(default=10, ge=1, le=40),
):
    return _build_response(user_id, limit, debug=False)


@app.get("/recommendations/{user_id}/debug", response_model=RecommendationDebugResponse)
def get_recommendations_debug(
    user_id: int,
    limit: int = Query(default=10, ge=1, le=40),
):
    return _build_response(user_id, limit, debug=True)