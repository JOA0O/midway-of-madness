/* Dota 2 迷乱奇境助手 — 极简 5 阶段模块化前端 */

const BOSS_SHORT_TIPS = {
  maelrawn_construct: "死伤是双鬼2倍且金少5% · 散开横移躲双控",
  clockwork_savior: "纯魔伤高爆(护甲无用) · 优先拆守卫断吸血",
  twin_lifestealers: "一幕最简单+金币最高 · 物理低爆，高甲坦轻松抗",
  etherean_construct: "通过率仅91%高魔伤 · 战前买廉价魔抗，打完丢地上防污染货池",
  rogue_replica: "二幕最简单+奖励最好 · 躲风暴之拳与正面顺劈",
  elemental_mimic: "高魔伤 · 报出被模仿技能，躲波浪与爆发落点",
  coriokchi: "73.5万物理等效血/35%魔抗(魔伤快3倍) · 奇迹之轮59%致死躲侧翼/吹风",
};

const ROUTE_SHORT = { attack: "物理", spell: "法术", cooldown: "冷却", survival: "生存" };

const state = {
  heroes: [],
  heroById: {},
  difficulties: [],
  diffById: {},
  presetSquads: [],
  overlayMode: false,
  hudEnabled: true,
  leftHudEnabled: true,
  squad: [null, null, null, null],
  myHeroId: null,
  difficulty: "clown",
  route: "auto",
  specialBuildId: "",
  ownedMaterials: new Set(),
  ownedSouvenirs: new Set(),
  ownedAugments: new Set(),
  livesLeft: 2,
  hpPct: 100,
  cogBudget: Number(localStorage.getItem("d2mm_cogs") || 200),
  shopGold: 1500,
  shopFreeRerolls: 0,
  shopRerollCost: 100,
  shopAct: 1,
  currentShopItems: [],
  manualShopItems: [],
  manualPickCandidates: [],
  activeStage: "pregame", // pregame | act1 | act2 | act3 | live
  layoutMode: "wide",     // wide | compact | pill
  pinned: true,
  opacityIdx: 0,
  opacityLevels: [96, 84, 70],
  lastAnalysis: null,
  pickerIndex: null,
  gsiStatus: null,
  gsiLive: null,
  heroLevel: 0,
};

const $ = (id) => document.getElementById(id);
let toastTimer = null;
function showToast(text, type = "info") {
  const el = $("toast");
  el.textContent = text;
  el.className = `toast toast-${type}`;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.add("hidden"), 2600);
}
const getHero = (id) => state.heroById[String(id)] || null;

// ------------------------------------------------------------------
// 初始化 & SSE
// ------------------------------------------------------------------
async function bootstrap() {
  try {
    const data = await (await fetch("/api/bootstrap")).json();
    state.heroes = data.heroes || [];
    state.heroById = Object.fromEntries(state.heroes.map((h) => [h.id, h]));
    state.difficulties = data.difficulties || [];
    state.diffById = Object.fromEntries(state.difficulties.map((d) => [d.id, d]));
    state.presetSquads = data.preset_squads || [];
    state.overlayMode = Boolean(data.overlay_mode);
    state.hudEnabled = Boolean(data.hud_enabled);
    state.leftHudEnabled = data.left_hud_enabled !== false;
    state.gsiStatus = data.gsi_status || null;
    state.gsiLive = data.gsi_live || null;

    updateHudToggleBtn();
    updateLeftHudToggleBtn();
    updateGsiBadge();

    const diffHtml = state.difficulties.map((d) => `<option value="${d.id}">${d.name_zh}</option>`).join("");
    $("difficultySelect").innerHTML = diffHtml;
    $("difficultySelectMini").innerHTML = diffHtml;
    const savedDiff = localStorage.getItem("d2mm_diff");
    if (savedDiff && state.diffById[savedDiff]) state.difficulty = savedDiff;
    $("difficultySelect").value = state.difficulty;
    $("difficultySelectMini").value = state.difficulty;

    $("presetSquadSelect").innerHTML =
      `<option value="">推荐小队…</option>` +
      state.presetSquads.map((sq, i) => `<option value="${i}">${sq.name}</option>`).join("");

    if (!window.pywebview) $("winControls").style.display = "none";

    renderSlots();
    connectEvents();
  } catch (err) {
    showToast(`初始化失败: ${err.message}`, "error");
  }
}

function connectEvents() {
  const es = new EventSource("/api/events");
  es.addEventListener("toast", (ev) => {
    try {
      const m = JSON.parse(ev.data);
      showToast(m.text, m.type || "info");
    } catch {}
  });
  es.addEventListener("scan_result", (ev) => {
    try {
      applyScanResult(JSON.parse(ev.data));
    } catch {}
  });
  es.addEventListener("gsi_update", (ev) => {
    try {
      applyGsiUpdate(JSON.parse(ev.data));
    } catch {}
  });
  es.addEventListener("left_hud_state", (ev) => {
    try {
      const d = JSON.parse(ev.data);
      state.leftHudEnabled = Boolean(d.enabled);
      updateLeftHudToggleBtn();
    } catch {}
  });
}

function updateLeftHudToggleBtn() {
  const b = $("btnToggleLeftHud");
  if (!b) return;
  b.textContent = state.leftHudEnabled ? "🧭 道中构筑:开" : "🧭 道中构筑:关";
  b.className = state.leftHudEnabled ? "btn btn-gold pill-hide" : "btn btn-ghost pill-hide";
}

function updateGsiBadge() {
  const el = $("btnGsiBadge");
  if (!el) return;
  if (state.gsiLive && state.gsiLive.connected) {
    const g = state.gsiLive.gold != null ? `${state.gsiLive.gold}金` : "";
    const lv = state.gsiLive.hero_level ? `Lv${state.gsiLive.hero_level}` : "";
    el.textContent = `🟢 GSI ${[lv, g].filter(Boolean).join("·")}`;
    el.className = "pill pill-good pill-hide no-drag";
  } else if (state.gsiStatus && state.gsiStatus.installed) {
    el.textContent = "🔌 GSI就绪";
    el.className = "pill pill-gold pill-hide no-drag";
  } else {
    el.textContent = "🔌 装GSI";
    el.className = "pill pill-muted pill-hide no-drag";
  }
}

async function installGsiOneClick() {
  try {
    const data = await (await fetch("/api/gsi/install", { method: "POST" })).json();
    state.gsiStatus = data.status || state.gsiStatus;
    updateGsiBadge();
    showToast(data.message || (data.ok ? "GSI 安装成功" : "安装失败"), data.ok ? "success" : "warn");
  } catch (err) {
    showToast(`GSI 安装失败: ${err.message}`, "error");
  }
}

function applyGsiUpdate(g) {
  state.gsiLive = g;
  if (g.gold != null) {
    state.shopGold = g.gold;
    $("shopGoldInput").value = String(g.gold);
  }
  if (g.hero_level) {
    state.heroLevel = g.hero_level;
  }
  if (g.estimated_lives_left != null) {
    state.livesLeft = g.estimated_lives_left;
  }
  if (g.hp_pct != null) {
    state.hpPct = g.hp_pct;
  }
  updateGsiBadge();

  let needReanalyze = false;
  if (g.hero_id && getHero(g.hero_id) && state.myHeroId !== g.hero_id) {
    state.myHeroId = g.hero_id;
    if (!state.squad.some((x) => x && x.hero_id === g.hero_id)) {
      const emptyIdx = state.squad.findIndex((x) => !x);
      state.squad[emptyIdx >= 0 ? emptyIdx : 0] = { hero_id: g.hero_id, source: "gsi", confidence: 1.0 };
    }
    renderSlots();
    needReanalyze = true;
  }
  if (Array.isArray(g.owned_materials)) {
    const prevKey = Array.from(state.ownedMaterials).sort().join(",");
    const nextKey = [...g.owned_materials].sort().join(",");
    if (prevKey !== nextKey) {
      state.ownedMaterials = new Set(g.owned_materials);
      needReanalyze = true;
    }
  }
  if (g.inferred_stage && state.activeStage !== "live" && g.inferred_stage !== state.activeStage) {
    switchStage(g.inferred_stage);
  }
  if (needReanalyze && state.myHeroId) {
    runAnalysis();
  } else if (state.lastAnalysis) {
    highlightCurrentLevelCell();
  }
}

