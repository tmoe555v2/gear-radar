/* GearRadar Frontend Controller */

const SCENARIOS_KEY = "gearradar_scenarios_v1";
const ACTIVE_SCENARIO_KEY = "gearradar_active_scenario_v1";

const state = {
  dashboard: null,
  activeTab: "dashboard",
  sim: {
    monthly_savings: null,
    private_discount_pct: 0,
    instant_tradein: false,
  },
  selectedChartWishId: null,
  selectedScenarioId: localStorage.getItem(ACTIVE_SCENARIO_KEY) || "cash_plus_sales",
  draftScenario: {
    id: "draft",
    name: "Eigenes Szenario",
    wishIds: "all",
    saleMode: "private",
    saleIds: [],
    financingMode: "cash",
    itemFinancingModes: {},
    saveMonths: 0,
  },
};

const eur = (val) => {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "–";
  return new Intl.NumberFormat("de-DE", {
    style: "currency",
    currency: "EUR",
    maximumFractionDigits: 0,
  }).format(Number(val));
};

const esc = (str) => {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
};

const fmtDate = (iso) => {
  if (!iso) return "–";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit", year: "numeric" });
};

function toast(msg) {
  const el = document.createElement("div");
  el.className = "toast";
  el.textContent = msg;
  document.getElementById("toast-container").appendChild(el);
  setTimeout(() => el.remove(), 3600);
}

async function api(url, options = {}) {
  return window.GearRadarLocalApi(url, options);
}

function switchTab(tabId) {
  state.activeTab = tabId;
  document.querySelectorAll(".tab-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === tabId);
  });
  document.querySelectorAll(".tab-content").forEach((c) => {
    c.classList.toggle("active", c.id === `tab-${tabId}`);
  });
}

async function loadDashboard() {
  const params = new URLSearchParams();
  if (state.sim.monthly_savings !== null) {
    params.set("sim_monthly_savings", String(state.sim.monthly_savings));
  }
  if (state.sim.private_discount_pct !== 0) {
    params.set("sim_private_discount_pct", String(state.sim.private_discount_pct));
  }
  if (state.sim.instant_tradein) {
    params.set("sim_instant_tradein", "true");
  }
  const data = await api(`/api/dashboard?${params.toString()}`);
  state.dashboard = data;
  if (state.sim.monthly_savings === null) {
    state.sim.monthly_savings = data.settings.monthly_savings;
  }
  renderAll();
}

function renderAll() {
  const d = state.dashboard;
  if (!d) return;

  // Alert badge
  const alertBadge = document.getElementById("alert-count");
  alertBadge.textContent = String(d.unread_alerts || 0);
  alertBadge.classList.toggle("hidden", !d.unread_alerts);

  renderDashboardScenario(d);
  renderTopDealsPreview(d.listings);
  renderWishlist(d.wishlist);
  renderInventory(d.inventory, d.budget);
  renderScenarioCalculator(d);
  renderWatches(d.watches);
  renderPriceHistorySelector(d.wishlist, d.price_history);
  renderListings(d.listings);
  renderSettingsForm(d.settings);
}

function getBuiltInScenarios() {
  return [
    {
      id: "cash_plus_sales",
      name: "Barkauf + alle Verkäufe (Privat Ø)",
      wishIds: "all",
      saleMode: "private",
      saleIds: [],
      financingMode: "cash",
      saveMonths: 0,
    },
    {
      id: "cash_plus_tradein",
      name: "Barkauf + Sofort-Ankauf",
      wishIds: "all",
      saleMode: "tradein",
      saleIds: [],
      financingMode: "cash",
      saveMonths: 0,
    },
    {
      id: "cash_only",
      name: "Nur freies Budget (ohne Verkäufe)",
      wishIds: "all",
      saleMode: "none",
      saleIds: [],
      financingMode: "cash",
      saveMonths: 0,
    },
    {
      id: "zero_12",
      name: "0%-Finanzierung (12 Mon.) + Verkäufe",
      wishIds: "all",
      saleMode: "private",
      saleIds: [],
      financingMode: "zero_12",
      saveMonths: 0,
    },
    {
      id: "zero_24",
      name: "0%-Finanzierung (24 Mon.) + Verkäufe",
      wishIds: "all",
      saleMode: "private",
      saleIds: [],
      financingMode: "zero_24",
      saveMonths: 0,
    },
    {
      id: "zero_36",
      name: "0%-Finanzierung (36 Mon.) + Verkäufe",
      wishIds: "all",
      saleMode: "private",
      saleIds: [],
      financingMode: "zero_36",
      saveMonths: 0,
    },
  ];
}

function loadSavedScenarios() {
  try {
    const raw = JSON.parse(localStorage.getItem(SCENARIOS_KEY) || "[]");
    return Array.isArray(raw) ? raw : [];
  } catch {
    return [];
  }
}

function getAllScenarios() {
  return [...getBuiltInScenarios(), ...loadSavedScenarios()];
}

function evaluateScenario(d, scenario) {
  const activeWish = (d.wishlist || []).filter((w) => w.status !== "gekauft");
  const selectedWish =
    scenario.wishIds === "all"
      ? activeWish
      : activeWish.filter((w) => Array.isArray(scenario.wishIds) && scenario.wishIds.includes(w.id));

  let cashRequired = 0;
  let financedTotal = 0;
  let totalTargetCost = 0;
  let totalMonthlyRate = 0;

  const itemCosts = selectedWish.map((w) => {
    const target = Number(w.target_price || 0);
    const dealerPrice = Number(w.financing_comparison?.dealer_price || 0);
    const mode =
      (scenario.itemFinancingModes && scenario.itemFinancingModes[w.id]) || scenario.financingMode || "cash";
    const itemFinMonths =
      mode === "zero_12" ? 12 : mode === "zero_24" ? 24 : mode === "zero_36" ? 36 : 0;
    const isFinanced = itemFinMonths > 0;
    const finBase = dealerPrice > 0 ? dealerPrice : target;
    const itemCash = isFinanced ? 0 : target;
    const itemFinanced = isFinanced ? finBase : 0;
    const itemRate = isFinanced ? finBase / itemFinMonths : 0;
    cashRequired += itemCash;
    financedTotal += itemFinanced;
    totalTargetCost += isFinanced ? finBase : target;
    totalMonthlyRate += itemRate;
    return {
      id: w.id,
      name: w.name,
      cashNeed: itemCash,
      financedAmount: itemFinanced,
      finMonths: itemFinMonths,
      monthlyRate: itemRate,
    };
  });

  const openInv = (d.inventory || []).filter((i) => i.status === "inseriert" || i.status === "geplant");
  let salesTotal = 0;
  if (scenario.saleMode === "private") {
    salesTotal = openInv.reduce((s, i) => s + Number(i.expected_net || 0), 0);
  } else if (scenario.saleMode === "tradein") {
    salesTotal = openInv.reduce((s, i) => s + Number(i.tradein_net || 0), 0);
  } else if (scenario.saleMode === "custom") {
    const allowed = new Set(Array.isArray(scenario.saleIds) ? scenario.saleIds : []);
    salesTotal = openInv
      .filter((i) => allowed.has(i.id))
      .reduce((s, i) => s + Number(i.expected_net || 0), 0);
  }

  const spendableNow = Math.max(0, Number(d.budget?.spendable_now || 0));
  const monthlySavings = Math.max(0, Number(d.budget?.monthly_savings || 0));
  const saveMonths = Math.max(0, Number(scenario.saveMonths || 0));
  const savingsTotal = monthlySavings * saveMonths;
  const availableCash = spendableNow + salesTotal + savingsTotal;

  const diff = availableCash - cashRequired;
  const missingEur = diff < 0 ? Math.abs(diff) : 0;
  const surplusEur = diff >= 0 ? diff : 0;
  const monthlyRate = totalMonthlyRate;

  let remainingPool = availableCash;
  const items = itemCosts.map((it) => {
    if (it.cashNeed <= 0) {
      return { ...it, covered: 0, missing: 0, pct: 100 };
    }
    const covered = Math.min(it.cashNeed, Math.max(0, remainingPool));
    remainingPool = Math.max(0, remainingPool - covered);
    const missing = Math.max(0, it.cashNeed - covered);
    const pct = Math.min(100, Math.round((covered / it.cashNeed) * 100));
    return { ...it, covered, missing, pct };
  });

  return {
    selectedCount: selectedWish.length,
    cashRequired,
    financedTotal,
    totalTargetCost,
    monthlyRate,
    monthlySavings,
    spendableNow,
    salesTotal,
    savingsTotal,
    saveMonths,
    availableCash,
    missingEur,
    surplusEur,
    items,
  };
}

function renderScenarioVisualization(el, d, scenario) {
  if (!el) return;
  const res = evaluateScenario(d, scenario);
  if (!res.selectedCount) {
    el.innerHTML = `<p class="muted">Keine offenen Wunsch-Artikel ausgewählt.</p>`;
    return;
  }

  const isMissing = res.missingEur > 0.5;
  const barTotal = Math.max(res.cashRequired, res.availableCash, 1);
  const cashBar = Math.min(res.spendableNow, res.cashRequired || res.availableCash);
  const salesBar = Math.min(res.salesTotal, Math.max(0, (res.cashRequired || res.availableCash) - cashBar));
  const savBar = Math.min(res.savingsTotal, Math.max(0, (res.cashRequired || res.availableCash) - cashBar - salesBar));
  const pct = (val) => Math.max(0, Math.min(100, (val / barTotal) * 100)).toFixed(1);

  const statusText = isMissing
    ? `Es fehlen noch ${eur(res.missingEur)}`
    : `Gedeckt (+${eur(res.surplusEur)} Puffer)`;

  const rateNote =
    res.financedTotal > 0
      ? `<span class="badge ${res.monthlyRate <= res.monthlySavings ? "badge-green" : "badge-amber"}">0%-Rate gesamt: ${eur(res.monthlyRate)}/Mon.</span>`
      : "";

  el.innerHTML = `
    <div class="scenario-status-row">
      <div>
        <div class="scenario-delta ${isMissing ? "is-missing" : "is-covered"}">${statusText}</div>
        <div class="muted">Sofort-Bedarf: ${eur(res.cashRequired)} · Deckung: ${eur(res.availableCash)}${res.financedTotal > 0 ? ` · Finanziert (0%): ${eur(res.financedTotal)}` : ""}</div>
      </div>
      ${rateNote}
    </div>

    <div class="scenario-bar-track" aria-label="Deckungsbalken">
      ${cashBar > 0 ? `<div class="scenario-bar-seg seg-cash" style="width:${pct(cashBar)}%" title="Freies Budget: ${eur(res.spendableNow)}"></div>` : ""}
      ${salesBar > 0 ? `<div class="scenario-bar-seg seg-sales" style="width:${pct(salesBar)}%" title="Verkäufe: ${eur(res.salesTotal)}"></div>` : ""}
      ${savBar > 0 ? `<div class="scenario-bar-seg seg-savings" style="width:${pct(savBar)}%" title="Ansparen: ${eur(res.savingsTotal)}"></div>` : ""}
      ${isMissing ? `<div class="scenario-bar-seg seg-missing" style="width:${pct(res.missingEur)}%" title="Fehlt noch: ${eur(res.missingEur)}"></div>` : ""}
    </div>

    <div class="scenario-legend">
      <span><i class="scenario-legend-dot" style="background:var(--green)"></i>Freies Budget (${eur(res.spendableNow)})</span>
      ${res.salesTotal > 0 ? `<span><i class="scenario-legend-dot" style="background:var(--cyan)"></i>Verkäufe (${eur(res.salesTotal)})</span>` : ""}
      ${res.savingsTotal > 0 ? `<span><i class="scenario-legend-dot" style="background:var(--indigo)"></i>Ansparen ${res.saveMonths} Mon. (${eur(res.savingsTotal)})</span>` : ""}
      ${isMissing ? `<span><i class="scenario-legend-dot" style="background:var(--amber)"></i>Fehlt noch (${eur(res.missingEur)})</span>` : ""}
    </div>

    <div class="scenario-item-list">
      ${res.items
        .map((it) => {
          const rightText =
            it.financedAmount > 0
              ? `0% (${it.finMonths}×): ${eur(it.monthlyRate)}/Mon.`
              : it.missing > 0.5
                ? `Fehlt ${eur(it.missing)}`
                : `Gedeckt (${eur(it.cashNeed)})`;
          const fillColor = it.missing > 0.5 ? "var(--amber)" : "var(--green)";
          return `
            <div class="scenario-item-row">
              <strong>${esc(it.name)}</strong>
              <div class="scenario-mini-track">
                <div class="scenario-mini-fill" style="width:${it.pct}%;background:${fillColor}"></div>
              </div>
              <span class="muted">${rightText}</span>
            </div>`;
        })
        .join("")}
    </div>
  `;
}

