// The phone build namespaces this key alongside its other device storage.
(() => {
  const area = document.getElementById("pad");
  const panel = document.createElement("details");
  panel.id = "versions";
  panel.innerHTML =
    '<summary>Draft history &amp; import</summary><button type="button" class="ghost" id="snapshot">Save a version</button><p><label>Import a text file <input type="file" accept=".txt,text/plain" id="importLyrics"></label></p><p role="status"></p><div></div>';
  area.closest(".padgrid").after(panel);
  const status = panel.querySelector("p[role]");
  const list = panel.querySelector("div");
  const key = "rhymer-snapshots-v1";
  let versions = [];
  let timer;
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
  function render() {
    list.replaceChildren();
    for (const v of versions) {
      const detail = document.createElement("details"),
        label = document.createElement("summary"),
        sample = document.createElement("pre"),
        restore = document.createElement("button");
      label.textContent =
        new Date(v.at).toLocaleString() +
        " · " +
        (v.manual ? "Saved" : "Auto") +
        " · " +
        v.text.trim().slice(0, 38);
      sample.textContent = v.text;
      restore.className = "ghost";
      restore.type = "button";
      restore.textContent = "Restore version";
      restore.onclick = () => replace(v.text);
      detail.append(label, sample, restore);
      list.append(detail);
    }
  }
  panel.ontoggle = () => {
    if (panel.open && refresh()) render();
  };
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
    clearTimeout(timer);
    timer = setTimeout(() => save(area.value), 12000);
  });
  area.addEventListener("beforeinput", () => {
    if (area.selectionStart === 0 && area.selectionEnd === area.value.length)
      save(area.value);
  });
  area.addEventListener("beforelyricsclear", event => {
    if (!save(area.value)) event.preventDefault();
  });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) save(area.value);
  });
  addEventListener("pagehide", () => save(area.value));
})();
