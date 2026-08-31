# レビュー分析ダッシュボード

商品・アプリのユーザーレビューを取り込み、評価分布・感情分析・時系列トレンド・頻出キーワードを
可視化する、レビュー分析専用の Web ダッシュボードです。

## 構成

```
.
├── backend/            FastAPI アプリケーション
│   ├── main.py         API エンドポイント & 静的ファイル配信
│   ├── analysis.py     感情分析・キーワード抽出・集計ロジック
│   └── schemas.py      レスポンス用 Pydantic モデル
├── frontend/            ダッシュボード UI（素の HTML/CSS/JS + Chart.js）
├── data/
│   └── sample_reviews.csv  デモ用サンプルレビュー（40件）
└── tests/
    └── test_analysis.py    分析ロジックのユニットテスト
```

## セットアップ

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## 起動

```bash
uvicorn backend.main:app --reload
```

ブラウザで http://127.0.0.1:8000/ を開くとダッシュボードが表示されます。
起動時は `data/sample_reviews.csv` のサンプルデータが読み込まれます。

## 主な機能

- **KPIサマリー**: 総レビュー数・平均評価・ポジティブ率・ネガティブ率
- **評価分布**: ★1〜5の件数を棒グラフで表示
- **感情分析**: レキシコンベース（肯定/否定語辞書）＋星評価フォールバックで
  各レビューを ポジティブ / ニュートラル / ネガティブ に分類し、円グラフで表示
- **感情別レビューランキング**: ポジティブ / ネガティブそれぞれの件数を表示し、
  感情スコアが最も強い上位3件を①②③のランキング形式で表示
- **月別トレンド**: レビュー件数と平均評価の推移を折れ線グラフで表示
- **頻出キーワード**: レビュー本文から漢字・カタカナの連続を抽出し、頻度をタグクラウド表示
- **商品別サマリー**: 商品ごとの件数・平均評価の一覧
- **レビュー一覧**: 商品・感情でフィルタ可能な一覧テーブル
- **CSVアップロード**: 自前のレビューCSV（`date, product, category, reviewer, rating, review_text` 列必須）
  を取り込んで即座に分析結果へ反映。「リセット」でサンプルデータに戻せます

## API

| メソッド | パス | 概要 |
| --- | --- | --- |
| GET | `/api/products` | 商品名の一覧 |
| GET | `/api/summary?product=` | 集計サマリー（KPI・グラフ用データ） |
| GET | `/api/reviews?product=&sentiment=&limit=&offset=` | レビュー一覧（ページング対応） |
| POST | `/api/upload` | CSVアップロードでデータセットを差し替え |
| POST | `/api/reset` | サンプルデータへリセット |

## テスト

```bash
pytest
```

## 依存ライブラリ（フロントエンド）

`frontend/chart.umd.js` は [Chart.js](https://www.chartjs.org/)（MITライセンス）を
CDNなしで動作するようリポジトリに同梱したものです。バージョン更新時は
`npm pack chart.js@<version>` で取得し、`dist/chart.umd.js` を差し替えてください。

## 設計メモ

- 感情分析は外部APIやモデルダウンロードに依存しない、辞書ベースの軽量実装です
  （`backend/analysis.py` の `POSITIVE_WORDS` / `NEGATIVE_WORDS` を編集して調整できます）。
- キーワード抽出は形態素解析器を使わず、漢字・カタカナ連続文字列を抽出する正規表現ヒューリスティックです。
  より高精度にしたい場合は janome / MeCab 等の導入を検討してください。
- データはプロセスのメモリ上に保持されます（再起動でサンプルデータに戻ります）。永続化が必要な場合は
  DB 接続層を追加してください。
