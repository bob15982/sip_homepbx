/* SIP HomePBX – Telefon-Karte für das Dashboard. Findet die Entitäten selbst (Plattform sip_homepbx).
   Bedienung wie eine Handy-Telefon-App, Farben und Flächen aus den Variablen der Seite. */
const VERSION = "0.32.0";
const DOMAIN = "sip_homepbx";
const NAV = [
  ["start", "Start", "mdi:home"],
  ["dial", "Wähltasten", "mdi:dialpad"],
  ["cons", "Kontakte", "mdi:account-multiple"],
  ["msgs", "Anrufbeantworter", "mdi:voicemail"],
];
const FILTERS = [["", "Alle"], ["verpasst", "Verpasst"], ["eingehend", "Eingehend"], ["ausgehend", "Ausgehend"], ["intern", "Intern"]];
const DIR = {
  eingehend: ["mdi:phone-incoming", "Eingehend"],
  ausgehend: ["mdi:phone-outgoing", "Ausgehend"],
  intern: ["mdi:phone-in-talk", "Intern"],
  verpasst: ["mdi:phone-missed", "Verpasst"],
};
/* Warum ein Anruf nicht zustande kam */
const REASON = {
  besetzt: "besetzt", keine_antwort: "keine Antwort", abgelehnt: "abgelehnt", nicht_erreichbar: "nicht erreichbar", falsche_nummer: "Nummer nicht vergeben", aufgelegt: "selbst aufgelegt",
  gesperrt: "gesperrt", gesperrt_ausland: "Ausland ist gesperrt", gesperrt_teuer: "teure Nummern sind gesperrt", gesperrt_notruf: "Notruf ist gesperrt",
};
const STATE_WORD = { idle: "frei", in_call: "im Gespräch", offline: "offline", unavailable: "nicht erreichbar", unknown: "nicht erreichbar" };
const KEYS = [["1", ""], ["2", "ABC"], ["3", "DEF"], ["4", "GHI"], ["5", "JKL"], ["6", "MNO"], ["7", "PQRS"], ["8", "TUV"], ["9", "WXYZ"], ["*", ""], ["0", "+"], ["#", ""]];
const PAGE = 15;
const VIA_KEY = "sip_homepbx_via";
const HERE = "here";
const LONG_MS = 500;

/* Die Texte stehen auf Deutsch im Code. Für andere Sprachen kommt die englische Liste dazu. */
let LANG = "de", EN = null;
const t = (text, ...args) => ((LANG !== "de" && EN && EN[text]) || text).replace(/\{(\d)\}/g, (_, i) => args[i] ?? "");
const loc = () => (LANG === "de" ? "de" : LANG);