function highlightCurrentLevelCell() {
  const nextLv = state.heroLevel > 0 ? Math.min(18, state.heroLevel + (state.gsiLive?.ability_points > 0 ? 0 : 1)) : 0;
  $("skillLevelsGrid").querySelectorAll(".lv-cell").forEach((cell, i) => {
    cell.classList.toggle("cur-lv", nextLv > 0 && i + 1 === nextLv);
  });
}

// ------------------------------------------------------------------
// 阶段切换（只渲染/展示当前阶段模块）
// ------------------------------------------------------------------
function switchStage(stage) {
  state.activeStage = stage;
  if (stage === "act1") state.shopAct = 1;
  else if (stage === "act2") state.shopAct = 2;
  else if (stage === "act3") state.shopAct = 3;

  $("stageTabs").querySelectorAll(".stage-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.stage === stage);
  });
  document.querySelectorAll(".stage-pane").forEach((p) => {
    p.classList.toggle("hidden", p.dataset.pane !== stage);
  });
}

// ------------------------------------------------------------------
// 小队选人 & 极简折叠条
// ------------------------------------------------------------------
function renderSlots() {
  const box = $("squadSlots");
  box.innerHTML = "";
  state.squad.forEach((entry, idx) => {
    const div = document.createElement("div");
    const isMe = entry && entry.hero_id === state.myHeroId;
    div.className = `hero-slot ${entry ? "filled" : ""} ${isMe ? "is-me" : ""}`;
    if (!entry) {
      div.innerHTML = `<span style="font-size:18px;color:var(--text-muted);">+</span><span class="slot-name">队员 #${idx + 1}</span>`;
      div.onclick = () => openHeroPicker(idx);
    } else {
      const h = getHero(entry.hero_id);
      div.innerHTML = `
        ${isMe ? `<span class="slot-me-star">★我</span>` : ""}
        <img src="${h?.image || ""}" alt="" />
        <span class="slot-name">${h?.name_zh || entry.hero_id}</span>
        <button class="slot-edit-btn" title="更换">✎</button>
      `;
      div.onclick = (e) => {
        if (e.target.classList.contains("slot-edit-btn")) {
          e.stopPropagation();
          openHeroPicker(idx);
          return;
        }
        state.myHeroId = entry.hero_id;
        localStorage.setItem("d2mm_last_hero", entry.hero_id);
        renderSlots();
        runAnalysis();
      };
    }
    box.appendChild(div);
  });
}

function renderMiniSquadBar(analysis) {
  $("squadMiniBar").classList.remove("hidden");
  $("rosterCard").classList.add("hidden");

  const av = $("miniSquadAvatars");
  av.innerHTML = "";
  (analysis.squad || []).forEach((h) => {
    const isMe = h.id === state.myHeroId;
    const chip = document.createElement("div");
    chip.className = `mini-hero-chip ${isMe ? "is-me" : ""}`;
    chip.title = "点击设为自己";
    chip.innerHTML = `<img src="${h.image}" alt="" /><span>${isMe ? "★" : ""}${h.name_zh}</span>`;
    chip.onclick = () => {
      if (state.myHeroId !== h.id) {
        state.myHeroId = h.id;
        runAnalysis();
      }
    };
    av.appendChild(chip);
  });

  const rt = $("routeTabsMini");
  rt.innerHTML = "";
  const autoBtn = document.createElement("button");
  autoBtn.className = `route-pill ${state.route === "auto" ? "active" : ""}`;
  autoBtn.textContent = "自动收束";
  autoBtn.title = "从首个拿到的纪念品/强化起自动收束流派";
  autoBtn.onclick = () => { state.route = "auto"; runAnalysis(); };
  rt.appendChild(autoBtn);

  (analysis.routes?.options || []).forEach((opt) => {
    const b = document.createElement("button");
    b.className = `route-pill ${state.route === opt.id ? "active" : ""}`;
    b.textContent = `${ROUTE_SHORT[opt.id] || opt.name_zh} ${opt.pct || 0}%`;
    b.onclick = () => {
      state.route = state.route === opt.id ? "auto" : opt.id;
      runAnalysis();
    };
    rt.appendChild(b);
  });
}

function openHeroPicker(idx) {
  state.pickerIndex = idx;
  $("heroSearchInput").value = "";
  renderPickerGrid("");
  $("heroModal").classList.remove("hidden");
  setTimeout(() => $("heroSearchInput").focus(), 25);
}

function renderPickerGrid(query) {
  const q = query.trim().toLowerCase();
  const used = new Set(state.squad.filter(Boolean).map((x) => x.hero_id));
  const grid = $("heroPickerGrid");
  grid.innerHTML = "";

  const clearBtn = document.createElement("div");
  clearBtn.className = "picker-item";
  clearBtn.innerHTML = `<div style="height:44px;display:grid;place-items:center;font-size:18px;color:#ef5f5f;">✕</div><div class="picker-zh">清空</div>`;
  clearBtn.onclick = () => {
    state.squad[state.pickerIndex] = null;
    $("heroModal").classList.add("hidden");
    renderSlots();
  };
  grid.appendChild(clearBtn);

  state.heroes
    .filter((h) => !q || h.name_zh.toLowerCase().includes(q) || h.name_en.toLowerCase().includes(q))
    .forEach((h) => {
      const el = document.createElement("div");
      el.className = `picker-item ${used.has(h.id) ? "used" : ""}`;
      el.innerHTML = `<img src="${h.image}" alt="" loading="lazy" /><div class="picker-zh">${h.name_zh} <span class="grade-chip grade-${h.tier}" style="height:15px;font-size:9.5px;min-width:16px;">${h.tier}</span></div>`;
      el.onclick = () => {
        state.squad = state.squad.map((x) => (x && x.hero_id === h.id ? null : x));
        state.squad[state.pickerIndex] = { hero_id: h.id, source: "manual", confidence: 1.0 };
        if (!state.myHeroId || state.pickerIndex === 0) state.myHeroId = h.id;
        $("heroModal").classList.add("hidden");
        renderSlots();
        runAnalysis();
      };
      grid.appendChild(el);
    });
}

// ------------------------------------------------------------------
// 截屏识别（自动跳转到对应阶段）
// ------------------------------------------------------------------
function currentContextPayload() {
  const allyIds = state.squad.filter(Boolean).map((x) => x.hero_id);
  return {
    my_hero_id: state.myHeroId || allyIds[0] || "gyrocopter",
    ally_hero_ids: allyIds,
    difficulty: state.difficulty,
    route: state.route,
    special_build_id: state.specialBuildId || "",
    owned_materials: Array.from(state.ownedMaterials),
    owned_souvenirs: Array.from(state.ownedSouvenirs),
    owned_augments: Array.from(state.ownedAugments),
    cog_budget: state.cogBudget,
    current_gold: state.shopGold,
    free_rerolls: state.shopFreeRerolls,
    reroll_cost: state.shopRerollCost,
    act: state.shopAct,
    lives_left: state.livesLeft,
    hp_pct: state.hpPct,
  };
}

async function triggerScreenScan() {
  $("btnScan").disabled = true;
  try {
    const resp = await fetch("/api/vision/scan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(currentContextPayload()),
    });
    const data = await resp.json();
    if (!data.ok) throw new Error(data.error || "识别失败");
    applyScanResult(data.scan);
  } catch (err) {
    showToast(`识屏失败: ${err.message}`, "error");
  } finally {
    $("btnScan").disabled = false;
  }
}

async function uploadImageForScan(fileOrBlob) {
  const fd = new FormData();
  fd.append("file", fileOrBlob, "screen.png");
  const data = await (await fetch("/api/vision/upload", { method: "POST", body: fd })).json();
  if (data.ok) applyScanResult(data.scan);
}

