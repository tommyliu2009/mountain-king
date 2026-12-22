#!/usr/bin/env python3
"""
山王 (Mountain King) — 靜態網站產生器
讀取 data/trails.json，輸出 index.html、CNAME、robots.txt、sitemap.xml、llms.txt。
"""

import html
import json
import os
from datetime import datetime, timezone, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE_DIR, "data", "trails.json")
DOMAIN = "web11.subsidyking.tw"
SITE_URL = f"https://{DOMAIN}"
GA_ID = "G-7374EDFKBH"
TZ_TAIPEI = timezone(timedelta(hours=8))


def build_index_html(data: dict) -> str:
    summary = data["summary"]
    updated_at = data["updated_at"]
    by_cat = summary["by_category"]
    by_status = summary["by_status"]
    counties = summary["counties"]
    notices = data.get("notices", [])
    sources = data.get("sources", [])

    open_cnt = by_status.get("全線開放", 0)
    partial_cnt = by_status.get("部分封閉", 0)
    closed_cnt = by_status.get("暫停開放", 0)
    caution_cnt = by_status.get("注意", 0)

    alert_items = []
    for idx, n in enumerate(notices):
        st = n["status"]
        badge_cls = "status-closed" if st == "暫停開放" else ("status-partial" if st == "部分封閉" else "status-notice")
        extra_cls = " alert-extra" if idx >= 6 else ""
        extra_style = ' style="display:none;"' if idx >= 6 else ""
        est_open = f"預計開放：{html.escape(n['opendate'])}" if n.get("opendate") else ""
        alert_items.append(
            f'<div class="alert-item{extra_cls}"{extra_style}>'
            f'<div class="alert-item-top">'
            f'<a class="alert-trail-name" href="{html.escape(n["official_url"])}" target="_blank" rel="noopener noreferrer">{html.escape(n["trail_name"])}</a>'
            f'<span class="status-badge {badge_cls}">{html.escape(st)}</span>'
            f'</div>'
            f'<div>{html.escape(n["title"])}</div>'
            f'<div class="alert-meta"><span>{html.escape(n["dep_name"])} · 公告 {html.escape(n["ann_date"] or "近期")}</span><span>{est_open}</span></div>'
            f'</div>'
        )
    alerts_html = "\n".join(alert_items)

    county_options = "\n".join(
        f'<option value="{html.escape(c)}">{html.escape(c)}</option>' for c in counties
    )

    sources_html = "\n".join(
        f'<div class="source-box">'
        f'<strong>{html.escape(s["name"])}</strong>'
        f'<div>收錄筆數：{s.get("count", 0)} 筆 ｜ 狀態：{"正常連線" if s.get("status") == "ok" else "備援"}</div>'
        f'<div><a href="{html.escape(s["url"])}" target="_blank" rel="noopener noreferrer">前往原始資料來源</a></div>'
        f'</div>'
        for s in sources
    )

    json_ld = {
        "@context": "https://schema.org",
        "@type": "Dataset",
        "name": "山王 — 全台登山路線總覽與每日路況追蹤",
        "description": f"收錄全台 {summary['total']} 條登山步道與百岳、小百岳名錄，涵蓋 {summary['counties_count']} 縣市，每日自動同步林業及自然保育署即時步道開放與封閉公告。",
        "url": f"{SITE_URL}/",
        "inLanguage": "zh-TW",
        "dateModified": datetime.now(TZ_TAIPEI).strftime("%Y-%m-%d"),
        "creator": {
            "@type": "Organization",
            "name": "仁禾管理顧問",
            "email": "tommyliu2009@gmail.com"
        },
        "keywords": ["台灣登山步道", "台灣百岳", "台灣小百岳", "國家步道", "自然步道", "步道路況", "封閉公告"]
    }

    title_text = f"山王｜全台登山路線總覽與即時路況（收錄 {summary['total']} 條步道與百岳）"
    desc_text = f"全台 {summary['counties_count']} 縣市 {summary['total']} 條登山步道、國家自然步道、台灣百岳與小百岳一站查詢，每日同步林業及自然保育署即時開放與封閉路況公告。"
    toggle_btn = '<button id="toggleAlertsBtn" class="btn-link" type="button">展開全部公告</button>' if len(notices) > 6 else ""

    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(title_text)}</title>
  <meta name="description" content="{html.escape(desc_text)}">
  <link rel="canonical" href="{SITE_URL}/">
  <meta property="og:type" content="website">
  <meta property="og:title" content="{html.escape(title_text)}">
  <meta property="og:description" content="{html.escape(desc_text)}">
  <meta property="og:url" content="{SITE_URL}/">
  <meta property="og:locale" content="zh_TW">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Noto+Sans+TC:wght@400;600;700;800&family=Noto+Serif+TC:wght@700;800&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="styles.css">
  <!-- Google tag (gtag.js) -->
  <script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"><\/script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('js', new Date());
    gtag('config', '{GA_ID}');
  <\/script>
  <script type="application/ld+json">{json.dumps(json_ld, ensure_ascii=False)}<\/script>
