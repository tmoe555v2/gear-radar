/**
 * GearRadar Client-Side Engine & localStorage Backend
 * Enables 100% static hosting on GitHub Pages without a Python backend.
 */
(function (global) {
  "use strict";

  const STORAGE_KEY = "gearradar_state_v1";

  const GERMAN_MONTHS = [
    "",
    "Januar",
    "Februar",
    "März",
    "April",
    "Mai",
    "Juni",
    "Juli",
    "August",
    "September",
    "Oktober",
    "November",
    "Dezember",
  ];

  const SEASONAL_PROFILES = {
    1: {
      buy_rating: "Sehr gut",
      sell_rating: "Schwach",
      buy_note: "Nach Weihnachten und Neujahr drücken viele Verkäufer Preise wegen Rechnungen & Upgrades.",
      sell_note: "Geringere Nachfrage nach den Feiertagen — besser nur bei akutem Geldbedarf verkaufen.",
    },
    2: {
      buy_rating: "Sehr gut",
      sell_rating: "Mittel",
      buy_note: "Ruhiger Gebrauchtmarkt mit viel Verhandlungsspielraum vor der Frühjahrssaison.",
      sell_note: "Nachfrage zieht Ende Februar langsam wieder an.",
    },
    3: {
      buy_rating: "Gut",
      sell_rating: "Gut",
      buy_note: "Ausgewogener Markt; vor Ostern tauchen viele Systemwechsel-Angebote auf.",
      sell_note: "Frühjahrs- und Osterkäufe starten — gute Preise für Reise- & Allround-Optiken.",
    },
    4: {
      buy_rating: "Mittel",
      sell_rating: "Sehr gut",
      buy_note: "Steigende Nachfrage vor Urlaubs- und Hochzeitssaison lässt Preise leicht anziehen.",
      sell_note: "Top-Verkaufszeit für lichtstarke Objektive, Kameras und Reise-Zooms.",
    },
    5: {
      buy_rating: "Schwach",
      sell_rating: "Sehr gut",
      buy_note: "Hohe Käuferkonkurrenz auf Kleinanzeigen & DSLR-Forum.",
      sell_note: "Hochsaison für Verkäufe — maximale Privatpreise erzielbar.",
    },
    6: {
      buy_rating: "Mittel",
      sell_rating: "Sehr gut",
      buy_note: "Vor dem Sommerurlaub sind Preise oft fest; auf Einzel-Schnäppchen achten.",
      sell_note: "Starkes Verkaufsfenster vor den Sommerferien.",
    },
    7: {
      buy_rating: "Gut",
      sell_rating: "Gut",
      buy_note: "Sommerloch senkt Gebrauchtpreise spürbar — gute Zeit für Geduldige.",
      sell_note: "Solide, aber Verhandlungen dauern im Hochsommer oft länger.",
    },
    8: {
      buy_rating: "Gut",
      sell_rating: "Mittel",
      buy_note: "Viele Rückläufer nach dem Urlaub und Vorfreude auf Herbst-Ankündigungen.",
      sell_note: "Mäßige Nachfrage während der Hauptferienzeit.",
    },
    9: {
      buy_rating: "Gut",
      sell_rating: "Gut",
      buy_note: "Herbst-Neuvorstellungen sorgen oft für Upgrade-Verkäufe der Vorgängermodelle.",
      sell_note: "Gute Nachfrage für Studio-, Porträt- und Herbst-Gear.",
    },
    10: {
      buy_rating: "Gut",
      sell_rating: "Gut",
      buy_note: "Vor Black Friday fallen bereits viele Gebrauchtpreise älterer Generationen.",
      sell_note: "Noch gute Preise vor den großen November-Rabattaktionen.",
    },
    11: {
      buy_rating: "Sehr gut",
      sell_rating: "Mittel",
      buy_note: "Black Friday & Hersteller-Cashback drücken Gebrauchtpreise stark — top Kaufzeit!",
      sell_note: "Konkurrenz durch Neupreis-Deals; nur gut bepreiste Artikel gehen schnell weg.",
    },
    12: {
      buy_rating: "Gut",
      sell_rating: "Gut",
      buy_note: "Winter-Cashback hält Neu-/Händlerpreise niedrig; zwischen den Jahren folgen oft Notverkäufe.",
      sell_note: "Bis Mitte Dezember hohe Geschenk-Nachfrage (v. a. Einsteiger-/Kompakt-Gear), danach flacht es ab.",
    },
  };

  const DEFAULT_SETTINGS = {
    current_budget: 0,
    monthly_savings: 100,
    safety_buffer: 0,
    warranty_risk_premium_pct: 10,
    monitor_interval_min: 30,
    is_demo: false,
  };

  const CONDITION_PORTAL_RATES = {
    "Wie neu": { MPB: 0.81, Calumet: 0.79, Rebuy: 0.74 },
    "Sehr gut": { MPB: 0.76, Calumet: 0.74, Rebuy: 0.69 },
    Gut: { MPB: 0.67, Calumet: 0.65, Rebuy: 0.6 },
    "Stark gebraucht": { MPB: 0.53, Calumet: 0.5, Rebuy: 0.45 },
  };

  const DEFAULT_SOLD_EXCLUDES =
    "defekt, bastler, leerkarton, nur karton, nur ovp, ovp leer, ersatzteil, anleitung, dummy, kaputt";

  const isoNow = (daysOffset = 0, hoursOffset = 0) => {
    const d = new Date(Date.now() - daysOffset * 86400000 - hoursOffset * 3600000);
    return d.toISOString().slice(0, 19);
  };

  const INTEGRATED_SAVE_STATE = {
    exported_at: "2026-12-13T20:00:18",
    settings: {
      current_budget: 0,
      monthly_savings: 100,
      safety_buffer: 0,
      warranty_risk_premium_pct: 10,
      monitor_interval_min: 30,
      is_demo: false,
    },
    inventory: [
      {
        id: 6,
        name: "Fuji Xt3",
        brand: "",
        category: "Kamera",
        condition: "Sehr gut",
        purchase_price: 0,
        estimated_private_price: 600,
        estimated_tradein_price: 0,
        sold_price: null,
        selling_channel: "Unentschieden",
        status: "geplant",
        usage_frequency: "selten",
        is_legacy_model: 0,
        expected_days_to_sell: 30,
        listed_at: null,
        sold_at: null,
        notes: "",
        created_at: "2026-12-13T13:33:41",
      },
      {
        id: 7,
        name: "SIGMA 18–50mm F2.8 DC DN (FUJIFILM X MOUNT)",
        brand: "",
        category: "Kamera",
        condition: "Wie neu",
        purchase_price: 0,
        estimated_private_price: 400,
        estimated_tradein_price: 0,
        sold_price: null,
        selling_channel: "Unentschieden",
        status: "geplant",
        usage_frequency: "nie",
        is_legacy_model: 0,
        expected_days_to_sell: 21,
        listed_at: null,
        sold_at: null,
        notes: "",
        created_at: "2026-12-13T13:38:55",
      },
      {
        id: 8,
        name: "FUJINON  XF23mmF2 R WR",
        brand: "",
        category: "Objektiv",
        condition: "Wie neu",
        purchase_price: 0,
        estimated_private_price: 250,
        estimated_tradein_price: 0,
        sold_price: null,
        selling_channel: "Unentschieden",
        status: "geplant",
        usage_frequency: "nie",
        is_legacy_model: 0,
        expected_days_to_sell: 21,
        listed_at: null,
        sold_at: null,
        notes: "",
        created_at: "2026-12-13T14:20:26",
      },
    ],
    wishlist: [
      {
        id: 5,
        name: "Sony Alpha 7 S3",
        brand: "",
        category: "Kamera",
        priority: 1,
        target_price: 2000,
        market_avg_price: 0,
        new_price: 0,
        preferred_condition: "Sehr gut",
        max_shutter_count: null,
        linked_inventory_ids: [],
        status: "aktiv",
        purchased_price: null,
        purchased_at: null,
        notes: "",
        created_at: "2026-12-13T13:28:29",
      },
      {
        id: 6,
        name: "Sigma 24-70mm F2.8 DG DN Art",
        brand: "",
        category: "Kamera",
        priority: 1,
        target_price: 700,
        market_avg_price: 0,
        new_price: 0,
        preferred_condition: "Sehr gut",
        max_shutter_count: null,
        linked_inventory_ids: [],
        status: "aktiv",
        purchased_price: null,
        purchased_at: null,
        notes: "",
        created_at: "2026-12-13T14:22:01",
      },
    ],
    watches: [
      {
        id: 5,
        wishlist_item_id: 5,
        query: "Sony Alpha 7 S3",
        platform: "Alle",
        feed_url: "",
        max_price: 2100,
        min_price: 1000,
        exclude_keywords: "defekt, bastler, ovp, karton, ersatzteil",
        active: 1,
        last_checked_at: "2026-12-13T14:18:52",
        last_status: "manual",
        last_message: "Keine automatische Feed-URL hinterlegt — nutze 1-Klick-Suchlinks oder Quick-Import.",
        created_at: "2026-12-13T13:28:29",
      },
      {
        id: 6,
        wishlist_item_id: 6,
        query: "Sigma 24-70mm F2.8 DG DN Art",
        platform: "Alle",
        feed_url: "",
        max_price: 735,
        min_price: 350,
        exclude_keywords: "defekt, bastler, ovp, karton, ersatzteil",
        active: 1,
        last_checked_at: null,
        last_status: "neu",
        last_message: "Automatisch aus Wunschliste erstellt",
        created_at: "2026-12-13T14:22:01",
      },
    ],
    listings: [],
    sold_comps: [],
    price_history: [],
    alerts: [],
  };

  function buildStoreFromPayload(payload, markSynced = false) {
    const src = payload && typeof payload === "object" ? payload : {};
    const allIds = [];
    for (const arr of [src.inventory, src.wishlist, src.watches, src.listings, src.sold_comps, src.price_history, src.alerts]) {
      if (Array.isArray(arr)) {
        for (const item of arr) {
          if (item && Number.isFinite(Number(item.id))) allIds.push(Number(item.id));
        }
      }
    }
    const maxId = allIds.length ? Math.max(...allIds) : 100;
    return {
      nextId: Math.max(1000, maxId + 1),
      exported_at: src.exported_at || "",
      local_modified_at: markSynced ? "" : isoNow(),
      settings: { ...DEFAULT_SETTINGS, ...(src.settings || {}), is_demo: false },
      inventory: JSON.parse(JSON.stringify(Array.isArray(src.inventory) ? src.inventory : [])),
      wishlist: (Array.isArray(src.wishlist) ? src.wishlist : []).map((w) => ({
        ...w,
        linked_inventory_ids:
          typeof w.linked_inventory_ids === "string"
            ? JSON.parse(w.linked_inventory_ids || "[]")
            : Array.isArray(w.linked_inventory_ids)
              ? [...w.linked_inventory_ids]
              : [],
      })),
      watches: JSON.parse(JSON.stringify(Array.isArray(src.watches) ? src.watches : [])),
      listings: JSON.parse(JSON.stringify(Array.isArray(src.listings) ? src.listings : [])),
      sold_comps: JSON.parse(JSON.stringify(Array.isArray(src.sold_comps) ? src.sold_comps : [])),
      price_history: JSON.parse(JSON.stringify(Array.isArray(src.price_history) ? src.price_history : [])),
      alerts: JSON.parse(JSON.stringify(Array.isArray(src.alerts) ? src.alerts : [])),
    };
  }

  function createDemoStore() {
    const src = global.GearRadarDefaultSave && typeof global.GearRadarDefaultSave === "object"
      ? global.GearRadarDefaultSave
      : INTEGRATED_SAVE_STATE;
    return buildStoreFromPayload(src, true);
  }

  function loadStore() {
    const remoteSave = global.GearRadarDefaultSave && typeof global.GearRadarDefaultSave === "object"
      ? global.GearRadarDefaultSave
      : null;
    try {
      const raw = global.localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed && typeof parsed === "object") {
          // Upgrade untouched legacy demo state automatically to the integrated savegame.
          if (parsed.settings && parsed.settings.is_demo === true) {
            const migrated = createDemoStore();
            saveStore(migrated, false);
            return migrated;
          }
          // Sync newer GitHub default-save.json automatically if there are no unsynced local edits.
          if (
            remoteSave &&
            remoteSave.exported_at &&
            !parsed.local_modified_at &&
            String(remoteSave.exported_at) > String(parsed.exported_at || "")
          ) {
            const synced = buildStoreFromPayload(remoteSave, true);
            saveStore(synced, false);
            return synced;
          }
          return parsed;
        }
      }
    } catch (_) {}
    const saveState = createDemoStore();
    saveStore(saveState, false);
    return saveState;
  }

  function saveStore(store, isMutation = true) {
    if (isMutation && store && typeof store === "object") {
      store.local_modified_at = isoNow();
    }
    global.localStorage.setItem(STORAGE_KEY, JSON.stringify(store));
  }

  const num = (v, d = 0) => {
    const n = Number(v);
    return Number.isFinite(n) ? n : d;
  };

  const mean = (arr) => (arr.length ? arr.reduce((a, b) => a + b, 0) / arr.length : 0);

  const median = (arr) => {
    if (!arr.length) return 0;
    const s = [...arr].sort((a, b) => a - b);
    const mid = Math.floor(s.length / 2);
    return s.length % 2 !== 0 ? s[mid] : (s[mid - 1] + s[mid]) / 2;
  };

  function buildPlatformLinks(query, minPrice, maxPrice) {
    const q = String(query || "").trim();
    const qEnc = encodeURIComponent(q).replace(/%20/g, "+");
    const qSlug = encodeURIComponent(q.toLowerCase().replace(/\s+/g, "-"));
    const minP = minPrice ? Math.round(minPrice) : "";
    const maxP = maxPrice ? Math.round(maxPrice) : "";

    const kaPrice = minP || maxP ? `preis:${minP}:${maxP}/` : "";
    const kaUrl = `https://www.kleinanzeigen.de/s-foto/${kaPrice}${qSlug}/k0c245`;

    const ep = new URLSearchParams({ _nkw: q, LH_ItemCondition: "3000", _sop: "10" });
    if (minP) ep.set("_udlo", String(minP));
    if (maxP) ep.set("_udhi", String(maxP));

    const es = new URLSearchParams({ _nkw: q, LH_ItemCondition: "3000", LH_Sold: "1", LH_Complete: "1" });
    return [
      { platform: "Kleinanzeigen", label: "Kleinanzeigen (Foto)", url: kaUrl },
      { platform: "MPB", label: "MPB DE (12 Mon. Garantie)", url: `https://www.mpb.com/de-de/suchen?q=${qEnc}` },
      { platform: "eBay.de", label: "eBay.de Gebraucht (Neu)", url: `https://www.ebay.de/sch/i.html?${ep.toString()}` },
      { platform: "eBay Verkauft", label: "eBay Verkauft (Marktwert)", url: `https://www.ebay.de/sch/i.html?${es.toString()}` },
      { platform: "Calumet", label: "Calumet Gebraucht", url: `https://www.calumetphoto.de/search?q=${qEnc}` },
      { platform: "DSLR-Forum", label: "DSLR-Forum Biete", url: `https://www.google.com/search?q=${encodeURIComponent("site:dslr-forum.de " + q)}` },
    ];
  }

  function buildTradeinLinks(query) {
    const qEnc = encodeURIComponent(String(query || "").trim()).replace(/%20/g, "+");
    return [
      { portal: "MPB", label: "MPB Ankauf ↗", url: `https://www.mpb.com/de-de/suchen?q=${qEnc}` },
      { portal: "Calumet", label: "Calumet Ankauf ↗", url: "https://www.calumetphoto.de/ankauf" },
      { portal: "Rebuy", label: "Rebuy Ankauf ↗", url: `https://www.rebuy.de/verkaufen/suche?q=${qEnc}` },
    ];
  }

  function buildEbaySoldUrl(query, minPrice, maxPrice) {
    const p = new URLSearchParams({
      _nkw: String(query || "").trim(),
      LH_ItemCondition: "3000",
      LH_Sold: "1",
      LH_Complete: "1",
      _sop: "13",
      _ipg: "60",
    });
    if (minPrice) p.set("_udlo", String(Math.round(minPrice)));
    if (maxPrice) p.set("_udhi", String(Math.round(maxPrice)));
    return `https://www.ebay.de/sch/i.html?${p.toString()}`;
  }

  function parseGermanNumber(raw) {
    let cleaned = String(raw || "").trim().replace(/\s+/g, "").replace(/,-|\.-/g, "");
    if (cleaned.includes(".") && cleaned.includes(",")) {
      cleaned = cleaned.replace(/\./g, "").replace(",", ".");
    } else if (cleaned.includes(".")) {
      const parts = cleaned.split(".");
      if (parts[parts.length - 1].length === 3 && parts[0].length >= 1) {
        cleaned = parts.join("");
      }
    } else if (cleaned.includes(",")) {
      cleaned = cleaned.replace(",", ".");
    }
    const v = parseFloat(cleaned);
    return Number.isFinite(v) ? v : null;
  }

  function extractPriceFromText(text) {
    const pats = [
      /(?:VB\s*)?(\d{1,3}(?:\.\d{3})*(?:,\d{1,2}|,-)?|\d+(?:,\d{1,2}|,-)?)\s*(?:€|EUR|Euro)/i,
      /(?:€|EUR)\s*(\d{1,3}(?:\.\d{3})*(?:,\d{1,2}|,-)?|\d+(?:,\d{1,2}|,-)?)/i,
    ];
    for (const pat of pats) {
      const m = text.match(pat);
      if (m) {
        const val = parseGermanNumber(m[1]);
        if (val !== null && val > 0) return Math.round(val * 100) / 100;
      }
    }
    return null;
  }

  function extractShutterCount(text) {
    const m = text.match(
      /(\d{1,3}(?:[.,]\d{3})*|\d+)\s*(k)?\s*(?:Auslösungen|Ausloesungen|Klicks|Clicks|Shutter(?:\s*Count)?|Bilder)/i
    );
    if (!m) return null;
    const rawNum = m[1].replace(/[.,]/g, "");
    let val = parseInt(rawNum, 10);
    if (!Number.isFinite(val)) return null;
    if (m[2] && m[2].toLowerCase() === "k") val *= 1000;
    return val;
  }

  const PAGE_BOILERPLATE_PREFIXES = [
    "zum hauptinhalt",
    "stöbern in kategorien",
    "suchbegriff eingeben",
    "alle kategorien",
    "finden",
    "erweitert",
    "hallo",
    "einloggen",
    "neu anmelden",
    "tägliche deals",
    "hilfe",
    "beobachtungsliste",
    "mein ebay",
    "warenkorb",
    "zurück zur startseite",
    "alle filter",
    "artikelzustand",
    "artikelstandort",
    "lieferoptionen",
    "sortieren",
    "beste ergebnisse",
    "neueste zuerst",
    "ergebnisse für",
    "kleinanzeigen",
    "anzeige aufgeben",
    "meins",
    "nachrichten",
    "merkliste",
    "direkt kaufen",
    "versand möglich",
    "nur abholung",
    "shop on ebay",
    "verwandte suchanfragen",
    "gesponsert",
    "anzeige",
    "mehr anzeigen",
    "wird in neuem fenster",
    "sofort-kaufen",
    "preisvorschlag",
    "oder preisvorschlag",
    "gebote",
    "kostenloser versand",
    "kostenlose rücksendung",
    "gewerblich",
    "privat",
    "aus deutschland",
    "aus europa",
    "lieferung bis",
    "neues angebot",
    "in den warenkorb",
    "auf die beobachtungsliste",
    "beschreibung",
    "artikelmerkmale",
    "angaben zum verkäufer",
    "impressum",
    "datenschutz",
    "cookie",
    "teilen",
    "merken",
    "melden",
    "folge ich",
  ];

  const BULK_ACCESSORY_EXCLUDES = [
    "defekt",
    "bastler",
    "leerkarton",
    "nur karton",
    "nur ovp",
    "ersatzteil",
    "akku",
    "ladegerät",
    "netzteil",
    "handbuch",
    "bedienungsanleitung",
    "cage",
    "rig",
    "tasche",
    "rucksack",
    "displayschutz",
    "schutzfolie",
    "objektivdeckel",
    "augenmuschel",
    "dummy",
  ];

  function isBoilerplateLine(line) {
    const low = String(line || "").trim().toLowerCase();
    if (!low || low.length < 4) return true;
    if (low.startsWith("http://") || low.startsWith("https://")) return true;
    if (low.includes(" > ") || low.includes(" › ")) return true;
    if (/^(?:unter|über|bis|ab)\s+\d+/i.test(low)) return true;
    if (PAGE_BOILERPLATE_PREFIXES.some((p) => low === p || low.startsWith(`${p} `) || low.startsWith(`${p}:`))) {
      return true;
    }
    return false;
  }

  function isMonthlyOrShippingPriceLine(line) {
    const low = String(line || "").trim().toLowerCase();
    return (
      low.startsWith("+") ||
      low.startsWith("zzgl") ||
      low.includes("versand") ||
      low.includes("/ mon") ||
      low.includes("monatl") ||
      low.includes("rate") ||
      low.includes("finanzier") ||
      low.includes("mwst") ||
      low.includes("rabatt")
    );
  }

  function matchWishlistItem(title, wishlist = []) {
    const tLow = String(title || "")
      .toLowerCase()
      .replace(/[–—]/g, "-")
      .replace(/\s+/g, " ");
    const tCompact = tLow.replace(/[\s\-/]+/g, "");
    if (!tLow || !Array.isArray(wishlist) || !wishlist.length) {
      return { wishlist_item_id: null, conflict_reason: "" };
    }

    // Detect Sony Alpha 7 S3 vs sibling A7 III / A7R / A7 IV conflicts cleanly
    const isSonyA7S3Title =
      /a7s\s*(?:iii|3|m3)|7s\s*(?:iii|3|m3)|ilce-?7sm3|7sm3/.test(tLow);
    const isSonySiblingTitle =
      !isSonyA7S3Title &&
      /(?:alpha\s*7|a7)\s*(?:ii|iii|iv|r\s*(?:ii|iii|iv|v)?|c\s*(?:ii)?|m2|m3|m4)|ilce-?7(?:m2|m3|m4|r|c)/.test(tLow);

    let bestWish = null;
    let bestScore = 0;
    let conflictReason = "";

    for (const w of wishlist) {
      if (!w || w.status === "gekauft") continue;
      const wName = String(w.name || "").toLowerCase().replace(/[–—]/g, "-");
      const wIsA7S3 = /7\s*s\s*(?:3|iii)|a7s\s*(?:3|iii)|7sm3/.test(wName);

      if (wIsA7S3) {
        if (isSonyA7S3Title) {
          return { wishlist_item_id: w.id, conflict_reason: "" };
        }
        if (isSonySiblingTitle && !conflictReason) {
          conflictReason = `Anderes Modell (nicht ${w.name})`;
        }
        continue;
      }

      const tokens = wName
        .split(/[\s\-/,()]+/)
        .map((tk) => tk.trim())
        .filter((tk) => tk.length >= 2 && !["mit", "für", "und", "the", "von"].includes(tk));
      if (!tokens.length) continue;

      let hits = 0;
      for (const tk of tokens) {
        if (tLow.includes(tk) || tCompact.includes(tk)) hits += 1;
      }
      const ratio = hits / tokens.length;
      if (ratio >= 0.6 && hits > bestScore) {
        bestScore = hits;
        bestWish = w;
      }
    }

    return {
      wishlist_item_id: bestWish ? bestWish.id : null,
      conflict_reason: bestWish ? "" : conflictReason,
    };
  }

  function parseListingText(rawText, wishlist = []) {
    const text = String(rawText || "").trim();
    const lines = text.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
    const urls = text.match(/https?:\/\/[^\s<>"']+/g) || [];
    const preferredUrl =
      urls.find((u) => /\/(?:itm|s-anzeige|product|p)\//i.test(u)) || urls[0] || "";
    const low = text.toLowerCase();

    let platform = "Sonstige";
    if (low.includes("kleinanzeigen")) platform = "Kleinanzeigen";
    else if (low.includes("mpb.com") || /\bmpb\b/.test(low)) platform = "MPB";
    else if (low.includes("ebay.") || (low.includes("sofort-kaufen") && low.includes("beobachtungsliste"))) platform = "eBay.de";
    else if (low.includes("calumet")) platform = "Calumet";
    else if (low.includes("dslr-forum")) platform = "DSLR-Forum";

    let seller_type = "Privat";
    if (
      platform === "MPB" ||
      platform === "Calumet" ||
      ["händler", "gewerblich", "gewährleistung", "garantie vom händler", "mwst", "rebuy"].some((k) => low.includes(k))
    ) {
      seller_type = "Händler";
    }

    let condition = "Sehr gut";
    if (["wie neu", "ausgezeichnet", "neuwertig", "mint", "ovp unbenutzt"].some((k) => low.includes(k))) {
      condition = "Wie neu";
    } else if (["stark gebraucht", "deutliche spuren", "abgenutzt"].some((k) => low.includes(k))) {
      condition = "Stark gebraucht";
    } else if (/\bgut\b/.test(low) && !low.includes("sehr gut")) {
      condition = "Gut";
    }

    let price = 0;
    let priceLineIdx = -1;
    let fallbackPrice = 0;
    for (let i = 0; i < lines.length; i += 1) {
      const ln = lines[i];
      if (isMonthlyOrShippingPriceLine(ln)) continue;
      const p = extractPriceFromText(ln);
      if (p !== null && p > 0) {
        if (!fallbackPrice) fallbackPrice = p;
        if (p >= 20) {
          price = p;
          priceLineIdx = i;
          break;
        }
      }
    }
    if (!price) price = fallbackPrice || extractPriceFromText(text) || 0;

    const shutter_count = extractShutterCount(text);
    let shipping = 0;
    const shipLine = lines.find((l) => {
      const ll = l.toLowerCase();
      return (
        (ll.startsWith("+") || ll.includes("versand") || ll.startsWith("zzgl")) &&
        !ll.includes("kostenlos") &&
        !ll.includes("inkl")
      );
    });
    const shipFromLine = shipLine ? extractPriceFromText(shipLine) : null;
    if (shipFromLine !== null && shipFromLine > 0 && shipFromLine < 80) {
      shipping = shipFromLine;
    } else {
      const sm = low.match(/(?:\+|zzgl\.?|versand[:\s]*)\s*(?:(?:€|eur)\s*)?(\d{1,2}(?:[.,]\d{1,2})?)\s*(?:€|eur)/);
      if (sm && !low.includes("inkl")) shipping = parseGermanNumber(sm[1]) || 0;
    }

    let location = "";
    const locMatch = text.match(/(?:Artikelstandort[:\s]+)?(\d{5}\s+[A-ZÄÖÜ][A-Za-zäöüÄÖÜß\s-]{2,30})/);
    if (locMatch) location = locMatch[1].trim();

    let title = "Gebraucht-Angebot";
    const isGoodTitle = (ln) => {
      if (isBoilerplateLine(ln) || isMonthlyOrShippingPriceLine(ln)) return false;
      if (!/[a-zäöüß]{3,}/i.test(ln) || ln.length < 8) return false;
      if (/^(?:eur|€|\d+[.,\s€]*$|zustand:|standort:|versand:|lieferung|privat|gewerblich)/i.test(ln)) return false;
      return true;
    };

    // Prefer a clean descriptive line closely preceding the price on full-page Cmd+A pastes
    if (priceLineIdx > 0) {
      for (let i = priceLineIdx - 1; i >= Math.max(0, priceLineIdx - 10); i -= 1) {
        if (isGoodTitle(lines[i])) {
          title = lines[i].slice(0, 140);
          break;
        }
      }
    }
    if (title === "Gebraucht-Angebot") {
      for (const ln of lines) {
        if (isGoodTitle(ln)) {
          title = ln.slice(0, 140);
          break;
        }
      }
    }

    const match = matchWishlistItem(title, wishlist);
    return {
      title,
      platform,
      seller_type,
      price,
      shipping: Math.round(shipping * 100) / 100,
      condition,
      shutter_count,
      location,
      url: preferredUrl,
      wishlist_item_id: match.wishlist_item_id,
    };
  }

  function parseBulkListingsText(rawText, wishlist = []) {
    const text = String(rawText || "").trim();
    const lines = text.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
    const low = text.toLowerCase();

    let defaultPlatform = "Sonstige";
    if (low.includes("kleinanzeigen")) defaultPlatform = "Kleinanzeigen";
    else if (low.includes("ebay.") || low.includes("sofort-kaufen") || low.includes("beobachter")) defaultPlatform = "eBay.de";
    else if (low.includes("mpb.com") || /\bmpb\b/.test(low)) defaultPlatform = "MPB";
    else if (low.includes("calumet")) defaultPlatform = "Calumet";

    const items = [];
    const seen = new Set();
    let pendingTitle = "";
    let pendingLocation = "";
    let pendingSeller = defaultPlatform === "MPB" || defaultPlatform === "Calumet" ? "Händler" : "Privat";
    let pendingCondition = "Sehr gut";
    let pendingShutter = null;

    for (const ln of lines) {
      const lnLow = ln.toLowerCase();

      const locMatch = ln.match(/^(\d{5}\s+[A-ZÄÖÜ][A-Za-zäöüÄÖÜß\s-]{2,35})$/);
      if (locMatch) {
        pendingLocation = locMatch[1].trim();
        continue;
      }
      if (/^(?:heute|gestern),\s*\d{1,2}:\d{2}/i.test(ln) || /^\d{2}\.\d{2}\.\d{4}$/.test(ln)) {
        continue;
      }
      if (lnLow === "gewerblich" || lnLow.includes("gewerblicher verkäufer") || lnLow.includes("händler")) {
        pendingSeller = "Händler";
        continue;
      }
      if (lnLow === "privat" || lnLow.includes("privater verkäufer")) {
        pendingSeller = "Privat";
        continue;
      }
      if (lnLow.includes("wie neu") || lnLow.includes("neuwertig")) pendingCondition = "Wie neu";
      else if (lnLow.includes("stark gebraucht")) pendingCondition = "Stark gebraucht";
      else if (/\bgut\b/.test(lnLow) && !lnLow.includes("sehr gut")) pendingCondition = "Gut";
      else if (lnLow.includes("sehr gut")) pendingCondition = "Sehr gut";

      const sc = extractShutterCount(ln);
      if (sc) pendingShutter = sc;

      if (items.length && (lnLow.startsWith("+") || lnLow.includes("versand") || lnLow.includes("kostenloser versand"))) {
        if (!lnLow.includes("kostenlos") && !lnLow.includes("möglich")) {
          const sh = extractPriceFromText(ln);
          if (sh && sh < 80) items[items.length - 1].shipping = sh;
        }
        continue;
      }

      if (!isMonthlyOrShippingPriceLine(ln) && !isBoilerplateLine(ln)) {
        const price = extractPriceFromText(ln);
        if (price !== null && price >= 25) {
          const stripped = ln
            .replace(/(?:VB\s*)?(?:EUR|€|Euro)?\s*\d{1,3}(?:\.\d{3})*(?:,\d{1,2}|,-)?\s*(?:EUR|€|Euro)?\s*(?:VB)?/gi, "")
            .replace(/^[\s\-·|]+|[\s\-·|]+$/g, "");
          const title = (stripped.length >= 8 ? stripped : pendingTitle).slice(0, 140);
          if (title && title.length >= 6 && /[a-zäöüß]{3,}/i.test(title)) {
            const dedupeKey = `${title.toLowerCase()}::${price}`;
            if (!seen.has(dedupeKey)) {
              seen.add(dedupeKey);
              const tLow = title.toLowerCase();
              const isAccessory = BULK_ACCESSORY_EXCLUDES.some((k) => tLow.includes(k));
              const match = matchWishlistItem(title, wishlist);
              const excluded_reason = isAccessory ? "Zubehör/Defekt" : match.conflict_reason;
              items.push({
                title,
                platform: defaultPlatform,
                seller_type: pendingSeller,
                price,
                shipping: 0,
                condition: pendingCondition,
                shutter_count: pendingShutter || extractShutterCount(title),
                location: pendingLocation,
                url: "",
                wishlist_item_id: match.wishlist_item_id,
                excluded_reason,
                preselected: !excluded_reason,
              });
            }
          }
          pendingTitle = "";
          pendingLocation = "";
          pendingCondition = "Sehr gut";
          pendingShutter = null;
          pendingSeller = defaultPlatform === "MPB" || defaultPlatform === "Calumet" ? "Händler" : "Privat";
          continue;
        }
      }

      if (!isBoilerplateLine(ln) && !isMonthlyOrShippingPriceLine(ln) && ln.length >= 8 && /[a-zäöüß]{3,}/i.test(ln)) {
        pendingTitle = ln;
      }
    }

    if (items.length >= 2) {
      return { mode: "bulk", items: items.slice(0, 60) };
    }
    return { mode: "single", single: parseListingText(rawText, wishlist) };
  }

  function parseEbaySoldText(rawText, minPrice, excludeKeywords = DEFAULT_SOLD_EXCLUDES, limit = 50) {
    const lines = String(rawText || "").split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
    const excludes = (excludeKeywords || DEFAULT_SOLD_EXCLUDES)
      .split(",")
      .map((k) => k.trim().toLowerCase())
      .filter(Boolean);
    const noisePrefixes = [
      "verkauft",
      "beendet",
      "sofort-kaufen",
      "preisvorschlag",
      "gewerblich",
      "privat",
      "aus ",
      "lieferung",
      "abholung",
      "wird in neuem fenster",
      "neues angebot",
      "inkl.",
      "zzgl.",
      "+ eur",
      "+eur",
      "kostenloser versand",
      "gratis",
      "gebote",
    ];

    const items = [];
    let currentDate = "";
    let pendingTitle = "";

    for (const ln of lines) {
      const low = ln.toLowerCase();
      const dm = ln.match(/(?:Verkauft|Beendet)\s+([0-9]{1,2}\.\s*[A-Za-zäöüÄÖÜ]+\.?\s*[0-9]{4})/i);
      if (dm) {
        currentDate = dm[1];
        continue;
      }
      if (items.length && (low.startsWith("+") || low.includes("versand") || low.includes("kostenloser versand"))) {
        if (!low.includes("kostenlos")) {
          const sh = extractPriceFromText(ln);
          if (sh && sh < 80) items[items.length - 1].shipping = sh;
        }
        continue;
      }
      const price = extractPriceFromText(ln);
      if (price !== null && !low.startsWith("+")) {
        const stripped = ln
          .replace(/(?:EUR|€|Euro)?\s*\d{1,3}(?:\.\d{3})*(?:,\d{1,2}|,-)?\s*(?:EUR|€|Euro)?/gi, "")
          .replace(/^[\s\-·|]+|[\s\-·|]+$/g, "");
        const title = stripped.length >= 5 ? stripped : pendingTitle;
        const tLow = title.toLowerCase();
        const excluded = !tLow || tLow.includes("shop on ebay") || excludes.some((k) => tLow.includes(k));
        if (title && !excluded && (!minPrice || price >= Number(minPrice))) {
          items.push({
            title: title.slice(0, 160),
            sold_price: price,
            shipping: 0,
            sold_date: currentDate,
            url: "",
            source: "eBay Verkauft",
          });
        }
        pendingTitle = "";
        continue;
      }
      if (!noisePrefixes.some((p) => low.startsWith(p)) && ln.length >= 6) {
        pendingTitle = ln;
      }
    }
    return items.slice(0, limit);
  }

  function summarizeSoldComps(comps) {
    const prices = comps.filter((c) => c.included !== 0 && num(c.sold_price) > 0).map((c) => num(c.sold_price));
    if (!prices.length) return { count: 0, mean: 0, median: 0, min: 0, max: 0 };
    return {
      count: prices.length,
      mean: Math.round(mean(prices) * 100) / 100,
      median: Math.round(median(prices) * 100) / 100,
      min: Math.round(Math.min(...prices) * 100) / 100,
      max: Math.round(Math.max(...prices) * 100) / 100,
    };
  }

  const normalizeTradeinKey = (name) =>
    String(name || "")
      .replace(/[–—]/g, "-")
      .trim()
      .toLowerCase()
      .replace(/\s+/g, " ");

  function lookupScrapedTradein(itemName, condition) {
    const cache = global.GearRadarTradeinCache;
    const items = cache && typeof cache === "object" ? cache.items : null;
    if (!items || !itemName) return null;
    const key = normalizeTradeinKey(itemName);
    let entry = items[key];
    if (!entry) {
      for (const val of Object.values(items)) {
        if (val && normalizeTradeinKey(val.name || "") === key) {
          entry = val;
          break;
        }
      }
    }
    if (!entry || !entry.conditions) return null;
    const price = num(entry.conditions[condition], 0);
    if (price <= 0) return null;
    return {
      price: Math.round(price * 100) / 100,
      portal: entry.portal || "Rebuy",
      matched_title: entry.matched_title || "",
      url: entry.url || "",
    };
  }

  function lookupScrapedBuyPrices(itemName, preferredCondition = "Sehr gut") {
    const cache = global.GearRadarBuyCache;
    const items = cache && typeof cache === "object" ? cache.items : null;
    if (!items || !itemName) return null;
    const key = normalizeTradeinKey(itemName);
    let entry = items[key];
    if (!entry) {
      for (const val of Object.values(items)) {
        if (val && normalizeTradeinKey(val.name || "") === key) {
          entry = val;
          break;
        }
      }
    }
    if (!entry || typeof entry !== "object") return null;

    const offers = [];
    for (const rawOffer of entry.used_offers || []) {
      if (!rawOffer || typeof rawOffer !== "object") continue;
      const conds = rawOffer.conditions;
      const rawP =
        conds && typeof conds === "object" && conds[preferredCondition] != null
          ? conds[preferredCondition]
          : rawOffer.price;
      const price = Math.round(num(rawP, 0) * 100) / 100;
      if (price > 0) offers.push({ ...rawOffer, price });
    }
    const newPrice = Math.round(num(entry.new_price, 0) * 100) / 100;
    if (!offers.length && newPrice <= 0) return null;
    const usedPrices = offers.map((o) => o.price);
    const bestUsed = offers.length ? offers.reduce((a, b) => (b.price < a.price ? b : a)) : null;
    return {
      used_offers: offers,
      best_used_price: bestUsed ? bestUsed.price : 0,
      best_used_portal: bestUsed ? bestUsed.portal || "" : "",
      avg_used_price: usedPrices.length ? Math.round(mean(usedPrices) * 100) / 100 : 0,
      new_price: newPrice,
      new_portal: entry.new_portal || "",
      new_url: entry.new_url || "",
    };
  }

  function estimateTradeinForCondition(privatePrice, condition, category = "Kamera", isLegacy = false, scrapedOffer = null) {
    const portals = { MPB: 0, Calumet: 0, Rebuy: 0 };
    let bestPortal = "MPB";
    let bestPrice = 0;
    let bestRate = 0;

    if (privatePrice > 0) {
      const baseRates = CONDITION_PORTAL_RATES[condition] || CONDITION_PORTAL_RATES["Sehr gut"];
      const catAdj = category === "Objektiv" ? 0.02 : category === "Kamera" ? 0 : -0.04;
      const legAdj = isLegacy ? -0.02 : 0;

      for (const [portal, rate] of Object.entries(baseRates)) {
        const eff = Math.max(0.3, Math.min(0.88, rate + catAdj + legAdj));
        const est = Math.round((privatePrice * eff) / 5) * 5;
        portals[portal] = est;
        if (est > bestPrice) {
          bestPrice = est;
          bestPortal = portal;
          bestRate = eff;
        }
      }
    }

    if (scrapedOffer && num(scrapedOffer.price, 0) > 0) {
      const scrapedPrice = Math.round(num(scrapedOffer.price, 0) * 100) / 100;
      const portalName = scrapedOffer.portal || "Rebuy";
      portals[portalName] = scrapedPrice;
      return {
        best_price: scrapedPrice,
        best_portal: portalName,
        portals,
        pct: privatePrice > 0 ? Math.round((scrapedPrice / privatePrice) * 100) : 0,
        is_scraped: true,
        matched_title: scrapedOffer.matched_title || "",
      };
    }

    return {
      best_price: bestPrice,
      best_portal: bestPortal,
      portals,
      pct: Math.round(bestRate * 100),
      is_scraped: false,
      matched_title: "",
    };
  }

  function groupSoldStats(soldComps) {
    const grouped = new Map();
    for (const c of soldComps || []) {
      if (c.included === 0) continue;
      const p = num(c.sold_price);
      if (c.target_type && c.target_id != null && p > 0) {
        const key = `${c.target_type}:${c.target_id}`;
        if (!grouped.has(key)) grouped.set(key, []);
        grouped.get(key).push(p);
      }
    }
    const out = new Map();
    for (const [k, allPrices] of grouped.entries()) {
      const prices = allPrices.slice(0, 50);
      out.set(k, {
        count: prices.length,
        mean: Math.round(mean(prices) * 100) / 100,
        median: Math.round(median(prices) * 100) / 100,
        min: Math.round(Math.min(...prices) * 100) / 100,
        max: Math.round(Math.max(...prices) * 100) / 100,
      });
    }
    return out;
  }

  function findUnlockSubset(sellableItems, neededAmount) {
    if (neededAmount <= 0) return [];
    const candidates = sellableItems.filter((x) => x.expected_net > 0).sort((a, b) => b.expected_net - a.expected_net);
    const n = candidates.length;
    if (!n) return [];
    if (n <= 16) {
      let best = null;
      let bestLen = 999;
      let bestTotal = 1e12;
      for (let mask = 1; mask < 1 << n; mask++) {
        const subset = [];
        let total = 0;
        for (let i = 0; i < n; i++) {
          if (mask & (1 << i)) {
            subset.push(candidates[i]);
            total += candidates[i].expected_net;
          }
        }
        if (total >= neededAmount) {
          if (subset.length < bestLen || (subset.length === bestLen && total < bestTotal)) {
            best = subset;
            bestLen = subset.length;
            bestTotal = total;
          }
        }
      }
      if (best) return best;
    }
    const chosen = [];
    let running = 0;
    for (const item of candidates) {
      chosen.push(item);
      running += item.expected_net;
      if (running >= neededAmount) return chosen;
    }
    return [];
  }

  function runFullAnalysis(store, simOpts = {}) {
    const now = new Date();
    const settings = store.settings;
    const soldStatsMap = groupSoldStats(store.sold_comps);
    const simDiscount = num(simOpts.sim_private_discount_pct, 0);
    const simTradein = Boolean(simOpts.sim_instant_tradein);
    const simSavings = simOpts.sim_monthly_savings != null ? num(simOpts.sim_monthly_savings) : num(settings.monthly_savings);

    // 1. Inventory
    let soldRealizedTotal = 0;
    let listedNetTotal = 0;
    let plannedNetTotal = 0;
    let instantTradeinTotal = 0;

    const invItems = store.inventory.map((item) => {
      const manualPriv = num(item.estimated_private_price);
      const soldStats = soldStatsMap.get(`inventory:${item.id}`) || { count: 0, mean: 0, median: 0, min: 0, max: 0 };
      let privEst = 0;
      let privateIsAuto = false;
      let privateSource = "Kein Preis";
      if (manualPriv > 0) {
        privEst = manualPriv;
        privateSource = "Manuell";
      } else if (soldStats.count > 0) {
        privEst = soldStats.mean;
        privateIsAuto = true;
        privateSource = `eBay Ø (${soldStats.count} Verkäufe)`;
      }

      const condition = item.condition || "Sehr gut";
      const category = item.category || "Kamera";
      const isLegacy = Boolean(item.is_legacy_model);
      const usage = item.usage_frequency || "selten";
      const manualTrade = num(item.estimated_tradein_price);

      const privNet = Math.round(Math.max(0, privEst * Math.max(0.3, 1 + simDiscount / 100)) * 100) / 100;
      const scrapedOffer = lookupScrapedTradein(item.name, condition);
      const tradeBreakdown = estimateTradeinForCondition(privEst, condition, category, isLegacy, scrapedOffer);
      const tradeinIsAuto = manualTrade <= 0;
      const tradeNet = tradeinIsAuto ? tradeBreakdown.best_price : Math.round(manualTrade * 100) / 100;
      const tradeinSource = tradeinIsAuto
        ? tradeBreakdown.is_scraped
          ? `${tradeBreakdown.best_portal} (${condition})`
          : privEst > 0
            ? `Auto (${condition}: ~${tradeBreakdown.pct}% · Bester: ${tradeBreakdown.best_portal})`
            : "Auto (Privatpreis angeben)"
        : "Manuell (eigener Ankaufspreis)";

      const diffEur = Math.round((privNet - tradeNet) * 100) / 100;
      const diffPct = tradeNet > 0 ? Math.round((diffEur / tradeNet) * 1000) / 10 : 100;

      let recommendedChannel = "Privat";
      let channelReason = `Privatverkauf bringt +${Math.round(diffEur)} € (+${diffPct.toFixed(1)}%) Mehrerlös gegenüber Händler-Ankauf.`;
      if (tradeNet > 0 && (diffEur < 35 || diffPct < 8)) {
        recommendedChannel = "Ankauf";
        channelReason = `Privatverkauf (${Math.round(privNet)} €) bringt nur ${diffEur >= 0 ? "+" : ""}${Math.round(diffEur)} € (${diffPct >= 0 ? "+" : ""}${diffPct.toFixed(1)}%) gegenüber Sofort-Ankauf — Ankauf spart Zeit, Versandrisiko & Verhandlungen.`;
      } else if (privNet <= 0 && tradeNet > 0) {
        recommendedChannel = "Ankauf";
        channelReason = "Nur Ankaufspreis hinterlegt.";
      }

      const channel = item.selling_channel || "Unentschieden";
      const status = item.status || "geplant";
      let expectedNet = privNet;
      let effectiveDays = num(item.expected_days_to_sell, 21);
      if (simTradein && tradeNet > 0) {
        expectedNet = tradeNet;
        effectiveDays = 4;
      } else if (channel === "Ankauf" || (channel === "Unentschieden" && recommendedChannel === "Ankauf")) {
        expectedNet = tradeNet;
        effectiveDays = Math.min(num(item.expected_days_to_sell, 5), 7);
      }

      const monthlyDepRate = (category === "Kamera" ? 0.012 : 0.005) + (isLegacy ? 0.008 : 0);
      const monthlyLossEur = Math.round(privEst * monthlyDepRate * 10) / 10;

      let urgencyScore = 20 + (usage === "nie" ? 40 : usage === "selten" ? 20 : 0) + (isLegacy ? 25 : 0);
      if (status === "inseriert") urgencyScore += 10;
      if (status === "behalten") urgencyScore = Math.max(5, urgencyScore - 35);
      urgencyScore = Math.min(100, urgencyScore);

      let daysListed = 0;
      if (item.listed_at) {
        const ldt = new Date(item.listed_at);
        if (!Number.isNaN(ldt.getTime())) daysListed = Math.max(0, Math.floor((now - ldt) / 86400000));
      }

      let actionTip = "";
      if (status === "verkauft") {
        const sp = item.sold_price != null ? num(item.sold_price) : expectedNet;
        soldRealizedTotal += sp;
        actionTip = `Verkauft für ${Math.round(sp)} €.`;
      } else if (status === "behalten") {
        actionTip = "Im aktiven Bestand (nicht für Verkauf eingeplant).";
      } else if (status === "inseriert") {
        listedNetTotal += expectedNet;
        instantTradeinTotal += tradeNet;
        actionTip =
          daysListed >= 14
            ? `Seit ${daysListed} Tagen inseriert — Preis um 5–7% senken oder Ankauf (${Math.round(tradeNet)} €) prüfen.`
            : `Aktiv inseriert (seit ${daysListed} Tagen), erwarteter Erlös ~${Math.round(expectedNet)} €.`;
      } else {
        plannedNetTotal += expectedNet;
        instantTradeinTotal += tradeNet;
        if (recommendedChannel === "Ankauf") {
          actionTip = `Direkt an Ankauf-Portal senden → ~${Math.round(tradeNet)} € in ~4 Tagen.`;
        } else if (urgencyScore >= 65) {
          actionTip = `Jetzt inserieren! Wertverlust durch Warten ca. ${Math.round(monthlyLossEur)} €/Monat.`;
        } else {
          actionTip = `Zum Verkauf vorgemerkt (~${Math.round(expectedNet)} €).`;
        }
      }

      return {
        ...item,
        manual_private_price: Math.round(manualPriv * 100) / 100,
        resolved_private_price: Math.round(privEst * 100) / 100,
        private_is_auto: privateIsAuto,
        private_source: privateSource,
        ebay_sold_stats: soldStats,
        private_net: privNet,
        manual_tradein_price: Math.round(manualTrade * 100) / 100,
        tradein_net: tradeNet,
        tradein_is_auto: tradeinIsAuto,
        tradein_is_scraped: tradeinIsAuto ? Boolean(tradeBreakdown.is_scraped) : false,
        tradein_matched_title: tradeBreakdown.matched_title || "",
        tradein_source: tradeinSource,
        tradein_portals: tradeBreakdown.portals,
        tradein_best_portal: tradeBreakdown.best_portal,
        tradein_links: buildTradeinLinks(item.name),
        ebay_sold_url: buildEbaySoldUrl(item.name),
        expected_net: Math.round(expectedNet * 100) / 100,
        diff_eur: diffEur,
        diff_pct: diffPct,
        recommended_channel: recommendedChannel,
        channel_reason: channelReason,
        urgency_score: urgencyScore,
        monthly_loss_eur: monthlyLossEur,
        effective_days_to_sell: effectiveDays,
        days_listed: daysListed,
        action_tip: actionTip,
      };
    });

    // 2. Wishlist
    const currentBudget = num(settings.current_budget);
    const safetyBuffer = num(settings.safety_buffer);
    const spendableNow = Math.max(0, currentBudget - safetyBuffer);
    const pipelineTotal = Math.round((listedNetTotal + plannedNetTotal) * 100) / 100;
    const invById = new Map(invItems.map((i) => [i.id, i]));
    const sellableItems = invItems.filter((i) => i.status === "inseriert" || i.status === "geplant");

    const saleEvents = sellableItems
      .map((i) => ({
        day: simTradein ? 4 : Math.max(1, (i.status === "inseriert" ? 0 : 10) + num(i.effective_days_to_sell, 14)),
        amount: i.expected_net,
        name: i.name,
      }))
      .sort((a, b) => a.day - b.day);

    const simulateDay = (cumTarget) => {
      if (spendableNow >= cumTarget) return [0, "Sofort aus vorhandenem Budget (über Puffer)"];
      const dailySav = simSavings / 30.4375;
      for (let day = 1; day <= 730; day++) {
        const sales = saleEvents.filter((e) => e.day <= day).reduce((s, e) => s + e.amount, 0);
        if (spendableNow + dailySav * day + sales >= cumTarget) {
          const names = saleEvents.filter((e) => e.day <= day).map((e) => e.name);
          if (names.length) {
            return [day, `Mit Sparrate + Verkäufen (${names.slice(0, 2).join(", ")}${names.length > 2 ? "..." : ""})`];
          }
          return [day, "Durch laufende Sparrate erreichbar"];
        }
      }
      return [null, "Mit aktueller Sparrate in >24 Monaten erreichbar"];
    };

    const obsByWish = new Map();
    for (const l of store.listings || []) {
      if (l.status === "verworfen" || !l.wishlist_item_id) continue;
      const tot = num(l.price) + num(l.shipping);
      if (tot > 0) {
        if (!obsByWish.has(l.wishlist_item_id)) obsByWish.set(l.wishlist_item_id, []);
        obsByWish.get(l.wishlist_item_id).push(tot);
      }
    }

    const activeWish = [...(store.wishlist || [])]
      .filter((w) => (w.status || "aktiv") === "aktiv")
      .sort((a, b) => num(a.priority, 3) - num(b.priority, 3) || a.id - b.id);

    let cumulativeTarget = 0;
    const warrantyRiskPct = num(settings.warranty_risk_premium_pct, 10);
    let activeMonthlyCommitment = 0;
    const fmtDeDate = (days) => {
      if (days === null) return "Offen";
      const d = new Date(now.getTime() + days * 86400000);
      return d.toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit", year: "numeric" });
    };

    const wishItems = activeWish.map((w) => {
      const target = num(w.target_price);
      const manualMarketAvg = num(w.market_avg_price);
      const financingMonths = Math.max(0, Math.round(num(w.financing_months, 0)));
      const manualDealerPrice = num(w.dealer_price, 0);
      const prefCond = w.preferred_condition || "Sehr gut";
      const scrapedBuy = lookupScrapedBuyPrices(w.name, prefCond);
      let newPrice = num(w.new_price);
      if (newPrice <= 0 && scrapedBuy && scrapedBuy.new_price > 0) {
        newPrice = scrapedBuy.new_price;
      }
      const calumetOffer = scrapedBuy
        ? (scrapedBuy.used_offers || []).find((o) => String(o.portal || "").toLowerCase().includes("calumet"))
        : null;
      const resolvedDealerPrice =
        manualDealerPrice > 0
          ? manualDealerPrice
          : calumetOffer
            ? num(calumetOffer.price, 0)
            : scrapedBuy
              ? num(scrapedBuy.best_used_price, 0)
              : 0;
      let resolvedDealerPortal = "Manuell";
      if (manualDealerPrice <= 0) {
        if (calumetOffer) {
          resolvedDealerPortal = calumetOffer.condition ? `Calumet (${calumetOffer.condition})` : "Calumet Gebraucht";
        } else {
          resolvedDealerPortal = scrapedBuy?.best_used_portal || "Händler";
        }
      }
      const effectiveSavings = Math.max(0, simSavings - activeMonthlyCommitment);
      const soldStats = soldStatsMap.get(`wishlist:${w.id}`) || { count: 0, mean: 0, median: 0, min: 0, max: 0 };

      let marketAvg = target;
      let marketAvgIsAuto = true;
      let marketAvgSource = "Auto (Zielpreis — noch keine Verkauft-Daten)";
      if (manualMarketAvg > 0) {
        marketAvg = manualMarketAvg;
        marketAvgIsAuto = false;
        marketAvgSource = "Manuell";
      } else if (soldStats.count > 0) {
        marketAvg = soldStats.mean;
        marketAvgSource = `eBay Ø (${soldStats.count} Verkäufe)`;
      } else {
        const obs = obsByWish.get(w.id);
        if (obs && obs.length) {
          marketAvg = Math.round(mean(obs) * 100) / 100;
          marketAvgSource = obs.length === 1 ? "Auto (aus 1 Angebot)" : `Auto (Ø aus ${obs.length} Angeboten)`;
        } else if (scrapedBuy && scrapedBuy.avg_used_price > 0) {
          marketAvg = scrapedBuy.avg_used_price;
          const lbl = scrapedBuy.used_offers
            .map((o) => (o.condition ? `${o.portal} (${o.condition})` : o.portal))
            .join(" + ");
          marketAvgSource = scrapedBuy.used_offers.length > 1 ? `${lbl} Ø` : lbl;
        }
      }

      const linkedIds = Array.isArray(w.linked_inventory_ids) ? w.linked_inventory_ids.map(Number) : [];
      const linkedItems = linkedIds.map((id) => invById.get(id)).filter(Boolean);
      const linkedOpen = linkedItems.filter((i) => i.status === "inseriert" || i.status === "geplant");
      const linkedNet = Math.round(linkedOpen.reduce((s, i) => s + i.expected_net, 0) * 100) / 100;
      const linkedTradein = Math.round(linkedOpen.reduce((s, i) => s + i.tradein_net, 0) * 100) / 100;

      const netUpgradeCost = Math.round(Math.max(0, target - linkedNet) * 100) / 100;
      const gapCashOnly = Math.round(Math.max(0, target - spendableNow) * 100) / 100;
      const gapWithLinked = Math.round(Math.max(0, target - spendableNow - linkedNet) * 100) / 100;
      const gapWithAllSales = Math.round(Math.max(0, target - spendableNow - pipelineTotal) * 100) / 100;

      const monthsCashOnly = simSavings > 0 ? Math.round((gapCashOnly / simSavings) * 10) / 10 : gapCashOnly === 0 ? 0 : null;
      const monthsWithLinked = simSavings > 0 ? Math.round((gapWithLinked / simSavings) * 10) / 10 : gapWithLinked === 0 ? 0 : null;

      let standaloneDays = null;
      let standaloneStatus = "Sparrate = 0 € (nur über weitere Verkäufe)";
      if (gapCashOnly <= 0) {
        standaloneDays = 0;
        standaloneStatus = "Sofort leistbar";
      } else if (gapWithLinked <= 0) {
        const maxD = Math.max(7, ...linkedOpen.map((i) => (i.status === "inseriert" ? 0 : 10) + num(i.effective_days_to_sell, 14)));
        standaloneDays = simTradein ? 4 : maxD;
        standaloneStatus = "Sofort nach verknüpftem Verkauf";
      } else if (effectiveSavings > 0) {
        const effMonthsLinked = Math.round((gapWithLinked / effectiveSavings) * 10) / 10;
        standaloneDays = Math.ceil((gapWithLinked / effectiveSavings) * 30.4375);
        standaloneStatus = `In ca. ${effMonthsLinked.toFixed(1)} Monaten (mit verknüpftem Verkauf)`;
      }

      let standaloneDate = fmtDeDate(standaloneDays);
      const cashWaitDays = standaloneDays;

      let financingComparison = null;
      if (resolvedDealerPrice > 0) {
        let compareMonths = financingMonths > 0 ? financingMonths : 24;
        if (financingMonths <= 0) {
          for (const candM of [12, 24, 36]) {
            if (effectiveSavings > 0 && resolvedDealerPrice / candM <= effectiveSavings + 0.01) {
              compareMonths = candM;
              break;
            }
          }
        }
        const monthlyRate = Math.round((resolvedDealerPrice / Math.max(1, compareMonths)) * 100) / 100;
        const rateFits = effectiveSavings > 0 && monthlyRate <= effectiveSavings + 0.01;
        const ebayRef = soldStats.count > 0 ? soldStats.mean : target;
        const riskMult = 1 + Math.max(0, warrantyRiskPct) / 100;
        const ebayRiskAdj = Math.round(ebayRef * riskMult * 100) / 100;
        const ebayBreakeven = Math.round((resolvedDealerPrice / riskMult) * 100) / 100;
        const netDiff = Math.round((resolvedDealerPrice - ebayRiskAdj) * 100) / 100;
        const waitMonths = cashWaitDays !== null ? Math.round((cashWaitDays / 30.4375) * 10) / 10 : null;
        const costPerMonth =
          waitMonths !== null && waitMonths > 0 ? Math.round((Math.max(0, netDiff) / waitMonths) * 10) / 10 : null;

        let finVerdict = "eBay lohnt";
        if (netDiff <= 0) {
          finVerdict = "0% lohnt";
        } else if (rateFits && (waitMonths === null || waitMonths >= 6) && (costPerMonth === null || costPerMonth <= 25)) {
          finVerdict = "Abwägen";
        }

        financingComparison = {
          dealer_price: Math.round(resolvedDealerPrice * 100) / 100,
          dealer_portal: resolvedDealerPortal,
          months: compareMonths,
          active_months: financingMonths,
          monthly_rate: monthlyRate,
          rate_fits_savings: rateFits,
          ebay_ref_price: Math.round(ebayRef * 100) / 100,
          ebay_breakeven_price: ebayBreakeven,
          net_diff_vs_ebay: netDiff,
          wait_months: waitMonths,
          cost_per_month_saved: costPerMonth,
          verdict: finVerdict,
        };
      }

      if (financingMonths > 0 && financingComparison) {
        standaloneDays = 0;
        standaloneDate = `Sofort (${financingMonths}× ${Math.round(financingComparison.monthly_rate)} €)`;
        standaloneStatus = financingComparison.rate_fits_savings
          ? "Rate durch Sparrate gedeckt"
          : "Rate übersteigt freie Sparrate";
        activeMonthlyCommitment += financingComparison.monthly_rate;
      } else {
        cumulativeTarget += target;
      }

      const [seqDays, seqReason] = simulateDay(cumulativeTarget);
      const unlockSubset = findUnlockSubset(sellableItems, gapCashOnly);

      return {
        ...w,
        new_price: Math.round(newPrice * 100) / 100,
        manual_market_avg_price: Math.round(manualMarketAvg * 100) / 100,
        market_avg_price: Math.round(marketAvg * 100) / 100,
        market_avg_is_auto: marketAvgIsAuto,
        market_avg_source: marketAvgSource,
        buy_offers: scrapedBuy ? scrapedBuy.used_offers : [],
        buy_new_url: scrapedBuy ? scrapedBuy.new_url : "",
        buy_new_portal: scrapedBuy ? scrapedBuy.new_portal : "",
        buy_is_scraped: Boolean(scrapedBuy && scrapedBuy.used_offers.length),
        financing_months: financingMonths,
        dealer_price: Math.round(manualDealerPrice * 100) / 100,
        financing_comparison: financingComparison,
        ebay_sold_stats: soldStats,
        ebay_sold_url: buildEbaySoldUrl(w.name),
        linked_inventory_ids: linkedIds,
        linked_items_summary: linkedItems.map((i) => ({ id: i.id, name: i.name, expected_net: i.expected_net, status: i.status })),
        linked_net: linkedNet,
        linked_tradein: linkedTradein,
        net_upgrade_cost: netUpgradeCost,
        gap_cash_only: gapCashOnly,
        gap_with_linked: gapWithLinked,
        gap_with_all_sales: gapWithAllSales,
        months_cash_only: monthsCashOnly,
        months_with_linked: monthsWithLinked,
        standalone_days: standaloneDays,
        standalone_date: standaloneDate,
        standalone_status: standaloneStatus,
        sequential_cumulative_cost: Math.round(cumulativeTarget * 100) / 100,
        sequential_days: seqDays,
        sequential_date: seqDays === null ? "> 24 Monate" : fmtDeDate(seqDays),
        sequential_reason: seqReason,
        unlock_subset: unlockSubset.map((x) => ({ id: x.id, name: x.name, expected_net: x.expected_net })),
        savings_vs_new_pct: newPrice > 0 ? Math.round((1 - target / newPrice) * 1000) / 10 : null,
        affordable_now: gapCashOnly <= 0,
        affordable_with_instant_tradein: spendableNow + linkedTradein >= target,
      };
    });

    // 3. Cashflow 12 months
    const points = [];
    for (let m = 0; m <= 12; m++) {
      const dayLimit = Math.round(m * 30.4375);
      const dt = new Date(now.getTime() + dayLimit * 86400000);
      const label = m === 0 ? "Heute" : `${GERMAN_MONTHS[dt.getMonth() + 1].slice(0, 3)} ${String(dt.getFullYear()).slice(2)}`;
      const salesRealized = saleEvents.filter((e) => e.day <= dayLimit).reduce((s, e) => s + e.amount, 0);
      const cashOnly = Math.round((spendableNow + m * simSavings) * 100) / 100;
      points.push({ month_index: m, label, cash_only: cashOnly, with_sales: Math.round((cashOnly + salesRealized) * 100) / 100 });
    }
    const cashflow = {
      points,
      milestones: wishItems.map((w) => ({
        name: w.name,
        priority: w.priority,
        standalone_cost: w.target_price,
        cumulative_cost: w.sequential_cumulative_cost,
        sequential_date: w.sequential_date,
      })),
    };

    // 4. Listings Analysis
    const warrantyPct = num(settings.warranty_risk_premium_pct, 10);
    const wishById = new Map(wishItems.map((w) => [w.id, w]));
    const groupedPrices = new Map();
    for (const l of store.listings || []) {
      if (l.status === "verworfen" || l.status === "beendet") continue;
      const tot = num(l.price) + num(l.shipping);
      if (l.wishlist_item_id) {
        const k = `w:${l.wishlist_item_id}`;
        if (!groupedPrices.has(k)) groupedPrices.set(k, []);
        groupedPrices.get(k).push(tot);
      }
      if (l.watch_id) {
        const k = `q:${l.watch_id}`;
        if (!groupedPrices.has(k)) groupedPrices.set(k, []);
        groupedPrices.get(k).push(tot);
      }
    }

    const analyzedListings = (store.listings || [])
      .map((l) => {
        const price = num(l.price);
        const shipping = num(l.shipping);
        const totalPrice = Math.round((price + shipping) * 100) / 100;
        const sellerType = l.seller_type || "Privat";
        const riskAdj = sellerType === "Privat" ? Math.round(totalPrice * (1 + warrantyPct / 100) * 100) / 100 : totalPrice;
        const wish = wishById.get(l.wishlist_item_id);
        const obsList = groupedPrices.get(`w:${l.wishlist_item_id}`) || groupedPrices.get(`q:${l.watch_id}`) || [totalPrice];
        const obsMedian = Math.round(median(obsList) * 100) / 100;
        const targetPrice = wish ? num(wish.target_price) : obsMedian;
        const marketAvg = (wish ? num(wish.market_avg_price) : obsMedian) || obsMedian;
        const diffTarget = Math.round((totalPrice - targetPrice) * 100) / 100;
        const diffMarketPct = marketAvg > 0 ? Math.round(((totalPrice - marketAvg) / marketAvg) * 1000) / 10 : 0;

        const priceScore = targetPrice > 0 ? Math.max(0, Math.min(55, 38 + (1 - riskAdj / targetPrice) * 115)) : 30;
        const condMap = { "Wie neu": 20, "Sehr gut": 16, Gut: 11, "Stark gebraucht": 5 };
        let condScore = condMap[l.condition || "Sehr gut"] ?? 14;
        const shutter = l.shutter_count;
        const maxShutter = wish ? wish.max_shutter_count : null;
        let shutterWarn = false;
        if (shutter != null) {
          if (maxShutter && shutter > maxShutter) {
            condScore -= 10;
            shutterWarn = true;
          } else if (shutter < 10000) condScore += 5;
          else if (shutter < 25000) condScore += 3;
        } else {
          condScore += 2;
        }
        condScore = Math.max(0, Math.min(25, condScore));
        let sellerScore = sellerType === "Händler" ? 20 : 11;
        if (sellerType === "Privat" && totalPrice <= targetPrice * 0.92) sellerScore += 5;
        const dealScore = Math.round(Math.max(0, Math.min(100, priceScore + condScore + sellerScore)));

        const linkedNet = wish ? wish.linked_net : 0;
        const linkedTrade = wish ? wish.linked_tradein : 0;
        const affordableCash = spendableNow >= totalPrice;
        const affordableLinked = spendableNow + linkedNet >= totalPrice;
        const affordableInstant = spendableNow + linkedTrade >= totalPrice;
        const affordablePipeline = spendableNow + pipelineTotal >= totalPrice;
        const suggestedOffer =
          sellerType === "Privat" && targetPrice > 0 && totalPrice > 0
            ? Math.round(Math.max(1, Math.min(targetPrice - shipping, totalPrice * 0.92)))
            : null;

        let verdictCode = "SKIP_OR_WAIT";
        let verdictLabel = "Abwarten / Zu teuer";
        let verdictReason = `Risiko-bereinigt ${Math.round(riskAdj)} € (vs. Ziel ${Math.round(targetPrice)} €). Auf günstigeres Angebot warten.`;

        if (["gekauft", "verworfen", "beendet"].includes(l.status)) {
          verdictCode = "ARCHIVED";
          verdictLabel = l.status.charAt(0).toUpperCase() + l.status.slice(1);
          verdictReason = "Bereits abgeschlossen oder verworfen.";
        } else if (shutterWarn) {
          verdictLabel = "Abwarten (Auslösungen)";
          verdictReason = `Auslösungen (${shutter.toLocaleString("de-DE")}) überschreiten dein Limit (${maxShutter.toLocaleString("de-DE")}).`;
        } else if (totalPrice <= targetPrice && dealScore >= 65) {
          if (affordableCash) {
            verdictCode = "BUY_NOW";
            verdictLabel = "Jetzt kaufen";
            verdictReason = `${Math.round(Math.abs(diffTarget))} € unter Zielpreis (Score ${dealScore}/100) und sofort aus freiem Cash finanzierbar.`;
          } else if (affordableInstant) {
            verdictCode = "SELL_FIRST_THEN_BUY";
            verdictLabel = "Erst Ankauf / Verkaufen";
            verdictReason = `Top-Preis (${Math.round(totalPrice)} €), aber Cash reicht allein nicht. Durch Sofort-Ankauf der verknüpften Items direkt finanzierbar.`;
          } else if (affordableLinked || affordablePipeline) {
            const sub = findUnlockSubset(sellableItems, Math.max(0, totalPrice - spendableNow));
            const names = sub.length ? sub.slice(0, 2).map((s) => s.name).join(", ") : "geplante Verkäufe";
            verdictCode = "SELL_FIRST_THEN_BUY";
            verdictLabel = "Erst verkaufen, dann kaufen";
            verdictReason = `Preis ist stark (${diffMarketPct >= 0 ? "+" : ""}${diffMarketPct.toFixed(1)}% vs. Markt). Benötigt vorher Erlös aus: ${names}.`;
          } else {
            verdictCode = "WAIT_BUDGET";
            verdictLabel = "Budget noch nicht bereit";
            verdictReason = `Gutes Angebot, aber aktuell fehlen noch ${Math.round(totalPrice - spendableNow - pipelineTotal)} € trotz gesamter Verkaufs-Pipeline.`;
          }
        } else if (totalPrice <= targetPrice * 1.1 && sellerType === "Privat" && suggestedOffer) {
          verdictCode = "NEGOTIATE";
          verdictLabel = `Verhandeln → ${suggestedOffer} €`;
          verdictReason =
            diffTarget > 0
              ? `Nur +${Math.round(diffTarget)} € über Zielpreis. Ein Gegenangebot um ${suggestedOffer} € (+ Versand) macht den Deal attraktiv.`
              : `Preis im Zielkorridor, aber mäßiger Score (${dealScore}/100). Versuche auf ${suggestedOffer} € zu verhandeln.`;
        } else if (sellerType === "Händler" && riskAdj <= marketAvg * 1.03) {
          if (affordableCash || affordableLinked) {
            verdictCode = "BUY_IF_WARRANTY";
            verdictLabel = "Solider Händler-Preis";
            verdictReason = "Inklusive 12 Mon. Händler-Gewährleistung risiko-bereinigt günstiger als Privatangebote ohne Garantie.";
          } else {
            verdictCode = "SELL_FIRST_THEN_BUY";
            verdictLabel = "Händler-Referenz (erst verkaufen)";
            verdictReason = "Guter Händlerpreis mit Garantie — als Benchmark merken bis Verkäufe durch sind.";
          }
        }

        return {
          ...l,
          total_price: totalPrice,
          risk_adjusted_price: riskAdj,
          target_price: targetPrice,
          market_avg_price: marketAvg,
          observed_median: obsMedian,
          diff_vs_target: diffTarget,
          diff_vs_market_pct: diffMarketPct,
          deal_score: dealScore,
          suggested_offer: suggestedOffer,
          affordable_cash: affordableCash,
          affordable_with_linked: affordableLinked,
          affordable_with_instant_tradein: affordableInstant,
          verdict_code: verdictCode,
          verdict_label: verdictLabel,
          verdict_reason: verdictReason,
          wishlist_name: wish ? wish.name : null,
        };
      })
      .sort((a, b) => Number(a.verdict_code === "ARCHIVED") - Number(b.verdict_code === "ARCHIVED") || b.deal_score - a.deal_score);

    // 5. Seasonal & Actions
    const m = now.getMonth() + 1;
    const seasonal = {
      current_month: GERMAN_MONTHS[m],
      ...SEASONAL_PROFILES[m],
      upcoming: [1, 2, 3].map((off) => {
        const nm = ((m - 1 + off) % 12) + 1;
        return { month_name: GERMAN_MONTHS[nm], buy_rating: SEASONAL_PROFILES[nm].buy_rating, sell_rating: SEASONAL_PROFILES[nm].sell_rating };
      }),
    };

    const actions = [];
    for (const l of analyzedListings) {
      if (l.verdict_code === "BUY_NOW") {
        actions.push({
          type: "buy",
          priority: 1,
          badge: "JETZT KAUFEN",
          title: `${l.title} für ${Math.round(l.total_price)} € (${l.platform})`,
          detail: l.verdict_reason,
          impact_eur: Math.round(l.market_avg_price - l.total_price),
        });
      }
    }
    for (const it of invItems) {
      if (it.status === "geplant" || it.status === "inseriert") {
        if (it.recommended_channel === "Ankauf" && it.status === "geplant") {
          actions.push({
            type: "sell_fast",
            priority: 2,
            badge: "SOFORT-ANKAUF",
            title: `${it.name} direkt an Ankauf geben (~${Math.round(it.tradein_net)} €)`,
            detail: it.channel_reason,
            impact_eur: Math.round(it.tradein_net),
          });
        } else if (it.status === "geplant" && it.urgency_score >= 60) {
          actions.push({
            type: "sell_now",
            priority: 2,
            badge: "JETZT INSERIEREN",
            title: `${it.name} inserieren (~${Math.round(it.expected_net)} €)`,
            detail: `Ungenutzt/Auslaufmodell: ca. ${Math.round(it.monthly_loss_eur)} €/Monat Wertverlust bei Warten.`,
            impact_eur: Math.round(it.expected_net),
          });
        } else if (it.status === "inseriert" && it.days_listed >= 14) {
          actions.push({
            type: "price_adjust",
            priority: 3,
            badge: "PREIS PRÜFEN",
            title: `${it.name} seit ${it.days_listed} Tagen online`,
            detail: it.action_tip,
            impact_eur: Math.round(it.expected_net),
          });
        }
      }
    }
    const waitingDeal = analyzedListings.find((l) => l.verdict_code === "SELL_FIRST_THEN_BUY");
    if (waitingDeal) {
      actions.push({
        type: "sequence",
        priority: 2,
        badge: "REIHENFOLGE",
        title: `Deal wartet auf Verkauf: ${waitingDeal.title} (${Math.round(waitingDeal.total_price)} €)`,
        detail: waitingDeal.verdict_reason,
        impact_eur: Math.round(waitingDeal.market_avg_price - waitingDeal.total_price),
      });
    }
    if (wishItems.length && !wishItems[0].affordable_now && wishItems[0].unlock_subset.length) {
      const names = wishItems[0].unlock_subset.map((x) => x.name).join(" + ");
      actions.push({
        type: "unlock",
        priority: 3,
        badge: "UNLOCK-PFAD",
        title: `${wishItems[0].name} sofort freischalten`,
        detail: `Verkaufe ${names} → deckt die fehlenden ${Math.round(wishItems[0].gap_cash_only)} € direkt ab.`,
        impact_eur: Math.round(wishItems[0].gap_cash_only),
      });
    }
    actions.push({
      type: "seasonal",
      priority: 4,
      badge: `SAISON (${seasonal.current_month.toUpperCase()})`,
      title: `Kauf-Timing: ${seasonal.buy_rating} · Verkauf-Timing: ${seasonal.sell_rating}`,
      detail: `Kaufen: ${seasonal.buy_note} Verkaufen: ${seasonal.sell_note}`,
      impact_eur: 0,
    });
    actions.sort((a, b) => a.priority - b.priority);

    const watches = (store.watches || []).map((w) => ({
      ...w,
      platform_links: buildPlatformLinks(w.query, w.min_price, w.max_price),
    }));

    return {
      generated_at: isoNow(),
      settings,
      watches,
      price_history: store.price_history || [],
      alerts: (store.alerts || []).slice(0, 40),
      sold_comps: store.sold_comps || [],
      unread_alerts: (store.alerts || []).filter((a) => !a.is_read).length,
      budget: {
        current_budget: Math.round(currentBudget * 100) / 100,
        safety_buffer: Math.round(safetyBuffer * 100) / 100,
        spendable_now: Math.round(spendableNow * 100) / 100,
        monthly_savings: Math.round(simSavings * 100) / 100,
        pipeline_listed_net: Math.round(listedNetTotal * 100) / 100,
        pipeline_planned_net: Math.round(plannedNetTotal * 100) / 100,
        pipeline_total: pipelineTotal,
        instant_tradein_total: Math.round(instantTradeinTotal * 100) / 100,
        sold_realized_total: Math.round(soldRealizedTotal * 100) / 100,
        total_potential_spendable: Math.round((spendableNow + pipelineTotal) * 100) / 100,
      },
      inventory: invItems,
      wishlist: wishItems,
      cashflow,
      listings: analyzedListings,
      seasonal,
      actions,
    };
  }

  function localApi(rawUrl, options = {}) {
    const method = (options.method || "GET").toUpperCase();
    const body = options.body ? JSON.parse(options.body) : {};
    const urlObj = new URL(rawUrl, "http://localhost");
    const path = urlObj.pathname.replace(/^\./, "");
    const store = loadStore();
    const nextId = () => {
      store.nextId = (store.nextId || 100) + 1;
      return store.nextId;
    };

    if (method === "GET" && path === "/api/dashboard") {
      const qs = urlObj.searchParams;
      return runFullAnalysis(store, {
        sim_monthly_savings: qs.get("sim_monthly_savings") !== null && qs.get("sim_monthly_savings") !== "" ? num(qs.get("sim_monthly_savings")) : null,
        sim_private_discount_pct: num(qs.get("sim_private_discount_pct"), 0),
        sim_instant_tradein: qs.get("sim_instant_tradein") === "true",
      });
    }

    if (method === "GET" && path === "/api/export") {
      return {
        exported_at: isoNow(),
        settings: store.settings,
        inventory: store.inventory,
        wishlist: store.wishlist,
        watches: store.watches,
        listings: store.listings,
        sold_comps: store.sold_comps || [],
        price_history: store.price_history || [],
      };
    }

    if (method === "POST" && path === "/api/import") {
      const imported = buildStoreFromPayload(body, true);
      saveStore(imported, false);
      return { ok: true };
    }

    if (method === "POST" && path === "/api/parse-listing") {
      return parseListingText(body.text || "", store.wishlist);
    }

    if (method === "POST" && path === "/api/parse-listings-smart") {
      return parseBulkListingsText(body.text || "", store.wishlist);
    }

    if (method === "POST" && path === "/api/listings/bulk") {
      const list = Array.isArray(body.items) ? body.items : [];
      let created = 0;
      for (const item of list) {
        const id = nextId();
        const wish = store.wishlist.find((w) => w.id === num(item.wishlist_item_id));
        const priceVal = num(item.price);
        const shipVal = num(item.shipping);
        const total = priceVal + shipVal;
        const isAlert = wish && total <= num(wish.target_price) ? 1 : 0;
        store.listings.unshift({
          id,
          watch_id: item.watch_id ? num(item.watch_id) : null,
          wishlist_item_id: item.wishlist_item_id ? num(item.wishlist_item_id) : null,
          title: String(item.title || "Angebot").trim(),
          platform: item.platform || "Kleinanzeigen",
          seller_type: item.seller_type || (["MPB", "Calumet"].includes(item.platform) ? "Händler" : "Privat"),
          price: priceVal,
          shipping: shipVal,
          condition: item.condition || "Sehr gut",
          shutter_count: item.shutter_count ? num(item.shutter_count) : null,
          location: item.location || "",
          url: item.url || "",
          status: item.status || "neu",
          is_alert: isAlert,
          notes: item.notes || "",
          first_seen_at: isoNow(),
          last_seen_at: isoNow(),
        });
        store.price_history.push({
          id: nextId(),
          listing_id: id,
          wishlist_item_id: item.wishlist_item_id ? num(item.wishlist_item_id) : null,
          watch_id: null,
          price: priceVal,
          source: item.platform || "Kleinanzeigen",
          recorded_at: isoNow(),
        });
        if (isAlert) {
          store.alerts.unshift({
            id: nextId(),
            type: "new_deal",
            title: `Zielpreis-Treffer: ${item.title} (${Math.round(total)} €)`,
            message: `Neues Angebot auf ${item.platform || "Kleinanzeigen"} innerhalb deines Zielpreises.`,
            related_id: id,
            is_read: 0,
            created_at: isoNow(),
          });
        }
        created += 1;
      }
      saveStore(store);
      return { ok: true, count: created };
    }

    if (method === "POST" && path === "/api/settings") {
      store.settings = { ...store.settings, ...body };
      saveStore(store);
      return store.settings;
    }

    if (method === "POST" && path === "/api/demo/clear") {
      store.inventory = [];
      store.wishlist = [];
      store.watches = [];
      store.listings = [];
      store.price_history = [];
      store.sold_comps = [];
      store.alerts = [];
      store.settings = { ...store.settings, is_demo: false, current_budget: 0 };
      saveStore(store);
      return { ok: true };
    }

    if (method === "POST" && path === "/api/demo/reset") {
      const demo = createDemoStore();
      saveStore(demo, false);
      return { ok: true };
    }

    if (method === "POST" && path === "/api/inventory") {
      const id = nextId();
      const status = body.status || "geplant";
      store.inventory.unshift({
        id,
        name: body.name || "Unbenannt",
        brand: body.brand || "",
        category: body.category || "Kamera",
        condition: body.condition || "Sehr gut",
        purchase_price: num(body.purchase_price),
        estimated_private_price: num(body.estimated_private_price),
        estimated_tradein_price: num(body.estimated_tradein_price),
        sold_price: body.sold_price !== "" && body.sold_price != null ? num(body.sold_price) : null,
        selling_channel: body.selling_channel || "Unentschieden",
        status,
        usage_frequency: body.usage_frequency || "selten",
        is_legacy_model: body.is_legacy_model ? 1 : 0,
        expected_days_to_sell: num(body.expected_days_to_sell, 21),
        listed_at: status === "inseriert" ? isoNow() : null,
        sold_at: status === "verkauft" ? isoNow() : null,
        notes: body.notes || "",
        created_at: isoNow(),
      });
      saveStore(store);
      return { id };
    }

    if (method === "POST" && path === "/api/wishlist") {
      const id = nextId();
      store.wishlist.push({
        id,
        name: body.name || "Wunsch-Gear",
        brand: body.brand || "",
        category: body.category || "Kamera",
        priority: num(body.priority, 2),
        target_price: num(body.target_price),
        market_avg_price: num(body.market_avg_price),
        new_price: num(body.new_price),
        preferred_condition: body.preferred_condition || "Sehr gut",
        max_shutter_count: body.max_shutter_count !== "" && body.max_shutter_count != null ? num(body.max_shutter_count) : null,
        financing_months: Math.max(0, Math.round(num(body.financing_months, 0))),
        dealer_price: num(body.dealer_price, 0),
        linked_inventory_ids: Array.isArray(body.linked_inventory_ids) ? body.linked_inventory_ids.map(Number) : [],
        status: body.status || "aktiv",
        notes: body.notes || "",
        created_at: isoNow(),
      });
      if (body.auto_create_watch !== false) {
        store.watches.unshift({
          id: nextId(),
          wishlist_item_id: id,
          query: body.name || "",
          platform: "Alle",
          feed_url: "",
          max_price: num(body.target_price) * 1.05,
          min_price: Math.max(50, num(body.target_price) * 0.5),
          exclude_keywords: "defekt, bastler, ovp, karton",
          active: 1,
          last_status: "neu",
          last_message: "Suchprofil bereit (1-Klick-Links nutzen)",
          created_at: isoNow(),
        });
      }
      saveStore(store);
      return { id };
    }

    if (method === "POST" && path === "/api/watches") {
      const id = nextId();
      store.watches.unshift({
        id,
        wishlist_item_id: body.wishlist_item_id ? num(body.wishlist_item_id) : null,
        query: String(body.query || "").trim(),
        platform: body.platform || "Alle",
        feed_url: String(body.feed_url || "").trim(),
        max_price: body.max_price !== "" && body.max_price != null ? num(body.max_price) : null,
        min_price: num(body.min_price, 50),
        exclude_keywords: body.exclude_keywords || "defekt, bastler, ovp, karton",
        active: body.active !== false ? 1 : 0,
        last_status: "manual",
        last_message: "1-Klick-Suchlinks bereit",
        created_at: isoNow(),
      });
      saveStore(store);
      return { id };
    }

    if (method === "POST" && (path === "/api/watches/check-all" || /^\/api\/watches\/\d+\/check$/.test(path))) {
      return {
        ok: true,
        checked: store.watches.length,
        message: "Bitte 1-Klick-Suchlinks oder Quick-Import nutzen.",
      };
    }

    if (method === "POST" && path === "/api/listings") {
      const id = nextId();
      const wish = store.wishlist.find((w) => w.id === num(body.wishlist_item_id));
      const total = num(body.price) + num(body.shipping);
      const isAlert = wish && total <= num(wish.target_price) ? 1 : 0;
      store.listings.unshift({
        id,
        watch_id: body.watch_id ? num(body.watch_id) : null,
        wishlist_item_id: body.wishlist_item_id ? num(body.wishlist_item_id) : null,
        title: String(body.title || "Angebot").trim(),
        platform: body.platform || "Kleinanzeigen",
        seller_type: body.seller_type || (["MPB", "Calumet"].includes(body.platform) ? "Händler" : "Privat"),
        price: num(body.price),
        shipping: num(body.shipping),
        condition: body.condition || "Sehr gut",
        shutter_count: body.shutter_count ? num(body.shutter_count) : null,
        location: body.location || "",
        url: body.url || "",
        status: body.status || "neu",
        is_alert: isAlert,
        notes: body.notes || "",
        first_seen_at: isoNow(),
        last_seen_at: isoNow(),
      });
      store.price_history.push({
        id: nextId(),
        listing_id: id,
        wishlist_item_id: body.wishlist_item_id ? num(body.wishlist_item_id) : null,
        watch_id: body.watch_id ? num(body.watch_id) : null,
        price: num(body.price),
        source: body.platform || "Kleinanzeigen",
        recorded_at: isoNow(),
      });
      if (isAlert) {
        store.alerts.unshift({
          id: nextId(),
          type: "new_deal",
          title: `Zielpreis-Treffer: ${body.title} (${Math.round(total)} €)`,
          message: `Neues Angebot auf ${body.platform || "Kleinanzeigen"} innerhalb deines Zielpreises.`,
          related_id: id,
          is_read: 0,
          created_at: isoNow(),
        });
      }
      saveStore(store);
      return { id, created: true };
    }

    if (method === "POST" && path === "/api/ebay-sold/import") {
      const targetType = body.target_type || "wishlist";
      const targetId = body.target_id != null ? num(body.target_id) : null;
      const parsedItems = parseEbaySoldText(body.text || "", body.min_price, body.exclude_keywords);
      if (body.replace_existing && targetId !== null && parsedItems.length) {
        store.sold_comps = (store.sold_comps || []).filter(
          (c) => !(c.target_type === targetType && c.target_id === targetId)
        );
      }
      for (const it of parsedItems) {
        store.sold_comps.unshift({
          id: nextId(),
          target_type: targetType,
          target_id: targetId,
          query: body.query || "eBay Verkauft Import",
          ...it,
          included: 1,
          created_at: isoNow(),
        });
      }
      saveStore(store);
      return { ok: true, count: parsedItems.length, stats: summarizeSoldComps(parsedItems), items: parsedItems };
    }

    if (method === "POST" && path === "/api/alerts/read-all") {
      store.alerts.forEach((a) => { a.is_read = 1; });
      saveStore(store);
      return { ok: true };
    }

    const match = path.match(/^\/api\/([a-z-]+)\/(\d+)$/);
    if (match) {
      const [, resource, idStr] = match;
      const id = Number(idStr);
      const colMap = {
        inventory: "inventory",
        wishlist: "wishlist",
        watches: "watches",
        listings: "listings",
        alerts: "alerts",
        "sold-comps": "sold_comps",
      };
      const key = colMap[resource];
      if (!key) throw new Error("Unbekannte Ressource");

      if (method === "DELETE") {
        store[key] = (store[key] || []).filter((x) => x.id !== id);
        saveStore(store);
        return { ok: true };
      }

      if (method === "PUT" || method === "PATCH") {
        const idx = (store[key] || []).findIndex((x) => x.id === id);
        if (idx === -1) throw new Error("Nicht gefunden");
        const existing = store[key][idx];

        if (resource === "inventory") {
          const newStatus = body.status || existing.status;
          const soldPrice = body.sold_price !== "" && body.sold_price != null ? num(body.sold_price) : existing.sold_price;
          store.inventory[idx] = {
            ...existing,
            ...body,
            purchase_price: num(body.purchase_price ?? existing.purchase_price),
            estimated_private_price: num("estimated_private_price" in body ? body.estimated_private_price : existing.estimated_private_price),
            estimated_tradein_price: num("estimated_tradein_price" in body ? body.estimated_tradein_price : existing.estimated_tradein_price),
            sold_price: soldPrice,
            is_legacy_model: ("is_legacy_model" in body ? body.is_legacy_model : existing.is_legacy_model) ? 1 : 0,
            expected_days_to_sell: num(body.expected_days_to_sell ?? existing.expected_days_to_sell, 21),
            listed_at: newStatus === "inseriert" && !existing.listed_at ? isoNow() : existing.listed_at,
            sold_at: newStatus === "verkauft" && !existing.sold_at ? isoNow() : existing.sold_at,
          };
          if (body.add_to_budget && newStatus === "verkauft" && soldPrice) {
            store.settings.current_budget = Math.round((num(store.settings.current_budget) + soldPrice) * 100) / 100;
          }
        } else if (resource === "wishlist") {
          const newStatus = body.status || existing.status;
          const purchasedPrice = body.purchased_price !== "" && body.purchased_price != null ? num(body.purchased_price) : existing.purchased_price;
          store.wishlist[idx] = {
            ...existing,
            ...body,
            priority: num(body.priority ?? existing.priority, 2),
            target_price: num(body.target_price ?? existing.target_price),
            market_avg_price: num("market_avg_price" in body ? body.market_avg_price : existing.market_avg_price),
            new_price: num(body.new_price ?? existing.new_price),
            financing_months: Math.max(0, Math.round(num("financing_months" in body ? body.financing_months : existing.financing_months, 0))),
            dealer_price: num("dealer_price" in body ? body.dealer_price : existing.dealer_price, 0),
            max_shutter_count:
              "max_shutter_count" in body
                ? body.max_shutter_count !== "" && body.max_shutter_count != null
                  ? num(body.max_shutter_count)
                  : null
                : existing.max_shutter_count,
            purchased_price: purchasedPrice,
            purchased_at: newStatus === "gekauft" && !existing.purchased_at ? isoNow() : existing.purchased_at,
          };
          if (body.deduct_from_budget && newStatus === "gekauft" && purchasedPrice) {
            store.settings.current_budget = Math.max(0, Math.round((num(store.settings.current_budget) - purchasedPrice) * 100) / 100);
          }
        } else if (resource === "listings") {
          const newPrice = num(body.price ?? existing.price);
          const oldPrice = num(existing.price);
          store.listings[idx] = { ...existing, ...body, price: newPrice, shipping: num(body.shipping ?? existing.shipping), last_seen_at: isoNow() };
          if (Math.abs(newPrice - oldPrice) >= 1) {
            store.price_history.push({
              id: nextId(),
              listing_id: id,
              wishlist_item_id: existing.wishlist_item_id,
              watch_id: existing.watch_id,
              price: newPrice,
              source: body.platform || existing.platform,
              recorded_at: isoNow(),
            });
            if (newPrice < oldPrice) {
              store.alerts.unshift({
                id: nextId(),
                type: "price_drop",
                title: `Preissturz (-${Math.round(oldPrice - newPrice)} €): ${existing.title}`,
                message: `Preis aktualisiert von ${Math.round(oldPrice)} € auf ${Math.round(newPrice)} €.`,
                related_id: id,
                is_read: 0,
                created_at: isoNow(),
              });
            }
          }
        } else if (resource === "sold-comps") {
          store.sold_comps[idx] = { ...existing, included: body.included ? 1 : 0 };
        } else {
          store[key][idx] = { ...existing, ...body };
        }
        saveStore(store);
        return { ok: true };
      }
    }

    throw new Error(`Endpoint nicht unterstützt: ${method} ${path}`);
  }

  global.GearRadarLocalApi = localApi;
})(typeof window !== "undefined" ? window : globalThis);