function applyScanResult(scan) {
  const squad = scan.squad || [];
  const cards = scan.pick_cards || [];
  const shopItems = scan.shop_items || [];

  if (scan.preview_base64) {
    $("scanInfoBar").classList.remove("hidden");
    $("scanSummaryText").textContent = `识屏 ${scan.elapsed_ms || 0}ms · ${shopItems.length}商店 / ${cards.length}卡 / ${squad.length}人`;
    $("scanPreviewImg").src = scan.preview_base64;
  }

  if (squad.length > 0 && ((cards.length < 2 && shopItems.length < 2) || !state.myHeroId)) {
    state.squad = [null, null, null, null];
    squad.slice(0, 4).forEach((x, i) => (state.squad[i] = x));
    state.myHeroId = state.myHeroId && squad.some((x) => x.hero_id === state.myHeroId) ? state.myHeroId : squad[0].hero_id;
    renderSlots();
    runAnalysis();
  }

  if (shopItems.length > 0) {
    state.currentShopItems = shopItems;
    const sig = scan.shop_signals || {};
    if (sig.detected_gold != null) state.shopGold = sig.detected_gold;
    if (sig.detected_reroll_cost != null) state.shopRerollCost = sig.detected_reroll_cost;
    if (sig.detected_free_reroll) state.shopFreeRerolls = Math.max(1, state.shopFreeRerolls);
    switchStage("live");
    if (scan.shop_eval) renderShopEvaluation(scan.shop_eval);
    else evaluateShopShelf(shopItems);
  } else if (cards.length > 0) {
    switchStage("live");
    if (scan.choice_eval) renderPickEvaluation(scan.choice_eval);
    else evaluateCandidates(cards);
  }
}

// ------------------------------------------------------------------
// 核心分析与 5 阶段模块化极简渲染
// ------------------------------------------------------------------
async function runAnalysis() {
  const filled = state.squad.filter(Boolean);
  if (!filled.length) return;
  if (!state.myHeroId || !filled.some((x) => x.hero_id === state.myHeroId)) {
    state.myHeroId = filled[0].hero_id;
  }

  $("emptyState").classList.add("hidden");
  $("loadingState").classList.remove("hidden");
  try {
    const data = await (
      await fetch("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(currentContextPayload()),
      })
    ).json();
    if (!data.ok) throw new Error(data.error || "分析失败");
    state.lastAnalysis = data.analysis;
    renderAllStages(data.analysis);
    $("btnCopySummaryTop").disabled = false;
  } catch (err) {
    showToast(`分析失败: ${err.message}`, "error");
  } finally {
    $("loadingState").classList.add("hidden");
  }
}

function makeIconCard(item, opts = {}) {
  const el = document.createElement("div");
  const isStar = opts.star || item.grade === "S";
  const isOwned = opts.owned;
  el.className = `ic-card ${isStar ? "star" : ""} ${isOwned ? "owned" : ""} ${opts.skip ? "skip" : ""}`;
  el.title = opts.tooltip || item.reason || item.summary || item.name_zh || "";
  el.innerHTML = `
    ${item.icon_url ? `<img src="${item.icon_url}" alt="" />` : ""}
    <div style="min-width:0;flex:1;">
      <div class="ic-name">${isOwned ? "✓ " : isStar ? "★ " : ""}${item.name_zh}</div>
      <div class="ic-sub">
        ${item.grade ? `<span class="grade-chip grade-${item.grade}" style="height:15px;font-size:9.5px;min-width:16px;padding:0 3px;">${item.grade}</span>` : ""}
        <span>${opts.sub || item.badge || item.cost_label || ""}</span>
      </div>
    </div>
  `;
  if (opts.onClick) el.onclick = opts.onClick;
  return el;
}

function renderAntiquesCompact(containerId, antiques) {
  $(containerId).innerHTML = antiques
    .map((aq) => {
      const rec = (aq.recipes || [])[0];
      const ings = rec
        ? rec.ingredients
            .map((i) => `<span class="ing-mini ${i.owned ? "owned" : ""}">${i.icon_url ? `<img src="${i.icon_url}" />` : ""}${i.owned ? "✓" : ""}${i.name_zh}</span>`)
            .join("+")
        : "";
      const pctBadge = aq.completion_pct > 0 ? `<span class="pill pill-good">差${aq.remaining_cost}金</span>` : `<span class="hint-mini">${aq.item_cost}金</span>`;
      return `
        <div class="aq-mini ${aq.completion_pct > 0 ? "hot" : ""}" title="${aq.short_summary}">
          <div class="aq-top">
            <img src="${aq.icon_url}" alt="" />
            <div style="flex:1;min-width:0;">
              <div class="ic-name">${aq.name_zh}</div>
              <div class="ic-sub"><span class="grade-chip grade-${aq.grade}" style="height:15px;font-size:9.5px;">${aq.grade}</span>${pctBadge}</div>
            </div>
          </div>
          <div class="aq-ings">${ings}</div>
        </div>`;
    })
    .join("");
}