const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const dayKey = (d) => `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;
const hasNumber = (n) => /\d/.test(String(n || ""));
const dialable = (n) => String(n || "").replace(/[^\d+*#]/g, "");
/* Vergleichsform: nur Ziffern, +49 und 0049 werden zu 0 */
const plain = (n) => { const s = String(n || "").replace(/^\s*\+/, "00").replace(/\D/g, ""); return s.replace(/^0049/, "0"); };
const clock = (s) => { s = Math.max(0, Math.floor(s || 0)); const m = Math.floor(s / 60), h = Math.floor(m / 60); return (h ? `${h}:${String(m % 60).padStart(2, "0")}` : `${m}`) + `:${String(s % 60).padStart(2, "0")}`; };
const fold = (s) => String(s || "").toLowerCase().replace(/ß/g, "ss").normalize("NFD").replace(/[\u0300-\u036f]/g, "");
/* Name als Tastenfolge: Anna -> 2662 */
const T9 = {}; KEYS.forEach(([k, l]) => { if (/\d/.test(k) && k !== "0") for (const c of l.toLowerCase()) T9[c] = k; });
const t9 = (w) => [...fold(w)].map((c) => T9[c] || (/\d/.test(c) ? c : "")).join("");
const ic = (i, s = "") => `<ha-icon icon="${i}"${s ? ` style="${s}"` : ""}></ha-icon>`;
const avatar = (name) => { const m = /[\p{L}]/u.exec(name || ""); return m ? `<span class="av">${esc(m[0].toUpperCase())}</span>` : `<span class="av n">${ic("mdi:account")}</span>`; };

class SipHomepbxCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._view = "start";
    this._filter = "";
    this._lim = PAGE;
    this._q = "";
    this._row = "";
    this._num = "";
    this._sig = "";
    this._ready = false;
    this._aud = null;
    this._outside = (e) => { if (this._menuOpen && !e.composedPath().includes(this.shadowRoot.querySelector("#menuwrap"))) this._menu(false); };
  }

  setConfig(config) {
    this._config = config || {};
    if (!this._ready) this._build();
  }
  connectedCallback() { document.addEventListener("pointerdown", this._outside); if (this._hass) this._phoneInit(); }
  disconnectedCallback() {
    document.removeEventListener("pointerdown", this._outside);
    if (this._phoneOff) { this._phoneOff(); this._phoneOff = null; }
    clearInterval(this._phTick); clearInterval(this._liveTick); this._liveTick = null; clearTimeout(this._lpT);
  }
  getCardSize() { return 12; }
  getGridOptions() { return { columns: 12, min_columns: 6 }; }

  set hass(hass) {
    this._hass = hass;
    const lang = String(hass.language || (hass.locale && hass.locale.language) || "de");
    LANG = /^de\b/i.test(lang) ? "de" : lang;
    if (LANG !== "de" && !EN) import(`/${DOMAIN}/sip-homepbx-en.js?v=${VERSION}`).then((m) => { EN = m.EN; this._sig = ""; this.hass = this._hass; }).catch(() => {});
    if (!this._ready) this._build();
    if (this._phone) this._phone.hass = hass; else this._phoneInit();
    const sig = this._signature();
    if (sig === this._sig) return;
    this._sig = sig;
    this._watchExtCall();
    if (this._extCall) this._drawPhone();
    if (this._busy()) { this._pending = true; this._renderLive(); return; }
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
      list.push({ num: String(s.attributes.nummer || this._deviceExt(id) || "?"), label: s.attributes.bezeichnung || "", state: s.state, call: s.attributes.gespraech || null, dnd: same("dnd"), qr: same("phone_setup") });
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
    return ids.map((id) => { const s = this._hass.states[id]; return s ? id + "=" + s.state + "|" + s.last_updated : id; }).join(";") + "#" + (this._isDark() ? 1 : 0) + LANG + (EN ? 1 : 0);
  }

  /* Nur echte Texteingaben halten das Neuzeichnen auf, keine Schalter. Die Rufnummer merkt sich die Karte selbst. */
  _busy() {
    if (this._drag) return true;
    const a = this.shadowRoot.activeElement;
    if (!a || !a.closest || !a.closest("#main") || a.id === "pnum") return false;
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
:host{--acc:var(--sip-accent,#5468d4);--g:var(--glass,rgba(255,255,255,.065));--ln:var(--line,rgba(255,255,255,.1));--tx:var(--fg,var(--primary-text-color));--mt:var(--mut,var(--secondary-text-color));--sd:var(--sh,0 0 0 transparent);
 --soft:color-mix(in srgb,var(--tx) 5%,transparent);--call:#1f8a4c;--end:#d9382a;--ok:#1f8a4c;--bad:#d9382a;--warn:#c25f0a;
 display:block;max-width:720px;margin:0 auto;color:var(--tx);font-family:var(--ff,"Inter","Segoe UI",Roboto,system-ui,sans-serif);font-variant-numeric:tabular-nums;container-type:inline-size}
:host([dark]){--ok:#55cf78;--bad:#ff5a3d;--warn:#ffa24d}
*{box-sizing:border-box}[hidden]{display:none!important}
ha-icon{--mdc-icon-size:22px;display:inline-flex;flex:none}
button{font:inherit;color:inherit;border:0;background:none;padding:0;cursor:pointer;-webkit-tap-highlight-color:transparent;touch-action:manipulation;text-align:left}
button:disabled,.dis{opacity:.42;pointer-events:none}
:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.s{background:var(--g);box-shadow:inset 0 0 0 1px var(--ln),var(--sd)}
button{transition:transform .18s,background .2s}button:active{transform:scale(.97)}
.top{display:flex;gap:10px;margin-bottom:10px;align-items:center}
.srch{flex:1;min-width:0;display:flex;align-items:center;gap:10px;height:50px;border-radius:18px;padding:0 6px 0 14px;color:var(--mt)}
.srch input{flex:1;min-width:0;height:48px;border:0;background:none;outline:0;color:var(--tx);font:inherit;font-size:16px;padding:0}.srch input::placeholder{color:var(--mt);opacity:1}
.srch input::-webkit-search-cancel-button{display:none}.srch:focus-within{box-shadow:inset 0 0 0 2px var(--acc)}
#sx{width:42px;height:42px;display:grid;place-items:center;border-radius:50%}#sx[hidden]{display:none}
.ib{width:50px;height:50px;border-radius:18px;display:grid;place-items:center;flex:none}
#menuwrap{position:relative;flex:none}
.menu{position:absolute;right:0;top:56px;z-index:6;width:250px;border-radius:20px;padding:6px;background:var(--bg,var(--card-background-color));box-shadow:inset 0 0 0 1px var(--ln),0 14px 40px rgba(0,0,0,.4);transform-origin:100% 0;animation:pop .16s ease-out}.menu[hidden]{display:none}
.menu button{display:flex;align-items:center;gap:13px;width:100%;min-height:48px;padding:0 13px;border-radius:14px;font-size:14.5px;font-weight:600}.menu ha-icon{color:var(--mt)}.menu button:hover{background:var(--soft)}
@keyframes pop{from{opacity:0;transform:scale(.94)}}@keyframes in{from{opacity:0;transform:translateY(6px)}}
.title{font-size:21px;font-weight:700;letter-spacing:-.02em}
.nav{display:flex;gap:4px;padding:5px;border-radius:20px;margin-bottom:12px}
.nav button{flex:1 1 auto;min-height:52px;padding:5px 4px;border-radius:16px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;font-size:clamp(10px,2.85cqw,13px);font-weight:600;letter-spacing:-.015em;color:var(--mt);position:relative;white-space:nowrap}
.nav button.on{background:var(--acc);color:#fff;box-shadow:0 4px 14px color-mix(in srgb,var(--acc) 45%,transparent)}
.nav i{position:absolute;top:3px;left:calc(50% + 7px);min-width:16px;height:16px;padding:0 4px;border-radius:9px;background:#ffb52e;color:#241a00;font-size:10px;font-weight:700;line-height:16px;font-style:normal;text-align:center}
#main.in{animation:in .22s ease-out}
.stat{display:flex;align-items:center;gap:9px;width:100%;font-size:13px;color:var(--mt);min-height:48px;margin:-6px 0 0;padding:0 4px}
.dot{width:9px;height:9px;border-radius:50%;background:color-mix(in srgb,var(--mt) 55%,transparent);flex:none}.dot.ok{background:var(--ok);box-shadow:0 0 8px color-mix(in srgb,var(--ok) 55%,transparent)}.dot.bad{background:var(--bad)}.dot.call{background:var(--warn)}
.box1{padding:12px 14px;border-radius:18px;font-size:14px;line-height:1.45;margin-bottom:10px;background:color-mix(in srgb,var(--c,var(--bad)) 14%,var(--g));box-shadow:inset 0 0 0 1px color-mix(in srgb,var(--c,var(--bad)) 45%,transparent)}
.box1 small{display:block;color:var(--mt);font-size:12.5px}
.live{display:flex;align-items:center;gap:12px;border-radius:18px;padding:8px 8px 8px 12px;margin-bottom:10px;background:color-mix(in srgb,var(--acc) 18%,var(--g));box-shadow:inset 0 0 0 1px color-mix(in srgb,var(--acc) 48%,transparent)}
.live .t{flex:1;min-height:48px;display:flex;flex-direction:column;justify-content:center}
.chips{display:flex;gap:7px;overflow-x:auto;scrollbar-width:none;margin:0 -14px 0 0;padding:4px 14px 6px 0}.chips::-webkit-scrollbar{display:none}
.chip{padding:0 14px;height:40px;border-radius:99px;font-size:13.5px;font-weight:600;white-space:nowrap;flex:none;position:relative}.chip:after{content:"";position:absolute;inset:-4px 0}.chip.on{background:var(--acc);color:#fff;box-shadow:none}
h3{margin:18px 4px 10px;font-size:18px;font-weight:700;letter-spacing:-.015em;display:flex;align-items:center;gap:9px;scroll-margin-top:16px}h3 ha-icon{color:var(--mt);--mdc-icon-size:20px}h3.f{margin-top:8px}
.lst{display:grid;gap:8px}
.row{border-radius:18px;overflow:hidden}
.rh{display:flex;align-items:center}
.rm{flex:1;min-width:0;display:grid;grid-template-columns:42px minmax(0,1fr);gap:12px;align-items:center;min-height:62px;padding:8px 4px 8px 12px;border-radius:18px}
.av{width:42px;height:42px;border-radius:50%;display:grid;place-items:center;font-weight:650;font-size:17px;flex:none;background:color-mix(in srgb,var(--acc) 30%,transparent);color:color-mix(in srgb,var(--acc) 35%,var(--tx))}.av.n{background:color-mix(in srgb,var(--mt) 24%,transparent);color:var(--mt)}
.t{min-width:0;display:block}.t b{display:block;font-size:15px;font-weight:650;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.t small{display:block;font-size:12.5px;color:var(--mt);margin-top:2px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.t small ha-icon{--mdc-icon-size:15px;vertical-align:-3px;margin-right:4px}
.mis b,.mis small ha-icon{color:var(--bad)}
.cb{width:48px;height:48px;border-radius:50%;display:grid;place-items:center;flex:none;color:var(--ok);margin-right:7px}
.more{padding:2px 12px 12px;display:grid;gap:9px;animation:in .18s ease-out}.more p{margin:0;font-size:12.5px;color:var(--mt);line-height:1.55}.more p ha-icon{--mdc-icon-size:14px;vertical-align:-2px;margin-right:4px}
.ac{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:7px}
.ac button{min-height:58px;border-radius:14px;font-size:clamp(10.8px,3cqw,13px);font-weight:600;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;box-shadow:inset 0 0 0 1px var(--ln);background:var(--soft)}
.go{background:var(--call)!important;color:#fff!important;box-shadow:none!important}.del,.menu .del ha-icon{color:var(--bad)}
.numrow{display:grid;grid-template-columns:48px minmax(0,1fr) 48px;align-items:center;height:56px}
#pnum{width:100%;border:0;background:none;outline:0;color:var(--tx);font:inherit;font-size:clamp(20px,7cqw,31px);font-weight:600;letter-spacing:-.01em;text-align:center;padding:0;height:52px}#pnum::placeholder{color:var(--mt);opacity:.7;font-size:17px;font-weight:500}
#pdel{width:48px;height:48px;display:grid;place-items:center;border-radius:50%;color:var(--mt)}
.sug{height:58px;margin-bottom:9px}.sug .rm{min-height:56px;padding:4px 4px 4px 10px;grid-template-columns:38px minmax(0,1fr)}.sug .av{width:36px;height:36px;font-size:15px}
.keys{display:grid;grid-template-columns:repeat(3,1fr);gap:9px 12px;max-width:330px;margin:0 auto;width:100%;user-select:none;-webkit-user-select:none}
.keys button{height:62px;border-radius:32px;display:flex;flex-direction:column;align-items:center;justify-content:center;line-height:1;-webkit-touch-callout:none}.keys b{font-size:26px;font-weight:600}.keys small{font-size:10px;letter-spacing:.14em;color:var(--mt);margin-top:4px;height:10px}
.keys button:active{background:color-mix(in srgb,var(--acc) 40%,var(--g))}
.via{margin:12px 0 10px}.via>small{display:flex;justify-content:space-between;gap:8px;font-size:12.5px;color:var(--mt);margin:0 4px 6px;font-weight:600}.via>small span{font-weight:500}
.via div{display:grid;grid-template-columns:repeat(auto-fit,minmax(66px,1fr));gap:7px}
.via button{min-height:52px;border-radius:16px;font-size:13px;font-weight:650;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;min-width:0;padding:0 4px}.via button small{font-size:11px;font-weight:500;color:var(--mt);max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.via .on{background:var(--acc);color:#fff;box-shadow:none}.via .on small{color:#ffffffd0}
.big{width:100%;height:56px;border-radius:28px;display:flex;align-items:center;justify-content:center;gap:10px;font-weight:650;font-size:16px}
.pri{background:var(--acc);color:#fff;border-radius:16px;min-height:48px;padding:0 18px;font-weight:650;display:inline-flex;align-items:center;justify-content:center;gap:9px;font-size:14.5px}
.gb,button.ghost{min-height:48px;padding:0 15px;border-radius:16px;font-weight:650;font-size:14px;display:inline-flex;align-items:center;justify-content:center;gap:8px;box-shadow:inset 0 0 0 1px var(--ln);background:var(--soft)}.gb ha-icon{--mdc-icon-size:19px}
.dl,button.danger{box-shadow:inset 0 0 0 1px color-mix(in srgb,var(--bad) 45%,transparent);color:var(--bad)}
button.solid-danger{background:var(--end);color:#fff;border-radius:16px;min-height:48px;padding:0 18px;font-weight:650}
.let{margin:12px 6px 6px;font-size:13px;font-weight:700;color:var(--mt)}
.vm{border-radius:20px;padding:12px;display:grid;gap:10px}.vh{display:grid;grid-template-columns:42px minmax(0,1fr);gap:12px;align-items:center}
.pl{display:grid;grid-template-columns:48px minmax(0,1fr) auto;gap:12px;align-items:center;font-size:12.5px;color:var(--mt)}.pb{width:48px;height:48px;border-radius:50%;background:var(--acc);color:#fff;display:grid;place-items:center}
input[type=range]{-webkit-appearance:none;appearance:none;width:100%;height:40px;background:none;margin:0;padding:0;cursor:pointer;min-width:0}
input[type=range]::-webkit-slider-runnable-track{height:6px;border-radius:3px;background:linear-gradient(var(--acc),var(--acc)) 0/var(--p,0%) 100% no-repeat,color-mix(in srgb,var(--mt) 30%,transparent)}
input[type=range]::-moz-range-track{height:6px;border-radius:3px;background:color-mix(in srgb,var(--mt) 30%,transparent)}input[type=range]::-moz-range-progress{height:6px;border-radius:3px;background:var(--acc)}
input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;width:16px;height:16px;border-radius:50%;background:#fff;margin-top:-5px;box-shadow:0 1px 4px #0007}input[type=range]::-moz-range-thumb{width:16px;height:16px;border:0;border-radius:50%;background:#fff;box-shadow:0 1px 4px #0007}
input[type=range]:disabled{opacity:.6}input[type=range]:disabled::-webkit-slider-thumb{visibility:hidden}
.two{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:8px}
.set{border-radius:18px;padding:9px 14px;display:flex;align-items:center;gap:12px;min-height:60px}.set .t{flex:1}.set .t b,.set .t small{white-space:normal}
.sw{position:relative;width:46px;height:28px;flex:none;display:inline-block}.sw input{opacity:0;position:absolute;left:-8px;top:-10px;width:62px;height:48px;margin:0;cursor:pointer;z-index:1}
.sw i{position:absolute;inset:0;border-radius:14px;background:color-mix(in srgb,var(--mt) 35%,transparent);transition:.2s}.sw i:after{content:"";position:absolute;left:3px;top:3px;width:22px;height:22px;border-radius:50%;background:#fff;transition:.2s;box-shadow:0 1px 3px rgba(0,0,0,.3)}
.sw input:checked+i{background:var(--acc)}.sw input:checked+i:after{transform:translateX(18px)}.sw input:focus-visible+i{outline:2px solid var(--acc);outline-offset:2px}
input.f,select.f,textarea.f{font:inherit;font-size:16px;background:color-mix(in srgb,var(--tx) 7%,transparent);color:var(--tx);border:0;box-shadow:inset 0 0 0 1px var(--ln);border-radius:14px;padding:10px 12px;min-height:48px;min-width:0}
select option{color:#222}textarea{resize:vertical}.w{width:100%}
.ext{border-radius:20px;padding:10px 14px;display:grid;gap:6px}.exh{display:flex;align-items:center;gap:11px;min-height:48px}.exh .t{flex:1}.exb{display:flex;align-items:center;gap:10px;min-height:44px;font-size:13.5px;color:var(--mt)}.exb span:first-child{flex:1}
.btns{display:flex;flex-wrap:wrap;gap:8px}
.note,.empty{font-size:13px;color:var(--mt);margin:8px 6px 0;line-height:1.45}
.none{border-radius:20px;padding:30px 20px;text-align:center;color:var(--mt);font-size:14px;line-height:1.5}.none ha-icon{--mdc-icon-size:34px;margin-bottom:8px}.none b{display:block;color:var(--tx);font-size:16px;margin-bottom:3px}
.qr{text-align:center;padding:14px;border-radius:20px;margin-bottom:8px}.qr img{width:240px;max-width:90%;background:#fff;padding:8px;border-radius:12px;margin:8px 0}
dialog{color:inherit;border:0;padding:0;margin:0;position:fixed;inset:0;width:100%;height:100%;max-width:none;max-height:none;display:none;z-index:99}dialog::backdrop{background:none}
#dlg{background:rgba(0,0,0,.55);align-items:flex-end;justify-content:center}#dlg.on{display:flex}
.box{background:var(--bg,var(--card-background-color));color:var(--tx);border-radius:30px 30px 0 0;padding:20px 18px calc(22px + env(safe-area-inset-bottom));width:min(100vw,520px);max-height:90vh;overflow:auto;display:flex;flex-direction:column;gap:12px;box-shadow:inset 0 0 0 1px var(--ln);animation:in .22s ease-out}
.box h3{margin:0;font-size:20px}.box label{font-size:12.5px;color:var(--mt);display:block;margin-bottom:4px}.box p{margin:0;color:var(--mt);font-size:14px;line-height:1.45}
.box input,.box select,.box textarea{font:inherit;font-size:16px;background:color-mix(in srgb,var(--tx) 7%,transparent);color:var(--tx);border:0;box-shadow:inset 0 0 0 1px var(--ln);border-radius:14px;padding:10px 12px;min-height:48px}
.err{color:var(--bad);font-size:13.5px}.err:empty{display:none}
.pick{display:flex;flex-wrap:wrap;gap:6px}.pick button{min-height:44px;font-size:13px;border-radius:99px}
#ph{background:var(--sky,linear-gradient(transparent,transparent)),var(--bg,var(--card-background-color));flex-direction:column;align-items:center;text-align:center;overflow:auto;padding:calc(56px + env(safe-area-inset-top)) 24px calc(40px + env(safe-area-inset-bottom))}#ph.on{display:flex}
#ph .av{width:132px;height:132px;font-size:52px;margin-bottom:22px;box-shadow:0 0 44px color-mix(in srgb,var(--acc) 40%,transparent)}#ph .av ha-icon{--mdc-icon-size:64px}
#ph h2{margin:0;font-size:29px;font-weight:700;letter-spacing:-.03em;overflow-wrap:anywhere;max-width:100%}#ph p{margin:6px 0 0;color:var(--mt);font-size:16px}#ph #pst{margin-top:22px;font-size:17px;font-weight:650;color:var(--tx);max-width:340px}
.hint{margin-top:20px;border-radius:20px;padding:14px 16px;font-size:14px;line-height:1.5;max-width:340px;display:flex;gap:12px;text-align:left;align-items:center}.hint ha-icon{color:var(--mt);--mdc-icon-size:26px}
#ph .sp{flex:1;min-height:20px}#ph .keys{margin:16px auto 0;max-width:290px}#ph .keys button{height:54px}
.cbs{display:flex;gap:44px;margin-bottom:30px;justify-content:center}.rb{display:grid;gap:9px;justify-items:center;font-size:13px;font-weight:600;color:var(--mt)}.rb span{width:68px;height:68px;border-radius:50%;display:grid;place-items:center;color:var(--tx)}.rb ha-icon{--mdc-icon-size:28px}.rb.on span{background:var(--acc);color:#fff}
.end{display:grid;gap:9px;justify-items:center;font-size:13.5px;font-weight:600}.end span{width:84px;height:84px;border-radius:50%;background:var(--end);color:#fff;display:grid;place-items:center;box-shadow:0 8px 26px color-mix(in srgb,var(--end) 40%,transparent)}.end ha-icon{--mdc-icon-size:38px}.end.yes span{background:var(--call);box-shadow:0 8px 26px color-mix(in srgb,var(--call) 40%,transparent)}
#pmin{position:absolute;left:14px;top:calc(12px + env(safe-area-inset-top))}
@media(max-height:840px){.keys{gap:7px 12px}.keys button{height:48px}.keys b{font-size:23px}.keys small{margin-top:2px}.numrow{height:48px}.sug{margin-bottom:7px}.via{margin:7px 0}.nav{margin-bottom:9px}.big{height:52px}#ph{padding-top:calc(40px + env(safe-area-inset-top))}#ph .av{width:104px;height:104px;font-size:42px;margin-bottom:16px}}
@media(max-height:680px){#ph.k .av{display:none}}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style>
<div id="head"><div class="top"><label class="srch s">${ic("mdi:magnify")}<input id="q" type="search" placeholder="${t("Kontakte durchsuchen")}" aria-label="${t("Kontakte und Anrufe durchsuchen")}" autocomplete="off" enterkeyhint="search"><button id="sx" data-a="clearq" aria-label="${t("Suche leeren")}" hidden>${ic("mdi:close")}</button></label>
<div id="menuwrap"><button class="ib s" id="mb" data-a="menu" aria-label="${t("Weitere Funktionen")}" aria-haspopup="menu" aria-expanded="false">${ic("mdi:dots-vertical")}</button><div class="menu" id="menu" role="menu" hidden></div></div></div>
<div class="nav s" id="nav" role="tablist"></div></div>
<div class="top" id="back" hidden><button class="ib s" data-a="view" data-v="start" aria-label="${t("Zurück")}">${ic("mdi:arrow-left")}</button><span class="title">${t("Einstellungen")}</span></div>
<div id="live"></div><div id="main"></div><dialog id="dlg"></dialog><dialog id="ph"></dialog>`;
    const r = this.shadowRoot;
    r.addEventListener("click", (e) => this._click(e));
    r.addEventListener("change", (e) => this._change(e));
    r.addEventListener("input", (e) => this._input(e));
    r.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && this._menuOpen) { this._menu(false); r.querySelector("#mb").focus(); }
      if (e.key === "Enter" && e.target.id === "pnum") this._startCall(this._num);
    });
    r.addEventListener("focusout", () => setTimeout(() => this._flush(), 150));
    this._longPress(r);
  }
  _flush() { if (this._pending && !this._busy()) { this._pending = false; this._render(); } }

  /* Langes Drücken: 0 wird zu +, Löschen leert die Nummer */
  _longPress(r) {
    const stop = () => clearTimeout(this._lpT);
    r.addEventListener("pointerdown", (e) => {
      const b = e.target.closest("[data-long]"); stop(); this._lpDone = false;
      if (e.target.type === "range") this._drag = true;
      if (!b) return;
      this._lpT = setTimeout(() => {
        this._lpDone = true;
        if (b.dataset.long === "plus") this._type("+"); else { this._num = ""; this._numChanged(); }
      }, LONG_MS);
    });
    for (const n of ["pointerup", "pointercancel"]) r.addEventListener(n, () => { stop(); if (this._drag) { this._drag = false; setTimeout(() => this._flush(), 50); } });
    r.addEventListener("pointerout", (e) => { if (e.target.closest("[data-long]") && !(e.relatedTarget && e.relatedTarget.closest && e.relatedTarget.closest("[data-long]"))) stop(); });
    r.addEventListener("contextmenu", (e) => { if (e.target.closest("[data-long],.keys")) e.preventDefault(); });
  }

  _render(fresh) {
    if (!this._hass) return;
    if (!this._ent) this._sig = this._signature();
    const $ = (s) => this.shadowRoot.querySelector(s);
    this.toggleAttribute("dark", this._isDark());
    this._down_ = this._down();
    const set = this._view === "set", msgs = this._msgList().length;
    const q = $("#q"); q.placeholder = t("Kontakte durchsuchen"); q.setAttribute("aria-label", t("Kontakte und Anrufe durchsuchen"));
    $("#sx").setAttribute("aria-label", t("Suche leeren")); $("#mb").setAttribute("aria-label", t("Weitere Funktionen"));
    $("#back button").setAttribute("aria-label", t("Zurück")); $("#back .title").textContent = t("Einstellungen");
    $("#head").hidden = set; $("#back").hidden = !set;
    $("#nav").innerHTML = NAV.map(([k, n, i]) => `<button role="tab" aria-selected="${k === this._view && !this._q}" class="${k === this._view && !this._q ? "on" : ""}" data-a="view" data-v="${k}">${ic(i)}${t(n)}${k === "msgs" && msgs ? `<i aria-label="${t("{0} Nachrichten", msgs)}">${msgs}</i>` : ""}</button>`).join("");
    this._renderLive();
    const main = $("#main"), act = this.shadowRoot.activeElement, foc = act && act.id === "pnum" ? [act.selectionStart, act.selectionEnd] : null;
    main.innerHTML = this._q && !set ? this._results() : { start: () => this._start(), dial: () => this._dial(), cons: () => this._cons(), msgs: () => this._msgs(), set: () => this._settings() }[this._view]();
    if (this._view === "dial" && !this._q) { this._suggest(); if (foc) { const n = $("#pnum"); n.focus(); try { n.setSelectionRange(...foc); } catch {} } }
    if (fresh) {
      main.classList.remove("in"); void main.offsetWidth; main.classList.add("in");
      if (this.getBoundingClientRect().top < 0) this.scrollIntoView({ block: "start" });
    }
  }
  _go(view, then) {
    this._view = view; this._row = ""; this._q = ""; this._pending = false; this._menu(false);
    const q = this.shadowRoot.querySelector("#q"); q.value = ""; this.shadowRoot.querySelector("#sx").hidden = true;
    this._render(true);
    if (then) { const h = this.shadowRoot.querySelector(then); if (h) h.scrollIntoView({ block: "start" }); }
  }
  _menu(open) {
    if (!!this._menuOpen === open) return;
    this._menuOpen = open;
    const m = this.shadowRoot.querySelector("#menu"); m.hidden = !open;
    this.shadowRoot.querySelector("#mb").setAttribute("aria-expanded", String(open));
    if (open) m.innerHTML = [["set", "mdi:cog-outline", "Einstellungen"], ["ext", "mdi:phone-classic", "Nebenstellen"], ["bl", "mdi:phone-cancel", "Sperrliste"], ["announce", "mdi:bullhorn-outline", "Ansage sprechen", this._down_], ["clearlog", "mdi:delete-outline", "Anrufliste löschen", !this._attr("call_log", "anrufe").length, "del"]]
      .map(([a, i, x, off, c]) => `<button role="menuitem" class="${c || ""}" data-a="m-${a}" ${off ? "disabled" : ""}>${ic(i)}${t(x)}</button>`).join("");
  }

  /* ---------- Bausteine ---------- */
  _missed() { return this._attr("call_log", "anrufe").filter((c) => c.richtung === "verpasst"); }
  _msgList() { return this._attr("voicemail_messages", "nachrichten"); }
  _book() { return this._attr("phonebook", "eintraege"); }
  _extName(num) { const e = this._extensions().find((x) => x.num === String(num)); return e ? e.label || t("Nebenstelle {0}", e.num) : ""; }
  _nameFor(number) {
    const k = plain(number); if (!k) return "";
    const hit = this._book().find((x) => plain(x.nummer) === k);
    return hit ? hit.name : this._extName(number);
  }
  _isBlocked(number) { const k = plain(number); return !!k && this._attr("blocklist", "nummern").some((b) => plain(b.nummer) === k); }
  _sw(id, label, sub) {
    const s = this._st(id);
    if (!s) return "";
    const dis = s.state === "unavailable";
    return `<label class="set s ${dis ? "dis" : ""}"><span class="t"><b>${esc(label)}</b>${sub ? `<small>${esc(sub)}</small>` : ""}</span><span class="sw"><input type="checkbox" role="switch" data-a="toggle" data-id="${id}" ${s.state === "on" ? "checked" : ""} ${dis ? "disabled" : ""}><i></i></span></label>`;
  }
  _val(key) { const s = this._st(this._one(key)); return !s || s.state === "unknown" || s.state === "unavailable" ? "" : s.state; }
  _tel(key, label) {
    const id = this._one(key); if (!this._st(id)) return "";
    return `<label class="set s"><span class="t"><b>${esc(label)}</b></span><input class="f" data-a="set" data-id="${id}" type="tel" value="${esc(this._val(key))}" placeholder="${t("Nummer")}" style="width:52%"></label>`;
  }
  _secs(key, label) {
    const id = this._one(key); const s = this._st(id); if (!s) return "";
    return `<label class="set s"><span class="t"><b>${esc(label)}</b></span><input class="f" data-a="setnum" data-id="${id}" type="number" inputmode="numeric" min="${s.attributes.min ?? 0}" max="${s.attributes.max ?? 999}" value="${esc(this._val(key))}" style="width:84px;text-align:right"><span>s</span></label>`;
  }
  /* Nachrichten nach einigen Tagen von selbst löschen, 0 = nie */
  _keepRow() {
    const id = this._one("voicemail_keep"), s = this._st(id); if (!s) return "";
    return `<label class="set s"><span class="t"><b>${t("Nachrichten löschen nach")}</b><small>${t("0 = nie von selbst löschen")}</small></span><input class="f" data-a="keep" data-id="${id}" type="number" inputmode="numeric" min="0" max="${s.attributes.max ?? 365}" value="${esc(this._val("voicemail_keep"))}" style="width:84px;text-align:right"><span>${t("Tage")}</span></label>`;
  }
  _editRow(key, label, value, title = label) {
    if (!this._st(this._one(key))) return "";
    return `<div class="set s"><div class="t"><b>${esc(label)}</b></div><button class="gb" data-a="edit" data-v="${key}" data-n="${esc(title)}">${esc(value)}</button></div>`;
  }
  /* Warnung, solange Notruf 110/112 über die Anlage gesperrt ist */
  _sosWarn(short) {
    const s = this._st(this._one("allow_emergency"));
    if (!s || s.state !== "off") return "";
    return short
      ? `<div class="box1"><b>${t("Notruf gesperrt.")}</b> ${t("Anrufe auf 110 und 112 aus den Nebenstellen kommen nicht durch. Im Notfall das Mobiltelefon benutzen oder in den Einstellungen unter „Anrufe und Kosten“ freigeben.")}</div>`
      : `<div class="box1" style="margin:0"><b>${t("Achtung:")}</b> ${t("Solange der Notruf-Schalter aus ist, bekommen 110 und 112 aus allen Nebenstellen ein Besetztzeichen.")}</div>`;
  }
  _status() {
    const exts = this._extensions(), reach = exts.filter((e) => e.state === "idle" || e.state === "in_call").length, trunk = this._st(this._one("trunk_connected"));
    const sub = t("{0} von {1} Nebenstellen erreichbar", reach, exts.length);
    if (this._down_) return `<div class="box1"><b>${t("Anlage nicht erreichbar")}</b><small>${t("Die Telefonanlage antwortet nicht. Telefonieren ist gerade nicht möglich.")}</small></div>`;
    if (trunk && trunk.state !== "on") return `<div class="box1" style="--c:var(--warn)"><b>${t("Anschluss gestört")}</b><small>${t("{0} ist nicht verbunden.", esc((trunk.attributes.friendly_name || t("Anschluss")).replace(/\s*(Verbunden|Connected)$/i, "")))} ${sub}.</small></div>`;
    const busy = exts.some((e) => e.state === "in_call") || Number(this._val("active_calls")) > 0;
    return `<button class="stat" data-a="m-ext" aria-label="${t("Nebenstellen öffnen")}"><span class="dot ${busy ? "call" : "ok"}"></span>${busy ? t("Gespräch läuft") : t("Alles bereit")} · ${sub}</button>`;
  }
  /* Laufende Gespräche an den Telefonen im Haus */
  _renderLive() {
    const box = this.shadowRoot.querySelector("#live"), list = this._extensions().filter((e) => e.call || e.state === "in_call");
    box.innerHTML = this._view === "set" ? "" : list.map((e) => {
      const who = e.call ? this._partner(e.call) : "";
      return `<div class="live"><span class="dot call"></span><button class="t" ${e.call ? `data-a="showcall" data-v="${esc(e.num)}"` : "disabled style=\"opacity:1\""}><b>${esc(who || t("Gespräch"))}</b><small>${esc(this._extTitle(e.num))} · <span data-live="${esc(e.num)}">${esc(this._liveWord(e))}</span></small></button><button class="cb" style="color:var(--bad);margin:0" data-a="hangup" data-v="${esc(e.num)}" aria-label="${t("Auflegen")}">${ic("mdi:phone-hangup")}</button></div>`;
    }).join("");
    const run = list.some((e) => e.call && e.call.phase === "verbunden");
    if (run && !this._liveTick) this._liveTick = setInterval(() => {
      const ex = this._extensions(); this.shadowRoot.querySelectorAll("[data-live]").forEach((n) => { const e = ex.find((x) => x.num === n.dataset.live); if (e) n.textContent = this._liveWord(e); });
    }, 1000);
    if (!run && this._liveTick) { clearInterval(this._liveTick); this._liveTick = null; }
  }
  _extTitle(num) { const e = this._extensions().find((x) => x.num === String(num)); return e && e.label ? `${e.label} (${e.num})` : t("Nebenstelle {0}", num); }
  _partner(call) { return call.name || this._extName(call.nummer) || call.nummer || t("Unbekannt"); }
  _since(call) { return clock((Date.now() - new Date(call.seit).getTime()) / 1000); }
  _liveWord(e) {
    const c = e.call; if (!c) return t("im Gespräch");
    return c.phase === "verbunden" ? this._since(c) : c.phase === "waehlt" ? t("wählt") : c.richtung === "ausgehend" ? t("klingelt, bitte abnehmen") : t("klingelt");
  }

  /* ---------- Start: Anrufliste ---------- */
  _fmtTime(ts) { const d = new Date(ts); return isNaN(d) ? "" : d.toLocaleTimeString(loc(), { hour: "2-digit", minute: "2-digit" }); }
  _day(d) {
    const now = new Date(), y = new Date(); y.setDate(now.getDate() - 1);
    return dayKey(d) === dayKey(now) ? "Heute" : dayKey(d) === dayKey(y) ? "Gestern" : "Älter";
  }
  _when(ts, long) {
    const d = new Date(ts); if (isNaN(d)) return "";
    const day = this._day(d);
    return (day === "Älter" ? d.toLocaleDateString(loc(), { weekday: "short", day: "2-digit", month: "2-digit" }) + ", " : long ? t(day) + ", " : "") + this._fmtTime(ts);
  }
  _ns(x) { return !x ? "" : this._phone && this._phone.ext === String(x) ? t("Browser") : x === "Fernwahl" ? t("Fernwahl") : /^\d+$/.test(x) ? t("Nebenstelle {0}", x) : String(x); }
  /* Anrufe nach Tagen, dieselbe Nummer hintereinander zusammengefasst */
  _groups(filter) {
    const all = this._attr("call_log", "anrufe").filter((c) => !filter || c.richtung === filter).slice().sort((a, b) => new Date(b.zeit) - new Date(a.zeit));
    const groups = [];
    for (const c of all) {
      const day = this._day(new Date(c.zeit));
      let g = groups[groups.length - 1];
      if (!g || g.day !== day) groups.push(g = { day, items: [] });
      const last = g.items[g.items.length - 1];
      if (last && (plain(last.nummer) || last.nummer || "") === (plain(c.nummer) || c.nummer || "")) last.all.push(c); else g.items.push({ ...c, all: [c] });
    }
    return groups;
  }
  _callRow(c, long) {
    const known = hasNumber(c.nummer), name = c.name || (known ? this._nameFor(c.nummer) : ""), title = name || (known ? c.nummer : t("Unbekannt"));
    const [icon, word] = DIR[c.richtung] || ["mdi:phone", ""], key = "c" + c.zeit + (c.nummer || ""), open = this._row === key;
    this._rows[key] = { ...c, name, known };
    return `<div class="row s ${c.richtung === "verpasst" ? "mis" : ""}"><div class="rh"><button class="rm" data-a="row" data-v="${esc(key)}" aria-expanded="${open}">${avatar(name)}<span class="t"><b>${esc(title)}${c.all.length > 1 ? ` (${c.all.length})` : ""}</b><small><ha-icon icon="${icon}" title="${t(word)}"></ha-icon>${esc([this._when(c.zeit, long), this._ns(c.nebenstelle)].filter(Boolean).join(" · "))}</small></span></button>${known ? this._callBtn(c.nummer, title) : ""}</div>${open ? this._callMore(key) : ""}</div>`;
  }
  _callBtn(number, title, off) { return `<button class="cb" data-a="call" data-v="${esc(number)}" aria-label="${t("{0} anrufen", esc(title))}" ${off || this._down_ ? "disabled" : ""}>${ic("mdi:phone")}</button>`; }
  _callMore(key) {
    const c = this._rows[key], ext = c.richtung === "intern", inBook = c.known && this._book().some((k) => plain(k.nummer) === plain(c.nummer)), blocked = c.known && this._isBlocked(c.nummer);
    const dur = (x) => (x.dauer ? `${clock(x.dauer)} min` : x.richtung === "verpasst" ? t("verpasst") : t(REASON[x.grund] || t("nicht verbunden")));
    const lines = c.all.length > 1
      ? c.all.slice(0, 6).map((x) => `${ic((DIR[x.richtung] || ["mdi:phone"])[0])}${esc(this._when(x.zeit, true))} · ${dur(x)}`).join("<br>") + (c.all.length > 6 ? `<br>${t("und {0} weitere", c.all.length - 6)}` : "")
      : `${esc(t((DIR[c.richtung] || ["", ""])[1]))} · ${c.dauer ? t("Dauer: {0}", dur(c)) : dur(c)}`;
    const b = (a, i, x, cls = "", off = "") => `<button class="${cls}" data-a="${a}" data-v="${esc(key)}" ${off}>${ic(i)}${t(x)}</button>`;
    return `<div class="more"><p>${c.known ? esc(ext ? t("Nebenstelle {0}", c.nummer) : c.nummer) + "<br>" : t("Ohne Rufnummer, daher kein Rückruf möglich.") + "<br>"}${lines}</p><div class="ac">${c.known ? b("r-call", "mdi:phone", "Anrufen", "go", this._down_ ? "disabled" : "") + (ext ? "" : b("r-save", inBook ? "mdi:account-edit" : "mdi:account-plus", "Kontakt") + b(blocked ? "r-free" : "r-block", blocked ? "mdi:phone-check" : "mdi:phone-cancel", blocked ? "Freigeben" : "Sperren")) : ""}${b("r-del", "mdi:delete-outline", "Löschen", "del")}</div></div>`;
  }
  _start() {
    const missed = this._missed().length, groups = this._groups(this._filter);
    this._rows = {};
    let h = this._sosWarn(true) + this._status() + `<div class="chips" role="group" aria-label="${t("Anrufe filtern")}">${FILTERS.map(([k, n]) => `<button class="chip ${k === this._filter ? "on" : "s"}" aria-pressed="${k === this._filter}" data-a="filter" data-v="${k}">${t(n)}${k === "verpasst" && missed ? ` ${missed}` : ""}</button>`).join("")}</div>`;
    let left = this._lim, more = false, i = 0;
    const icon = { Heute: "mdi:calendar-today", Gestern: "mdi:calendar-arrow-left", "Älter": "mdi:calendar-clock" };
    for (const g of groups) {
      if (left <= 0) { more = true; break; }
      if (g.items.length > left) more = true;
      h += `<h3 class="${i++ ? "" : "f"}">${ic(icon[g.day])}${t(g.day)}</h3><div class="lst">${g.items.slice(0, left).map((c) => this._callRow(c)).join("")}</div>`;
      left -= g.items.length;
    }
    if (!groups.length) h += `<div class="none s" style="margin-top:8px">${ic("mdi:phone-log")}<b>${this._filter ? t("Hier ist nichts") : t("Noch keine Anrufe")}</b>${this._filter ? t("Es gibt keine Anrufe dieser Art.") : t("Deine Anrufe erscheinen hier von selbst.")}</div>`;
    if (more) h += `<button class="gb w" style="margin-top:10px" data-a="more">${t("Mehr anzeigen")}</button>`;
    return h;
  }

  /* ---------- Suche ---------- */
  _results() {
    const q = fold(this._q.trim()), d = this._q.replace(/\D/g, ""), nq = plain(this._q) || d;
    const hit = (name, nr) => (q && fold(name).includes(q)) || (nq && !/[a-z]/.test(q) && (plain(nr).includes(nq) || String(nr).replace(/\D/g, "").includes(d)));
    const people = this._book().filter((k) => hit(k.name, k.nummer)), exts = this._extensions().filter((e) => hit(e.label, e.num));
    this._rows = {};
    const calls = this._groups("").flatMap((g) => g.items).filter((c) => hit(c.name || this._nameFor(c.nummer), c.nummer || "")).slice(0, 20);
    if (!people.length && !exts.length && !calls.length) return `<div class="none s">${ic("mdi:magnify")}<b>${t("Nichts gefunden")}</b>${t("Kein Kontakt und kein Anruf passt dazu.")}</div>`;
    return (people.length || exts.length ? `<h3 class="f">${ic("mdi:account-multiple")}${t("Kontakte")}</h3><div class="lst">${people.map((k) => this._conRow(k)).join("")}${exts.map((e) => this._extRow(e)).join("")}</div>` : "") + (calls.length ? `<h3>${ic("mdi:phone-log")}${t("Anrufe")}</h3><div class="lst">${calls.map((c) => this._callRow(c, true)).join("")}</div>` : "");
  }

  /* ---------- Wähltasten ---------- */
  _phoneLine() {
    const p = this._phone;
    if (!this._secure()) return t("öffnet den Browser");
    return p && p.outdated ? t("neue Version: Seite neu laden") : !p || p.reg === "connecting" ? t("verbindet …") : p.reg === "ready" || !p.ringHere ? t("bereit") : t("gerade nicht erreichbar");
  }
  _canHere() { return this._secure() || !!this._safeUrl(); }
  /* Gewähltes Telefon; ist es offline, das nächste, das geht */
  _via() {
    let v = this._viaSel; if (v === undefined) { try { v = localStorage.getItem(VIA_KEY); } catch {} this._viaSel = v = v || ""; }
    const up = this._extensions().filter((e) => e.state === "idle" || e.state === "in_call");
    if (v === HERE && this._canHere()) return HERE;
    if (up.some((e) => e.num === v)) return v;
    return this._canHere() ? HERE : up[0] ? up[0].num : "";
  }
  _dial() {
    const via = this._via(), ex = this._extensions();
    const opt = (v, x, s, off) => `<button class="${v === via ? "on" : "s"}" data-a="via" data-v="${esc(v)}" aria-pressed="${v === via}" ${off ? "disabled" : ""}>${esc(x)}<small>${esc(s)}</small></button>`;
    return `${this._down_ ? this._status() : ""}<div class="numrow"><span></span><input id="pnum" type="tel" inputmode="none" autocomplete="off" placeholder="${t("Nummer eingeben")}" aria-label="${t("Rufnummer")}" value="${esc(this._num)}"><button id="pdel" data-a="back1" data-long="clear" aria-label="${t("Letzte Ziffer löschen, lange drücken löscht alles")}" style="visibility:${this._num ? "visible" : "hidden"}">${ic("mdi:backspace-outline")}</button></div>
<div class="sug" id="sug"></div>${this._keysHtml()}
<div class="via"><small>${t("Anrufen über")}<span id="preg">${via === HERE ? this._phoneLine() : ""}</span></small><div>${this._canHere() ? opt(HERE, t("Dieses"), t("Gerät")) : ""}${ex.map((e) => { const off = e.state !== "idle" && e.state !== "in_call"; return opt(e.num, e.num, off ? t(STATE_WORD[e.state] || e.state) : e.label || t("Telefon"), off); }).join("")}</div></div>
<button class="big go" id="pgo" data-a="dialnow" ${this._down_ || !via ? "disabled" : ""}>${ic("mdi:phone")}${t("Anrufen")}</button>`;
  }
  _keysHtml() { return `<div class="keys">${KEYS.map(([k, l]) => `<button class="s" data-k="${k}" ${k === "0" ? 'data-long="plus"' : ""} aria-label="${t({ "*": t("Stern"), "#": t("Raute") }[k] || k)}"><b>${k}</b><small>${l}</small></button>`).join("")}</div>`; }
  _type(k) {
    const n = this.shadowRoot.querySelector("#pnum"); if (!n) return;
    const foc = this.shadowRoot.activeElement === n, a = foc ? n.selectionStart : this._num.length, b = foc ? n.selectionEnd : a;
    this._num = this._num.slice(0, a) + k + this._num.slice(b); this._numChanged(a + 1);
  }
  _numChanged(pos) {
    const n = this.shadowRoot.querySelector("#pnum"); if (!n) return;
    if (n.value !== this._num) n.value = this._num;
    if (pos !== undefined && this.shadowRoot.activeElement === n) try { n.setSelectionRange(pos, pos); } catch {}
    if (this.shadowRoot.activeElement !== n) n.scrollLeft = n.scrollWidth;
    this.shadowRoot.querySelector("#pdel").style.visibility = this._num ? "visible" : "hidden";
    this._suggest();
  }
  _suggest() {
    const box = this.shadowRoot.querySelector("#sug"); if (!box) return;
    const d = this._num.replace(/\D/g, ""), p = plain(this._num) || d;
    let hit = null;
    if (d) {
      const all = this._book().map((k) => ({ n: k.name, r: k.nummer })).concat(this._extensions().map((e) => ({ n: e.label || t("Nebenstelle {0}", e.num), r: e.num, int: 1 })));
      const rank = (k) => { const r = plain(k.r); return r === p ? 0 : r.startsWith(p) ? 1 : !/[*#+]/.test(this._num) && k.n.split(/[\s-]+/).some((w) => t9(w).startsWith(d)) ? 2 : d.length > 2 && r.includes(p) ? 3 : 9; };
      hit = all.map((k) => ({ ...k, s: rank(k) })).filter((k) => k.s < 9).sort((a, b) => a.s - b.s || a.n.localeCompare(b.n, "de"))[0];
    }
    box.innerHTML = hit ? `<div class="row s"><div class="rh"><button class="rm" data-a="take" data-v="${esc(hit.r)}" aria-label="${t("{0} übernehmen", esc(hit.n))}">${avatar(hit.n)}<span class="t"><b>${esc(hit.n)}</b><small>${hit.int ? t("Nebenstelle {0}", esc(hit.r)) : esc(hit.r)}</small></span></button>${this._callBtn(hit.r, hit.n)}</div></div>` : "";
  }

  /* ---------- Kontakte ---------- */
  _conRow(k) {
    const key = "k" + k.nummer, open = this._row === key;
    this._rows[key] = k;
    const b = (a, i, x, cls = "", off = "") => `<button class="${cls}" data-a="${a}" data-v="${esc(key)}" ${off}>${ic(i)}${t(x)}</button>`;
    return `<div class="row s"><div class="rh"><button class="rm" data-a="row" data-v="${esc(key)}" aria-expanded="${open}">${avatar(k.name)}<span class="t"><b>${esc(k.name)}</b><small>${esc(k.nummer)}</small></span></button>${this._callBtn(k.nummer, k.name)}</div>${open ? `<div class="more"><div class="ac">${b("r-call", "mdi:phone", "Anrufen", "go", this._down_ ? "disabled" : "")}${b("k-edit", "mdi:pencil", "Bearbeiten")}${b("k-del", "mdi:delete-outline", "Löschen", "del")}</div></div>` : ""}</div>`;
  }
  _extRow(e) {
    const off = e.state !== "idle";
    return `<div class="row s"><div class="rh"><div class="rm">${avatar(e.label)}<span class="t"><b>${esc(e.label || t("Nebenstelle {0}", e.num))}</b><small>${t("Nebenstelle {0}", esc(e.num))} · ${t(STATE_WORD[e.state] || "") || esc(e.state)}</small></span></div>${this._callBtn(e.num, e.label || e.num, off)}</div></div>`;
  }
  _cons() {
    this._rows = {};
    let h = `<button class="pri" data-a="addcontact">${ic("mdi:account-plus")}${t("Kontakt erstellen")}</button>`, letter = "";
    const book = this._book().slice().sort((a, b) => a.name.localeCompare(b.name, "de", { sensitivity: "base" }));
    for (const k of book) {
      const m = fold(k.name)[0] || "#", l = /[a-z]/.test(m) ? m.toUpperCase() : "#";
      if (l !== letter) { h += `${letter ? "</div>" : ""}<div class="let">${l}</div><div class="lst">`; letter = l; }
      h += this._conRow(k);
    }
    if (letter) h += "</div>"; else h += `<div class="none s" style="margin-top:12px">${ic("mdi:account-multiple")}<b>${t("Noch keine Kontakte")}</b>${t("Lege den ersten Kontakt an, dann zeigt die Anrufliste seinen Namen.")}</div>`;
    const ex = this._extensions();
    return h + (ex.length ? `<h3>${ic("mdi:phone-classic")}${t("Im Haus")}</h3><div class="lst">${ex.map((e) => this._extRow(e)).join("")}</div>` : "");
  }
  _editContact(name = "", number = "", old = "") {
    this._dialog(old ? t("Kontakt bearbeiten") : t("Kontakt speichern"), [{ label: t("Name"), value: name, req: 1 }, { label: t("Rufnummer"), type: "tel", value: number, req: 1 }], t("Speichern"), async ([n, r]) => {
      if (!(await this._svc("phonebook_set", { name: n, number: r }))) return false;
      // Neue Nummer: den alten Eintrag erst entfernen, wenn der neue gespeichert ist
      if (old && plain(old) !== plain(r)) await this._svc("phonebook_remove", { name_or_number: old });
      return true;
    }, { busy: t("Wird gespeichert …") });
  }

  /* ---------- Anrufbeantworter ---------- */
  _msgs() {
    const list = this._msgList(), on = this._val("voicemail") === "on", after = this._val("voicemail_after");
    let h = this._sw(this._one("voicemail"), t("Anrufbeantworter"), on ? t("Nimmt nach {0} Sekunden ab", after || "?") : t("Ist ausgeschaltet"));
    h += `<h3>${ic("mdi:message-text")}${t("Nachrichten")}</h3>`;
    if (!list.length) return h + `<div class="none s">${ic("mdi:voicemail")}<b>${t("Keine Nachrichten")}</b>${on ? t("Hier erscheinen Nachrichten, die Anrufer hinterlassen.") : t("Schalte den Anrufbeantworter ein, damit Anrufer dir etwas aufsprechen können.")}</div>`;
    h += `<div class="lst">${list.slice(0, 30).map((m) => {
      const known = hasNumber(m.nummer), title = m.name || (known ? this._nameFor(m.nummer) || m.nummer : t("Unbekannt")), a = this._aud && this._aud.dataset.id === m.id ? this._aud : null;
      return `<div class="vm s"><div class="vh">${avatar(m.name || (known ? this._nameFor(m.nummer) : ""))}<span class="t"><b>${esc(title)}</b><small>${esc(this._when(m.zeit, true))}${known && title !== m.nummer ? ` · ${esc(m.nummer)}` : ""}</small></span></div>
<div class="pl" data-msg="${esc(m.id)}" data-len="${Number(m.sekunden) || 0}"><button class="pb" data-a="play" data-v="${esc(m.id)}" aria-label="${a && !a.paused ? t("Pause") : t("Abspielen")}">${ic(a && !a.paused ? "mdi:pause" : "mdi:play")}</button><input type="range" min="0" max="1000" step="1" value="0" data-a="seek" aria-label="${t("Position")}" ${a ? "" : "disabled"}><span>${clock(m.sekunden)}</span></div>
<div class="two">${known ? `<button class="gb" data-a="call" data-v="${esc(m.nummer)}" ${this._down_ ? "disabled" : ""}>${ic("mdi:phone", "color:var(--ok)")}${t("Zurückrufen")}</button>` : ""}<button class="gb del" data-a="delmsg" data-v="${esc(m.id)}">${ic("mdi:delete-outline")}${t("Löschen")}</button></div></div>`;
    }).join("")}</div>${list.length > 1 ? `<button class="gb dl" style="margin-top:12px" data-a="delall">${ic("mdi:delete-sweep-outline")}${t("Alle löschen")}</button>` : ""}`;
    setTimeout(() => this._progress(), 0);
    return h;
  }
  /* Nur die Anzeige des Spielers nachziehen, die Wiedergabe selbst läuft davon unabhängig */
  _progress() {
    const a = this._aud; if (!a) return;
    const row = [...this.shadowRoot.querySelectorAll("[data-msg]")].find((x) => x.dataset.msg === a.dataset.id); if (!row) return;
    const len = isFinite(a.duration) && a.duration > 0 ? a.duration : Number(row.dataset.len) || 0, bar = row.querySelector("input"), btn = row.querySelector(".pb"), pct = len ? Math.min(100, (a.currentTime / len) * 100) : 0;
    bar.disabled = false; if (!this._drag) { bar.value = pct * 10; bar.style.setProperty("--p", pct + "%"); }
    row.querySelector("span").textContent = `${clock(a.currentTime)} / ${clock(Math.round(len))}`;
    const want = a.paused ? "mdi:play" : "mdi:pause", i = btn.querySelector("ha-icon");
    if (i.getAttribute("icon") !== want) { i.setAttribute("icon", want); i.icon = want; btn.setAttribute("aria-label", a.paused ? t("Abspielen") : t("Pause")); }
  }

  /* ---------- Einstellungen ---------- */
  _settings() {
    const s = (k, l, sub) => this._sw(this._one(k), l, sub), off = this._down_ ? "disabled" : "";
    const sec = (id, icon, title, html) => (html ? `<h3 id="${id}">${ic(icon)}${title}</h3>${html}` : ""), lst = (x) => (x ? `<div class="lst">${x}</div>` : "");
    const adm = !this._hass.user || this._hass.user.is_admin !== false;
    const qr = adm && this._st(this._one("setup_qr"));
    let ext = "";
    if (qr && qr.attributes.nebenstelle && qr.attributes.entity_picture) ext += `<div class="qr s" id="qrbox"><b>${t("QR-Code für Nebenstelle {0}", esc(qr.attributes.nebenstelle))}</b><br><img alt="${t("QR-Code")}" src="${esc(this._hass.hassUrl(qr.attributes.entity_picture))}"><br><small>${t("In Linphone: Fernkonfiguration abrufen, QR-Code scannen. Gilt nur einmal.")}</small><br><button class="gb" data-a="clearqr" style="margin-top:8px">${t("Ausblenden")}</button></div>`;
    ext += lst(this._extensions().map((e) => `<div class="ext s"><div class="exh"><span class="dot ${this._down_ ? "" : e.state === "idle" ? "ok" : e.state === "in_call" ? "call" : ""}"></span><div class="t"><b>${esc(e.num)}${e.label ? ` · ${esc(e.label)}` : ""}</b><small>${t(STATE_WORD[e.state] || "") || esc(e.state)}</small></div>${e.qr && adm ? `<button class="gb" data-a="qr" data-v="${esc(e.num)}" ${off}>${ic("mdi:qrcode")}${t("QR-Code")}</button>` : ""}</div>${e.dnd ? `<label class="exb ${this._down_ ? "dis" : ""}"><span>${t("Nicht stören")}</span><span class="sw"><input type="checkbox" role="switch" aria-label="${t("Nicht stören für {0}", esc(e.num))}" data-a="toggle" data-id="${e.dnd}" ${this._st(e.dnd)?.state === "on" ? "checked" : ""} ${off}><i></i></span></label>` : ""}</div>`).join("")) || `<div class="empty">${t("Noch keine Nebenstellen.")}</div>`;
    ext += `${adm ? `<div class="btns" style="margin-top:10px"><button class="pri" data-a="addext" ${off}>${ic("mdi:plus")}${t("Anlegen")}</button><button class="gb dl" data-a="delext" ${off || (this._extensions().length ? "" : "disabled")}>${ic("mdi:delete-outline")}${t("Nebenstelle löschen …")}</button></div>` : ""}<p class="note">${t("Nicht stören: Das Telefon klingelt bei Anrufen von außen nicht. Durchsage mit eigener Stimme: am Telefon *80 wählen.")}</p>`;
    const g = this._one("voicemail_greeting"), gs = this._st(g), nums = this._val("dial_numbers").split(/[,;\n]+/).filter(hasNumber).length, bl = this._attr("blocklist", "nummern");
    return sec("s-ext", "mdi:phone-classic", t("Nebenstellen"), ext)
      + sec("s-fwd", "mdi:phone-forward", t("Rufumleitung"), lst(s("forward", t("Rufumleitung"), t("Wenn niemand abnimmt")) + this._tel("forward_number", t("Zielnummer")) + this._secs("forward_after", t("Wartezeit"))))
      + sec("s-ab", "mdi:voicemail", t("Anrufbeantworter"), lst(s("voicemail", t("Anrufbeantworter"), t("Nimmt nach der Wartezeit ab")) + this._secs("voicemail_after", t("Wartezeit")) + (gs ? `<label class="set s"><span class="t"><b>${t("Ansage")}</b></span><select class="f" data-a="select" data-id="${g}">${(gs.attributes.options || []).map((o) => `<option value="${esc(o)}" ${o === gs.state ? "selected" : ""}>${o === "own" ? t("Eigene Aufnahme") : t("Standardansage")}</option>`).join("")}</select></label>` : "") + this._keepRow() + this._editRow("voicemail_text", t("Text der Ansage"), t("Bearbeiten"), t("Text der Standardansage"))) + `<p class="note">${t("Eigene Ansage: am Telefon *99 wählen und nach dem Ton sprechen, mit *98 anhören.")}</p>`)
      + sec("s-dial", "mdi:phone-dial", t("Fernwahl"), lst(s("dial", t("Fernwahl"), t("Von erlaubten Handynummern per PIN")) + this._editRow("dial_numbers", t("Erlaubte Nummern"), nums ? (nums === 1 ? t("1 Nummer") : t("{0} Nummern", nums)) : t("Keine")) + this._editRow("dial_pin", t("PIN"), t("Ändern"), t("PIN ändern"))))
      + sec("s-cost", "mdi:shield-lock-outline", t("Anrufe und Kosten"), lst(s("hide_number", t("Rufnummer unterdrücken"), t("Ausgehende Anrufe ohne Absendernummer")) + s("allow_international", t("Ausland erlauben")) + s("allow_premium", t("Teure Nummern erlauben"), "0900, 0137, 0190, 118") + s("allow_emergency", t("Notruf 110/112 erlauben")) + this._sosWarn(false)))
      + sec("s-bl", "mdi:phone-cancel", t("Sperrliste"), (lst(bl.map((b) => `<div class="set s"><div class="t"><b>${esc(b.name || b.nummer)}</b><small>${b.name ? esc(b.nummer) : t("gesperrt")}</small></div><button class="gb" data-a="unblock" data-v="${esc(b.nummer)}">${t("Freigeben")}</button></div>`).join("")) || `<div class="empty">${t("Keine gesperrten Nummern.")}</div>`) + `<button class="gb" style="margin-top:10px" data-a="block">${ic("mdi:plus")}${t("Nummer sperren")}</button>`)
      + sec("s-ans", "mdi:cellphone", t("Anrufe annehmen"), lst(s("push", t("Anrufe per Benachrichtigung"), t("Antippen öffnet den Hörer im Browser")) + (this._secure() ? `<label class="set s"><span class="t"><b>${t("Auf diesem Gerät klingeln")}</b><small>${t("Im Browser, solange diese Seite offen ist")}</small></span><span class="sw"><input type="checkbox" role="switch" data-a="ringhere" ${this._ringHere() ? "checked" : ""}><i></i></span></label>` : "")) + `<button class="gb" style="margin-top:10px" data-a="mictest">${ic("mdi:microphone")}${t("Mikrofon testen")}</button>`)
      + sec("s-pbx", "mdi:server-network", t("Anlage"), !adm ? "" : `<div class="btns"><button class="gb" data-a="nav" data-v="/config/integrations/integration/sip_homepbx">${t("Anschluss und Meldungen einrichten")}</button><button class="gb" data-a="nav" data-v="/config/app/7345af7c_sip_homepbx/logs">${t("SIP-Protokoll")}</button></div>`);
  }
  _editText(key, title) {
    const id = this._one(key), st = this._st(id); if (!st) return;
    const pin = key === "dial_pin";
    const extra = { dial_pin: `<p>${t("Die neue PIN ersetzt die alte sofort.")}</p>`, dial_numbers: `<p>${t("Mehrere Nummern mit Komma trennen.")}</p>` }[key] || "";
    this._dialog(title, [{ label: pin ? t("Neue PIN") : t("Text"), type: pin ? "password" : "area", value: pin ? "" : this._val(key), max: st.attributes.max, req: pin }], t("Speichern"), async ([v]) => this._svc("set_value", { entity_id: id, value: v }, "text"), { extra, busy: t("Wird gespeichert …") });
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
    return (ph ? `<option value="">${t("Bitte wählen")}</option>` : "") + this._extensions().map((e) => `<option value="${esc(e.num)}" ${e.num === sel ? "selected" : ""}>${esc(e.num)} ${esc(e.label)}</option>`).join("");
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
      this._sheet(`<h3>${esc(title)}</h3><p>${esc(text)}</p><div class="btns"><button id="cok" class="${danger ? "solid-danger" : "pri"}">${esc(okText)}</button><button class="ghost" id="cno">${t("Abbrechen")}</button></div>`, (dlg, close) => {
        dlg.querySelector("#cok").onclick = () => { fin(true); close(); };
        dlg.querySelector("#cno").onclick = () => { fin(false); close(); };
      }, () => fin(false));
    });
  }

  _dialog(title, fields, okText, onOk, { extra = "", busy = t("Bitte warten …"), contacts = false } = {}) {
    const f = fields.map((x, i) => `<div><label>${esc(x.label)}</label>${
      x.type === "ext" ? `<select class="w" id="f${i}">${this._extOptions(x.value, x.ph)}</select>`
      : x.type === "area" ? `<textarea class="w" id="f${i}" rows="4" ${x.max ? `maxlength="${x.max}"` : ""}>${esc(x.value || "")}</textarea>`
      : `<input class="w" id="f${i}" type="${x.type || "text"}" ${x.type === "tel" ? 'inputmode="tel"' : ""} value="${esc(x.value || "")}">`}</div>`).join("");
    const book = contacts ? this._attr("phonebook", "eintraege") : [];
    const pick = book.length ? `<div><label>${t("Aus dem Telefonbuch")}</label><div class="pick">${book.map((k, i) => `<button class="ghost" data-pick="${i}">${esc(k.name)}</button>`).join("")}</div></div>` : "";
    this._sheet(`<h3>${esc(title)}</h3>${extra}${f}${pick}<div class="err" id="derr"></div><div class="btns"><button class="pri" id="dok">${esc(okText)}</button><button class="ghost" id="dno">${t("Abbrechen")}</button></div>`, (dlg, close) => {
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
        if (miss >= 0) { dlg.querySelector("#derr").textContent = t("Bitte {0} ausfüllen.", fields[miss].label); return; }
        ok.disabled = true; const old = ok.textContent; ok.textContent = busy;
        const good = await onOk(vals);
        if (good) close(); else { ok.disabled = false; ok.textContent = old; }
      };
      const first = dlg.querySelector("input,textarea,select"); if (first) setTimeout(() => first.focus(), 50);
    });
  }


  async _click(e) {
    const k = e.target.closest("#main [data-k]");
    if (k) { if (this._lpDone) { this._lpDone = false; return; } this._type(k.dataset.k); return; }
    const el = e.target.closest("[data-a]");
    if (!el || /^(INPUT|SELECT|TEXTAREA)$/.test(el.tagName) || el.disabled) return;
    const a = el.dataset.a, v = el.dataset.v, r = (this._rows || {})[v];
    const redraw = () => { this._pending = false; this._render(); };
    if (a.startsWith("m-")) this._menu(false);
    switch (a) {
      case "view": this._go(v); break;
      case "menu": this._menu(!this._menuOpen); break;
      case "clearq": { const q = this.shadowRoot.querySelector("#q"); q.value = this._q = ""; el.hidden = true; redraw(); q.focus(); break; }
      case "m-set": this._go("set"); break;
      case "m-ext": this._go("set", "#s-ext"); break;
      case "m-bl": this._go("set", "#s-bl"); break;
      case "m-announce": this._dialog(t("Ansage sprechen"), [{ label: t("Text"), type: "area", req: 1 }, { label: t("Nebenstellen (leer = alle erreichbaren)") }], t("Sprechen"), ([m, x]) => this._svc("announce", { message: m, extension: x }), { busy: t("Wird gesprochen …") }); break;
      case "m-clearlog": this._clearLog(); break;
      case "filter": this._filter = v; this._lim = PAGE; this._row = ""; redraw(); { const on = this.shadowRoot.querySelector(".chip.on"); if (on) on.scrollIntoView({ block: "nearest", inline: "nearest" }); } break;
      case "more": this._lim += PAGE; redraw(); break;
      case "row": this._row = this._row === v ? "" : v; redraw(); break;
      case "nav": history.pushState(null, "", v); window.dispatchEvent(new CustomEvent("location-changed")); break;
      case "call": this._startCall(v); break;
      case "r-call": if (r) this._startCall(r.nummer); break;
      case "r-save": if (r) { const old = this._book().find((x) => plain(x.nummer) === plain(r.nummer)); this._editContact(old ? old.name : r.name || "", old ? old.nummer : r.nummer, old ? old.nummer : ""); } break;
      case "r-block": if (r && (await this._confirm(t("Nummer sperren?"), t("Anrufe von {0} kommen dann nicht mehr durch.", r.name ? r.name + " (" + r.nummer + ")" : r.nummer), t("Sperren"), false))) await this._svc("block_add", { number: r.nummer }); break;
      case "r-free": if (r) await this._svc("block_remove", { number: r.nummer }); break;
      case "r-del": if (r && (await this._confirm(t("Aus der Liste löschen?"), r.all.length > 1 ? t("{0} Anrufe werden aus der Anrufliste gelöscht.", r.all.length) : t("Der Anruf wird aus der Anrufliste gelöscht."), t("Löschen")))) await this._svc("call_log_delete", { time: r.all.map((x) => x.zeit).join(",") }); break;
      case "back1": {
        if (this._lpDone) { this._lpDone = false; break; }
        const n = this.shadowRoot.querySelector("#pnum"), foc = this.shadowRoot.activeElement === n, b = foc ? n.selectionEnd : this._num.length, s = foc ? n.selectionStart : b, from = s < b ? s : Math.max(0, s - 1);
        this._num = this._num.slice(0, from) + this._num.slice(b); this._numChanged(from); break;
      }
      case "take": this._num = v; this._numChanged(); break;
      case "via": this._viaSel = v; try { localStorage.setItem(VIA_KEY, v); } catch {} redraw(); break;
      case "dialnow": if (dialable(this._num)) this._startCall(this._num); else this._toast("Bitte eine Nummer eingeben."); break;
      case "showcall": this._openExt(v); break;
      case "hangup": await this._svc("hangup", { extension: v }); break;
      case "addcontact": this._editContact(); break;
      case "k-edit": if (r) this._editContact(r.name, r.nummer, r.nummer); break;
      case "k-del": if (r && (await this._confirm(t("Kontakt löschen?"), t("{0} wird aus dem Telefonbuch entfernt.", `${r.name} (${r.nummer})`), t("Löschen")))) await this._svc("phonebook_remove", { name_or_number: r.nummer }); break;
      case "edit": this._editText(v, el.dataset.n); break;
      case "addext": this._dialog(t("Nebenstelle anlegen"), [{ label: t("Nummer (2 bis 6 Ziffern)"), type: "tel", req: 1 }, { label: t("Bezeichnung (z. B. DECT)") }, { label: t("Passwort (mindestens 8 Zeichen)"), type: "password", req: 1 }], t("Anlegen"), ([n, l, p]) => this._svc("add_extension", { number: n, label: l, password: p, show_qr: true }), { busy: t("Wird angelegt …"), extra: `<p>${t("Die App startet danach neu (ca. 30 Sekunden). Der QR-Code erscheint danach hier.")}</p>` }); break;
      case "delext": this._dialog(t("Nebenstelle löschen"), [{ label: t("Nebenstelle"), type: "ext", ph: true, req: 1 }], t("Löschen"), async ([x]) => {
          if (!(await this._confirm(t("Nebenstelle {0} löschen?", this._extTitle(x)), t("Das Telefon kann sich danach nicht mehr anmelden. Sie wird endgültig gelöscht, die App startet neu."), t("Endgültig löschen")))) return false;
          return this._svc("remove_extension", { extension: x, confirm: true });
        }, { busy: t("Wird gelöscht …") }); break;
      case "qr": if (await this._svc("create_qr", { extension: v, validity: "10m" })) setTimeout(() => { const q = this.shadowRoot.querySelector("#qrbox"); if (q) q.scrollIntoView({ block: "center" }); }, 700); break;
      case "clearqr": await this._svc("clear_qr", {}); break;
      case "mictest": this._micTest(); break;
      case "block": this._dialog(t("Nummer sperren"), [{ label: t("Rufnummer"), type: "tel", req: 1 }], t("Sperren"), ([n]) => this._svc("block_add", { number: n }), { busy: t("Wird gesperrt …") }); break;
      case "unblock": await this._svc("block_remove", { number: v }); break;
      case "play": await this._play(v); break;
      case "delmsg": if (await this._confirm(t("Nachricht löschen?"), t("Die Aufnahme wird endgültig gelöscht."), t("Löschen"))) { if (this._aud && this._aud.dataset.id === v) this._stopAudio(); await this._svc("voicemail_delete", { message: v }); } break;
      case "delall": if (await this._confirm(t("Alle Nachrichten löschen?"), t("Alle Aufnahmen werden endgültig gelöscht."), t("Alle löschen"))) { this._stopAudio(); await this._svc("voicemail_delete", { message: "all", confirm: true }); } break;
    }
  }
  _input(e) {
    const el = e.target;
    if (el.id === "q") { this._q = el.value; this._row = ""; this.shadowRoot.querySelector("#sx").hidden = !el.value; this._render(); }
    else if (el.id === "pnum") { this._num = el.value.replace(/[^\d+*#\s/()-]/g, ""); this._numChanged(el.selectionStart); }
    else if (el.dataset.a === "seek") { el.style.setProperty("--p", el.value / 10 + "%"); }
  }

  /* ---------- Anrufen ---------- */
  _secure() { return !!(window.isSecureContext && navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.RTCPeerConnection); }
  _ringHere() { if (this._phone) return this._phone.ringHere; try { return localStorage.getItem("sip_homepbx_ring") !== "off"; } catch { return true; } }
  _safeUrl() {
    const ext = this._hass.config && this._hass.config.external_url;
    if (!ext || !ext.startsWith("https://")) return "";
    const base = ext.replace(/\/$/, "");
    return base === location.origin ? "" : base;
  }
  /* Anrufen über das gewählte Telefon: hier im Hörer, über die sichere Adresse im Browser oder über eine Nebenstelle */
  _startCall(number) {
    const nr = dialable(number); if (!nr) return;
    const via = this._via();
    if (!via) { this._toast("Gerade ist kein Telefon erreichbar."); return; }
    if (via !== HERE) { this._dialExt(via, nr); return; }
    if (this._secure()) { this._dialHere(nr); return; }
    window.open(`${this._safeUrl()}${location.pathname}?homepbx=dial#tel=${encodeURIComponent(nr)}`, "_blank", "noopener");
  }

  /* Gespräch über eine Nebenstelle: sie klingelt zuerst, nach dem Abnehmen wählt die Anlage */
  async _dialExt(ext, number) {
    if (this._extCall && !this._extCall.over) { this._showPhone(); return; }
    if (ext === number) { this._toast("Das ist dieselbe Nebenstelle. Bitte ein anderes Telefon wählen."); return; }
    const c = this._extCall = { ext, number, at: Date.now(), phase: "start" };
    this._showPhone();
    if (await this._svc("call", { extension: ext, number })) return;
    if (this._extCall === c) { this._extCall = null; this._closePhone(); }
  }
  _openExt(ext) {
    const e = this._extensions().find((x) => x.num === String(ext)); if (!e || !e.call) return;
    this._extCall = { ext: e.num, number: e.call.nummer, at: Date.now(), phase: "start", seen: true };
    this._watchExtCall(); this._showPhone();
  }
  _watchExtCall() {
    const c = this._extCall; if (!c || c.over) return;
    const e = this._extensions().find((x) => x.num === c.ext), live = e && e.call;
    if (live) { c.seen = true; c.phase = live.phase; c.dir = live.richtung; c.seit = live.seit; c.name = live.name; if (live.nummer) c.number = live.nummer; }
    else if (c.seen) { c.over = this._extReason(c); }
    else if (Date.now() - c.at > 12000) { c.over = t("Keine Rückmeldung der Anlage"); }
    if (c.over) setTimeout(() => { if (this._extCall === c) { this._extCall = null; if (!(this._phone && this._phone.call) && !this._pre) this._closePhone(); } }, 2200);
  }

  /* Kam das Gespräch nicht zustande, steht der Grund im jüngsten Eintrag der Anrufliste */
  _extReason(c) {
    const e = c.phase === "verbunden" ? null : this._attr("call_log", "anrufe").find((x) => String(x.nebenstelle) === c.ext && new Date(x.zeit).getTime() > c.at - 5000);
    const w = e && !e.dauer && e.grund !== "aufgelegt" && t(REASON[e.grund] || "");
    return w ? w[0].toUpperCase() + w.slice(1) : t("Gespräch beendet");
  }

  async _phoneInit() {
    if (this._phoneOff || !this.isConnected || !this._secure()) return;
    this._phoneOff = () => {};
    // Von der App hierher geschickt? Dann gleich die Wähltasten zeigen (gewählt wird erst auf Tippen)
    const q = new URLSearchParams(location.search);
    if (q.get("homepbx") === "dial") {
      const nr = (/[#&]tel=([^&]*)/.exec(location.hash) || [])[1] || "";
      q.delete("homepbx"); const rest = q.toString();
      history.replaceState(history.state, "", location.pathname + (rest ? "?" + rest : ""));
      try { this._num = dialable(decodeURIComponent(nr)); } catch {}
      this._viaSel = HERE; this._view = "dial"; if (this._ent) this._render();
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
    const line = this.shadowRoot.querySelector("#preg"); if (line && this._via() === HERE) line.textContent = this._phoneLine();
    const call = this._phone && this._phone.call, open = this.shadowRoot.querySelector("#ph").classList.contains("on");
    if (call) { this._pre = ""; if (!open) this._showPhone(); else this._drawPhone(); return; }
    if (open && !this._pre) { if (this._extCall) this._drawPhone(); else this._closePhone(); }
  }
  async _dialHere(nr) {
    if (this._pre || (this._phone && this._phone.call)) { this._showPhone(); return; }
    this._pre = nr; this._showPhone();
    for (let i = 0; i < 50 && !this._phone; i++) await new Promise((r) => setTimeout(r, 100));
    if (this._pre !== nr) return; // inzwischen aufgelegt
    this._pre = "";
    if (!this._phone) { this._closePhone(); this._toast("Der Hörer konnte nicht geladen werden."); return; }
    this._phone.dial(nr);
  }

  /* ---------- Ansicht für das laufende Gespräch ---------- */
  _showPhone() {
    const d = this.shadowRoot.querySelector("#ph");
    this._phView = ""; d.classList.add("on"); if (!d.open) d.showModal();
    d.oncancel = (e) => { e.preventDefault(); if (this._extCall && !(this._phone && this._phone.call)) { this._extCall = null; this._closePhone(); } };
    clearInterval(this._phTick);
    this._phTick = setInterval(() => { this._watchExtCall(); this._drawPhone(); }, 1000);
    this._drawPhone();
  }
  _closePhone() {
    const d = this.shadowRoot.querySelector("#ph");
    clearInterval(this._phTick); d.classList.remove("on"); if (d.open) d.close(); d.innerHTML = ""; this._phView = ""; this._phKeys = false;
  }
  _whoIs(call) {
    return this._nameFor(call.number) || (call.name && call.name !== call.number && !/^anonym/i.test(call.name) ? call.name : "") || call.number || t("Unbekannt");
  }
  _drawPhone() {
    const d = this.shadowRoot.querySelector("#ph"), p = this._phone;
    if (!d.classList.contains("on")) return;
    const own = (p && p.call) || (this._pre ? { dir: "out", number: this._pre, phase: "calling" } : null), x = own ? null : this._extCall;
    if (!own && !x) { this._closePhone(); return; }
    const view = own ? `${own.phase}|${own.muted}|${this._phKeys ? 1 : 0}` : `x|${x.phase}|${x.over || ""}|${x.number}`;
    if (view !== this._phView) {
      this._phView = view; d.classList.toggle("k", !!this._phKeys);
      const c = own || x, who = this._whoIs(c);
      d.setAttribute("aria-label", t("Gespräch mit {0}", who));
      d.innerHTML = `${avatar(/\p{L}/u.test(who) && who !== "Unbekannt" ? who : "")}<h2>${esc(who)}</h2>${c.number && who !== c.number ? `<p>${esc(c.number)}</p>` : ""}<div id="pst" role="status"></div>${own ? this._ownHtml(own) : this._extHtml(x)}`;
      if (own) this._bindOwn(d, p); else this._bindExt(d, x);
    }
    const st = d.querySelector("#pst"), line = own ? this._ownLine(own) : this._extLine(x);
    if (st && st.textContent !== line) st.textContent = line;
  }
  _round(id, icon, text, on) { return `<button class="rb ${on ? "on" : ""}" id="${id}" aria-pressed="${!!on}"><span class="s">${ic(icon)}</span>${text}</button>`; }
  _endBtn(id, text, yes) { return `<button class="end ${yes ? "yes" : ""}" id="${id}"><span>${ic(yes ? "mdi:phone" : "mdi:phone-hangup")}</span>${text}</button>`; }
  /* Gespräch auf diesem Gerät */
  _ownLine(c) {
    if (c.phase === "active") return clock((Date.now() - c.since) / 1000) + (c.muted ? " · " + t("stumm") : "");
    return { calling: t("Wird gewählt …"), alerting: t("Es klingelt …"), ringing: t("Eingehender Anruf"), connecting: t("Verbinde …"), ended: t(c.text || t("Gespräch beendet")) }[c.phase] || "";
  }
  _ownHtml(c) {
    if (c.phase === "ended") return "";
    if (c.phase === "ringing") return `<div class="sp"></div><div class="cbs" style="gap:72px;margin:0">${this._endBtn("pno", t("Ablehnen"))}${this._endBtn("pyes", t("Annehmen"), 1)}</div>`;
    return `<p style="font-size:14px">${t("Gespräch über dieses Gerät")}</p>${c.phase === "active" && this._phKeys ? this._keysHtml() : ""}<div class="sp"></div>${c.phase === "active" ? `<div class="cbs">${this._round("pmute", "mdi:microphone-off", t("Stumm"), c.muted)}${this._round("pkeys", "mdi:dialpad", t("Tasten"), this._phKeys)}</div>` : ""}${this._endBtn("pend", t("Auflegen"))}`;
  }
  _bindOwn(d, p) {
    const on = (id, fn) => { const b = d.querySelector(id); if (b) b.onclick = fn; };
    on("#pno", () => p.hangup()); on("#pyes", () => p.answer()); on("#pmute", () => p.mute());
    on("#pend", () => { if (this._pre) { this._pre = ""; this._closePhone(); } else p.hangup(); });
    on("#pkeys", () => { this._phKeys = !this._phKeys; this._drawPhone(); });
    d.querySelectorAll("[data-k]").forEach((b) => b.onclick = () => p.dtmf(b.dataset.k));
  }
  /* Gespräch an einem Telefon im Haus: hier nur Anzeige und Auflegen */
  _extLine(x) {
    if (x.over) return x.over;
    if (x.phase === "verbunden") return this._since(x);
    if (x.phase === "waehlt") return t("Wird gewählt …");
    if (x.phase === "klingelt") return x.dir === "eingehend" ? t("Klingelt bei {0}", this._extTitle(x.ext)) : t("Nebenstelle {0} klingelt – bitte abnehmen", x.ext);
    return t("Wird vorbereitet …");
  }
  _extHtml(x) {
    if (x.over) return "";
    const who = `<b>${esc(this._extTitle(x.ext))}</b>`;
    const text = x.phase === "verbunden" ? t("Gesprochen wird am Telefon {0}, nicht hier.", who) : x.phase === "waehlt" ? t("Am Telefon {0} wurde abgenommen. Die Gegenstelle ist noch nicht dran.", who) : x.dir === "eingehend" ? t("Annehmen kannst du am Telefon {0}.", who) : t("Bitte das Telefon {0} abnehmen. Danach wählt die Anlage die Nummer. Gesprochen wird dort, nicht hier.", who);
    return `<div class="hint s">${ic("mdi:phone-classic")}<span>${text}</span></div><div class="sp"></div>${this._endBtn("pend", t("Auflegen"))}<button class="ib s" id="pmin" aria-label="${t("Ansicht schließen, das Gespräch läuft weiter")}">${ic("mdi:chevron-down")}</button>`;
  }
  _bindExt(d, x) {
    const end = d.querySelector("#pend"), min = d.querySelector("#pmin");
    if (end) end.onclick = async () => { if (end.disabled) return; end.disabled = true; if (!(await this._svc("hangup", { extension: x.ext }))) end.disabled = false; else if (!x.seen) x.over = t("Aufgelegt"), x.seen = true, setTimeout(() => { if (this._extCall === x) { this._extCall = null; this._closePhone(); } }, 1200); };
    if (min) min.onclick = () => { this._extCall = null; this._closePhone(); };
  }

  /* Prüft, ob dieses Gerät im Dashboard telefonieren könnte. Der Ton bleibt auf dem Gerät. */
  _micTest() {
    const secure = window.isSecureContext, api = !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia), rtc = !!window.RTCPeerConnection;
    const ext = this._hass.config && this._hass.config.external_url;
    const line = (ok, x) => `<div style="display:flex;gap:12px;align-items:center;padding:6px 2px"><span class="dot ${ok ? "ok" : "bad"}"></span><div class="t">${x}</div></div>`;
    const alt = !api && !secure && ext && ext.startsWith("https://") ? ext.replace(/\/$/, "") : "";
    let stream = null, ctx = null, timer = null, closed = false;
    const stop = () => {
      clearInterval(timer); timer = null;
      if (stream) { stream.getTracks().forEach((x) => x.stop()); stream = null; }
      if (ctx) { ctx.close().catch(() => {}); ctx = null; }
    };
    this._sheet(`<h3>${t("Mikrofon testen")}</h3><p>${t("Prüft, ob du auf diesem Gerät im Dashboard telefonieren könntest. Es wird nichts gespeichert oder gesendet.")}</p><div>
${line(secure, `<b>${t("Verbindung")}</b><br><small>${esc(location.origin)} · ${secure ? t("sicher") : t("nicht sicher")}</small>`)}
${line(api, `<b>${t("Mikrofon-Zugriff")}</b><br><small>${api ? t("wird angeboten") : t("wird hier nicht angeboten")}</small>`)}
${line(rtc, `<b>${t("Telefonie-Technik (WebRTC)")}</b><br><small>${rtc ? t("vorhanden") : t("fehlt")}</small>`)}</div>
<div id="mres">${api ? "" : `<p>${t("Das Mikrofon ist über diese Adresse gesperrt.")}${alt ? " " + t("Über {0} sollte es gehen. Dafür muss dieses Gerät die Adresse erreichen (zum Beispiel mit eingeschaltetem VPN).", `<b>${esc(alt)}</b>`) : ""}</p>`}</div>
<div class="btns">${api ? `<button class="pri" id="mgo">${t("Test starten")}</button>` : alt ? `<button class="pri" id="mopen">${t("Sichere Adresse im Browser öffnen")}</button>` : ""}<button class="ghost" id="mno">${t("Schließen")}</button></div>`, (dlg, close) => {
      dlg.querySelector("#mno").onclick = close;
      const open = dlg.querySelector("#mopen");
      if (open) open.onclick = () => window.open(alt + location.pathname, "_blank", "noopener");
      const go = dlg.querySelector("#mgo"), res = dlg.querySelector("#mres");
      if (!go) return;
      go.onclick = async () => {
        if (go.disabled) return;
        go.disabled = true; go.textContent = t("Warte auf Erlaubnis …"); res.innerHTML = "";
        try {
          const got = await navigator.mediaDevices.getUserMedia({ audio: true });
          if (closed) { got.getTracks().forEach((x) => x.stop()); return; }
          stream = got;
          ctx = new (window.AudioContext || window.webkitAudioContext)();
          if (ctx.state === "suspended") await ctx.resume();
          const an = ctx.createAnalyser(); an.fftSize = 1024;
          ctx.createMediaStreamSource(stream).connect(an);
          const buf = new Uint8Array(an.fftSize), end = Date.now() + 6000; let peak = 0;
          go.textContent = t("Bitte sprechen …");
          res.innerHTML = `<p>${t("Sprich jetzt ein paar Worte.")}</p><div style="height:14px;border-radius:7px;overflow:hidden;box-shadow:inset 0 0 0 1px var(--ln,rgba(128,128,128,.4))"><div id="mbar" style="height:100%;width:0;background:var(--ok);transition:width .1s"></div></div>`;
          timer = setInterval(() => {
            an.getByteTimeDomainData(buf);
            const lvl = Math.max(...buf.map((v) => Math.abs(v - 128))) / 128;
            peak = Math.max(peak, lvl);
            const bar = dlg.querySelector("#mbar"); if (bar) bar.style.width = Math.min(100, lvl * 200) + "%";
            if (Date.now() < end) return;
            stop();
            res.innerHTML = `<p><b>${peak > 0.03 ? t("Mikrofon funktioniert.") : t("Mikrofon ist frei, aber es kam kein Ton an.")}</b> ${t("Lautstärke: {0} %", Math.round(peak * 100))}</p>`;
            go.disabled = false; go.textContent = t("Noch einmal testen");
          }, 100);
        } catch (err) {
          stop();
          const why = { NotAllowedError: t("Der Zugriff wurde abgelehnt. Erlaube das Mikrofon in den Einstellungen des Handys für diese App oder diesen Browser."), NotFoundError: t("Kein Mikrofon gefunden."), NotReadableError: t("Das Mikrofon wird gerade von einer anderen App benutzt.") }[err && err.name] || t("Unbekannter Fehler.");
          res.innerHTML = `<p><b>${t("Kein Zugriff auf das Mikrofon.")}</b> ${why}<br><small>${esc((err && err.name) || "Fehler")}: ${esc((err && err.message) || "")}</small></p>`;
          go.disabled = false; go.textContent = t("Noch einmal testen");
        }
      };
    }, () => { closed = true; stop(); });
  }

  /* Anrufliste löschen: erst die Art wählen, dann bestätigen */
  _clearLog() {
    const all = this._attr("call_log", "anrufe");
    const kinds = [["missed", "Verpasste", "verpasst"], ["incoming", "Angenommene", "eingehend"], ["outgoing", "Ausgehende", "ausgehend"], ["internal", "Interne", "intern"], ["all", "Alle", null]]
      .map(([k, l, r]) => ({ k, l: t(l), n: r ? all.filter((c) => c.richtung === r).length : all.length }))
      .filter((x) => x.n);
    this._sheet(`<h3>${t("Anrufe löschen")}</h3><p>${t("Welche Anrufe sollen aus der Liste verschwinden?")}</p>${kinds.map((x) => `<button class="ghost danger" data-k="${x.k}">${x.l} · ${x.n}</button>`).join("")}<button class="ghost" id="c0">${t("Abbrechen")}</button>`, (dlg, close) => {
      dlg.querySelector("#c0").onclick = close;
      dlg.querySelectorAll("[data-k]").forEach((b) => b.onclick = async () => {
        const x = kinds.find((y) => y.k === b.dataset.k);
        close();
        if (await this._confirm(t("Anrufe löschen?"), t("Es werden endgültig gelöscht: {0}.", `${x.l} · ${x.n}`), t("Löschen"))) await this._svc("call_log_delete", { type: x.k, confirm: true });
      });
    });
  }

  /* ---------- Nachrichten abspielen ---------- */
  _stopAudio() { if (this._aud) { try { this._aud.pause(); } catch {} this._aud = null; } }
  async _play(id) {
    const cur = this._aud;
    if (cur && cur.dataset.id === id) { if (cur.paused) cur.play().catch(() => {}); else cur.pause(); return; }
    this._stopAudio();
    const a = document.createElement("audio"); a.dataset.id = id; this._aud = a;
    try {
      const res = await this._hass.callWS({ type: "auth/sign_path", path: `/api/${DOMAIN}/voicemail/${id}`, expires: 300 });
      if (this._aud !== a) return;
      for (const n of ["timeupdate", "play", "pause", "loadedmetadata"]) a.addEventListener(n, () => { if (this._aud === a) this._progress(); });
      a.addEventListener("ended", () => { if (this._aud === a) { a.currentTime = 0; this._progress(); } });
      a.src = this._hass.hassUrl(res.path);
      this._render();
      await a.play();
    } catch (err) {
      if (this._aud !== a || (err && err.name === "AbortError")) return;
      this._aud = null; this._render(); this._toast(t("Abspielen nicht möglich:") + " " + ((err && err.message) || err));
    }
  }

  async _change(e) {
    const el = e.target.closest("[data-a]");
    if (!el) return;
    const id = el.dataset.id, a = el.dataset.a;
    if (a === "ringhere") { if (this._phone) this._phone.ringHere = el.checked; return; }
    if (a === "seek") { const x = this._aud, len = x && (isFinite(x.duration) ? x.duration : Number(el.closest("[data-len]").dataset.len)); if (x && len) x.currentTime = (el.value / 1000) * len; this._drag = false; return; }
    // Fehlgeschlagen: Meldung zeigen und den wirklichen Stand wieder anzeigen
    const fail = (err) => { this._toast((err && err.message) || String(err)); if (el.blur) el.blur(); this._pending = false; this._render(); };
    if (a === "keep") {
      const n = Math.max(0, Math.min(Number(el.max), Math.round(Number(el.value) || 0)));
      if (n && !(await this._confirm(t("Nachrichten automatisch löschen?"), t("Nachrichten, die älter als {0} Tage sind, werden ab jetzt endgültig gelöscht.", n), t("Einschalten")))) { this._pending = false; this._render(); return; }
      await this._hass.callService("number", "set_value", { entity_id: id, value: n }).catch(fail); return;
    }
    if (a === "toggle") await this._hass.callService("homeassistant", el.checked ? "turn_on" : "turn_off", { entity_id: id }).catch(fail);
    else if (a === "set") await this._hass.callService("text", "set_value", { entity_id: id, value: el.value }).catch(fail);
    else if (a === "setnum") await this._hass.callService("number", "set_value", { entity_id: id, value: Number(el.value) }).catch(fail);
    else if (a === "select") await this._hass.callService("select", "select_option", { entity_id: id, option: el.value }).catch(fail);
  }
}

if (!customElements.get("sip-homepbx-card")) customElements.define("sip-homepbx-card", SipHomepbxCard);
window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "sip-homepbx-card"))
  window.customCards.push({ type: "sip-homepbx-card", name: "SIP HomePBX Telefon", description: "Telefon-Karte: Anrufliste, Wähltasten, Kontakte, Anrufbeantworter, Einstellungen", preview: false });
console.info(`%c SIP-HOMEPBX-CARD %c ${VERSION}`, "color:#fff;background:#5468d4", "");