function renderDashboardScenario(d) {
  const select = document.getElementById("dashboard-scenario-select");
  const viz = document.getElementById("dashboard-scenario-viz");
  if (!select || !viz) return;

  const scenarios = getAllScenarios();
  if (!scenarios.some((s) => s.id === state.selectedScenarioId)) {
    state.selectedScenarioId = scenarios[0].id;
  }

  select.innerHTML = scenarios
    .map((s) => `<option value="${esc(s.id)}"${s.id === state.selectedScenarioId ? " selected" : ""}>${esc(s.name)}</option>`)
    .join("");

  const active = scenarios.find((s) => s.id === state.selectedScenarioId) || scenarios[0];
  renderScenarioVisualization(viz, d, active);
}

function renderScenarioCalculator(d) {
  const vizEl = document.getElementById("scenario-calc-viz");
  const wishPanel = document.getElementById("scenario-wish-panel");
  const fundPanel = document.getElementById("scenario-funding-panel");
  if (!vizEl || !wishPanel || !fundPanel) return;

  const activeWish = (d.wishlist || []).filter((w) => w.status !== "gekauft");
  const openInv = (d.inventory || []).filter((i) => i.status === "inseriert" || i.status === "geplant");
  const draft = state.draftScenario;

  if (draft.wishIds === "all") {
    draft.wishIds = activeWish.map((w) => w.id);
  }
  const selectedWishSet = new Set(Array.isArray(draft.wishIds) ? draft.wishIds : []);
  const selectedSaleSet = new Set(Array.isArray(draft.saleIds) ? draft.saleIds : []);

  renderScenarioVisualization(vizEl, d, draft);

  wishPanel.innerHTML = `
    <div class="card-header">
      <h3>Wunsch-Gear einbeziehen</h3>
      <button class="btn btn-small btn-ghost" id="btn-scenario-toggle-all">Alle / Keine</button>
    </div>
    <div class="scenario-check-list">
      ${
        activeWish.length
          ? activeWish
              .map((w) => {
                const mode =
                  (draft.itemFinancingModes && draft.itemFinancingModes[w.id]) || draft.financingMode || "cash";
                return `
          <div class="scenario-check-item">
            <label>
              <input type="checkbox" class="sc-wish-cb" value="${w.id}" ${selectedWishSet.has(w.id) ? "checked" : ""} />
              <span>${esc(w.name)}</span>
            </label>
            <select class="sc-wish-fin" data-wish-id="${w.id}" aria-label="Finanzierungsart für ${esc(w.name)}">
              <option value="cash"${mode === "cash" ? " selected" : ""}>Barkauf</option>
              <option value="zero_12"${mode === "zero_12" ? " selected" : ""}>0% (12 Mon.)</option>
              <option value="zero_24"${mode === "zero_24" ? " selected" : ""}>0% (24 Mon.)</option>
              <option value="zero_36"${mode === "zero_36" ? " selected" : ""}>0% (36 Mon.)</option>
            </select>
            <strong>${eur(w.target_price)}</strong>
          </div>`;
              })
              .join("")
          : `<p class="muted">Keine offenen Wunsch-Artikel.</p>`
      }
    </div>
  `;

  fundPanel.innerHTML = `
    <div class="card-header">
      <h3>Finanzierung &amp; Gegenverkäufe</h3>
    </div>
    <div class="scenario-field-group">
      <label for="sc-financing-mode">Standard für alle Artikel</label>
      <select id="sc-financing-mode" class="scenario-select">
        <option value="cash"${draft.financingMode === "cash" ? " selected" : ""}>Barkauf</option>
        <option value="zero_12"${draft.financingMode === "zero_12" ? " selected" : ""}>0%-Finanzierung (12 Monate)</option>
        <option value="zero_24"${draft.financingMode === "zero_24" ? " selected" : ""}>0%-Finanzierung (24 Monate)</option>
        <option value="zero_36"${draft.financingMode === "zero_36" ? " selected" : ""}>0%-Finanzierung (36 Monate)</option>
      </select>
    </div>
    <div class="scenario-field-group">
      <label for="sc-sale-mode">Verkäufe aus Bestand</label>
      <select id="sc-sale-mode" class="scenario-select">
        <option value="private"${draft.saleMode === "private" ? " selected" : ""}>Alle offenen Verkäufe (Privat Ø)</option>
        <option value="tradein"${draft.saleMode === "tradein" ? " selected" : ""}>Händler-Sofortankauf</option>
        <option value="none"${draft.saleMode === "none" ? " selected" : ""}>Keine Verkäufe</option>
        <option value="custom"${draft.saleMode === "custom" ? " selected" : ""}>Einzelne Artikel auswählen</option>
      </select>
    </div>
    ${
      draft.saleMode === "custom"
        ? `<div class="scenario-check-list" style="margin-bottom:14px;">
            ${
              openInv.length
                ? openInv
                    .map(
                      (i) => `
                <div class="scenario-check-item">
                  <label>
                    <input type="checkbox" class="sc-sale-cb" value="${i.id}" ${selectedSaleSet.has(i.id) ? "checked" : ""} />
                    <span>${esc(i.name)}</span>
                  </label>
                  <strong>${eur(i.expected_net)}</strong>
                </div>`
                    )
                    .join("")
                : `<p class="muted">Keine offenen Bestandsartikel.</p>`
            }
          </div>`
        : ""
    }
    <div class="scenario-field-group">
      <label for="sc-save-months">Ansparzeitraum (${eur(d.budget?.monthly_savings || 0)}/Mon.)</label>
      <select id="sc-save-months" class="scenario-select">
        <option value="0"${draft.saveMonths === 0 ? " selected" : ""}>Sofort (0 Monate)</option>
        <option value="3"${draft.saveMonths === 3 ? " selected" : ""}>In 3 Monaten</option>
        <option value="6"${draft.saveMonths === 6 ? " selected" : ""}>In 6 Monaten</option>
        <option value="12"${draft.saveMonths === 12 ? " selected" : ""}>In 12 Monaten</option>
      </select>
    </div>
  `;

  wishPanel.querySelectorAll(".sc-wish-cb").forEach((cb) => {
    cb.onchange = () => {
      draft.wishIds = [...wishPanel.querySelectorAll(".sc-wish-cb:checked")].map((x) => Number(x.value));
      renderScenarioVisualization(vizEl, d, draft);
    };
  });

  wishPanel.querySelectorAll(".sc-wish-fin").forEach((sel) => {
    sel.onchange = () => {
      const wid = Number(sel.dataset.wishId);
      if (!draft.itemFinancingModes) draft.itemFinancingModes = {};
      draft.itemFinancingModes[wid] = sel.value;
      renderScenarioVisualization(vizEl, d, draft);
    };
  });

  const toggleAllBtn = document.getElementById("btn-scenario-toggle-all");
  if (toggleAllBtn) {
    toggleAllBtn.onclick = () => {
      const allSelected = Array.isArray(draft.wishIds) && draft.wishIds.length === activeWish.length;
      draft.wishIds = allSelected ? [] : activeWish.map((w) => w.id);
      renderScenarioCalculator(d);
    };
  }

  document.getElementById("sc-financing-mode").onchange = (e) => {
    draft.financingMode = e.target.value;
    draft.itemFinancingModes = {};
    renderScenarioCalculator(d);
  };
  document.getElementById("sc-sale-mode").onchange = (e) => {
    draft.saleMode = e.target.value;
    renderScenarioCalculator(d);
  };
  fundPanel.querySelectorAll(".sc-sale-cb").forEach((cb) => {
    cb.onchange = () => {
      draft.saleIds = [...fundPanel.querySelectorAll(".sc-sale-cb:checked")].map((x) => Number(x.value));
      renderScenarioVisualization(vizEl, d, draft);
    };
  });
  document.getElementById("sc-save-months").onchange = (e) => {
    draft.saveMonths = Number(e.target.value);
    renderScenarioVisualization(vizEl, d, draft);
  };
}

function renderTopDealsPreview(listings) {
  const el = document.getElementById("top-deals-preview");
  const active = listings.filter((l) => l.verdict_code !== "ARCHIVED").slice(0, 4);
  if (!active.length) {
    el.innerHTML = `<p class="muted">Noch keine Angebote im Markt-Monitor erfasst.</p>`;
    return;
  }
  el.innerHTML = active
    .map(
      (l) => `
      <div class="action-item" style="margin-bottom:8px;">
        <div class="action-item-top">
          <strong>${esc(l.title)}</strong>
          <span class="score-pill ${l.deal_score >= 70 ? "score-high" : l.deal_score >= 50 ? "score-mid" : "score-low"}">${l.deal_score}</span>
        </div>
        <div class="item-footer">
          <span>${esc(l.platform)} (${esc(l.seller_type)}) · <strong>${eur(l.total_price)}</strong></span>
          <span class="badge ${verdictBadgeClass(l.verdict_code)}">${esc(l.verdict_label)}</span>
        </div>
      </div>`
    )
    .join("");
}

function verdictBadgeClass(code) {
  if (code === "BUY_NOW" || code === "BUY_IF_WARRANTY") return "badge-green";
  if (code === "SELL_FIRST_THEN_BUY") return "badge-cyan";
  if (code === "NEGOTIATE" || code === "WAIT_BUDGET") return "badge-amber";
  if (code === "SKIP_OR_WAIT") return "badge-danger";
  return "badge-muted";
}

