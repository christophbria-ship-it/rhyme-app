// Collection writes are serialized across same-origin tabs in supported
// browsers. Failed writes retain per-name edits, never an outdated whole list.
function setupCollections({bankRead, bankWrite}) {
  const key = "song-collections", lockKey = "collection-edit:" + key;
  const box = document.querySelector("#bankBox");
  box.insertAdjacentHTML("beforeend",
    '<label>Collection <input id="collection" maxlength="64" placeholder="Song name"></label>' +
    '<button type="button" class="ghost" id="store">Save collection</button> ' +
    '<button type="button" class="ghost" id="undoCollection" hidden>Undo collection save</button>' +
    '<div id="collectionStatus" style="overflow-wrap:anywhere" role="status"></div>' +
    '<div id="collectionPending" hidden><p>Unsaved edits are kept in this tab only. Retry after storage recovers, or download them before leaving.</p>' +
    '<button type="button" class="ghost" id="retryCollections">Retry unsaved collections</button> ' +
    '<button type="button" class="ghost" id="downloadCollections">Download unsaved collections</button> ' +
    '<button type="button" class="ghost" id="discardCollections">Discard unsaved edits</button></div>' +
    '<div id="collections"></div>');
  const $ = id => document.getElementById(id);
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const report = (message) => { $("collectionStatus").textContent = message; };
  const pending = new Map();
  let durable = new Map(), edit, busy = false;
  const undo = $("undoCollection"), store = $("store"), retry = $("retryCollections");
  function read() {
    let raw;
    try { raw = localStorage.getItem(key); }
    catch (error) {
      window.deviceHealth?.log("Saved collections read", error);
      return {ok: false, reason: "unavailable"};
    }
    try {
      const entries = JSON.parse(raw ?? "[]");
      if (!Array.isArray(entries) || entries.some(pair =>
          !Array.isArray(pair) || pair.length !== 2 || typeof pair[0] !== "string" ||
          !Array.isArray(pair[1]) || pair[1].some(item => typeof item?.text !== "string" || !item.text.trim() || item.text.length>10000)) ||
          new Map(entries).size !== entries.length)
        throw new TypeError("Invalid saved collections");
      durable = new Map(entries);
      return {ok: true, lists: new Map(durable)};
    } catch (error) {
      window.deviceHealth?.log("Saved collections parse", error);
      return {ok: false, reason: "malformed"};
    }
  }
  function overlay() {
    const lists = new Map(durable);
    for (const [name, op] of pending) {
      if (op.next === undefined) lists.delete(name);
      else lists.set(name, op.next);
    }
    return lists;
  }
  function show() {
    const lists = overlay(), root = $("collections");
    const previous = new Map([...root.children].map(node => [node.dataset.collection, node]));
    for (const [name, items] of lists) {
      const btn = previous.get(name) || document.createElement("button");
      previous.delete(name);
      btn.type = "button";
      btn.className = "ghost";
      btn.dataset.collection = name;
      btn.style.overflowWrap = "anywhere";
      btn.style.maxWidth = "100%";
      btn.textContent = "Load " + name + " (" + items.length + ")";
      btn.onclick = async () => {
        const state = read();
        if (state.reason === "malformed") {
          report("Could not read collections. Existing data was left untouched.");
          return;
        }
        if (!same(items, overlay().get(name))) {
          show();
          report("Collections changed elsewhere. Choose again.");
          return;
        }
        try {
          const saved = await bankWrite(items);
          $("collection").value = name;
          report("Loaded " + name + (pending.has(name)||!saved ? " (this tab only)" : ""));
        } catch (error) {
          window.deviceHealth?.log("Collection load", error);
          report("Could not load into the word bank. The collection is retained.");
        }
      };
      if (!btn.isConnected) root.append(btn);
    }
    for (const btn of previous.values()) btn.remove();
    $("collectionPending").hidden = pending.size === 0;
    undo.hidden = !edit;
    undo.textContent = edit?.redo ? "Redo collection save" : "Undo collection save";
  }
  function busyState(state) {
    busy = state;
    store.disabled = undo.disabled = retry.disabled = $("discardCollections").disabled = state;
  }
  // An operation's base is what the writer saw before waiting for the lock.
  // If the initial read was denied, retry only into an absent or equal name.
  function stage(name, expected, next, known) {
    const earlier = pending.get(name);
    const op = {base: earlier ? earlier.base : expected,
      known: earlier ? earlier.known : known, next};
    pending.set(name, op);
    return op;
  }
  function commit(name, op, state) {
    if (!state.ok) return state.reason;
    const current = state.lists.get(name);
    if (same(current, op.next)) {
      pending.delete(name);
      return "saved";
    }
    if (!(op.known ? same(current, op.base) : current === undefined)) return "conflict";
    const list = state.lists;
    if (op.next === undefined) list.delete(name);
    else list.set(name, op.next);
    try {
      localStorage.setItem(key, JSON.stringify([...list]));
      durable = new Map(list);
      pending.delete(name);
      return "saved";
    } catch (error) {
      window.deviceHealth?.log("Saved collections write", error);
      return "unavailable";
    }
  }
  async function locked(work) {
    if (!navigator.locks?.request) return "unsupported";
    const controller = new AbortController();
    const timer = setTimeout(()=>controller.abort(), 5000);
    try { return await navigator.locks.request(lockKey, {mode:"exclusive", signal:controller.signal}, work); }
    catch (error) {
      window.deviceHealth?.log("Saved collections lock", error);
      return "unavailable";
    } finally { clearTimeout(timer); }
  }
  function message(result, action, name) {
    if (result === "saved") return action + name;
    if (result === "conflict") return "Collection changed elsewhere. Kept the latest saved version; your edit remains in this tab only.";
    if (result === "malformed") return "Could not read collections. Existing data was left untouched; your edit remains in this tab only.";
    if (result === "unsupported") return "Safe cross-tab saving is unavailable in this browser. Your edit is in this tab only; download it before leaving.";
    return action + name + " (this tab only)";
  }
  async function apply(name, expected, next, known, redo, action, isUndo=false) {
    if (busy) return;
    busyState(true);
    let op;
    try {
      const result = await locked(() => {
        const state = read();
        // Stale undo must never stage an opposite edit over another tab.
        if (isUndo && !same(overlay().get(name), expected)) return "stale-undo";
        op = stage(name, expected, next, known);
        return commit(name, op, state);
      });
      if (result === "stale-undo") {
        report("Collection changed elsewhere. Kept the latest version.");
      } else {
        if (!op) stage(name, expected, next, known);
        edit = {name, expected:next, next:expected, known, redo:!redo};
        report(message(result, action, name));
      }
    } finally {
      busyState(false);
      show();
    }
  }
  undo.onclick = () => {
    if (!edit || busy) return;
    const {name,expected,next,known,redo} = edit;
    const unsaved = pending.get(name);
    // Undo of a complete unsaved edit cancels that edit, not the saved
    // collection beneath it. Do not stage a deletion against a conflict.
    if (unsaved && same(unsaved.next,expected) && same(unsaved.base,next)) {
      pending.delete(name);
      edit = undefined;
      read();
      show();
      report("Undid unsaved edit · " + name + ". Saved collections were not changed.");
      return;
    }
    apply(name,expected,next,known,redo,redo ? "Saved again · " : "Undid save · ",true);
  };
  async function retryPending(name) {
    if (busy || !pending.size) return;
    busyState(true);
    try {
      const names = name ? [name] : [...pending.keys()];
      const result = await locked(() => {
        const results = names.filter(n=>pending.has(n)).map(n=>commit(n,pending.get(n),read()));
        return results.includes("conflict") ? "conflict"
          : results.includes("malformed") ? "malformed"
          : results.every(r=>r==="saved") ? "saved" : "unavailable";
      });
      report(result === "saved" ? "Unsaved collection edits saved." : message(result,"Could not save · ",name || "unsaved collections"));
    } finally { busyState(false); show(); }
  }
  retry.onclick = () => retryPending();
  $("downloadCollections").onclick = () => {
    const data = [...pending].map(([name,op])=>({name,items:op.next??null,delete:op.next===undefined}));
    downloadText("unsaved-collections.json", JSON.stringify(data,null,2));
    report("Downloaded unsaved collection edits.");
  };
  $("discardCollections").onclick = () => {
    if (busy || !pending.size || !confirm("Discard the collection edits kept only in this tab?")) return;
    pending.clear();
    edit = undefined;
    read();
    show();
    report("Discarded unsaved edits. Saved collections were not changed.");
  };
  store.onclick = () => {
    if (busy) return;
    const name = $("collection").value.trim();
    if (!name) {
      $("collection").focus();
      report("Enter a collection name.");
      return;
    }
    const state = read();
    if (state.reason === "malformed") {
      report("Could not read collections. Existing data was left untouched.");
      return;
    }
    const previous = overlay().get(name), next = bankRead();
    if (same(previous, next)) {
      if (pending.has(name)) retryPending(name);
      else report("Already saved · " + name);
      return;
    }
    if (previous && !confirm("Replace this saved collection?")) return;
    apply(name, previous, next, state.ok, true, "Saved · ");
  };
  addEventListener("storage", e => {
    if (e.key === key || e.key === null) { read(); show(); }
  });
  const state = read();
  show();
  if (!state.ok) report(state.reason === "malformed"
    ? "Could not read collections. Existing data was left untouched."
    : "Device storage unavailable. New edits are kept in this tab only.");
  return {report};
}