function renderAllStages(a) {
  $("resultsWrap").classList.remove("hidden");
  renderMiniSquadBar(a);

  // ---------- 实时局势 & 流派渐进收束状态条 ----------
  const sit = a.situation || {};
  const conv = a.convergence || {};
  const bar = $("situationBar");
  bar.className = `situation-bar tone-${sit.tone || "good"}`;
  const pill = $("sitStatusPill");
  pill.textContent = sit.status_tag || conv.stage_zh || "探索期";
  pill.className = `pill pill-${sit.tone === "warn" ? "warn" : sit.tone === "good" ? "good" : "gold"}`;
  $("sitPriorityCmd").textContent = sit.priority_cmd || conv.summary || "";
  $("sitPriorityCmd").title = (sit.alerts || []).join("；") || conv.summary || "";

  $("convProbsRow").innerHTML = (conv.route_probs || [])
    .slice(0, 3)
    .map((p, i) => `<span class="conv-pill ${i === 0 && conv.lock_pct > 0 ? "top" : ""}">${p.short} ${p.pct}%</span>`)
    .join("");

  const lvBtn = $("btnLivesToggle");
  lvBtn.textContent = `❤ 命:${state.livesLeft}`;
  lvBtn.className = `pill ${state.livesLeft === 0 ? "pill-warn" : state.livesLeft === 1 ? "pill-gold" : "pill-good"}`;

  // ---------- ⓪ 开局前 ----------
  $("squadGradeBadge").textContent = `${a.squad_analysis.grade} 级`;
  $("squadGradeBadge").className = `grade-chip grade-${a.squad_analysis.grade}`;
  $("roleChips").innerHTML = (a.squad_analysis.role_bars || [])
    .map((b) => `<span class="role-chip ${b.ok ? "" : "miss"}">${b.label} ${b.ok ? "✓" : "缺"}</span>`)
    .join("");

  // 本英雄四位一体通关配装与道中总览（全 31 位英雄覆盖：核心常规装 + 纪念品 + 强化 + 四阶段道中）
  const hp = a.hero_build_profile || null;

  // ---------- R0 首件纪念品一键定路线条 ----------
  const fsvBar = $("firstSouvenirBar");
  if (fsvBar && hp) {
    fsvBar.classList.remove("hidden");
    const activeRt = hp.active_souvenir_route || null;
    if (activeRt) {
      fsvBar.className = "first-sv-bar locked";
      fsvBar.innerHTML = `
        <div class="fsv-locked-left">
          ${activeRt.anchor_souvenir_icon ? `<img class="fsv-ico" src="${activeRt.anchor_souvenir_icon}" alt="" />` : ""}
          <span class="fsv-badge">🎯 已定路线</span>
          <b class="fsv-rt-name">${activeRt.route_name}</b>
          <span class="fsv-sub">以「${activeRt.anchor_souvenir_name}」为核心 · 装备/强化/饰品/右侧合成树已全围绕构筑</span>
        </div>
        <button id="btnResetAnchorSv" class="btn btn-xs btn-ghost">↺ 换首件</button>
      `;
      const rstBtn = $("btnResetAnchorSv");
      if (rstBtn) {
        rstBtn.onclick = () => {
          state.ownedSouvenirs.delete(activeRt.anchor_souvenir_id);
          runAnalysis();
          showToast("已解除首件路线锁定，请点选本局第 1 件纪念品", "info");
        };
      }
    } else {
      fsvBar.className = "first-sv-bar";
      const opts = hp.starter_souvenirs || [];
      const chipsHtml = opts
        .map(
          (s) => `
          <button class="fsv-pick-btn ${s.is_exclusive ? "excl" : ""}" data-sv-id="${s.id}" title="${s.summary || ""}">
            ${s.icon_url ? `<img class="fsv-ico-sm" src="${s.icon_url}" alt="" />` : ""}
            <span>${s.name_zh}</span>
            <em class="fsv-hint">${s.route_hint}</em>
          </button>`
        )
        .join("");
      fsvBar.innerHTML = `
        <div class="fsv-prompt">🧭 <b>选完第 1 件纪念品？点一下锁定本局路线：</b></div>
        <div class="fsv-opts-row">${chipsHtml}</div>
      `;
      fsvBar.querySelectorAll(".fsv-pick-btn").forEach((btn) => {
        btn.onclick = () => {
          const sid = btn.dataset.svId || "";
          if (!sid) return;
          // 将该首件纪念品放到 ownedSouvenirs 首位作为定路线锚点
          const rest = Array.from(state.ownedSouvenirs).filter((x) => x !== sid);
          state.ownedSouvenirs = new Set([sid, ...rest]);
          runAnalysis();
          showToast("🎯 已按首件纪念品锁定路线！后续装备/强化/饰品与右侧合成树已同步切换", "success");
        };
      });
    }
  } else if (fsvBar) {
    fsvBar.classList.add("hidden");
  }

  const hpCard = $("heroProfileCard");
  if (hp && hpCard) {
    hpCard.classList.remove("hidden");
    const coreItemsHtml = (hp.core_items || [])
      .map(
        (it) => `
        <div class="hp-item ${it.owned ? "owned" : ""}" title="${it.reason || ""}">
          ${it.icon_url ? `<img class="hp-ico" src="${it.icon_url}" alt="" />` : ""}
          <div class="hp-it-txt">
            <div class="hp-it-nm">${it.owned ? "✓ " : ""}${it.name_zh}</div>
            <div class="hp-it-sub">${it.reason || ""}</div>
          </div>
        </div>`
      )
      .join("");
    const optAqHtml = (hp.optional_antiques || [])
      .map((aq) => `<span class="hp-aq-chip">${aq.owned ? "✓" : ""}${aq.name_zh}</span>`)
      .join("");
    const svExcl = ((hp.core_souvenirs || {}).exclusive || [])
      .map((s) => `<span class="hp-sv-chip excl ${s.owned ? "owned" : ""}" title="${s.summary || ""}">${s.icon_url ? `<img src="${s.icon_url}" alt="" />` : ""}${s.owned ? "✓ " : "专·"}${s.name_zh}</span>`)
      .join("");
    const svShared = ((hp.core_souvenirs || {}).shared || [])
      .map((s) => `<span class="hp-sv-chip ${s.owned ? "owned" : ""}" title="${s.summary || ""}">${s.icon_url ? `<img src="${s.icon_url}" alt="" />` : ""}${s.owned ? "✓ " : ""}${s.name_zh}</span>`)
      .join("");
    const svAvoid = ((hp.core_souvenirs || {}).avoid || [])
      .map((t) => `<span class="hp-avoid-chip">✕ ${t}</span>`)
      .join("");
    const augSkills = ((hp.core_augments || {}).skills || [])
      .map((ag) => `<span class="hp-aug-chip" title="${ag.description || ""}">⚡ ${ag.name}</span>`)
      .join("");
    const plan = hp.mid_run_plan || {};
    $("heroProfileBody").innerHTML = `
      <div class="hp-arch">${hp.archetype || ""}</div>
      <div class="hp-grid">
        <div class="hp-box">
          <div class="hp-box-title">① 核心装备（常规大件为主）</div>
          <div class="hp-items-list">${coreItemsHtml}</div>
          ${optAqHtml ? `<div class="hp-opt-aq"><span class="hp-muted">🏺 古董(非必需·顺手可合)：</span>${optAqHtml}</div>` : ""}
        </div>
        <div class="hp-box">
          <div class="hp-box-title">② 核心纪念品 / 饰品</div>
          <div class="hp-chips-wrap">${svExcl}${svShared}</div>
          ${svAvoid ? `<div class="hp-avoid-row"><span class="hp-muted">避坑：</span>${svAvoid}</div>` : ""}
          <div class="hp-box-title" style="margin-top:8px;">③ 核心强化 · 插槽载体与摆位机制</div>
          <div class="hp-chips-wrap">${augSkills}</div>
          <div class="hp-tip-line">💡 ${(hp.core_augments || {}).general_tip || ""}</div>
          ${(hp.core_augments || {}).eldritch_safe ? `<div class="hp-tip-line muted">🟣 邪异取舍(背包也生效)：${hp.core_augments.eldritch_safe}</div>` : ""}
          ${(hp.win_pillars && hp.win_pillars.augment_deep_guide) ? `
          <details class="hp-aug-deep">
            <summary>📖 强化插槽深度铁律（多孔载体 / 增幅器摆位 / 7阶稀有度）</summary>
            <div class="hp-tip-line">${hp.win_pillars.augment_deep_guide.socket_rule}</div>
            <div class="hp-tip-line muted">🔌 高孔载体：${hp.win_pillars.augment_deep_guide.high_socket_items}</div>
            <div class="hp-tip-line muted">⬆ 稀有度：${hp.win_pillars.augment_deep_guide.rarity_ladder}</div>
            ${(hp.win_pillars.augment_deep_guide.placement_rules || []).map((r) => `<div class="hp-tip-line">${r}</div>`).join("")}
          </details>` : ""}
        </div>
      </div>
      <div class="hp-midrun-grid">
        <div class="hp-stage-pill"><b>一幕(R0-4)</b><span>${plan.act1 || ""}</span></div>
        <div class="hp-stage-pill"><b>二幕(R5-9)</b><span>${plan.act2 || ""}</span></div>
        <div class="hp-stage-pill"><b>三幕(R10-13)</b><span>${plan.act3 || ""}</span></div>
        <div class="hp-stage-pill boss"><b>终局王(R14-15)</b><span>${plan.boss || ""}</span></div>
      </div>
    `;

    // 同步注入到 ①一阶段 / ②二阶段 / ③终局王 顶部，道中切页一目了然
    const setMidTip = (elId, label, text) => {
      const el = $(elId);
      if (!el) return;
      if (text) {
        el.classList.remove("hidden");
        el.innerHTML = `<b>${label}</b> ${text}`;
      } else {
        el.classList.add("hidden");
      }
    };
    setMidTip("act1MidRunTip", "🧭 一幕道中要点：", plan.act1 || "");
    setMidTip("act2MidRunTip", "🧭 二幕道中要点：", plan.act2 || "");
    setMidTip("act3MidRunTip", "🧭 三幕 & 终局要点：", [plan.act3, plan.boss].filter(Boolean).join(" ｜ "));
  } else if (hpCard) {
    hpCard.classList.add("hidden");
  }

  // 局前特殊配装抉择（迷乱图鉴精选）
  const sbInfo = a.special_builds || {};
  const sbOpts = sbInfo.options || [];
  state.specialBuildId = sbInfo.selected_id || "";
  const sbCard = $("specialBuildsCard");
  if (sbOpts.length) {
    sbCard.classList.remove("hidden");
    $("btnClearSpecialBuild").classList.toggle("hidden", !state.specialBuildId);
    $("specialBuildsGrid").innerHTML = sbOpts
      .map((sb) => {
        const svHtml = (sb.souvenir_chips || [])
          .slice(0, 3)
          .map((s) => `<span class="sb-chip sb-sv">${s.icon_url ? `<img src="${s.icon_url}" alt="" />` : ""}${s.name_zh}</span>`)
          .join("");
        const itHtml = (sb.display_items || [])
          .slice(0, 5)
          .map((nm) => `<span class="sb-chip sb-item">${nm}</span>`)
          .join("");
        const augStr = (sb.key_augments || []).slice(0, 3).join(" / ");
        return `
        <div class="sb-card ${sb.selected ? "active" : ""}" data-sb-id="${sb.id}">
          <div class="sb-head">
            <div class="sb-title">${sb.selected ? "★ " : ""}${sb.name}</div>
            <div class="sb-badges">
              <span class="pill ${sb.selected ? "pill-gold" : "pill-muted"}">${sb.tag}</span>
              <span class="sb-src">${sb.source}</span>
            </div>
          </div>
          ${svHtml ? `<div class="sb-row"><span class="sb-lbl">必锁纪念品</span><div class="sb-chips">${svHtml}</div></div>` : ""}
          ${itHtml ? `<div class="sb-row"><span class="sb-lbl">核心目标装</span><div class="sb-chips">${itHtml}</div></div>` : ""}
          <div class="sb-tip">${augStr ? `<b>关键强化：${augStr}</b> · ` : ""}${sb.decision_tip}</div>
        </div>`;
      })
      .join("");
    $("specialBuildsGrid").querySelectorAll(".sb-card").forEach((el) => {
      el.onclick = () => {
        const bid = el.dataset.sbId || "";
        const nextId = state.specialBuildId === bid ? "" : bid;
        state.specialBuildId = nextId;
        if (nextId) state.route = "auto";
        runAnalysis();
        showToast(nextId ? "已锁定特殊配装！商店星标、左侧古董与右侧合成树已同步切换" : "已恢复常规自动推荐", nextId ? "success" : "info");
      };
    });
  } else {
    sbCard.classList.add("hidden");
  }

  // 本英雄 300 万局实证专属策略卡（20 位活跃英雄全覆盖）
  const hm = a.hero_meta || null;
  const hmCard = $("heroMetaCard");
  if (hm && hmCard) {
    hmCard.classList.remove("hidden");
    $("heroMetaWrBadge").textContent = `总体胜率 ${hm.win_rate}`;
    const bestA = (hm.best_allies || []).map((x) => `<span class="hm-ally good">配${x.name_zh} +${x.delta.toFixed(1)}%</span>`).join("");
    const worstA = (hm.worst_allies || []).slice(0, 2).map((x) => `<span class="hm-ally warn">避${x.name_zh} ${x.delta.toFixed(1)}%</span>`).join("");
    $("heroMetaAllies").innerHTML = bestA + worstA;

    const svRows = (hm.top_souvenirs || [])
      .map(
        (s, i) => `
        <div class="hm-row">
          <span class="hm-rank">${i + 1}</span>
          ${s.icon_url ? `<img class="hm-ico" src="${s.icon_url}" alt="" />` : ""}
          <b class="hm-nm">${s.name_zh}</b>
          <span class="hm-wr">${s.wr}</span>
          <span class="hm-delta">+${s.delta.toFixed(1)}%</span>
          ${s.chase && s.chase !== "Any" ? `<span class="hm-chase" title="建议追该技能词条">追:${s.chase}</span>` : ""}
        </div>`
      )
      .join("");

    const pairRows = (hm.top_pairs || [])
      .map(
        (p) => `
        <div class="hm-pair">
          <div class="hm-pair-names">
            ${p.s1_icon ? `<img class="hm-ico" src="${p.s1_icon}" alt="" />` : ""}<b>${p.s1_zh}</b>
            <span class="hm-plus">+</span>
            ${p.s2_icon ? `<img class="hm-ico" src="${p.s2_icon}" alt="" />` : ""}<b>${p.s2_zh}</b>
          </div>
          <div class="hm-pair-stat"><span class="hm-wr">${p.wr}</span>${p.peak_dmg ? `<span class="hm-dmg">${p.peak_dmg}</span>` : ""}</div>
        </div>`
      )
      .join("");

    const itemChips = (hm.top_items || [])
      .map((it) => {
        const pinTag = it.pin_delta >= 4.0 ? ` <em class="hm-pin">📌钉+${it.pin_delta.toFixed(1)}%</em>` : "";
        return `<span class="hm-item-chip" title="不买胜率仅 ${it.pass_wr}"><b>${it.name_zh}</b> ${it.wr}${pinTag}</span>`;
      })
      .join("");

    const npcTake = (hm.npc_take || []).slice(0, 5).map((t) => `<span class="hm-npc good">✓ ${t}</span>`).join("");
    const npcSkip = (hm.npc_skip || []).slice(0, 4).map((t) => `<span class="hm-npc warn">✕ ${t}</span>`).join("");

    $("heroMetaBody").innerHTML = `
      <div class="hm-grid">
        <div class="hm-col">
          <div class="pb-section-title">🏆 开局最高胜率 Top5 纪念品</div>
          <div class="hm-list">${svRows}</div>
        </div>
        <div class="hm-col">
          <div class="pb-section-title">⚡ 神级双纪念品组合（已拿其一自动触发 S+ 强推）</div>
          <div class="hm-list">${pairRows}</div>
          <div class="pb-section-title" style="margin-top:6px;">🛒 本英雄高胜率神装</div>
          <div class="hm-items">${itemChips}</div>
        </div>
      </div>
      <div class="hm-npc-bar">
        <div class="hm-npc-grp"><span class="hm-npc-lbl good">本英雄NPC必拿</span>${npcTake}</div>
        <div class="hm-npc-grp"><span class="hm-npc-lbl warn">本英雄NPC避坑</span>${npcSkip}</div>
      </div>
    `;
  } else if (hmCard) {
    hmCard.classList.add("hidden");
  }

  const ex = a.exchange_plan || {};
  $("cogBudgetInput").value = String(ex.cog_budget ?? state.cogBudget);
  $("exchangeStepsList").innerHTML = (ex.steps || [])
    .slice(0, 6)
    .map(
      (st) => `
      <div class="ex-row ${st.is_milestone ? "mile" : st.affordable ? "ok" : ""}" title="${st.reason}">
        <div class="ex-num">${st.order}</div>
        <div style="min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">
          <b>${st.branch_name}·${st.name}</b> <span class="pill ${st.affordable ? "pill-good" : "pill-muted"}">${st.effect_label}</span>
        </div>
        <div class="ex-cost">${st.cogs_cost}齿 ${st.affordable ? "✓" : ""}</div>
      </div>`
    )
    .join("");

  const sk = a.skill_order_plan || {};
  $("skillFormulaShort").textContent = `主${sk.primary?.slot || "Q"} · 副${sk.secondary?.slot || "W"} · 有R点R`;
  const skItems = [
    { t: "主", x: sk.primary },
    { t: "副", x: sk.secondary },
    { t: "1级", x: sk.value_one },
    { t: "大", x: sk.ultimate },
  ].filter((o) => o.x);
  $("skillSummaryCards").innerHTML = skItems
    .map(
      (o) => `
      <div class="sk-chip" title="${o.x.name}">
        ${o.x.icon_url ? `<img src="${o.x.icon_url}" />` : ""}
        <div style="min-width:0;">
          <div class="hint-mini">${o.t} <b>${o.x.slot}</b></div>
          <div class="ic-name" style="font-size:11px;">${o.x.name}</div>
        </div>
      </div>`
    )
    .join("");
  $("skillLevelsGrid").innerHTML = (sk.levels || [])
    .map(
      (lv) => `
      <div class="lv-cell slot-${lv.slot === "天赋" ? "T" : lv.slot === "属性" ? "A" : lv.slot}" title="Lv.${lv.level} ${lv.name}">
        <div class="lv-num">${lv.level}</div>
        <div class="lv-slot">${lv.slot}</div>
      </div>`
    )
    .join("");
  highlightCurrentLevelCell();

  // 300万局实战铁律速查卡
  const pb = a.playbook || null;
  if (pb && $("playbookBody")) {
    const ecoHtml = (pb.economy_rules || [])
      .map((r) => `<div class="pb-rule"><span class="pill pill-${r.tone || "gold"}">${r.tag}</span><span>${r.text}</span></div>`)
      .join("");
    const takeHtml = (pb.npc_take || [])
      .map((n) => `<div class="pb-npc good"><b>${n.name}</b> <span class="pb-delta">${n.delta}</span> · ${n.note}</div>`)
      .join("");
    const skipHtml = (pb.npc_skip || [])
      .map((n) => `<div class="pb-npc warn"><b>${n.name}</b> <span class="pb-delta">${n.delta}</span> · ${n.note}</div>`)
      .join("");
    const mc = pb.meta_comp || {};
    const mcNotes = (mc.notes || []).map((t) => `<div class="pb-meta-line">• ${t}</div>`).join("");
    $("playbookBody").innerHTML = `
      <div class="pb-section-title">💰 商店控池 & 经济 5 铁律</div>
      <div class="pb-rules">${ecoHtml}</div>
      <div class="pb-npc-grid">
        <div><div class="pb-section-title">🟢 NPC 必拿 Top4</div>${takeHtml}</div>
        <div><div class="pb-section-title">🔴 NPC 避坑陷阱</div>${skipHtml}</div>
      </div>
      <div class="pb-meta-box">
        <div class="pb-meta-head">🏆 ${mc.headline || ""}</div>
        ${mcNotes}
      </div>
    `;
    const sw = pb.stage_warnings || {};
    [["act1DataWarn", sw.act1], ["act2DataWarn", sw.act2], ["act3DataWarn", sw.act3]].forEach(([elId, list]) => {
      const box = $(elId);
      if (!box) return;
      if (list && list.length) {
        box.classList.remove("hidden");
        box.innerHTML = list.map((line) => `<div class="sdw-line">📊 ${line}</div>`).join("");
      } else {
        box.classList.add("hidden");
      }
    });
  }

  // ---------- ① 一阶段 ----------
  const p1 = (a.phases || [])[0] || { items: [] };
  const act1Grid = $("act1ItemsGrid");
  act1Grid.innerHTML = "";
  p1.items.forEach((it, idx) => {
    act1Grid.appendChild(
      makeIconCard(it, {
        star: idx < 2,
        sub: `${it.badge} · ${it.cost_label}`,
        tooltip: it.reason,
      })
    );
  });
  const diffTier = a.difficulty?.tier || 1;
  $("act1WarnTag").textContent = diffTier >= 4 ? "⚠ 半血邪异变身" : "15k 血量档";
  $("act1BossList").innerHTML = (a.boss_guide || [])
    .filter((b) => b.act === 1)
    .map((b) => `<div class="boss-line"><strong>${b.name_zh}</strong><span>${BOSS_SHORT_TIPS[b.id] || b.positioning}</span></div>`)
    .join("");

  // ---------- ② 二阶段 ----------
  const p2 = (a.phases || [])[1] || { items: [] };
  const act2Grid = $("act2ItemsGrid");
  act2Grid.innerHTML = "";
  p2.items.forEach((it, idx) => {
    act2Grid.appendChild(makeIconCard(it, { star: idx < 2, sub: `${it.badge} · ${it.cost_label}`, tooltip: it.reason }));
  });

  $("ownedMatCount").textContent = `${state.ownedMaterials.size} 散件`;
  const matBar = $("materialsTrackBar");
  matBar.innerHTML = "";
  (a.antiques_plan?.trackable_materials || []).slice(0, 12).forEach((m) => {
    const owned = state.ownedMaterials.has(m.id);
    const chip = document.createElement("button");
    chip.className = `mat-chip ${owned ? "owned" : ""}`;
    chip.innerHTML = `${m.icon_url ? `<img src="${m.icon_url}" />` : ""}${owned ? "✓" : ""}${m.name_zh}`;
    chip.onclick = () => {
      if (state.ownedMaterials.has(m.id)) state.ownedMaterials.delete(m.id);
      else state.ownedMaterials.add(m.id);
      runAnalysis();
    };
    matBar.appendChild(chip);
  });
  renderAntiquesCompact("act2AntiquesGrid", (a.antiques_plan?.recommended || []).slice(0, 3));

  $("act2WarnTag").textContent = diffTier >= 4 ? "⚠ 半血邪异变身" : "35k 血量档";
  $("act2BossList").innerHTML = (a.boss_guide || [])
    .filter((b) => b.act === 2)
    .map((b) => `<div class="boss-line"><strong>${b.name_zh}</strong><span>${BOSS_SHORT_TIPS[b.id] || b.positioning}</span></div>`)
    .join("");

  // ---------- ③ 终局王 ----------
  $("act3BuybackBadge").textContent = `买命留 ${a.difficulty?.buyback_gold || 500} 金`;
  renderAntiquesCompact("act3AntiquesGrid", (a.antiques_plan?.recommended || []).slice(0, 3));
  const p4 = (a.phases || [])[3] || { items: [] };
  const defGrid = $("act3DefenseGrid");
  defGrid.innerHTML = "";
  p4.items.slice(0, 4).forEach((it) => {
    defGrid.appendChild(makeIconCard(it, { sub: `${it.badge} · ${it.cost_label}`, tooltip: it.reason }));
  });

  // ---------- 🛒 商店必买速查 ----------
  const spBar = $("shopTopPicksBar");
  spBar.innerHTML = "";
  (a.shop_top_picks || []).slice(0, 8).forEach((p) => {
    const owned = state.ownedMaterials.has(p.id);
    const chip = document.createElement("button");
    chip.className = `mat-chip ${owned ? "owned" : ""}`;
    chip.title = `合成：${p.targets_str}`;
    chip.innerHTML = `${p.icon_url ? `<img src="${p.icon_url}" />` : ""}${owned ? "✓" : ""}${p.name_zh} <b>${p.price}</b>`;
    chip.onclick = () => {
      if (state.ownedMaterials.has(p.id)) state.ownedMaterials.delete(p.id);
      else state.ownedMaterials.add(p.id);
      runAnalysis();
    };
    spBar.appendChild(chip);
  });
}

