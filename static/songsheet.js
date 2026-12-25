window.songSheet = (() => {
  const key = "sound-sheet-1",
    value = (id) => document.getElementById(id).value;
  // These describe the actual optional phonetic transformation, not a
  // claim that an entire regional accent or performance has been modeled.
  const adjustmentNames = Object.freeze({
    Nonrhotic: "Post-vowel R dropped",
    North: "STRUT → FOOT",
    Merged: "Cot/caught merger",
    PinPen: "Pin/pen merger",
    Flap: "T/D flap",
    Cluster: "Final cluster reduction",
    Sung: "Sung -in’",
    Rap: "Rapped ending reduction",
  });
  const adjustmentName = accent => adjustmentNames[accent] || "Sound adjustment";
  function read(k, fallback) {
    try {
      return JSON.parse(deviceStore.getItem(k)) ?? fallback;
    } catch (e) {
      console.warn(k, e);
      return fallback;
    }
  }
  const saved = read(key, {});
  function save(k, v) {
    try {
      deviceStore.setItem(k, JSON.stringify(v));
    } catch (e) {
      console.error(k, e);
      $("#saveWarning").hidden = false;
    }
  }
  const { isPrivateQuery, privateQuery, rememberPrivateQuery, storeVisit, visitSettings } = createPrivateSearchHistory(key);
  const startingQuery = init ?? privateQuery(history.state?.visit);

  const select = (id, label, choices) =>
    "<label>" +
    label +
    '<select id="' +
    id +
    '">' +
    choices
      .map((x) => {
        let [v, l] = Array.isArray(x) ? x : [x, x];
        return '<option value="' + v + '">' + l + "</option>";
      })
      .join("") +
    "</select></label>";
  const check = (id, label) =>
    '<label class="tick"><input type="checkbox" id="' +
    id +
    '">' +
    label +
    "</label>";
  const fields = $("#filters .fgrid");
  fields.insertAdjacentHTML(
    "afterbegin",
    select("focusSound", "Match", [
      "End rhyme",
      ["Singing", "Singing · sustained vowel"],
      ["Pararhyme", "Pararhyme · same consonant frame"],
      "Beginning",
      ["Opening vowel", "Opening through first vowel"],
      ["First syllable", "First syllable (estimated)"],
      "Alliteration",
      "Assonance",
      "Vowel echoes",
      "Consonance",
      "Embedded",
    ]) +
      select("kind", "Results", ["All", "Words", "Phrases", "My lyric lines"]) +
      '<label>Read as<input id="readAs" placeholder="Words as performed" autocomplete="off"></label>' +
      select("classification", "Match type", [
        ["", "Any"],
        "Perfect",
        "Identical",
        "Compound",
        "Mosaic",
        "Cross-word",
        "Close",
        "Secondary stress",
        "Stress shift",
        "Weak vowel shift",
        "Unstressed ending",
        "Family",
        "Additive",
        "Subtractive",
        "Slant",
        "Half rhyme",
      ]) +
      select("endingSize", "Ending length", [
        ["", "Any"],
        ["1", "Single"],
        ["2", "Double"],
        ["3", "Triple"],
        ["4+", "Four or more"],
      ]) +
      select("pron", "Pronunciation", [["", "All readings"]]) +
      select("accent", "Sound adjustment", [
        ["", "US dictionary"],
        ["Nonrhotic", "Drop post-vowel R · London / Australia"],
        ["North", "STRUT → FOOT · Northern England"],
        ["Merged", "Cot = caught · Canada / US"],
        ["PinPen", "Pin / pen merger · before nasals"],
        ["Flap", "Intervocalic T ≈ D · North America"],
        ["Cluster", "Drop final T/D after S, Z, N, F, K or L"],
        ["Sung", "Sing or rap · -ing → -in’"],
        ["Rap", "Rap · -ing to -in’ and final cluster reduction"],
      ]) +
      select("stress", "Ending stress", [
        ["", "Any"],
        ["1", "Strong · masculine"],
        ["10", "Strong–weak · feminine"],
        ["100", "Strong–weak–weak"],
        ["0", "Unstressed"],
      ]) +
      select("emotion", "Emotion words", [
        ["", "Any"],
        "Joy",
        "Grief",
        "Anger",
        "Fear",
        "Love",
        "Hope",
        "Calm",
      ]) +
      select("genre", "Musical genre", genreWords.choices) +
      '<label>Word count<input id="count" type="number" min="1"></label><label>Starts with sound<input id="start" placeholder="SH" maxlength="2"></label><label>Ends with sound<input id="end" placeholder="T" maxlength="2"></label>' +
      check("connected", "Compress common phrases in input and lyrics") +
      check("emphasize", "Emphasize final secondary stress in end rhymes") +
      check("cadence", "Same stress pattern") +
      check("names", "Include names") +
      check("clean", "Hide common profanity and recognized masked words in results and suggestions") +
      '<p class="hint">Word-based preference: may hide innocent uses of ambiguous words. Does not edit your lyrics.</p>' +
      check("rare", "Rare or unmeasured words"),
  );
  const match = $("#match");
  match.querySelector('[value="2"]').textContent = "2+ strict syllables";
  match.querySelector('[value="3"]').textContent = "3+ strict syllables";
  match.append(new Option("2+ ending vowels", "v2"), new Option("3+ ending vowels", "v3"));
  $("#sort").insertAdjacentHTML(
    "beforeend",
    '<option value="strength">Rhyme strength</option><option value="syllables">Syllables</option>',
  );
  $("#filters").append($(".sound-mode"));
  $("#filters").insertAdjacentHTML(
    "beforeend",
    '<p class="hint">Sound codes use CMU phones. Regional adjustments approximate one feature at a time. Genre adds 3 ranking points for matching vocabulary. Rhyme strength stays the same.</p><div class="prefs">' +
      check("night", "Dark mode") +
      check("large", "Larger text") +
      '<button class="ghost" id="resetSound">Reset filters</button></div>',
  );
  const panel = $("#tab-rhymes");
  panel.prepend($("#f"));
  q.placeholder = "Word, phrase or line";
  q.setAttribute("aria-label", "Word");
  $("#f").insertAdjacentHTML(
    "afterend",
    '<div class="modes">' +
      select("mode", "Search", [
        "Rhymes only",
        "Related words only",
        "Rhymes and related words",
      ]) +
      '<label class="range">Exact <input aria-label="Rhyme flexibility" type="range" id="range" value="24" min="0" max="100"> Creative</label></div><p id="rangeHelp" class="hint" hidden></p>',
  );
  $(".result-views").after($("#themebar"));
  const moveTheme = () => {
    if (document.body.dataset.tab === "line")
      $("#main").prepend($("#themebar"));
    else $(".result-views").after($("#themebar"));
  };
  new MutationObserver(moveTheme).observe(document.body, {
    attributes: true,
    attributeFilter: ["data-tab"],
  });
  $("#filters").insertAdjacentHTML("beforebegin", '<div class="drawer"></div>');
  $(".drawer").append($("#filters"), $("#bankBox"), $("#historyBox"));
  // The current query and any error/recovery controls must remain ahead
  // of expanded saved words, search history and filter settings.
  $(".drawer").before(status);
  $("#historyBox summary").firstChild.textContent = "Recent ";
  $("#bankBox summary").firstChild.textContent = "Saved ";
  const filtersGuide = document.createElement("p");
  filtersGuide.className = "hint";
  filtersGuide.textContent =
    "Popularity thresholds use measured frequencies; rare or unmeasured results include words without a score. Read as uses known words for a custom sound. My lyric lines compares endings in your Lyrics pad. Emotion filters use word associations. Move toward Creative to include looser types.";
  fields.after(filtersGuide);
  const controls = [
    ...document.querySelectorAll(
      "#filters select,#filters input:not(#meaningMode),.modes select,.modes input,#themeOnly",
    ),
  ];
  const prefs = () =>
    Object.fromEntries(
      controls.map((n) => [n.id, n.type === "checkbox" ? n.checked : n.value]),
    );
  const defaults = prefs();
  function apply(settings) {
    for (const n of controls)
      if (Object.hasOwn(settings, n.id) && n.id !== "pron") {
        if (n.type === "checkbox") n.checked = settings[n.id];
        else n.value = settings[n.id];
      }
    const rangeControl=$("#range"),rangeHelp=$("#rangeHelp");
    const relatedOnly=$("#mode").value==="Related words only";
    rangeControl.disabled=relatedOnly||$("#focusSound").value!=="End rhyme";
    rangeHelp.hidden=!rangeControl.disabled;
    rangeHelp.textContent=relatedOnly
      ? "Rhyme flexibility does not apply to Related words only."
      : "Exact–Creative applies to End rhyme. Your previous setting is kept.";
    if (rangeControl.disabled) rangeControl.setAttribute("aria-describedby","rangeHelp");
    else rangeControl.removeAttribute("aria-describedby");
    document.body.classList.toggle("night", $("#night").checked);
    document.documentElement.style.fontSize = $("#large").checked ? "118%" : "";
  }
  apply(saved.filters || {});
  if (startingQuery && startingQuery !== saved.query) $("#readAs").value = "";
  let prior = startingQuery || saved.query || "",
    index = 0,
    expanded = new Set(),
    restoreFirst = true,
    listener;
  let resultScroll = saved.query === prior && Number.isFinite(saved.y) ? saved.y : 0;
  let pendingPosition = null, lastVisibleY = 0, departurePosition = null;
  function cancelPosition() {
    pendingPosition = null;
  }
  function capturePosition(leaving = false) {
    if (departurePosition !== null) { resultScroll = departurePosition; return; }
    // The browser may have clamped a pending restore to the temporary
    // document height. Never replace its destination with that limit.
    if (pendingPosition && pendingPosition.at === scrollY) return;
    // On teardown Chromium can relayout the whole page at a different
    // width before pagehide. Keep the last visible offset if it no longer fits.
    cancelPosition();
    resultScroll = leaving && lastVisibleY > scrollY &&
      scrollY + innerHeight >= document.scrollingElement.scrollHeight - 1
      ? lastVisibleY : scrollY;
  }
  addEventListener("scroll", () => {
    if (departurePosition === null && !document.hidden && document.body.dataset.tab === "rhymes" &&
        status.dataset.state === "done") lastVisibleY = scrollY;
  }, { passive: true });
  function resumePosition(y, details, signal) {
    resultScroll = y;
    const attempt = { at: scrollY };
    pendingPosition = attempt;
    const place = (final) => {
      if (signal.aborted || pendingPosition !== attempt) return;
      if (document.body.dataset.tab !== "rhymes") {
        cancelPosition();
        persist();
        return;
      }
      if (!attempt.placed || scrollY === attempt.at) scrollTo({ top: y, behavior: "instant" });
      else cancelPosition();
      attempt.placed = true;
      attempt.at = scrollY;
      if (final || Math.abs(scrollY - y) < 1) cancelPosition();
      persist();
    };
    requestAnimationFrame(() => {
      place(!details.length);
      if (pendingPosition === attempt)
        Promise.allSettled(details).then(() => requestAnimationFrame(() => place(true)));
    });
  }
  // User input takes priority, even if it precedes the next animation frame.
  for (const type of ["wheel", "pointerdown", "keydown"])
    addEventListener(type, () => { departurePosition = null; cancelPosition(); }, { capture: true, passive: true });
  history.scrollRestoration = "manual";
  // Keep drafts separate from submitted searches so reload never submits typed lyrics.
  let draft = null;
  const lineFields = ["prevLine", "curLine", "padPlan"];
  for (const id of lineFields) {
    const input = document.getElementById(id);
    if (typeof saved.lines?.[id] === "string") input.value = saved.lines[id];
    input.addEventListener("input", () => persist());
  }
  // Only store an opaque key in browser history. Keep search details in
  // this page, separate from the live lyric pad and unsent line drafts.
  let serial = 0;
  const nextVisit = () => performance.timeOrigin + "-" + ++serial;
  let visit = history.state?.visit || nextVisit();
  let returning = null;
  function tagVisit() {
    if (history.state?.visit !== visit)
      history.replaceState({ visit }, "");
  }
  function snapshot(leaving = false, capture = true) {
    if (capture && document.body.dataset.tab === "rhymes" && status.dataset.state === "done")
      capturePosition(leaving);
    return {
      query: prior,
      filters: prefs(),
      view: rhymeView,
      theme: tSel.value,
      themed: tToggle.checked,
      y: resultScroll,
      expanded: [...expanded],
      index,
      open: [...document.querySelectorAll(".drawer details[open]")].map(
        (n) => n.id,
      ),
    };
  }
  function rememberVisit() {
    if (!prior || status.dataset.state === "loading") return;
    const state = snapshot();
    storeVisit(visit, state);
  }
  function applyVisit(state) {
    // Text size and night mode are device preferences, not search filters.
    apply({ ...state.filters, large: $("#large").checked, night: $("#night").checked });
    setRhymeView(state.view);
    saveView();
    tSel.value = state.theme;
    tToggle.checked = state.themed;
    tToggle.setAttribute("aria-checked", String(state.themed));
    tSel.disabled = tOnly.disabled = !state.themed;
    document.body.classList.toggle("themed", state.themed && !!state.theme);
    for (const el of document.querySelectorAll(".drawer > details"))
      el.open = state.open.includes(el.id);
  }
  function persist(leaving = false, capture = true) {
    save(key, {
      ...snapshot(leaving === true, capture),
      draft: q.value !== prior ? q.value : null,
      lines: Object.fromEntries(lineFields.map((id) => [id, value(id)])),
      tab: location.hash,
    });
  }
  function beforeTabChange(previous, next) {
    if (previous === next) return;
    if (previous === "rhymes" && status.dataset.state === "done") capturePosition();
    if (next !== "rhymes") return;
    const request = ctrl;
    requestAnimationFrame(() => {
      if (document.body.dataset.tab === "rhymes" && request === ctrl &&
          status.dataset.state === "done") {
        scrollTo({ top: resultScroll, behavior: "instant" });
        persist();
      }
    });
  }
  function restore() {
    if (!startingQuery && saved.tab && !location.hash) {
      history.replaceState(null, "", saved.tab);
      showTab(saved.tab.slice(1));
    }
    tagVisit();
    if ((!startingQuery || startingQuery === saved.query) && saved.view) applyVisit(saved);
    if (!startingQuery || startingQuery === saved.query)
      for (const id of saved.open || []) {
        const el = document.getElementById(id);
        if (el?.tagName === "DETAILS") el.open = true;
      }
    if ((!startingQuery || saved.query === startingQuery) && typeof saved.draft === "string") {
      draft = saved.draft;
      if (!startingQuery && !saved.query) {
        q.value = draft;
        draft = null;
        return "";
      }
    }
    return startingQuery ?? saved.query ?? recentSearches()[0];
  }
  q.addEventListener("input", () => {
    draft = null;
    // Mobile replacement typing and the native clear affordance can send an
    // empty input event before the new text. The field is a draft until Find
    // is pressed. Keep the last submitted results, visit and filters intact.
    const correctionPanel = results.querySelector(".spelling-options");
    if (correctionPanel) correctionPanel.hidden = q.value.trim() !== prior;
    if (q.value.trim()) status.querySelector(".empty-search-warning")?.remove();
    persist();
  });
  // A reload can dispatch a clamped scroll while the old page still reports
  // visible, between beforeunload and pagehide. Capture the exact departure
  // offset first; later lifecycle snapshots may save drafts, not overwrite it.
  // This listener does not cancel navigation or set a confirmation message.
  addEventListener("beforeunload", () => {
    persist();
    departurePosition = resultScroll;
  });
  addEventListener("pagehide", () => persist(true));
  addEventListener("pageshow", () => { departurePosition = null; });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) persist(true);
    else departurePosition = null;
  });
  addEventListener("popstate", (event) => {
    // Traversing a pushState entry can change both query and fragment
    // without a hashchange event. Reconcile the visible tab explicitly.
    const restoreTab = () => {
      const hash = location.hash.slice(1);
      const tab = TABS.includes(hash) ? hash : "rhymes";
      if (document.body.dataset.tab !== tab) {
        showTab(tab);
        focusActiveTab(tab);
      } else if (tab === "rhymes" && word !== prior &&
          (document.activeElement === document.body || results.contains(document.activeElement))) {
        focusActiveTab(tab);
      }
    };
    const linkedQuery = new URLSearchParams(location.search).get("w");
    const word = linkedQuery ?? privateQuery(event.state?.visit) ?? (event.state?.visit ? "" : prior);
    if (word === prior && !event.state?.visit) {
      tagVisit();
      restoreTab();
      return;
    }
    if (word !== prior || event.state?.visit !== visit) {
      rememberVisit();
      visit = event.state?.visit || nextVisit();
      tagVisit();
      returning = visitSettings(visit, word);
      if (returning?.query === word) applyVisit(returning);
      else {
        returning = null;
        $("#readAs").value = "";
        $("#pron").value = "";
      }
      restoreTab();
      prior = word;
      q.value = word;
      if (word) search({ lookupMeaning: false });
      else {
        ctrl?.abort();
        results.replaceChildren();
        status.replaceChildren();
      }
    } else restoreTab();
  });
  for (const n of controls)
    n.addEventListener("change", () => {
      if (n.id === "classification" && n.value) {
        $("#focusSound").value = "End rhyme";
        if (!["Perfect", "Compound", "Mosaic", "Identical", "Cross-word"].includes(n.value))
          $("#range").value = "100";
      }
      if (n.id === "focusSound" && n.value !== "End rhyme")
        $("#classification").value = "";
      apply(prefs());
      persist();
      if (
        ![
          "syl",
          "pos",
          "freq",
          "minl",
          "maxl",
          "match",
          "sort",
          "themeOnly",
          "night",
          "large",
        ].includes(n.id) &&
        q.value.trim()
      )
        search({ lookupMeaning: false });
    });
  let readingEdited = false;
  $("#readAs").addEventListener("input", () => {
    readingEdited = true;
    $("#pron").value = "";
  });
  $("#resetSound").onclick = () => {
    apply({
      ...defaults,
      night: $("#night").checked,
      large: $("#large").checked,
    });
    $("#pron").value = "";
    tToggle.checked = false;
    themeChanged();
    persist();
  };
  for (const d of document.querySelectorAll(".drawer details"))
    d.addEventListener("toggle", () => {
      if (d.open)
        for (const other of document.querySelectorAll(".drawer details"))
          if (other !== d) other.open = false;
    });
  function saveView() {
    try {
      deviceStore.setItem(VIEW_KEY, rhymeView);
    } catch (err) {
      console.warn(err);
    }
  }
  function go(word) {
    q.value = word;
    search({targetTab:"rhymes"});
    scrollTo(0, 0);
  }
  function matchSpellingCase(typed, suggestion) {
    if (typed === typed.toUpperCase()) return suggestion.toUpperCase();
    const upperCase=letter=>letter!==letter.toLowerCase();
    if (![...typed.slice(1)].some(upperCase))
      return upperCase(typed[0]) ? suggestion[0].toUpperCase() + suggestion.slice(1) : suggestion;
    // Keep capitals at their positions for swaps and replacements. When a
    // letter is inserted or removed, align the unchanged suffix first.
    const lower = typed.toLowerCase();
    let prefix = 0;
    while (prefix < lower.length && lower[prefix] === suggestion[prefix]) prefix++;
    const shift = typed.length - suggestion.length;
    return Array.from(suggestion, (letter, i) => {
      const source = i < prefix || !i ? i : i + shift;
      if (i && (source <= 0 || (i >= prefix && source < prefix))) return letter;
      const upper = upperCase(typed[source] || "");
      return upper ? letter.toUpperCase() : letter;
    }).join("");
  }
  function readingExample(word, ph) {
    const lex = soundData().W.lex, key=ph.join(" ");
    return lex.examples[word]?.[key] || lex.reviewedWords.get(word)?.expanded_readings?.[key] || "";
  }
  function readingSource(word, ph) {
    const lex = soundData().W.lex, key = ph.join(" ");
    return lex.supplements[word] === key || lex.contextual[word]?.added.includes(key)
      ? "Supplemental reading" : "CMUdict";
  }
  // Personal results depend on both the draft and its performed readings.
  // Refresh only the submitted query. An unfinished search stays in the input.
  let personalStale = false;
  function invalidatePersonalResults() {
    if (value("kind") !== "My lyric lines") return;
    if (!personalStale) {
      // Stop delayed results and pagination from restoring a deleted line.
      personalStale = true;
      ctrl?.abort();
      listener?.disconnect();
      results.replaceChildren();
      results.onclick = null;
    }
    if (!expanded.size) return;
    // A writer can leave the app from the pad without returning to search.
    // Remove deleted lines from the saved selections at edit time.
    const lines = new Set(pad.value.split("\n").map(line => line.trim()));
    const previous = expanded.size;
    for (const word of expanded) {
      if (!lines.has(word)) expanded.delete(word);
    }
    if (expanded.size !== previous) persist();
  }
  addEventListener("hashchange", () => {
    if (!personalStale || document.body.dataset.tab !== "rhymes" ||
        !prior || value("kind") !== "My lyric lines") return;
    ctrl?.abort();
    ctrl = new AbortController();
    returning = snapshot();
    find(prior, ctrl.signal);
  });
  function offerRetry(word) {
    const retry = document.createElement("button");
    retry.type = "button";
    retry.className = "ghost";
    retry.textContent = "Retry search";
    retry.style.minHeight = "48px";
    retry.onclick = () => {
      ctrl?.abort();
      ctrl = new AbortController();
      returning = snapshot();
      find(word, ctrl.signal);
    };
    status.append(retry);
  }
  // Keep a small, page-memory-only cache for known ordinary word-only
  // searches. Never cache private lyric lines, association/optional-data
  // results or alternate free-text readings. All controls are part of the key.
  const ordinarySearchMemo = new Map();
  let ordinaryMemoDictionary;
  async function ordinarySearch(word, options, signal) {
    const eligible = /^[a-z]{2,45}$/i.test(word) &&
      options.kind === "Words" && options.mode === "Rhymes only" &&
      !options.theme && !options.emotion && !options.readAs &&
      !options.connected;
    if (!eligible) return SoundSearch.run(word, options);
    await window.ensureDictionary();
    if (signal.aborted) return null;
    const dictionary = soundData().W;
    if (dictionary !== ordinaryMemoDictionary) {
      ordinarySearchMemo.clear();
      ordinaryMemoDictionary = dictionary;
    }
    const record = dictionary.info.get(word.toLowerCase());
    if (!record || !["dict", "derived"].includes(record.conf))
      return SoundSearch.run(word, options);
    // Lyrics and their performance settings are irrelevant to Words mode
    // and must never enter the memo key or retained result.
    const { lyrics, lyricReadings, ...controls } = options;
    const memoKey = JSON.stringify([word, controls]);
    if (ordinarySearchMemo.has(memoKey)) {
      const result = ordinarySearchMemo.get(memoKey);
      ordinarySearchMemo.delete(memoKey);
      ordinarySearchMemo.set(memoKey, result);
      return result;
    }
    const result = await SoundSearch.run(word, options);
    if (!signal.aborted && dictionary === soundData().W &&
        !result.offline && !result.phraseError && !result.estimated &&
        !result.missing.length && !result.heldChoices &&
        result.rows.length > 0 && result.rows.length <= 512) {
      ordinarySearchMemo.set(memoKey, result);
      if (ordinarySearchMemo.size > 4)
        ordinarySearchMemo.delete(ordinarySearchMemo.keys().next().value);
    }
    return result;
  }
  async function find(word, signal, initial = false, targetTab = null) {
    const started = performance.now();
    const resume = returning || (restoreFirst && saved.query === word ? saved : null);
    returning = null;
    const restoring = !!resume;
    const directTabChange = targetTab === "rhymes" && document.body.dataset.tab !== "rhymes";
    if (word !== prior || directTabChange) rememberVisit();
    cancelPosition();
    lastVisibleY = 0;
    if (!restoring) draft = null;
    if (document.activeElement === q) focusActiveTab("rhymes");
    const changed = word !== prior;
    if (changed) {
      $("#pron").value = "";
      if (!restoring && prior && !readingEdited) $("#readAs").value = "";
    }
    if (
      rhymeView === "common" &&
      (value("mode") !== "Rhymes only" ||
        ["Phrases", "My lyric lines"].includes(value("kind")) ||
        value("focusSound") !== "End rhyme")
    ) {
      setRhymeView("all");
      saveView();
    }
    readingEdited = false;
    const filter = prefs();
    const incompatible = filter.mode === "Related words only" && filter.kind === "My lyric lines";
    if (incompatible && !directTabChange) {
      showErr("Choose Rhymes only or change Results from My lyric lines.");
      return;
    }
    if (restoring) filter.pron = resume.filters?.pron || "";
    const privateSearch = isPrivateQuery(word);
    if (changed || directTabChange || (!startingQuery && restoreFirst) || (privateSearch && location.search)) {
      const push = directTabChange || (prior && changed);
      if (push) visit = nextVisit();
      const url = privateSearch ? location.pathname : "?" + new URLSearchParams({ w: word });
      if (privateSearch) rememberPrivateQuery(visit, word);
      history[push ? "pushState" : "replaceState"]({ visit }, "", url + (directTabChange ? "#rhymes" : location.hash));
    }
    prior = word;
    restoreFirst = false;
    if (directTabChange) showTab("rhymes");
    if (targetTab === "rhymes") focusActiveTab("rhymes");
    if (incompatible) {
      showErr("Choose Rhymes only or change Results from My lyric lines.");
      return;
    }
    status.dataset.state = "loading";
    status.textContent = "Finding sounds…";
    listener?.disconnect();
    results.replaceChildren();
    try {
      personalStale = false;
      // Startup already attempted the dictionary for themes. Reuse any
      // failure on automatic restore, retry only on a subsequent search.
      if (initial) await window.RHYME_READY;
      // A pad edit or newer search can invalidate the submitted query
      // during dictionary startup. Stop before doing any obsolete scoring.
      if (signal.aborted) return;
      const data = await ordinarySearch(word, {
        ...filter,
        kind: rhymeView === "common" ? "Words" : filter.kind,
        lyrics: pad.value,
        lyricReadings: filter.kind === "My lyric lines" ? padReadings(pad.value) : undefined,
        focus: filter.focusSound,
        theme: tToggle.checked ? tSel.value : "",
        only: tOnly.checked,
      }, signal);
      if (signal.aborted) return;
      const {
        variants,
        missing,
        estimated,
        informal,
        spelling,
        offline,
        phraseError,
        openingMissing,
      } = data;
      const queryExample = ph => readingExample(data.performedLast, ph.slice(data.finalStart));
      $("#pron").innerHTML =
        '<option value="">All readings</option>' +
        variants
          .map(
            (p, i) =>
              '<option value="' + i + '">' + esc([queryExample(p), p.join(" ")].filter(Boolean).join(" · ")) + "</option>",
          )
          .join("") +
        (data.performanceChoices||[]).map(c=>'<option value="'+esc(c.value)+'">Performance only · '+esc(c.label+' · '+c.phones.join(" "))+'</option>').join("");
      $("#pron").value = filter.pron || "";
      let rows = data.rows;
      if (rhymeView === "common") {
        // Choose the same shortlist regardless of the requested display order.
        const shortlist = new Set(rows
          .filter(
            (x) =>
              x.record.freq >= 2 && !x.word.includes(" ") && x.strength >= 79,
          )
          .sort(
            (a, b) => b.strength - a.strength || b.record.freq - a.record.freq ||
              b.score - a.score || a.word.localeCompare(b.word),
          )
          .slice(0, 30));
        rows = rows.filter(row => shortlist.has(row));
      }
      $(".result-views").hidden =
        filter.mode !== "Rhymes only" ||
        ["Phrases", "My lyric lines"].includes(filter.kind) ||
        filter.focusSound !== "End rhyme";
      if (filter.mode === "Related words only") rows = data.rows;
      if (variants.length && !restoring) rememberSearch(word);
      const readings = data.activePerformance ? [data.activePerformance.phones] : filter.pron !== "" && variants[filter.pron]
        ? [variants[filter.pron]] : variants;
      const noVowel = readings.length && readings.every(p => !SoundSearch.stress(p));
      const notes = [
        filter.mode !== "Related words only" &&
        filter.focusSound === "End rhyme" &&
        rhymeView === "all" &&
        rows.length &&
        rows.length < 4 &&
        filter.range < 50
          ? "Try moving toward Creative for more sounds."
          : "",
        filter.kind === "My lyric lines"
          ? "From Lyrics pad · lines with dictionary readings only"
          : "",
        filter.readAs
          ? "Read as " + filter.readAs
          : data.reading
            ? "Read as " + data.reading
            : "",
        noVowel
          ? filter.focusSound === "Assonance"
            ? "No vowel in this reading. Assonance needs a vowel."
            : "No vowel in this reading"
          : "",
        filter.focusSound === "Vowel echoes" && filter.mode !== "Related words only"
          ? "Vowel echoes share the last two vowels and any sounds after them. Stress can differ."
          : "",
        estimated ? "Estimated pronunciation" : "",
        informal ? "Informal reading" : "",
        data.spellingAssisted ? "Spelling assistance · original text unchanged" : "",
        missing.length ? "Unknown words: " + missing.join(", ") : "",
        filter.accent ? "Adjusted sounds · " + adjustmentName(filter.accent) + " (approximate rule)" : "",
        filter.genre && filter.genre !== "Any" ? filter.genre + " vocabulary favored" : "",
        filter.emphasize && filter.focusSound === "End rhyme" && filter.mode !== "Related words only"
          ? "Final secondary beats favored. Exact matches stay first in Best match."
          : "",
        filter.classification === "Compound" ? "Matching sounds span words in either reading." : "",
        filter.classification === "Mosaic" ? "Matching sounds span words in the result." : "",
        filter.classification === "Cross-word" ? "Matching sounds span words in your search." : "",
        filter.focusSound === "Singing" && filter.mode !== "Related words only"
          ? "Singing estimates sustained vowels, not exact rhymes." +
            (+filter.range < 14 ? " Move toward Creative to show them." : "")
          : "",
        filter.match === "v2" || filter.match === "v3"
          ? "Last " + filter.match[1] + " vowels match. Consonants can differ."
          : "",
        offline ? "Related data unavailable." : "",
        data.activePerformance ? "Performance only · "+data.activePerformance.label+". "+data.activePerformance.note : "",
        phraseError ? "Phrases unavailable." : "",
      ].filter(Boolean);
      status.dataset.state = rows.length ? "done" : "empty";
      status.innerHTML =
        "<strong>" +
        esc(word) +
        "</strong> · " +
        rows.length +
        " results" +
        (variants.length
          ? " · " +
            SoundSearch.stress(data.activePerformance?.phones || variants[+filter.pron || 0] || variants[0])
              .length +
            " syll."
          : "") +
        (notes.length ? "<br>" + esc(notes.join(" · ")) : "") +
        (data.activePerformance ? '<br><a target="_blank" rel="noopener noreferrer" href="'+esc(data.activePerformance.url)+'">Pronunciation evidence</a>' : "");
      if (offline || phraseError) offerRetry(word);
      // These homographs have very different meanings and sound families.
      // Keep All readings comprehensive, but make the intended-sense choice
      // reachable directly when those sound families are mixed.
      if (!filter.pron && variants.length > 1 && filter.mode !== "Related words only" &&
          ["does", "row"].includes(data.performedLast)) {
        const note = document.createElement("div");
        note.textContent = data.performedLast === "does"
          ? "All readings mixes the verb with female deer."
          : "All readings mixes rowing or a line with an argument.";
        const choose = document.createElement("button");
        choose.className = "ghost";
        choose.type = "button";
        choose.textContent = "Choose pronunciation";
        choose.style.minHeight = "48px";
        choose.onclick = () => {
          $("#filters").open = true;
          $("#pron").focus({preventScroll:true});
          $("#pron").scrollIntoView({block:"nearest"});
        };
        status.append(note, choose);
      }
      const choices = (data.heldChoices || [])
        .filter(choice => choice !== (filter.readAs || data.reading))
        .map(choice => ({label:choice, value:choice}));
      choices.push(...(data.spellingChoices || []));
      for (const {label, value:choice, reset, hint, source} of choices) {
        if (filter.clean && SoundSearch.hasProfanity(label)) continue;
        const button = document.createElement("button");
        button.className = "ghost";
        button.textContent = reset ? "Use original reading" : "Read as " + label;
        button.style.minHeight = "48px";
        button.style.maxWidth = "100%";
        button.style.overflowWrap = "anywhere";
        button.onclick = () => {
          $("#readAs").value = choice;
          $("#readAs").dispatchEvent(new Event("input"));
          search({ lookupMeaning: false });
        };
        if (hint) {
          const note = document.createElement("div");
          note.textContent = hint;
          note.id = "reading-hint-" + status.querySelectorAll("button").length;
          button.setAttribute("aria-describedby", note.id);
          status.append(note);
          if(source){
            const link=document.createElement("a");link.href=source;link.target="_blank";link.rel="noopener noreferrer";link.textContent="Spelling reference";note.append(" ",link);
          }
        }
        status.append(" ", button);
      }
      const canEcho = !rows.length && !offline && !phraseError && filter.mode === "Rhymes only" &&
        filter.focusSound === "End rhyme" && !filter.classification &&
        readings.some(p => SoundSearch.stress(p).length >= 2);
      if (!rows.length)
        results.innerHTML =
          '<p id="empty">' +
          (offline
            ? "Related words could not load. Check your connection and retry."
            : phraseError && filter.kind === "Phrases"
            ? "Phrase download failed. Check your connection and search again."
            : openingMissing && filter.mode !== "Related words only"
            ? "No pronunciation for the first word. Check its spelling or use Read as."
            : !variants.length
            ? "No pronunciation found. Check spelling."
            : filter.mode === "Related words only"
              ? "No associations available for this word."
              : noVowel && filter.focusSound === "Assonance"
                ? "Try Beginning or Consonance for consonant sounds."
              : canEcho
                ? "No end rhymes here. Try the last two vowels with the same final consonants."
              : filter.focusSound === "Vowel echoes"
                ? "Try a longer phrase with at least two vowels or change your filters."
              : filter.focusSound !== "End rhyme"
                  ? "No matches here. Try another sound focus or reset filters."
                  : "No matches here. Try Creative, Full results or reset filters.") +
          "</p>";
      // Empty results should offer the next useful action at the point
      // where the writer needs it, not send them into a closed filter drawer.
      if (!rows.length && !offline && !phraseError && variants.length && !estimated &&
          !missing.length) {
        const activeFilter = tToggle.checked || Object.entries(defaults).some(([id, initial]) =>
          !["night", "large", "sort", "genre"].includes(id) && filter[id] !== initial);
        const actions = document.createElement("div");
        actions.className = "empty-recovery";
        function recovery(id, label, activate) {
          const button = document.createElement("button");
          button.type = "button";
          button.id = id;
          button.className = "ghost";
          button.textContent = label;
          button.onclick = () => {
            // The button will disappear on the next result. Preserve logical
            // keyboard focus without forcing the mobile text keyboard open.
            focusActiveTab("rhymes");
            activate();
          };
          actions.append(button);
        }
        if (rhymeView === "common")
          recovery("recoverFullResults", "Search full results", () => $('[data-rhyme-view="all"]').click());
        if (activeFilter)
          recovery("recoverFilters", "Reset search filters", () => $("#resetSound").click());
        if (actions.childElementCount) results.append(actions);
      }
      if (spelling?.length) {
        const { start, word: typed } = data.correction;
        const panel = document.createElement("div");
        panel.className = "spelling-options";
        const label = document.createElement("p");
        label.textContent = "Check spelling for “" + typed + "”";
        panel.hidden = (draft ?? q.value).trim() !== word;
        panel.append(label);
        const more = document.createElement("details");
        const summary = document.createElement("summary");
        summary.textContent = "More spellings";
        const shown = rows.length ? 1 : 5;
        more.append(summary);
        spelling.forEach((suggestion, i) => {
          suggestion = matchSpellingCase(typed, suggestion);
          const button = document.createElement("button");
          button.className = "ghost";
          button.dataset.search = suggestion;
          button.textContent = suggestion;
          button.setAttribute("aria-label", "Replace " + typed + " with " + suggestion + " in search");
          button.onclick = event => {
            event.stopPropagation();
            if (q.value.trim() !== word) return;
            go(word.slice(0, start) + suggestion + word.slice(start + typed.length));
          };
          (i < shown ? panel : more).append(button);
        });
        if (spelling.length > shown) panel.append(more);
        results.append(panel);
      }
      let explore;
      if (
        !offline && !(phraseError && filter.kind === "Phrases") &&
        rows.length < 5 &&
        variants.length &&
        filter.mode !== "Related words only" &&
        filter.focusSound === "End rhyme" &&
        +filter.range < 100 &&
        rhymeView === "all"
      ) {
        explore = document.createElement("button");
        explore.id = "exploreSounds";
        explore.className = "ghost";
        explore.textContent = "Explore looser matches";
        explore.onclick = () => {
          $("#range").value = rows.length && +filter.range < 46 ? "46" : "100";
          $("#range").dispatchEvent(new Event("change"));
        };

      }
      expanded = new Set(restoring ? resume.expanded : []);
      if (expanded.size && filter.kind === "My lyric lines") {
        // History can predate a pad edit or a pronunciation change.
        const retained = new Set();
        for (const row of rows) {
          if (expanded.has(row.word)) retained.add(row.word);
        }
        expanded = retained;
      }
      // Reserve enough width for the final rank at the chosen text size
      // before lazy batches arrive; all ranks keep one stable alignment.
      results.style.setProperty("--rank-digits", String(Math.max(3, String(rows.length).length)));
      index = 0;
      const more = document.createElement("button");
      more.className = "ghost next";
      more.textContent = "Show more";
      const restoredDetails = [];
      const lex = soundData().W.lex;
      const queryCaveats = [
        data.activePerformance ? "Selected performance only: "+data.activePerformance.label+"." : "",
        estimated ? "The query pronunciation is estimated; these sound comparisons are provisional." : "",
        missing.length ? "Unrecognized words in the query were not compared." : "",
      ].filter(Boolean);
      let list, tier;
      function append(limit = 40) {
        const until = Math.min(rows.length, index + limit);
        let html = "", pending = [];
        // Parse one batch per tier rather than one fragment per result.
        // Restore expanded details only after their actual rows are mounted.
        function flush() {
          if (!html) return;
          const first = list.children.length;
          list.insertAdjacentHTML("beforeend", html);
          for (const [offset, row] of pending)
            restoredDetails.push(open(list.children[first + offset], row, queryExample(row.original), queryCaveats));
          html = "";
          pending = [];
        }
        let count = 0;
        while (index < until) {
          const x = rows[index],
            w = esc(x.word),
            group =
              x.strength === 100 ? "perfect" : x.strength ? "near" : "related";
          if (tier !== group) {
            flush();
            count = 0;
            tier = group;
            const section = document.createElement("section");
            section.className = "tier";
            section.dataset.tier = tier;
            section.innerHTML =
              "<h2>" +
              {
                perfect: "Exact endings",
                near:
                  filter.focusSound === "End rhyme"
                    ? "Close & slant"
                    : "Sound matches",
                related: "Related words",
              }[tier] +
              '</h2><ol class="rhyme-list" role="list" start="' +
              (index + 1) +
              '"></ol>';
            results.append(section);
            list = section.lastChild;
          }
          ++index;

          const rare = x.record.conf === "dict" && lex.rare.has(x.word);
          const contraction = Object.hasOwn(lex.contractions.forms,x.word);
          const register = (lex.informalWords.get(x.word) || lex.reviewedWords.get(x.word))?.register;
          const labels = [
            rare ? "Rare" : filter.rare && x.record.freq < 3 && x.record.conf !== "phrase" && x.record.conf !== "line" ? (x.record.freq===0 ? "Frequency not measured" : "Low frequency") : "",
            register || (!contraction && (x.word.endsWith("in'") || x.word.endsWith("n't've") ||
              lex.lyricSpellings.has(x.word)) ? "Informal" : ""),
            contraction ? "Contraction" : "",
            x.record.conf === "derived" ? "Derived reading" : "",
            lex.caseOnly.has(x.word) ? "Capitalized entry" : "",
            x.fragment ? "Spelling fragment" : "",
            x.strength && estimated ? "Estimated query" : "",
            x.strength && missing.length ? "Partial query" : "",
            x.regional ? "Adjusted · " + adjustmentName(filter.accent) : "",
            x.dropped ? "Drop final " + x.dropped : "",
            x.emphasized ? "Extra emphasis" : "",
            x.variant ? "Similar spelling" : "",
            x.type === "Perfect" ? "" : x.type,
          ].filter(Boolean);
          const label = [...new Set(labels)].map(esc).join(" · ");
          const displayText=lex.reviewedWords.get(x.word)?.display||x.word;
          // A long uninterrupted spelling gets a full-width word line on
          // very narrow displays, even when a fallback font is wider.
          const wide = Array.from(displayText).length >= 11 && !/[\s-]/.test(displayText);
          const displayed=esc(displayText);
          html += '<li class="rhyme-row' + (wide ? ' wide-token' : '') + '" value="' + index + '">' +
            '<span class="rhyme-rank" aria-hidden="true">' +
            index +
            '</span><button class="w ' +
            (x.on ? "on" : "") +
            '" data-w="' +
            w +
            '" aria-expanded="false"><span>' +
            displayed +
            (label ? "<small>" + label + "</small>" : "") +
            "</span><small>" +
            (x.syl ? x.syl + " syll." : "No vowel") +
            '</small></button><button class="duplicate" aria-label="Copy ' +
            displayed +
            '"><svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><rect x="8" y="8" width="13" height="13" rx="2"/><path d="M5 16H3V3H16V5"/></svg></button>' +
            starBtn(x.word, x.record.conf === "line" ? "line" : "word") + "</li>";
          if (expanded.has(x.word)) pending.push([count, x]);
          count++;
        }
        flush();
        if (index < rows.length) results.append(more);
        else {
          listener?.disconnect();
          more.remove();
        }
      }
      results.onclick = async (e) => {
        const li = e.target.closest(".rhyme-row");
        if (!li) return;
        const x = rows[li.value - 1];
        if (e.target.closest(".w")) {
          if (li.querySelector(".info")) {
            li.lastChild.remove();
            expanded.delete(x.word);
            li.querySelector(".w").setAttribute("aria-expanded", "false");
            li.querySelector(".w").removeAttribute("aria-controls");
          } else open(li, x, queryExample(x.original), queryCaveats);
          persist();
        }
        const copy = e.target.closest(".duplicate");
        if (copy) await copyText(soundData().W.lex.reviewedWords.get(x.word)?.display||x.word, li.querySelector(".w span"));
      };
      listener = new IntersectionObserver(
        (entries) => {
          if (!signal.aborted && entries.some((e) => e.isIntersecting))
            append();
        },
        { rootMargin: "400px" },
      );
      more.onclick = () => append();
      append(restoring ? Math.max(32, resume.index || 0) : 32);
      if (explore) results.append(explore);
      if (canEcho) {
        const button = document.createElement("button");
        button.className = "ghost";
        button.textContent = "Try vowel echoes";
        button.onclick = () => {
          $("#focusSound").value = "Vowel echoes";
          $("#focusSound").dispatchEvent(new Event("change"));
        };
        results.append(button);
      }
      if (more.isConnected) listener.observe(more);
      window.deviceHealth?.measure(performance.now() - started, restoring);
      window.deviceHealth?.measureFrameOpportunity?.(started, signal, restoring);
      if (restoring) {
        if (draft !== null) {
          q.value = draft;
          draft = null;
        }
        resumePosition(resume.y || 0, restoredDetails, signal);
      }
      if (!restoring) {
        if (changed) resultScroll = 0;
        const savedPosition = resultScroll;
        // Persist the submitted query and drafts immediately, without forcing
        // layout of freshly inserted results. Navigation/teardown still capture
        // synchronously; only the active, visible search can refresh after paint.
        persist(false, false);
        requestAnimationFrame(() => requestAnimationFrame(() => {
          if (signal.aborted || document.hidden || document.body.dataset.tab !== "rhymes" ||
              status.dataset.state !== "done") return;
          capturePosition();
          if (resultScroll !== savedPosition) persist(false, false);
        }));
      }
    } catch (e) {
      if (!signal.aborted) {
        window.deviceHealth?.log("Search", e);
        console.error(new Date().toISOString(), e);
        if (window.soundData().W) {
          showErr("Search unavailable. " + e.message);
        } else {
          showErr("Dictionary unavailable. Check your connection and try again. " + e.message);
        }
        offerRetry(word);
      }
    }
  }
  function phones(ph) {
    // Approximate breaks put the last intervening consonant with the following vowel.
    const groups = [[]];
    let nucleus = false;
    for (const p of ph) {
      if (/\d$/.test(p)) {
        const prev = groups.at(-1);
        if (nucleus) groups.push(/\d$/.test(prev.at(-1)) ? [] : [prev.pop()]);
        nucleus = true;
      }
      groups.at(-1).push(p);
    }
    return groups
      .map((g) =>
        g.map((p) => (/1$/.test(p) ? "<b>" + p + "</b>" : p)).join(" "),
      )
      .join(" · ");
  }
  // Share pending files across result rows and lyric alternatives. Evict
  // only completed lookups so a fourth letter cannot duplicate a download.
  const dict = new Map(), pendingDefinitions = new Map();
  async function definitionEntries(word) {
    if (!/^[a-z]/.test(word)) return {};
    const letter = word[0];
    if (!dict.has(letter) && !pendingDefinitions.has(letter)) {
      const request = soundData().optionalData(
        "data/definitions/" + letter + ".json", "json", "WordNet definitions",
      ).then(entries => {
        if (dict.size >= 3) dict.delete(dict.keys().next().value);
        dict.set(letter, entries);
        return entries;
      }).finally(() => pendingDefinitions.delete(letter));
      pendingDefinitions.set(letter, request);
    }
    return dict.get(letter) ?? await pendingDefinitions.get(letter);
  }
  async function sensesFor(word) {
    const entries = await definitionEntries(word);
    return Object.hasOwn(entries, word) ? entries[word] : [];
  }
  const partNames = { n: "noun", v: "verb", adj: "adjective", adv: "adverb", interj: "interjection", prep: "preposition", conj: "conjunction" };
  function offerLookupRetry(box, label, lookup) {
    const retry = document.createElement("button");
    retry.type = "button";
    retry.className = "ghost";
    retry.style.minHeight = "48px";
    retry.textContent = label;
    retry.onclick = () => {
      // Keep keyboard focus at this lookup as the button is replaced.
      box.tabIndex = -1;
      box.focus({ preventScroll: true });
      lookup();
    };
    box.replaceChildren("WordNet unavailable. Reconnect and retry. Save offline data while connected to use definitions later. ", retry);
    const panel = $("#devicePanel");
    if (panel) {
      const options = document.createElement("button");
      options.type = "button";
      options.className = "ghost";
      options.style.minHeight = "48px";
      options.textContent = "Offline data options";
      options.onclick = () => {
        panel.open = true;
        panel.querySelector("summary")?.focus({preventScroll:true});
        panel.scrollIntoView({block:"start",behavior:"instant"});
      };
      box.append(" ", options);
    }
  }
  function matchSounds(x, tail, strip, isV) {
    if (x.type === "Vowel echo") {
      const ph = x.adjustedWord;
      const vowels = ph.filter(isV).slice(-2).map(strip).join(" ");
      const coda = ph.slice(ph.findLastIndex(isV) + 1).map(strip).join(" ");
      return "Last two matching ending vowels · " + vowels + " · " +
        (coda ? "final consonants · " + coda : "open ending (no final consonants)") +
        " · stress can differ · not exact rhyme";
    }
    if (x.opening)
      return x.opening + (x.type === "First syllable" ? " · estimated boundary" : "");
    if (x.type === "Pararhyme")
      return "Shared consonant frame · " + x.adjustedWord.map(p=>isV(p)?"*":p).join(" ") +
        " · different vowels, not exact rhyme";
    if (["Sustained vowel", "Approximate vowel glide"].includes(x.type)) {
      const nucleus = p => p.findLast(v => v.endsWith("1")) || p.findLast(v => v.endsWith("2"));
      return "Held vowel estimate · " + strip(nucleus(x.adjustedQuery)) + " → " +
        strip(nucleus(x.adjustedWord)) + " · not exact rhyme";
    }
    if (x.type === "Beginning") {
      const first = x.adjustedWord.slice(0, 2).map(strip);
      const secondMatches = first.length === 2 && first[1] === strip(x.adjustedQuery[1] || "");
      return "Shared first sounds · " + first.slice(0, secondMatches ? 2 : 1).join(" ");
    }
    const queryEnd = tail(x.adjustedQuery);
    const wordEnd = tail(x.adjustedWord);
    if (x.type === "Assonance")
      return "Shared ending vowels · " + wordEnd.filter(isV).map(strip).join(" ");
    if (x.type === "Consonance" || x.type === "Half rhyme")
      return "Shared ending consonants · " + wordEnd.filter(p => !isV(p)).map(strip).join(" ");
    if (x.type === "Embedded")
      return queryEnd.map(strip).join(" ") + " within " + x.adjustedWord.map(strip).join(" ");
    return queryEnd.map(strip).join(" ") + " → " + wordEnd.map(strip).join(" ");
  }
  function addContractionDetails(box, word) {
    const data = soundData().W.lex.contractions;
    if (!Object.hasOwn(data.forms, word)) return;
    const reference = data.form_sources[word] || data.readings[word] ||
      {source:data.grammar_source,url:data.grammar_url};
    const explanation = document.createElement("p");
    explanation.textContent = (reference.register ? reference.register + " · " : "") +
      "Contraction · " + data.forms[word];
    const credit = document.createElement("a");
    credit.href = reference.url;
    credit.target = "_blank";
    credit.rel = "noopener noreferrer";
    credit.textContent = reference.source;
    box.prepend(explanation, credit);
  }
  async function open(li, x, queryHint, queryCaveats = []) {
    expanded.add(x.word);
    const trigger = li.querySelector(".w");
    const info = document.createElement("div");
    info.className = "info";
    info.id = `rhyme-details-${li.value}`;
    trigger.setAttribute("aria-expanded", "true");
    trigger.setAttribute("aria-controls", info.id);
    li.append(info);
    const { W, tail, strip, isV } = soundData();
    const documented = W.lex.informalWords.get(x.word) || W.lex.reviewedWords.get(x.word);
    const endingStress = SoundSearch.stress(tail(x.adjustedWord));
    const lengthLabel = { 2: "double", 3: "triple" }[endingStress.length];
    const endingLabel = [];
    if (x.strength === 100 && endingStress) {
      if (/^[12]$/.test(endingStress)) endingLabel.push("masculine");
      else if (/^[12]0+$/.test(endingStress)) endingLabel.push("feminine");
      else if (/^0+$/.test(endingStress)) endingLabel.push("unstressed");
      if (lengthLabel) endingLabel.push(lengthLabel);
    }
    const example = ph => readingExample(x.word, ph);
    function describe(ph) {
      const hint = example(ph);
      const source = documented && [documented.phones,...(documented.alternate_phones||[])].includes(ph.join(" "))
        ? " · " + documented.source
        : x.record.conf === "dict" && (documented || W.lex.supplements[x.word] || W.lex.contextual[x.word])
          ? " · " + readingSource(x.word, ph) : "";
      return (hint ? esc(hint) + " · " : "") + phones(ph) + esc(source);
    }
    const alternatives = x.record.prons.filter(p => p !== x.raw);
    const why = x.strength
      ? x.type + " · " + x.strength + "/100 · " + matchSounds(x, tail, strip, isV)
      : "Meaning association only";
    const meter = SoundSearch.stress(x.raw)
      .split("")
      .map((n) => ["weak", "strong", "secondary"][n])
      .join(" · ");
    info.innerHTML =
      (x.record.freq===0 && x.record.conf!=="phrase" && x.record.conf!=="line" ? '<p class="hint">Popularity not measured in the available frequency data; the pronunciation can still be verified.</p>' : "") +
      "<strong>" +
      esc(why) +
      "</strong><br>" +
      (x.strength && queryCaveats.length ? esc(queryCaveats.join(" ")) + "<br>" : "") +
      (x.dropped ? "Uses a reading of your search without the final " + esc(x.dropped) + " sound.<br>" : "") +
      (["Cluster", "Rap"].includes(value("accent")) && x.adjustedQuery.length < x.original.length
        ? "Search omits final " + esc(x.original.at(-1)) + " in this sound adjustment.<br>" : "") +
      (["Cluster", "Rap"].includes(value("accent")) && x.adjustedWord.length < x.raw.length
        ? "Result omits final " + esc(x.raw.at(-1)) + " in this sound adjustment.<br>" : "") +
      (x.regional ? "Approximate sound adjustment · " + esc(adjustmentName(value("accent"))) + "<br>" : "") +
      (x.regional && x.adjustedQuery.join(" ") !== x.original.join(" ")
        ? "Adjusted search · " + phones(x.original) + " → " + phones(x.adjustedQuery) + "<br>"
        : "") +
      (x.regional && x.adjustedWord.join(" ") !== x.raw.join(" ")
        ? "Adjusted result · " + phones(x.adjustedWord) + "<br>Original · "
        : "") +
      (x.strength && queryHint ? "Search as in “" + esc(queryHint) + "”<br>" : "") +
      '<span class="pronunciation" title="Estimated syllable breaks">' +
      describe(x.raw) +
      "</span><br>" +
      (meter || "No vowel in this reading") +
      endingLabel.map(label => " · " + label).join("") +
      (x.type === "Unstressed ending" ? " · No stressed vowel in either reading" : "") +
      (x.emphasized ? "<br>" + esc(StressReview.emphasis(x))
        : x.reducedShift ? "<br>One reading needs extra stress on a weak vowel to fit." : "") +
      (StressReview.detail(x,strip) ? "<br>" + esc(StressReview.detail(x,strip)) : "") +
      (x.mosaic || x.crossWord
        ? "<br>Compound rhyme · " + x.m + " syllables match across words in " +
          (x.mosaic && x.crossWord ? "both readings" : x.mosaic ? "the result" : "your search")
        : "") +
      (x.partialMosaic || x.partialCrossWord
        ? "<br>Partial boundary overlap · " + x.m + " matching ending syllables span words in " +
          (x.partialMosaic && x.partialCrossWord ? "both readings" : x.partialMosaic ? "the result" : "your search") +
          ". This is not a strict compound rhyme."
        : "") +
      (x.uncertainBoundary ? "<br>Recorded expression boundary is uncertain; no unsupported strict span is inferred." : "") +
      (x.shared > 1
        ? " · " + x.shared + " matching ending vowels (" +
          esc(x.adjustedWord.filter(soundData().isV).slice(-x.shared)
            .map(strip).join(" ")) + ")"
        : "") +
      "<br>" +
      (alternatives.length
        ? "Other readings · " + alternatives.map(describe).join("<br>") + "<br>"
        : "") +
      esc(x.record.pos.map(pos => partNames[pos] || pos).join(", ")) +
      " · " +
      esc(
        x.record.conf === "line"
          ? "Lyric line · combined reading"
          : x.record.conf === "phrase"
            ? "Phrase · combined reading"
            : x.record.conf === "dict"
              ? W.lex.contractions.readings[x.word]?.source ?? (documented && [documented.phones,...(documented.alternate_phones||[])].includes(x.raw.join(" ")) ? documented.source : null) ?? W.lex.rare.get(x.word)?.source ?? readingSource(x.word,x.raw)
              : "Derived reading",
      ) +
      (x.genreWord ? "<br>" + esc(value("genre")) + " vocabulary · " + esc(x.genreWord) + " (+3 points)" : "") +
      '<div class="actions"><button class="ghost" data-search="' +
      esc(x.word) +
      '">Find rhymes</button><button class="ghost bins" data-insert="' +
      esc(documented?.display||x.word) +
      '">Insert</button></div><div class="senses" aria-live="polite"></div>';
    if (x.strength) {
      const ranking = document.createElement("details");
      ranking.className = "rank-breakdown";
      // A result tap reveals its available details, including how it ranks.
      // Each section remains collapsible for scanning long definitions.
      ranking.open = true;
      const title = document.createElement("summary");
      title.textContent = "How this ranks";
      const description = document.createElement("p");
      description.textContent = (rhymeView === "common"
        ? "The common list selects up to 30 words by sound strength, then frequency. "
        : "") +
        "Best match puts 100/100 sounds first, then uses points. " +
        "To vary end rhymes, equally strong endings can trade places within six ranking points. " +
        "Other sorts use your chosen order first.";
      const factors = document.createElement("ul");
      factors.className = "rank-factors";
      for (const [label, points] of SoundSearch.ranking(x)) {
        const item = document.createElement("li");
        const name = document.createElement("span");
        name.textContent = label;
        const amount = document.createElement("span");
        amount.className = "rank-amount";
        amount.textContent = (points > 0 ? "+" : "") + Number(points.toFixed(4));
        item.append(name, " ", amount);
        factors.append(item);
      }
      const total = document.createElement("strong");
      total.className = "rank-total";
      const totalLabel = document.createElement("span");
      totalLabel.textContent = "Best match points ·";
      const totalAmount = document.createElement("span");
      totalAmount.className = "rank-amount";
      totalAmount.textContent = Number(x.score.toFixed(4));
      total.append(totalLabel, " ", totalAmount);
      ranking.append(title, description, factors, total);
      info.querySelector(".actions").before(ranking);
    }
    if ("speechSynthesis" in window) {
      const personal = x.record.conf === "line";
      const audio = DeviceVoice.mount(info.querySelector(".actions"), x.word, personal);
      if (alternatives.length || x.record.conf === "line") {
        const note = document.createElement("small");
        note.textContent = "Your device may pronounce this differently.";
        audio.after(note);
      }
    }
    const box = info.lastChild;
    if (x.record.conf === "line") {
      box.textContent = "From your lyrics · line " + x.record.lineNumber;
      return;
    }
    if (documented) {
      const credit = document.createElement("a");
      credit.href = documented.url;
      credit.target = "_blank";
      credit.rel = "noopener noreferrer";
      credit.textContent = documented.source;
      const definition = document.createElement("p");
      definition.textContent = documented.meaning;
      box.append(definition, credit);
      await appendAdditionalSenses(box, x.word);
      return;
    }
    const rare = W.lex.rare.get(x.word);
    if (rare) {
      box.textContent = rare.meaning;
      await appendAdditionalSenses(box, x.word);
      return;
    }
    await showSenses(box, x.word);
  }
  async function appendAdditionalSenses(box, word) {
    if (!soundData().W.lex.additionalSenses.has(word)) {
      // The local reviewed meaning remains even if the optional online
      // provider is unavailable. The provider sees only a chosen headword,
      // and only after the writer explicitly activates the lookup.
      window.RhymerMeanings?.addResultLookup(box, word, true);
      return;
    }
    const section = document.createElement("section");
    section.className = "additional-senses";
    const heading = document.createElement("h3");
    heading.textContent = "Additional dictionary senses and synonyms";
    const note = document.createElement("p");
    note.className = "hint";
    note.textContent = "These may describe another use or pronunciation of this spelling. Synonyms belong to their listed sense.";
    const content = document.createElement("div");
    section.append(heading, note, content);
    box.append(section);
    // Keep the independently verified curated meaning visible even when
    // optional dictionary files are unavailable or fail integrity checks.
    await showSenses(content, word, false);
  }
  async function showSenses(box, word, includeReferences = true) {
    box.textContent = "Looking up senses…";
    try {
      const entries = await definitionEntries(word);
      // A collapsed/replaced detail no longer needs subsequent dictionary
      // files. Do not abort the shared first-letter request: another open
      // result or a reopened detail may still be using it.
      if (!box.isConnected) return;
      let blocks = formatSenses(Object.hasOwn(entries, word) ? entries[word] : []);
      if (!blocks && Object.hasOwn(entries._forms || {}, word)) {
        const references = await Promise.all(entries._forms[word].map(async ([part, root]) => {
          const senses = (await sensesFor(root)).filter(sense => sense[0] === part);
          const type = partNames[part] || part;
          return senses.length ? `<h3>${esc(root)} · base ${esc(type)}</h3>${formatSenses(senses)}` : "";
        }));
        if (!box.isConnected) return;
        blocks = references.join("");
      }
      const spelling = entries._spellings?.[word];
      if (blocks && spelling)
        blocks = "<p>Also spelled " + esc(spelling) + "</p>" + blocks;
      box.innerHTML = blocks
        ? blocks + '<a href="data/WordNet-LICENSE.txt" target="_blank" rel="noopener">WordNet 3.0 · Princeton University</a>'
        : "<p>No WordNet entry for this form.</p>";
      if (!blocks) window.RhymerMeanings?.addResultLookup(box, word);
    } catch (err) {
      console.warn("Definition", err);
      if (!box.isConnected) return;
      offerLookupRetry(box, "Retry definition", () => showSenses(box, word, includeReferences));
    }
    if (!includeReferences) return;
    addContractionDetails(box, word);
    const contextRef = soundData().W.lex.contextual[word];
    if (contextRef) {
      const link=document.createElement("a");
      link.href=contextRef.url; link.target="_blank"; link.rel="noopener noreferrer";
      link.textContent="Pronunciation reference · "+contextRef.source;
      const p=document.createElement("p"); p.append(link); box.prepend(p);
    }
  }
  function formatSenses(senses) {
    return senses.map(([pos, gloss, synonyms, antonyms, examples = []], i) => {
      const terms = synonyms.filter(word => !word.includes(" "));
      const phrases = synonyms.filter(word => word.includes(" "));
      const list = (label, values) => values.length
        ? `<p>${label} · ${esc(values.join(", "))}</p>` : "";
      const use = examples.length
        ? `<ul aria-label="Usage examples">${examples.map(text => `<li>${esc(text)}</li>`).join("")}</ul>` : "";
      const name = partNames[pos] || pos;
      return `<details open><summary>${esc(name)} · ${i + 1}</summary>${esc(gloss)}${
        list("Synonyms", terms)}${list("Related expressions", phrases)}${list("Antonyms", antonyms)}${use}</details>`;
    }).join("");
  }
  document.addEventListener("click", (e) => {
    const button = e.target.closest("[data-search]");
    if (button) go(button.dataset.search);
  });
  $("#bankBox").insertAdjacentHTML("beforeend", '<button class="ghost" id="undoSave" disabled>Undo word change</button>');
  const sameItems = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  let undo;
  function beforeBank(next, previous=bankRead()) {
    if (sameItems(previous, next)) return;
    undo = {previous, next};
    $("#undoSave").disabled = false;
    $("#undoSave").textContent = "Undo word change";
  }
  $("#undoSave").onclick = () => {
    if (!undo) return;
    if (!sameItems(bankRead(), undo.next)) {
      renderBank();
      $("#undoSave").disabled = true;
      collections.report("Saved words changed elsewhere. Kept the latest words.");
      return;
    }
    const redo = undo.redo;
    bankWrite(undo.previous);
    undo.redo = !redo;
    $("#undoSave").textContent = redo ? "Undo word change" : "Redo word change";
  };
  const collections = setupCollections({bankRead, bankWrite});
  $("#padStats").insertAdjacentHTML(
    "afterend",
    '<details id="beats"><summary>Cadence & repeated words</summary><div></div></details>',
  );
  // Suggest only documented synonyms. Keep the lyric untouched and let the
  // writer choose a sense and save words to the bank.
  const toolsBox = document.createElement("details");
  toolsBox.id = "swapWords";
  toolsBox.innerHTML =
    '<summary>Alternatives for a lyric</summary><label>Word in your lyrics <select id="swapPick"></select></label><div aria-live="polite" id="swapResults"></div>';
  $("#beats").after(toolsBox);
  let pickRequest = 0, alternativeSignature = "";
  function invalidateAlternatives() {
    pickRequest++;
    alternativeSignature = "";
    if (toolsBox.open) $("#swapResults").textContent = "Updating lyric alternatives…";
  }
  function alternativeComparison(word) {
    const { W, selectableReadings } = soundData();
    const occurrences=analyzed.flatMap(line=>line.words||[]).filter(w=>w.norm===word);
    const readings=new Map();
    for(const occurrence of occurrences){
      if(!occurrence.known)continue;
      const available=selectableReadings(word);
      const ph=occurrence.selected==null ? W.info.get(word)?.prons[0] : available[occurrence.selected];
      if(ph?.length)readings.set(ph.join(" "),ph);
    }
    const source=readings.size===1 ? readings.values().next().value : null;
    const hint=readings.size>1
      ? "This word has different pronunciations in your lyrics. Same-stress and same-ending labels are omitted."
      : source
        ? (occurrences.every(w=>w.selected!=null) ? "Chosen pronunciation" : "Default pronunciation used in the pad") + " · " + source.join(" ")
        : "No verified pronunciation to compare.";
    return {source,hint,signature:JSON.stringify([word,hint])};
  }
  async function showAlternatives() {
    const id = ++pickRequest,
      word = value("swapPick"),
      box = $("#swapResults");
    if (!word || !toolsBox.open || pad.value!==analyzedText) {
      alternativeSignature="";
      return;
    }
    const comparison=alternativeComparison(word);
    alternativeSignature=comparison.signature;
    box.textContent = "Looking up synonyms…";
    try {
      const senses = await sensesFor(word);
      if (id !== pickRequest || value("swapPick")!==word || pad.value!==analyzedText || !toolsBox.open) return;
      const { W, keys } = soundData(),
        source = comparison.source;
      const blocks = senses
        .map(([pos, gloss, syn]) => {
          const options = syn
            .map((text) => {
              const ph = SoundSearch.resolve(text, W);
              if (ph.missing.length || ph.estimated || !ph.variants.length)
                return null;
              const p = ph.variants[0];
              const meter =
                source && SoundSearch.stress(p) === SoundSearch.stress(source);
              const rhymes = source && keys(p).perfect === keys(source).perfect;
              return {
                text,
                score: 2 * Number(!!rhymes) + Number(!!meter),
                label: [
                  SoundSearch.stress(p).length + " syll.",
                  meter ? "same stress" : "",
                  rhymes ? "same ending" : "",
                ]
                  .filter(Boolean)
                  .join(" · "),
              };
            })
            .filter(Boolean)
            .sort((a, b) => b.score - a.score);
          return options.length
            ? "<p><b>" +
                esc(pos) +
                "</b> · " +
                esc(gloss) +
                "</p>" +
                options
                  .map(
                    (x) =>
                      '<div class="bankitem"><span class="banktxt">' +
                      esc(x.text) +
                      " · " +
                      x.label +
                      "</span>" +
                      starBtn(x.text, "word") +
                      "</div>",
                  )
                  .join("")
            : "";
        })
        .join("");
      box.innerHTML = '<p class="hint">'+esc(comparison.hint)+
        ' · Sound tags use each synonym’s default pronunciation. Choose the intended dictionary sense.</p>' +
        (blocks
        ? blocks +
          '<p><a href="data/WordNet-LICENSE.txt" target="_blank" rel="noopener">WordNet 3.0 · Princeton University</a></p>'
        : "No synonyms with known pronunciations for this form.");
    } catch (err) {
      if (id === pickRequest && value("swapPick")===word && pad.value===analyzedText && toolsBox.open)
        offerLookupRetry(box, "Retry synonyms", showAlternatives);
      console.warn("Synonyms", err);
    }
  }
  toolsBox.ontoggle = showAlternatives;
  $("#swapPick").onchange = showAlternatives;
  // Keep edits in this tab only. Bound both the depth and the amount of
  // retained text so a long song doesn't multiply memory use on a phone.
  const past = [], future = [];
  const undoPad = document.createElement("button");
  const redoPad = document.createElement("button");
  undoPad.className = redoPad.className = "ghost";
  undoPad.type = redoPad.type = "button";
  undoPad.textContent = "Undo edit";
  redoPad.textContent = "Redo edit";
  $("#padClear").before(undoPad, redoPad);

  // Bind choices to the exact line and token position, never to a global spelling.
  const readingKey = "rhymer-pad-readings";
  const stored = read(readingKey, {});
  let overrides = stored && typeof stored === "object" && !Array.isArray(stored) ? stored : {};
  // History shares immutable reading maps. A text edit only moves choices
  // with a unique unchanged line. Never guess which repeated chorus moved.
  function setReadings(next) {
    if (next === overrides) return;
    invalidatePersonalResults();
    invalidateAlternatives();
    overrides = next;
    if (Object.keys(next).length) save(readingKey, next);
    else deviceStore.removeItem(readingKey);
  }
  function uniqueLines(lines) {
    const positions = new Map();
    lines.forEach((line, i) => positions.set(line, positions.has(line) ? null : i));
    return positions;
  }
  function alignReadings(previous, text) {
    const ids = Object.keys(overrides);
    if (!ids.length) return;
    const lines = text.split("\n"), next = {};
    let oldIndex, newIndex, changed = false;
    for (const id of ids) {
      const saved = overrides[id];
      if (typeof saved?.line !== "string" || !saved.words || String(+id) !== id) {
        changed = true;
        continue;
      }
      if (lines[id] === saved.line) {
        next[id] = saved;
        continue;
      }
      changed = true;
      if (previous == null) continue;
      oldIndex ??= uniqueLines(previous.split("\n"));
      newIndex ??= uniqueLines(lines);
      const destination = newIndex.get(saved.line);
      if (oldIndex.get(saved.line) === +id && destination != null) next[destination] = saved;
    }
    if (changed) setReadings(next);
  }
  alignReadings(null, pad.value);
  function padSnapshot() {
    return {
      text: pad.value, readings: overrides, start: pad.selectionStart, end: pad.selectionEnd,
      direction: pad.selectionDirection, scroll: pad.scrollTop,
    };
  }
  function pushEdit(stack, entry) {
    stack.push(entry);
    let size = 0;
    for (let i = stack.length - 1; i >= 0; i--) {
      size += stack[i].text.length;
      if (i < stack.length - 1 && (stack.length - i > 40 || size > 600000)) {
        stack.splice(0, i + 1);
        break;
      }
    }
  }
  function updateHistoryButtons() {
    undoPad.disabled = !past.length;
    redoPad.disabled = !future.length;
  }
  let current = padSnapshot(), before = null, group = "", lastTime = 0;
  // A separate cut and paste is an identity-preserving move only when the
  // browser reports both real operations and the exact whole-line clipboard
  // payload is inserted at another line boundary. Keep this evidence in the
  // tab, never in persistent storage or a custom clipboard format.
  let cutCandidate = null, pendingCut = null, pasteCandidate = null;
  const lineOffset = (text, at) => text.slice(0, at).split("\n").length - 1;
  const lineBoundary = (text, at) => at === 0 || text[at-1] === "\n";
  function clearCutEvidence() {
    cutCandidate = pendingCut = pasteCandidate = null;
  }
  document.addEventListener("copy", clearCutEvidence, true);
  document.addEventListener("cut", clearCutEvidence, true);
  pad.addEventListener("cut", () => {
    clearCutEvidence();
    const snap = padSnapshot(), chunk = snap.text.slice(snap.start, snap.end);
    if (chunk.length <= 60000 && lineBoundary(snap.text, snap.start) && chunk.endsWith("\n")) {
      cutCandidate = {
        ...snap, chunk, first: lineOffset(snap.text, snap.start),
        count: chunk.split("\n").length - 1,
        expected: snap.text.slice(0,snap.start)+snap.text.slice(snap.end),
      };
    }
  });
  pad.addEventListener("paste", event => {
    pasteCandidate = null;
    const snap = padSnapshot();
    const chunk = event.clipboardData?.getData("text/plain")?.replace(/\r\n?/g,"\n");
    if (chunk?.endsWith("\n") && chunk.length <= 60000 &&
        snap.start === snap.end && lineBoundary(snap.text,snap.start)) {
      // Even an ordinary paste of duplicate lines must shift the original
      // occurrences, not transfer their pronunciation to newly pasted text.
      pasteCandidate = {
        ...snap, cut: pendingCut?.chunk === chunk ? pendingCut : null,
        count: chunk.split("\n").length - 1,
        first: lineOffset(snap.text,snap.start),
        expected: snap.text.slice(0,snap.start)+chunk+snap.text.slice(snap.start),
      };
    }
    pendingCut = null;
  });
  function applyCutOrPaste(event) {
    if (event.inputType === "deleteByCut" && cutCandidate &&
        cutCandidate.text === current.text && pad.value === cutCandidate.expected) {
      const cut = cutCandidate, next = {}, moved = {};
      for (const [id,saved] of Object.entries(overrides)) {
        const i = +id;
        if (i >= cut.first && i < cut.first+cut.count)
          moved[i-cut.first] = saved;
        else next[i >= cut.first+cut.count ? i-cut.count : i] = saved;
      }
      pendingCut = { chunk:cut.chunk, count:cut.count, moved };
      cutCandidate = pasteCandidate = null;
      setReadings(next);
      return true;
    }
    if (event.inputType === "insertFromPaste" && pasteCandidate &&
        pasteCandidate.text === current.text && pad.value === pasteCandidate.expected) {
      const move = pasteCandidate, next = {};
      for (const [id,saved] of Object.entries(overrides)) {
        const i = +id;
        next[i >= move.first ? i+move.count : i] = saved;
      }
      for (const [id,saved] of Object.entries(move.cut?.moved || {}))
        next[move.first + +id] = saved;
      clearCutEvidence();
      setReadings(next);
      return true;
    }
    if (pad.value !== current.text) clearCutEvidence();
    return false;
  }
  pad.addEventListener("beforeinput", () => { before = padSnapshot(); });
  pad.addEventListener("blur", () => {
    current = padSnapshot();
    group = "";
    before = null;
  });
  pad.addEventListener("compositionstart", () => { group = ""; });
  function rememberPad(event) {
    if (event.type === "input" || pad.value !== current.text) {
      invalidatePersonalResults();
      invalidateAlternatives();
    }
    if (!applyCutOrPaste(event)) alignReadings(current.text, pad.value);
    const next = padSnapshot();
    const prior = before && before.text === current.text ? before : current;
    before = null;
    if (current.text === next.text) return;
    // Group contiguous keystrokes, but isolate replacements, pasted lyrics,
    // section tags, clear actions and separate keyboard compositions.
    const now = performance.now();
    const type = event.inputType;
    const typing = prior.start === prior.end &&
      ((type === "insertText" && event.data?.length === 1) ||
        type === "deleteContentBackward" || type === "deleteContentForward");
    const kind = event.isComposing ? "composition" : typing ? type : "";
    const continuing = kind && kind === group &&
      (event.isComposing || (now - lastTime < 900 && prior.start === current.end));
    if (!continuing) pushEdit(past, prior);
    future.length = 0;
    current = next;
    group = kind;
    lastTime = now;
    updateHistoryButtons();
  }
  function restoreEdit(from, to) {
    if (!from.length) return;
    clearCutEvidence();
    pushEdit(to, padSnapshot());
    current = from.pop();
    group = "";
    before = null;
    setReadings(current.readings);
    pad.value = current.text;
    pad.setSelectionRange(current.start, current.end, current.direction);
    pad.scrollTop = current.scroll;
    // Autosave and reanalyze without recording the restoration as a new edit.
    pad.dispatchEvent(new Event("input"));
    updateHistoryButtons();
  }
  pad.addEventListener("input", rememberPad);
  $("#padClear").addEventListener("click", rememberPad);
  undoPad.onclick = () => restoreEdit(past, future);
  redoPad.onclick = () => restoreEdit(future, past);
  updateHistoryButtons();
  const picker = document.createElement("details");
  picker.id = "padReadings";
  picker.hidden = true;
  picker.innerHTML = `
    <summary>Choose pronunciations <span id="readingCount"></span></summary>
    <p>Choose one word's reading without changing lyrics. Choices follow unique moves or verified whole-line cut/paste. Ambiguous moves reset; Undo restores choices.</p>
    <label>Line<select id="readingLine"></select></label>
    <label>Word position<select id="readingWord"></select></label>
    <div id="readingReview" role="region" aria-label="Stanza reading comparison"></div>
    <label>Read as<select id="readingSound"></select></label>
    <p id="readingFeedback" role="status"></p>`;
  $("#beats").before(picker);
  const linePick = $("#readingLine"), wordPick = $("#readingWord"), soundPick = $("#readingSound");
  let analyzed = [], analyzedText = "";
  function padReadings(text) {
    const lines = text.split("\n"), active = {};
    for (const [id, saved] of Object.entries(overrides)) {
      if (lines[id] === saved.line) active[id] = saved.words;
    }
    return Object.keys(active).length ? active : undefined;
  }
  function available(word) {
    const { W, selectableReadings } = soundData();
    const base = word.base || word.norm;
    const alternate = SoundSearch.alternateSpelling(base);
    return word.known && (selectableReadings(base).length > 1 ||
      (alternate && ["dict", "derived"].includes(W.info.get(alternate)?.conf)));
  }
  function options(select, items) {
    const prior = select.value;
    select.replaceChildren(...items);
    if (items.some(item => item.value === prior)) select.value = prior;
  }
  const vowelGuide = {
    AA:"father", AE:"cat", AH:"cup", AO:"law", AW:"now", AY:"sky", EH:"bed",
    ER:"bird", EY:"day", IH:"sit", IY:"see", OW:"go", OY:"boy", UH:"book", UW:"blue",
  };
  function showReadingReview() {
    const box = $("#readingReview");
    const wasOpen = box.querySelector("button")?.getAttribute("aria-expanded")==="true";
    box.replaceChildren();
    if (!analyzed[linePick.value]?.words[wordPick.value]) return;
    const advice = window.StanzaReadingReview.compare(analyzed,+linePick.value,+wordPick.value,value("padPlan"));
    if (advice.status === "not-ending") {
      box.textContent = "Stanza comparison is for line endings. Choose this internal word by meaning or delivery.";
      return;
    }
    if (!advice.candidates.length) {
      box.textContent = "No competing ordinary recorded ending readings. Performance choices are manual.";
      return;
    }
    const title = document.createElement("p");
    title.textContent = "Whole-stanza comparison" + (advice.slot ? " · target "+advice.slot : "") + " · "+advice.peers+" other eligible endings";
    const explanation = document.createElement("p");
    const supported = advice.candidates.find(c=>c.phones===advice.preferred&&!c.spelling);
    explanation.textContent = supported
      ? "Stronger rhyme evidence: " + (readingExample(supported.norm,supported.phones.split(" "))||supported.phones) +
        " ("+supported.certainExact+" definite exact)."
      : "No decisive reading. Choose by meaning or delivery.";
    const note=document.createElement("p");
    note.textContent="Meaning is not inferred. Nothing is changed automatically.";
    box.append(title,explanation,note);
    const details=document.createElement("div"), toggle=document.createElement("button");
    details.id="readingReviewDetails";
    details.hidden=!wasOpen;
    toggle.type="button";
    toggle.className="ghost";
    toggle.textContent="Compare all readings";
    toggle.setAttribute("aria-controls",details.id);
    toggle.setAttribute("aria-expanded",String(!!wasOpen));
    toggle.onclick=()=>{
      details.hidden=!details.hidden;
      toggle.setAttribute("aria-expanded",String(!details.hidden));
    };
    box.append(toggle);
    const list = document.createElement("ul");
    for (const candidate of advice.candidates) {
      const item = document.createElement("li"), label = document.createElement("strong");
      const example=readingExample(candidate.norm,candidate.phones.split(" "));
      label.textContent = (example || candidate.norm) + " · " + candidate.phones +
        (candidate.phones===advice.preferred&&!candidate.spelling?" · stronger rhyme evidence":"") +
        (candidate.selected?" · chosen":"") + (candidate.spelling?" · explicit spelling alternative":"");
      item.append(label);
      const detail=document.createElement("p");
      const refs = (n, lines) => n + (lines.length ? " (lines "+lines.join(", ")+(n>lines.length?", …":"")+")" : "");
      detail.textContent = !candidate.anchored ? "No stressed rhyme anchor." :
        "Definite exact: "+refs(candidate.certainExact,candidate.exactLines)+
        " · possible exact: "+refs(candidate.possibleExact,candidate.possibleLines)+
        " · family: "+refs(candidate.certainFamily+candidate.possibleFamily,candidate.familyLines)+
        (candidate.conflicts?" · other target slot: "+refs(candidate.conflicts,candidate.conflictLines):"");
      item.append(detail);list.append(item);
    }
    details.append(list);
    const caveat=document.createElement("p");
    caveat.textContent="Possible matches depend on another unchosen reading. Repeated endings do not count as extra evidence.";
    details.append(caveat);
    box.append(details);
  }
  function showSounds() {
    const word = analyzed[linePick.value]?.words[wordPick.value];
    showReadingReview();
    soundPick.replaceChildren(new Option("Automatic", ""));
    if (!word) return;
    const base = word.base || word.norm;
    for (const norm of [base, SoundSearch.alternateSpelling(base)]) {
      const entry = soundData().W.info.get(norm);
      if (!entry || entry.conf === "g2p") continue;
      soundData().selectableReadings(norm).forEach((ph, index) => {
        const count = SoundSearch.stress(ph).length;
        const vowel = ph.find(p => p.endsWith("1")) || ph.find(p => p.endsWith("2"));
        const clue = vowel && vowelGuide[vowel.slice(0,-1)];
        const perf = soundData().W.lex.performance[norm]?.choices[index-entry.prons.length];
        const label = (perf ? "Performance only · "+perf.label : (readingExample(norm, ph) || norm)) + (clue ? " · vowel in " + clue : "") +
          (perf ? "" : " · " + count + (count===1 ? " syllable" : " syllables")) + " · " + ph.join(" ");
        const opt = new Option(label, JSON.stringify({norm, phones:ph.join(" ")}));
        if(perf) opt.title=soundData().W.lex.performance[norm].note;
        opt.selected = word.norm === norm && word.selected === index;
        soundPick.add(opt);
      });
    }
  }
  function showWords() {
    const items = [];
    analyzed[linePick.value]?.words.forEach((word, i) => {
      if (available(word)) items.push(new Option((i+1) + " · " + word.word, i));
    });
    options(wordPick, items);
    showSounds();
  }
  function showLines() {
    const items = [];
    analyzed.forEach((line,i) => {
      if (line.words.some(available))
        items.push(new Option((i+1) + " · " + line.text.trim().slice(0,60), i));
    });
    options(linePick, items);
    showWords();
  }
  picker.ontoggle = () => { if (picker.open) showLines(); };
  linePick.onchange = showWords;
  wordPick.onchange = showSounds;
  soundPick.onchange = () => {
    if (pad.value !== analyzedText || !analyzed[linePick.value]) return;
    const i = linePick.value, j = wordPick.value;
    const next = {...overrides}, words = {...next[i]?.words};
    if (soundPick.value) words[j] = JSON.parse(soundPick.value);
    else delete words[j];
    if (Object.keys(words).length) next[i] = {line:analyzed[i].text, words};
    else delete next[i];
    setReadings(next);
    // A new pronunciation choice after undo is a new editing branch.
    // Do not let a stale redo silently overwrite that explicit choice.
    clearCutEvidence();
    future.length = 0;
    updateHistoryButtons();
    current = padSnapshot();
    $("#readingFeedback").textContent = "Line " + (+i+1) + ", word " + (+j+1) + " · " + soundPick.selectedOptions[0].text;
    padAnalyze();
  };
  function brokenLineNotes(stanza, W, isV, strip, tail) {
    const splits = [];
    for (let i = 1; i < stanza.length; i++) {
      const [previous, number] = stanza[i - 1];
      const left = previous.text.match(/\b([a-z]+)([-‐‑])?\s*$/i);
      const right = stanza[i][0].text.match(/^\s*([a-z]+)\b/i);
      if (!left || !right) continue;
      const before = left[1].toLowerCase(), after = right[1].toLowerCase();
      const marked = !!left[2];
      const entry = W.info.get(before + after);
      if (entry?.conf !== "dict" || (!marked && (!entry.pos.length || before.length < 2 || after.length < 2)))
        continue;
      splits.push({ before, after, entry, marked, number });
    }
    if (!splits.length) return [];
    const rhymeKey = reading => tail(reading).map(strip).join(" ") + "/" +
      SoundSearch.stress(tail(reading)).replaceAll("2", "1");
    const ends = new Map();
    for (const [line, number] of stanza) {
      const word = line.words.at(-1);
      if (!word?.known) continue;
      const prons = W.info.get(word.norm)?.prons || [];
      const active = word.selected == null ? prons : [soundData().selectableReadings(word.norm)[word.selected]].filter(Boolean);
      for (const reading of active) {
        if (!reading.some(isV)) continue;
        const key = rhymeKey(reading);
        if (!ends.has(key)) ends.set(key, []);
        // Two different spellings are enough to find a non-repeated peer.
        const peers = ends.get(key);
        if (peers.length < 2 && !peers.some(peer => peer.word === word.norm))
          peers.push({ word: word.norm, number });
      }
    }
    const notes = [];
    for (const { before, after, entry, marked, number } of splits) {
      const fragment = W.info.get(before);
      const readings = fragment?.conf === "dict" ? fragment.prons : [];
      let peer;
      for (const reading of readings) {
        if (!reading.some(isV) || !entry.prons.some(whole =>
          whole.length > reading.length && whole.slice(reading.length).some(isV) &&
          reading.every((phone, i) => strip(phone) === strip(whole[i])))) continue;
        peer = ends.get(rhymeKey(reading))?.find(other => other.word !== before && other.number !== number);
        if (peer) break;
      }
      const split = `lines ${number}–${number + 1} · ${before}-${after}`;
      if (peer) notes.push(`${marked ? "Broken rhyme" : "Possible broken rhyme"} on ${split} · “${before}” rhymes with “${peer.word}” on line ${peer.number}`);
      else if (marked) notes.push(`Broken word on ${split}`);
    }
    return notes;
  }
  function scan(lines) {
    if (analyzedText !== pad.value) $("#readingFeedback").textContent = "";
    analyzedText = pad.value;
    analyzed = lines || [];
    picker.hidden = !analyzed.some(line => line.words.some(available));
    const count = analyzed.reduce((n,line)=>n+line.words.filter(w=>w.selected!=null).length,0);
    $("#readingCount").textContent = count ? " · " + count + " chosen" : "";
    if (picker.open) showLines();
    if (!lines) {
      // Drop stale derived content and invalidate in-flight synonym lookups.
      pickRequest++;
      $("#swapPick").replaceChildren();
      $("#swapResults").textContent = "Lyric analysis unavailable.";
      $("#beats div").replaceChildren();
      $("#beats .links")?.remove();
      return 0;
    }
    // Group by the last two or more vowels and all intervening phones.
    // A repeated hook should yield a line list instead of every pair.
    const groups = new Map();
    const links = [];
    const { W, isV, strip, tail } = soundData();
    let stanza = [];
    function flushGroups() {
      links.push(...brokenLineNotes(stanza, W, isV, strip, tail));
      stanza = [];
      const seen = new Set();
      for (const group of [...groups.values()].reverse()) {
        if (!group.distinct) continue;
        const ids = group.lines.join(", ");
        if (seen.has(ids)) continue;
        seen.add(ids);
        links.push("Lines " + ids + " · " + group.count + " matching syllables");
      }
      groups.clear();
    }
    for (const [i, line] of lines.entries()) {
      if (!line.words.length) {
        flushGroups();
        continue;
      }
      stanza.push([line, i + 1]);
      // A missing reading breaks the suffix. Skipping it would splice
      // separate sounds together or even rhyme the wrong final word.
      const suffix = [];
      for (let j = line.words.length - 1; j >= Math.max(0, line.words.length - 5); j--) {
        const word = line.words[j], record = W.info.get(word.norm);
        const chosen=soundData().selectableReadings(word.norm)[word.selected??0];
        if (!word.known || record?.conf === "g2p" || !chosen?.length) break;
        suffix.unshift({ word: word.norm, phones: chosen });
      }
      const phones = suffix.flatMap(reading => reading.phones);
      let count = 0, offset = phones.length;
      for (let j = suffix.length - 1; j >= 0; j--) {
        const reading = suffix[j];
        offset -= reading.phones.length;
        for (let k = reading.phones.length - 1; k >= 0; k--) {
          if (!isV(reading.phones[k]) || ++count < 2) continue;
          const key = phones.slice(offset + k).map(strip).join(" ");
          // Compare the words contributing to this sound, so a common last
          // word does not hide a rhyme or turn a repeated phrase into one.
          const words = suffix.slice(j).map(reading => reading.word).join(" ");
          if (!groups.has(key))
            groups.set(key, { count, words, lines: [], distinct: false });
          const group = groups.get(key);
          group.lines.push(i + 1);
          if (words !== group.words) group.distinct = true;
        }
      }
    }
    flushGroups();
    $("#beats").querySelector(".links")?.remove();
    const linksBox = document.createElement("p");
    linksBox.className = "links";
    linksBox.textContent = links.join(" / ");
    $("#beats").append(linksBox);

    const counts = new Map();
    let estimates = 0;
    const bars = lines.map((line, i) => {
      const words = line.words || [];
      for (const { norm, known } of words) {
        if (!known || W.info.get(norm)?.conf === "g2p") estimates++;
        counts.set(norm, (counts.get(norm) || 0) + 1);
      }
      return words.length
        ? "<p>" +
            (i + 1) +
            " · " +
            words
              .map((w) =>
                esc(w.stress.replaceAll("/", "●").replaceAll("u", "○")),
              )
              .join(" ") +
            "</p>"
        : "";
    });
    const current = value("swapPick");
    $("#swapPick").innerHTML = [...counts.keys()]
      .filter((w) => /^[a-z]/.test(w))
      .map((w) => "<option>" + esc(w) + "</option>")
      .join("");
    if (counts.has(current)) $("#swapPick").value = current;
    if (!value("swapPick")) {
      $("#swapResults").textContent = "Type a lyric first.";
      pickRequest++;
      alternativeSignature="";
    } else if (toolsBox.open && (value("swapPick") !== current ||
      alternativeComparison(value("swapPick")).signature !== alternativeSignature)) showAlternatives();
    $("#beats div").innerHTML =
      "● Strong · ○ Weak · dictionary estimate" +
      (estimates ? " · ? Unknown stress" : "") + "<p>" +
      [...counts]
        .filter(([, n]) => n > 1)
        .sort((a, b) => b[1] - a[1])
        .map(([w, n]) => esc(w) + " ×" + n)
        .join(", ") +
      "</p>" +
      bars.join("");
    return estimates;
  }
  return { find, restore, beforeTabChange, beforeBank, scan, padReadings };
})();
