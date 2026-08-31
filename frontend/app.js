const state = {
  product: "",
  sentiment: "",
  charts: {},
};

const $ = (id) => document.getElementById(id);

const SENTIMENT_LABEL = { positive: "ポジティブ", negative: "ネガティブ", neutral: "ニュートラル" };
const SENTIMENT_COLOR = { positive: "#2fa876", negative: "#e2574c", neutral: "#b8860b" };

function showToast(message) {
  const toast = $("toast");
  toast.textContent = message;
  toast.hidden = false;
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => { toast.hidden = true; }, 3000);
}

async function fetchJSON(url, options) {
  const res = await fetch(url, options);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `リクエストに失敗しました (${res.status})`);
  }
  return res.json();
}

async function loadProducts() {
  const products = await fetchJSON("/api/products");
  const select = $("productFilter");
  const current = select.value;
  select.innerHTML = '<option value="">すべて</option>' +
    products.map((p) => `<option value="${escapeHtml(p)}">${escapeHtml(p)}</option>`).join("");
  select.value = products.includes(current) ? current : "";
}

function escapeHtml(str) {
  return String(str).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

function upsertChart(key, canvasId, config) {
  if (state.charts[key]) {
    state.charts[key].data = config.data;
    state.charts[key].options = config.options;
    state.charts[key].update();
    return;
  }
  state.charts[key] = new Chart($(canvasId).getContext("2d"), config);
}

function renderKPIs(summary) {
  $("kpiTotal").textContent = summary.total_reviews.toLocaleString("ja-JP");
  $("kpiAvgRating").textContent = summary.total_reviews ? `${summary.average_rating.toFixed(2)} / 5` : "–";
  const total = summary.total_reviews || 1;
  const positiveRate = (summary.sentiment_counts.positive / total) * 100;
  const negativeRate = (summary.sentiment_counts.negative / total) * 100;
  $("kpiPositiveRate").textContent = `${positiveRate.toFixed(1)}%`;
  $("kpiNegativeRate").textContent = `${negativeRate.toFixed(1)}%`;
}

function renderRatingChart(summary) {
  const labels = Object.keys(summary.rating_distribution).sort();
  const data = labels.map((l) => summary.rating_distribution[l]);
  upsertChart("rating", "ratingChart", {
    type: "bar",
    data: {
      labels: labels.map((l) => `★${l}`),
      datasets: [{ label: "件数", data, backgroundColor: "#4f6df5" }],
    },
    options: {
      responsive: true,
      plugins: { legend: { display: false } },
      scales: { y: { beginAtZero: true, ticks: { precision: 0 } } },
    },
  });
}

function renderSentimentChart(summary) {
  const entries = ["positive", "neutral", "negative"];
  upsertChart("sentiment", "sentimentChart", {
    type: "doughnut",
    data: {
      labels: entries.map((e) => SENTIMENT_LABEL[e]),
      datasets: [{
        data: entries.map((e) => summary.sentiment_counts[e]),
        backgroundColor: entries.map((e) => SENTIMENT_COLOR[e]),
      }],
    },
    options: { responsive: true, plugins: { legend: { position: "bottom" } } },
  });
}

function renderTrendChart(summary) {
  const points = summary.reviews_over_time;
  upsertChart("trend", "trendChart", {
    type: "line",
    data: {
      labels: points.map((p) => p.month),
      datasets: [
        {
          label: "レビュー件数",
          data: points.map((p) => p.count),
          borderColor: "#4f6df5",
          backgroundColor: "rgba(79,109,245,0.15)",
          yAxisID: "y",
          tension: 0.3,
          fill: true,
        },
        {
          label: "平均評価",
          data: points.map((p) => p.avg_rating),
          borderColor: "#2fa876",
          yAxisID: "y1",
          tension: 0.3,
        },
      ],
    },
    options: {
      responsive: true,
      interaction: { mode: "index", intersect: false },
      scales: {
        y: { type: "linear", position: "left", beginAtZero: true, ticks: { precision: 0 } },
        y1: { type: "linear", position: "right", min: 0, max: 5, grid: { drawOnChartArea: false } },
      },
    },
  });
}

function renderKeywords(summary) {
  const container = $("keywordCloud");
  if (!summary.top_keywords.length) {
    container.innerHTML = '<span class="meta">キーワードが見つかりませんでした。</span>';
    return;
  }
  const max = Math.max(...summary.top_keywords.map((k) => k.count));
  container.innerHTML = summary.top_keywords
    .map((k) => {
      const size = 0.8 + (k.count / max) * 0.9;
      return `<span class="keyword-tag" style="font-size:${size.toFixed(2)}rem">${escapeHtml(k.word)} (${k.count})</span>`;
    })
    .join("");
}

function renderRanking(listId, countId, sentiment, items, totalCount) {
  $(countId).textContent = `${totalCount.toLocaleString("ja-JP")} 件`;
  const list = $(listId);
  if (!items.length) {
    list.innerHTML = '<li class="ranking-empty">該当するレビューがありません。</li>';
    return;
  }
  list.innerHTML = items
    .map(
      (r) => `<li class="ranking-item ${sentiment}">
        <span class="rank-badge">${r.rank}</span>
        <div class="rank-body">
          <div class="rank-meta">
            <span>${escapeHtml(r.product)}</span>
            <span>★${r.rating}</span>
            <span>${escapeHtml(r.date)}</span>
          </div>
          <div class="rank-text">${escapeHtml(r.review_text)}</div>
        </div>
      </li>`
    )
    .join("");
}

function renderRankings(summary) {
  const { positive, negative } = summary.sentiment_highlights;
  renderRanking("positiveRanking", "positiveCount", "positive", positive, summary.sentiment_counts.positive);
  renderRanking("negativeRanking", "negativeCount", "negative", negative, summary.sentiment_counts.negative);
}

function renderProductTable(summary) {
  const tbody = document.querySelector("#productTable tbody");
  tbody.innerHTML = summary.products
    .map((p) => `<tr><td>${escapeHtml(p.product)}</td><td>${p.count}</td><td>${p.avg_rating.toFixed(2)}</td></tr>`)
    .join("");
}

async function renderSummary() {
  const params = new URLSearchParams();
  if (state.product) params.set("product", state.product);
  const summary = await fetchJSON(`/api/summary?${params.toString()}`);
  renderKPIs(summary);
  renderRatingChart(summary);
  renderSentimentChart(summary);
  renderTrendChart(summary);
  renderKeywords(summary);
  renderProductTable(summary);
  renderRankings(summary);
}

async function renderReviews() {
  const params = new URLSearchParams({ limit: "50", offset: "0" });
  if (state.product) params.set("product", state.product);
  if (state.sentiment) params.set("sentiment", state.sentiment);
  const data = await fetchJSON(`/api/reviews?${params.toString()}`);
  const tbody = document.querySelector("#reviewsTable tbody");
  tbody.innerHTML = data.reviews
    .map(
      (r) => `<tr>
        <td>${escapeHtml(r.date)}</td>
        <td>${escapeHtml(r.product)}</td>
        <td>★${r.rating}</td>
        <td><span class="sentiment-badge ${r.sentiment}">${SENTIMENT_LABEL[r.sentiment]}</span></td>
        <td>${escapeHtml(r.review_text)}</td>
      </tr>`
    )
    .join("");
  $("reviewsMeta").textContent = `${data.total.toLocaleString("ja-JP")} 件中 ${data.reviews.length} 件を表示`;
}

async function refreshAll() {
  await Promise.all([renderSummary(), renderReviews()]);
}

function bindEvents() {
  $("productFilter").addEventListener("change", (e) => {
    state.product = e.target.value;
    refreshAll();
  });
  $("sentimentFilter").addEventListener("change", (e) => {
    state.sentiment = e.target.value;
    renderReviews();
  });
  $("resetBtn").addEventListener("click", async () => {
    try {
      await fetchJSON("/api/reset", { method: "POST" });
      showToast("サンプルデータに戻しました。");
      await loadProducts();
      await refreshAll();
    } catch (err) {
      showToast(err.message);
    }
  });
  $("csvInput").addEventListener("change", async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const formData = new FormData();
    formData.append("file", file);
    try {
      const result = await fetchJSON("/api/upload", { method: "POST", body: formData });
      showToast(`${result.total_reviews.toLocaleString("ja-JP")} 件のレビューを取り込みました。`);
      state.product = "";
      state.sentiment = "";
      $("sentimentFilter").value = "";
      await loadProducts();
      await refreshAll();
    } catch (err) {
      showToast(err.message);
    } finally {
      e.target.value = "";
    }
  });
}

(async function init() {
  bindEvents();
  await loadProducts();
  await refreshAll();
})();