</head>
<body>
  <header class="site-header">
    <div class="container">
      <div class="header-top">
        <div class="brand">
          <div class="brand-mark" aria-hidden="true">山</div>
          <div>
            <h1 class="brand-title">山王｜全台登山路線總覽</h1>
            <p class="brand-sub">國家與自然步道・觀光步道・台灣百岳・小百岳・每日同步官方即時路況</p>
          </div>
        </div>
        <div class="updated-pill">最後更新：{html.escape(updated_at)}</div>
      </div>

      <div class="kpi-grid">
        <div class="kpi-card">
          <div class="kpi-label">總收錄路線／山岳</div>
          <div class="kpi-value">{summary['total']}</div>
          <div class="kpi-sub">涵蓋全台 {summary['counties_count']} 縣市</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">即時全線開放</div>
          <div class="kpi-value">{open_cnt}</div>
          <div class="kpi-sub">官方確認正常開放步道</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">部分封閉／注意</div>
          <div class="kpi-value">{partial_cnt + caution_cnt}</div>
          <div class="kpi-sub">部分封閉 {partial_cnt}・注意 {caution_cnt}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">暫停開放（封閉）</div>
          <div class="kpi-value">{closed_cnt}</div>
          <div class="kpi-sub">依林業保育署最新公告</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">台灣百岳／小百岳</div>
          <div class="kpi-value">{by_cat.get('台灣百岳', 0)} / {by_cat.get('台灣小百岳', 0)}</div>
          <div class="kpi-sub">標準高山與郊山認證名錄</div>
        </div>
      </div>
    </div>
  </header>

  <main class="container">
    <section class="alerts-section" aria-label="最新步道封閉與維修公告">
      <div class="alerts-header">
        <h2 class="alerts-title">
          最新官方步道封閉與路況警示
          <span class="alerts-count">{len(notices)} 筆即時公告</span>
        </h2>
        {toggle_btn}
      </div>
      <div id="alertsList" class="alerts-list">
        {alerts_html}
      </div>
    </section>

    <section class="filter-panel" aria-label="登山路線篩選器">
      <div class="cat-tabs" role="tablist" aria-label="路線分類">
        <button class="cat-tab active" data-cat="全部" type="button">全部（{summary['total']}）</button>
        <button class="cat-tab" data-cat="國家步道" type="button">國家步道（{by_cat.get('國家步道', 0)}）</button>
        <button class="cat-tab" data-cat="自然步道" type="button">自然步道（{by_cat.get('自然步道', 0)}）</button>
        <button class="cat-tab" data-cat="觀光步道" type="button">觀光步道（{by_cat.get('觀光步道', 0)}）</button>
        <button class="cat-tab" data-cat="台灣百岳" type="button">台灣百岳（{by_cat.get('台灣百岳', 0)}）</button>
        <button class="cat-tab" data-cat="台灣小百岳" type="button">台灣小百岳（{by_cat.get('台灣小百岳', 0)}）</button>
      </div>

      <div class="region-row">
        <span class="region-label">區域：</span>
        <button class="region-pill active" data-region="全部" type="button">全臺灣</button>
        <button class="region-pill" data-region="北部" type="button">北部</button>
        <button class="region-pill" data-region="中部" type="button">中部</button>
        <button class="region-pill" data-region="南部" type="button">南部</button>
        <button class="region-pill" data-region="東部" type="button">東部</button>
        <button class="region-pill" data-region="離島" type="button">離島</button>
      </div>

      <div class="filter-controls">
        <input id="searchInput" class="input" type="search" placeholder="搜尋步道、山名、鄉鎮、步道系統（如：合歡、阿里山、南澳）">
        <select id="countySelect" class="select" aria-label="縣市篩選">
          <option value="全部">全部縣市（{summary['counties_count']}）</option>
          {county_options}
        </select>
        <select id="diffSelect" class="select" aria-label="難度分級">
          <option value="全部">全部難度</option>
          <option value="1">1級 親子級</option>
          <option value="2">2級 大眾級</option>
          <option value="3">3級 健行級</option>
          <option value="4">4級 挑戰級</option>
          <option value="5">5級 高山級</option>
        </select>
        <select id="statusSelect" class="select" aria-label="開放狀態">
          <option value="全部">全部路況狀態</option>
          <option value="全線開放">全線開放</option>
          <option value="部分封閉">部分封閉</option>
          <option value="暫停開放">暫停開放</option>
          <option value="注意">注意</option>
          <option value="依主管機關公告">依主管機關公告</option>
        </select>
        <select id="permitSelect" class="select" aria-label="入園規定">
          <option value="全部">全部入園規定</option>
          <option value="無需申請">無需申請</option>
          <option value="需申請">需申請／入園證</option>
        </select>
        <select id="sortSelect" class="select" aria-label="排序方式">
          <option value="default">預設排序（開放優先）</option>
          <option value="elev_desc">海拔：高 → 低</option>
          <option value="elev_asc">海拔：低 → 高</option>
          <option value="len_desc">長度：長 → 短</option>
          <option value="len_asc">長度：短 → 長</option>
          <option value="dif_asc">難度：低 → 高</option>
          <option value="dif_desc">難度：高 → 低</option>
          <option value="county">依縣市排序</option>
        </select>
      </div>
    </section>

    <div class="results-bar">
      <div id="resultCount">載入中...</div>
      <button id="resetBtn" class="btn-link" type="button">重設所有條件</button>
    </div>

    <section id="trailsGrid" class="trails-grid" aria-live="polite"></section>

    <div id="loadMoreWrap" class="load-more-wrap" style="display:none;">
      <button id="loadMoreBtn" class="btn-load-more" type="button">載入更多路線</button>
    </div>

    <section class="sources-section" aria-label="資料來源說明">
      <h2>官方資料來源與每日同步說明</h2>
      <div class="sources-grid">
        {sources_html}
      </div>
    </section>
  </main>

  <footer class="site-footer">
    <div class="container footer-inner">
      <div class="footer-row">
        <div><strong>山王</strong> — 全台登山路線與路況總覽 ｜ 維護：仁禾管理顧問</div>
        <div>
          聯絡信箱：<a href="mailto:tommyliu2009@gmail.com">tommyliu2009@gmail.com</a> ｜
          LINE：<a href="https://line.me/ti/p/~tommyliu2009" target="_blank" rel="noopener noreferrer">官方諮詢聯繫</a>
        </div>
      </div>
      <div class="disclaimer">
        資料來源為林業及自然保育署等政府公開資料，實際路況與封閉資訊請以各主管機關最新公告為準，本網站僅供參考。登山前請務必確認天候、裝備與入園入山申請規定。
      </div>
    </div>
  </footer>

  <div id="detailModal" class="modal-backdrop" role="dialog" aria-modal="true" aria-label="路線詳細資訊">
    <div class="modal-card">
      <button id="modalClose" class="modal-close" type="button" aria-label="關閉">×</button>
      <div id="modalBody"></div>
    </div>
  </div>

  <script src="app.js"><\/script>
