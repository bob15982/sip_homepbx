"""Bedienung der Telefon-Karte im Browser, mit nachgespieltem Home Assistant.

Aufruf: python tests/card/run.py (braucht playwright und Chrome).
"""

import asyncio
from functools import partial
import http.server
import math
from pathlib import Path
import struct
import sys
import threading
import wave

from playwright.async_api import async_playwright

HERE = Path(__file__).parent
FRONT = HERE.parents[1] / "custom_components" / "sip_homepbx" / "frontend"
TONE = HERE / "tone.wav"
failed = []


def check(name, good):
    print("ok    " if good else "FEHLER", name)
    if not good:
        failed.append(name)


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def translate_path(self, path):
        path = path.split("?")[0]
        if path == "/card.js":
            return str(FRONT / "sip-homepbx-card.js")
        if path.startswith("/sip_homepbx/"):
            return str(FRONT / Path(path).name)
        return str(HERE / Path(path).name)

    def do_GET(self):
        # Zum Spulen braucht der Browser Teilabrufe
        wanted = self.headers.get("Range")
        if not self.path.startswith("/tone.wav") or not wanted:
            return super().do_GET()
        data = TONE.read_bytes()
        first, _, last = wanted.removeprefix("bytes=").partition("-")
        first, last = int(first), int(last or len(data) - 1)
        self.send_response(206)
        self.send_header("Content-Type", "audio/wav")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", f"bytes {first}-{last}/{len(data)}")
        self.send_header("Content-Length", str(last - first + 1))
        self.end_headers()
        self.wfile.write(data[first : last + 1])