// ------------------------------------------------------------------
// 商店 & 三选一渲染（简洁版）
// ------------------------------------------------------------------
async function evaluateShopShelf(shopItems) {
  if (!shopItems?.length) return;
  state.currentShopItems = shopItems;
  const data = await (
    await fetch("/api/evaluate-shop", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ shop_items: shopItems, ...currentContextPayload() }),
    })
  ).json();
  if (data.ok) renderShopEvaluation(data.shop);
}

function renderShopEvaluation(shop) {
  $("shopGoldInput").value = String(shop.current_gold);
  $("shopFreeRerollInput").value = String(shop.free_rerolls);
  $("shopRerollCostInput").value = String(shop.reroll_cost);

  const bud = shop.budget_summary || {};
  const spendable = bud.spendable != null ? bud.spendable : Math.max(0, (shop.current_gold || 0) - (shop.strict_buyback || 0));
  const budBar = $("shopBudgetBar");
  if (budBar) {
    budBar.classList.remove("hidden");
    budBar.innerHTML = `
      <span class="sbud-pill">💰 当前 <b>${shop.current_gold}</b> 金</span>
      <span class="sbud-pill ${bud.need_buyback_guard ? "warn" : ""}">🛡 买命预留 <b>${shop.strict_buyback}</b> 金</span>
      <span class="sbud-pill good">✅ 可自由花 <b>${spendable}</b> 金</span>
      <span class="sbud-pill">❤ 剩命 <b>${bud.lives_left ?? state.livesLeft}</b></span>
    `;
  }

  const vd = shop.reroll_decision || {};
  const strip = $("shopVerdictCompact");
  strip.className = `verdict-strip tone-${vd.tone || "mid"}`;
  strip.textContent = `${vd.headline || "--"}（买后余 ${shop.gold_after_buy} 金）`;

  const wrap = $("shopItemsGrid");
  wrap.innerHTML = "";
  const groups = shop.shop_groups || null;

  const _appendCards = (container, list) => {
    list.forEach((it) => {
      const t0 = (it.craft_targets || [])[0]?.name_zh;
      const cleanTag = (it.action_tag || "").replace(/^[^\u4e00-\u9fa5]+/, "").slice(0, 7);
      const sub = `${it.price}金 · ${t0 ? `→${t0}` : cleanTag}`;
      container.appendChild(
        makeIconCard(it, {
          star: it.action_code === "must_buy" || it.action_code === "good_buy",
          skip: it.action_code === "skip",
          owned: it.kind === "material" && state.ownedMaterials.has(it.id),
          sub,
          tooltip: (it.reasons || []).join("；"),
          onClick: () => {
            if (it.kind === "material" && !state.ownedMaterials.has(it.id)) {
              state.ownedMaterials.add(it.id);
              state.shopGold = Math.max(0, state.shopGold - it.price);
              runAnalysis();
              evaluateShopShelf(state.currentShopItems);
            }
          },
        })
      );
    });
  };

  if (groups) {
    const sections = [
      { key: "must_buy_now", title: "🌟 本店必买（核心装 / 强化工具 / 特惠饰品）", cls: "grp-core", collapsed: false },
      { key: "pin_or_save", title: "📌 差钱极品（建议钉住或存钱，注意买命线）", cls: "grp-pin", collapsed: false },
      { key: "optional_antiques", title: "🏺 顺手古董（非必需，有余钱再合）", cls: "grp-aq", collapsed: false },
      { key: "skip_or_low", title: "⏭ 跳过 / 过渡（点击展开）", cls: "grp-skip", collapsed: true },
    ];
    sections.forEach((sec) => {
      const items = groups[sec.key] || [];
      if (!items.length) return;
      if (sec.collapsed) {
        const det = document.createElement("details");
        det.className = `shop-grp ${sec.cls}`;
        det.innerHTML = `<summary class="shop-grp-head">${sec.title} (${items.length})</summary><div class="icon-cards-grid"></div>`;
        _appendCards(det.querySelector(".icon-cards-grid"), items);
        wrap.appendChild(det);
      } else {
        const box = document.createElement("div");
        box.className = `shop-grp ${sec.cls}`;
        box.innerHTML = `<div class="shop-grp-head">${sec.title} (${items.length})</div><div class="icon-cards-grid"></div>`;
        _appendCards(box.querySelector(".icon-cards-grid"), items);
        wrap.appendChild(box);
      }
    });
  } else {
    const fallbackGrid = document.createElement("div");
    fallbackGrid.className = "icon-cards-grid";
    _appendCards(fallbackGrid, shop.items || []);
    wrap.appendChild(fallbackGrid);
  }
}

