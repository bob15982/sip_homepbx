/* SIP HomePBX – Telefon-Karte für das Dashboard. Findet die Entitäten selbst (Plattform sip_homepbx). */
const VERSION = "0.30.2";
const DOMAIN = "sip_homepbx";
const TABS = [
  ["home", "Übersicht", "mdi:phone"],
  ["calls", "Anrufe", "mdi:phone-log"],
  ["msgs", "Nachrichten", "mdi:voicemail"],
  ["set", "Einstellungen", "mdi:cog-outline"],
];
const DIR = {
  eingehend: ["mdi:phone-incoming", "var(--ok)"],
  ausgehend: ["mdi:phone-outgoing", "#5cb0ff"],
  intern: ["mdi:phone-in-talk", "var(--mt)"],
  verpasst: ["mdi:phone-missed", "var(--bad)"],
};
const STATE_WORD = { idle: "frei", in_call: "im Gespräch", offline: "offline", unavailable: "nicht erreichbar", unknown: "nicht erreichbar" };
const PAGE = 8;

const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const dayKey = (d) => `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;
const hasNumber = (n) => /\d/.test(String(n || ""));

class SipHomepbxCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._tab = "home";
    this._filter = "all";
    this._lim = PAGE;
    this._open = { book: false, bl: false };
    this._sig = "";
    this._ready = false;
    this._aud = null;
  }

  setConfig(config) {
    this._config = config || {};
    if (!this._ready) this._build();
  }
  connectedCallback() { if (this._hass) this._phoneInit(); }
  disconnectedCallback() { if (this._phoneOff) { this._phoneOff(); this._phoneOff = null; } clearInterval(this._phTick); }
  getCardSize() { return 12; }
  getGridOptions() { return { columns: 12, min_columns: 6 }; }

  set hass(hass) {
    this._hass = hass;
    if (!this._ready) this._build();
    if (this._phone) this._phone.hass = hass; else this._phoneInit();
    const sig = this._signature();
    if (sig === this._sig) return;
    this._sig = sig;
    if (this._busy()) { this._pending = true; return; }
    this._render();
  }

  /* ---------- Entitäten finden ---------- */
  _entities() {
    const out = {};
    for (const [id, e] of Object.entries(this._hass.entities || {})) {
      if (e.platform !== DOMAIN) continue;
      (out[e.translation_key || ""] = out[e.translation_key || ""] || []).push(id);
    }
    return out;
  }
  _one(key) { const l = this._ent[key]; return l && l[0]; }
  _st(id) { return id ? this._hass.states[id] : undefined; }
  _attr(key, name) {
    const s = this._st(this._one(key));
    return (s && s.attributes && s.attributes[name]) || [];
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
      const r = (this._hass.entities || {})[id] || {};
      const same = (key) => (this._ent[key] || []).find((x) => ((this._hass.entities || {})[x] || {}).device_id === r.device_id);
      list.push({ num: String(s.attributes.nummer || this._deviceExt(id) || "?"), label: s.attributes.bezeichnung || "", state: s.state, dnd: same("dnd"), qr: same("phone_setup") });
    }
    return list.sort((a, b) => a.num.localeCompare(b.num, undefined, { numeric: true }));
  }
  /* Anlage erreichbar? */
  _down() {
    const ids = this._ent.connected || [];
    if (!ids.length) return false;
    return ids.every((id) => { const s = this._st(id); return !s || s.state !== "on"; });
  }

  _signature() {
    this._ent = this._entities();
    const ids = Object.values(this._ent).flat();
    return ids.map((id) => { const s = this._hass.states[id]; return s ? id + "=" + s.state + "|" + s.last_updated : id; }).join(";") + "#" + this._tab;
  }

  /* Nur echte Texteingaben halten das Neuzeichnen auf, keine Schalter */
  _busy() {
    const a = this.shadowRoot.activeElement;
    if (!a || !a.closest || !a.closest("#main")) return false;
    if (a.tagName === "TEXTAREA" || a.tagName === "SELECT") return true;
    return a.tagName === "INPUT" && /^(text|number|tel|password|search|email|url)$/.test(a.type || "text");
  }

  _isDark() {
    const fg = getComputedStyle(this).getPropertyValue("--fg").trim();
    const m = /^#([0-9a-f]{6})$/i.exec(fg) || /^#([0-9a-f]{3})$/i.exec(fg);
    if (m) {
      let h = m[1]; if (h.length === 3) h = h.split("").map((c) => c + c).join("");
      const [r, g, b] = [0, 2, 4].map((i) => parseInt(h.substr(i, 2), 16));
      return 0.299 * r + 0.587 * g + 0.114 * b > 140;
    }
    return !!(this._hass && this._hass.themes && this._hass.themes.darkMode);
  }

  /* ---------- Aufbau ---------- */
  _build() {
    this._ready = true;
    this.shadowRoot.innerHTML = `
