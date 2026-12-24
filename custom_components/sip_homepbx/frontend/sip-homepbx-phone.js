/* SIP HomePBX – Hörer für das Dashboard (WebRTC). Eine Instanz je Browserseite, damit ein
   Gespräch weiterläuft, wenn die Karte neu gezeichnet wird. */
const DOMAIN = "sip_homepbx";
const HOST = "homepbx.local";
const RING_KEY = "sip_homepbx_ring";
const VER = new URL(import.meta.url).search;

const CAUSES = {
  Busy: "Besetzt", Rejected: "Abgelehnt", Unavailable: "Nicht erreichbar", "Not Found": "Nummer nicht gefunden",
  "Address Incomplete": "Nummer unvollständig", Canceled: "Anruf nicht mehr da", "No Answer": "Nimmt nicht ab", Expires: "Nimmt nicht ab",
  Terminated: "Gespräch beendet", "Connection Error": "Verbindung unterbrochen", "Request Timeout": "Keine Antwort der Anlage",
  "Authentication Error": "Anmeldung abgelehnt", "RTP Timeout": "Kein Ton, Verbindung verloren", "WebRTC Error": "Fehler im Browser",
  "Bad Media Description": "Tonformat passt nicht", "SIP Failure Code": "Nicht möglich oder gesperrt",
};

/* Die Anlage verwirft SIP-Nachrichten über etwa 4000 Zeichen. Handys mit WLAN, Mobilfunk und VPN
   melden viele Adressen, deshalb alles weglassen, was die Anlage nicht nutzt. */
