/* AI Expat job board: search, filters, sorting and saved jobs.
   Runs entirely in the browser on data/board.json (rebuilt daily). */
(function () {
  "use strict";

  var cfg = window.AIEXPAT || { base: "", data: "data/board.json" };
  var PAGE = 36;
  var SAVED_KEY = "aiexpat.saved";
  var PAY_STEPS = [25, 50, 75, 100, 150];

  var $ = function (id) { return document.getElementById(id); };
  var grid = $("grid"), countEl = $("count"), moreBtn = $("more"), emptyEl = $("empty");
  var groupsEl = $("filter-groups"), chipsEl = $("active-chips"), sortEl = $("sort"), qEl = $("q");
  var filtersEl = $("filters"), scrim = $("scrim");

  var data = null;
  var names = { platform: {}, category: {}, level: {}, country: {}, duration: {}, hours: {}, payType: {} };
  var regionOf = {};
  var shown = PAGE;

  // Filter state. Multi-select groups are arrays; everything is mirrored in the URL.
  var state = {
    q: "", view: "all", sort: "new",
    category: [], level: [], platform: [], payType: [], hours: [], duration: [],
    minPay: 0, country: "", unstated: true
  };
  var MULTI = ["category", "level", "platform", "payType", "hours", "duration"];
  var URL_KEYS = { category: "cat", level: "level", platform: "platform", payType: "paytype", hours: "hours", duration: "length" };

  // ---- saved jobs -----------------------------------------------------------
  var saved = (function () {
    try { return JSON.parse(localStorage.getItem(SAVED_KEY) || "[]"); } catch (e) { return []; }
  })();
  function persistSaved() {
    try { localStorage.setItem(SAVED_KEY, JSON.stringify(saved)); } catch (e) { /* private mode */ }
  }
  function isSaved(id) { return saved.indexOf(id) !== -1; }
  function paintSaved() {
    $("saved-count").textContent = saved.length;
    Array.prototype.forEach.call(document.querySelectorAll("[data-save]"), function (btn) {
      btn.setAttribute("aria-pressed", isSaved(btn.getAttribute("data-save")) ? "true" : "false");
    });
  }

  // ---- helpers --------------------------------------------------------------
  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (ch) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch];
    });
  }
  function icon(name) { return '<svg class="ic" aria-hidden="true"><use href="#i-' + name + '"/></svg>'; }
  function niceDate(iso) {
    if (!iso) return "";
    var parts = iso.split("-");
    var months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
    return parseInt(parts[2], 10) + " " + months[parseInt(parts[1], 10) - 1] + " " + parts[0];
  }
  function openTo(job) {
    if (job.w) return "Worldwide";
    if (job.lt) return job.lt;
    if ((job.ln || "").toLowerCase() === "remote") return "Remote, countries not stated";
    return "Not stated";
  }
  function hasLocation(job) { return job.w || job.cc.length || job.rg.length; }
  function payHigh(job) { return job.px != null ? job.px : job.pn; }
  function payLow(job) { return job.pn != null ? job.pn : job.px; }

  // Must stay in step with the job_card macro in templates/_macros.html.
  function cardHtml(job) {
    var href = cfg.base + "/jobs/" + job.i + "/";
    var platform = names.platform[job.p] || job.p;
    return '<article class="card" data-id="' + esc(job.i) + '">' +
      '<header class="card-head">' +
        '<span class="mono" aria-hidden="true">' + esc(platform.charAt(0).toUpperCase()) + "</span>" +
        '<div class="card-title"><h3><a href="' + esc(href) + '">' + esc(job.t) + "</a></h3>" +
          '<p class="card-sub"><a href="' + esc(cfg.base + "/platforms/" + job.p + "/") + '">' + esc(platform) +
          '</a><span aria-hidden="true"> · </span>' + esc(names.category[job.c] || "Other") + "</p></div>" +
        '<button class="save" type="button" data-save="' + esc(job.i) + '" aria-pressed="' + (isSaved(job.i) ? "true" : "false") +
          '" aria-label="Save job: ' + esc(job.t) + '">' + icon("star") + "</button>" +
      "</header>" +
      '<div class="card-pay"><span class="pay' + (job.pt ? "" : " pay-none") + '">' + esc(job.pt || "Pay not stated") + "</span>" +
        '<span class="chip chip-' + esc(job.l) + '">' + esc(names.level[job.l] || "") + "</span></div>" +
      '<dl class="facts">' +
        "<div><dt>" + icon("globe") + "Open to</dt><dd>" + esc(openTo(job)) + "</dd></div>" +
        "<div><dt>" + icon("hourglass") + "Project length</dt><dd>" + esc(job.dt || "Not stated") + "</dd></div>" +
        "<div><dt>" + icon("clock") + "Hours per week</dt><dd>" + esc(job.ht || "Not stated") + "</dd></div>" +
      "</dl>" +
      '<p class="card-summary">' + esc(job.s) + "</p>" +
      '<footer class="card-foot"><a class="btn btn-ghost btn-sm" href="' + esc(href) + '">View job</a>' +
        '<span class="when">' + (job.d ? (job.fs ? "Added " : "Posted ") + esc(niceDate(job.d)) : "") + "</span></footer>" +
    "</article>";
  }

  // ---- matching -------------------------------------------------------------
  var tests = {
    q: function (job) {
      if (!state.q) return true;
      var words = state.q.toLowerCase().split(/\s+/).filter(Boolean);
      for (var i = 0; i < words.length; i++) { if (job._text.indexOf(words[i]) === -1) return false; }
      return true;
    },
    view: function (job) { return state.view !== "saved" || isSaved(job.i); },
    category: function (job) { return !state.category.length || state.category.indexOf(job.c) !== -1; },
    level: function (job) { return !state.level.length || state.level.indexOf(job.l) !== -1; },
    platform: function (job) { return !state.platform.length || state.platform.indexOf(job.p) !== -1; },
    payType: function (job) { return !state.payType.length || state.payType.indexOf(job.pu) !== -1; },
    hours: function (job) { return !state.hours.length || state.hours.indexOf(job.hb) !== -1; },
    duration: function (job) { return !state.duration.length || state.duration.indexOf(job.db) !== -1; },
    minPay: function (job) { return !state.minPay || (job.pu === "hr" && payHigh(job) >= state.minPay); },
    country: function (job) {
      if (!state.country) return true;
      if (job.w) return true;
      if (job.cc.indexOf(state.country) !== -1) return true;
      if (job.rg.length && job.rg.indexOf(regionOf[state.country]) !== -1) return true;
      return state.unstated && !hasLocation(job);
    }
  };
  var TEST_KEYS = Object.keys(tests);

  function matches(job, skip) {
    for (var i = 0; i < TEST_KEYS.length; i++) {
      if (TEST_KEYS[i] !== skip && !tests[TEST_KEYS[i]](job)) return false;
    }
    return true;
  }

  function sortJobs(list) {
    var rank = { hr: 3, task: 2, fixed: 1 };
    if (state.sort === "new") {
      return list.sort(function (a, b) { return a.d < b.d ? 1 : a.d > b.d ? -1 : a._n - b._n; });
    }
    var desc = state.sort === "pay-desc";
    return list.sort(function (a, b) {
      // Hourly roles first (they are comparable), then per-task, then one-time; unstated pay last.
      var ra = a.pt ? (rank[a.pu] || 1) : 0, rb = b.pt ? (rank[b.pu] || 1) : 0;
      if (ra !== rb) return rb - ra;
      var va = desc ? payHigh(a) : payLow(a), vb = desc ? payHigh(b) : payLow(b);
      if (va !== vb) return desc ? vb - va : va - vb;
      return a._n - b._n;
    });
  }

  // ---- filter panel ---------------------------------------------------------
  function optionRow(group, id, label, count, type) {
    var checked = type === "radio" ? String(state[group]) === String(id) : state[group].indexOf(id) !== -1;
    return '<label class="opt' + (count === 0 && !checked ? " is-zero" : "") + '">' +
      '<input type="' + type + '" name="f-' + group + '" data-group="' + group + '" value="' + esc(id) + '"' + (checked ? " checked" : "") + ">" +
      '<span class="opt-name">' + esc(label) + "</span>" +
      (count == null ? "" : '<span class="opt-n">' + count.toLocaleString() + "</span>") + "</label>";
  }
  function groupHtml(key, title, body, open) {
    return '<details class="fgroup" data-key="' + key + '"' + (open ? " open" : "") + "><summary>" + esc(title) + icon("chev") +
      '</summary><div class="fbody">' + body + "</div></details>";
  }
  function tally(group, field) {
    var counts = {};
    for (var i = 0; i < data.jobs.length; i++) {
      var job = data.jobs[i];
      if (!matches(job, group)) continue;
      var key = job[field];
      if (key != null) counts[key] = (counts[key] || 0) + 1;
    }
    return counts;
  }

  var openGroups = { category: true, level: true, minPay: true, country: true };

  function renderFilters() {
    Array.prototype.forEach.call(groupsEl.querySelectorAll("details"), function (d) {
      openGroups[d.getAttribute("data-key")] = d.open;
    });
    var html = "", counts, i;

    counts = tally("category", "c");
    html += groupHtml("category", "Category", data.categories.map(function (c) {
      return optionRow("category", c.id, c.name, counts[c.id] || 0, "checkbox");
    }).join(""), openGroups.category);

    counts = tally("level", "l");
    html += groupHtml("level", "Experience", data.levels.map(function (l) {
      return optionRow("level", l.id, l.name, counts[l.id] || 0, "checkbox");
    }).join(""), openGroups.level);

    var payBody = optionRow("minPay", 0, "Any pay", null, "radio");
    for (i = 0; i < PAY_STEPS.length; i++) {
      var n = 0;
      for (var j = 0; j < data.jobs.length; j++) {
        var job = data.jobs[j];
        if (job.pu === "hr" && payHigh(job) >= PAY_STEPS[i] && matches(job, "minPay")) n++;
      }
      payBody += optionRow("minPay", PAY_STEPS[i], "$" + PAY_STEPS[i] + "+ per hour", n, "radio");
    }
    html += groupHtml("minPay", "Pay rate", payBody + '<p class="fnote">Counts hourly roles whose top rate reaches the amount.</p>', openGroups.minPay);

    var countryCounts = {};
    for (i = 0; i < data.jobs.length; i++) {
      var cj = data.jobs[i];
      if (!matches(cj, "country")) continue;
      for (var k = 0; k < cj.cc.length; k++) countryCounts[cj.cc[k]] = (countryCounts[cj.cc[k]] || 0) + 1;
    }
    var select = '<select class="fselect" id="f-country" aria-label="Country you live in"><option value="">Any country</option>' +
      data.countries.map(function (c) {
        return '<option value="' + c.id + '"' + (state.country === c.id ? " selected" : "") + ">" + esc(c.name) + "</option>";
      }).join("") + "</select>";
    select += '<label class="opt"><input type="checkbox" id="f-unstated"' + (state.unstated ? " checked" : "") +
      '><span class="opt-name">Include jobs that don\'t state a location</span></label>' +
      '<p class="fnote">Pick where you live to see roles open to that country, its region, or worldwide.</p>';
    html += groupHtml("country", "Open to", select, openGroups.country);

    counts = tally("hours", "hb");
    html += groupHtml("hours", "Hours per week", data.hours.map(function (h) {
      return optionRow("hours", h.id, h.name, counts[h.id] || 0, "checkbox");
    }).join(""), openGroups.hours);

    counts = tally("duration", "db");
    html += groupHtml("duration", "Project length", data.durations.map(function (d) {
      return optionRow("duration", d.id, d.name, counts[d.id] || 0, "checkbox");
    }).join(""), openGroups.duration);

    counts = tally("payType", "pu");
    html += groupHtml("payType", "Pay type", data.payTypes.map(function (p) {
      return optionRow("payType", p.id, p.name, counts[p.id] || 0, "checkbox");
    }).join(""), openGroups.payType);

    counts = tally("platform", "p");
    html += groupHtml("platform", "Platform", data.platforms.map(function (p) {
      return optionRow("platform", p.id, p.name, counts[p.id] || 0, "checkbox");
    }).join(""), openGroups.platform);

    groupsEl.innerHTML = html;
  }

  function activeChips() {
    var chips = [];
    MULTI.forEach(function (group) {
      state[group].forEach(function (id) {
        chips.push({ label: names[group][id] || id, group: group, id: id });
      });
    });
    if (state.minPay) chips.push({ label: "$" + state.minPay + "+ per hour", group: "minPay" });
    if (state.country) chips.push({ label: "Open to " + (names.country[state.country] || state.country), group: "country" });
    if (state.q) chips.push({ label: "“" + state.q + "”", group: "q" });
    return chips;
  }

  // ---- render ---------------------------------------------------------------
  var current = [];

  function render(keepPage) {
    if (!keepPage) shown = PAGE;
    current = sortJobs(data.jobs.filter(function (job) { return matches(job); }));
    var total = current.length;
    grid.innerHTML = current.slice(0, shown).map(cardHtml).join("");
    grid.hidden = total === 0;
    emptyEl.hidden = total !== 0;
    if (total === 0) {
      emptyEl.querySelector("h3").textContent = state.view === "saved" && !saved.length ? "No saved jobs yet" : "No jobs match those filters";
      emptyEl.querySelector("p").textContent = state.view === "saved" && !saved.length
        ? "Tap the star on any job to keep it here. Saved jobs stay in this browser."
        : "Try removing a filter or two. New roles are added every day.";
    }
    moreBtn.hidden = shown >= total;
    if (!moreBtn.hidden) moreBtn.textContent = "Show more jobs (" + (total - shown).toLocaleString() + " left)";
    countEl.innerHTML = "<strong>" + total.toLocaleString() + "</strong> " + (total === 1 ? "job" : "jobs") +
      (state.view === "saved" ? " saved" : total === data.jobs.length ? " open today" : " match your filters");

    var chips = activeChips();
    chipsEl.innerHTML = chips.map(function (chip, index) {
      return '<button type="button" class="achip" data-chip="' + index + '" aria-label="Remove filter: ' + esc(chip.label) + '">' +
        esc(chip.label) + icon("x") + "</button>";
    }).join("");
    chipsEl._chips = chips;
    $("clear-all").hidden = chips.length === 0;
    var activeCount = $("active-count");
    activeCount.hidden = chips.length === 0;
    activeCount.textContent = chips.length;

    renderFilters();
    writeUrl();
  }

  // ---- URL ------------------------------------------------------------------
  function readUrl() {
    var params = new URLSearchParams(location.search);
    state.q = params.get("q") || "";
    state.sort = ["new", "pay-desc", "pay-asc"].indexOf(params.get("sort")) !== -1 ? params.get("sort") : "new";
    state.view = params.get("view") === "saved" ? "saved" : "all";
    MULTI.forEach(function (group) {
      var raw = params.get(URL_KEYS[group]);
      state[group] = raw ? raw.split(",").filter(function (id) { return names[group][id]; }) : [];
    });
    var pay = parseInt(params.get("minpay"), 10);
    state.minPay = PAY_STEPS.indexOf(pay) !== -1 ? pay : 0;
    state.country = names.country[params.get("country")] ? params.get("country") : "";
    state.unstated = params.get("unstated") !== "0";
  }
  function writeUrl() {
    var params = new URLSearchParams();
    if (state.q) params.set("q", state.q);
    if (state.sort !== "new") params.set("sort", state.sort);
    if (state.view === "saved") params.set("view", "saved");
    MULTI.forEach(function (group) { if (state[group].length) params.set(URL_KEYS[group], state[group].join(",")); });
    if (state.minPay) params.set("minpay", state.minPay);
    if (state.country) params.set("country", state.country);
    if (state.country && !state.unstated) params.set("unstated", "0");
    var query = params.toString();
    history.replaceState(null, "", location.pathname + (query ? "?" + query : "") + location.hash);
  }
  function syncControls() {
    qEl.value = state.q;
    sortEl.value = state.sort;
    Array.prototype.forEach.call(document.querySelectorAll(".tab"), function (tab) {
      var on = tab.getAttribute("data-view") === state.view;
      tab.classList.toggle("is-on", on);
      tab.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }
  function clearAll() {
    MULTI.forEach(function (group) { state[group] = []; });
    state.q = ""; state.minPay = 0; state.country = ""; state.unstated = true;
    syncControls();
    render();
  }

  // ---- events ---------------------------------------------------------------
  function bind() {
    groupsEl.addEventListener("change", function (event) {
      var el = event.target;
      if (el.id === "f-country") { state.country = el.value; return render(); }
      if (el.id === "f-unstated") { state.unstated = el.checked; return render(); }
      var group = el.getAttribute("data-group");
      if (!group) return;
      if (group === "minPay") { state.minPay = parseInt(el.value, 10) || 0; return render(); }
      var list = state[group], at = list.indexOf(el.value);
      if (el.checked && at === -1) list.push(el.value);
      if (!el.checked && at !== -1) list.splice(at, 1);
      render();
      var again = groupsEl.querySelector('input[data-group="' + group + '"][value="' + el.value + '"]');
      if (again) again.focus();
    });
    chipsEl.addEventListener("click", function (event) {
      var btn = event.target.closest("[data-chip]");
      if (!btn) return;
      var chip = chipsEl._chips[parseInt(btn.getAttribute("data-chip"), 10)];
      if (chip.group === "minPay") state.minPay = 0;
      else if (chip.group === "country") state.country = "";
      else if (chip.group === "q") { state.q = ""; qEl.value = ""; }
      else state[chip.group] = state[chip.group].filter(function (id) { return id !== chip.id; });
      render();
    });
    var timer;
    qEl.addEventListener("input", function () {
      clearTimeout(timer);
      timer = setTimeout(function () { state.q = qEl.value.trim(); render(); }, 140);
    });
    sortEl.addEventListener("change", function () { state.sort = sortEl.value; render(); });
    moreBtn.addEventListener("click", function () {
      var from = shown;
      shown += PAGE;
      grid.insertAdjacentHTML("beforeend", current.slice(from, shown).map(cardHtml).join(""));
      moreBtn.hidden = shown >= current.length;
      if (!moreBtn.hidden) moreBtn.textContent = "Show more jobs (" + (current.length - shown).toLocaleString() + " left)";
      var next = grid.children[from];
      if (next) { var link = next.querySelector("h3 a"); if (link) link.focus({ preventScroll: true }); }
    });
    $("clear-all").addEventListener("click", clearAll);
    $("empty-clear").addEventListener("click", function () { state.view = "all"; clearAll(); });
    Array.prototype.forEach.call(document.querySelectorAll(".tab"), function (tab) {
      tab.addEventListener("click", function () { state.view = tab.getAttribute("data-view"); syncControls(); render(); });
    });
    document.addEventListener("click", function (event) {
      var btn = event.target.closest("[data-save]");
      if (!btn) return;
      var id = btn.getAttribute("data-save"), at = saved.indexOf(id);
      if (at === -1) saved.push(id); else saved.splice(at, 1);
      persistSaved();
      paintSaved();
      if (state.view === "saved" && data) render(true);
    });

    function drawer(open) {
      filtersEl.classList.toggle("is-open", open);
      scrim.hidden = !open;
      document.body.style.overflow = open ? "hidden" : "";
      if (open) $("filters-close").focus(); else $("filters-open").focus();
    }
    $("filters-open").addEventListener("click", function () { drawer(true); });
    $("filters-close").addEventListener("click", function () { drawer(false); });
    scrim.addEventListener("click", function () { drawer(false); });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && filtersEl.classList.contains("is-open")) drawer(false);
    });
  }

  // ---- start ----------------------------------------------------------------
  paintSaved();
  bind();
  fetch(cfg.data).then(function (response) {
    if (!response.ok) throw new Error("HTTP " + response.status);
    return response.json();
  }).then(function (json) {
    data = json;
    [["platform", data.platforms], ["category", data.categories], ["level", data.levels], ["country", data.countries],
     ["duration", data.durations], ["hours", data.hours], ["payType", data.payTypes]].forEach(function (pair) {
      pair[1].forEach(function (item) { names[pair[0]][item.id] = item.name; });
    });
    data.countries.forEach(function (c) { regionOf[c.id] = c.region; });
    // Jobs that list a region but none of its countries still need the region lookup for every country.
    data.jobs.forEach(function (job, index) {
      job._n = index;
      job._text = (job.t + " " + (names.platform[job.p] || "") + " " + (names.category[job.c] || "") + " " + job.s + " " + job.lt).toLowerCase();
    });
    // Saved jobs that have since closed are dropped quietly.
    var live = {};
    data.jobs.forEach(function (job) { live[job.i] = true; });
    var before = saved.length;
    saved = saved.filter(function (id) { return live[id]; });
    if (saved.length !== before) persistSaved();
    readUrl();
    syncControls();
    render();
    paintSaved();
  }).catch(function (error) {
    groupsEl.innerHTML = '<p class="filters-loading">Filters could not be loaded. Reload the page to try again.</p>';
    if (window.console) console.error("AI Expat board:", error);
  });
})();
