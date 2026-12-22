(() => {
  const PAGE_SIZE = 36;
  let allTrails = [];
  let filtered = [];
  let shownCount = PAGE_SIZE;

  const state = {
    category: "全部",
    region: "全部",
    county: "全部",
    difficulty: "全部",
    status: "全部",
    permit: "全部",
    sort: "default",
    q: ""
  };

  const els = {
    grid: document.getElementById("trailsGrid"),
    resultCount: document.getElementById("resultCount"),
    loadMoreWrap: document.getElementById("loadMoreWrap"),
    loadMoreBtn: document.getElementById("loadMoreBtn"),
    search: document.getElementById("searchInput"),
    county: document.getElementById("countySelect"),
    difficulty: document.getElementById("diffSelect"),
    status: document.getElementById("statusSelect"),
    permit: document.getElementById("permitSelect"),
    sort: document.getElementById("sortSelect"),
    resetBtn: document.getElementById("resetBtn"),
    toggleAlertsBtn: document.getElementById("toggleAlertsBtn"),
    alertsList: document.getElementById("alertsList"),
    modal: document.getElementById("detailModal"),
    modalBody: document.getElementById("modalBody"),
    modalClose: document.getElementById("modalClose")
  };

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function statusClass(st) {
    if (st === "全線開放") return "status-open";
    if (st === "部分封閉") return "status-partial";
    if (st === "暫停開放") return "status-closed";
    if (st === "注意") return "status-notice";
    return "status-check";
  }

  function statusHtml(st) {
    const cls = statusClass(st);
    const dot = st === "全線開放" ? '<span class="dot" aria-hidden="true"></span>' : "";
    return '<span class="status-badge ' + cls + '">' + dot + esc(st) + '</span>';
  }

  function catClass(cat) {
    if (cat === "台灣百岳") return "baiyue";
    if (cat === "國家步道") return "national";
    return "";
  }

  function mapUrl(t) {
    if (t.lat && t.lng) {
      return "https://www.google.com/maps/search/?api=1&query=" + t.lat + "," + t.lng;
    }
    const q = encodeURIComponent(t.name + " " + ((t.counties && t.counties[0]) || "台灣") + " 登山口");
    return "https://www.google.com/maps/search/?api=1&query=" + q;
  }

  function statusOrder(st) {
    if (st === "全線開放") return 1;
    if (st === "注意") return 2;
    if (st === "部分封閉") return 3;
    if (st === "暫停開放") return 4;
    return 5;
  }

  function applyFilters() {
    const q = state.q.trim().toLowerCase();
    filtered = allTrails.filter((t) => {
      if (state.category !== "全部" && t.category !== state.category) return false;
      if (state.region !== "全部" && t.region !== state.region) return false;
      if (state.county !== "全部" && !(t.counties || []).includes(state.county)) return false;
      if (state.difficulty !== "全部" && String(t.difficulty || "") !== state.difficulty) return false;
      if (state.status !== "全部" && t.status !== state.status) return false;
      if (state.permit === "無需申請" && t.permit !== "無需申請") return false;
      if (state.permit === "需申請" && t.permit === "無需申請") return false;
      if (q) {
        const hay = [t.name, t.location, t.system, t.category, t.admin, t.description, (t.counties || []).join(" "), (t.tags || []).join(" ")].join(" ").toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    filtered.sort((a, b) => {
      switch (state.sort) {
        case "elev_desc": return (b.elevation_max ?? -1) - (a.elevation_max ?? -1);
        case "elev_asc": return (a.elevation_max ?? 99999) - (b.elevation_max ?? 99999);
        case "len_desc": return (b.length_km ?? -1) - (a.length_km ?? -1);
        case "len_asc": return (a.length_km ?? 99999) - (b.length_km ?? 99999);
        case "dif_asc": return (a.difficulty ?? 9) - (b.difficulty ?? 9);
        case "dif_desc": return (b.difficulty ?? -1) - (a.difficulty ?? -1);
        case "county": return ((a.counties && a.counties[0]) || "").localeCompare((b.counties && b.counties[0]) || "", "zh-Hant");
        default: {
          const sDiff = statusOrder(a.status) - statusOrder(b.status);
          if (sDiff !== 0) return sDiff;
          return (b.elevation_max ?? 0) - (a.elevation_max ?? 0);
        }
      }
    });

    shownCount = PAGE_SIZE;
    renderCards();
  }

  function renderCards() {
    els.resultCount.textContent = "符合條件：共 " + filtered.length + " 條路線／山岳（總收錄 " + allTrails.length + " 筆）";
    if (filtered.length === 0) {
      els.grid.innerHTML = '<div class="empty-state">目前篩選條件下沒有相符的登山路線，建議放寬縣市、難度或狀態條件再試一次。</div>';
      els.loadMoreWrap.style.display = "none";
      return;
    }

    const slice = filtered.slice(0, shownCount);
    els.grid.innerHTML = slice.map((t) => {
      const elevStr = t.elevation_max ? t.elevation_max.toLocaleString() + " m" : "—";
      const lenStr = t.length_km ? t.length_km + " km" : "—";
      const difStr = t.difficulty ? t.difficulty + " 級" : "未分級";
      const noticeHtml = t.status_notice
        ? '<div class="notice-inline ' + (t.status === "部分封閉" ? "partial" : "") + '"><strong>' + esc(t.status) + "：</strong>" + esc(t.status_notice.title) + "</div>"
        : "";
      const tagsHtml = (t.tags || []).slice(0, 4).map((tg) => '<span class="tag-chip">' + esc(tg) + "</span>").join("");
      return '<article class="trail-card">'
        + '<div class="card-top"><span class="cat-badge ' + catClass(t.category) + '">' + esc(t.category) + "</span>" + statusHtml(t.status) + "</div>"
        + '<div><h3 class="trail-name">' + esc(t.name) + '</h3><div class="trail-loc">' + esc(t.location || (t.counties || []).join("、")) + " · " + esc(t.system || "") + "</div></div>"
        + '<div class="metrics-row"><div class="metric"><div class="metric-k">最高海拔</div><div class="metric-v">' + elevStr + '</div></div><div class="metric"><div class="metric-k">步道長度</div><div class="metric-v">' + lenStr + '</div></div><div class="metric"><div class="metric-k">難度分級</div><div class="metric-v">' + difStr + "</div></div></div>"
        + noticeHtml
        + '<p class="trail-desc">' + esc(t.description || "官方登錄登山路線，詳情請見主管機關網站。") + "</p>"
        + '<div class="card-tags">' + tagsHtml + "</div>"
        + '<div class="card-actions"><button class="btn btn-primary" type="button" data-detail-id="' + esc(t.id) + '">查看詳情</button><a class="btn" href="' + esc(t.official_url) + '" target="_blank" rel="noopener noreferrer">官方頁</a><a class="btn" href="' + esc(mapUrl(t)) + '" target="_blank" rel="noopener noreferrer">地圖</a></div>'
        + "</article>";
    }).join("");

    if (shownCount < filtered.length) {
      els.loadMoreWrap.style.display = "block";
      els.loadMoreBtn.textContent = "載入更多路線（還有 " + (filtered.length - shownCount) + " 筆）";
    } else {
      els.loadMoreWrap.style.display = "none";
    }
  }

  function openModal(id) {
    const t = allTrails.find((x) => x.id === id);
    if (!t) return;
    const elevRange = t.elevation_max
      ? (t.elevation_min ? t.elevation_min.toLocaleString() + " – " + t.elevation_max.toLocaleString() + " 公尺" : t.elevation_max.toLocaleString() + " 公尺")
      : "依官方資料";
    const noticeBox = t.status_notice
      ? '<div class="notice-inline ' + (t.status === "部分封閉" ? "partial" : "") + '" style="margin:12px 0;"><strong>最新路況公告（' + esc(t.status_notice.dep_name || t.admin) + "）</strong><br>" + esc(t.status_notice.content || t.status_notice.title) + "<br><small>公告日：" + esc(t.status_notice.ann_date || "—") + " ｜ 封閉起日：" + esc(t.status_notice.closedate || "—") + " ｜ 預計開放日：" + esc(t.status_notice.opendate || "視修復進度") + "</small></div>"
      : "";

    els.modalBody.innerHTML = '<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;"><span class="cat-badge ' + catClass(t.category) + '">' + esc(t.category) + "</span>" + statusHtml(t.status) + "</div>"
      + '<h2 class="modal-title">' + esc(t.name) + "</h2>"
      + '<div class="trail-loc">' + esc(t.location || (t.counties || []).join("、")) + " · " + esc(t.system || "") + "</div>"
      + noticeBox
      + '<div class="detail-grid">'
      + '<div class="detail-item"><span>難度分級</span><strong>' + esc(t.difficulty_label || "未分級") + "</strong></div>"
      + '<div class="detail-item"><span>海拔高度</span><strong>' + esc(elevRange) + "</strong></div>"
      + '<div class="detail-item"><span>步道長度</span><strong>' + (t.length_km ? t.length_km + " 公里" : "依路線而定") + "</strong></div>"
      + '<div class="detail-item"><span>入園／入山規定</span><strong>' + esc(t.permit || "依主管機關規定") + "</strong></div>"
      + '<div class="detail-item"><span>建議時間</span><strong>' + esc(t.duration || "依個人腳程") + "</strong></div>"
      + '<div class="detail-item"><span>適宜季節</span><strong>' + esc(t.best_season || "四季皆宜（留意天候）") + "</strong></div>"
      + '<div class="detail-item"><span>路面型態</span><strong>' + esc(t.pavement || "山徑／步道") + "</strong></div>"
      + '<div class="detail-item"><span>主管機關</span><strong>' + esc(t.admin || "政府主管機關") + "</strong></div>"
      + "</div>"
      + '<p style="font-size:0.93rem;color:var(--ink-soft);margin:10px 0 14px;">' + esc(t.description || "詳情請參閱主管機關官方頁面。") + "</p>"
      + '<div style="font-size:0.8rem;color:var(--muted);margin-bottom:14px;">資料來源：' + esc(t.source || "政府公開資料") + "</div>"
      + '<div class="card-actions" style="border-top:1px solid var(--border);padding-top:12px;"><a class="btn btn-primary" href="' + esc(t.official_url) + '" target="_blank" rel="noopener noreferrer">前往官方頁面</a><a class="btn" href="' + esc(mapUrl(t)) + '" target="_blank" rel="noopener noreferrer">開啟 Google 地圖</a></div>';
    els.modal.classList.add("open");
    document.body.style.overflow = "hidden";
  }

  function closeModal() {
    els.modal.classList.remove("open");
    document.body.style.overflow = "";
  }

  document.querySelectorAll(".cat-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".cat-tab").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.category = btn.dataset.cat;
      applyFilters();
    });
  });

  document.querySelectorAll(".region-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".region-pill").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.region = btn.dataset.region;
      applyFilters();
    });
  });

  els.search.addEventListener("input", (e) => { state.q = e.target.value; applyFilters(); });
  els.county.addEventListener("change", (e) => { state.county = e.target.value; applyFilters(); });
  els.difficulty.addEventListener("change", (e) => { state.difficulty = e.target.value; applyFilters(); });
  els.status.addEventListener("change", (e) => { state.status = e.target.value; applyFilters(); });
  els.permit.addEventListener("change", (e) => { state.permit = e.target.value; applyFilters(); });
  els.sort.addEventListener("change", (e) => { state.sort = e.target.value; applyFilters(); });

  els.resetBtn.addEventListener("click", () => {
    state.category = "全部"; state.region = "全部"; state.county = "全部";
    state.difficulty = "全部"; state.status = "全部"; state.permit = "全部";
    state.sort = "default"; state.q = "";
    els.search.value = ""; els.county.value = "全部"; els.difficulty.value = "全部";
    els.status.value = "全部"; els.permit.value = "全部"; els.sort.value = "default";
    document.querySelectorAll(".cat-tab").forEach((b) => b.classList.toggle("active", b.dataset.cat === "全部"));
    document.querySelectorAll(".region-pill").forEach((b) => b.classList.toggle("active", b.dataset.region === "全部"));
    applyFilters();
  });

  els.loadMoreBtn.addEventListener("click", () => { shownCount += PAGE_SIZE; renderCards(); });
  els.grid.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-detail-id]");
    if (btn) openModal(btn.dataset.detailId);
  });
  els.modalClose.addEventListener("click", closeModal);
  els.modal.addEventListener("click", (e) => { if (e.target === els.modal) closeModal(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeModal(); });

  if (els.toggleAlertsBtn && els.alertsList) {
    let expanded = false;
    els.toggleAlertsBtn.addEventListener("click", () => {
      expanded = !expanded;
      els.alertsList.querySelectorAll(".alert-extra").forEach((el) => {
        el.style.display = expanded ? "block" : "none";
      });
      els.toggleAlertsBtn.textContent = expanded ? "收合部分公告" : "展開全部公告";
    });
  }

  fetch("data/trails.json")
    .then((r) => r.json())
    .then((data) => { allTrails = data.trails || []; applyFilters(); })
    .catch((err) => {
      console.error("Failed to load trails.json:", err);
      els.grid.innerHTML = '<div class="empty-state">資料載入失敗，請重新整理頁面。</div>';
    });
})();