const SDP_MAX = 2700;
export function slimSdp(sdp) {
  let lines = sdp.split(/\r?\n/).filter(Boolean);
  const drop = new Set();
  for (const l of lines) { const m = /^a=rtpmap:(\d+) (red|CN)\//i.exec(l); if (m) drop.add(m[1]); }
  lines = lines.filter((l) => {
    if (/^a=(extmap|extmap-allow-mixed|rtcp-xr|rtcp-fb)\b/.test(l)) return false;
    if (/^a=candidate:/.test(l) && !/^a=candidate:\S+ \d+ udp /i.test(l)) return false;
    const m = /^a=(?:rtpmap|fmtp):(\d+) /.exec(l);
    return !(m && drop.has(m[1]));
  }).map((l) => {
    if (/^a=candidate:/.test(l)) return l.replace(/ generation \d+| network-id \d+| network-cost \d+| ufrag \S+/g, "");
    if (/^m=audio /.test(l)) { const p = l.split(" "); return p.slice(0, 3).concat(p.slice(3).filter((x) => !drop.has(x))).join(" "); }
    return l;
  });
  // Immer noch zu lang: zuerst IPv6-Adressen weglassen, von hinten
  const size = () => lines.join("\r\n").length;
  for (let i = lines.length - 1; i >= 0 && size() > SDP_MAX; i--) if (/^a=candidate:\S+ \d+ udp \d+ \S*:/i.test(lines[i])) lines.splice(i, 1);
  for (let i = lines.length - 1; i >= 0 && size() > SDP_MAX; i--) if (/^a=candidate:/.test(lines[i])) lines.splice(i, 1);
  return lines.join("\r\n") + "\r\n";
}

/* Verbindung zur Anlage über Home Assistant. Die Adresse wird bei jedem Aufbau neu signiert. */
class HaSocket {
  constructor(phone) {
    this._phone = phone; this._ws = null; this._try = 0;
    this.url = `wss://${HOST}/ws`; this.sip_uri = `sip:${HOST};transport=ws`; this.via_transport = "WSS";
    this.onconnect = this.ondisconnect = this.ondata = null;
  }
  isConnected() { return !!this._ws && this._ws.readyState === 1; }
  isConnecting() { return !!this._wait; }
  connect() { this._open(); } // die Bibliothek verlangt hier eine normale Funktion
  async _open() {
    if (this._ws || this._wait) return;
    const mine = ++this._try; this._wait = true;
    try {
      const h = this._phone.hass;
      const res = await h.callWS({ type: "auth/sign_path", path: `/api/${DOMAIN}/ws`, expires: 60 });
      if (mine !== this._try) return;
      const ws = new WebSocket(h.hassUrl(res.path).replace(/^http/, "ws"), "sip");
      this._ws = ws;
      ws.onopen = () => { this._wait = false; this.onconnect && this.onconnect(); };
      ws.onmessage = (e) => this.ondata && this.ondata(e.data);
      ws.onclose = (e) => { if (this._ws !== ws) return; this._ws = null; this._wait = false; this.ondisconnect && this.ondisconnect(!e.wasClean, e.code, e.reason); };
    } catch (err) {
      if (mine !== this._try) return;
      this._wait = false;
      setTimeout(() => this.ondisconnect && this.ondisconnect(true, 0, String((err && err.message) || err)), 0);
    }
  }
  disconnect() {
    this._try++; this._wait = false;
    const ws = this._ws; this._ws = null;
    if (ws) { ws.onclose = ws.onmessage = ws.onopen = null; try { ws.close(); } catch {} }
  }
  send(data) { if (!this.isConnected()) return false; this._ws.send(data); return true; }
}

class Phone {
  constructor() {
    this.hass = null; this.ua = null; this.ext = null; this.reg = "off"; this.call = null;
    this._subs = new Set(); this._sess = null; this._mic = null; this._gen = 0;
  }
  static supported() {
    return !!(window.isSecureContext && navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.RTCPeerConnection);
  }
  get ringHere() { if (this.force) return true; try { return localStorage.getItem(RING_KEY) !== "off"; } catch { return true; } }
  set ringHere(on) { try { localStorage.setItem(RING_KEY, on ? "on" : "off"); } catch {} if (on) this.start(); else if (!this.call) this.stop(); this._emit(); }

  attach(fn, hass) {
    this.hass = hass; this._subs.add(fn); clearTimeout(this._idle);
    if (this.ringHere) this.start();
    return () => {
      this._subs.delete(fn); clearTimeout(this._idle);
      // Karte weg: kurz warten (Seitenwechsel), dann abmelden. Ein laufendes Gespräch bleibt.
      this._idle = setTimeout(() => { if (!this._subs.size && !this.call) this.stop(); }, 5000);
    };
  }
  _emit() { for (const fn of [...this._subs]) { try { fn(); } catch (e) { console.error(e); } } }
  _setReg(r) { if (this.reg !== r) { this.reg = r; this._emit(); } }

  /* ---------- Anmeldung ---------- */
  start() {
    if (this.ua || !Phone.supported()) return Promise.resolve();
    // Läuft die Anmeldung schon, darauf warten statt sie abzubrechen
    if (!this._starting) this._starting = this._start().finally(() => { this._starting = null; });
    return this._starting;
  }
  async _start() {
    const gen = ++this._gen; clearTimeout(this._again);
    this._setReg("connecting");
    try {
      const [info, mod] = await Promise.all([this.hass.callWS({ type: `${DOMAIN}/webphone` }), import(`/${DOMAIN}/jssip.min.js`)]);
      if (gen !== this._gen) return;
      if (!info.available) { this._setReg("off"); this._retry(20000); return; }
      this.ext = info.extension;
      // Alter Tab nach einem Update: Hinweis im Hörer
      this.outdated = !!info.version && VER !== `?v=${info.version}`;
      const JsSIP = mod; if (JsSIP.debug && JsSIP.debug.disable) JsSIP.debug.disable();
      const ua = new JsSIP.UA({
        sockets: [new HaSocket(this)], uri: `sip:${info.extension}@${HOST}`, password: info.password, display_name: "Dashboard",
        register: true, register_expires: 120, session_timers: false, user_agent: "SIP HomePBX Dashboard",
        // Daran erkennt die Anlage die Seite zum Annehmen
        ...(this.force ? { contact_uri: `sip:late${Math.random().toString(36).slice(2, 10)}@${Math.random().toString(36).slice(2, 12)}.invalid;transport=ws` } : {}),
        connection_recovery_min_interval: 2, connection_recovery_max_interval: 30,
      });
      this.ua = ua;
      ua.on("registered", () => this._setReg("ready"));
      ua.on("unregistered", () => { if (this.ua === ua) this._setReg("connecting"); });
      ua.on("disconnected", () => { if (this.ua === ua) this._setReg("connecting"); });
      // Nach einem Neustart der App gilt ein neues Passwort: neu holen
      ua.on("registrationFailed", (e) => { 
        if (this.ua !== ua || !e.response || (this._sess && !this._sess.isEnded())) return; // ein Gespräch nie abbrechen
        this.stop(); this._retry(this.force ? 500 : 5000);
      });
      ua.on("newRTCSession", (e) => { if (e.originator === "remote") this._incoming(e.session, e.request); });
      ua.start();
    } catch (err) {
      console.warn("SIP HomePBX:", err);
      if (gen === this._gen) { this._setReg("off"); this._retry(20000); }
    }
  }
  _retry(ms) { clearTimeout(this._again); this._again = setTimeout(() => { if (this._subs.size || this.call) this.start(); }, ms); }
  stop() {
    this._gen++; clearTimeout(this._again);
    const ua = this.ua; this.ua = null;
    if (ua) { try { ua.stop(); } catch {} }
    this._setReg("off");
  }
  /* Handy war im Hintergrund oder das Netz hat gewechselt: nicht auf die lange Wartezeit warten */
  wake() {
    if (document.visibilityState === "hidden") return;
    if (this.call && this.call.phase === "active") { this._wake(true); return; }
    if (this.call || !(this._subs.size && this.ringHere) || this.reg === "ready") return;
    if (this.ua) this.stop();
    this.start();
  }
  async _ready() {
    if (!this.ua) { await this.start(); if (!this.ua) await this.start(); }
    for (let i = 0; i < 80 && this.reg !== "ready"; i++) await new Promise((r) => setTimeout(r, 100));
    if (this.reg !== "ready") throw new Error("Die Anlage ist gerade nicht erreichbar.");
  }

  /* ---------- Gespräch ---------- */
  async _openMic() {
    try {
      this._mic = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
    } catch (e) {
      throw new Error({ NotAllowedError: "Bitte erlaube das Mikrofon für diese Seite.", NotFoundError: "Kein Mikrofon gefunden.", NotReadableError: "Das Mikrofon wird gerade von einer anderen App benutzt." }[e && e.name] || "Kein Zugriff auf das Mikrofon.");
    }
  }
  _closeMic() { if (this._mic) { this._mic.getTracks().forEach((t) => t.stop()); this._mic = null; } }

  async dial(number) {
    const target = String(number || "").replace(/[^\d+*#]/g, "");
    if (!target || this.call) return;
    const call = { dir: "out", number: target, phase: "calling", muted: false };
    this.call = call; this._emit(); this._audio();
    try {
      await this._openMic(); await this._ready();
      if (this.call !== call) { this._closeMic(); return; }
      this._bind(this.ua.call(`sip:${encodeURIComponent(target)}@${HOST}`, { mediaStream: this._mic, pcConfig: {}, rtcOfferConstraints: { offerToReceiveAudio: true, offerToReceiveVideo: false } }));
    } catch (err) { if (this.call === call) this._end((err && err.message) || String(err)); }
  }
  _incoming(session, request) {
    if ((this.call && this.call.phase !== "ended") || !this.ringHere) { try { session.terminate({ status_code: 486 }); } catch {} return; }
    const id = request.from, num = (id.uri && id.uri.user) || "";
    this.call = { dir: "in", number: /\d/.test(num) ? decodeURIComponent(num) : "", name: id.display_name || "", phase: "ringing", muted: false };
    this._bind(session); this._ring(true); this._emit();
  }
  async answer() {
    const call = this.call, s = this._sess;
    if (!call || call.phase !== "ringing" || !s) return;
    this._ring(false); this._audio(); call.phase = "connecting"; this._emit();
    try {
      await this._openMic();
      if (this.call !== call || s.isEnded()) { this._closeMic(); return; }
      s.answer({ mediaStream: this._mic, pcConfig: {} });
    } catch (err) {
      try { s.terminate({ status_code: 480 }); } catch {}
      if (this.call === call) this._end((err && err.message) || String(err));
    }
  }
  hangup() {
    const s = this._sess;
    if (s && !s.isEnded()) { try { s.terminate(this.call && this.call.phase === "ringing" ? { status_code: 486 } : undefined); } catch {} }
    if (this.call && this.call.phase !== "ended") this._end("Gespräch beendet");
  }
  mute() {
    if (!this.call || !this._sess) return;
    this.call.muted = !this.call.muted;
    if (this.call.muted) this._sess.mute({ audio: true }); else this._sess.unmute({ audio: true });
    this._emit();
  }
  dtmf(k) {
    if (!this.call || this.call.phase !== "active" || !this._sess) return;
    try { this._sess.sendDTMF(k, { transportType: "RFC2833" }); } catch {}
  }

  _bind(s) {
    this._sess = s;
    const mine = () => this._sess === s && this.call;
    const wire = (pc) => {
      pc.addEventListener("connectionstatechange", () => {
        if (!mine()) return;
        if (pc.connectionState === "connected") { this.call.audio = true; this._emit(); }
        if (pc.connectionState === "failed" && this.call.phase !== "ended") {
          try { s.terminate(); } catch {}
          this._end("Kein Weg für den Ton. Schalte unterwegs Tailscale oder dein VPN ein.");
        }
      });
      pc.addEventListener("track", (e) => { const a = this._audio(); a.srcObject = e.streams[0] || new MediaStream([e.track]); a.play().catch(() => { document.addEventListener("pointerdown", () => a.play().catch(() => {}), { once: true }); }); });
    };
    if (s.connection) wire(s.connection); else s.on("peerconnection", (e) => wire(e.peerconnection));
    s.on("sdp", (e) => { if (e.originator === "local") e.sdp = slimSdp(e.sdp); });
    // Nicht auf langsame Netzwerkkarten warten
    let t = null;
    s.on("icecandidate", (e) => { clearTimeout(t); t = setTimeout(() => e.ready(), 700); });
    s.on("progress", (e) => {
      if (!mine() || this.call.dir !== "out") return;
      this.call.phase = "alerting"; this._tone(!(e.response && e.response.body)); this._emit();
    });
    s.on("accepted", () => { this._tone(false); });
    s.on("confirmed", () => {
      if (!mine() || this.call.phase === "active") return;
      this._tone(false); this._ring(false); this.call.phase = "active"; this.call.since = Date.now(); this._wake(true); this._emit();
    });
    s.on("failed", (e) => { if (mine()) this._end(CAUSES[e.cause] || e.cause || "Nicht möglich"); });
    s.on("ended", (e) => { if (mine()) this._end(e.cause && e.cause !== "Terminated" ? CAUSES[e.cause] || e.cause : "Gespräch beendet"); });
  }
  _end(text) {
    const call = this.call; if (!call) return;
    this._ring(false); this._tone(false); this._closeMic(); this._wake(false); this._sess = null;
    if (this._el) this._el.srcObject = null;
    call.phase = "ended"; call.text = text; this._emit();
    setTimeout(() => { if (this.call === call) { this.call = null; this._emit(); if (!this.ringHere || !this._subs.size) this.stop(); } }, call.dir === "in" && !call.since ? 1200 : 2500);
  }

  /* ---------- Ton ---------- */
  _audio() {
    if (!this._el) {
      const a = document.createElement("audio"); a.autoplay = true; a.setAttribute("playsinline", ""); a.style.display = "none"; document.body.appendChild(a); this._el = a;
    }
    return this._el;
  }
  _beep(freqs, on, off, vol) {
    let ctx, timer; const AC = window.AudioContext || window.webkitAudioContext;
    try { ctx = new AC(); } catch { return () => {}; }
    const play = () => {
      if (ctx.state === "suspended") ctx.resume().catch(() => {});
      const g = ctx.createGain(); g.gain.value = vol; g.connect(ctx.destination);
      for (const f of freqs) { const o = ctx.createOscillator(); o.frequency.value = f; o.connect(g); o.start(); o.stop(ctx.currentTime + on); }
    };
    play(); timer = setInterval(play, (on + off) * 1000);
    return () => { clearInterval(timer); ctx.close().catch(() => {}); };
  }
  _ring(on) {
    if (this._ringStop) { this._ringStop(); this._ringStop = null; }
    if (!on) { try { navigator.vibrate && navigator.vibrate(0); } catch {} return; }
    const stop = this._beep([740, 880], 0.9, 1.6, 0.18);
    const buzz = () => { try { navigator.vibrate && navigator.vibrate([400, 200, 400]); } catch {} };
    buzz(); const t = setInterval(buzz, 2500);
    this._ringStop = () => { stop(); clearInterval(t); };
  }
  _tone(on) {
    if (on && this._toneStop) return;
    if (this._toneStop) { this._toneStop(); this._toneStop = null; }
    if (on) this._toneStop = this._beep([425], 1, 4, 0.08);
  }
  async _wake(on) {
    try {
      if (on && navigator.wakeLock) this._lock = await navigator.wakeLock.request("screen");
      else if (!on && this._lock) { await this._lock.release(); this._lock = null; }
    } catch {}
  }
}

export const supported = Phone.supported;
/* Seite zum Annehmen: Zugang über den Link aus der Benachrichtigung statt über die Anmeldung */
export function answerPhone(token, early) {
  const p = new Phone(); p.force = true; let info = early || null;
  const load = async () => {
    const r = await fetch(`/api/${DOMAIN}/answer`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token }) });
    return (info = await r.json());
  };
  p.hass = {
    hassUrl: (path) => location.origin + path,
    callWS: async (m) => {
      if (m.type === "auth/sign_path") { const i = info && info.path ? info : await load(); if (!i.path) throw new Error("Anruf beendet"); const path = i.path; info = null; return { path }; }
      return info && info.available ? info : load();
    },
  };
  p.loadInfo = async () => { const i = info || (await load()); return i; };
  p.step = (step) => fetch(`/api/${DOMAIN}/answer`, { method: "POST", keepalive: true, headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token, step }) }).then((r) => r.json()).catch(() => ({}));
  return p;
}
export const phone = (window.__sipHomepbxPhone = window.__sipHomepbxPhone || new Phone());
window.addEventListener("pagehide", () => phone.stop());
// Zurück aus dem Hintergrund oder dem Seitenspeicher des Browsers
window.addEventListener("pageshow", (e) => { if (e.persisted) phone.wake(); });
window.addEventListener("online", () => phone.wake());
document.addEventListener("visibilitychange", () => phone.wake());
