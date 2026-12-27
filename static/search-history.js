// Multiword searches live in the tab while history stores only the visit ID.
function createPrivateSearchHistory(key) {
  const privateQueries = new Map();
  const isPrivateQuery = word => /\s/u.test(word);
  function privateQuery(visit) {
    if (!visit) return null;
    if (privateQueries.has(visit)) return privateQueries.get(visit);
    try {
      return sessionStorage.getItem(key + ":query:" + visit);
    } catch (error) {
      window.deviceHealth?.log("Private search history read", error);
      return null;
    }
  }
  function rememberPrivateQuery(visit, word) {
    privateQueries.set(visit, word);
    try {
      sessionStorage.setItem(key + ":query:" + visit, word);
    } catch (error) {
      window.deviceHealth?.log("Private search history write", error);
    }
  }
  const visits = new Map();
  function storeVisit(visit, state) {
    visits.set(visit, state);
    // Reload discards the map. Keep search settings in this tab without
    // copying the lyric pad, open result text or drafts into browser history.
    const { filters, theme, themed, view, open } = state;
    try {
      sessionStorage.setItem(key + ":settings:" + visit,
        JSON.stringify({ filters, theme, themed, view, open }));
    } catch (error) {
      window.deviceHealth?.log("Search settings write", error);
    }
  }
  function visitSettings(id, query) {
    if (visits.has(id)) return visits.get(id);
    try {
      const settings = JSON.parse(sessionStorage.getItem(key + ":settings:" + id));
      if (settings?.filters && Array.isArray(settings.open) && typeof settings.themed === "boolean")
        return { ...settings, query, expanded: [], y: 0, index: 0 };
    } catch (error) {
      window.deviceHealth?.log("Search settings read", error);
    }
  }
  return { isPrivateQuery, privateQuery, rememberPrivateQuery, storeVisit, visitSettings };
}