async function evaluateCandidates(candidates) {
  const data = await (
    await fetch("/api/evaluate-choices", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ candidates, ...currentContextPayload() }),
    })
  ).json();
  if (data.ok) renderPickEvaluation(data.evaluation);
}

function renderPickEvaluation(ev) {
  const strip = $("pickVerdictCompact");
  strip.className = "verdict-strip tone-good";
  const convTag = ev.convergence?.stage_zh ? `[${ev.convergence.stage_zh}] ` : "";
  strip.textContent = `${convTag}★ 首选：${ev.recommended_slot} · ${ev.recommended_name}`;
  const grid = $("pickCardsGrid");
  grid.innerHTML = "";
  (ev.choices || []).forEach((ch) => {
    const div = document.createElement("div");
    div.className = `pick-mini ${ch.is_best ? "is-best" : ""}`;
    div.title = ch.effect || "";
    const picked =
      (ch.kind === "souvenir" && state.ownedSouvenirs.has(ch.id)) ||
      (ch.kind === "augment" && state.ownedAugments.has(ch.id)) ||
      (ch.kind === "material" && state.ownedMaterials.has(ch.id));
    div.innerHTML = `
      ${ch.is_best ? `<span class="pick-star-tag">★ 首选</span>` : ""}
      <div style="display:flex;align-items:center;gap:7px;">
        ${ch.icon_url ? `<img src="${ch.icon_url}" style="width:32px;height:32px;border-radius:5px;" />` : ""}
        <div style="min-width:0;flex:1;">
          <div class="ic-name">${ch.name_zh}</div>
          <div class="ic-sub"><span class="grade-chip grade-${ch.grade}" style="height:15px;font-size:9.5px;">${ch.grade}·${Math.round(ch.score)}</span><span>${ch.slot_label}</span></div>
        </div>
      </div>
      <div class="hint-mini">${(ch.reasons || [])[0] || ""}</div>
      <button class="btn btn-xs ${picked ? "btn-primary" : "btn-ghost"} btn-record-pick">${picked ? "✓ 已选（参与流派收束）" : "+ 选了它（推进收束）"}</button>
    `;
    div.querySelector(".btn-record-pick").onclick = () => {
      if (ch.kind === "souvenir") state.ownedSouvenirs.add(ch.id);
      else if (ch.kind === "augment") state.ownedAugments.add(ch.id);
      else if (ch.kind === "material") state.ownedMaterials.add(ch.id);
      showToast(`已记录「${ch.name_zh}」，流派与局势已实时更新！`, "success");
      runAnalysis();
    };
    grid.appendChild(div);
  });
}

