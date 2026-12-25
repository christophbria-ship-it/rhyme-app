// The phone build namespaces this key alongside its other device storage.
(() => {
  const area = document.getElementById("pad");
  const panel = document.createElement("details");
  panel.id = "versions";
  panel.innerHTML =
    '<summary>Draft history &amp; import</summary><button type="button" class="ghost" id="snapshot">Save a version</button><p><label>Import a text file <input type="file" accept=".txt,text/plain" id="importLyrics"></label></p><p role="status"></p><div></div>';
  // Keep history with the editor controls, above asynchronously populated
  // line analysis on narrow screens. Otherwise a late analysis can move the
  // summary between touchstart and click and send the first tap elsewhere.
  area.closest(".padgrid").querySelector(".pad-editor-tools").append(panel);
  const status = panel.querySelector("p[role]");
  const list = panel.querySelector("div");
  const key = "rhymer-snapshots-v1";
  const openKey = "rhymer-snapshots-open";
  let versions = [];
  let timer;
  function cancelAutosave() {
    if (timer !== undefined) clearTimeout(timer);
    timer = undefined;
  }
  function readHistory() {
    const stored = JSON.parse(localStorage.getItem(key) || "[]");
    if (
      !Array.isArray(stored) ||
      stored.some((v) => typeof v?.text !== "string" || !Number.isFinite(v.at))
    )
      throw Error("Invalid saved versions");
    return stored;
  }
  function refresh() {
    try {
      versions = readHistory();
      return true;
    } catch (e) {
      status.textContent = "Cannot read draft history. Download your lyrics.";
      window.deviceHealth?.log("Draft history read", e);
      return false;
    }
  }
  function save(text, manual = false) {
    // Other tabs may have saved versions since the pad opened.
    if (!refresh()) return false;
    const same = versions[0]?.text === text;
    if (!text.trim() || (same && (!manual || versions[0].manual))) {
      if (manual)
        status.textContent = text.trim()
          ? "Already saved."
          : "Write some lyrics first.";
      cancelAutosave();
      return true;
    }
    const next = [{ at: Date.now(), text, manual }, ...versions.slice(same ? 1 : 0)];
    let automatic = 0;
    const kept = next.filter((v) => v.manual || ++automatic <= 20);
    try {
      localStorage.setItem(key, JSON.stringify(kept));
    } catch (e) {
      status.textContent = "Version not saved. Download your lyrics.";
      window.deviceHealth?.log("Draft history write", e);
      return false;
    }
    versions = kept;
    // A successful manual/lifecycle/automatic save supersedes the pending
    // timer. Keep it armed on failure so a transient storage error can retry.
    cancelAutosave();
    if (manual) status.textContent = "Version saved.";
    if (panel.open) render();
    return true;
  }
  function replace(text) {
    if (text === area.value) return;
    if (
      area.value.trim() &&
      !confirm("Save the current lyrics in history and replace the pad?")
    )
      return;
    if (!save(area.value, true)) return;
    area.value = text;
    area.dispatchEvent(new Event("input", { bubbles: true }));
    area.focus();
    status.textContent = "Loaded into the lyrics pad.";
  }
  let renderedVersions = new Map();
  function render() {
    // Autosave can occur while a writer is viewing a version or reaching for
    // Restore. Keep unchanged DOM nodes, expanded state and keyboard focus.
    // Text is used only in this in-memory key, never in the document or URL.
    const next = new Map(), occurrences = new Map();
    const active = document.activeElement;
    const focusWasInList = list.contains(active);
    versions.forEach((v, index) => {
      const identity = JSON.stringify([v.at, v.text]);
      const ordinal = occurrences.get(identity) || 0;
      occurrences.set(identity, ordinal + 1);
      const id = identity + ":" + ordinal;
      let detail = renderedVersions.get(id);
      if (!detail) {
        detail = document.createElement("details");
        const label = document.createElement("summary");
        const sample = document.createElement("pre");
        const restore = document.createElement("button");
        sample.textContent = v.text;
        restore.className = "ghost";
        restore.type = "button";
        restore.textContent = "Restore version";
        restore.onclick = () => replace(v.text);
        detail.append(label, sample, restore);
      }
      const description =
        new Date(v.at).toLocaleString() +
        " · " +
        (v.manual ? "Saved" : "Auto") +
        " · " +
        v.text.trim().slice(0, 38);
      if (detail.firstChild.textContent !== description)
        detail.firstChild.textContent = description;
      if (list.children[index] !== detail)
        list.insertBefore(detail, list.children[index] || null);
      next.set(id, detail);
    });
    for (const [id, detail] of renderedVersions)
      if (!next.has(id)) detail.remove();
    renderedVersions = next;
    if (focusWasInList && active.isConnected && document.activeElement !== active)
      active.focus({ preventScroll: true });
  }
  // Keep the user's disclosure preference through reload. This avoids
  // requiring another tap while the pad and its analysis are still relaying
  // out after a cold/offline restore. No lyric text is stored in this key.
  function rememberDisclosure() {
    try {
      localStorage.setItem(openKey, panel.open ? "1" : "0");
    } catch (error) {
      window.deviceHealth?.log("Draft history disclosure save", error);
    }
  }
  panel.ontoggle = () => {
    rememberDisclosure();
    if (panel.open && refresh()) render();
  };
  try {
    panel.open = localStorage.getItem(openKey) === "1";
    if (panel.open && refresh()) render();
  } catch (error) {
    window.deviceHealth?.log("Draft history disclosure restore", error);
  }
  panel.querySelector("#snapshot").onclick = () => save(area.value, true);
  panel.querySelector("#importLyrics").onchange = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    e.target.value = "";
    if (file.size > 1024 * 1024) {
      status.textContent = "Choose a text file under 1 MB.";
      return;
    }
    const before = area.value;
    try {
      const text = await file.text();
      if (!text.trim() || text.includes("\0")) {
        status.textContent = "Choose a nonempty lyrics text file.";
        return;
      }
      if (before !== area.value) {
        status.textContent =
          "Lyrics changed during import. Choose the file again.";
        return;
      }
      replace(text);
    } catch (e) {
      status.textContent = "Cannot open file.";
      window.deviceHealth?.log("Draft import", e);
    }
  };
  area.addEventListener("input", () => {
    cancelAutosave();
    timer = setTimeout(() => {
      timer = undefined;
      save(area.value);
    }, 12000);
  });
  area.addEventListener("beforeinput", () => {
    if (area.selectionStart === 0 && area.selectionEnd === area.value.length)
      save(area.value);
  });
  area.addEventListener("beforelyricsclear", event => {
    if (!save(area.value)) event.preventDefault();
  });
  area.addEventListener("beforedraftadopt",event=>{
    if(!save(area.value,true))event.preventDefault();
    else if(event.detail)event.detail.saved=true;
  });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) { rememberDisclosure(); save(area.value); }
  });
  addEventListener("pagehide", () => { rememberDisclosure(); save(area.value); });
})();