function renderWishlist(wishlist) {
  const el = document.getElementById("wishlist-container");
  if (!wishlist.length) {
    el.innerHTML = `<div class="card"><p class="muted">Noch kein Wunsch-Gear angelegt. Klicke oben auf "+ Wunsch-Gear".</p></div>`;
    return;
  }

  el.innerHTML = wishlist
    .map((w) => {
      const linkedHtml = w.linked_items_summary.length
        ? `<p class="muted" style="margin-top:6px;">Gegenfinanzierung: ${w.linked_items_summary
            .map((i) => `${esc(i.name)} (~${eur(i.expected_net)})`)
            .join(", ")}</p>`
        : "";

      const unlockHtml =
        !w.affordable_now && w.unlock_subset.length
          ? `<span class="badge badge-cyan">Sofort mit: ${w.unlock_subset
              .map((u) => `${esc(u.name)} (${eur(u.expected_net)})`)
              .join(" + ")}</span>`
          : w.affordable_now
          ? `<span class="badge badge-green">Sofort kaufbar</span>`
          : "";

      return `
      <div class="item-card">
        <div class="item-card-header">
          <div>
            <div class="item-title-row">
              <span class="badge badge-amber">Prio ${w.priority}</span>
              <span class="item-title">${esc(w.name)}</span>
              <span class="badge badge-muted">${esc(w.category)}</span>
              ${w.savings_vs_new_pct ? `<span class="badge badge-green">-${w.savings_vs_new_pct}% vs. Neu</span>` : ""}
            </div>
            ${linkedHtml}
          </div>
          <div class="btn-group">
            <button class="btn btn-small btn-secondary" onclick="openMarkPurchasedModal(${w.id})">✓ Gekauft</button>
            <button class="btn btn-small btn-ghost" onclick="openWishlistModal(${w.id})">Bearbeiten</button>
            <button class="btn btn-small btn-danger" onclick="deleteResource('wishlist', ${w.id})">Löschen</button>
          </div>
        </div>
        <div class="meta-grid">
          <div class="meta-cell">
            <label>Zielpreis</label>
            <strong>${eur(w.target_price)}</strong>
            <div class="muted">
              Markt Ø ${eur(w.market_avg_price)}${w.buy_is_scraped ? ` (${esc(w.market_avg_source)})` : ""} · <a href="#" onclick="event.preventDefault();openEbaySoldModal('wishlist', ${w.id})" style="color:var(--cyan);">eBay-Basis</a>
            </div>
          </div>
          <div class="meta-cell">
            <label>Aufpreis</label>
            <strong style="color:var(--cyan)">${eur(w.net_upgrade_cost)}</strong>
            ${w.linked_net > 0 ? `<div class="muted">Verkäufe: ${eur(w.linked_net)}</div>` : ""}
          </div>
          <div class="meta-cell">
            <label>Nur Sparrate</label>
            <strong>${w.gap_cash_only <= 0 ? "Sofort" : w.months_cash_only !== null ? `ca. ${w.months_cash_only} Mon.` : "Offen"}</strong>
            <div class="muted">Fehlend: ${eur(w.gap_cash_only)}</div>
          </div>
          <div class="meta-cell">
            <label>Mit Verkauf</label>
            <strong>${esc(w.standalone_date)}</strong>
          </div>
          <div class="meta-cell">
            <label>In Reihenfolge</label>
            <strong style="color:var(--amber)">${esc(w.sequential_date)}</strong>
            <div class="muted">Kumuliert: ${eur(w.sequential_cumulative_cost)}</div>
          </div>
        </div>
        ${
          (() => {
            const fc = w.financing_comparison;
            if (!fc) return "";
            const badgeCls = fc.verdict === "0% lohnt" ? "badge-green" : fc.verdict === "Abwägen" ? "badge-amber" : "badge-cyan";
            const fitTxt = fc.rate_fits_savings ? "Rate gedeckt" : "über Sparrate";
            const fitClr = fc.rate_fits_savings ? "var(--green)" : "var(--rose)";
            const waitTxt =
              fc.wait_months !== null && fc.wait_months > 0
                ? `Sofort vs. ${fc.wait_months} Mon. warten${fc.cost_per_month_saved !== null ? ` (~${Math.round(fc.cost_per_month_saved)} €/Mon.)` : ""}`
                : "Sofort kaufbar";
            return `
            <div class="action-item" style="margin-bottom:12px;">
              <div class="action-item-top" style="flex-wrap:wrap;">
                <span class="badge ${badgeCls}">${esc(fc.verdict)}</span>
                <span><strong>${fc.months}× ${eur(fc.monthly_rate)}/Mon.</strong> (${esc(fc.dealer_portal)}: ${eur(fc.dealer_price)}) · <span style="color:${fitClr}">${fitTxt}</span></span>
                <span class="muted">eBay lohnt &lt; <strong>${eur(fc.ebay_breakeven_price)}</strong> · ${waitTxt}</span>
              </div>
            </div>`;
          })()
        }
        ${
          (() => {
            const buyChips = [
              ...(w.buy_offers || []).map(
                (bo) =>
                  `<a class="platform-link" href="${esc(bo.url)}" target="_blank" rel="noopener">${esc(bo.portal)}${bo.condition ? ` · ${esc(bo.condition)}` : ""} (${eur(bo.price)}) ↗</a>`
              ),
              w.new_price > 0 && w.buy_new_url
                ? `<a class="platform-link" href="${esc(w.buy_new_url)}" target="_blank" rel="noopener">${esc(w.buy_new_portal || "Neu")} Neu (${eur(w.new_price)}) ↗</a>`
                : "",
            ].filter(Boolean);
            const chipsHtml = buyChips.length ? `<div class="platform-links">${buyChips.join("")}</div>` : "";
            if (!unlockHtml && !chipsHtml && !w.notes) return "";
            return `<div class="item-footer"><div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;">${unlockHtml}${chipsHtml}</div>${w.notes ? `<div class="muted">${esc(w.notes)}</div>` : ""}</div>`;
          })()
        }
      </div>`;
    })
    .join("");
}

function renderInventory(inventory, budget) {
  const summaryEl = document.getElementById("inventory-summary-bar");
  summaryEl.innerHTML = `
    <div class="summary-pill">Inseriert: <strong>${eur(budget.pipeline_listed_net)}</strong></div>
    <div class="summary-pill">Geplant: <strong>${eur(budget.pipeline_planned_net)}</strong></div>
    <div class="summary-pill">Sofort-Ankauf Alternative: <strong>${eur(budget.instant_tradein_total)}</strong></div>
    <div class="summary-pill">Bereits verkauft: <strong>${eur(budget.sold_realized_total)}</strong></div>
  `;

  const el = document.getElementById("inventory-container");
  if (!inventory.length) {
    el.innerHTML = `<div class="card"><p class="muted">Noch kein eigenes Gear im Bestand. Füge Geräte hinzu, die du verkaufen möchtest.</p></div>`;
    return;
  }

  const statusBadge = (s) => {
    if (s === "verkauft") return "badge-green";
    if (s === "inseriert") return "badge-cyan";
    if (s === "geplant") return "badge-amber";
    return "badge-muted";
  };

  el.innerHTML = inventory
    .map((item) => {
      const recBadge =
        item.recommended_channel === "Ankauf"
          ? `<span class="badge badge-cyan">Empfehlung: Sofort-Ankauf</span>`
          : `<span class="badge badge-amber">Empfehlung: Privatverkauf (+${eur(item.diff_eur)})</span>`;

      return `
      <div class="item-card">
        <div class="item-card-header">
          <div>
            <div class="item-title-row">
              <span class="badge ${statusBadge(item.status)}">${esc(item.status.toUpperCase())}</span>
              <span class="item-title">${esc(item.name)}</span>
              <span class="badge badge-muted">${esc(item.condition)}</span>
              ${item.is_legacy_model ? `<span class="badge badge-danger">Auslaufmodell</span>` : ""}
              ${item.status !== "verkauft" && item.status !== "behalten" ? recBadge : ""}
            </div>
          </div>
          <div class="btn-group">
            ${
              item.status === "geplant"
                ? `<button class="btn btn-small btn-secondary" onclick="quickInventoryStatus(${item.id}, 'inseriert')">Als inseriert markieren</button>`
                : ""
            }
            ${
              item.status !== "verkauft"
                ? `<button class="btn btn-small btn-primary" onclick="openMarkSoldModal(${item.id})">✓ Verkauft</button>`
                : ""
            }
            <button class="btn btn-small btn-ghost" onclick="openInventoryModal(${item.id})">Bearbeiten</button>
            <button class="btn btn-small btn-danger" onclick="deleteResource('inventory', ${item.id})">Löschen</button>
          </div>
        </div>
        <div class="meta-grid">
          <div class="meta-cell">
            <label>Privatverkauf Ø</label>
            <strong>${eur(item.private_net)}</strong>
            <div class="muted">
              <a href="#" onclick="event.preventDefault();openEbaySoldModal('inventory', ${item.id})" style="color:var(--cyan);">eBay-Basis</a>
            </div>
          </div>
          <div class="meta-cell" title="${esc(item.tradein_matched_title || "")}">
            <label>Händler-Ankauf</label>
            <strong>${eur(item.tradein_net)}</strong>
            <div class="muted">${esc(item.tradein_source || "")} · Diff ${item.diff_eur >= 0 ? "+" : ""}${eur(item.diff_eur)}</div>
          </div>
          <div class="meta-cell">
            <label>Kanal &amp; Dauer</label>
            <strong>${esc(item.selling_channel)}</strong>
            <div class="muted">~${item.effective_days_to_sell} Tage</div>
          </div>
        </div>
        <div class="item-footer">
          <div class="platform-links">
            ${(item.tradein_links || [])
              .map((tl) => {
                const est = item.tradein_portals ? item.tradein_portals[tl.portal] : null;
                const isExact = item.tradein_is_scraped && tl.portal === item.tradein_best_portal;
                return `<a class="platform-link" href="${esc(tl.url)}" target="_blank" rel="noopener">${esc(tl.label)}${est ? ` (${isExact ? "" : "~"}${eur(est)})` : ""}</a>`;
              })
              .join("")}
          </div>
          ${item.notes ? `<span class="muted">${esc(item.notes)}</span>` : ""}
        </div>
      </div>`;
    })
    .join("");
}

function renderWatches(watches) {
  const el = document.getElementById("watches-container");
  if (!watches.length) {
    el.innerHTML = `<p class="muted">Keine Suchprofile aktiv. Erstelle ein Suchprofil oder lege ein Wunsch-Gear an.</p>`;
    return;
  }

  el.innerHTML = watches
    .map((w) => {
      const statusCls =
        w.last_status === "ok"
          ? "badge-green"
          : w.last_status === "blocked"
          ? "badge-danger"
          : "badge-muted";
      return `
      <div class="watch-card">
        <div class="action-item-top">
          <strong>${esc(w.query)}</strong>
          <span class="badge ${statusCls}">${esc(w.last_status || "neu")}</span>
        </div>
        <div class="muted">
          ${eur(w.min_price)} – ${w.max_price ? eur(w.max_price) : "offen"}
          ${w.feed_url ? ` · <span style="color:var(--cyan)">Auto-Feed</span>` : ""}
        </div>
        ${w.feed_url && w.last_message ? `<div class="muted">${esc(w.last_message)}</div>` : ""}
        <div class="platform-links">
          ${(w.platform_links || [])
            .map((pl) => `<a class="platform-link" href="${esc(pl.url)}" target="_blank" rel="noopener">${esc(pl.label)} ↗</a>`)
            .join("")}
        </div>
        <div class="btn-group" style="margin-top:6px;">
          <button class="btn btn-small btn-ghost" onclick="openWatchModal(${w.id})">Bearbeiten</button>
          <button class="btn btn-small btn-danger" onclick="deleteResource('watches', ${w.id})">Löschen</button>
        </div>
      </div>`;
    })
    .join("");
}

function renderPriceHistorySelector(wishlist, priceHistory) {
  const sel = document.getElementById("price-chart-wish-select");
  if (!wishlist.length) {
    sel.innerHTML = `<option value="">Alle Angebote</option>`;
    renderPriceHistoryChart(null, priceHistory, null);
    return;
  }
  if (!state.selectedChartWishId || !wishlist.some((w) => w.id === state.selectedChartWishId)) {
    state.selectedChartWishId = wishlist[0].id;
  }
  sel.innerHTML = wishlist
    .map((w) => `<option value="${w.id}" ${w.id === state.selectedChartWishId ? "selected" : ""}>${esc(w.name)}</option>`)
    .join("");

  const activeWish = wishlist.find((w) => w.id === state.selectedChartWishId);
  renderPriceHistoryChart(activeWish, priceHistory, state.selectedChartWishId);
}

function renderPriceHistoryChart(wish, priceHistory, wishId) {
  const wrap = document.getElementById("price-history-chart");
  if (!wrap) return;
  const points = (priceHistory || []).filter((p) => !wishId || p.wishlist_item_id === wishId);
  if (!points.length) {
    wrap.innerHTML = `<p class="muted">Für dieses Gear gibt es noch keine Preis-Historie. Erfasse Angebote, um den Preisverlauf zu verfolgen.</p>`;
    return;
  }

  const w = 640;
  const h = 210;
  const pad = { top: 20, right: 20, bottom: 32, left: 60 };
  const iw = w - pad.left - pad.right;
  const ih = h - pad.top - pad.bottom;

  const prices = points.map((p) => Number(p.price));
  if (wish) {
    prices.push(Number(wish.target_price), Number(wish.market_avg_price || wish.target_price));
  }
  const minP = Math.max(0, Math.floor((Math.min(...prices) * 0.9) / 50) * 50);
  const maxP = Math.ceil((Math.max(...prices) * 1.08) / 50) * 50;
  const span = Math.max(100, maxP - minP);

  const xAt = (i) => pad.left + (points.length === 1 ? iw / 2 : (i / (points.length - 1)) * iw);
  const yAt = (val) => pad.top + ih - ((val - minP) / span) * ih;

  let grid = "";
  for (let s = 0; s <= 3; s++) {
    const val = minP + (span / 3) * s;
    const y = yAt(val);
    grid += `<line x1="${pad.left}" y1="${y}" x2="${w - pad.right}" y2="${y}" stroke="rgba(255,255,255,0.08)" stroke-dasharray="3 3" />`;
    grid += `<text x="${pad.left - 8}" y="${y + 4}" text-anchor="end" fill="#a9b4c8" font-size="12">${Math.round(val)}€</text>`;
  }

  let refLines = "";
  if (wish && wish.target_price > 0) {
    const ty = yAt(wish.target_price);
    refLines += `<line x1="${pad.left}" y1="${ty}" x2="${w - pad.right}" y2="${ty}" stroke="#10b981" stroke-width="1.5" stroke-dasharray="5 4" />`;
    refLines += `<text x="${w - pad.right}" y="${ty - 4}" text-anchor="end" fill="#6ee7b7" font-size="12">Zielpreis: ${eur(wish.target_price)}</text>`;
  }
  if (wish && wish.market_avg_price > 0) {
    const my = yAt(wish.market_avg_price);
    refLines += `<line x1="${pad.left}" y1="${my}" x2="${w - pad.right}" y2="${my}" stroke="#f59e0b" stroke-width="1.2" stroke-dasharray="2 3" />`;
    refLines += `<text x="${pad.left + 6}" y="${my - 4}" fill="#fcd34d" font-size="12">Markt Ø: ${eur(wish.market_avg_price)}</text>`;
  }

  const poly = points.map((p, i) => `${xAt(i).toFixed(1)},${yAt(p.price).toFixed(1)}`).join(" ");
  const dots = points
    .map(
      (p, i) => `
      <circle cx="${xAt(i)}" cy="${yAt(p.price)}" r="4" fill="#38bdf8">
        <title>${fmtDate(p.recorded_at)} · ${esc(p.source)}: ${eur(p.price)}</title>
      </circle>
      <text x="${xAt(i)}" y="${h - 10}" text-anchor="middle" fill="#a9b4c8" font-size="11.5">${fmtDate(p.recorded_at).slice(0, 5)}</text>
    `
    )
    .join("");

  wrap.innerHTML = `
    <svg viewBox="0 0 ${w} ${h}">
      ${grid}
      ${refLines}
      <polyline fill="none" stroke="#06b6d4" stroke-width="2.5" points="${poly}" />
      ${dots}
    </svg>
  `;
}

function renderListings(listings) {
  const filter = document.getElementById("listings-filter-status").value;
  const filtered =
    filter === "active"
      ? listings.filter((l) => !["verworfen", "beendet", "gekauft"].includes(l.status))
      : listings;

  const el = document.getElementById("listings-container");
  if (!filtered.length) {
    el.innerHTML = `<p class="muted">Keine passenden Angebote in dieser Ansicht.</p>`;
    return;
  }

  el.innerHTML = filtered
    .map((l) => {
      const scoreCls = l.deal_score >= 70 ? "score-high" : l.deal_score >= 50 ? "score-mid" : "score-low";
      return `
      <div class="item-card">
        <div class="item-card-header">
          <div>
            <div class="item-title-row">
              <span class="score-pill ${scoreCls}">${l.deal_score}/100</span>
              <span class="item-title">${esc(l.title)}</span>
              <span class="badge ${verdictBadgeClass(l.verdict_code)}">${esc(l.verdict_label)}</span>
              ${l.is_alert ? `<span class="badge badge-green">🎯 Ziel-Treffer</span>` : ""}
            </div>
            <p class="muted" style="margin-top:5px;">
              ${esc(l.platform)} · ${esc(l.seller_type)} · Zustand: ${esc(l.condition)}
              ${l.shutter_count ? ` · ${l.shutter_count.toLocaleString("de-DE")} Auslösungen` : ""}
              ${l.location ? ` · ${esc(l.location)}` : ""}
              ${l.wishlist_name ? ` · Für: <strong>${esc(l.wishlist_name)}</strong>` : ""}
            </p>
          </div>
          <div class="btn-group">
            ${l.url ? `<a class="btn btn-small btn-secondary" href="${esc(l.url)}" target="_blank" rel="noopener">Inserat ↗</a>` : ""}
            <button class="btn btn-small btn-ghost" onclick="openListingModal(${l.id})">Bearbeiten / Preis</button>
            <button class="btn btn-small btn-ghost" onclick="setListingStatus(${l.id}, 'verworfen')">Verwerfen</button>
            <button class="btn btn-small btn-danger" onclick="deleteResource('listings', ${l.id})">Löschen</button>
          </div>
        </div>
        <div class="meta-grid">
          <div class="meta-cell">
            <label>Gesamtpreis</label>
            <strong>${eur(l.total_price)}</strong>
            ${l.shipping > 0 ? `<div class="muted">${eur(l.price)} + ${eur(l.shipping)}</div>` : ""}
          </div>
          <div class="meta-cell">
            <label>Risiko-bereinigt</label>
            <strong>${eur(l.risk_adjusted_price)}</strong>
            <div class="muted">${l.seller_type === "Privat" ? "Privat" : "Händler-Garantie"}</div>
          </div>
          <div class="meta-cell">
            <label>vs. Zielpreis</label>
            <strong style="color:${l.diff_vs_target <= 0 ? "var(--green)" : "var(--amber)"}">
              ${l.diff_vs_target > 0 ? "+" : ""}${eur(l.diff_vs_target)}
            </strong>
            <div class="muted">${l.diff_vs_market_pct > 0 ? "+" : ""}${l.diff_vs_market_pct}% vs. Ø</div>
          </div>
          <div class="meta-cell">
            <label>Liquidität</label>
            <strong>${l.affordable_cash ? "Cash reicht" : l.affordable_with_linked ? "Mit Verkauf" : "Knapp"}</strong>
            <div class="muted">${fmtDate(l.first_seen_at)}</div>
          </div>
        </div>
        ${l.notes ? `<div class="item-footer"><span class="muted">${esc(l.notes)}</span></div>` : ""}
      </div>`;
    })
    .join("");
}

function renderSettingsForm(s) {
  const form = document.getElementById("settings-form");
  Object.keys(s).forEach((k) => {
    if (form.elements[k]) {
      form.elements[k].value = s[k];
    }
  });
}

/* ---------------- Modals ---------------- */

function openModal(title, html) {
  document.getElementById("modal-title").textContent = title;
  document.getElementById("modal-body").innerHTML = html;
  document.getElementById("modal-backdrop").classList.remove("hidden");
}

function closeModal() {
  document.getElementById("modal-backdrop").classList.add("hidden");
}

function openInventoryModal(id = null) {
  const existing = id ? state.dashboard.inventory.find((x) => x.id === id) : null;
  openModal(
    existing ? "Bestands-Gear bearbeiten" : "Neues Gear zum Bestand hinzufügen",
    `
    <form id="inv-form" class="form-grid">
      <label class="full-width">
        <span>Modell / Bezeichnung</span>
        <input type="text" name="name" required value="${esc(existing?.name || "")}" placeholder="z.B. Sony Alpha 7 III Body" />
      </label>
      <label>
        <span>Kategorie</span>
        <select name="category">
          ${["Kamera", "Objektiv", "Licht", "Audio", "Drohne/Gimbal", "Zubehör"]
            .map((c) => `<option ${existing?.category === c ? "selected" : ""}>${c}</option>`)
            .join("")}
        </select>
      </label>
      <label>
        <span>Zustand</span>
        <select name="condition">
          ${["Wie neu", "Sehr gut", "Gut", "Stark gebraucht"]
            .map((c) => `<option ${existing?.condition === c ? "selected" : ""}>${c}</option>`)
            .join("")}
        </select>
      </label>
      <label>
        <span>Privat-Verkaufspreis (€, leer = eBay-Verkauft-Basis)</span>
        <input type="number" step="5" name="estimated_private_price" placeholder="Manuell oder aus eBay Verkauft" value="${existing?.manual_private_price > 0 ? existing.manual_private_price : ""}" />
      </label>
      <label>
        <span>Händler-Ankaufspreis (€, leer = Auto nach Zustand)</span>
        <input type="number" step="5" name="estimated_tradein_price" placeholder="Wird automatisch ermittelt" value="${existing?.manual_tradein_price > 0 ? existing.manual_tradein_price : ""}" />
      </label>
      <div class="full-width info-box" id="inv-tradein-preview" style="padding:10px 12px;"></div>
      <label>
        <span>Status</span>
        <select name="status">
          ${[
            ["geplant", "Geplant (noch zu inserieren)"],
            ["inseriert", "Inseriert (online)"],
            ["behalten", "Behalten (Reserve)"],
            ["verkauft", "Bereits verkauft"],
          ]
            .map(([v, lbl]) => `<option value="${v}" ${existing?.status === v ? "selected" : ""}>${lbl}</option>`)
            .join("")}
        </select>
      </label>
      <label>
        <span>Verkaufskanal</span>
        <select name="selling_channel">
          ${["Unentschieden", "Privat", "Ankauf"]
            .map((c) => `<option ${existing?.selling_channel === c ? "selected" : ""}>${c}</option>`)
            .join("")}
        </select>
      </label>
      <label>
        <span>Wie oft nutzt du es noch?</span>
        <select name="usage_frequency">
          ${["nie", "selten", "oft"]
            .map((c) => `<option ${existing?.usage_frequency === c ? "selected" : ""}>${c}</option>`)
            .join("")}
        </select>
      </label>
      <label>
        <span>Erwartete Verkaufsdauer (Tage)</span>
        <input type="number" name="expected_days_to_sell" value="${existing?.expected_days_to_sell ?? 21}" />
      </label>
      <label class="checkbox-inline full-width">
        <input type="checkbox" name="is_legacy_model" ${existing?.is_legacy_model ? "checked" : ""} />
        <span>Auslaufmodell / Nachfolger bereits am Markt (höherer Wertverlust)</span>
      </label>
      <label class="full-width">
        <span>Notizen (Auslösungen, Zubehör, OVP)</span>
        <textarea name="notes" rows="2">${esc(existing?.notes || "")}</textarea>
      </label>
      <div class="form-actions full-width">
        <button type="button" class="btn btn-ghost" onclick="closeModal()">Abbrechen</button>
        <button type="submit" class="btn btn-primary">Speichern</button>
      </div>
    </form>
  `
  );

  const invForm = document.getElementById("inv-form");
  const updateTradeinPreview = () => {
    const manualPriv = Number(invForm.elements.estimated_private_price.value || 0);
    const priv = manualPriv > 0 ? manualPriv : Number(existing?.ebay_sold_stats?.mean || 0);
    const manual = Number(invForm.elements.estimated_tradein_price.value || 0);
    const cond = invForm.elements.condition.value;
    const cat = invForm.elements.category.value;
    const isLeg = invForm.elements.is_legacy_model.checked;
    const previewEl = document.getElementById("inv-tradein-preview");

    if (priv <= 0) {
      previewEl.innerHTML = `<span class="muted">Gib einen Privat-Verkaufspreis ein (oder importiere eBay-Verkauft-Preise), damit der beste Ankaufspreis für <strong>${esc(cond)}</strong> berechnet wird.</span>`;
      return;
    }

    const baseRates = {
      "Wie neu": { MPB: 0.81, Calumet: 0.79, Rebuy: 0.74 },
      "Sehr gut": { MPB: 0.76, Calumet: 0.74, Rebuy: 0.69 },
      Gut: { MPB: 0.67, Calumet: 0.65, Rebuy: 0.60 },
      "Stark gebraucht": { MPB: 0.53, Calumet: 0.50, Rebuy: 0.45 },
    }[cond] || { MPB: 0.76, Calumet: 0.74, Rebuy: 0.69 };

    const catAdj = cat === "Objektiv" ? 0.02 : cat === "Kamera" ? 0.0 : -0.04;
    const legAdj = isLeg ? -0.02 : 0.0;
    const portals = {};
    let bestPortal = "MPB";
    let bestPrice = 0;

    for (const [p, r] of Object.entries(baseRates)) {
      const eff = Math.max(0.3, Math.min(0.88, r + catAdj + legAdj));
      const est = Math.round((priv * eff) / 5) * 5;
      portals[p] = est;
      if (est > bestPrice) {
        bestPrice = est;
        bestPortal = p;
      }
    }

    const modeNote =
      manual > 0
        ? `Manueller Wert aktiv (<strong>${eur(manual)}</strong>) — leer lassen für Auto-Schätzung:`
        : `<strong>Bester geschätzter Ankauf (${esc(cond)}): ${eur(bestPrice)}</strong> (${esc(bestPortal)}) ·`;
    previewEl.innerHTML = `${modeNote} <span class="muted">MPB ~${eur(portals.MPB)} · Calumet ~${eur(portals.Calumet)} · Rebuy ~${eur(portals.Rebuy)}</span>`;
  };

  ["estimated_private_price", "estimated_tradein_price", "condition", "category", "is_legacy_model"].forEach(
    (name) => invForm.elements[name].addEventListener("input", updateTradeinPreview)
  );
  invForm.elements.condition.addEventListener("change", updateTradeinPreview);
  invForm.elements.category.addEventListener("change", updateTradeinPreview);
  invForm.elements.is_legacy_model.addEventListener("change", updateTradeinPreview);
  updateTradeinPreview();

  invForm.onsubmit = async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const payload = Object.fromEntries(fd.entries());
    payload.is_legacy_model = e.target.elements.is_legacy_model.checked;
    if (existing) {
      await api(`/api/inventory/${existing.id}`, { method: "PUT", body: JSON.stringify(payload) });
      toast("Bestands-Artikel aktualisiert.");
    } else {
      await api("/api/inventory", { method: "POST", body: JSON.stringify(payload) });
      toast("Bestands-Artikel hinzugefügt.");
    }
    closeModal();
    await loadDashboard();
  };
}

function openMarkSoldModal(id) {
  const item = state.dashboard.inventory.find((x) => x.id === id);
  if (!item) return;
  openModal(
    `Verkauf buchen: ${item.name}`,
    `
    <form id="sold-form" class="form-grid">
      <label class="full-width">
        <span>Tatsächlich erzielter Verkaufspreis (€)</span>
        <input type="number" step="1" name="sold_price" required value="${Math.round(item.expected_net)}" />
      </label>
      <label class="checkbox-inline full-width">
        <input type="checkbox" name="add_to_budget" checked />
        <span>Erlös direkt auf mein aktuelles Gear-Budget anrechnen</span>
      </label>
      <div class="form-actions full-width">
        <button type="button" class="btn btn-ghost" onclick="closeModal()">Abbrechen</button>
        <button type="submit" class="btn btn-primary">Verkauf abschließen</button>
      </div>
    </form>
  `
  );
  document.getElementById("sold-form").onsubmit = async (e) => {
    e.preventDefault();
    const sold_price = Number(e.target.elements.sold_price.value);
    const add_to_budget = e.target.elements.add_to_budget.checked;
    await api(`/api/inventory/${id}`, {
      method: "PUT",
      body: JSON.stringify({ status: "verkauft", sold_price, add_to_budget }),
    });
    closeModal();
    toast("Verkauf verbucht und Budget aktualisiert!");
    await loadDashboard();
  };
}

function openWishlistModal(id = null) {
  const existing = id ? state.dashboard.wishlist.find((x) => x.id === id) : null;
  const sellableInv = state.dashboard.inventory.filter((i) => i.status !== "verkauft");
  const linkedSet = new Set(existing?.linked_inventory_ids || []);

  openModal(
    existing ? "Wunsch-Gear bearbeiten" : "Neues Wunsch-Gear anlegen",
    `
    <form id="wish-form" class="form-grid">
      <label class="full-width">
        <span>Modell / Bezeichnung</span>
        <input type="text" name="name" required value="${esc(existing?.name || "")}" placeholder="z.B. Sony Alpha 7 IV Body" />
      </label>
      <label>
        <span>Kategorie</span>
        <select name="category">
          ${["Kamera", "Objektiv", "Licht", "Audio", "Drohne/Gimbal", "Zubehör"]
            .map((c) => `<option ${existing?.category === c ? "selected" : ""}>${c}</option>`)
            .join("")}
        </select>
      </label>
      <label>
        <span>Priorität (1 = Zuerst kaufen)</span>
        <select name="priority">
          ${[1, 2, 3, 4, 5]
            .map((p) => `<option value="${p}" ${(existing?.priority ?? 2) === p ? "selected" : ""}>Priorität ${p}</option>`)
            .join("")}
        </select>
      </label>
      <label>
        <span>Dein Gebraucht-Zielpreis (€)</span>
        <input type="number" step="10" name="target_price" required value="${existing?.target_price ?? 1000}" />
      </label>
      <label>
        <span>Aktueller Markt-Durchschnitt (€, leer = Auto)</span>
        <input type="number" step="10" name="market_avg_price" placeholder="Automatisch aus Angeboten" value="${existing?.manual_market_avg_price > 0 ? existing.manual_market_avg_price : ""}" />
      </label>
      <label>
        <span>Aktueller Neupreis (Referenz, €)</span>
        <input type="number" step="10" name="new_price" value="${existing?.new_price ?? 0}" />
      </label>
      <label>
        <span>Max. Auslösungen (optional bei Kameras)</span>
        <input type="number" step="1000" name="max_shutter_count" value="${existing?.max_shutter_count ?? ""}" />
      </label>
      <label>
        <span>Zahlungsart</span>
        <select name="financing_months">
          ${[
            [0, "Barkauf"],
            [12, "0%-Finanzierung (12 Mon.)"],
            [24, "0%-Finanzierung (24 Mon.)"],
            [36, "0%-Finanzierung (36 Mon.)"],
          ]
            .map(([m, lbl]) => `<option value="${m}" ${(existing?.financing_months ?? 0) === m ? "selected" : ""}>${lbl}</option>`)
            .join("")}
        </select>
      </label>
      <label>
        <span>Händler-0%-Preis (€, leer = Auto)</span>
        <input type="number" step="10" name="dealer_price" placeholder="Automatisch (Calumet)" value="${existing?.dealer_price > 0 ? existing.dealer_price : ""}" />
      </label>
      <div class="full-width">
        <span style="display:block;font-size:13.5px;color:var(--text-muted);margin-bottom:8px;">
          Gegenfinanzierung durch Bestands-Verkauf (optional)
        </span>
        <div class="multi-check-list">
          ${
            sellableInv.length
              ? sellableInv
                  .map(
                    (i) => `
                <label>
                  <input type="checkbox" name="linked_inv" value="${i.id}" ${linkedSet.has(i.id) ? "checked" : ""} />
                  ${esc(i.name)} (~${eur(i.expected_net)})
                </label>`
                  )
                  .join("")
              : `<span class="muted">Kein Bestands-Gear vorhanden</span>`
          }
        </div>
      </div>
      ${
        !existing
          ? `<label class="checkbox-inline full-width">
              <input type="checkbox" name="auto_create_watch" checked />
              <span>Automatisch Suchprofil im Markt-Monitor erstellen</span>
            </label>`
          : ""
      }
      <label class="full-width">
        <span>Notizen</span>
        <textarea name="notes" rows="2">${esc(existing?.notes || "")}</textarea>
      </label>
      <div class="form-actions full-width">
        <button type="button" class="btn btn-ghost" onclick="closeModal()">Abbrechen</button>
        <button type="submit" class="btn btn-primary">Speichern</button>
      </div>
    </form>
  `
  );

  document.getElementById("wish-form").onsubmit = async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const payload = Object.fromEntries(fd.entries());
    payload.linked_inventory_ids = Array.from(
      e.target.querySelectorAll('input[name="linked_inv"]:checked')
    ).map((el) => Number(el.value));
    if (!existing) {
      payload.auto_create_watch = e.target.elements.auto_create_watch.checked;
      await api("/api/wishlist", { method: "POST", body: JSON.stringify(payload) });
      toast("Wunsch-Gear angelegt.");
    } else {
      await api(`/api/wishlist/${existing.id}`, { method: "PUT", body: JSON.stringify(payload) });
      toast("Wunsch-Gear aktualisiert.");
    }
    closeModal();
    await loadDashboard();
  };
}

function openMarkPurchasedModal(id) {
  const item = state.dashboard.wishlist.find((x) => x.id === id);
  if (!item) return;
  openModal(
    `Kauf buchen: ${item.name}`,
    `
    <form id="buy-form" class="form-grid">
      <label class="full-width">
        <span>Bezahlter Kaufpreis (€)</span>
        <input type="number" step="1" name="purchased_price" required value="${Math.round(item.target_price)}" />
      </label>
      <label class="checkbox-inline full-width">
        <input type="checkbox" name="deduct_from_budget" checked />
        <span>Kaufpreis direkt von meinem Gear-Budget abziehen</span>
      </label>
      <div class="form-actions full-width">
        <button type="button" class="btn btn-ghost" onclick="closeModal()">Abbrechen</button>
        <button type="submit" class="btn btn-primary">Kauf abschließen</button>
      </div>
    </form>
  `
  );
  document.getElementById("buy-form").onsubmit = async (e) => {
    e.preventDefault();
    const purchased_price = Number(e.target.elements.purchased_price.value);
    const deduct_from_budget = e.target.elements.deduct_from_budget.checked;
    await api(`/api/wishlist/${id}`, {
      method: "PUT",
      body: JSON.stringify({ status: "gekauft", purchased_price, deduct_from_budget }),
    });
    closeModal();
    toast("Glückwunsch zum neuen Gear!");
    await loadDashboard();
  };
}

function openWatchModal(id = null) {
  const existing = id ? state.dashboard.watches.find((x) => x.id === id) : null;
  const wishes = state.dashboard.wishlist;
  openModal(
    existing ? "Suchprofil bearbeiten" : "Neues Suchprofil erstellen",
    `
    <form id="watch-form" class="form-grid">
      <label class="full-width">
        <span>Suchbegriff</span>
        <input type="text" name="query" required value="${esc(existing?.query || "")}" placeholder="z.B. Sony A7 IV" />
      </label>
      <label>
        <span>Verknüpftes Wunsch-Gear</span>
        <select name="wishlist_item_id">
          <option value="">(Keine Verknüpfung)</option>
          ${wishes
            .map(
              (w) =>
                `<option value="${w.id}" ${existing?.wishlist_item_id === w.id ? "selected" : ""}>${esc(w.name)}</option>`
            )
            .join("")}
        </select>
      </label>
      <label>
        <span>Plattform</span>
        <select name="platform">
          ${["Alle", "Kleinanzeigen", "MPB", "eBay.de", "Calumet", "DSLR-Forum", "RSS/Feed"]
            .map((p) => `<option ${existing?.platform === p ? "selected" : ""}>${p}</option>`)
            .join("")}
        </select>
      </label>
      <label>
        <span>Min-Preis (€, filtert Fake/Zubehör)</span>
        <input type="number" step="10" name="min_price" value="${existing?.min_price ?? 100}" />
      </label>
      <label>
        <span>Max-Zielpreis (€)</span>
        <input type="number" step="10" name="max_price" value="${existing?.max_price ?? ""}" />
      </label>
      <label class="full-width">
        <span>Ausschluss-Keywords (kommagetrennt)</span>
        <input type="text" name="exclude_keywords" value="${esc(existing?.exclude_keywords ?? "defekt, bastler, ovp, karton")}" />
      </label>
      <label class="full-width">
        <span>RSS / Atom / JSON Feed-URL (optional für automatische Prüfung)</span>
        <input type="url" name="feed_url" value="${esc(existing?.feed_url || "")}" placeholder="https://..." />
      </label>
      <div class="form-actions full-width">
        <button type="button" class="btn btn-ghost" onclick="closeModal()">Abbrechen</button>
        <button type="submit" class="btn btn-primary">Speichern</button>
      </div>
    </form>
  `
  );
  document.getElementById("watch-form").onsubmit = async (e) => {
    e.preventDefault();
    const payload = Object.fromEntries(new FormData(e.target).entries());
    if (existing) {
      await api(`/api/watches/${existing.id}`, { method: "PUT", body: JSON.stringify(payload) });
      toast("Suchprofil aktualisiert.");
    } else {
      await api("/api/watches", { method: "POST", body: JSON.stringify(payload) });
      toast("Suchprofil erstellt.");
    }
    closeModal();
    await loadDashboard();
  };
}

function openListingModal(id = null, prefill = null) {
  const existing = id ? state.dashboard.listings.find((x) => x.id === id) : null;
  const data = prefill || existing || {};
  const wishes = state.dashboard.wishlist;

  openModal(
    existing ? "Angebot bearbeiten / Preis aktualisieren" : "Neues Gebraucht-Angebot erfassen",
    `
    <form id="listing-form" class="form-grid">
      <label class="full-width">
        <span>Titel des Inserats</span>
        <input type="text" name="title" required value="${esc(data.title || "")}" placeholder="z.B. Sony Alpha 7 IV Body, 8.000 Klicks" />
      </label>
      <label>
        <span>Wunsch-Gear Zuordnung</span>
        <select name="wishlist_item_id">
          <option value="">(Automatisch / Keine)</option>
          ${wishes
            .map(
              (w) =>
                `<option value="${w.id}" ${data.wishlist_item_id === w.id ? "selected" : ""}>${esc(w.name)}</option>`
            )
            .join("")}
        </select>
      </label>
      <label>
        <span>Plattform</span>
        <select name="platform">
          ${["Kleinanzeigen", "MPB", "eBay.de", "Calumet", "DSLR-Forum", "Sonstige"]
            .map((p) => `<option ${data.platform === p ? "selected" : ""}>${p}</option>`)
            .join("")}
        </select>
      </label>
      <label>
        <span>Anbieter-Typ (Garantie-Bewertung)</span>
        <select name="seller_type">
          ${["Privat", "Händler"]
            .map((t) => `<option ${data.seller_type === t ? "selected" : ""}>${t}</option>`)
            .join("")}
        </select>
      </label>
      <label>
        <span>Zustand</span>
        <select name="condition">
          ${["Wie neu", "Sehr gut", "Gut", "Stark gebraucht"]
            .map((c) => `<option ${data.condition === c ? "selected" : ""}>${c}</option>`)
            .join("")}
        </select>
      </label>
      <label>
        <span>Preis (€)</span>
        <input type="number" step="1" name="price" required value="${data.price ?? ""}" />
      </label>
      <label>
        <span>Versand (€)</span>
        <input type="number" step="0.5" name="shipping" value="${data.shipping ?? 0}" />
      </label>
      <label>
        <span>Auslösungen / Shutter Count (optional)</span>
        <input type="number" name="shutter_count" value="${data.shutter_count ?? ""}" />
      </label>
      <label>
        <span>Standort</span>
        <input type="text" name="location" value="${esc(data.location || "")}" placeholder="z.B. Berlin" />
      </label>
      <label class="full-width">
        <span>Inserat-Link (URL)</span>
        <input type="url" name="url" value="${esc(data.url || "")}" placeholder="https://..." />
      </label>
      <label class="full-width">
        <span>Notizen</span>
        <textarea name="notes" rows="2">${esc(data.notes || "")}</textarea>
      </label>
      <div class="form-actions full-width">
        <button type="button" class="btn btn-ghost" onclick="closeModal()">Abbrechen</button>
        <button type="submit" class="btn btn-primary">Angebot speichern &amp; bewerten</button>
      </div>
    </form>
  `
  );

  document.getElementById("listing-form").onsubmit = async (e) => {
    e.preventDefault();
    const payload = Object.fromEntries(new FormData(e.target).entries());
    payload.wishlist_item_id = payload.wishlist_item_id ? Number(payload.wishlist_item_id) : null;
    payload.shutter_count = payload.shutter_count ? Number(payload.shutter_count) : null;
    if (existing) {
      await api(`/api/listings/${existing.id}`, { method: "PUT", body: JSON.stringify(payload) });
      toast("Angebot & Preisverlauf aktualisiert.");
    } else {
      await api("/api/listings", { method: "POST", body: JSON.stringify(payload) });
      toast("Angebot erfasst und analysiert!");
    }
    closeModal();
    await loadDashboard();
  };
}

function openBulkImportModal(items) {
  const wishes = state.dashboard?.wishlist || [];
  const selectedCount = () =>
    document.querySelectorAll(".bulk-import-cb:checked").length;

  openModal(
    `${items.length} Suchergebnisse erkannt`,
    `
    <div style="display:flex;flex-direction:column;gap:12px;">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;">
        <span class="muted">Zubehör, Defekte und falsche Modellvarianten sind automatisch abgewählt.</span>
        <div class="btn-group">
          <button type="button" class="btn btn-small btn-ghost" id="btn-bulk-only-clean">Nur passende</button>
          <button type="button" class="btn btn-small btn-ghost" id="btn-bulk-toggle-all">Alle / Keine</button>
        </div>
      </div>
      <div class="action-list" style="max-height:360px;overflow-y:auto;">
        ${items
          .map(
            (it, idx) => `
          <div class="action-item" style="padding:10px 12px;${it.preselected ? "" : "opacity:0.55;"}">
            <div class="action-item-top" style="gap:10px;align-items:center;">
              <label style="display:flex;align-items:center;gap:8px;cursor:pointer;flex:1;min-width:0;">
                <input type="checkbox" class="bulk-import-cb" data-idx="${idx}" ${it.preselected ? "checked" : ""} />
                <strong>${eur(it.price)}${it.shipping > 0 ? ` (+${eur(it.shipping)})` : ""}</strong>
                <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(it.title)}</span>
              </label>
              ${
                it.excluded_reason
                  ? `<span class="badge badge-danger">${esc(it.excluded_reason)}</span>`
                  : `<span class="badge badge-muted">${esc(it.platform)}</span>`
              }
            </div>
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-top:6px;padding-left:24px;">
              <span class="muted" style="font-size:12.5px;">${esc(it.seller_type)} · ${esc(it.condition)}${it.shutter_count ? ` · ${it.shutter_count.toLocaleString("de-DE")} Ausl.` : ""}${it.location ? ` · ${esc(it.location)}` : ""}</span>
              <select class="sc-wish-fin bulk-wish-select" data-idx="${idx}">
                <option value="">(Kein Wunsch-Gear)</option>
                ${wishes
                  .map(
                    (w) => `<option value="${w.id}" ${it.wishlist_item_id === w.id ? "selected" : ""}>${esc(w.name)}</option>`
                  )
                  .join("")}
              </select>
            </div>
          </div>`
          )
          .join("")}
      </div>
      <div class="form-actions">
        <button type="button" class="btn btn-ghost" onclick="closeModal()">Abbrechen</button>
        <button type="button" class="btn btn-primary" id="btn-bulk-confirm">${selectedCount()} Angebote übernehmen</button>
      </div>
    </div>
  `
  );

  const syncBtn = () => {
    const btn = document.getElementById("btn-bulk-confirm");
    if (btn) btn.textContent = `${selectedCount()} Angebote übernehmen`;
  };

  document.querySelectorAll(".bulk-import-cb").forEach((cb) => {
    cb.onchange = () => {
      const card = cb.closest(".action-item");
      if (card) card.style.opacity = cb.checked ? "1" : "0.55";
      syncBtn();
    };
  });

  document.getElementById("btn-bulk-only-clean").onclick = () => {
    document.querySelectorAll(".bulk-import-cb").forEach((cb) => {
      const idx = Number(cb.dataset.idx);
      cb.checked = Boolean(items[idx]?.preselected);
      const card = cb.closest(".action-item");
      if (card) card.style.opacity = cb.checked ? "1" : "0.55";
    });
    syncBtn();
  };

  document.getElementById("btn-bulk-toggle-all").onclick = () => {
    const cbs = [...document.querySelectorAll(".bulk-import-cb")];
    const allChecked = cbs.every((c) => c.checked);
    cbs.forEach((cb) => {
      cb.checked = !allChecked;
      const card = cb.closest(".action-item");
      if (card) card.style.opacity = cb.checked ? "1" : "0.55";
    });
    syncBtn();
  };

  document.getElementById("btn-bulk-confirm").onclick = async () => {
    const wishMap = {};
    document.querySelectorAll(".bulk-wish-select").forEach((sel) => {
      wishMap[Number(sel.dataset.idx)] = sel.value ? Number(sel.value) : null;
    });
    const chosen = [...document.querySelectorAll(".bulk-import-cb:checked")].map((cb) => {
      const idx = Number(cb.dataset.idx);
      return { ...items[idx], wishlist_item_id: wishMap[idx] ?? items[idx].wishlist_item_id ?? null };
    });
    if (!chosen.length) return toast("Bitte mindestens ein Angebot auswählen.");
    await api("/api/listings/bulk", { method: "POST", body: JSON.stringify({ items: chosen }) });
    document.getElementById("quick-paste-input").value = "";
    closeModal();
    toast(`${chosen.length} Angebote übernommen und bewertet!`);
    await loadDashboard();
  };
}

function openAlertsModal() {
  const alerts = state.dashboard.alerts || [];
  openModal(
    "Benachrichtigungen & Preis-Alarme",
    `
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
      <span class="muted">${alerts.length} Einträge gespeichert</span>
      <button class="btn btn-small btn-secondary" id="btn-mark-alerts-read">Alle als gelesen markieren</button>
    </div>
    <div class="action-list">
      ${
        alerts.length
          ? alerts
              .map(
                (a) => `
              <div class="action-item" style="${a.is_read ? "opacity:0.65;" : "border-color:var(--amber);"}">
                <div class="action-item-top">
                  <strong>${esc(a.title)}</strong>
                  <span class="muted">${fmtDate(a.created_at)}</span>
                </div>
                <div class="muted">${esc(a.message)}</div>
              </div>`
              )
              .join("")
          : `<p class="muted">Aktuell keine Alarme vorhanden.</p>`
      }
    </div>
  `
  );
  document.getElementById("btn-mark-alerts-read").onclick = async () => {
    await api("/api/alerts/read-all", { method: "POST", body: "{}" });
    closeModal();
    await loadDashboard();
  };
}

function openEbaySoldModal(targetType, targetId) {
  const item =
    targetType === "inventory"
      ? state.dashboard.inventory.find((x) => x.id === targetId)
      : state.dashboard.wishlist.find((x) => x.id === targetId);
  if (!item) return;

  const comps = (state.dashboard.sold_comps || []).filter(
    (c) => c.target_type === targetType && c.target_id === targetId
  );
  const stats = item.ebay_sold_stats || { count: 0, mean: 0, median: 0, min: 0, max: 0 };
  const defaultMin = Math.max(
    30,
    Math.round((item.target_price || item.resolved_private_price || item.estimated_private_price || 200) * 0.4)
  );

  openModal(
    `eBay „Verkauft“-Basis: ${item.name}`,
    `
    <div style="display:flex;flex-direction:column;gap:14px;">
      <div class="info-box" style="padding:10px 12px;">
        <strong>eBay-Durchschnittspreis (${stats.count} der letzten max. 50 Verkäufe):</strong>
        ${
          stats.count > 0
            ? `Ø <strong>${eur(stats.mean)}</strong> · Median ${eur(stats.median)} · Spanne ${eur(stats.min)} – ${eur(stats.max)}`
            : `<span class="muted">Noch keine Verkauft-Daten für dieses Teil gespeichert.</span>`
        }
        ${
          stats.count > 0
            ? `<div class="btn-group" style="margin-top:8px;">
                ${
                  targetType === "inventory"
                    ? `<button class="btn btn-small btn-primary" id="btn-apply-sold-inv">Durchschnittspreis (${eur(stats.mean)}) fix übernehmen</button>`
                    : `<button class="btn btn-small btn-primary" id="btn-apply-sold-wish">Zielpreis auf Ø -5% (${eur(Math.round(stats.mean * 0.95))}) setzen</button>`
                }
              </div>`
            : ""
        }
      </div>

      <div class="form-grid">
        <label class="full-width">
          <span>Suchbegriff auf eBay.de</span>
          <input type="text" id="ebay-sold-query" value="${esc(item.name)}" />
        </label>
        <label>
          <span>Min-Preis (€, filtert Zubehör/OVP)</span>
          <input type="number" id="ebay-sold-min" value="${defaultMin}" />
        </label>
        <label>
          <span>Ausschluss-Keywords</span>
          <input type="text" id="ebay-sold-excludes" value="defekt, bastler, leerkarton, nur karton, nur ovp, ersatzteil" />
        </label>
      </div>

      <div class="btn-group">
        <a class="btn btn-primary" id="link-ebay-open" href="${esc(item.ebay_sold_url || "")}" target="_blank" rel="noopener">1. eBay.de Verkauft öffnen ↗</a>
      </div>

      <div>
        <span style="display:block;font-size:13.5px;color:var(--text-muted);margin-bottom:8px;">
          2. Auf der geöffneten eBay-Seite <code>Cmd+A</code> → <code>Cmd+C</code> drücken und hier einfügen:
        </span>
        <div class="quick-paste-row">
          <textarea id="ebay-sold-paste" rows="3" placeholder="Kopierten Text der eBay-Verkauft-Ergebnisseite hier einfügen..."></textarea>
          <button class="btn btn-secondary" id="btn-ebay-import">Importieren</button>
        </div>
      </div>

      <div>
        <h4 style="margin:0 0 10px;font-size:15px;">Erfasste Verkäufe (Haken entfernen schließt Ausreißer aus)</h4>
        <div class="action-list" style="max-height:240px;overflow-y:auto;">
          ${
            comps.length
              ? comps
                  .map(
                    (c) => `
                  <div class="action-item" style="padding:10px 12px;${c.included ? "" : "opacity:0.5;"}">
                    <div class="action-item-top">
                      <label style="display:flex;align-items:center;gap:8px;cursor:pointer;font-size:14px;">
                        <input type="checkbox" ${c.included ? "checked" : ""} onchange="toggleSoldComp(${c.id}, this.checked, '${targetType}', ${targetId})" />
                        <strong>${eur(c.sold_price)}</strong>
                        <span>${esc(c.title)}</span>
                      </label>
                      <button class="btn btn-small btn-danger" onclick="deleteSoldComp(${c.id}, '${targetType}', ${targetId})">✕</button>
                    </div>
                    <div class="muted" style="font-size:13px;padding-left:26px;">
                      ${c.shipping > 0 ? `+ ${eur(c.shipping)} Versand · ` : ""}${esc(c.sold_date || "kürzlich")}
                    </div>
                  </div>`
                  )
                  .join("")
              : `<p class="muted">Noch keine Einträge vorhanden.</p>`
          }
        </div>
      </div>
    </div>
  `
  );

  const queryInput = document.getElementById("ebay-sold-query");
  const minInput = document.getElementById("ebay-sold-min");
  const openLink = document.getElementById("link-ebay-open");
  const updateOpenUrl = () => {
    const u = new URL("https://www.ebay.de/sch/i.html");
    u.searchParams.set("_nkw", queryInput.value.trim());
    u.searchParams.set("LH_ItemCondition", "3000");
    u.searchParams.set("LH_Sold", "1");
    u.searchParams.set("LH_Complete", "1");
    u.searchParams.set("_sop", "13");
    u.searchParams.set("_ipg", "60");
    if (minInput.value) u.searchParams.set("_udlo", minInput.value);
    openLink.href = u.toString();
  };
  updateOpenUrl();
  queryInput.oninput = updateOpenUrl;
  minInput.oninput = updateOpenUrl;

  document.getElementById("btn-ebay-import").onclick = async () => {
    const raw = document.getElementById("ebay-sold-paste").value.trim();
    if (!raw) return toast("Bitte zuerst kopierten eBay-Text einfügen.");
    const res = await api("/api/ebay-sold/import", {
      method: "POST",
      body: JSON.stringify({
        text: raw,
        query: queryInput.value.trim(),
        target_type: targetType,
        target_id: targetId,
        min_price: minInput.value ? Number(minInput.value) : null,
        exclude_keywords: document.getElementById("ebay-sold-excludes").value,
        replace_existing: true,
      }),
    });
    toast(`${res.count} verkaufte Preise importiert!`);
    await loadDashboard();
    openEbaySoldModal(targetType, targetId);
  };

  const applyInv = document.getElementById("btn-apply-sold-inv");
  if (applyInv) {
    applyInv.onclick = async () => {
      await api(`/api/inventory/${targetId}`, {
        method: "PUT",
        body: JSON.stringify({ estimated_private_price: Math.round(stats.mean) }),
      });
      toast(`Durchschnitts-Verkaufspreis auf ${eur(Math.round(stats.mean))} gesetzt.`);
      await loadDashboard();
      openEbaySoldModal(targetType, targetId);
    };
  }

  const applyWish = document.getElementById("btn-apply-sold-wish");
  if (applyWish) {
    applyWish.onclick = async () => {
      const nextTarget = Math.round(stats.mean * 0.95);
      await api(`/api/wishlist/${targetId}`, {
        method: "PUT",
        body: JSON.stringify({ target_price: nextTarget }),
      });
      toast(`Zielpreis auf ${eur(nextTarget)} aktualisiert.`);
      await loadDashboard();
      openEbaySoldModal(targetType, targetId);
    };
  }
}

async function toggleSoldComp(compId, included, targetType, targetId) {
  await api(`/api/sold-comps/${compId}`, {
    method: "PATCH",
    body: JSON.stringify({ included }),
  });
  await loadDashboard();
  openEbaySoldModal(targetType, targetId);
}

async function deleteSoldComp(compId, targetType, targetId) {
  await api(`/api/sold-comps/${compId}`, { method: "DELETE" });
  await loadDashboard();
  openEbaySoldModal(targetType, targetId);
}

/* ---------------- Actions ---------------- */

async function quickInventoryStatus(id, status) {
  await api(`/api/inventory/${id}`, { method: "PUT", body: JSON.stringify({ status }) });
  toast(`Status auf "${status}" geändert.`);
  await loadDashboard();
}

async function setListingStatus(id, status) {
  await api(`/api/listings/${id}`, { method: "PUT", body: JSON.stringify({ status }) });
  toast(`Angebot als "${status}" markiert.`);
  await loadDashboard();
}

async function deleteResource(resource, id) {
  await api(`/api/${resource}/${id}`, { method: "DELETE" });
  toast("Eintrag gelöscht.");
  await loadDashboard();
}

/* ---------------- Event Listeners ---------------- */

function initEvents() {
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.onclick = () => switchTab(btn.dataset.tab);
  });

  document.getElementById("modal-close").onclick = closeModal;
  document.getElementById("modal-backdrop").onclick = (e) => {
    if (e.target.id === "modal-backdrop") closeModal();
  };

  document.getElementById("btn-alerts").onclick = openAlertsModal;
  document.getElementById("btn-add-inventory-2").onclick = () => openInventoryModal();
  document.getElementById("btn-add-wishlist-2").onclick = () => openWishlistModal();
  document.getElementById("btn-add-watch").onclick = () => openWatchModal();
  document.getElementById("btn-add-listing").onclick = () => openListingModal();
  document.getElementById("btn-add-listing-2").onclick = () => openListingModal();

  const dashScenarioSelect = document.getElementById("dashboard-scenario-select");
  if (dashScenarioSelect) {
    dashScenarioSelect.onchange = (e) => {
      state.selectedScenarioId = e.target.value;
      localStorage.setItem(ACTIVE_SCENARIO_KEY, state.selectedScenarioId);
      if (state.dashboard) renderDashboardScenario(state.dashboard);
    };
  }

  const saveScenarioBtn = document.getElementById("btn-save-scenario");
  if (saveScenarioBtn) {
    saveScenarioBtn.onclick = () => {
      const nameInput = document.getElementById("scenario-save-name");
      const name = (nameInput?.value || "").trim() || `Szenario ${loadSavedScenarios().length + 1}`;
      const newScenario = {
        ...state.draftScenario,
        id: `custom_${Date.now()}`,
        name,
        wishIds: Array.isArray(state.draftScenario.wishIds) ? [...state.draftScenario.wishIds] : "all",
        saleIds: Array.isArray(state.draftScenario.saleIds) ? [...state.draftScenario.saleIds] : [],
        itemFinancingModes: { ...(state.draftScenario.itemFinancingModes || {}) },
      };
      const saved = loadSavedScenarios();
      saved.push(newScenario);
      localStorage.setItem(SCENARIOS_KEY, JSON.stringify(saved));
      state.selectedScenarioId = newScenario.id;
      localStorage.setItem(ACTIVE_SCENARIO_KEY, newScenario.id);
      if (nameInput) nameInput.value = "";
      if (state.dashboard) renderDashboardScenario(state.dashboard);
      toast(`Szenario „${name}“ gespeichert und in der Übersicht gewählt.`);
    };
  }

  // Quick paste (Cmd+A -> Cmd+V smart single & bulk import)
  const runQuickImport = async (rawText) => {
    const raw = String(rawText || "").trim();
    if (!raw) return toast("Bitte zuerst Text oder Suchergebnisse einfügen.");
    const res = await api("/api/parse-listings-smart", {
      method: "POST",
      body: JSON.stringify({ text: raw }),
    });
    if (res.mode === "bulk" && Array.isArray(res.items) && res.items.length) {
      openBulkImportModal(res.items);
      return;
    }
    const parsed = res.single || {};
    if (!parsed.wishlist_item_id && state.dashboard.wishlist.length === 1) {
      parsed.wishlist_item_id = state.dashboard.wishlist[0].id;
    }
    openListingModal(null, parsed);
  };

  document.getElementById("btn-quick-parse").onclick = async () => {
    await runQuickImport(document.getElementById("quick-paste-input").value);
  };

  document.getElementById("quick-paste-input").onpaste = (e) => {
    const pasted = e.clipboardData ? e.clipboardData.getData("text") : "";
    if (pasted && (pasted.includes("\n") || pasted.length >= 60)) {
      setTimeout(() => runQuickImport(document.getElementById("quick-paste-input").value), 40);
    }
  };

  // Monitor filters & actions
  document.getElementById("price-chart-wish-select").onchange = (e) => {
    state.selectedChartWishId = Number(e.target.value);
    renderPriceHistorySelector(state.dashboard.wishlist, state.dashboard.price_history);
  };
  document.getElementById("listings-filter-status").onchange = () => {
    renderListings(state.dashboard.listings);
  };

  // Settings form
  document.getElementById("settings-form").onsubmit = async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const payload = {};
    for (const [k, v] of fd.entries()) {
      payload[k] = Number(v);
    }
    await api("/api/settings", { method: "POST", body: JSON.stringify(payload) });
    state.sim.monthly_savings = payload.monthly_savings;
    toast("Budget & Regeln gespeichert!");
    await loadDashboard();
  };

  // Data management
  const clearAll = async () => {
    await api("/api/demo/clear", { method: "POST", body: "{}" });
    state.sim.monthly_savings = null;
    toast("Alle Daten geleert — du kannst jetzt dein eigenes Setup aufbauen.");
    await loadDashboard();
  };
  document.getElementById("btn-clear-all").onclick = clearAll;
  document.getElementById("btn-export-json").onclick = async () => {
    const data = await api("/api/export");
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `gearradar-backup-${new Date().toISOString().slice(0, 10)}.json`;
    a.click();
    URL.revokeObjectURL(a.href);
  };
  document.getElementById("btn-import-json").onclick = () => {
    document.getElementById("import-json-file").click();
  };
  document.getElementById("import-json-file").onchange = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const data = JSON.parse(await file.text());
      await importJsonPayload(data, "Backup erfolgreich importiert!");
    } catch (err) {
      toast(`Import fehlgeschlagen: ${err.message}`);
    } finally {
      e.target.value = "";
    }
  };
  document.getElementById("btn-push-github").onclick = async () => {
    const btn = document.getElementById("btn-push-github");
    if (btn) btn.disabled = true;
    try {
      const exported = await api("/api/export");
      const ok = await pushBackupToGitHub(exported, "Update GearRadar save state via web app", true);
      if (ok) {
        toast("Auf GitHub gespeichert — Preise werden in ~30 s automatisch aktualisiert.");
        pollPriceCacheRefresh();
      }
    } catch (err) {
      toast(`GitHub-Upload fehlgeschlagen: ${err.message}`);
    } finally {
      if (btn) btn.disabled = false;
    }
  };
}

function decodeBackupHash(token) {
  const normalized = token.replace(/-/g, "+").replace(/_/g, "/");
  const pad = normalized.length % 4 === 0 ? "" : "=".repeat(4 - (normalized.length % 4));
  const binary = atob(normalized + pad);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) {
    bytes[i] = binary.charCodeAt(i);
  }
  const parsed = JSON.parse(new TextDecoder().decode(bytes));
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
    throw new Error("Ungültiges Backup-Objekt im Link");
  }
  return parsed;
}

const GITHUB_TOKEN_KEY = "gearradar_github_token_v1";
const GITHUB_REPO = "tmoe555v2/gear-radar";
const GITHUB_SAVE_PATH = "static/default-save.json";

function encodeUtf8Base64(text) {
  const bytes = new TextEncoder().encode(text);
  let binary = "";
  const chunkSize = 0x8000;
  for (let i = 0; i < bytes.length; i += chunkSize) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunkSize));
  }
  return btoa(binary);
}

async function pushBackupToGitHub(data, commitMessage = "Sync GearRadar backup", interactive = false) {
  const token = (localStorage.getItem(GITHUB_TOKEN_KEY) || "").trim();
  if (!token) {
    if (interactive) {
      toast("GitHub-Sync noch nicht aktiviert — bitte einmalig Aktivierungslink öffnen.");
    }
    return false;
  }
  const apiUrl = `https://api.github.com/repos/${GITHUB_REPO}/contents/${GITHUB_SAVE_PATH}`;
  const headers = {
    Authorization: `Bearer ${token}`,
    Accept: "application/vnd.github+json",
    "Content-Type": "application/json",
  };
  const encodedContent = encodeUtf8Base64(JSON.stringify(data, null, 2) + "\n");

  const attemptPut = async () => {
    let sha = null;
    const getRes = await fetch(`${apiUrl}?ref=main&_t=${Date.now()}`, {
      headers,
      cache: "no-store",
    });
    if (getRes.ok) {
      const meta = await getRes.json();
      sha = meta.sha || null;
    } else if (getRes.status !== 404) {
      const errBody = await getRes.json().catch(() => ({}));
      throw new Error(errBody.message || `GitHub HTTP ${getRes.status}`);
    }
    const putBody = {
      message: commitMessage,
      content: encodedContent,
      branch: "main",
    };
    if (sha) putBody.sha = sha;
    return fetch(apiUrl, {
      method: "PUT",
      headers,
      cache: "no-store",
      body: JSON.stringify(putBody),
    });
  };

  let putRes = await attemptPut();
  if (putRes.status === 409) {
    putRes = await attemptPut();
  }
  if (!putRes.ok) {
    const errBody = await putRes.json().catch(() => ({}));
    throw new Error(errBody.message || `GitHub HTTP ${putRes.status}`);
  }
  window.GearRadarDefaultSave = data;
  await api("/api/import", { method: "POST", body: JSON.stringify(data) });
  return true;
}

