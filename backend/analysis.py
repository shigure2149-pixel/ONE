"""Review analysis core: sentiment scoring, keyword extraction, and
aggregate summary statistics.

This module intentionally avoids heavyweight NLP dependencies (no model
downloads, no external services) so the project runs fully offline. It uses:

- A small Japanese sentiment lexicon (positive / negative word lists) with a
  star-rating fallback for reviews whose text doesn't match the lexicon.
- A lightweight regex-based tokenizer (kanji / katakana runs) for keyword
  extraction, which is a reasonable heuristic for Japanese content words
  without a full morphological analyzer.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Iterable

import pandas as pd

# --------------------------------------------------------------------------
# Sentiment lexicon
# --------------------------------------------------------------------------

POSITIVE_WORDS: list[str] = [
    "最高", "満足", "大満足", "快適", "良い", "よかった", "好き", "おすすめ",
    "感動", "おしゃれ", "便利", "丁寧", "軽量", "軽くて", "美味しく", "美味しい",
    "コスパ", "抜群", "強力", "しやすい", "使いやすい", "縮まりました", "役立って",
    "楽しくて", "安心", "直感的", "香りも良い", "香りが良い", "映えます", "十分",
    "正解", "うれしい", "嬉しい", "すぐに使いこなせ", "滑りにくい",
]

NEGATIVE_WORDS: list[str] = [
    "残念", "面倒", "遅くて", "遅い", "不安", "苦労", "問題", "悪い", "微妙",
    "使いにくい", "クラッシュ", "不良品", "剥がれ", "異音", "消える", "消えること",
    "硬くて", "痛く", "台無し", "切れて", "壊れ", "戻ってこない", "やめてしまい",
    "音が出なくなり", "電源が入らなく", "苦手", "うまくいかず", "苦労しました",
    "頻発", "改善希望",
]

_STOPWORDS: set[str] = {
    "毎日", "今回", "自分", "本当", "以上", "以下", "少し", "特別", "印象",
    "商品", "購入", "使用", "利用", "全然", "友人", "感じ", "普通", "数日",
    "数週間", "最後",
}

_KEYWORD_PATTERN = re.compile(r"[一-鿿々ヶ]+|[゠-ヿー]+")


def _lexicon_score(text: str) -> int:
    """Return (#positive matches - #negative matches) in `text`."""
    pos = sum(text.count(w) for w in POSITIVE_WORDS)
    neg = sum(text.count(w) for w in NEGATIVE_WORDS)
    return pos - neg


def analyze_sentiment(text: str, rating: float | None = None) -> tuple[str, int]:
    """Classify a review's sentiment.

    Returns a (label, score) tuple where label is one of
    "positive" / "neutral" / "negative". The lexicon score decides the
    label when it is non-zero; otherwise the star rating (if given) is
    used as a fallback so every review still gets a sensible label.
    """
    score = _lexicon_score(text or "")
    if score > 0:
        return "positive", score
    if score < 0:
        return "negative", score
    if rating is not None:
        if rating >= 4:
            return "positive", score
        if rating <= 2:
            return "negative", score
    return "neutral", score


def tokenize(text: str) -> list[str]:
    """Extract candidate keyword tokens (kanji / katakana runs) from text."""
    tokens = _KEYWORD_PATTERN.findall(text or "")
    return [t for t in tokens if len(t) >= 2 and t not in _STOPWORDS]


def extract_keywords(texts: Iterable[str], top_n: int = 15) -> list[dict]:
    """Return the top_n most frequent keyword tokens across `texts`."""
    counter: Counter[str] = Counter()
    for text in texts:
        counter.update(tokenize(text))
    return [
        {"word": word, "count": count}
        for word, count in counter.most_common(top_n)
    ]


# --------------------------------------------------------------------------
# Loading / aggregation
# --------------------------------------------------------------------------

REQUIRED_COLUMNS = ["date", "product", "category", "reviewer", "rating", "review_text"]


def load_reviews(path: str | Path) -> pd.DataFrame:
    """Load a reviews CSV and attach computed sentiment columns."""
    df = pd.read_csv(path)
    return prepare_reviews(df)


def prepare_reviews(df: pd.DataFrame) -> pd.DataFrame:
    """Validate columns, coerce types, and attach sentiment label/score."""
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"CSVに必要な列がありません: {', '.join(missing)}")

    df = df.copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["rating"] = pd.to_numeric(df["rating"], errors="coerce")
    df = df.dropna(subset=["date", "rating"]).reset_index(drop=True)

    if "id" not in df.columns:
        df.insert(0, "id", range(1, len(df) + 1))

    labels, scores = [], []
    for text, rating in zip(df["review_text"].fillna(""), df["rating"]):
        label, score = analyze_sentiment(str(text), rating)
        labels.append(label)
        scores.append(score)
    df["sentiment"] = labels
    df["sentiment_score"] = scores
    return df


