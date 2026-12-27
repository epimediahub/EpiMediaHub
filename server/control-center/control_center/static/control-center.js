"use strict";
(() => {
  const self = document.currentScript;
  const uiCopy = JSON.parse(self.dataset.uiCopy || "{}");
  const copy = text => uiCopy[text] || text;
  const counts = (devices, customers) => copy("Geräte: {devices} · Kunden: {customers}").replace("{devices}",String(devices)).replace("{customers}",String(customers));
  const $$ = (s, root = document) => [...root.querySelectorAll(s)];
  const show = id => { const d = document.getElementById(id); if (d && !d.open) d.showModal(); };
  document.addEventListener("click", e => {
    const open = e.target.closest("[data-open]"), close = e.target.closest("[data-close]");
    if (open) show(open.dataset.open);
    if (close) close.closest("dialog")?.close();
    if (e.target instanceof HTMLDialogElement) {   // Klick neben den Dialog
      const r = e.target.getBoundingClientRect();
      if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) e.target.close();
    }
  });

  // Playlist-Formular: nur Felder des gewählten Typs
  $$(".playlist-type-select").forEach(select => {
    const update = () => $$(".type-fields", select.form).forEach(f => { f.hidden = !f.classList.contains("type-" + select.value); });
    select.addEventListener("change", update); update();
  });

  // Eigene Rechte nur zeigen, wenn sie gelten
  $$("[data-reveals]").forEach(radio => { const box = document.getElementById(radio.dataset.reveals), update = () => { box.hidden = !radio.checked; }; radio.form.addEventListener("change", update); update(); });

  // Filter am großen Bildschirm immer offen
  if (matchMedia("(min-width:861px)").matches) $$(".filterbox").forEach(d => { d.open = true; });

  // Listen filtern
  $$("[data-filter]").forEach(input => input.addEventListener("input", () => {
    const root = document.querySelector(input.dataset.filter), term = input.value.trim().toLocaleLowerCase("de");
    let hits = 0;
    $$("[data-search]", root).forEach(el => { el.hidden = !el.dataset.search.includes(term); hits += !el.hidden; });
    const none = root.querySelector("[data-none]"); if (none) none.hidden = hits > 0 || !term;
  }));
  $$("[data-filter-boxes]").forEach(input => input.addEventListener("input", () => {
    const term = input.value.trim().toLocaleLowerCase("de");
    $$("label.check", input.closest("fieldset")).forEach(l => { l.hidden = !l.textContent.toLocaleLowerCase("de").includes(term) && !l.querySelector("input").checked; });
  }));
  document.getElementById("device-search")?.addEventListener("input", e => {
    const term = e.target.value.trim().toLocaleLowerCase("de"); let hits = 0;
    $$(".device[data-search]").forEach(d => { d.hidden = !d.dataset.search.includes(term); hits += !d.hidden; });
    document.getElementById("no-search-results").hidden = hits > 0 || !term;
  });

  // Empfängerwahl bei Updates und Vorgaben
  $$("[data-scope]").forEach(select => {
    const form = select.form, mode = form.querySelector("[data-mode]"), required = form.querySelector("[data-required-only]"), field = form.querySelector("[data-scope-field]");
    const update = () => {
      $$("[data-for]", form).forEach(f => { f.hidden = f.dataset.for !== select.value; f.disabled = f.hidden; });
      if (required) { required.hidden = mode.value !== "required"; required.querySelector("input").required = !required.hidden; if (required.hidden) required.querySelector("input").checked = false; }
      if (field) { const all = select.value === "global", input = field.querySelector("input"); field.hidden = all; if (all) input.value = "0"; else if (input.value === "0") input.value = ""; }
    };
    select.addEventListener("change", update); mode?.addEventListener("change", update); update();
  });

  // Rückfrage mit Wirkung vor folgenreichen Aktionen
  const dialog = document.getElementById("bestaetigen");
  let pending = null;
  async function impact(form, target) {
    target.hidden = false; target.textContent = copy("Betroffene Geräte werden gezählt …");
    const data = new FormData(form), scope = data.get("scope"), query = new URLSearchParams({scope});
    const ids = scope === "device" ? data.getAll("device_ids") : scope === "customer" ? data.getAll("customer_ids") : [];
    if (data.get("scope_id") && scope !== "global") ids.push(data.get("scope_id"));
    ids.forEach(id => query.append("id", id));
    try {
      const r = await fetch("/admin/wirkung?" + query, {credentials: "same-origin", cache: "no-store"});
      if (!r.ok) throw 0;
      const n = await r.json();
      target.textContent = n.devices ? counts(n.devices,n.customers) : copy("Es ist kein aktives Gerät ausgewählt.");
    } catch { target.textContent = copy("Die Zahl der betroffenen Geräte ist gerade nicht verfügbar."); }
  }
  document.addEventListener("submit", e => {
    const form = e.target;
    if (e.defaultPrevented || form.method !== "post") return;
    if (form.dataset.confirm && form !== pending) {
      e.preventDefault();
      dialog.querySelector("[data-confirm-text]").textContent = form.dataset.confirm;
      const yes = dialog.querySelector("[data-confirm-yes]"), info = dialog.querySelector("[data-confirm-impact]");
      yes.className = "danger" in form.dataset ? "danger" : "primary"; info.hidden = true;
      yes.onclick = () => { pending = form; dialog.close(); form.requestSubmit(e.submitter || undefined); };
      dialog.showModal();
      if ("impact" in form.dataset) impact(form, info);
      return;
    }
    pending = null;
    if (form.dataset.sent) { e.preventDefault(); return; }      // Doppeltipp
    form.dataset.sent = "1"; setTimeout(() => { delete form.dataset.sent; }, 6000);
  });
  addEventListener("pageshow", () => $$("form[data-sent]").forEach(f => { delete f.dataset.sent; }));

  // VPN-Bestellung
  const quantity = document.getElementById("order-quantity");
  if (quantity) {
    const price = () => { const n = Number(quantity.value); document.getElementById("order-total").textContent = Number.isInteger(n) && n > 0 && n <= 10000 ? copy("Gesamt: ") + new Intl.NumberFormat(document.documentElement.lang || "de", {style: "currency", currency: "EUR"}).format(n * Number(quantity.dataset.price) / 100) : ""; };
    quantity.addEventListener("input", price); price();
  }

  // Sprungziel in eingeklapptem Bereich öffnen
  const reveal = () => { const el = location.hash.length > 1 && document.getElementById(decodeURIComponent(location.hash.slice(1))); if (el instanceof HTMLDetailsElement) el.open = true; };
  addEventListener("hashchange", reveal); reveal();

  // Private Nachrichten: nur Anzahl, keine Inhalte im Browserhinweis.
  const messageUrl = self.dataset.messageAlerts;
  if (messageUrl) {
    let lastUnread = null;
    async function pollMessages() {
      try {
        const response = await fetch(messageUrl, {credentials:"same-origin", cache:"no-store"});
        if (!response.ok) return;
        const {unread} = await response.json();
        if (!Number.isInteger(unread) || unread < 0) return;
        $$("[data-message-count]").forEach(b => { b.textContent = unread; b.hidden = unread === 0; });
        if (lastUnread !== null && unread > lastUnread && "Notification" in window && Notification.permission === "granted") {
          try { new Notification("EpiMediaHub", {body:copy("Neue private Nachricht im Dashboard."), tag:"epimediahub-message"}); } catch {}
        }
        lastUnread = unread;
      } catch {}
    }
    pollMessages(); setInterval(pollMessages, 30000);
  }
  $$("[data-notice-preview]").forEach(select => {
    const form = select.form, status = form.querySelector("[data-notice-count]"), mode = form.querySelector("[name=mode]");
    let sequence=0;
    async function update() {
      const current=++sequence;
      if (!select.value) return;
      status.textContent=copy("Empfänger werden geprüft …");
      try {
        const response=await fetch(select.dataset.noticePreview+"?"+new URLSearchParams({target:select.value}),{credentials:"same-origin",cache:"no-store"});
        if (!response.ok) throw 0;
        const d=await response.json();
        if(current===sequence)status.textContent=counts(d.devices,d.customers);
      } catch { if(current===sequence)status.textContent=copy("Vorschau nicht verfügbar."); }
    }
    select.addEventListener("change",update);
    mode.addEventListener("change",()=>{form.dataset.confirm=mode.value==="interrupt"?copy("Mitteilung sofort anzeigen und laufende Wiedergaben unterbrechen?"):copy("Mitteilung ohne Wiedergabeunterbrechung senden?");});
    update();
  });

  // Hinweise nur bei geöffnetem Dashboard, ohne Drittanbieter und ohne Falldaten in der Mitteilung
  const url = self.dataset.alerts, button = document.getElementById("hinweise"), status = document.getElementById("hinweis-status");
  if (!url) return;
  const granted = () => "Notification" in window && Notification.permission === "granted";
  if (button) {
    if (!("Notification" in window)) button.hidden = true;
    else if (granted()) { button.hidden = true; status.textContent = copy("Browser-Hinweise sind an, solange das Dashboard geöffnet ist."); }
    button.addEventListener("click", async () => { const r = await Notification.requestPermission(); status.textContent = r === "granted" ? copy("Browser-Hinweise sind an, solange das Dashboard geöffnet ist.") : copy("Der Browser hat keine Freigabe erteilt."); button.hidden = r === "granted"; });
  }
  let latest = null;
  const quiet = d => { const h = new Date().getHours(); return d.quiet_from === d.quiet_to ? false : d.quiet_from < d.quiet_to ? h >= d.quiet_from && h < d.quiet_to : h >= d.quiet_from || h < d.quiet_to; };
  async function poll() {
    try {
      const r = await fetch(url, {credentials: "same-origin", cache: "no-store"});
      if (!r.ok) return;
      const d = await r.json();
      if (latest !== null && d.latest > latest) {
        if (status) status.textContent = copy("Neuer Hinweis. Bitte die Seite neu laden.");
        if (granted() && !quiet(d)) try { new Notification("EpiMediaHub Support", {body: copy("Es gibt einen neuen Fall."), tag: "epimediahub-support"}); } catch { /* manche Mobilbrowser verlangen einen Service Worker */ }
      }
      latest = Math.max(latest || 0, d.latest);
    } catch { /* kurzzeitig offline */ }
  }
  poll(); setInterval(poll, 60000);
})();
