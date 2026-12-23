/* SIP HomePBX – Telefon-Karte für das Dashboard. Findet die Entitäten selbst (Plattform sip_homepbx). */
const VERSION = "0.23.0";
const DOMAIN = "sip_homepbx";
const TABS = [
  ["home", "Übersicht", "mdi:phone"],
  ["calls", "Anrufe", "mdi:phone-log"],
  ["msgs", "Nachrichten", "mdi:voicemail"],
  ["set", "Einstellungen", "mdi:cog-outline"],
];
const DIR = { eingehend: ["mdi:phone-incoming","#55cf78"], ausgehend: ["mdi:phone-outgoing","#5cb0ff"], intern: ["mdi:phone-in-talk","#a3adbb"], verpasst: ["mdi:phone-missed","#ff5a3d"] };

const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

class SipHomepbxCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._tab = "home";
    this._sig = "";
    this._ready = false;
    this._playing = null;
  }

  setConfig(config) {
    this._config = config || {};
    if (!this._ready) this._build();
  }

  getCardSize() { return 12; }
  getGridOptions() { return { columns: 12, min_columns: 6 }; }

  set hass(hass) {
    this._hass = hass;
    if (!this._ready) this._build();
    const sig = this._signature();
    if (sig === this._sig) return;
    this._sig = sig;
    if (this._busy()) { this._pending = true; return; }
    this._render();
  }

  /* ---------- Entitäten finden ---------- */
  _entities() {
    const out = {};
    const reg = this._hass.entities || {};
    for (const [id, e] of Object.entries(reg)) {
      if (e.platform !== DOMAIN) continue;
      const key = e.translation_key || "";
      (out[key] = out[key] || []).push(id);
    }
    return out;
  }
  _one(key) { const l = this._ent[key]; return l && l[0]; }
  _st(id) { return id ? this._hass.states[id] : undefined; }
  _attr(key, name, dflt = []) {
    const s = this._st(this._one(key));
    return (s && s.attributes && s.attributes[name]) || dflt;
  }
  _deviceExt(id) {
    const r = (this._hass.entities || {})[id];
    const d = r && r.device_id && (this._hass.devices || {})[r.device_id];
    const m = d && /(\d+)\s*$/.exec(d.name_by_user || d.name || "");
    return m ? m[1] : null;
  }
  _extensions() {
    const list = [];
    for (const id of this._ent.extension_status || []) {
      const s = this._st(id);
      if (!s) continue;
      const num = s.attributes.nummer || this._deviceExt(id);
      const r = (this._hass.entities || {})[id] || {};
      const same = (key) => (this._ent[key] || []).find((x) => ((this._hass.entities || {})[x] || {}).device_id === r.device_id);
      list.push({ num: String(num), label: s.attributes.bezeichnung || "", state: s.state, dnd: same("dnd"), qr: same("phone_setup") });
    }
    return list.sort((a, b) => a.num.localeCompare(b.num, undefined, { numeric: true }));
  }

  _signature() {
    this._ent = this._entities();
    const ids = Object.values(this._ent).flat();
    return ids.map((id) => { const s = this._hass.states[id]; return s ? id + "=" + s.state + "|" + s.last_updated : id; }).join(";") + "#" + this._tab;
  }

  _busy() {
    const a = this.shadowRoot.activeElement;
    return !!(a && a.closest && a.closest("#main") && /INPUT|SELECT|TEXTAREA/.test(a.tagName));
  }

  /* ---------- Aufbau ---------- */
  _build() {
    this._ready = true;
    this.shadowRoot.innerHTML = `
<style>
:host{--acc:var(--sip-accent,#5468d4);--g:var(--glass,rgba(255,255,255,.065));--ln:var(--line,rgba(255,255,255,.1));--tx:var(--fg,var(--primary-text-color));--mt:var(--mut,var(--secondary-text-color));display:block;color:var(--tx);font-family:var(--ff,"Inter","Segoe UI",Roboto,system-ui,sans-serif);font-variant-numeric:tabular-nums}
*{box-sizing:border-box}
ha-icon{--mdc-icon-size:20px;display:inline-flex}
#main{display:flex;flex-direction:column;gap:18px;padding-top:4px}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px}
.chip{display:flex;align-items:center;gap:7px;font-size:.82rem;font-weight:550;padding:7px 12px;border-radius:999px;background:var(--g);box-shadow:inset 0 0 0 1px var(--ln),var(--sh,none)}
.dot{width:9px;height:9px;border-radius:50%;background:color-mix(in srgb,var(--mt) 50%,transparent);flex:none}
.dot.ok{background:#55cf78;box-shadow:0 0 8px #55cf7888}.dot.bad{background:#ff5a3d;box-shadow:0 0 8px #ff5a3d88}.dot.call{background:#ffa24d;box-shadow:0 0 8px #ffa24d88}
.tabs{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:14px}
.tab{display:flex;align-items:center;gap:7px;padding:9px 14px;border-radius:999px;cursor:pointer;font-size:.88rem;font-weight:550;background:var(--g);box-shadow:inset 0 0 0 1px var(--ln),var(--sh,none);-webkit-tap-highlight-color:transparent}
.tab ha-icon{--mdc-icon-size:18px;color:var(--acc)}
.tab.on{background:color-mix(in srgb,var(--tx) 16%,transparent);font-weight:700}
h3{margin:0 0 10px;font-size:1.12rem;font-weight:700;letter-spacing:-.015em;display:flex;align-items:center;gap:8px;color:var(--tx)}
h3 ha-icon{color:var(--acc);--mdc-icon-size:22px}
.sec{display:flex;flex-direction:column;gap:8px}
.row{display:flex;align-items:center;gap:10px;padding:11px 14px;min-height:50px;border-radius:16px;background:var(--g);box-shadow:inset 0 0 0 1px var(--ln),var(--sh,none)}
.row .t{flex:1;min-width:0}.row .t b{font-weight:650}.row .t small{display:block;font-size:.8rem;color:var(--mt);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.empty{color:var(--mt);padding:4px 2px;font-size:.85rem}
.sec>.empty{padding:12px 14px;border-radius:16px;background:var(--g);box-shadow:inset 0 0 0 1px var(--ln)}
button{font:inherit;font-weight:600;cursor:pointer;border:0;border-radius:14px;padding:10px 16px;background:color-mix(in srgb,var(--acc) 85%,#000);color:#fff;-webkit-tap-highlight-color:transparent}
button.ghost{background:var(--g);color:var(--tx);box-shadow:inset 0 0 0 1px var(--ln),var(--sh,none)}
button.ghost.pri{color:var(--acc)}
button.red{background:#e5483a;color:#fff}
button.danger{color:#ff5a3d;box-shadow:inset 0 0 0 1px #ff5a3d66}
button.sm{padding:7px 13px;font-size:.82rem;border-radius:12px}
.btns{display:flex;flex-wrap:wrap;gap:8px}
input,select,textarea{font:inherit;background:color-mix(in srgb,var(--tx) 7%,transparent);color:var(--tx);border:0;box-shadow:inset 0 0 0 1px var(--ln);border-radius:12px;padding:9px 11px}
select option{color:#222}
input.w,select.w,textarea.w{width:100%}
.row.ext{flex-wrap:wrap;row-gap:10px}
.acts{display:flex;flex-wrap:wrap;align-items:center;gap:8px;width:100%;padding-left:19px}
.dnd{display:flex;align-items:center;gap:8px;margin-left:auto;font-size:.85rem;color:var(--mt)}
.sw{position:relative;width:44px;height:26px;flex:none;display:inline-block}.sw input{opacity:0;width:100%;height:100%;margin:0;position:absolute;cursor:pointer;z-index:1}
.sw i{position:absolute;inset:0;border-radius:13px;background:color-mix(in srgb,var(--mt) 35%,transparent);transition:.2s}
.sw i:after{content:"";position:absolute;left:3px;top:3px;width:20px;height:20px;border-radius:50%;background:#fff;transition:.2s;box-shadow:0 1px 3px rgba(0,0,0,.3)}
.sw input:checked+i{background:var(--acc)}.sw input:checked+i:after{transform:translateX(18px)}
.qr{text-align:center;padding:14px;border-radius:20px;background:var(--g);box-shadow:inset 0 0 0 1px var(--ln)}.qr img{width:240px;max-width:90%;background:#fff;padding:8px;border-radius:12px;margin:8px 0}
#dlg{position:fixed;inset:0;background:rgba(0,0,0,.55);display:none;align-items:flex-end;justify-content:center;z-index:99;-webkit-backdrop-filter:blur(3px);backdrop-filter:blur(3px)}
#dlg.on{display:flex}
.box{background:var(--card,var(--bg,var(--card-background-color)));background-image:linear-gradient(var(--g),var(--g));color:var(--tx);border-radius:30px 30px 0 0;padding:20px 18px calc(22px + env(safe-area-inset-bottom));width:min(100vw,520px);max-height:90vh;overflow:auto;display:flex;flex-direction:column;gap:12px;box-shadow:inset 0 0 0 1px var(--ln)}
.box h3{margin:0;font-size:1.2rem}
.box label{font-size:.78rem;color:var(--mt);display:block;margin-bottom:3px}
.err{color:#ff5a3d;font-size:.85rem}
audio{width:100%;margin-top:4px}
</style>
<div class="chips" id="chips"></div><div class="tabs" id="tabs"></div><div id="main"></div><div id="dlg"></div>`;
    this.shadowRoot.addEventListener("click", (e) => this._click(e));
    this.shadowRoot.addEventListener("change", (e) => this._change(e));
    this.shadowRoot.addEventListener("focusout", () => setTimeout(() => {
      if (this._pending && !this._busy()) { this._pending = false; this._render(); }
    }, 150));
  }

  _render() {
    if (!this._hass) return;
    const $ = (s) => this.shadowRoot.querySelector(s);
    // Kopf: Status
    const chip = (name, ok) => `<span class="chip"><span class="dot ${ok ? "ok" : "bad"}"></span>${esc(name)}</span>`;
    let chips = "";
    for (const id of [...(this._ent.connected || []), ...(this._ent.trunk_connected || [])]) {
      const s = this._st(id);
      if (!s) continue;
      const name = (s.attributes.friendly_name || id).replace(/\s*Verbunden$/i, "").replace(/^HomePBX\s*/i, "Anlage");
      chips += chip(name || "Anlage", s.state === "on");
    }
    const calls = this._st(this._one("active_calls"));
    if (calls) chips += `<span class="chip"><span class="dot ${Number(calls.state) ? "call" : ""}"></span>Gespräche ${esc(calls.state)}</span>`;
    $("#chips").innerHTML = chips;
    $("#tabs").innerHTML = TABS.map(([k, n, i]) => `<div class="tab ${k === this._tab ? "on" : ""}" data-a="tab" data-v="${k}"><ha-icon icon="${i}"></ha-icon>${n}</div>`).join("");
    $("#main").innerHTML = { home: () => this._home(), calls: () => this._calls(), msgs: () => this._msgs(), set: () => this._settings() }[this._tab]();
  }

  /* ---------- Teile ---------- */
  _sw(id, label, sub) {
    const s = this._st(id);
    if (!s) return "";
    return `<div class="row"><div class="t"><b>${esc(label)}</b>${sub ? `<small>${esc(sub)}</small>` : ""}</div>
<label class="sw"><input type="checkbox" data-a="toggle" data-id="${id}" ${s.state === "on" ? "checked" : ""} ${s.state === "unavailable" ? "disabled" : ""}><i></i></label></div>`;
  }
  _field(key, label, type = "text") {
    const id = this._one(key); const s = this._st(id);
    if (!s) return "";
    const v = type === "password" ? "" : s.state === "unknown" || s.state === "unavailable" ? "" : s.state;
    const ph = type === "password" ? "neue PIN eingeben" : "";
    return `<div class="row"><div class="t"><b>${esc(label)}</b></div><input data-a="set" data-id="${id}" type="${type}" value="${esc(v)}" placeholder="${ph}" style="width:55%;min-width:0"></div>`;
  }
  _num(key, label, unit = "s") {
    const id = this._one(key); const s = this._st(id);
    if (!s) return "";
    return `<div class="row"><div class="t"><b>${esc(label)}</b></div><input data-a="setnum" data-id="${id}" type="number" min="${s.attributes.min ?? 0}" max="${s.attributes.max ?? 999}" value="${esc(s.state)}" style="width:90px"> ${unit}</div>`;
  }

  _home() {
    const ex = this._extensions();
    let h = `<div><h3><ha-icon icon="mdi:phone-classic"></ha-icon>Nebenstellen</h3><div class="sec">`;
    if (!ex.length) h += `<div class="empty">Noch keine Nebenstellen.</div>`;
    for (const e of ex) {
      const cls = e.state === "idle" ? "ok" : e.state === "in_call" ? "call" : "bad";
      const word = { idle: "frei", in_call: "im Gespräch", offline: "offline" }[e.state] || e.state;
      h += `<div class="row ext"><span class="dot ${cls}"></span><div class="t"><b>${esc(e.num)}</b> ${esc(e.label)}<small>${word}</small></div>
<div class="acts">${e.state === "in_call" ? `<button class="sm red" data-a="hangup" data-v="${esc(e.num)}">Auflegen</button>` : ""}
<button class="sm ghost" data-a="dial" data-v="${esc(e.num)}">Anrufen</button>
${e.qr ? `<button class="sm ghost" data-a="qr" data-v="${esc(e.num)}" title="Handy einrichten">QR</button>` : ""}
${e.dnd ? `<label class="dnd">Nicht stören <span class="sw"><input type="checkbox" data-a="toggle" data-id="${e.dnd}" ${this._st(e.dnd)?.state === "on" ? "checked" : ""}><i></i></span></label>` : ""}</div></div>`;
    }
    h += `</div><div class="empty" style="padding:4px 0">Nicht stören: Die Nebenstelle klingelt bei Anrufen von außen nicht.</div></div>`;
    const qr = this._st(this._one("setup_qr"));
    if (qr && qr.attributes.nebenstelle && qr.attributes.entity_picture) {
      h += `<div class="sec qr"><b>QR-Code für Nebenstelle ${esc(qr.attributes.nebenstelle)}</b><br><img src="${esc(this._hass.hassUrl(qr.attributes.entity_picture))}"><br>
<small>In Linphone: Fernkonfiguration abrufen, QR-Code scannen. Gilt nur einmal.</small><br><button class="sm ghost" data-a="clearqr">Ausblenden</button></div>`;
    }
    h += `<div class="btns"><button data-a="dial">Anrufen</button><button class="ghost" data-a="announce">Ansage sprechen</button><button class="ghost" data-a="addext">Nebenstelle anlegen</button><button class="ghost danger" data-a="delext">Löschen</button></div>`;
    return h;
  }

  _fmt(ts) {
    try { return new Date(ts).toLocaleString(this._hass.locale?.language || "de", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }); } catch { return ts; }
  }

  _calls() {
    const log = this._attr("call_log", "anrufe");
    let h = `<div><h3><ha-icon icon="mdi:phone-log"></ha-icon>Letzte Anrufe</h3><div class="sec">`;
    if (!log.length) h += `<div class="empty">Noch keine Anrufe.</div>`;
    log.slice(0, 15).forEach((c, i) => {
      const dur = c.dauer ? ` · ${Math.floor(c.dauer / 60)}:${String(c.dauer % 60).padStart(2, "0")}` : "";
      h += `<div class="row" data-a="callmenu" data-v="${i}" style="cursor:pointer"><ha-icon icon="${(DIR[c.richtung]||["mdi:phone"])[0]}" style="color:${(DIR[c.richtung]||[0,'#a3adbb'])[1]}"></ha-icon><div class="t"><b>${esc(c.name || c.nummer || "Unbekannt")}</b><small>${esc(this._fmt(c.zeit))}${c.name && c.nummer ? " · " + esc(c.nummer) : ""}${c.nebenstelle ? " · " + esc(c.nebenstelle) : ""}${dur}</small></div></div>`;
    });
    h += `</div><div class="empty" style="padding:4px 0">Anruf antippen: zurückrufen, Kontakt speichern oder sperren.</div></div>`;
    const book = this._attr("phonebook", "eintraege");
    h += `<div><h3><ha-icon icon="mdi:book-account"></ha-icon>Telefonbuch</h3><div class="sec">`;
    if (!book.length) h += `<div class="empty">Noch keine Kontakte.</div>`;
    for (const k of book) h += `<div class="row"><div class="t"><b>${esc(k.name)}</b><small>${esc(k.nummer)}</small></div><button class="sm ghost" data-a="delcontact" data-v="${esc(k.nummer)}">Löschen</button></div>`;
    h += `</div><div class="btns" style="margin-top:6px"><button class="ghost sm" data-a="addcontact">Kontakt speichern</button></div></div>`;
    const bl = this._attr("blocklist", "nummern");
    h += `<div><h3><ha-icon icon="mdi:phone-cancel"></ha-icon>Sperrliste</h3><div class="sec">`;
    if (!bl.length) h += `<div class="empty">Keine gesperrten Nummern.</div>`;
    for (const b of bl) h += `<div class="row"><div class="t"><b>${esc(b.nummer)}</b>${b.name ? `<small>${esc(b.name)}</small>` : ""}</div><button class="sm ghost" data-a="unblock" data-v="${esc(b.nummer)}">Freigeben</button></div>`;
    h += `</div><div class="btns" style="margin-top:6px"><button class="ghost sm" data-a="block">Nummer sperren</button></div></div>`;
    return h;
  }

  _msgs() {
    const list = this._attr("voicemail_messages", "nachrichten");
    let h = `<div class="sec">${this._sw(this._one("voicemail"), "Anrufbeantworter", "Nimmt nach der Wartezeit ab")}${this._num("voicemail_after", "Wartezeit")}</div>`;
    h += `<div><h3><ha-icon icon="mdi:message-voice"></ha-icon>Nachrichten</h3><div class="sec">`;
    if (!list.length) h += `<div class="empty">Keine Nachrichten.</div>`;
    list.slice(0, 20).forEach((m, i) => {
      h += `<div class="row" style="flex-wrap:wrap"><div class="t"><b>${esc(m.name || m.nummer || "Unbekannt")}</b><small>${esc(this._fmt(m.zeit))} · ${m.sekunden} s${m.name && m.nummer ? " · " + esc(m.nummer) : ""}</small></div>
<button class="sm" data-a="play" data-v="${esc(m.id)}">${this._playing && this._playing.id === m.id ? "…" : "Abspielen"}</button>
<button class="sm ghost" data-a="delmsg" data-v="${esc(m.id)}">Löschen</button>
${this._playing && this._playing.id === m.id ? `<audio controls autoplay src="${esc(this._playing.url)}"></audio>` : ""}</div>`;
    });
    h += `</div>${list.length ? `<div class="btns" style="margin-top:6px"><button class="ghost sm" data-a="delall">Alle löschen</button></div>` : ""}</div>`;
    const g = this._one("voicemail_greeting"), gs = this._st(g);
    h += `<div><h3><ha-icon icon="mdi:account-voice"></ha-icon>Ansage</h3><div class="sec">`;
    if (gs) h += `<div class="row"><div class="t"><b>Ansage</b></div><select data-a="select" data-id="${g}">${(gs.attributes.options || []).map((o) => `<option value="${o}" ${o === gs.state ? "selected" : ""}>${o === "own" ? "Eigene Aufnahme" : "Standardansage"}</option>`).join("")}</select></div>`;
    h += this._field("voicemail_text", "Text der Standardansage");
    h += `</div><div class="empty" style="padding:4px 0">Eigene Ansage: am Telefon *99 wählen, nach dem Ton sprechen, mit *98 anhören.</div></div>`;
    return h;
  }

  _settings() {
    const s = (k, l, sub) => this._sw(this._one(k), l, sub);
    return `<div><h3><ha-icon icon="mdi:phone-forward"></ha-icon>Rufumleitung</h3><div class="sec">${s("forward", "Rufumleitung", "Wenn niemand abnimmt")}${this._field("forward_number", "Zielnummer")}${this._num("forward_after", "Wartezeit")}</div></div>
<div><h3><ha-icon icon="mdi:phone-dial"></ha-icon>Fernwahl</h3><div class="sec">${s("dial", "Fernwahl", "Von erlaubten Handynummern per PIN")}${this._field("dial_numbers", "Erlaubte Nummern")}${this._field("dial_pin", "PIN ändern", "password")}</div></div>
<div><h3><ha-icon icon="mdi:shield-lock-outline"></ha-icon>Sperren</h3><div class="sec">${s("allow_international", "Ausland erlauben")}${s("allow_premium", "Teure Nummern erlauben", "0900, 0137, 0190")}${s("allow_emergency", "Notruf 110/112 erlauben")}</div></div>
<div><h3><ha-icon icon="mdi:phone-hangup"></ha-icon>Absender</h3><div class="sec">${s("hide_number", "Rufnummer unterdrücken", "Ausgehende Anrufe ohne Absendernummer")}</div></div>
<div class="btns"><button class="ghost" data-a="nav" data-v="/config/integrations/integration/sip_homepbx">Einrichten (Anschluss, Meldungen)</button><button class="ghost" data-a="nav" data-v="/config/app/7345af7c_sip_homepbx/logs">SIP-Protokoll</button></div>`;
  }

  /* ---------- Aktionen ---------- */
  async _svc(service, data, domain = DOMAIN) {
    try { await this._hass.callService(domain, service, data); return true; }
    catch (err) { this._toast(err && err.message ? err.message : String(err)); return false; }
  }
  _toast(msg) {
    this.dispatchEvent(new CustomEvent("hass-notification", { detail: { message: msg }, bubbles: true, composed: true }));
  }
  _extOptions(sel) {
    return this._extensions().map((e) => `<option value="${esc(e.num)}" ${e.num === sel ? "selected" : ""}>${esc(e.num)} ${esc(e.label)}</option>`).join("");
  }

  _dialog(title, fields, okText, onOk, extra = "") {
    const dlg = this.shadowRoot.querySelector("#dlg");
    const f = fields.map((x, i) => `<div><label>${esc(x.label)}</label>${
      x.type === "ext" ? `<select class="w" id="f${i}">${this._extOptions(x.value)}</select>`
      : x.type === "area" ? `<textarea class="w" id="f${i}" rows="3"></textarea>`
      : `<input class="w" id="f${i}" type="${x.type || "text"}" value="${esc(x.value || "")}">`}</div>`).join("");
    dlg.innerHTML = `<div class="box"><h3>${esc(title)}</h3>${extra}${f}<div class="err" id="derr"></div><div class="btns"><button id="dok">${esc(okText)}</button><button class="ghost" id="dno">Abbrechen</button></div></div>`;
    dlg.classList.add("on");
    const close = () => { dlg.classList.remove("on"); dlg.innerHTML = ""; };
    dlg.querySelector("#dno").onclick = close;
    dlg.onclick = (e) => { if (e.target === dlg) close(); };
    dlg.querySelector("#dok").onclick = async () => {
      const vals = fields.map((_, i) => dlg.querySelector("#f" + i).value.trim());
      const miss = fields.findIndex((x, i) => x.req && !vals[i]);
      if (miss >= 0) { dlg.querySelector("#derr").textContent = "Bitte " + fields[miss].label + " ausfüllen."; return; }
      if (await onOk(vals)) close();
    };
    const first = dlg.querySelector("input,textarea,select"); if (first) setTimeout(() => first.focus(), 50);
  }

  async _click(e) {
    const el = e.target.closest("[data-a]");
    if (!el || el.tagName === "INPUT" && el.type !== "button" || el.tagName === "SELECT") return;
    const a = el.dataset.a, v = el.dataset.v;
    const first = this._extensions()[0]?.num;
    switch (a) {
      case "tab": this._tab = v; this._sig = ""; this._render(); break;
      case "nav": history.pushState(null, "", v); window.dispatchEvent(new CustomEvent("location-changed")); break;
      case "dial": this._dialog("Anrufen", [{ label: "Von Nebenstelle", type: "ext", value: v || first, req: 1 }, { label: "Rufnummer", req: 1 }], "Anrufen", ([x, n]) => this._svc("call", { extension: x, number: n })); break;
      case "hangup": await this._svc("hangup", { extension: v }); break;
      case "announce": this._dialog("Ansage sprechen", [{ label: "Text", type: "area", req: 1 }, { label: "Nebenstellen (leer = alle erreichbaren)" }], "Sprechen", ([t, x]) => this._svc("announce", { message: t, extension: x })); break;
      case "addext": this._dialog("Nebenstelle anlegen", [{ label: "Nummer (2 bis 6 Ziffern)", req: 1 }, { label: "Bezeichnung (z. B. DECT)" }, { label: "Passwort (mindestens 8 Zeichen)", type: "password", req: 1 }], "Anlegen", ([n, l, p]) => this._svc("add_extension", { number: n, label: l, password: p, show_qr: true }), `<div class="empty">Die App startet danach neu (ca. 30 Sekunden). Der QR-Code erscheint danach hier.</div>`); break;
      case "delext": this._dialog("Nebenstelle löschen", [{ label: "Nebenstelle", type: "ext", req: 1 }], "Löschen", ([x]) => this._svc("remove_extension", { extension: x, confirm: true }), `<div class="err">Die Nebenstelle wird endgültig gelöscht, die App startet neu.</div>`); break;
      case "qr": await this._svc("create_qr", { extension: v, validity: "10m" }); break;
      case "clearqr": await this._svc("clear_qr", {}); break;
      case "callmenu": this._callMenu(Number(v)); break;
      case "addcontact": this._dialog("Kontakt speichern", [{ label: "Name", req: 1 }, { label: "Rufnummer", req: 1 }], "Speichern", ([n, r]) => this._svc("phonebook_set", { name: n, number: r })); break;
      case "delcontact": if (confirm("Kontakt löschen?")) await this._svc("phonebook_remove", { name_or_number: v }); break;
      case "block": this._dialog("Nummer sperren", [{ label: "Rufnummer", req: 1 }], "Sperren", ([n]) => this._svc("block_add", { number: n })); break;
      case "unblock": await this._svc("block_remove", { number: v }); break;
      case "play": await this._play(v); break;
      case "delmsg": if (confirm("Nachricht löschen?")) { await this._svc("voicemail_delete", { message: v }); } break;
      case "delall": if (confirm("Alle Nachrichten löschen?")) await this._svc("voicemail_delete", { message: "all", confirm: true }); break;
    }
  }

  _callMenu(i) {
    const c = this._attr("call_log", "anrufe")[i];
    if (!c || !c.nummer) return;
    const dlg = this.shadowRoot.querySelector("#dlg");
    dlg.innerHTML = `<div class="box"><h3>${esc(c.name || c.nummer)}</h3><div class="empty">${esc(c.nummer)}</div>
<button id="m1">Zurückrufen</button><button class="ghost" id="m2">Kontakt speichern</button><button class="ghost danger" id="m3">Nummer sperren</button><button class="ghost" id="m0">Schließen</button></div>`;
    dlg.classList.add("on");
    const close = () => { dlg.classList.remove("on"); dlg.innerHTML = ""; };
    dlg.onclick = (e) => { if (e.target === dlg) close(); };
    dlg.querySelector("#m0").onclick = close;
    dlg.querySelector("#m1").onclick = () => { close(); this._dialog("Anrufen", [{ label: "Von Nebenstelle", type: "ext", req: 1 }, { label: "Rufnummer", value: c.nummer, req: 1 }], "Anrufen", ([x, n]) => this._svc("call", { extension: x, number: n })); };
    dlg.querySelector("#m2").onclick = () => { close(); this._dialog("Kontakt speichern", [{ label: "Name", value: c.name || "", req: 1 }, { label: "Rufnummer", value: c.nummer, req: 1 }], "Speichern", ([n, r]) => this._svc("phonebook_set", { name: n, number: r })); };
    dlg.querySelector("#m3").onclick = async () => { if (await this._svc("block_add", { number: c.nummer })) close(); };
  }

  async _play(id) {
    try {
      const res = await this._hass.callWS({ type: "auth/sign_path", path: `/api/${DOMAIN}/voicemail/${id}`, expires: 300 });
      this._playing = { id, url: this._hass.hassUrl(res.path) };
      this._sig = ""; this._render();
    } catch (err) { this._toast("Abspielen nicht möglich: " + (err.message || err)); }
  }

  async _change(e) {
    const el = e.target.closest("[data-a]");
    if (!el) return;
    const id = el.dataset.id, a = el.dataset.a;
    if (a === "toggle") await this._hass.callService("homeassistant", el.checked ? "turn_on" : "turn_off", { entity_id: id }).catch((err) => this._toast(err.message));
    else if (a === "set") {
      if (el.type === "password" && !el.value) return;
      await this._hass.callService("text", "set_value", { entity_id: id, value: el.value }).catch((err) => this._toast(err.message));
      if (el.type === "password") el.value = "";
    } else if (a === "setnum") await this._hass.callService("number", "set_value", { entity_id: id, value: Number(el.value) }).catch((err) => this._toast(err.message));
    else if (a === "select") await this._hass.callService("select", "select_option", { entity_id: id, option: el.value }).catch((err) => this._toast(err.message));
  }
}

if (!customElements.get("sip-homepbx-card")) customElements.define("sip-homepbx-card", SipHomepbxCard);
window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "sip-homepbx-card"))
  window.customCards.push({ type: "sip-homepbx-card", name: "SIP HomePBX Telefon", description: "Telefon-Karte: Nebenstellen, Anrufe, Anrufbeantworter, Einstellungen", preview: false });
console.info(`%c SIP-HOMEPBX-CARD %c ${VERSION}`, "color:#fff;background:#7e57c2", "");
