"""Pydantic response models for the review analysis API."""

from __future__ import annotations

from pydantic import BaseModel


class Review(BaseModel):
    id: int
    date: str
    product: str
    category: str
    reviewer: str
    rating: float
    review_text: str
    sentiment: str
    sentiment_score: int


class SentimentCounts(BaseModel):
    positive: int
    neutral: int
    negative: int


class MonthlyPoint(BaseModel):
    month: str
    count: int
    avg_rating: float


class KeywordCount(BaseModel):
    word: str
    count: int


class ProductStat(BaseModel):
    product: str
    count: int
    avg_rating: float


class HighlightReview(BaseModel):
    rank: int
    id: int
    date: str
    product: str
    rating: float
    review_text: str
    sentiment_score: int


class SentimentHighlights(BaseModel):
    positive: list[HighlightReview]
    negative: list[HighlightReview]


class Summary(BaseModel):
    total_reviews: int
    average_rating: float
    sentiment_counts: SentimentCounts
    rating_distribution: dict[str, int]
    reviews_over_time: list[MonthlyPoint]
    top_keywords: list[KeywordCount]
    products: list[ProductStat]
    sentiment_highlights: SentimentHighlights


class UploadResult(BaseModel):
    message: str
    total_reviews: int