// ------------------------------------------------------------------
// 手动商店 / 三选一弹窗搜索
// ------------------------------------------------------------------
async function openCatalogModal(mode) {
  const isShop = mode === "shop";
  $(isShop ? "shopModal" : "pickModal").classList.remove("hidden");
  const inp = $(isShop ? "shopCatalogSearch" : "catalogSearchInput");
  inp.value = "";
  renderSelectedChips(mode);
  await runCatalogSearch(mode, "");
  setTimeout(() => inp.focus(), 25);
}

function renderSelectedChips(mode) {
  const isShop = mode === "shop";
  const arr = isShop ? state.manualShopItems : state.manualPickCandidates;
  const box = $(isShop ? "selectedShopChips" : "selectedPickChips");
  box.innerHTML = arr.length
    ? arr.map((c, i) => `<span class="sel-chip">${c.name}<button data-i="${i}">×</button></span>`).join("")
    : `<span class="hint-mini">点击下方条目添加…</span>`;
  box.querySelectorAll("button").forEach((b) => {
    b.onclick = () => {
      arr.splice(Number(b.dataset.i), 1);
      renderSelectedChips(mode);
    };
  });
  $(isShop ? "btnRunManualShop" : "btnRunManualPick").disabled = arr.length < 1;
}

async function runCatalogSearch(mode, q) {
  const isShop = mode === "shop";
  const data = await (await fetch(`/api/search-catalog?q=${encodeURIComponent(q)}&hero_id=${encodeURIComponent(state.myHeroId || "")}&limit=28`)).json();
  let items = data.items || [];
  if (isShop) items = items.filter((it) => ["material", "antique", "augment", "souvenir"].includes(it.kind));
  const grid = $(isShop ? "shopCatalogGrid" : "catalogGrid");
  grid.innerHTML = "";
  items.forEach((it) => {
    const row = document.createElement("div");
    row.className = "cat-row";
    row.innerHTML = `${it.icon_url ? `<img src="${it.icon_url}" />` : ""}<div style="flex:1;min-width:0;"><div class="ic-name">${it.name} <span class="pill pill-muted">${it.kind_label}</span></div></div>`;
    row.onclick = () => {
      const arr = isShop ? state.manualShopItems : state.manualPickCandidates;
      if (arr.length >= (isShop ? 8 : 4)) return;
      arr.push({ slot_label: isShop ? `货位${arr.length + 1}` : ["左卡", "中卡", "右卡", "卡4"][arr.length], kind: it.kind, id: it.id, name: it.name });
      renderSelectedChips(mode);
    };
    grid.appendChild(row);
  });
}

// ------------------------------------------------------------------
// 原位星标开关 & 事件绑定
// ------------------------------------------------------------------
function updateHudToggleBtn() {
  const btn = $("btnToggleHud");
  btn.textContent = state.hudEnabled ? "★ 星标:开" : "☆ 星标:关";
  btn.className = `btn ${state.hudEnabled ? "btn-gold" : "btn-ghost"}`;
}

async function toggleHudMode() {
  const data = await (
    await fetch("/api/hud/config", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ enabled: !state.hudEnabled }) })
  ).json();
  if (data.ok) {
    state.hudEnabled = Boolean(data.enabled);
    updateHudToggleBtn();
    showToast(state.hudEnabled ? "原位星标已开启" : "原位星标已关闭", "info");
  }
}

async function triggerDemoHud() {
  const data = await (await fetch("/api/hud/demo", { method: "POST" })).json();
  showToast(data.ok ? "已投影 8 秒透明穿透星标（按 - 清除）" : data.error || "演示失败", data.ok ? "success" : "error");
}

async function copySummary() {
  const text = state.lastAnalysis?.share_summary || "";
  if (!text) return;
  const data = await (
    await fetch("/api/clipboard", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text }) })
  ).json();
  showToast(data.ok ? "已复制构筑摘要" : "复制失败", data.ok ? "success" : "error");
}