<style>
:host{--acc:var(--sip-accent,#5468d4);--g:var(--glass,rgba(255,255,255,.065));--ln:var(--line,rgba(255,255,255,.1));--tx:var(--fg,var(--primary-text-color));--mt:var(--mut,var(--secondary-text-color));
 --ok:#1f8a4c;--bad:#d9382a;--warn:#c25f0a;display:block;color:var(--tx);font-family:var(--ff,"Inter","Segoe UI",Roboto,system-ui,sans-serif);font-variant-numeric:tabular-nums;container-type:inline-size}
:host([dark]){--ok:#55cf78;--bad:#ff5a3d;--warn:#ffa24d}
*{box-sizing:border-box}
ha-icon{--mdc-icon-size:20px;display:inline-flex;flex:none}
#main{display:flex;flex-direction:column;gap:18px}
.tabs{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin-bottom:14px}
.tab{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;min-height:56px;padding:6px 2px;border-radius:16px;cursor:pointer;font-size:clamp(9.5px,3.3cqw,12.5px);font-weight:600;letter-spacing:-.01em;background:var(--g);box-shadow:inset 0 0 0 1px var(--ln),var(--sh,none);-webkit-tap-highlight-color:transparent;min-width:0;white-space:nowrap}
.tab ha-icon{--mdc-icon-size:22px;color:var(--acc)}
.tab.on{background:color-mix(in srgb,var(--tx) 16%,transparent);font-weight:700}
.stat{display:flex;align-items:center;gap:14px;padding:16px;border-radius:22px;background:var(--g);box-shadow:inset 0 0 0 1px var(--ln),var(--sh,none)}
.stat .big{width:56px;height:56px;border-radius:50%;display:flex;align-items:center;justify-content:center;flex:none;background:color-mix(in srgb,var(--c) 20%,transparent);color:var(--c);box-shadow:0 0 22px color-mix(in srgb,var(--c) 28%,transparent)}
.stat .big ha-icon{--mdc-icon-size:30px}
.stat b{display:block;font-size:1.2rem;font-weight:700;letter-spacing:-.02em}
.stat small{display:block;color:var(--mt);font-size:.84rem;margin-top:2px}
.stat.ok{--c:var(--ok)}.stat.bad{--c:var(--bad)}.stat.warn{--c:var(--warn)}.stat.call{--c:#5cb0ff}
.tiles{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.tile{display:flex;flex-direction:column;gap:2px;padding:14px;border-radius:20px;background:var(--g);box-shadow:inset 0 0 0 1px var(--ln),var(--sh,none);cursor:pointer;text-align:left;color:var(--tx);min-height:84px;position:relative}
.tile ha-icon{--mdc-icon-size:24px;color:var(--mt)}
.tile b{font-size:1.5rem;font-weight:700;letter-spacing:-.03em;line-height:1.1}
.tile small{color:var(--mt);font-size:.8rem}
.tile.hot{background:color-mix(in srgb,var(--c) 15%,var(--g));box-shadow:inset 0 0 0 1px color-mix(in srgb,var(--c) 45%,transparent)}
.tile.hot ha-icon{color:var(--c)}
h3{margin:0 0 10px;font-size:1.12rem;font-weight:700;letter-spacing:-.015em;display:flex;align-items:center;gap:8px;color:var(--tx)}
h3 ha-icon{color:var(--acc);--mdc-icon-size:22px}
h3.fold{cursor:pointer;margin:0;min-height:44px;-webkit-tap-highlight-color:transparent}
h3.fold .n{font-size:.8rem;font-weight:600;color:var(--mt);margin-left:auto}
h3.fold .chev{transition:transform .2s;color:var(--mt)}h3.fold.open .chev{transform:rotate(180deg)}
.day{margin:6px 2px 0;font-size:.78rem;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--mt)}
.sec{display:flex;flex-direction:column;gap:8px}
.row{display:flex;align-items:center;gap:10px;padding:11px 14px;min-height:56px;border-radius:16px;background:var(--g);box-shadow:inset 0 0 0 1px var(--ln),var(--sh,none);color:var(--tx);width:100%;text-align:left}
.row.tap{cursor:pointer;-webkit-tap-highlight-color:transparent}
.row .t{flex:1;min-width:0}.row .t b{font-weight:650}.row .t small{display:block;font-size:.8rem;color:var(--mt);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.row.col{flex-direction:column;align-items:stretch;gap:8px}
.row.col>b{font-weight:650}
.empty{color:var(--mt);padding:4px 2px;font-size:.85rem}
.sec>.empty{padding:12px 14px;border-radius:16px;background:var(--g);box-shadow:inset 0 0 0 1px var(--ln)}
.warnbox{padding:12px 14px;border-radius:16px;font-size:.88rem;background:color-mix(in srgb,var(--bad) 14%,var(--g));box-shadow:inset 0 0 0 1px color-mix(in srgb,var(--bad) 45%,transparent)}
button{font:inherit;font-weight:600;cursor:pointer;border:0;border-radius:14px;padding:10px 16px;min-height:44px;background:color-mix(in srgb,var(--acc) 85%,#000);color:#fff;-webkit-tap-highlight-color:transparent}
button.ghost{background:var(--g);color:var(--tx);box-shadow:inset 0 0 0 1px var(--ln),var(--sh,none)}
button.danger{color:var(--bad);box-shadow:inset 0 0 0 1px color-mix(in srgb,var(--bad) 45%,transparent)}
button.solid-danger{background:var(--bad);color:#fff}
button.sm{padding:8px 14px;font-size:.86rem;border-radius:12px}
button:disabled,.sw.dis{opacity:.4;pointer-events:none}
.chipsel{display:flex;gap:8px;flex-wrap:wrap}
.chipsel button{min-height:40px;border-radius:999px;padding:8px 14px;font-size:.86rem}
.chipsel button.on{background:color-mix(in srgb,var(--tx) 16%,transparent);color:var(--tx);box-shadow:inset 0 0 0 1px var(--ln)}
.btns{display:flex;flex-wrap:wrap;gap:8px}
input,select,textarea{font:inherit;background:color-mix(in srgb,var(--tx) 7%,transparent);color:var(--tx);border:0;box-shadow:inset 0 0 0 1px var(--ln);border-radius:12px;padding:11px 12px;min-height:44px}
select option{color:#222}
input.w,select.w,textarea.w{width:100%}
textarea{resize:vertical}
.row.ext{flex-wrap:wrap;row-gap:10px}
.dot{width:10px;height:10px;border-radius:50%;background:color-mix(in srgb,var(--mt) 50%,transparent);flex:none}
.dot.ok{background:var(--ok);box-shadow:0 0 8px color-mix(in srgb,var(--ok) 55%,transparent)}.dot.bad{background:var(--bad)}.dot.call{background:var(--warn)}
.acts{display:flex;flex-wrap:wrap;align-items:center;gap:8px;width:100%;padding-left:20px}
.dnd{display:flex;align-items:center;gap:8px;margin-left:auto;font-size:.85rem;color:var(--mt);min-height:44px}
.sw{position:relative;width:46px;height:28px;flex:none;display:inline-block}.sw input{opacity:0;width:100%;height:100%;margin:0;position:absolute;cursor:pointer;z-index:1;min-height:0}
.sw i{position:absolute;inset:0;border-radius:14px;background:color-mix(in srgb,var(--mt) 35%,transparent);transition:.2s}
.sw i:after{content:"";position:absolute;left:3px;top:3px;width:22px;height:22px;border-radius:50%;background:#fff;transition:.2s;box-shadow:0 1px 3px rgba(0,0,0,.3)}
.sw input:checked+i{background:var(--acc)}.sw input:checked+i:after{transform:translateX(18px)}
.qr{text-align:center;padding:14px;border-radius:20px;background:var(--g);box-shadow:inset 0 0 0 1px var(--ln)}.qr img{width:240px;max-width:90%;background:#fff;padding:8px;border-radius:12px;margin:8px 0}
#dlg::backdrop,#ph::backdrop{background:none}
#dlg,#ph{position:fixed;inset:0;width:100%;height:100%;max-width:none;max-height:none;margin:0;padding:0;border:0;color:inherit;box-sizing:border-box;background:rgba(0,0,0,.55);display:none;align-items:flex-end;justify-content:center;z-index:99;-webkit-backdrop-filter:blur(3px);backdrop-filter:blur(3px)}
#dlg.on,#ph.on{display:flex}
.ph{align-items:stretch}
.ph .top{display:flex;align-items:center;gap:10px}.ph .top h3{flex:1}
.ph .num{font-size:1.5rem;text-align:center;letter-spacing:.02em;font-weight:600;min-height:56px;width:100%}
.keys{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;max-width:320px;width:100%;margin:0 auto}
.keys button{min-height:54px;font-size:1.35rem;border-radius:18px;padding:0}
.ph .go{background:#1f8a4c;color:#fff;min-height:54px;font-size:1.05rem}
.ph .off{background:#d9382a;color:#fff;min-height:54px;flex:1}
.ph .who{text-align:center;padding:14px 0 4px}.ph .who b{display:block;font-size:1.5rem;letter-spacing:-.02em;overflow-wrap:anywhere}.ph .who span{display:block;color:var(--mt);margin-top:6px;font-size:1.05rem}
.ph .btns button{flex:1}
.ph .list{display:flex;flex-direction:column;gap:6px}
.ph .row ha-icon{color:var(--ok)}
.box{background:var(--card,var(--bg,var(--card-background-color)));background-image:linear-gradient(var(--g),var(--g));color:var(--tx);border-radius:30px 30px 0 0;padding:20px 18px calc(22px + env(safe-area-inset-bottom));width:min(100vw,520px);max-height:90vh;overflow:auto;display:flex;flex-direction:column;gap:12px;box-shadow:inset 0 0 0 1px var(--ln)}
.box h3{margin:0;font-size:1.2rem}
.box label{font-size:.78rem;color:var(--mt);display:block;margin-bottom:3px}
.box p{margin:0;color:var(--mt);font-size:.92rem}
.err{color:var(--bad);font-size:.85rem}
audio{width:100%}
.pick{display:flex;flex-wrap:wrap;gap:6px}.pick button{min-height:36px;padding:6px 12px;font-size:.82rem;border-radius:999px}
</style>
<div id="stat"></div><div class="tabs" id="tabs"></div><div id="main"></div><dialog id="dlg"></dialog><dialog id="ph"></dialog>`;
    this.shadowRoot.addEventListener("click", (e) => this._click(e));
    this.shadowRoot.addEventListener("change", (e) => this._change(e));
    this.shadowRoot.addEventListener("focusout", () => setTimeout(() => {
      if (this._pending && !this._busy()) { this._pending = false; this._render(); }
    }, 150));
  }

  _render() {
    if (!this._hass) return;
    const $ = (s) => this.shadowRoot.querySelector(s);
    this.toggleAttribute("dark", this._isDark());
    this._down_ = this._down();
    $("#stat").innerHTML = this._statusCard();
    $("#tabs").innerHTML = TABS.map(([k, n, i]) => `<div class="tab ${k === this._tab ? "on" : ""}" data-a="tab" data-v="${k}" role="tab"><ha-icon icon="${i}"></ha-icon>${n}</div>`).join("");
    $("#main").innerHTML = { home: () => this._home(), calls: () => this._calls(), msgs: () => this._msgs(), set: () => this._settings() }[this._tab]();
    // Wiedergabe erhalten: dasselbe Audio-Element wieder einsetzen (im selben Takt, damit es nicht pausiert)
    const slot = this.shadowRoot.querySelector("[data-audio]");
    if (slot && this._aud && slot.dataset.audio === this._aud.dataset.id) slot.replaceWith(this._aud);
  }

  /* ---------- Teile ---------- */
  _statusCard() {
    const down = this._down_;
    const exts = this._extensions();
    const reach = exts.filter((e) => e.state === "idle" || e.state === "in_call").length;
    const trunk = this._st(this._one("trunk_connected"));
    const calls = Number(this._st(this._one("active_calls"))?.state) || 0;
    const tname = trunk ? (trunk.attributes.friendly_name || "Anschluss").replace(/\s*Verbunden$/i, "") : "Anschluss";
    let cls, icon, head, sub;
    if (down) { cls = "bad"; icon = "mdi:phone-off"; head = "Anlage nicht erreichbar"; sub = "Die Telefonanlage antwortet nicht. Telefonieren ist gerade nicht möglich."; }
    else if (trunk && trunk.state !== "on") { cls = "warn"; icon = "mdi:phone-alert"; head = "Anschluss gestört"; sub = `${tname} nicht verbunden · ${reach} von ${exts.length} Nebenstellen erreichbar`; }
    else if (calls > 0) { cls = "call"; icon = "mdi:phone-in-talk"; head = "Gespräch läuft"; sub = `${tname} verbunden · ${reach} von ${exts.length} Nebenstellen erreichbar`; }
    else { cls = "ok"; icon = "mdi:phone-check"; head = "Alles bereit"; sub = `${tname} verbunden · ${reach} von ${exts.length} Nebenstellen erreichbar`; }
    return `<div class="stat ${cls}" style="margin-bottom:14px"><div class="big"><ha-icon icon="${icon}"></ha-icon></div><div><b>${head}</b><small>${esc(sub)}</small></div></div>`;
  }

  _sw(id, label, sub) {
    const s = this._st(id);
    if (!s) return "";
    const dis = s.state === "unavailable";
    return `<div class="row"><div class="t"><b>${esc(label)}</b>${sub ? `<small>${esc(sub)}</small>` : ""}</div>
<label class="sw ${dis ? "dis" : ""}"><input type="checkbox" data-a="toggle" data-id="${id}" ${s.state === "on" ? "checked" : ""} ${dis ? "disabled" : ""}><i></i></label></div>`;
  }
  _field(key, label, { type = "text", wide = false, area = false } = {}) {
    const id = this._one(key); const s = this._st(id);
    if (!s) return "";
    const v = type === "password" || s.state === "unknown" || s.state === "unavailable" ? "" : s.state;
    const ph = type === "password" ? "neue PIN eingeben" : "";
    const input = area
      ? `<textarea class="w" rows="3" ${s.attributes.max ? `maxlength="${s.attributes.max}"` : ""} data-a="set" data-id="${id}">${esc(v)}</textarea>`
      : `<input class="${wide ? "w" : ""}" data-a="set" data-id="${id}" type="${type}" value="${esc(v)}" placeholder="${ph}" ${wide ? "" : 'style="width:55%;min-width:0"'}>`;
    return wide || area
      ? `<div class="row col"><b>${esc(label)}</b>${input}</div>`
      : `<div class="row"><div class="t"><b>${esc(label)}</b></div>${input}</div>`;
  }
  _num(key, label, unit = "s") {
    const id = this._one(key); const s = this._st(id);
    if (!s) return "";
    return `<div class="row"><div class="t"><b>${esc(label)}</b></div><input data-a="setnum" data-id="${id}" type="number" inputmode="numeric" min="${s.attributes.min ?? 0}" max="${s.attributes.max ?? 999}" value="${esc(s.state)}" style="width:90px"> ${unit}</div>`;
  }

  /* Warnung, solange Notruf 110/112 über die Anlage gesperrt ist */
  _sosWarn(short) {
    const s = this._st(this._one("allow_emergency"));
    if (!s || s.state !== "off") return "";
    return short
      ? `<div class="warnbox"><b>Notruf gesperrt.</b> Anrufe auf 110 und 112 aus den Nebenstellen kommen nicht durch. Im Notfall das Mobiltelefon benutzen oder unter Einstellungen > Sperren freigeben.</div>`
      : `<div class="warnbox"><b>Achtung:</b> Solange dieser Schalter aus ist, bekommen 110 und 112 aus allen Nebenstellen ein Besetztzeichen.</div>`;
  }

  _missed() { return this._attr("call_log", "anrufe").filter((c) => c.richtung === "verpasst"); }
  _msgList() { return this._attr("voicemail_messages", "nachrichten"); }

  _home() {
    const ex = this._extensions(), down = this._down_;
    const missed = this._missed().length, msgs = this._msgList().length;
    let h = this._sosWarn(true) + `<div class="tiles">
<button class="tile ${missed ? "hot" : ""}" style="--c:var(--bad)" data-a="goto" data-v="calls|missed"><ha-icon icon="mdi:phone-missed"></ha-icon><b>${missed}</b><small>${missed === 1 ? "Verpasster Anruf" : "Verpasste Anrufe"}</small></button>
<button class="tile ${msgs ? "hot" : ""}" style="--c:var(--warn)" data-a="goto" data-v="msgs"><ha-icon icon="mdi:voicemail"></ha-icon><b>${msgs}</b><small>${msgs === 1 ? "Nachricht" : "Nachrichten"} auf dem Anrufbeantworter</small></button></div>`;
    h += `<div><h3><ha-icon icon="mdi:phone-classic"></ha-icon>Nebenstellen</h3><div class="sec">`;
    if (!ex.length) h += `<div class="empty">Noch keine Nebenstellen.</div>`;
    for (const e of ex) {
      const unreach = e.state === "unavailable" || e.state === "unknown";
      const cls = e.state === "idle" ? "ok" : e.state === "in_call" ? "call" : "bad";
      const offline = down || e.state === "offline" || unreach;
      h += `<div class="row ext"><span class="dot ${cls}"></span><div class="t"><b>${esc(e.num)}</b> ${esc(e.label)}<small>${STATE_WORD[e.state] || esc(e.state)}</small></div>
<div class="acts">${e.state === "in_call" ? `<button class="sm red solid-danger" data-a="hangup" data-v="${esc(e.num)}">Auflegen</button>` : ""}
<button class="sm ghost" data-a="dial" data-v="${esc(e.num)}" ${offline ? "disabled" : ""}>Von hier wählen</button>
${e.dnd ? `<label class="dnd">Nicht stören <span class="sw ${down ? "dis" : ""}"><input type="checkbox" data-a="toggle" data-id="${e.dnd}" ${this._st(e.dnd)?.state === "on" ? "checked" : ""} ${down ? "disabled" : ""}><i></i></span></label>` : ""}</div></div>`;
    }
    h += `</div><div class="empty" style="padding:6px 2px 0">„Von hier wählen“ ruft ein Ziel von dieser Nebenstelle aus an. Nicht stören: Die Nebenstelle klingelt bei Anrufen von außen nicht.</div></div>`;
    h += `<div class="btns"><button data-a="dial" ${down ? "disabled" : ""}>Anrufen</button><button class="ghost" data-a="announce" ${down ? "disabled" : ""}>Ansage sprechen</button></div>
<div class="empty" style="padding:0 2px">Durchsage mit eigener Stimme: am Telefon *80 wählen.</div>`;
    return h;
  }

  _fmtTime(ts) {
    try { return new Date(ts).toLocaleTimeString("de", { hour: "2-digit", minute: "2-digit" }); } catch { return ts; }
  }
  _dayLabel(d) {
    const t = new Date(), y = new Date(); y.setDate(t.getDate() - 1);
    if (dayKey(d) === dayKey(t)) return "Heute";
    if (dayKey(d) === dayKey(y)) return "Gestern";
    return d.toLocaleDateString("de", { weekday: "short", day: "2-digit", month: "2-digit" });
  }

  _calls() {
    const all = this._attr("call_log", "anrufe").map((c) => ({ ...c, _d: new Date(c.zeit) }));
    all.sort((a, b) => b._d - a._d);
    const missedN = all.filter((c) => c.richtung === "verpasst").length;
    const list = this._filter === "missed" ? all.filter((c) => c.richtung === "verpasst") : all;
    // nach Tagen gliedern, direkt aufeinanderfolgende gleiche Anrufe zusammenfassen
    const days = [];
    for (const c of list) {
      const k = isNaN(c._d) ? "?" : dayKey(c._d);
      let day = days[days.length - 1];
      if (!day || day.k !== k) { day = { k, label: isNaN(c._d) ? "" : this._dayLabel(c._d), items: [] }; days.push(day); }
      const last = day.items[day.items.length - 1];
      if (last && last.richtung === c.richtung && (last.nummer || "") === (c.nummer || "") && (last.name || "") === (c.name || "")) { last.n++; last.times.push(c.zeit); }
      else day.items.push({ ...c, n: 1, times: [c.zeit] });
    }
    let h = `<div><div class="chipsel" style="margin-bottom:10px"><button class="ghost ${this._filter === "all" ? "on" : ""}" data-a="filter" data-v="all">Alle</button><button class="ghost ${this._filter === "missed" ? "on" : ""}" data-a="filter" data-v="missed">Verpasst${missedN ? " · " + missedN : ""}</button></div>`;
    h += `<h3><ha-icon icon="mdi:phone-log"></ha-icon>Letzte Anrufe</h3><div class="sec">`;
    const flat = days.reduce((n, d) => n + d.items.length, 0);
    if (!flat) h += `<div class="empty">${this._filter === "missed" ? "Keine verpassten Anrufe." : "Noch keine Anrufe."}</div>`;
    let shown = 0, more = false;
    this._rows = [];
    for (const d of days) {
      if (shown >= this._lim) { more = true; break; }
      h += `<div class="day">${esc(d.label)}</div>`;
      for (const c of d.items) {
        if (shown >= this._lim) { more = true; break; }
        shown++;
        const known = hasNumber(c.nummer);
        const [ic, col] = DIR[c.richtung] || ["mdi:phone", "var(--mt)"];
        const title = c.name || (known ? c.nummer : "Unbekannt");
        const dur = c.dauer ? ` · ${Math.floor(c.dauer / 60)}:${String(c.dauer % 60).padStart(2, "0")}` : "";
        const sub = `${c.n > 1 ? "zuletzt " : ""}${esc(this._fmtTime(c.zeit))}${c.name && known ? " · " + esc(c.nummer) : ""}${c.nebenstelle ? " · NSt " + esc(c.nebenstelle) : ""}${c.n > 1 ? "" : dur}`;
        h += `<div class="row tap" data-a="callmenu" data-v="${this._rows.push(c) - 1}"><ha-icon icon="${ic}" style="color:${col}"></ha-icon><div class="t"><b>${esc(title)}${c.n > 1 ? ` · ${c.n}×` : ""}</b><small>${sub}</small></div></div>`;
      }
    }
    h += `</div>`;
    if (all.length) h += `<div class="btns" style="margin-top:8px">${more ? `<button class="ghost" data-a="more">Mehr anzeigen</button>` : ""}<button class="ghost danger" data-a="clearlog">Anrufe löschen</button></div>`;
    h += `${flat ? `<div class="empty" style="padding:6px 2px 0">Anruf antippen: zurückrufen, Kontakt speichern, sperren oder löschen.</div>` : ""}</div>`;
    const book = this._attr("phonebook", "eintraege");
    h += `<div><h3 class="fold ${this._open.book ? "open" : ""}" data-a="fold" data-v="book"><ha-icon icon="mdi:book-account"></ha-icon>Telefonbuch<span class="n">${book.length}</span><ha-icon class="chev" icon="mdi:chevron-down"></ha-icon></h3>`;
    if (this._open.book) {
      h += `<div class="sec" style="margin-top:8px">`;
      if (!book.length) h += `<div class="empty">Noch keine Kontakte.</div>`;
      for (const k of book) h += `<div class="row"><div class="t"><b>${esc(k.name)}</b><small>${esc(k.nummer)}</small></div><button class="sm ghost" data-a="delcontact" data-v="${esc(k.nummer)}" data-n="${esc(k.name)}">Löschen</button></div>`;
      h += `<div class="btns"><button class="ghost" data-a="addcontact">Kontakt speichern</button></div></div>`;
    }
    h += `</div>`;
    const bl = this._attr("blocklist", "nummern");
    h += `<div><h3 class="fold ${this._open.bl ? "open" : ""}" data-a="fold" data-v="bl"><ha-icon icon="mdi:phone-cancel"></ha-icon>Sperrliste<span class="n">${bl.length}</span><ha-icon class="chev" icon="mdi:chevron-down"></ha-icon></h3>`;
    if (this._open.bl) {
      h += `<div class="sec" style="margin-top:8px">`;
      if (!bl.length) h += `<div class="empty">Keine gesperrten Nummern.</div>`;
      for (const b of bl) h += `<div class="row"><div class="t"><b>${esc(b.nummer)}</b>${b.name ? `<small>${esc(b.name)}</small>` : ""}</div><button class="sm ghost" data-a="unblock" data-v="${esc(b.nummer)}">Freigeben</button></div>`;
      h += `<div class="btns"><button class="ghost" data-a="block">Nummer sperren</button></div></div>`;
    }
    return h + `</div>`;
  }

  _msgs() {
    const list = this._msgList();
    let h = `<div class="sec">${this._sw(this._one("voicemail"), "Anrufbeantworter", "Nimmt nach der Wartezeit ab")}${this._num("voicemail_after", "Wartezeit")}</div>`;
    h += `<div><h3><ha-icon icon="mdi:message-voice"></ha-icon>Nachrichten</h3><div class="sec">`;
    if (!list.length) h += `<div class="empty">Keine Nachrichten.</div>`;
    list.slice(0, 20).forEach((m) => {
      const playing = this._aud && this._aud.dataset.id === m.id;
      h += `<div class="row" style="flex-wrap:wrap"><div class="t"><b>${esc(m.name || (hasNumber(m.nummer) ? m.nummer : "Unbekannt"))}</b><small>${esc(this._dayLabel(new Date(m.zeit)))}, ${esc(this._fmtTime(m.zeit))} · ${esc(m.sekunden)} s</small></div>
<button class="sm" data-a="play" data-v="${esc(m.id)}">${playing ? "Läuft" : "Abspielen"}</button>
<button class="sm ghost" data-a="delmsg" data-v="${esc(m.id)}">Löschen</button>
${playing ? `<div data-audio="${esc(m.id)}" style="width:100%"></div>` : ""}</div>`;
    });
    h += `</div>${list.length ? `<div class="btns" style="margin-top:8px"><button class="ghost danger" data-a="delall">Alle löschen</button></div>` : ""}</div>`;
    const g = this._one("voicemail_greeting"), gs = this._st(g);
    h += `<div><h3><ha-icon icon="mdi:account-voice"></ha-icon>Ansage</h3><div class="sec">`;
    if (gs) h += `<div class="row"><div class="t"><b>Ansage</b></div><select data-a="select" data-id="${g}">${(gs.attributes.options || []).map((o) => `<option value="${o}" ${o === gs.state ? "selected" : ""}>${o === "own" ? "Eigene Aufnahme" : "Standardansage"}</option>`).join("")}</select></div>`;
    h += this._field("voicemail_text", "Text der Standardansage", { area: true });
    h += `</div><div class="empty" style="padding:6px 2px 0">Eigene Ansage: am Telefon *99 wählen, nach dem Ton sprechen, mit *98 anhören.</div></div>`;
    return h;
  }

  _settings() {
    const s = (k, l, sub) => this._sw(this._one(k), l, sub);
    const ex = this._extensions();
    let h = `${this._one("push") ? `<div><h3><ha-icon icon="mdi:cellphone-message"></ha-icon>Unterwegs annehmen</h3><div class="sec">${s("push", "Anrufe per Benachrichtigung", "Antippen öffnet den Hörer im Browser")}</div></div>` : ""}<div><h3><ha-icon icon="mdi:phone-forward"></ha-icon>Rufumleitung</h3><div class="sec">${s("forward", "Rufumleitung", "Wenn niemand abnimmt")}${this._field("forward_number", "Zielnummer", { type: "tel" })}${this._num("forward_after", "Wartezeit")}</div></div>
<div><h3><ha-icon icon="mdi:phone-dial"></ha-icon>Fernwahl</h3><div class="sec">${s("dial", "Fernwahl", "Von erlaubten Handynummern per PIN")}${this._field("dial_numbers", "Erlaubte Nummern", { area: true })}${this._field("dial_pin", "PIN ändern", { type: "password" })}</div></div>
<div><h3><ha-icon icon="mdi:shield-lock-outline"></ha-icon>Sperren</h3><div class="sec">${this._sosWarn(false)}${s("allow_international", "Ausland erlauben")}${s("allow_premium", "Teure Nummern erlauben", "0900, 0137, 0190, 118")}${s("allow_emergency", "Notruf 110/112 erlauben")}</div></div>
<div><h3><ha-icon icon="mdi:phone-hangup"></ha-icon>Absender</h3><div class="sec">${s("hide_number", "Rufnummer unterdrücken", "Ausgehende Anrufe ohne Absendernummer")}</div></div>
<div><h3><ha-icon icon="mdi:phone-settings"></ha-icon>Nebenstellen verwalten</h3><div class="sec">`;
    const qr = this._st(this._one("setup_qr"));
    if (qr && qr.attributes.nebenstelle && qr.attributes.entity_picture) {
      h += `<div class="qr"><b>QR-Code für Nebenstelle ${esc(qr.attributes.nebenstelle)}</b><br><img src="${esc(this._hass.hassUrl(qr.attributes.entity_picture))}"><br>
<small>In Linphone: Fernkonfiguration abrufen, QR-Code scannen. Gilt nur einmal.</small><br><button class="sm ghost" data-a="clearqr" style="margin-top:8px">Ausblenden</button></div>`;
    }
    for (const e of ex) if (e.qr) h += `<div class="row"><div class="t"><b>${esc(e.num)}</b> ${esc(e.label)}<small>Handy per QR-Code einrichten</small></div><button class="sm ghost" data-a="qr" data-v="${esc(e.num)}" ${this._down_ ? "disabled" : ""}>QR-Code</button></div>`;
    h += `<div class="btns"><button class="ghost" data-a="addext" ${this._down_ ? "disabled" : ""}>Nebenstelle anlegen</button><button class="ghost danger" data-a="delext" ${this._down_ ? "disabled" : ""}>Nebenstelle löschen</button></div></div></div>
${this._secure() ? `<div class="sec"><h3><ha-icon icon="mdi:cellphone-sound"></ha-icon>Dieses Gerät</h3><div class="row"><div class="t"><b>Anrufe hier annehmen</b><small style="white-space:normal">Klingelt im Browser, solange diese Seite offen ist</small></div><label class="sw"><input type="checkbox" data-a="ringhere" ${this._ringHere() ? "checked" : ""}><i></i></label></div></div>` : ""}
<div class="btns"><button class="ghost" data-a="nav" data-v="/config/integrations/integration/sip_homepbx">Einrichten (Anschluss, Meldungen)</button><button class="ghost" data-a="nav" data-v="/config/app/7345af7c_sip_homepbx/logs">SIP-Protokoll</button><button class="ghost" data-a="mictest">Mikrofon testen</button></div>`;
    return h;
  }

  /* ---------- Aktionen ---------- */
  async _svc(service, data, domain = DOMAIN) {
    try { await this._hass.callService(domain, service, data); return true; }
    catch (err) { this._toast(err && err.message ? err.message : String(err)); return false; }
  }
  _toast(msg) {
    // Bei offenem Fenster die Meldung auch dort zeigen, sonst läge sie dahinter
    const box = this.shadowRoot.querySelector("#dlg.on .box");
    if (box) {
      let err = box.querySelector(".err");
      if (!err) { err = document.createElement("div"); err.className = "err"; box.insertBefore(err, box.querySelector(".btns") || null); }
      err.textContent = msg;
    }
    this.dispatchEvent(new CustomEvent("hass-notification", { detail: { message: msg }, bubbles: true, composed: true }));
  }
  _extOptions(sel, ph) {
    return (ph ? `<option value="">Bitte wählen</option>` : "") + this._extensions().map((e) => `<option value="${esc(e.num)}" ${e.num === sel ? "selected" : ""}>${esc(e.num)} ${esc(e.label)}</option>`).join("");
  }

  /* Bottom-Sheet. bind(dlg, close) hängt Knöpfe ein. */
  _sheet(html, bind, onClose) {
    const dlg = this.shadowRoot.querySelector("#dlg");
    dlg.innerHTML = `<div class="box">${html}</div>`;
    dlg.classList.add("on");
    // showModal: liegt immer über der ganzen Seite, auch wenn die Karte in einem Rahmen steckt
    if (!dlg.open) dlg.showModal();
    const close = () => { dlg.classList.remove("on"); if (dlg.open) dlg.close(); dlg.innerHTML = ""; if (onClose) onClose(); };
    dlg.oncancel = (e) => { e.preventDefault(); close(); };
    dlg.onclick = (e) => { if (e.target === dlg) close(); };
    bind(dlg, close);
    return close;
  }

  _confirm(title, text, okText, danger = true) {
    return new Promise((resolve) => {
      let done = false;
      const fin = (v) => { if (!done) { done = true; resolve(v); } };
      this._sheet(`<h3>${esc(title)}</h3><p>${esc(text)}</p><div class="btns"><button id="cok" class="${danger ? "solid-danger" : ""}">${esc(okText)}</button><button class="ghost" id="cno">Abbrechen</button></div>`, (dlg, close) => {
        dlg.querySelector("#cok").onclick = () => { fin(true); close(); };
        dlg.querySelector("#cno").onclick = () => { fin(false); close(); };
      }, () => fin(false));
    });
  }

  _dialog(title, fields, okText, onOk, { extra = "", busy = "Bitte warten …", contacts = false } = {}) {
    const f = fields.map((x, i) => `<div><label>${esc(x.label)}</label>${
      x.type === "ext" ? `<select class="w" id="f${i}">${this._extOptions(x.value, x.ph)}</select>`
      : x.type === "area" ? `<textarea class="w" id="f${i}" rows="3"></textarea>`
      : `<input class="w" id="f${i}" type="${x.type || "text"}" ${x.type === "tel" ? 'inputmode="tel"' : ""} value="${esc(x.value || "")}">`}</div>`).join("");
    const book = contacts ? this._attr("phonebook", "eintraege") : [];
    const pick = book.length ? `<div><label>Aus dem Telefonbuch</label><div class="pick">${book.map((k, i) => `<button class="ghost" data-pick="${i}">${esc(k.name)}</button>`).join("")}</div></div>` : "";
    this._sheet(`<h3>${esc(title)}</h3>${extra}${f}${pick}<div class="err" id="derr"></div><div class="btns"><button id="dok">${esc(okText)}</button><button class="ghost" id="dno">Abbrechen</button></div>`, (dlg, close) => {
      dlg.querySelector("#dno").onclick = close;
      dlg.querySelectorAll("[data-pick]").forEach((b) => b.onclick = () => {
        const k = book[Number(b.dataset.pick)];
        const idx = fields.findIndex((x) => x.type === "tel");
        if (idx >= 0) dlg.querySelector("#f" + idx).value = k.nummer;
      });
      const ok = dlg.querySelector("#dok");
      ok.onclick = async () => {
        if (ok.disabled) return;
        const vals = fields.map((_, i) => dlg.querySelector("#f" + i).value.trim());
        const miss = fields.findIndex((x, i) => x.req && !vals[i]);
        if (miss >= 0) { dlg.querySelector("#derr").textContent = "Bitte " + fields[miss].label + " ausfüllen."; return; }
        ok.disabled = true; const old = ok.textContent; ok.textContent = busy;
        const good = await onOk(vals);
        if (good) close(); else { ok.disabled = false; ok.textContent = old; }
      };
      const first = dlg.querySelector("input,textarea,select"); if (first) setTimeout(() => first.focus(), 50);
    });
  }

  async _click(e) {
    const pk = e.target.closest("[data-pick]"); if (pk) return;
    const el = e.target.closest("[data-a]");
    if (!el || (el.tagName === "INPUT" && el.type !== "button") || el.tagName === "SELECT" || el.tagName === "TEXTAREA" || el.disabled) return;
    const a = el.dataset.a, v = el.dataset.v;
    const first = this._extensions().find((x) => x.state === "idle")?.num;
    const rerender = () => { this._sig = ""; this._render(); };
    switch (a) {
      case "tab": this._tab = v; rerender(); break;
      case "goto": { const [t, f] = v.split("|"); this._tab = t; if (f) { this._filter = f; this._lim = PAGE; } rerender(); break; }
      case "filter": this._filter = v; this._lim = PAGE; rerender(); break;
      case "more": this._lim += PAGE; rerender(); break;
      case "fold": this._open[v] = !this._open[v]; rerender(); break;
      case "nav": history.pushState(null, "", v); window.dispatchEvent(new CustomEvent("location-changed")); break;
      case "dial": if (!v) { this._startCall(); break; } this._dialog("Anrufen", [{ label: "Von Nebenstelle", type: "ext", value: v || first, req: 1 }, { label: "Rufnummer", type: "tel", req: 1 }], "Anrufen", ([x, n]) => this._svc("call", { extension: x, number: n }), { busy: "Wird gewählt …", contacts: true }); break;
      case "hangup": await this._svc("hangup", { extension: v }); break;
      case "announce": this._dialog("Ansage sprechen", [{ label: "Text", type: "area", req: 1 }, { label: "Nebenstellen (leer = alle erreichbaren)" }], "Sprechen", ([t, x]) => this._svc("announce", { message: t, extension: x }), { busy: "Wird gesprochen …" }); break;
      case "addext": this._dialog("Nebenstelle anlegen", [{ label: "Nummer (2 bis 6 Ziffern)", type: "tel", req: 1 }, { label: "Bezeichnung (z. B. DECT)" }, { label: "Passwort (mindestens 8 Zeichen)", type: "password", req: 1 }], "Anlegen", ([n, l, p]) => this._svc("add_extension", { number: n, label: l, password: p, show_qr: true }), { busy: "Wird angelegt …", extra: `<p>Die App startet danach neu (ca. 30 Sekunden). Der QR-Code erscheint danach hier.</p>` }); break;
      case "delext": this._dialog("Nebenstelle löschen", [{ label: "Nebenstelle", type: "ext", ph: true, req: 1 }], "Löschen", async ([x]) => {
          if (!(await this._confirm(`Nebenstelle ${x} löschen?`, "Sie wird endgültig gelöscht, die App startet neu.", "Endgültig löschen"))) return false;
          return this._svc("remove_extension", { extension: x, confirm: true });
        }, { busy: "Wird gelöscht …" }); break;
      case "qr": await this._svc("create_qr", { extension: v, validity: "10m" }); break;
      case "clearqr": await this._svc("clear_qr", {}); break;
      case "mictest": this._micTest(); break;
      case "clearlog": this._clearLog(); break;
      case "callmenu": this._callMenu(Number(v)); break;
      case "addcontact": this._dialog("Kontakt speichern", [{ label: "Name", req: 1 }, { label: "Rufnummer", type: "tel", req: 1 }], "Speichern", ([n, r]) => this._svc("phonebook_set", { name: n, number: r }), { busy: "Wird gespeichert …" }); break;
      case "delcontact": if (await this._confirm("Kontakt löschen?", `${el.dataset.n} (${v}) wird aus dem Telefonbuch entfernt.`, "Löschen")) await this._svc("phonebook_remove", { name_or_number: v }); break;
      case "block": this._dialog("Nummer sperren", [{ label: "Rufnummer", type: "tel", req: 1 }], "Sperren", ([n]) => this._svc("block_add", { number: n }), { busy: "Wird gesperrt …" }); break;
      case "unblock": await this._svc("block_remove", { number: v }); break;
      case "play": await this._play(v); break;
      case "delmsg": if (await this._confirm("Nachricht löschen?", "Die Aufnahme wird endgültig gelöscht.", "Löschen")) { if (this._aud && this._aud.dataset.id === v) this._stopAudio(); await this._svc("voicemail_delete", { message: v }); } break;
      case "delall": if (await this._confirm("Alle Nachrichten löschen?", "Alle Aufnahmen werden endgültig gelöscht.", "Alle löschen")) { this._stopAudio(); await this._svc("voicemail_delete", { message: "all", confirm: true }); } break;
    }
  }

  _callMenu(i) {
    const c = (this._rows || [])[i];
    if (!c) return;
    const known = hasNumber(c.nummer), title = c.name || (known ? c.nummer : "Unbekannt");
    this._sheet(`<h3>${esc(title)}${c.n > 1 ? ` · ${c.n}×` : ""}</h3><p>${known ? esc(c.nummer) : "Ohne Rufnummer, daher kein Rückruf möglich."}</p>
${known ? `<button id="m1">Zurückrufen</button><button class="ghost" id="m2">Kontakt speichern</button><button class="ghost danger" id="m3">Nummer sperren</button>` : ""}<button class="ghost danger" id="m4">Aus der Liste löschen${c.n > 1 ? ` (${c.n} Anrufe)` : ""}</button><button class="ghost" id="m0">Schließen</button>`, (dlg, close) => {
      dlg.querySelector("#m0").onclick = close;
      const once = (id, busy, run) => {
        const b = dlg.querySelector(id), old = b.textContent;
        b.onclick = async () => { if (b.disabled) return; b.disabled = true; b.textContent = busy; if (await run()) close(); else { b.disabled = false; b.textContent = old; } };
      };
      once("#m4", "Wird gelöscht …", () => this._svc("call_log_delete", { time: c.times.join(",") }));
      if (!known) return;
      dlg.querySelector("#m1").onclick = () => { close(); this._startCall(c.nummer, true); };
      dlg.querySelector("#m2").onclick = () => { close(); this._dialog("Kontakt speichern", [{ label: "Name", value: c.name || "", req: 1 }, { label: "Rufnummer", type: "tel", value: c.nummer, req: 1 }], "Speichern", ([n, r]) => this._svc("phonebook_set", { name: n, number: r }), { busy: "Wird gespeichert …" }); };
      once("#m3", "Wird gesperrt …", () => this._svc("block_add", { number: c.nummer }));
    });
  }

  /* ---------- Hörer: telefonieren direkt im Browser ---------- */
  _secure() { return !!(window.isSecureContext && navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.RTCPeerConnection); }
  _ringHere() { if (this._phone) return this._phone.ringHere; try { return localStorage.getItem("sip_homepbx_ring") !== "off"; } catch { return true; } }
  _safeUrl() {
    const ext = this._hass.config && this._hass.config.external_url;
    if (!ext || !ext.startsWith("https://")) return "";
    const base = ext.replace(/\/$/, "");
    return base === location.origin ? "" : base;
  }
  /* Anrufen: hier im Hörer, sonst über die sichere Adresse im Browser, sonst über eine Nebenstelle */
  _startCall(number = "", now = false) {
    const nr = String(number || "").replace(/[^\d+*#]/g, "");
    if (this._secure()) { this._openPhone(nr); if (now && nr) this._dialHere(nr); return; }
    const base = this._safeUrl();
    if (base) { window.open(`${base}${location.pathname}?homepbx=dial${nr ? "#tel=" + encodeURIComponent(nr) : ""}`, "_blank", "noopener"); return; }
    this._viaExtension(nr);
  }
  _viaExtension(number = "") {
    this._dialog("Anrufen", [{ label: "Von Nebenstelle", type: "ext", value: this._extensions().find((x) => x.state === "idle")?.num, req: 1 }, { label: "Rufnummer", type: "tel", value: number, req: 1 }], "Anrufen", ([x, n]) => this._svc("call", { extension: x, number: n }), { busy: "Wird gewählt …", contacts: true });
  }
  async _phoneInit() {
    if (this._phoneOff || !this.isConnected || !this._secure()) return;
    this._phoneOff = () => {};
    // Von der App hierher geschickt? Dann gleich das Wählfeld zeigen (gewählt wird erst auf Tippen)
    const q = new URLSearchParams(location.search);
    if (q.get("homepbx") === "dial") {
      const nr = (/[#&]tel=([^&]*)/.exec(location.hash) || [])[1] || "";
      q.delete("homepbx"); const rest = q.toString();
      history.replaceState(history.state, "", location.pathname + (rest ? "?" + rest : ""));
      let tel = ""; try { tel = decodeURIComponent(nr).replace(/[^\d+*#]/g, ""); } catch {}
      this._openPhone(tel);
    }
    try {
      const mod = await import(`/${DOMAIN}/sip-homepbx-phone.js?v=${VERSION}`);
      if (!this.isConnected) { this._phoneOff = null; return; }
      this._phone = mod.phone;
      this._phoneOff = mod.phone.attach(() => this._phoneChanged(), this._hass);
      this._phoneChanged();
    } catch (err) { console.warn("SIP HomePBX:", err); this._phoneOff = null; }
  }
  _phoneChanged() {
    const call = this._phone && this._phone.call, d = this.shadowRoot.querySelector("#ph"), open = d.classList.contains("on");
    if (call && !open) { this._phAuto = true; this._openPhone(); return; }
    if (!open) return;
    if (!call && this._phAuto) { this._closePhone(); return; }
    this._drawPhone();
  }
  async _dialHere(nr) {
    for (let i = 0; i < 50 && !this._phone; i++) await new Promise((r) => setTimeout(r, 100));
    if (!this._phone) { this._toast("Der Hörer konnte nicht geladen werden."); return; }
    this._phAuto = false;
    this._phone.dial(nr);
  }
  _closePhone() {
    const d = this.shadowRoot.querySelector("#ph");
    clearInterval(this._phTick); d.classList.remove("on"); if (d.open) d.close(); d.innerHTML = ""; this._phView = ""; this._phAuto = false;
  }
  _openPhone(number = "") {
    const d = this.shadowRoot.querySelector("#ph");
    this._phNum = number; this._phView = "";
    d.classList.add("on"); if (!d.open) d.showModal();
    const away = () => { if (!(this._phone && this._phone.call)) this._closePhone(); };
    d.oncancel = (e) => { e.preventDefault(); away(); };
    d.onclick = (e) => { if (e.target === d) away(); };
    clearInterval(this._phTick);
    this._phTick = setInterval(() => this._drawPhone(), 1000);
    this._drawPhone();
  }
  _whoIs(call) {
    const digits = (x) => String(x || "").replace(/\D/g, "").replace(/^0049|^49/, "0");
    const hit = this._attr("phonebook", "eintraege").find((k) => digits(k.nummer) && digits(k.nummer) === digits(call.number)) || this._extensions().map((e) => ({ name: e.label || `Nebenstelle ${e.num}`, nummer: e.num })).find((k) => k.nummer === call.number);
    return (hit && hit.name) || (call.name && call.name !== call.number && !/^anonym/i.test(call.name) ? call.name : "") || call.number || "Unbekannt";
  }
  _drawPhone() {
    const d = this.shadowRoot.querySelector("#ph"), p = this._phone, call = p && p.call;
    if (!d.classList.contains("on")) return;
    const view = call ? `${call.phase}|${call.muted}|${this._phKeys ? 1 : 0}` : "dial";
    const line = call ? this._callLine(call) : p && p.outdated ? "Neue Version: bitte Seite neu laden" : !p || p.reg === "connecting" ? "Verbinde mit der Anlage …" : p.reg === "ready" || !p.ringHere ? "Bereit" : "Anlage gerade nicht erreichbar";
    if (view !== this._phView) {
      this._phView = view;
      d.innerHTML = `<div class="box ph">${call ? this._callHtml(call) : this._dialHtml()}</div>`;
      if (call) this._bindCall(d, p); else { this._phKeys = false; this._bindDial(d); }
    }
    const st = d.querySelector("#pst"); if (st) st.textContent = line;
  }
  _callLine(c) {
    if (c.phase === "active") { const s = Math.floor((Date.now() - c.since) / 1000); return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}${c.muted ? " · stumm" : ""}`; }
    return { calling: "Wird gewählt …", alerting: "Es klingelt …", ringing: "Eingehender Anruf", connecting: "Verbinde …", ended: c.text || "Gespräch beendet" }[c.phase] || "";
  }
  _keysHtml() { return `<div class="keys">${"123456789*0#".split("").map((k) => `<button class="ghost" data-k="${k}">${k}</button>`).join("")}</div>`; }
  _callHtml(c) {
    const who = this._whoIs(c);
    const head = `<div class="who"><b>${esc(who)}</b>${c.number && who !== c.number ? `<span>${esc(c.number)}</span>` : ""}<span id="pst"></span></div>`;
    if (c.phase === "ended") return head;
    if (c.phase === "ringing") return `${head}<div class="btns"><button class="off" id="pno">Ablehnen</button><button class="go" id="pyes">Annehmen</button></div>`;
    return `${head}${c.phase === "active" ? `${this._phKeys ? this._keysHtml() : ""}<div class="btns"><button class="ghost" id="pmute">${c.muted ? "Ton wieder an" : "Stummschalten"}</button><button class="ghost" id="pkeys">${this._phKeys ? "Tasten ausblenden" : "Tasten"}</button></div>` : ""}<div class="btns"><button class="off" id="pend">Auflegen</button></div>`;
  }
  _bindCall(d, p) {
    const on = (id, fn) => { const b = d.querySelector(id); if (b) b.onclick = fn; };
    on("#pno", () => p.hangup()); on("#pend", () => p.hangup()); on("#pyes", () => p.answer()); on("#pmute", () => p.mute());
    on("#pkeys", () => { this._phKeys = !this._phKeys; this._drawPhone(); });
    d.querySelectorAll("[data-k]").forEach((b) => b.onclick = () => p.dtmf(b.dataset.k));
  }
  _dialHtml() {
    return `<div class="top"><h3>Anrufen</h3><small id="pst" style="color:var(--mt)"></small></div>
<input class="num" id="pnum" type="tel" inputmode="none" autocomplete="off" placeholder="Nummer" aria-label="Rufnummer" value="${esc(this._phNum || "")}">
${this._keysHtml()}
<div class="btns" style="max-width:320px;width:100%;margin:0 auto"><button class="ghost" id="pdel" aria-label="Letzte Ziffer löschen">Löschen</button><button class="go" id="pgo" style="flex:2">Anrufen</button></div>
<label style="margin:6px 0 0">Telefonbuch</label><input class="w" id="pfind" type="text" placeholder="Name suchen" autocomplete="off"><div class="list" id="plist"></div>
<div class="btns"><button class="ghost sm" id="pext">Über ein anderes Telefon anrufen</button><button class="ghost sm" id="pcls">Schließen</button></div>`;
  }
  _bindDial(d) {
    const $ = (x) => d.querySelector(x), num = $("#pnum"), list = $("#plist"), find = $("#pfind");
    const keep = () => { this._phNum = num.value; };
    const book = this._attr("phonebook", "eintraege").map((k) => ({ n: k.name, r: k.nummer })).concat(this._extensions().filter((e) => e.state !== "offline" && e.state !== "unavailable").map((e) => ({ n: e.label || `Nebenstelle ${e.num}`, r: e.num, int: 1 })));
    const fill = () => {
      const f = find.value.trim().toLowerCase(), hits = book.map((k, i) => ({ ...k, i })).filter((k) => !f || k.n.toLowerCase().includes(f) || k.r.includes(f));
      list.innerHTML = hits.map((k) => `<div class="row tap" role="button" tabindex="0" data-c="${k.i}"><div class="t"><b>${esc(k.n)}</b><small>${k.int ? "Nebenstelle " : ""}${esc(k.r)}</small></div><ha-icon icon="mdi:phone"></ha-icon></div>`).join("") || `<div class="empty">${f ? "Kein Treffer." : "Noch keine Kontakte gespeichert."}</div>`;
      list.querySelectorAll("[data-c]").forEach((x) => { x.onclick = () => this._dialHere(book[Number(x.dataset.c)].r); x.onkeydown = (e) => { if (e.key === "Enter") x.onclick(); }; });
    };
    const go = () => { keep(); const nr = num.value.replace(/[^\d+*#]/g, ""); if (nr) this._dialHere(nr); else { $("#pst").textContent = "Bitte eine Nummer eingeben"; } };
    num.oninput = keep; num.onkeydown = (e) => { if (e.key === "Enter") go(); };
    d.querySelectorAll("[data-k]").forEach((b) => b.onclick = () => { num.value += b.dataset.k; keep(); });
    $("#pdel").onclick = () => { num.value = num.value.slice(0, -1); keep(); };
    $("#pgo").onclick = go; find.oninput = fill; fill();
    $("#pcls").onclick = () => this._closePhone();
    $("#pext").onclick = () => { const nr = num.value; this._closePhone(); this._viaExtension(nr); };
  }

  /* Prüft, ob dieses Gerät im Dashboard telefonieren könnte. Der Ton bleibt auf dem Gerät. */
  _micTest() {
    const secure = window.isSecureContext, api = !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia), rtc = !!window.RTCPeerConnection;
    const ext = this._hass.config && this._hass.config.external_url;
    const line = (ok, t) => `<div style="display:flex;gap:12px;align-items:center;padding:6px 2px"><span class="dot ${ok ? "ok" : "bad"}"></span><div class="t">${t}</div></div>`;
    const alt = !api && !secure && ext && ext.startsWith("https://") ? ext.replace(/\/$/, "") : "";
    let stream = null, ctx = null, timer = null, closed = false;
    const stop = () => {
      clearInterval(timer); timer = null;
      if (stream) { stream.getTracks().forEach((t) => t.stop()); stream = null; }
      if (ctx) { ctx.close().catch(() => {}); ctx = null; }
    };
    this._sheet(`<h3>Mikrofon testen</h3><p>Prüft, ob du auf diesem Gerät im Dashboard telefonieren könntest. Es wird nichts gespeichert oder gesendet.</p><div>
${line(secure, `<b>Verbindung</b><br><small>${esc(location.origin)} · ${secure ? "sicher" : "nicht sicher"}</small>`)}
${line(api, `<b>Mikrofon-Zugriff</b><br><small>${api ? "wird angeboten" : "wird hier nicht angeboten"}</small>`)}
${line(rtc, `<b>Telefonie-Technik (WebRTC)</b><br><small>${rtc ? "vorhanden" : "fehlt"}</small>`)}</div>
<div id="mres">${api ? "" : `<p>Das Mikrofon ist über diese Adresse gesperrt.${alt ? ` Über <b>${esc(alt)}</b> sollte es gehen. Dafür muss dieses Gerät die Adresse erreichen (zum Beispiel mit eingeschaltetem VPN).` : ""}</p>`}</div>
<div class="btns">${api ? `<button id="mgo">Test starten</button>` : alt ? `<button id="mopen">Sichere Adresse im Browser öffnen</button>` : ""}<button class="ghost" id="mno">Schließen</button></div>`, (dlg, close) => {
      dlg.querySelector("#mno").onclick = close;
      const open = dlg.querySelector("#mopen");
      if (open) open.onclick = () => window.open(alt + location.pathname, "_blank", "noopener");
      const go = dlg.querySelector("#mgo"), res = dlg.querySelector("#mres");
      if (!go) return;
      go.onclick = async () => {
        if (go.disabled) return;
        go.disabled = true; go.textContent = "Warte auf Erlaubnis …"; res.innerHTML = "";
        try {
          const got = await navigator.mediaDevices.getUserMedia({ audio: true });
          if (closed) { got.getTracks().forEach((t) => t.stop()); return; }
          stream = got;
          ctx = new (window.AudioContext || window.webkitAudioContext)();
          if (ctx.state === "suspended") await ctx.resume();
          const an = ctx.createAnalyser(); an.fftSize = 1024;
          ctx.createMediaStreamSource(stream).connect(an);
          const buf = new Uint8Array(an.fftSize), end = Date.now() + 6000; let peak = 0;
          go.textContent = "Bitte sprechen …";
          res.innerHTML = `<p>Sprich jetzt ein paar Worte.</p><div style="height:14px;border-radius:7px;overflow:hidden;box-shadow:inset 0 0 0 1px var(--ln,rgba(128,128,128,.4))"><div id="mbar" style="height:100%;width:0;background:var(--ok);transition:width .1s"></div></div>`;
          timer = setInterval(() => {
            an.getByteTimeDomainData(buf);
            const lvl = Math.max(...buf.map((v) => Math.abs(v - 128))) / 128;
            peak = Math.max(peak, lvl);
            const bar = dlg.querySelector("#mbar"); if (bar) bar.style.width = Math.min(100, lvl * 200) + "%";
            if (Date.now() < end) return;
            stop();
            res.innerHTML = `<p><b>${peak > 0.03 ? "Mikrofon funktioniert." : "Mikrofon ist frei, aber es kam kein Ton an."}</b> Lautstärke: ${Math.round(peak * 100)} %</p>`;
            go.disabled = false; go.textContent = "Noch einmal testen";
          }, 100);
        } catch (err) {
          stop();
          const why = { NotAllowedError: "Der Zugriff wurde abgelehnt. Erlaube das Mikrofon in den Einstellungen des Handys für diese App oder diesen Browser.", NotFoundError: "Kein Mikrofon gefunden.", NotReadableError: "Das Mikrofon wird gerade von einer anderen App benutzt." }[err && err.name] || "Unbekannter Fehler.";
          res.innerHTML = `<p><b>Kein Zugriff auf das Mikrofon.</b> ${why}<br><small>${esc((err && err.name) || "Fehler")}: ${esc((err && err.message) || "")}</small></p>`;
          go.disabled = false; go.textContent = "Noch einmal testen";
        }
      };
    }, () => { closed = true; stop(); });
  }

  /* Anrufliste löschen: erst die Art wählen, dann bestätigen */
  _clearLog() {
    const all = this._attr("call_log", "anrufe");
    const kinds = [["missed", "Verpasste", "verpasst"], ["incoming", "Angenommene", "eingehend"], ["outgoing", "Ausgehende", "ausgehend"], ["internal", "Interne", "intern"], ["all", "Alle", null]]
      .map(([k, l, r]) => ({ k, l, n: r ? all.filter((c) => c.richtung === r).length : all.length }))
      .filter((x) => x.n);
    this._sheet(`<h3>Anrufe löschen</h3><p>Welche Anrufe sollen aus der Liste verschwinden?</p>${kinds.map((x) => `<button class="ghost danger" data-k="${x.k}">${x.l} · ${x.n}</button>`).join("")}<button class="ghost" id="c0">Abbrechen</button>`, (dlg, close) => {
      dlg.querySelector("#c0").onclick = close;
      dlg.querySelectorAll("[data-k]").forEach((b) => b.onclick = async () => {
        const x = kinds.find((y) => y.k === b.dataset.k);
        close();
        if (await this._confirm(`${x.l} Anrufe löschen?`, `${x.n} ${x.n === 1 ? "Eintrag wird" : "Einträge werden"} endgültig aus der Anrufliste gelöscht.`, "Löschen")) await this._svc("call_log_delete", { type: x.k, confirm: true });
      });
    });
  }

  _stopAudio() {
    if (this._aud) { try { this._aud.pause(); } catch {} this._aud = null; }
  }

  async _play(id) {
    try {
      const res = await this._hass.callWS({ type: "auth/sign_path", path: `/api/${DOMAIN}/voicemail/${id}`, expires: 300 });
      this._stopAudio();
      const a = document.createElement("audio");
      a.controls = true; a.autoplay = true; a.src = this._hass.hassUrl(res.path); a.dataset.id = id;
      this._aud = a;
      this._sig = ""; this._render();
    } catch (err) { this._toast("Abspielen nicht möglich: " + (err.message || err)); }
  }

  async _change(e) {
    const el = e.target.closest("[data-a]");
    if (!el) return;
    const id = el.dataset.id, a = el.dataset.a;
    if (a === "ringhere") { if (this._phone) this._phone.ringHere = el.checked; return; }
    // Fehlgeschlagen: Meldung zeigen und den wirklichen Stand wieder anzeigen
    const fail = (err) => { this._toast((err && err.message) || String(err)); this._sig = ""; if (el.blur) el.blur(); this._pending = false; this._render(); };
    if (a === "toggle") await this._hass.callService("homeassistant", el.checked ? "turn_on" : "turn_off", { entity_id: id }).catch(fail);
    else if (a === "set") {
      if (el.type === "password" && !el.value) return;
      await this._hass.callService("text", "set_value", { entity_id: id, value: el.value }).catch(fail);
      if (el.type === "password") el.value = "";
    } else if (a === "setnum") await this._hass.callService("number", "set_value", { entity_id: id, value: Number(el.value) }).catch(fail);
    else if (a === "select") await this._hass.callService("select", "select_option", { entity_id: id, option: el.value }).catch(fail);
  }
}

if (!customElements.get("sip-homepbx-card")) customElements.define("sip-homepbx-card", SipHomepbxCard);
window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "sip-homepbx-card"))
  window.customCards.push({ type: "sip-homepbx-card", name: "SIP HomePBX Telefon", description: "Telefon-Karte: Nebenstellen, Anrufe, Anrufbeantworter, Einstellungen", preview: false });
console.info(`%c SIP-HOMEPBX-CARD %c ${VERSION}`, "color:#fff;background:#7e57c2", "");
