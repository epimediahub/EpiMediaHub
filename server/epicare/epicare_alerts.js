/* Dashboard tab only; no third-party service, push subscription or secret. */
(() => {
  const count = document.getElementById("alert-count");
  const button = document.getElementById("enable-notifications");
  const status = document.getElementById("notification-status");
  if (!count || !button || !status) return;
  let latest = null;
  let enabled = false;
  button.addEventListener("click", async () => {
    if (!("Notification" in window)) {
      status.textContent = "Dieser Browser unterstützt nur die Anzeige im Dashboard.";
      return;
    }
    try {
      enabled = (await Notification.requestPermission()) === "granted";
      status.textContent = enabled ? "Browser-Hinweise aktiv, solange das Dashboard geöffnet ist." : "Keine Browser-Freigabe.";
    } catch { status.textContent = "Browser-Hinweise nicht verfügbar."; }
  });
  async function poll() {
    try {
      const response = await fetch("/admin/epicare/alerts", {credentials:"same-origin",cache:"no-store"});
      if (!response.ok) return;
      const data = await response.json();
      if (!Number.isInteger(data.unread) || !Array.isArray(data.recent)) return;
      count.textContent = data.unread + " ungelesen";
      const top = Math.max(0,...data.recent.map(a => Number.isSafeInteger(a.id)?a.id:0));
      if (latest !== null && top > latest) {
        status.textContent = "Neue Meldung vorhanden – für Details Seite aktualisieren.";
        if (enabled && Notification.permission === "granted") {
          try { new Notification("EpiCare – neue Meldung", {body:"Im Dashboard prüfen.",tag:"epicare-alert"}); }
          catch { /* Some mobile browsers require a service worker. Dashboard count remains visible. */ }
        }
      }
      latest=top;
    } catch { status.textContent = "Verbindung zum Dashboard vorübergehend unterbrochen."; }
  }
  poll();
  setInterval(poll,30000);
})();
