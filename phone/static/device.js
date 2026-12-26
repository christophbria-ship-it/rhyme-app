// No uploads. Keep only sanitized stack locations and aggregate timings.
(() => {
  const report = { errors: [], searches: [], capturedRows: [], frameOpportunities: [],
    startup: { domReadyMs: null, dictionaryReadyMs: null },
    capture: { active: false, startedAt: null, endedAt: null } };
  let visibilityEpoch = 0, captureEpoch = 0;
  document.addEventListener("visibilitychange", () => visibilityEpoch++);
  function remember(list, ms) {
    if (!Number.isFinite(ms) || ms < 0) return;
    list.push(ms);
    if (list.length > 100) list.shift();
  }
  function startupReady() {
    report.startup.domReadyMs = Math.round(performance.now());
    // Observe the existing dictionary promise; never trigger an extra load.
    window.RHYME_READY?.then(() => {
      report.startup.dictionaryReadyMs = Math.round(performance.now());
    }, () => {});
  }
  if (document.readyState === "loading")
    document.addEventListener("DOMContentLoaded", startupReady, { once: true });
  else startupReady();
  const {build,packIntegrity} = document.currentScript.dataset;
  function log(component, error) {
    const frames = String(error?.stack || "")
      .split("\n")
      .slice(1)
      .map((line) => {
        const match = line.match(/([A-Za-z-]+\.js:\d+:\d+)/);
        if (!match) return null;
        const fn = line.match(/at ([a-zA-Z0-9_.$]+) \(/)?.[1];
        return [fn, match[1]].filter(Boolean).join(" ");
      })
      .filter(Boolean);
    report.errors.push({
      at: new Date().toISOString(),
      severity: "error",
      component,
      type: /^[A-Za-z]+Error$/.test(error?.name) ? error.name : "Error",
      online: navigator.onLine,
      frames,
    });
    if (report.errors.length > 20) report.errors.shift();
  }
  window.addEventListener("error", (event) => log("Page", event.error));
  window.addEventListener("unhandledrejection", (event) =>
    log("Async operation", event.reason),
  );
  // SRI verifies the complete response before exposing its body. On known
  // slow links, budget the whole concurrent batch, not a single stalled-looking
  // request. Raw byte sizes conservatively cover servers without compression.
  // Keep normal/unknown-link deadlines and a finite cap for genuine stalls.
  function transferTimeout(normal, bytes) {
    const connection = navigator.connection;
    const rate = connection?.downlink;
    const type = connection?.effectiveType;
    const slow = ["slow-2g", "2g", "3g"].includes(type);
    if (!slow && !(Number.isFinite(rate) && rate > 0 && rate <= 1.5)) return normal;
    const fallback = type === "slow-2g" ? .05 : type === "2g" ? .15 : .7;
    const mbps = Number.isFinite(rate) && rate > 0 ? rate : fallback;
    const estimate = Math.ceil(bytes * 8 / (mbps * 1000) * 1.5 + 10000);
    return Math.min(300000, Math.max(normal, estimate));
  }
  window.deviceHealth = {
    transferTimeout,
    log,
    measure(ms, restoring = false) {
      remember(report.searches, Math.round(ms));
      if (report.capture.active && !restoring) remember(report.capturedRows, ms);
    },
    measureFrameOpportunity(started, signal, restoring = false) {
      // Two animation frames are a paint-opportunity proxy, not hardware
      // presentation timing. Ignore restored, superseded or hidden searches.
      if (!report.capture.active || restoring || !Number.isFinite(started) || signal?.aborted || document.hidden ||
          typeof requestAnimationFrame !== "function") return;
      const epoch = visibilityEpoch, capture = captureEpoch;
      const current = () => report.capture.active && captureEpoch === capture &&
        !signal?.aborted && !document.hidden && visibilityEpoch === epoch &&
        document.body.dataset.tab === "rhymes" &&
        document.querySelector("#status")?.dataset.state === "done";
      requestAnimationFrame(() => {
        if (!current()) return;
        requestAnimationFrame(() => {
          if (current()) remember(report.frameOpportunities, performance.now() - started);
        });
      });
    },
  };
  const panel = document.createElement("details");
  panel.id = "devicePanel";
  panel.innerHTML =
    '<summary>Offline data & diagnostics</summary><p>Save all available WordNet definitions and related-word data on this device. Voice playback depends on installed voices. Wiktionary and AI need a connection.</p><div class="device-actions"><button type="button" class="ghost" id="diagnose">Show local report</button><button type="button" class="ghost" id="pack" aria-describedby="packState">Save offline data</button></div><button type="button" class="ghost" id="timingCapture" aria-describedby="timingCaptureHint" aria-pressed="false">Start timing capture</button><p class="hint" id="timingCaptureHint">Optional, local to this tab. Records timing only, not words or lyrics.</p><div id="diagnosticCopyActions" hidden><button type="button" class="ghost" id="copyDiagnostic">Copy local report</button><p id="diagnosticCopyStatus" role="status"></p></div><p role="status" id="packState"></p><p><a href="update.html" target="_blank" rel="noopener">Check for app updates</a></p><pre hidden></pre>';
  // Keep the report action above asynchronously changing pack labels and
  // status. A completed storage check must not move a tapped button.
  // Keep diagnostics ahead of automatically growing rhyme results but
  // below the focused writing workspaces, whose first viewport is reserved
  // for the editor. Preserve the very same disclosure, report and state.
  const main = document.querySelector("main");
  function placePanel() {
    const tab = document.body.dataset.tab || location.hash.slice(1);
    if (tab === "line" || tab === "pad") {
      if (main.lastElementChild !== panel) main.append(panel);
    } else {
      // Keep the first Tab after the selected Rhymes tab within its panel,
      // starting at the actual search form instead of an auxiliary control.
      const rhymes = document.querySelector("#tab-rhymes");
      const anchor = rhymes.querySelector("#rangeHelp") || rhymes.querySelector("#f");
      if (anchor.nextElementSibling !== panel) anchor.after(panel);
    }
  }
  placePanel();
  new MutationObserver(placePanel).observe(document.body, {
    attributes: true, attributeFilter: ["data-tab"],
  });
  const captureButton = panel.querySelector("#timingCapture");
  captureButton.onclick = () => {
    captureEpoch++;
    report.capture.active = !report.capture.active;
    if (report.capture.active) {
      report.capturedRows = [];
      report.frameOpportunities = [];
      report.capture.startedAt = new Date().toISOString();
      report.capture.endedAt = null;
    } else report.capture.endedAt = new Date().toISOString();
    captureButton.textContent = report.capture.active ? "Stop timing capture" : "Start timing capture";
    captureButton.setAttribute("aria-pressed", String(report.capture.active));
  };
  panel.querySelector("#diagnose").onclick = () => {
    const view = panel.querySelector("pre");
    const summarize = (samples) => {
      const times = samples.slice().sort((a, b) => a - b);
      const display = ms => Number.isFinite(ms) ? Math.round(ms * 10) / 10 : null;
      const percentile = (p) => display(times[Math.ceil(times.length * p) - 1]);
      return { samples: times.length, median: percentile(0.5), p95: percentile(0.95),
        max: display(times.at(-1)), atOrOver100: times.filter(ms => ms >= 100).length };
    };
    view.textContent = JSON.stringify(
      {
        build,
        at: new Date().toISOString(),
        online: navigator.onLine,
        viewport: [innerWidth, innerHeight],
        controlled: !!navigator.serviceWorker?.controller,
        startupMs: report.startup,
        searchToRowsMs: summarize(report.searches),
        timingCapture: { ...report.capture,
          searchToRowsMs: summarize(report.capturedRows),
          visibleSearchToFrameOpportunityMs: summarize(report.frameOpportunities) },
        errors: report.errors,
      },
      null,
      2,
    );
    view.hidden = false;
    panel.querySelector("#diagnosticCopyActions").hidden = false;
    panel.querySelector("#diagnosticCopyStatus").textContent = "";
  };
  panel.querySelector("#copyDiagnostic").onclick = async () => {
    const view = panel.querySelector("pre");
    const status = panel.querySelector("#diagnosticCopyStatus");
    if (view.hidden) return;
    try {
      if (!navigator.clipboard?.writeText) throw Error("Clipboard unavailable");
      await navigator.clipboard.writeText(view.textContent);
      status.textContent = "Local report copied.";
    } catch {
      const selection = getSelection();
      if (!selection) {
        status.textContent = "Copy unavailable. Select and copy the local report.";
        return;
      }
      const range = document.createRange();
      range.selectNodeContents(view);
      selection.removeAllRanges();
      selection.addRange(range);
      try {
        if (document.execCommand("copy")) {
          selection.removeAllRanges();
          status.textContent = "Local report copied.";
          return;
        }
      } catch {}
      status.textContent = "Copy unavailable. Report selected for manual copy.";
    }
  };
  const button = panel.querySelector("#pack"),
    state = panel.querySelector("#packState");
  let active = false;
  async function pack(download) {
    if (active) return;
    active = true;
    button.disabled = true;
    try {
      if (!navigator.serviceWorker?.controller) {
        state.textContent =
          "Offline support is still installing. Reopen the app once online and retry.";
        return;
      }
      const cacheName = "rhymer-" + build;
      if (!(await caches.has(cacheName))) throw Error("Version changed");
      const cache = await caches.open(cacheName);
      // The shell pins the exact pack manifest for this build. A valid-looking
      // but shortened manifest must never make an incomplete pack look ready.
      async function checkedManifest(response) {
        if (!response?.ok || !packIntegrity) throw Error("Offline manifest missing");
        const bytes = await response.arrayBuffer();
        const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
        if ("sha256-"+btoa(String.fromCharCode(...digest)) !== packIntegrity)
          throw Error("Offline manifest mismatch");
        const rows = JSON.parse(new TextDecoder().decode(bytes));
        if (!Array.isArray(rows) || !rows.length) throw Error("Offline manifest empty");
        return rows;
      }
      let files;
      try {
        files = await checkedManifest(await cache.match("offline-files.json"));
      } catch (error) {
        log("Offline manifest",error);
        if (!download) throw error;
        state.textContent = "Repairing offline file list…";
        const controller=new AbortController();
        const timer=setTimeout(()=>controller.abort(),30000);
        try {
          const response=await fetch("offline-files.json",{cache:"no-store",integrity:packIntegrity,signal:controller.signal});
          files=await checkedManifest(response.clone());
          await cache.put("offline-files.json",response);
        } finally { clearTimeout(timer); }
      }
      const saved = new Set((await cache.keys()).map((r) => r.url));
      const pending = files.filter(
        ([path]) => !saved.has(new URL(path, document.baseURI).href),
      );
      const size = pending.reduce((sum, [, bytes]) => sum + bytes, 0);
      if (!download) {
        button.textContent = pending.length ? "Save offline data" : "Check and repair offline data";
        state.textContent = pending.length
          ? pending.length + " files left · " + (size / 1e6).toFixed(1) + " MB before compression"
          : "All files present. Check their contents to verify offline use.";
        return;
      }
      // Hash existing entries only on request. A cache key can still point
      // to a truncated or outdated response after an interrupted update.
      let done = 0;
      const failures = [];
      const queue = files.slice();
      state.textContent = "Checking offline files…";
      async function matches(response, bytes, hash) {
        if (!response?.ok) return false;
        const data = await response.arrayBuffer();
        if (data.byteLength !== bytes) return false;
        const digest = await crypto.subtle.digest("SHA-256", data);
        return Array.from(new Uint8Array(digest), n =>
          n.toString(16).padStart(2, "0"),
        ).join("") === hash;
      }
      async function worker() {
        while (queue.length) {
          const [path, bytes, hash] = queue.shift();
          try {
            const cached = await cache.match(path);
            if (!(await matches(cached, bytes, hash))) {
              const controller = new AbortController();
              const timer = setTimeout(() => controller.abort(), transferTimeout(30000, bytes * 3));
              try {
                const response = await fetch(path, { cache: "no-store", signal: controller.signal });
                if (!(await matches(response.clone(), bytes, hash)))
                  throw Error("File mismatch");
                await cache.put(path, response);
              } finally {
                clearTimeout(timer);
              }
            }
            state.textContent = "Verified " + ++done + " of " + files.length + " files";
          } catch (e) {
            failures.push(path);
            log("Offline data", e);
          }
        }
      }
      await Promise.all([worker(), worker(), worker()]);
      if (failures.length) throw Error("Incomplete");
      if (!(await caches.has(cacheName))) throw Error("Version changed");
      button.textContent = "Check and repair offline data";
      state.textContent = "Saved for offline use on this device. Browser storage can be cleared.";
    } catch (e) {
      log("Offline storage", e);
      state.textContent =
        "Offline data incomplete. Check storage and connection, then retry. If the app updated, reopen it first.";
      button.hidden = false;
    } finally {
      button.disabled = false;
      active = false;
    }
  }
  panel.ontoggle = () => {
    if (panel.open) pack(false);
  };
  button.onclick = () => pack(true);
})();
