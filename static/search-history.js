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
  return { isPrivateQuery, privateQuery, rememberPrivateQuery };
}