let activeCachePollTimer = null;
function pollPriceCacheRefresh() {
  if (activeCachePollTimer) clearInterval(activeCachePollTimer);
  const prevSellAt = window.GearRadarTradeinCache?.updated_at || "";
  const prevBuyAt = window.GearRadarBuyCache?.updated_at || "";
  let attempts = 0;
  activeCachePollTimer = setInterval(async () => {
    attempts += 1;
    if (attempts > 15) {
      clearInterval(activeCachePollTimer);
      activeCachePollTimer = null;
      return;
    }
    try {
      await loadStaticCaches();
      const nextSellAt = window.GearRadarTradeinCache?.updated_at || "";
      const nextBuyAt = window.GearRadarBuyCache?.updated_at || "";
      if ((nextSellAt && nextSellAt !== prevSellAt) || (nextBuyAt && nextBuyAt !== prevBuyAt)) {
        clearInterval(activeCachePollTimer);
        activeCachePollTimer = null;
        await loadDashboard();
        toast("Online-Preise von GitHub aktualisiert!");
      }
    } catch (_) {}
  }, 6000);
}

async function importJsonPayload(data, successMessage = "Backup erfolgreich importiert!") {
  if (!data || typeof data !== "object" || Array.isArray(data)) {
    throw new Error("Backup muss ein JSON-Objekt sein.");
  }
  await api("/api/import", { method: "POST", body: JSON.stringify(data) });
  state.sim.monthly_savings = null;
  await loadDashboard();
  try {
    const exported = await api("/api/export");
    const pushed = await pushBackupToGitHub(exported, "Sync GearRadar backup on JSON import", false);
    if (pushed) {
      toast("Importiert & auf GitHub geladen — Preise aktualisieren sich gleich automatisch.");
      pollPriceCacheRefresh();
    } else {
      toast(`${successMessage} (GitHub-Sync noch nicht in diesem Browser aktiviert.)`);
    }
  } catch (err) {
    toast(`${successMessage} (GitHub-Upload fehlgeschlagen: ${err.message})`);
  }
}

