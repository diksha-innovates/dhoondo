(function () {
  "use strict";

  // ------------------------------------------------------------------
  // Static lookups (kept in sync with app/topics.py)
  // ------------------------------------------------------------------
  var TOPIC_EMOJI = {
    "Weight loss": "🔥", "Workouts": "🏋️", "Healthy eating": "🥗", "Recipes": "🍳",
    "Sleep & wellness": "😴", "Travel": "✈️", "Money & investing": "💰",
    "Career & jobs": "💼", "Coding & tech": "💻", "AI tools": "🤖",
    "Study & productivity": "📚", "Fashion & style": "👗", "Skincare & grooming": "🧴",
    "Home & DIY": "🏠", "Business & startups": "🚀", "Fun & memes": "😂",
    "Music & dance": "🎵"
  };

  var TOPIC_TINT = {
    "Weight loss": "#FFE1CC", "Workouts": "#FFD9E4", "Healthy eating": "#DDF5D9",
    "Recipes": "#FFF0C2", "Sleep & wellness": "#DCE9FF", "Travel": "#CFF2EE",
    "Money & investing": "#E3F7C8", "Career & jobs": "#E6E0FF", "Coding & tech": "#D8E4F5",
    "AI tools": "#EBD9FF", "Study & productivity": "#FCE7C8", "Fashion & style": "#FFD6F0",
    "Skincare & grooming": "#FFE6DE", "Home & DIY": "#E8EFD6", "Business & startups": "#FFE9B0",
    "Fun & memes": "#FFF5A8", "Music & dance": "#F5DDFF"
  };
  var DEFAULT_TINT = "#EDE8FF";

  var PLACEHOLDERS = [
    "that diet reel I saved…", "the HIIT reel I reposted", "cheap thailand trip",
    "resume template", "paneer recipe", "chatgpt prompts", "exam stress"
  ];

  var DEMO_WS = "demo";

  // ------------------------------------------------------------------
  // Workspace identity
  // ------------------------------------------------------------------
  function randomId() {
    if (window.crypto && window.crypto.randomUUID) return window.crypto.randomUUID();
    return "ws-" + Math.random().toString(36).slice(2) + Date.now().toString(36);
  }

  function myWorkspaceId() {
    var id = localStorage.getItem("dhoondo.workspace");
    if (!id) {
      id = randomId();
      localStorage.setItem("dhoondo.workspace", id);
    }
    return id;
  }

  // ------------------------------------------------------------------
  // Tiny fetch wrapper
  // ------------------------------------------------------------------
  async function api(path, opts) {
    opts = opts || {};
    var headers = Object.assign({}, opts.headers || {}, { "X-Workspace": state.workspaceId() });
    var res = await fetch(path, Object.assign({}, opts, { headers: headers }));
    if (res.status === 204) return null;
    var body = null;
    try { body = await res.json(); } catch (e) { body = null; }
    if (!res.ok) {
      var message = (body && body.detail) || "Something went wrong. Try again.";
      throw new Error(message);
    }
    return body;
  }

  // ------------------------------------------------------------------
  // State
  // ------------------------------------------------------------------
  var state = {
    lib: "demo",
    q: "",
    topic: null,
    source: null,
    stats: null,
    workspaceId: function () {
      return this.lib === "demo" ? DEMO_WS : myWorkspaceId();
    }
  };

  function readStateFromUrl() {
    var params = new URLSearchParams(window.location.search);
    var lib = params.get("library");
    if (lib === "demo" || lib === "mine") {
      state.lib = lib;
    } else {
      state.lib = localStorage.getItem("dhoondo.library") || "demo";
    }
    state.q = params.get("q") || "";
    var show = params.get("show");
    state.source = (show === "saved" || show === "reposted") ? show : null;
  }

  function writeStateToUrl() {
    var params = new URLSearchParams();
    if (state.lib !== "demo") params.set("library", state.lib);
    if (state.q) params.set("q", state.q);
    if (state.source) params.set("show", state.source);
    var query = params.toString();
    var url = window.location.pathname + (query ? "?" + query : "");
    window.history.replaceState(null, "", url);
    localStorage.setItem("dhoondo.library", state.lib);
  }

  // ------------------------------------------------------------------
  // DOM refs
  // ------------------------------------------------------------------
  var el = {
    tabDemo: document.getElementById("tab-demo"),
    tabMine: document.getElementById("tab-mine"),
    searchForm: document.getElementById("search-form"),
    searchInput: document.getElementById("search-input"),
    libraryNote: document.getElementById("library-note"),
    sources: document.getElementById("sources"),
    topics: document.getElementById("topics"),
    resultsHeading: document.getElementById("results-heading"),
    grid: document.getElementById("grid"),
    emptyState: document.getElementById("empty-state"),
    onboarding: document.getElementById("onboarding"),
    dropZone: document.getElementById("drop-zone"),
    importInput: document.getElementById("import-input"),
    importSource: document.getElementById("import-source"),
    mineActions: document.getElementById("mine-actions"),
    btnAddReel: document.getElementById("btn-add-reel"),
    importMoreInput: document.getElementById("import-more-input"),
    btnDeleteLibrary: document.getElementById("btn-delete-library"),
    detailDialog: document.getElementById("detail"),
    detailContent: document.getElementById("detail-content"),
    detailClose: document.getElementById("detail-close"),
    addDialog: document.getElementById("add"),
    addForm: document.getElementById("add-form"),
    addClose: document.getElementById("add-close"),
    addError: document.getElementById("add-error"),
    toast: document.getElementById("toast")
  };

  // ------------------------------------------------------------------
  // Toast
  // ------------------------------------------------------------------
  var toastTimer = null;
  function showToast(message) {
    el.toast.textContent = message;
    el.toast.classList.add("show");
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(function () {
      el.toast.classList.remove("show");
    }, 3600);
  }

  // ------------------------------------------------------------------
  // Highlighting helper (DOM only, never innerHTML)
  // ------------------------------------------------------------------
  function escapeRegex(s) {
    return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  }

  function appendHighlighted(container, text, words) {
    if (!text) return;
    var cleanWords = (words || []).filter(function (w) { return w && w.length > 1; });
    if (!cleanWords.length) {
      container.appendChild(document.createTextNode(text));
      return;
    }
    var pattern = new RegExp("(" + cleanWords.map(escapeRegex).join("|") + ")", "ig");
    var parts = text.split(pattern);
    parts.forEach(function (part) {
      if (!part) return;
      var isMatch = cleanWords.some(function (w) { return w.toLowerCase() === part.toLowerCase(); });
      if (isMatch) {
        var mark = document.createElement("mark");
        mark.textContent = part;
        container.appendChild(mark);
      } else {
        container.appendChild(document.createTextNode(part));
      }
    });
  }

  function queryWords() {
    return state.q.split(/\s+/).filter(Boolean);
  }

  // ------------------------------------------------------------------
  // Rendering: library note
  // ------------------------------------------------------------------
  function renderLibraryNote() {
    el.libraryNote.textContent = "";
    if (state.lib === "demo") {
      el.libraryNote.appendChild(
        document.createTextNode("You're searching 61 sample reels, 15 of them reposted. ")
      );
      var btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = "Search your own reels";
      btn.addEventListener("click", function () { switchLibrary("mine"); });
      el.libraryNote.appendChild(btn);
      return;
    }
    var stats = state.stats;
    if (!stats) return;
    var understood = stats.total;
    var parts = [understood + " of your reels understood ✓"];
    if (stats.ai_enabled) parts.push("AI search is on");
    var withoutCaption = stats.total - stats.with_details;
    if (withoutCaption > 0) {
      parts.push(withoutCaption + " have no caption yet (tap one to add notes)");
    }
    el.libraryNote.appendChild(document.createTextNode(parts.join(" · ")));
  }

  // ------------------------------------------------------------------
  // Rendering: source tabs
  // ------------------------------------------------------------------
  function renderSources() {
    var stats = state.stats;
    if (!stats || stats.total === 0) {
      el.sources.hidden = true;
      return;
    }
    el.sources.hidden = false;
    var buttons = el.sources.querySelectorAll("button");
    buttons.forEach(function (btn) {
      var source = btn.dataset.source;
      var isActive = (source === "" && !state.source) || source === state.source;
      btn.setAttribute("aria-pressed", String(isActive));
      var countEl = btn.querySelector(".count");
      if (source === "") countEl.textContent = stats.total;
      else if (source === "saved") countEl.textContent = stats.saved;
      else if (source === "reposted") countEl.textContent = stats.reposted;
    });
  }

  // ------------------------------------------------------------------
  // Rendering: topic chips
  // ------------------------------------------------------------------
  function renderTopics() {
    el.topics.textContent = "";
    var stats = state.stats;
    if (!stats || !stats.topics || !stats.topics.length) {
      el.topics.hidden = true;
      return;
    }
    el.topics.hidden = false;
    stats.topics.forEach(function (t) {
      var li = document.createElement("li");
      var btn = document.createElement("button");
      btn.type = "button";
      btn.setAttribute("aria-pressed", String(state.topic === t.name));
      btn.appendChild(document.createTextNode(t.emoji + " " + t.name + " " + t.count));
      btn.addEventListener("click", function () {
        state.topic = (state.topic === t.name) ? null : t.name;
        writeStateToUrl();
        refresh();
      });
      li.appendChild(btn);
      el.topics.appendChild(li);
    });
  }

  // ------------------------------------------------------------------
  // Rendering: results header
  // ------------------------------------------------------------------
  function renderResultsHeader(count) {
    el.resultsHeading.textContent = "";
    var tick = document.createElement("span");
    tick.className = "tick";
    tick.textContent = "✓";

    if (!state.q) {
      el.resultsHeading.appendChild(document.createTextNode("Recently saved"));
      var sub = document.createElement("span");
      sub.className = "query";
      sub.textContent = " · " + count + " reels in this library";
      el.resultsHeading.appendChild(sub);
      return;
    }

    el.resultsHeading.appendChild(tick);
    var label = "Found " + count + " reels";
    if (state.source === "saved") label = "Found " + count + " saved reels";
    if (state.source === "reposted") label = "Found " + count + " reposted reels";
    el.resultsHeading.appendChild(document.createTextNode(label + " "));
    var querySpan = document.createElement("span");
    querySpan.className = "query";
    querySpan.textContent = 'for "' + state.q + '"';
    el.resultsHeading.appendChild(querySpan);

    el.resultsHeading.classList.remove("pop");
    void el.resultsHeading.offsetWidth;
    el.resultsHeading.classList.add("pop");
  }

  // ------------------------------------------------------------------
  // Rendering: grid
  // ------------------------------------------------------------------
  function formatDate(ts) {
    if (!ts) return "";
    var d = new Date(ts * 1000);
    return d.toLocaleDateString(undefined, { month: "short", year: "numeric" });
  }

  function buildTile(reel) {
    var tile = document.createElement("button");
    tile.type = "button";
    tile.className = "tile";

    var cover = document.createElement("div");
    cover.className = "tile-cover";
    var topic = reel.topics && reel.topics[0];
    cover.style.background = (topic && TOPIC_TINT[topic]) || DEFAULT_TINT;

    var top = document.createElement("div");
    top.className = "tile-top";
    var emoji = document.createElement("span");
    emoji.className = "tile-emoji";
    emoji.textContent = (topic && TOPIC_EMOJI[topic]) || "🎞️";
    top.appendChild(emoji);
    if (reel.sources && reel.sources.indexOf("reposted") !== -1) {
      var badge = document.createElement("span");
      badge.className = "tile-badge";
      badge.textContent = "🔁 Reposted";
      top.appendChild(badge);
    }
    cover.appendChild(top);

    var captionText = reel.caption || reel.notes || reel.summary || "";
    var captionEl = document.createElement("p");
    captionEl.className = "tile-caption" + (captionText ? "" : " empty");
    if (captionText) {
      appendHighlighted(captionEl, captionText, queryWords());
    } else {
      captionEl.textContent = "No caption yet. Tap to add notes so you can find it.";
    }
    cover.appendChild(captionEl);

    tile.appendChild(cover);

    var meta = document.createElement("div");
    meta.className = "tile-meta";
    var creator = document.createElement("span");
    creator.className = "tile-creator";
    creator.textContent = reel.creator ? "@" + reel.creator : "";
    var date = document.createElement("span");
    date.className = "tile-date";
    date.textContent = formatDate(reel.saved_at);
    meta.appendChild(creator);
    meta.appendChild(date);
    tile.appendChild(meta);

    tile.addEventListener("click", function () { openDetail(reel); });
    return tile;
  }

  function renderGrid(results) {
    el.grid.textContent = "";
    var tiles = results.map(buildTile).filter(Boolean);
    tiles.forEach(function (t) { el.grid.appendChild(t); });
    el.grid.hidden = results.length === 0;
  }

  // ------------------------------------------------------------------
  // Rendering: empty state / onboarding
  // ------------------------------------------------------------------
  function renderEmptyState(results) {
    var stats = state.stats;
    var libraryEmpty = stats && stats.total === 0;

    if (state.lib === "mine" && libraryEmpty) {
      el.emptyState.hidden = true;
      el.onboarding.hidden = false;
      el.mineActions.hidden = true;
      return;
    }
    el.onboarding.hidden = true;
    if (state.lib === "mine") el.mineActions.hidden = false;

    if (results.length > 0) {
      el.emptyState.hidden = true;
      return;
    }

    el.emptyState.textContent = "";
    el.emptyState.hidden = false;

    if (state.source === "reposted" && stats && stats.reposted === 0) {
      var strong = document.createElement("strong");
      strong.textContent = "No reposted reels yet";
      var p = document.createElement("p");
      p.appendChild(document.createTextNode(
        'Import your reposts from your Instagram download, or add a reel and choose '
      ));
      var em = document.createElement("em");
      em.textContent = '"I reposted it".';
      p.appendChild(em);
      el.emptyState.appendChild(strong);
      el.emptyState.appendChild(p);
      return;
    }

    var strong2 = document.createElement("strong");
    strong2.textContent = "Nothing matches that yet";
    var hint = document.createElement("p");
    hint.textContent = "Try different words, or clear the topic filter.";
    el.emptyState.appendChild(strong2);
    el.emptyState.appendChild(hint);
  }

  // ------------------------------------------------------------------
  // Core refresh cycle
  // ------------------------------------------------------------------
  var refreshToken = 0;

  async function refresh() {
    var myToken = ++refreshToken;
    try {
      var statsPromise = api("/api/stats");
      var resultsPromise;
      if (state.q || state.topic || state.source) {
        var params = new URLSearchParams();
        if (state.q) params.set("q", state.q);
        if (state.topic) params.set("topic", state.topic);
        if (state.source) params.set("source", state.source);
        params.set("limit", "60");
        resultsPromise = api("/api/search?" + params.toString());
      } else {
        resultsPromise = api("/api/reels?limit=60").then(function (r) {
          return { results: r.results, count: r.results.length };
        });
      }
      var stats = await statsPromise;
      var results = await resultsPromise;
      if (myToken !== refreshToken) return;

      state.stats = stats;
      renderLibraryNote();
      renderSources();
      renderTopics();
      renderResultsHeader(results.count);
      renderGrid(results.results);
      renderEmptyState(results.results);
    } catch (err) {
      showToast(err.message || "Something went wrong. Try again.");
    }
  }

  // ------------------------------------------------------------------
  // Library switching
  // ------------------------------------------------------------------
  function switchLibrary(lib) {
    state.lib = lib;
    state.topic = null;
    state.source = null;
    el.tabDemo.setAttribute("aria-pressed", String(lib === "demo"));
    el.tabMine.setAttribute("aria-pressed", String(lib === "mine"));
    writeStateToUrl();
    refresh();
  }

  // ------------------------------------------------------------------
  // Search input (debounced)
  // ------------------------------------------------------------------
  var debounceTimer = null;
  function onSearchInput() {
    state.q = el.searchInput.value;
    if (debounceTimer) clearTimeout(debounceTimer);
    debounceTimer = setTimeout(function () {
      writeStateToUrl();
      refresh();
    }, 220);
  }

  // ------------------------------------------------------------------
  // Placeholder rotation
  // ------------------------------------------------------------------
  var reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  function startPlaceholderRotation() {
    if (reducedMotion) {
      el.searchInput.placeholder = PLACEHOLDERS[0];
      return;
    }
    var i = 0;
    el.searchInput.placeholder = PLACEHOLDERS[0];
    setInterval(function () {
      if (document.activeElement === el.searchInput || el.searchInput.value) return;
      i = (i + 1) % PLACEHOLDERS.length;
      el.searchInput.placeholder = PLACEHOLDERS[i];
    }, 2600);
  }

  // ------------------------------------------------------------------
  // Detail dialog
  // ------------------------------------------------------------------
  function openDetail(reel) {
    el.detailContent.textContent = "";
    var isDemo = state.lib === "demo";

    var heading = document.createElement("h2");
    heading.textContent = reel.creator ? "@" + reel.creator : "This reel";
    el.detailContent.appendChild(heading);

    if (!isDemo) {
      var iframe = document.createElement("iframe");
      iframe.src = reel.url + "embed/";
      iframe.loading = "lazy";
      iframe.title = "Instagram embed";
      el.detailContent.appendChild(iframe);
    }

    var caption = document.createElement("p");
    caption.className = "caption";
    caption.textContent = reel.caption || reel.summary || "No caption.";
    el.detailContent.appendChild(caption);

    var tags = document.createElement("div");
    tags.className = "tags";
    var sourceTag = document.createElement("span");
    sourceTag.className = "tag";
    var sourceLabels = [];
    if (reel.sources.indexOf("saved") !== -1) sourceLabels.push("🔖 You saved this");
    if (reel.sources.indexOf("reposted") !== -1) sourceLabels.push("🔁 You reposted this");
    sourceTag.textContent = sourceLabels.join(" · ");
    tags.appendChild(sourceTag);
    (reel.topics || []).forEach(function (t) {
      var tag = document.createElement("span");
      tag.className = "tag";
      tag.textContent = (TOPIC_EMOJI[t] || "") + " " + t;
      tags.appendChild(tag);
    });
    el.detailContent.appendChild(tags);

    if (!isDemo) {
      var textarea = document.createElement("textarea");
      textarea.rows = 3;
      textarea.placeholder = "Add your notes (e.g. paneer recipe mom liked)";
      textarea.value = reel.notes || "";
      el.detailContent.appendChild(textarea);

      var actions = document.createElement("div");
      actions.className = "detail-actions";

      var saveBtn = document.createElement("button");
      saveBtn.type = "button";
      saveBtn.textContent = "Save notes";
      saveBtn.addEventListener("click", async function () {
        try {
          await api("/api/reels/" + reel.id, {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ notes: textarea.value })
          });
          showToast("Notes saved ✓");
          refresh();
        } catch (err) {
          showToast(err.message);
        }
      });
      actions.appendChild(saveBtn);

      var openLink = document.createElement("a");
      openLink.href = reel.url;
      openLink.target = "_blank";
      openLink.rel = "noopener";
      openLink.textContent = "Open in Instagram";
      actions.appendChild(openLink);

      var removeBtn = document.createElement("button");
      removeBtn.type = "button";
      removeBtn.className = "danger";
      removeBtn.textContent = "Remove";
      removeBtn.addEventListener("click", async function () {
        if (!window.confirm("Remove this reel from Dhoondo? Instagram is not affected.")) return;
        try {
          await api("/api/reels/" + reel.id, { method: "DELETE" });
          el.detailDialog.close();
          showToast("Reel removed");
          refresh();
        } catch (err) {
          showToast(err.message);
        }
      });
      actions.appendChild(removeBtn);

      el.detailContent.appendChild(actions);
    } else {
      var openLinkDemo = document.createElement("p");
      openLinkDemo.className = "hint";
      openLinkDemo.textContent = "This is a sample reel - the link isn't real.";
      el.detailContent.appendChild(openLinkDemo);
    }

    el.detailDialog.showModal();
  }

  el.detailClose.addEventListener("click", function () { el.detailDialog.close(); });

  // ------------------------------------------------------------------
  // Add-reel dialog
  // ------------------------------------------------------------------
  el.btnAddReel.addEventListener("click", function () {
    el.addForm.reset();
    el.addError.hidden = true;
    el.addDialog.showModal();
  });
  el.addClose.addEventListener("click", function () { el.addDialog.close(); });

  el.addForm.addEventListener("submit", async function (e) {
    e.preventDefault();
    el.addError.hidden = true;
    var url = el.addForm.elements["url"].value.trim();
    var source = el.addForm.querySelector('input[name="add-source"]:checked').value;
    var caption = el.addForm.elements["caption"].value.trim();
    var notes = el.addForm.elements["notes"].value.trim();
    try {
      await api("/api/reels", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: url, source: source, caption: caption, notes: notes })
      });
      el.addDialog.close();
      showToast("Reel added ✓");
      refresh();
    } catch (err) {
      el.addError.textContent = err.message;
      el.addError.hidden = false;
    }
  });

  // ------------------------------------------------------------------
  // Import (drag/drop + file inputs)
  // ------------------------------------------------------------------
  async function handleImport(file, sourceOverride) {
    var formData = new FormData();
    formData.append("file", file);
    if (sourceOverride) formData.append("source", sourceOverride);
    try {
      var result = await api("/api/import", { method: "POST", body: formData });
      showToast(
        "Added " + result.added + " reels ✓ (" + result.saved + " saved, " + result.reposted +
        " reposted). " + result.already_had + " were already here"
      );
      refresh();
    } catch (err) {
      showToast(err.message);
    }
  }

  el.dropZone.addEventListener("click", function (e) {
    // label already triggers the input; nothing extra needed.
  });
  el.dropZone.addEventListener("dragover", function (e) {
    e.preventDefault();
    el.dropZone.classList.add("drag-over");
  });
  el.dropZone.addEventListener("dragleave", function () {
    el.dropZone.classList.remove("drag-over");
  });
  el.dropZone.addEventListener("drop", function (e) {
    e.preventDefault();
    el.dropZone.classList.remove("drag-over");
    var file = e.dataTransfer.files && e.dataTransfer.files[0];
    if (file) handleImport(file, el.importSource.value || null);
  });
  el.importInput.addEventListener("change", function () {
    var file = el.importInput.files[0];
    if (file) handleImport(file, el.importSource.value || null);
    el.importInput.value = "";
  });
  el.importMoreInput.addEventListener("change", function () {
    var file = el.importMoreInput.files[0];
    if (file) handleImport(file, null);
    el.importMoreInput.value = "";
  });

  el.btnDeleteLibrary.addEventListener("click", async function () {
    if (!window.confirm("Delete your whole Dhoondo library? Instagram is not affected.")) return;
    try {
      await api("/api/workspace", { method: "DELETE" });
      showToast("Library deleted");
      refresh();
    } catch (err) {
      showToast(err.message);
    }
  });

  // ------------------------------------------------------------------
  // Wire up
  // ------------------------------------------------------------------
  el.tabDemo.addEventListener("click", function () { switchLibrary("demo"); });
  el.tabMine.addEventListener("click", function () { switchLibrary("mine"); });

  el.searchForm.addEventListener("submit", function (e) {
    e.preventDefault();
    state.q = el.searchInput.value;
    writeStateToUrl();
    refresh();
  });
  el.searchInput.addEventListener("input", onSearchInput);

  el.sources.addEventListener("click", function (e) {
    var btn = e.target.closest("button[data-source]");
    if (!btn) return;
    state.source = btn.dataset.source || null;
    writeStateToUrl();
    refresh();
  });

  function init() {
    readStateFromUrl();
    el.searchInput.value = state.q;
    el.tabDemo.setAttribute("aria-pressed", String(state.lib === "demo"));
    el.tabMine.setAttribute("aria-pressed", String(state.lib === "mine"));
    startPlaceholderRotation();
    refresh();
  }

  init();
})();