</body>
</html>
"""


def main():
    with open(DATA_FILE, encoding="utf-8") as f:
        data = json.load(f)

    today = datetime.now(TZ_TAIPEI).strftime("%Y-%m-%d")

    with open(os.path.join(BASE_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(build_index_html(data))

    with open(os.path.join(BASE_DIR, "CNAME"), "w", encoding="utf-8") as f:
        f.write(f"{DOMAIN}\n")

    with open(os.path.join(BASE_DIR, "robots.txt"), "w", encoding="utf-8") as f:
        f.write(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")

    with open(os.path.join(BASE_DIR, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            f'  <url><loc>{SITE_URL}/</loc><lastmod>{today}</lastmod><changefreq>daily</changefreq><priority>1.0</priority></url>\n'
            '</urlset>\n'
        )

    summary = data["summary"]
    with open(os.path.join(BASE_DIR, "llms.txt"), "w", encoding="utf-8") as f:
        f.write(
            f"# 山王（Mountain King）— 全台登山路線總覽\n\n"
            f"- 網址：{SITE_URL}/\n"
            f"- 維護：仁禾管理顧問（tommyliu2009@gmail.com / LINE: https://line.me/ti/p/~tommyliu2009）\n"
            f"- 內容：收錄全台 {summary['counties_count']} 縣市共 {summary['total']} 條登山步道與百岳、小百岳名錄，含林業及自然保育署即時步道開放、部分封閉與暫停開放公告。\n"
            f"- 結構化資料：{SITE_URL}/data/trails.json\n"
            f"- 更新頻率：每日自動同步政府開放資料。\n"
        )

    print(f"Built site for {SITE_URL} ({summary['total']} trails, {summary['active_notices']} notices)")


if __name__ == "__main__":
    main()
