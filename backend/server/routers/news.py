from __future__ import annotations

from fastapi import APIRouter, Query

from backend.server.schemas import NewsResponse

router = APIRouter(prefix="/api/news", tags=["news"])


@router.get("", response_model=NewsResponse)
def daily_news(
    topic: str = Query("world"),
    limit: int = Query(8, ge=1, le=20),
    refresh: bool = Query(False),
) -> NewsResponse:
    from backend.Engine import news

    return NewsResponse(**news.get_daily_news(topic, limit, force=refresh))


@router.get("/topics")
def topics() -> dict:
    from backend.Engine import news

    return {"success": True, "topics": news.list_topics()}
