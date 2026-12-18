// No uploads. Keep only sanitized stack locations and aggregate timings.
(() => {
  const report = { errors: [], searches: [] };
  const build = document.currentScript.dataset.build;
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
  window.deviceHealth = {
    log,
    measure(ms) {
      report.searches.push(Math.round(ms));
      if (report.searches.length > 100) report.searches.shift();
    },
  };
  const panel = document.createElement("details");
  panel.id = "devicePanel";
  panel.innerHTML =
    '<summary>Offline data & diagnostics</summary><p>Save all available WordNet definitions and related-word data on this device. Voice playback depends on installed voices. Wiktionary and AI need a connection.</p><button type="button" class="ghost" id="pack">Save offline data</button><p role="status" id="packState"></p><button type="button" class="ghost" id="diagnose">Show local report</button><pre hidden></pre>';
  document.querySelector("main").append(panel);
  panel.querySelector("#diagnose").onclick = () => {
    const view = panel.querySelector("pre");
    const times = report.searches.slice().sort((a, b) => a - b);
    const percentile = (p) => times[Math.ceil(times.length * p) - 1] ?? null;
    view.textContent = JSON.stringify(
      {
        build,
        at: new Date().toISOString(),
        online: navigator.onLine,
        viewport: [innerWidth, innerHeight],
        controlled: !!navigator.serviceWorker?.controller,
        searchToRowsMs: {
          samples: times.length,
          median: percentile(0.5),
          p95: percentile(0.95),
        },
        errors: report.errors,
      },
      null,
      2,
    );
    view.hidden = false;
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
      const files = await (await cache.match("offline-files.json")).json();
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
              const timer = setTimeout(() => controller.abort(), 30000);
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