async function tryImportFromHash() {
  const rawHash = window.location.hash ? window.location.hash.slice(1) : "";
  if (!rawHash) return false;
  const params = new URLSearchParams(rawHash);
  const ghToken = (params.get("gh") || "").trim();
  const token = params.get("import");
  let handled = false;
  if (ghToken) {
    localStorage.setItem(GITHUB_TOKEN_KEY, ghToken);
    toast("GitHub-Sync für diesen Browser aktiviert!");
    handled = true;
  }
  if (token) {
    try {
      const data = decodeBackupHash(token);
      await api("/api/import", { method: "POST", body: JSON.stringify(data) });
      state.sim.monthly_savings = null;
      toast("Backup aus Link erfolgreich importiert!");
      handled = true;
    } catch (err) {
      toast(`Link-Import fehlgeschlagen: ${err.message}`);
    }
  }
  if (handled) {
    if (window.history && window.history.replaceState) {
      window.history.replaceState(null, "", window.location.pathname + window.location.search);
    } else {
      window.location.hash = "";
    }
  }
  return handled;
}

async function loadStaticCaches() {
  try {
    const [sellRes, buyRes, saveRes] = await Promise.all([
      fetch("./tradein-prices.json", { cache: "no-store" }),
      fetch("./buy-prices.json", { cache: "no-store" }),
      fetch("./default-save.json", { cache: "no-store" }),
    ]);
    if (sellRes.ok) {
      const data = await sellRes.json();
      if (data && typeof data === "object") window.GearRadarTradeinCache = data;
    }
    if (buyRes.ok) {
      const data = await buyRes.json();
      if (data && typeof data === "object") window.GearRadarBuyCache = data;
    }
    if (saveRes.ok) {
      const data = await saveRes.json();
      if (data && typeof data === "object") window.GearRadarDefaultSave = data;
    }
  } catch (_) {}
}

initEvents();
tryImportFromHash()
  .then(() => loadStaticCaches())
  .then(() => loadDashboard())
  .catch((err) => toast(`Fehler beim Laden: ${err.message}`));
