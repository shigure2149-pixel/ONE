import pandas as pd
import pytest

from backend.analysis import (
    analyze_sentiment,
    compute_summary,
    extract_keywords,
    load_reviews,
    prepare_reviews,
    tokenize,
    top_reviews,
)

DATA_PATH = "data/sample_reviews.csv"


def test_analyze_sentiment_positive_text():
    label, score = analyze_sentiment("操作性が最高で満足です。")
    assert label == "positive"
    assert score > 0


def test_analyze_sentiment_negative_text():
    label, score = analyze_sentiment("電源が入らなくなり残念でした。")
    assert label == "negative"
    assert score < 0


def test_analyze_sentiment_falls_back_to_rating():
    # No lexicon words at all -> falls back to the star rating.
    label, score = analyze_sentiment("これは普通の文章です。", rating=5)
    assert label == "positive"
    assert score == 0

    label, score = analyze_sentiment("これは普通の文章です。", rating=1)
    assert label == "negative"


def test_tokenize_extracts_kanji_and_katakana_runs():
    tokens = tokenize("音質はとても良いですが、バッテリーの持ちが心配です。")
    assert "音質" in tokens
    assert "バッテリー" in tokens
    # Single-character particles / stray characters should not appear.
    assert all(len(t) >= 2 for t in tokens)


def test_extract_keywords_counts_frequency():
    keywords = extract_keywords(["音質が良い", "音質は最高", "デザインが好き"], top_n=5)
    words = {k["word"]: k["count"] for k in keywords}
    assert words["音質"] == 2


def test_load_reviews_from_sample_csv():
    df = load_reviews(DATA_PATH)
    assert len(df) == 40
    assert {"sentiment", "sentiment_score", "id"}.issubset(df.columns)
    assert set(df["sentiment"]).issubset({"positive", "neutral", "negative"})


def test_prepare_reviews_requires_columns():
    with pytest.raises(ValueError):
        prepare_reviews(pd.DataFrame({"date": ["2026-01-01"]}))


def test_compute_summary_shapes():
    df = load_reviews(DATA_PATH)
    summary = compute_summary(df)
    assert summary["total_reviews"] == len(df)
    assert set(summary["sentiment_counts"]) == {"positive", "neutral", "negative"}
    assert sum(summary["sentiment_counts"].values()) == len(df)
    assert len(summary["rating_distribution"]) == 5
    assert summary["reviews_over_time"]
    assert summary["products"]


def test_compute_summary_empty_dataframe():
    df = load_reviews(DATA_PATH).iloc[0:0]
    summary = compute_summary(df)
    assert summary["total_reviews"] == 0
    assert summary["reviews_over_time"] == []
    assert summary["sentiment_highlights"] == {"positive": [], "negative": []}


def test_top_reviews_ranks_by_sentiment_strength():
    df = load_reviews(DATA_PATH)

    positive_top = top_reviews(df, "positive", top_n=3)
    assert [r["rank"] for r in positive_top] == [1, 2, 3]
    assert all(r["sentiment_score"] >= 0 for r in positive_top)
    # Ranked strongest-first (non-increasing sentiment score).
    scores = [r["sentiment_score"] for r in positive_top]
    assert scores == sorted(scores, reverse=True)

    negative_top = top_reviews(df, "negative", top_n=3)
    assert [r["rank"] for r in negative_top] == [1, 2, 3]
    assert all(r["sentiment_score"] <= 0 for r in negative_top)
    # Ranked most-negative-first (non-decreasing sentiment score).
    neg_scores = [r["sentiment_score"] for r in negative_top]
    assert neg_scores == sorted(neg_scores)


def test_top_reviews_empty_when_no_matching_sentiment():
    df = load_reviews(DATA_PATH)
    only_positive = df[df["sentiment"] == "positive"]
    assert top_reviews(only_positive, "negative", top_n=3) == []


def test_compute_summary_includes_sentiment_highlights():
    df = load_reviews(DATA_PATH)
    summary = compute_summary(df)
    highlights = summary["sentiment_highlights"]
    assert len(highlights["positive"]) == 3
    assert len(highlights["negative"]) == 3
    for r in highlights["positive"] + highlights["negative"]:
        assert set(r) == {
            "rank", "id", "date", "product", "rating", "review_text", "sentiment_score",
        }