# fmt: off
async def main(port):
  async with async_playwright() as p:
    b=await p.chromium.launch(channel='chrome',args=['--no-sandbox','--no-proxy-server','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream','--autoplay-policy=no-user-gesture-required'])
    c=await b.new_context(viewport={'width':442,'height':960},has_touch=True)
    g=await c.new_page(); g.on('pageerror',lambda e:check(f'Seitenfehler {e}',False))
    await g.goto(f'http://localhost:{port}/page.html'); await g.wait_for_function('window.READY'); await g.wait_for_timeout(600)
    L=lambda s:g.locator('sip-homepbx-card').locator(s)
    ev=g.evaluate; W=g.wait_for_timeout
    async def tap(s):
      r=await ev("s=>{const e=SR(s);if(!e)return null;e.scrollIntoView({block:'center'});const r=e.getBoundingClientRect();return[r.x+r.width/2,r.y+r.height/2]}",s)
      assert r, s
      await g.mouse.click(*r); await W(120)
    async def hold(s,ms):
      r=await ev("s=>{const r=SR(s).getBoundingClientRect();return[r.x+r.width/2,r.y+r.height/2]}",s); await g.mouse.move(*r); await g.mouse.down(); await W(ms); await g.mouse.up(); await W(80)
    # Menü
    await tap('#mb'); check('Menü offen',await ev("!SR('#menu').hidden")); await g.mouse.click(30,930); await W(100); check('Menü zu bei Tipp daneben',await ev("SR('#menu').hidden"))
    # Filter
    await tap('[data-a=filter][data-v=verpasst]'); check('Filter verpasst',await ev("[...c.shadowRoot.querySelectorAll('.row')].every(r=>r.classList.contains('mis'))&&c.shadowRoot.querySelectorAll('.row').length==3"))
    await tap('[data-a=filter][data-v=""]')
    await ev("[...c.shadowRoot.querySelectorAll('.row')].find(r=>r.textContent.includes('Unbekannt')).querySelector('.rm').click()"); 
    check('Unbekannt nur Löschen',await ev("(()=>{const r=[...c.shadowRoot.querySelectorAll('.row')].find(r=>r.textContent.includes('Unbekannt'));return r.querySelectorAll('.ac button').length==1&&!r.querySelector('.cb')})()"))
    await tap('[data-a=more]'); check('Mehr anzeigen',await ev("c.shadowRoot.querySelectorAll('.row').length")>15)
    # Suche
    await L('#q').fill('ozgur'); await W(100); check('Suche ohne Umlaut',await ev("SR('#main').textContent.includes('Özgür')")); await L('#q').fill('030 23125 23'); await W(100); check('Suche Nummer',await ev("SR('#main').textContent.includes('Praxis')")); await L('#q').fill('zzz'); check('Kein Treffer',await ev("SR('#main').textContent.includes('Nichts gefunden')")); await ev("setS('sensor.a',0,{})"); check('Suche behält Fokus',await ev("c.shadowRoot.activeElement.id=='q'")); await tap('#sx'); check('Suche geleert',await ev("SR('#main').textContent.includes('Heute')"))
    # Wähltasten
    await tap('[data-a=view][data-v=dial]')
    for k in '26': await tap(f'[data-k="{k}"]')
    check('Vorschlag über Buchstaben (26=AN)',await ev("SR('#sug').textContent.includes('Anna')"))
    await hold('#pdel',650); check('Löschen lang',await ev("c._num==''")); await hold('[data-k="0"]',650); check('0 lang = +',await ev("c._num=='+'")); await hold('[data-k="0"]',60); check('0 kurz',await ev("c._num=='+0'"))
    await tap('#pdel'); check('Löschen kurz',await ev("c._num=='+'")); await tap('#pdel'); await tap('#pgo'); check('Leer wählt nicht',await ev("CALLS.length==0"))
    y1=await ev("SR('[data-k=\"5\"]').getBoundingClientRect().top"); await tap('[data-k="5"]'); await tap('[data-k="6"]'); check('Tasten springen nicht',y1==await ev("SR('[data-k=\"5\"]').getBoundingClientRect().top"))
    await L('#pnum').click(); await g.keyboard.press('End'); await g.keyboard.type('78'); await ev("setS('sensor.a',1)"); await W(60); await g.keyboard.type('9'); check('Tastatur + HA-Änderung',await ev("c._num")=='56789'); await ev("setS('sensor.a',0)")
    # über Nebenstelle 20
    await tap('[data-a=via][data-v="20"]'); check('gemerkt',await ev("localStorage.sip_homepbx_via=='20'")); await ev("c._num='03023125014';c._numChanged()"); await tap('#pgo')
    check('Dienst',await ev("JSON.stringify(CALLS.at(-1))")=='["sip_homepbx","call",{"extension":"20","number":"03023125014"}]'); check('Ansicht offen',await ev("SR('#ph').open"))
    C="{gespraech:{phase:'%s',richtung:'ausgehend',nummer:'03023125014',seit:%s,name:'Anna Beispiel'}}"
    await ev("setS('sensor.n20','in_call',"+C%('klingelt','null')+")"); await W(100); await ev("SR('#pst').textContent"); await W(350);
    await ev("setS('sensor.n20','in_call',"+C%('waehlt','null')+")"); await W(100); await ev("SR('#ph').innerText")
    await ev("setS('sensor.n20','in_call',"+C%('verbunden',"new Date(Date.now()-134000).toISOString()")+")"); await W(1200); await ev("SR('#pst').textContent")
    await tap('#pmin'); await tap('[data-a=view][data-v=start]'); await W(300); check('Ansicht zu, Leiste da',await ev("!SR('#ph').open&&!!SR('.live')")); t1=await ev("SR('[data-live]').textContent"); await W(1200); check('Leiste zählt',t1!=await ev("SR('[data-live]').textContent"))
    await tap('[data-a=showcall]'); check('wieder offen',await ev("SR('#ph').open")); await tap('#pend'); check('Auflegen',await ev("CALLS.at(-1)[1]")=='hangup'); await ev("setS('sensor.n20','idle',{gespraech:undefined})"); await W(100); await ev("SR('#pst').textContent"); await W(2500); check('schliesst selbst',await ev("!SR('#ph').open"))
    # Fehler
    await ev("window.FAIL=1;c._startCall('110x')"); await W(300); check('Fehler schliesst Ansicht',await ev("!SR('#ph').open")); await ev("window.FAIL=0")
    await ev("setS('sensor.n20','offline')"); check('offline -> Ausweich',await ev("c._via()=='here'")); await ev("setS('sensor.n20','idle')"); check('Wahl bleibt',await ev("c._via()=='20'"))
    # Kontakte
    await tap('[data-a=view][data-v=cons]'); await tap('[data-a=row]'); await tap('[data-a=k-edit]'); await ev("SR('#f1').value='030 23125 015'"); await tap('#dok'); check('Bearbeiten',[x[1] for x in await ev("CALLS.slice(-2)")]==['phonebook_set','phonebook_remove'])
    n=await ev("CALLS.length"); await tap('[data-a=k-del]'); await tap('#cno'); check('Löschen abgebrochen',n==await ev("CALLS.length")); await tap('[data-a=k-del]'); await tap('#cok'); check('Löschen',await ev("CALLS.at(-1)[1]")=='phonebook_remove')
    # Anrufbeantworter
    await tap('[data-a=view][data-v=msgs]'); await tap('[data-a=play]'); await W(1500); t=await ev("[c._aud.paused,c._aud.currentTime]"); check('spielt',not t[0] and t[1]>.8)
    await ev("setS('sensor.a',1)"); await W(700); t2=await ev("[c._aud.paused,c._aud.currentTime,SR('.pl span').textContent]"); check('läuft bei HA-Änderung weiter',not t2[0] and t2[1]>t[1]); print('   ',t2);
    r=await ev("(()=>{const r=SR('input[type=range]').getBoundingClientRect();return[r.x,r.y+r.height/2,r.width]})()"); await g.mouse.click(r[0]+r[2]/2,r[1]); await W(300); check('Spulen',10<await ev("c._aud.currentTime")<14); await tap('[data-a=play]'); check('Pause',await ev("c._aud.paused"))
    await tap('[data-a=play]'); await tap('[data-a=view][data-v=start]'); check('läuft bei Seitenwechsel weiter',await ev("!c._aud.paused")); await tap('[data-a=view][data-v=msgs]'); await tap('[data-a=delmsg]'); await tap('#cok'); check('Löschen stoppt',await ev("c._aud===null&&CALLS.at(-1)[1]=='voicemail_delete'"))
    # Einstellungen
    await tap('#mb'); await tap('[data-a=m-bl]'); await W(300); check('Sperrliste angesprungen',await ev("Math.abs(SR('#s-bl').getBoundingClientRect().top)<700")); await tap('[data-a=unblock]'); check('Freigeben',await ev("CALLS.at(-1)[1]")=='block_remove')
    await ev("SR('[data-id=\"switch.f\"]').click()"); await W(100); check('Schalter',await ev("CALLS.at(-1)[2].entity_id=='switch.f'&&SR('[data-id=\"switch.f\"]').checked"))
    await tap('[data-a=edit][data-v=voicemail_text]'); check('Text mit Sonderzeichen',await ev("SR('#f0').value")=='Hallo & <b>'); await tap('#dok'); check('Textdienst',(await ev("CALLS.at(-1)"))[:2]==['text','set_value'])
    await tap('[data-a=delext]'); await ev("SR('#f0').value='99'"); await tap('#dok'); await W(300); n=await ev("CALLS.length"); await tap('#cno'); await W(200); check('Nebenstelle nicht gelöscht',n==await ev("CALLS.length"))
    await ev("SR('#dlg').open&&SR('#dlg').click()"); await tap('[data-a=mictest]'); check('Mikrofontest',await ev("SR('#dlg').open")); await tap('#mno')
    await tap('#back button'); check('Zurück',await ev("c._view=='start'")); 
    await tap('#mb'); await tap('[data-a=m-clearlog]'); check('Arten',await ev("SR('.box').querySelectorAll('[data-k]').length")==5); await tap('[data-k=missed]'); await tap('#cok'); check('Anrufliste',(await ev("CALLS.at(-1)"))[2]=={'type':'missed','confirm':True})
    await tap('#mb'); await tap('[data-a=m-announce]'); check('Ansage',await ev("SR('.box h3').textContent")=='Ansage sprechen'); await tap('#dno')
    # Störungen
    await ev("setS('switch.allow_emergency','off');setS('binary_sensor.t','off')"); await W(200); check('Warnungen',await ev("SR('#main').textContent.includes('Notruf gesperrt')&&SR('#main').textContent.includes('Anschluss gestört')")); await ev("setS('binary_sensor.v','off')"); await W(200); check('Anlage weg',await ev("SR('#main').textContent.includes('Anlage nicht erreichbar')&&SR('.cb').disabled"))
    # unsicher + App-Weg
    await ev("setS('binary_sensor.v','on');c._secure=()=>false;c._viaSel='here';window.open=u=>{window.U=u}"); await ev("c._startCall('030 1')"); await ev("U"); check('Ansicht bleibt zu',await ev("!SR('#ph').open"))
    # Englisch, und ohne Rechte zum Verwalten
    h=await c.new_page(); await h.goto(f'http://localhost:{port}/page.html?l=en&a=0'); await h.wait_for_function('window.READY'); await h.wait_for_timeout(700)
    await h.evaluate("c._go('set')"); text=await h.evaluate("SR('#main').innerText"); check('Englisch','Call forwarding' in text and 'Rufumleitung' not in text); check('Verwalten nur für Administratoren',await h.evaluate("!SR('[data-a=addext]')&&!SR('[data-a=delext]')&&!SR('[data-a=qr]')&&!!SR('[data-a=toggle]')"))
    await b.close()
# fmt: on


with wave.open(str(TONE), "w") as out:
    out.setparams((1, 2, 8000, 0, "NONE", ""))
    out.writeframes(b"".join(struct.pack("<h", int(3000 * math.sin(i / 5))) for i in range(8000 * 24)))
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler))
threading.Thread(target=server.serve_forever, daemon=True).start()
asyncio.run(main(server.server_port))
TONE.unlink()
sys.exit(f"{len(failed)} Fehler: {failed}" if failed else 0)
