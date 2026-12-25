/* An optional public-dictionary lookup. No lyrics, account details, or search history are sent. */
(() => {
  const toggle = document.querySelector('#meaningMode');
  const panel = document.querySelector('#meaningPanel');
  const input = document.querySelector('#q');
  const KEY = 'rhymer-online-meanings';
  const BASE = 'https://en.wiktionary.org';
  // Single headwords and joined compounds only. Never transmit pasted lines.
  const headword = s => {
    const v = s.trim().normalize('NFC').replace(/[’ʼ]/g, "'");
    return v.length <= 60 && /^\p{L}[\p{L}\p{M}]*(?:['-][\p{L}\p{M}]+)*$/u.test(v) ? v : '';
  };
  let active, lastWord = '', pageOnlyOptIn = false;
  const cache = new Map();
  const el = (tag, text) => {
    const n = document.createElement(tag);
    if (text !== undefined) n.textContent = text;
    return n;
  };
  const plain = html => {
    if (typeof html !== 'string' || html.length > 12000) return '';
    const t = el('template'); // Never attach provider markup to the document.
    t.innerHTML = html;
    t.content.querySelectorAll('script,style,template,noscript,svg,iframe').forEach(n => n.remove());
    return (t.content.textContent || '').replace(/\s+/g, ' ').trim();
  };
  function source(word) {
    const a = el('a', 'Wiktionary');
    a.href = BASE + '/wiki/' + encodeURIComponent(word);
    a.target = '_blank'; a.rel = 'noopener noreferrer';
    return a;
  }
  function render(panel, word, data, sourceWord = word) {
    panel.replaceChildren(el('h2', 'Meaning of “' + word + '”'));
    const byLanguage = new Map();
    for (const [, entries] of Object.entries(data || {})) {
      if (!Array.isArray(entries)) continue;
      for (const entry of entries) {
        if (!entry || typeof entry.language !== 'string' || !Array.isArray(entry.definitions)) continue;
        const language = entry.language.slice(0, 100);
        const pos = typeof entry.partOfSpeech === 'string' ? entry.partOfSpeech.slice(0, 60) : '';
        if (!byLanguage.has(language)) byLanguage.set(language, []);
        for (const record of entry.definitions) {
          const definition = plain(record?.definition);
          const roles = byLanguage.get(language);
          if (definition && !roles.some(x => x.definition === definition && x.pos === pos)) roles.push({pos, definition});
        }
      }
    }
    const groups = [...byLanguage].filter(([, defs]) => defs.length);
    if (!groups.length) {
      panel.append(el('p', 'No dictionary entry found for this spelling.'));
      return;
    }
    const defsList = defs => {
      const list = el('ul');
      for (const {pos, definition} of defs) {
        const item = el('li');
        if (pos) item.append(el('strong', pos), document.createTextNode(': '));
        item.append(document.createTextNode(definition)); list.append(item);
      }
      return list;
    };
    // Show one actual definition immediately. The rest stay one tap away.
    const first = groups.findIndex(([name]) => name === 'English');
    if (first > 0) groups.unshift(groups.splice(first, 1)[0]);
    const [language, defs] = groups.shift();
    panel.append(el('h3', language), defsList(defs.slice(0, 1)));
    if (defs.length > 1) {
      const more = el('details'); more.append(el('summary', 'More ' + language + ' meanings (' + (defs.length - 1) + ')'), defsList(defs.slice(1))); panel.append(more);
    }
    if (groups.length) {
      const other = el('details'); other.append(el('summary', 'Other languages (' + groups.length + ')'));
      for (const [name, entries] of groups) {
        const item = el('details'); item.append(el('summary', name), defsList(entries)); other.append(item);
      }
      panel.append(other);
    }
    const credit = el('p'); credit.className = 'hint'; credit.append('Source: ', source(sourceWord), ' · ');
    const license = el('a', 'CC BY-SA 4.0');
    license.href = BASE + '/wiki/Wiktionary:Copyrights';
    license.target = '_blank'; license.rel = 'noopener noreferrer'; credit.append(license); panel.append(credit);
  }
  async function fetchEntry(word, signal) {
    if (cache.has(word)) return cache.get(word);
    const get = spelling => fetch(BASE + '/api/rest_v1/page/definition/' + encodeURIComponent(spelling), {
      signal, credentials: 'omit', referrerPolicy: 'no-referrer',
      headers: {Accept: 'application/json'}
    });
    let used = word;
    let response = await get(used);
    const lower = word.toLowerCase();
    if (response.status === 404 && lower !== word) { used = lower; response = await get(used); }
    if (!response.ok && response.status !== 404) throw new Error('dictionary unavailable');
    const data = response.status === 404 ? {} : await response.json();
    if (!data || typeof data !== 'object' || Array.isArray(data)) throw new Error('invalid response');
    if (cache.size >= 40) cache.delete(cache.keys().next().value);
    const entry = {data, used};
    cache.set(word, entry);
    return entry;
  }
  async function lookup(raw) {
    const word = headword(raw);
    // Check the durable setting at dispatch as well as listening for the
    // cross-tab event, in case that event has not yet been handled.
    if (toggle.checked && !pageOnlyOptIn && !durableEnabled()) {
      toggle.checked = false;
      tabGuard(true);
      cache.clear();
      warnPreference('Online meanings are off. Enable them here if you want an online lookup.');
    }
    if (word && toggle.checked && word === lastWord && (active || !panel.hidden)) return;
    active?.abort(); active = null; lastWord = word;
    if (!word || !toggle.checked) { panel.hidden = true; panel.replaceChildren(); return; }
    panel.hidden = false; panel.replaceChildren(el('p', 'Looking up the meaning…'));
    const job = new AbortController(); active = job;
    let timedOut = false;
    const timeout = setTimeout(() => { timedOut = true; job.abort(); }, 7500);
    try {
      const {data, used} = await fetchEntry(word, job.signal);
      if (active !== job) return;
      render(panel, word, data, used);
    } catch (err) {
      if (active !== job) return;
      lastWord = ''; // This search can retry after an outage.
      const msg = timedOut ? 'Dictionary lookup timed out.' : 'Online dictionary unavailable right now.';
      const p = el('p', msg + ' Try again or check '); p.append(source(word), '.');
      panel.replaceChildren(p);
    } finally {
      clearTimeout(timeout); if (active === job) active = null;
    }
  }
  function addResultLookup(box, raw, reviewed = false) {
    // An explicitly selected attested spelling may be a clipped word or
    // dotted initialism. Do not relax the automatic query/lyrics validator.
    const spelling = raw.trim().normalize('NFC').replace(/[’ʼ]/g, "'");
    const reviewedTitle = spelling.length <= 60 &&
      (/^'\p{L}[\p{L}\p{M}]*$/u.test(spelling) ||
       /^\p{L}[\p{L}\p{M}]*'$/u.test(spelling) ||
       /^(?:[a-z]\.){2,6}$/i.test(spelling));
    const word = headword(raw) || (reviewed && reviewedTitle ? spelling : '');
    if (!word) return;
    const button = el('button', 'Look up on Wiktionary');
    button.type = 'button';
    button.className = 'ghost';
    button.style.minHeight = '48px';
    button.setAttribute('aria-description', 'Sends only this word to Wiktionary when activated.');
    const notice = el('p', 'Only this word is sent to Wiktionary if you choose to look it up.');
    notice.className = 'hint';
    const output = el('div');
    output.setAttribute('aria-live', 'polite');
    let pending = false;
    button.onclick = async () => {
      // Native disabled removes focus mid-request. Preserve keyboard
      // position while explicitly blocking duplicate activations.
      if (pending) return;
      pending = true;
      button.setAttribute('aria-disabled', 'true');
      output.textContent = 'Looking up the meaning…';
      const job = new AbortController();
      const timeout = setTimeout(() => job.abort(), 7500);
      try {
        const entry = await fetchEntry(word, job.signal);
        render(output, word, entry.data, entry.used);
        button.textContent = 'Look up on Wiktionary';
      } catch (error) {
        window.deviceHealth?.log('Online meaning', error);
        const message = job.signal.aborted ? 'Dictionary lookup timed out.' : 'Online dictionary unavailable.';
        output.replaceChildren(message + ' Try again when connected, or open ', source(word), '.');
        button.textContent = 'Retry Wiktionary lookup';
      } finally {
        clearTimeout(timeout);
        pending = false;
        button.removeAttribute('aria-disabled');
      }
    };
    box.append(button, notice, output);
  }
  // An explicit opt-out must not silently revert to an old stored opt-in
  // after a quota/permission failure, or remain enabled in another open tab.
  const OFF_IN_TAB = KEY + '-off-in-tab';
  const preferenceWarning = el('p');
  preferenceWarning.id = 'meaningPreferenceWarning';
  preferenceWarning.className = 'hint';
  preferenceWarning.hidden = true;
  preferenceWarning.setAttribute('role', 'alert');
  toggle.closest('label').after(preferenceWarning);
  const warnPreference = message => {
    preferenceWarning.textContent = message;
    preferenceWarning.hidden = !message;
  };
  function tabGuard(off) {
    try {
      if (off) sessionStorage.setItem(OFF_IN_TAB, '1');
      else sessionStorage.removeItem(OFF_IN_TAB);
      return true;
    } catch (error) {
      window.deviceHealth?.log('Online meaning preference', error);
      return false;
    }
  }
  function durableEnabled() {
    try { return localStorage.getItem(KEY) === '1'; }
    catch (_) { return false; } // Explicit opt-in only when readable.
  }
  function savePreference(enabled) {
    const value = enabled ? '1' : '0';
    if (typeof deviceStore !== 'undefined') return deviceStore.setItem(KEY, value) === true;
    try { localStorage.setItem(KEY, value); return true; }
    catch (error) { window.deviceHealth?.log('Online meaning preference', error); return false; }
  }
  function applyOptOut() {
    const guarded = tabGuard(true);
    pageOnlyOptIn = false;
    toggle.checked = false;
    cache.clear();
    lookup(input.value); // Abort pending automatic lookup and clear its panel.
    if (durableEnabled()) {
      warnPreference(guarded
        ? 'Online meanings are off in this tab, including after reload. The device preference may still be on in a new tab.'
        : 'Online meanings are off on this page. The disabled setting could not be saved; recheck it after reload.');
    } else {
      warnPreference('');
    }
    return guarded;
  }
  let guarded = false, unreadableGuard = false;
  try { guarded = sessionStorage.getItem(OFF_IN_TAB) === '1'; }
  catch (error) {
    unreadableGuard = true;
    window.deviceHealth?.log('Online meaning preference', error);
  }
  toggle.checked = !guarded && !unreadableGuard && durableEnabled();
  if (unreadableGuard)
    warnPreference('Online meanings are off because the tab privacy preference could not be read. Enable them here for an online lookup.');
  else if (guarded && durableEnabled())
    warnPreference('Online meanings remain off in this tab. The saved device preference may still be on in a new tab.');

  // A remote opt-in never activates automatic network requests in this tab.
  // An explicit remote opt-out always cancels them, even when a durable write
  // was denied, using a same-origin notification with no private content.
  let optOutChannel;
  try {
    if ('BroadcastChannel' in window) {
      optOutChannel = new BroadcastChannel(KEY + '-privacy');
      optOutChannel.onmessage = event => {
        if (event.data === 'off') applyOptOut();
      };
    }
  } catch (error) { window.deviceHealth?.log('Online meaning privacy sync', error); }
  addEventListener('storage', event => {
    if (event.storageArea === localStorage &&
        (event.key === KEY || event.key === null) && event.newValue !== '1') applyOptOut();
  });
  toggle.addEventListener('change', () => {
    if (!toggle.checked) {
      const retained = applyOptOut();
      if (savePreference(false)) warnPreference('');
      else warnPreference(retained
        ? 'Online meanings are off in this tab, including after reload. The device preference may still be on in a new tab.'
        : 'Online meanings are off on this page. The disabled setting could not be saved; recheck it after reload.');
      try { optOutChannel?.postMessage('off'); }
      catch (error) { window.deviceHealth?.log('Online meaning privacy sync', error); }
      return;
    }
    if (savePreference(true)) {
      pageOnlyOptIn = false;
      if (tabGuard(false)) warnPreference('');
      else warnPreference('Online meanings are enabled here. The previous tab preference may remain off after reload.');
    } else {
      pageOnlyOptIn = true;
      tabGuard(true);
      warnPreference('Online meanings are enabled on this page only. The preference could not be saved.');
    }
    lookup(input.value);
  });
  window.RhymerMeanings = {lookup, headword, addResultLookup};
})();