function bindEvents() {
  $("btnScan").onclick = triggerScreenScan;
  $("btnToggleHud").onclick = toggleHudMode;
  $("btnToggleLeftHud").onclick = async () => {
    const r = await (await fetch("/api/left-antique/toggle", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ enabled: !state.leftHudEnabled }),
    })).json();
    if (r.ok) {
      state.leftHudEnabled = Boolean(r.left_hud_enabled);
      updateLeftHudToggleBtn();
      showToast(state.leftHudEnabled ? "已开启左侧常驻最适配古董面板（按 ; 显隐）" : "已隐藏左侧古董面板", "info");
    }
  };
  $("btnGsiBadge").onclick = installGsiOneClick;
  $("btnInstallGsi").onclick = installGsiOneClick;
  $("btnDemoHud").onclick = triggerDemoHud;
  $("btnDemoHudEmpty").onclick = triggerDemoHud;
  $("btnCopySummaryTop").onclick = copySummary;
  $("btnCopySummary").onclick = copySummary;
  $("btnAnalyze").onclick = runAnalysis;
  $("btnExpandRoster").onclick = () => {
    $("rosterCard").classList.toggle("hidden");
  };
  $("btnTogglePreview").onclick = () => $("scanPreviewBox").classList.toggle("hidden");

  $("btnLivesToggle").onclick = () => {
    state.livesLeft = state.livesLeft > 0 ? state.livesLeft - 1 : 2;
    if (state.squad.some(Boolean)) runAnalysis();
  };

  // 5 阶段按钮
  $("stageTabs").querySelectorAll(".stage-btn").forEach((b) => {
    b.onclick = () => {
      switchStage(b.dataset.stage);
      if (["act1", "act2", "act3"].includes(b.dataset.stage) && state.squad.some(Boolean)) {
        runAnalysis();
      }
    };
  });

  // 更多菜单
  const mm = $("moreMenu");
  $("btnMoreMenu").onclick = (e) => { e.stopPropagation(); mm.classList.toggle("hidden"); };
  document.addEventListener("click", () => mm.classList.add("hidden"));
  mm.querySelectorAll("button, label").forEach((el) => el.addEventListener("click", () => mm.classList.add("hidden")));

  // 传图 / 粘贴
  $("fileUpload").onchange = (e) => { if (e.target.files?.[0]) uploadImageForScan(e.target.files[0]); e.target.value = ""; };
  window.addEventListener("paste", (e) => {
    for (const it of e.clipboardData?.items || []) {
      if (it.type.startsWith("image/")) { const b = it.getAsFile(); if (b) uploadImageForScan(b); break; }
    }
  });

  // 难度双同步
  const onDiff = (v) => {
    state.difficulty = v;
    localStorage.setItem("d2mm_diff", v);
    $("difficultySelect").value = v;
    $("difficultySelectMini").value = v;
    if (state.squad.some(Boolean)) runAnalysis();
  };
  $("difficultySelect").onchange = (e) => onDiff(e.target.value);
  $("difficultySelectMini").onchange = (e) => onDiff(e.target.value);

  $("presetSquadSelect").onchange = (e) => {
    if (e.target.value === "") return;
    const sq = state.presetSquads[Number(e.target.value)];
    if (!sq) return;
    state.squad = [null, null, null, null];
    (sq.members || []).slice(0, 4).forEach((m, i) => (state.squad[i] = { hero_id: m.hero_id, source: "preset", confidence: 1.0 }));
    state.myHeroId = state.squad[1]?.hero_id || state.squad[0]?.hero_id;
    e.target.value = "";
    renderSlots();
    runAnalysis();
  };

  $("btnClearRoster").onclick = () => {
    state.squad = [null, null, null, null];
    state.myHeroId = null;
    state.specialBuildId = "";
    state.ownedMaterials.clear();
    state.ownedSouvenirs.clear();
    state.ownedAugments.clear();
    state.livesLeft = 2;
    state.route = "auto";
    renderSlots();
    $("squadMiniBar").classList.add("hidden");
    $("resultsWrap").classList.add("hidden");
    $("rosterCard").classList.remove("hidden");
    $("emptyState").classList.remove("hidden");
  };

  // 示例
  $("btnDemoSquad").onclick = () => {
    state.squad = ["shredder", "gyrocopter", "lina", "crystal_maiden"].map((id) => ({ hero_id: id, source: "demo", confidence: 1.0 }));
    state.myHeroId = "gyrocopter";
    renderSlots();
    runAnalysis();
  };
  $("btnDemoShop").onclick = async () => {
    if (!state.myHeroId) {
      state.squad = ["shredder", "gyrocopter", "lina", "crystal_maiden"].map((id) => ({ hero_id: id, source: "demo", confidence: 1.0 }));
      state.myHeroId = "gyrocopter";
      renderSlots();
      await runAnalysis();
    }
    switchStage("live");
    await evaluateShopShelf([
      { slot_label: "货位1", kind: "material", id: "broadsword", name: "阔剑" },
      { slot_label: "货位2", kind: "material", id: "band-of-elvenskin", name: "精灵布带" },
      { slot_label: "货位3", kind: "antique", id: "enchanted-quiver", name: "魔力箭袋" },
      { slot_label: "货位4", kind: "material", id: "aether-lens", name: "以太透镜" },
    ]);
  };

  $("btnClearSpecialBuild").onclick = () => {
    state.specialBuildId = "";
    state.route = "auto";
    runAnalysis();
    showToast("已恢复常规自动推荐", "info");
  };

  // 齿轮预算
  $("cogBudgetInput").onchange = (e) => {
    state.cogBudget = Math.max(0, Number(e.target.value || 0));
    localStorage.setItem("d2mm_cogs", String(state.cogBudget));
    if (state.squad.some(Boolean)) runAnalysis();
  };
  document.querySelectorAll(".cog-preset").forEach((b) => {
    b.onclick = () => {
      state.cogBudget = Number(b.dataset.cogs || 200);
      $("cogBudgetInput").value = String(state.cogBudget);
      if (state.squad.some(Boolean)) runAnalysis();
    };
  });

  // 商店参数实时重算
  const onShopParam = () => {
    state.shopGold = Math.max(0, Number($("shopGoldInput").value || 0));
    state.shopFreeRerolls = Math.max(0, Number($("shopFreeRerollInput").value || 0));
    state.shopRerollCost = Math.max(0, Number($("shopRerollCostInput").value || 0));
    if (state.currentShopItems.length) evaluateShopShelf(state.currentShopItems);
  };
  $("shopGoldInput").onchange = onShopParam;
  $("shopFreeRerollInput").onchange = onShopParam;
  $("shopRerollCostInput").onchange = onShopParam;

  // 弹窗
  $("btnCloseModal").onclick = () => $("heroModal").classList.add("hidden");
  $("heroModal").querySelector(".modal-backdrop").onclick = () => $("heroModal").classList.add("hidden");
  $("heroSearchInput").oninput = (e) => renderPickerGrid(e.target.value);

  $("btnOpenManualPick").onclick = () => openCatalogModal("pick");
  $("btnReopenPickModal").onclick = () => openCatalogModal("pick");
  $("btnClosePickModal").onclick = () => $("pickModal").classList.add("hidden");
  $("pickModal").querySelector(".modal-backdrop").onclick = () => $("pickModal").classList.add("hidden");
  $("catalogSearchInput").oninput = (e) => runCatalogSearch("pick", e.target.value);
  $("btnRunManualPick").onclick = async () => {
    $("pickModal").classList.add("hidden");
    switchStage("live");
    await evaluateCandidates([...state.manualPickCandidates]);
  };

  $("btnOpenShopModal").onclick = () => openCatalogModal("shop");
  $("btnEditShopShelf").onclick = () => openCatalogModal("shop");
  $("btnCloseShopModal").onclick = () => $("shopModal").classList.add("hidden");
  $("shopModal").querySelector(".modal-backdrop").onclick = () => $("shopModal").classList.add("hidden");
  $("shopCatalogSearch").oninput = (e) => runCatalogSearch("shop", e.target.value);
  $("btnFillDemoShop").onclick = () => {
    state.manualShopItems = [
      { slot_label: "货位1", kind: "material", id: "broadsword", name: "阔剑" },
      { slot_label: "货位2", kind: "material", id: "band-of-elvenskin", name: "精灵布带" },
      { slot_label: "货位3", kind: "antique", id: "enchanted-quiver", name: "魔力箭袋" },
      { slot_label: "货位4", kind: "material", id: "aether-lens", name: "以太透镜" },
    ];
    renderSelectedChips("shop");
  };
  $("btnRunManualShop").onclick = async () => {
    $("shopModal").classList.add("hidden");
    switchStage("live");
    await evaluateShopShelf([...state.manualShopItems]);
  };

  // 原生悬浮窗控制
  $("btnPillMode").onclick = () => {
    const next = state.layoutMode === "pill" ? "wide" : "pill";
    state.layoutMode = next;
    $("app").classList.toggle("pill-mode", next === "pill");
    $("btnPillMode").classList.toggle("active", next === "pill");
    $("btnCompact").classList.remove("active");
    window.pywebview?.api?.set_layout_mode(next);
  };
  $("btnCompact").onclick = () => {
    const next = state.layoutMode === "compact" ? "wide" : "compact";
    state.layoutMode = next;
    $("app").classList.remove("pill-mode");
    $("btnPillMode").classList.remove("active");
    $("btnCompact").classList.toggle("active", next === "compact");
    window.pywebview?.api?.set_layout_mode(next);
  };
  $("btnOpacity").onclick = () => {
    state.opacityIdx = (state.opacityIdx + 1) % state.opacityLevels.length;
    window.pywebview?.api?.set_opacity(state.opacityLevels[state.opacityIdx]);
  };
  $("btnPin").onclick = () => {
    state.pinned = !state.pinned;
    $("btnPin").classList.toggle("active", state.pinned);
    window.pywebview?.api?.set_topmost(state.pinned);
  };
  $("btnHide").onclick = () => window.pywebview?.api?.hide_window();
  $("btnClose").onclick = () => window.pywebview?.api?.close_app();
}

window.addEventListener("DOMContentLoaded", () => {
  bindEvents();
  bootstrap();
});
