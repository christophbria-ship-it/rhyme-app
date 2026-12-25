// Shared by both offline formats. A voice choice is session-local, never sent
// to a service or mixed with the author's explicitly chosen phonetic reading.
window.DeviceVoice = (() => {
  let preferred = "";
  const selector = "select[data-local-voice]";
  const key = voice => voice.voiceURI || JSON.stringify([voice.lang, voice.name || ""]);
  const available = () => Array.from(speechSynthesis.getVoices()).filter(
    voice => voice.localService && /^en(?:[-_]|$)/i.test(voice.lang)
  );
  function refresh(select) {
    let voices;
    try { voices = available(); }
    catch (error) {
      console.warn("Voice enumeration failed", error.name);
      voices = [];
    }
    const options = new Map();
    for (const voice of voices) {
      if (!options.has(key(voice))) options.set(key(voice), voice);
    }
    const nodes = [new Option("Automatic (local preferred)", "")];
    for (const [id, voice] of options) {
      nodes.push(new Option((voice.name || "Device voice") + " · " + voice.lang, id));
    }
    if (preferred && !options.has(preferred)) {
      const unavailable = new Option("Selected local voice unavailable", preferred);
      unavailable.disabled = true;
      nodes.push(unavailable);
    }
    select.replaceChildren(...nodes);
    select.value = preferred;
    return voices;
  }
  function refreshAll() {
    document.querySelectorAll(selector).forEach(refresh);
  }
  // One listener, not a listener per expanded result. Detached result rows
  // cannot retain a callback or receive late voice-enumeration updates.
  window.speechSynthesis?.addEventListener?.("voiceschanged", refreshAll);
  function mount(actions, word, personal) {
    const audio = document.createElement("button");
    audio.className = "ghost";
    audio.type = "button";
    audio.textContent = personal ? "Hear line" : "Hear word";
    const label = document.createElement("label");
    label.className = "voice-choice";
    label.append(document.createTextNode("Playback voice"));
    const select = document.createElement("select");
    select.dataset.localVoice = "";
    label.append(select);
    const feedback = document.createElement("small");
    feedback.setAttribute("role", "status");
    select.addEventListener("focus", () => refresh(select));
    select.addEventListener("change", () => {
      preferred = select.value;
      refreshAll();
    });
    let attempt = 0;
    audio.onclick = () => {
      const id = ++attempt;
      feedback.textContent = "";
      try {
        // Recheck on every tap because mobile lists can arrive late or change.
        const local = refresh(select);
        const voice = preferred
          ? local.find(v => key(v) === preferred)
          : local.find(v => /^en[-_]US$/i.test(v.lang)) || local[0];
        if (preferred && !voice) {
          feedback.textContent = "Selected local voice unavailable. Select Automatic or another local voice.";
          return;
        }
        if (personal && !voice) {
          feedback.textContent = "Your lyrics need a local English voice. Try again when one is available.";
          return;
        }
        const utterance = new SpeechSynthesisUtterance(word);
        if (voice) utterance.voice = voice;
        utterance.lang = voice?.lang || "en-US";
        utterance.onerror = event => {
          if (id === attempt && !["interrupted", "canceled"].includes(event.error))
            feedback.textContent = "Voice unavailable. Try again.";
        };
        speechSynthesis.cancel();
        speechSynthesis.speak(utterance);
      } catch (error) {
        feedback.textContent = "Voice unavailable. Try again.";
        console.warn("Speech playback failed", error.name);
      }
    };
    refresh(select);
    actions.append(label, audio, feedback);
    return audio;
  }
  return {mount};
})();