def top_reviews(df: pd.DataFrame, sentiment: str, top_n: int = 3) -> list[dict]:
    """Rank reviews of a given sentiment by how strongly they match it.

    Positive reviews are ranked by highest sentiment score (ties broken by
    higher rating, then more recent date); negative reviews by lowest
    (most negative) sentiment score (ties broken by lower rating, then more
    recent date). Returns a 1-indexed ranking (`rank` field).
    """
    subset = df[df["sentiment"] == sentiment]
    if subset.empty:
        return []

    most_negative_first = sentiment == "negative"
    subset = subset.sort_values(
        ["sentiment_score", "rating", "date"],
        ascending=[most_negative_first, most_negative_first, False],
    )

    return [
        {
            "rank": rank,
            "id": int(row.id),
            "date": row.date.strftime("%Y-%m-%d"),
            "product": row.product,
            "rating": row.rating,
            "review_text": row.review_text,
            "sentiment_score": int(row.sentiment_score),
        }
        for rank, row in enumerate(subset.head(top_n).itertuples(), start=1)
    ]


def compute_summary(df: pd.DataFrame) -> dict:
    """Compute aggregate stats used by the dashboard."""
    if df.empty:
        return {
            "total_reviews": 0,
            "average_rating": 0,
            "sentiment_counts": {"positive": 0, "neutral": 0, "negative": 0},
            "rating_distribution": {str(i): 0 for i in range(1, 6)},
            "reviews_over_time": [],
            "top_keywords": [],
            "products": [],
            "sentiment_highlights": {"positive": [], "negative": []},
        }

    sentiment_counts = df["sentiment"].value_counts().to_dict()
    sentiment_counts = {
        k: int(sentiment_counts.get(k, 0)) for k in ["positive", "neutral", "negative"]
    }

    rating_distribution = {
        str(i): int((df["rating"].round() == i).sum()) for i in range(1, 6)
    }

    monthly = (
        df.set_index("date")
        .resample("MS")
        .agg(count=("id", "count"), avg_rating=("rating", "mean"))
        .reset_index()
    )
    reviews_over_time = [
        {
            "month": row.date.strftime("%Y-%m"),
            "count": int(row.count),
            "avg_rating": round(float(row.avg_rating), 2),
        }
        for row in monthly.itertuples()
    ]

    top_keywords = extract_keywords(df["review_text"].fillna(""), top_n=15)

    product_rows = (
        df.groupby("product")
        .agg(count=("id", "count"), avg_rating=("rating", "mean"))
        .reset_index()
        .sort_values("count", ascending=False)
    )
    products = [
        {
            "product": row.product,
            "count": int(row.count),
            "avg_rating": round(float(row.avg_rating), 2),
        }
        for row in product_rows.itertuples()
    ]

    sentiment_highlights = {
        "positive": top_reviews(df, "positive", top_n=3),
        "negative": top_reviews(df, "negative", top_n=3),
    }

    return {
        "total_reviews": int(len(df)),
        "average_rating": round(float(df["rating"].mean()), 2),
        "sentiment_counts": sentiment_counts,
        "rating_distribution": rating_distribution,
        "reviews_over_time": reviews_over_time,
        "top_keywords": top_keywords,
        "products": products,
        "sentiment_highlights": sentiment_highlights,
    }
