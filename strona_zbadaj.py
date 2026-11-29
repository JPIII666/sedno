"""Zbadane newsy na stronie: zakładka „Zbadaj news” (formularz) i sekcja na stronie głównej.

Zbadany news zostaje zapamiętany (dane/badania/*.json, zapisuje badaj.py). Gdy ktoś wklei ten sam
link, tekst albo tytuł, formularz od razu odsyła do gotowego wyniku na stronie głównej, bez ponownego badania.
Na razie formularz jest makietą: nowy news nie jest jeszcze wysyłany do AI. Po podłączeniu API
badanie będzie ruszać samo, a wynik trafi w to samo miejsce.
"""
import datetime as dt
import json
import os
from html import escape as e

import badaj
import ustawienia as U

PLIK_DEMO = os.path.join(U.KATALOG, "dane", "zbadane_demo.json")
NAZWY = {"potwierdzone": ("ok", "Potwierdzone"), "podają też inne media": ("rep", "Podają też inne media"),
         "podaje też to samo źródło lub przedruk": ("rep", "Tylko ten sam właściciel albo przedruk"),
         "tylko w tym artykule": ("one", "Tylko w tym artykule")}

CSS = """
.zb-form{display:flex;flex-direction:column;gap:14px;max-width:720px}
.zb-form label{font-size:0.8125rem;font-weight:600;color:var(--ink-2);display:block;margin-bottom:6px}
.zb-form input,.zb-form textarea{width:100%;box-sizing:border-box;font:inherit;font-size:1rem;padding:10px 14px;border-radius:12px;
  border:1px solid var(--ink-3);background:var(--surface);color:var(--ink)}
.zb-form textarea{min-height:120px;resize:vertical}
.cta{align-self:flex-start;background:var(--ink);color:var(--bg);font:600 1rem/1 var(--f-body);padding:14px 24px;border-radius:999px;border:1px solid transparent;cursor:pointer}
.cta:hover{opacity:.9}
.zb-msg{color:var(--dis);font-size:0.875rem;margin:0}
.zb-wynik{margin-top:16px}
.zb-wynik[hidden]{display:none}
.zb-sekcja{padding-block:32px 8px}
.zb-sekcja>h2{margin:0 0 6px;font:700 1.5rem/1.2 var(--f-head)}
.zb-sekcja>p{margin:0 0 16px;color:var(--ink-2)}
.zb-karta{scroll-margin-top:90px;margin-bottom:20px}
.zb-karta:target{outline:3px solid var(--accent);outline-offset:3px}
.zb-head{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:baseline;justify-content:space-between;margin-bottom:16px}
.zb-head h3{margin:0;font:700 1.3125rem/1.22 var(--f-head)}
.zb-src{font-size:0.875rem;color:var(--ink-2)}
.i-one{background:var(--surface-2);color:var(--ink-3)}
.fact .kto{display:block;font-size:0.8125rem;color:var(--ink-3);margin-top:4px}
.zb-media{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:6px;font-size:0.875rem}
.zb-media a{color:var(--ink)}
.zb-media small{color:var(--ink-3)}
.zb-op{margin:0;padding-left:18px;color:var(--ink-2);font-size:0.9375rem}
.zb-grid{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:20px}
.zb-grid h4{margin:0 0 10px;font:600 1rem/1.3 var(--f-head)}
@media (max-width:820px){.zb-grid{grid-template-columns:1fr}}
"""


def zbadane():
    """Zbadane newsy, najnowsze pierwsze. Dopóki nie ma żadnego, jeden fikcyjny przykład."""
    lista = [r for r in badaj.wczytaj_zbadane() if r.get("z_ai")]
    if not lista and os.path.exists(PLIK_DEMO):
        with open(PLIK_DEMO, encoding="utf-8") as f:
            lista = [dict(json.load(f), id="przyklad", przyklad=True)]
    return lista


def _ocena(z):
    if z.get("spoza_bazy"):
        return "spoza naszej bazy"
    if z.get("wynik") is None:
        return "bez oceny"
    return f"{z['wynik']:g}/100".replace(".", ",")


def _ile_mediow(n):
    return "1 inne medium" if n == 1 else f"{n} inne media"


def karta(r, ikony):
    fakty = []
    for t in r["twierdzenia"]:
        k, nazwa = NAZWY.get(t["status"], ("rep", t["status"]))
        inne = len([n for n in t["artykuly"] if n != 1])
        kto = nazwa + (f" · {_ile_mediow(inne)}" if inne else "")
        fakty.append(f'<li class="fact {"ok" if k == "ok" else "rep"}"><span class="ico i-{k}" aria-hidden="true">{ikony["ok" if k == "ok" else "rep"]}</span>'
                     f'<div><p><span class="vh">{nazwa}: </span>{e(t["tresc"])}</p><span class="kto">{e(kto)}</span></div></li>')
    for s in r.get("sprzecznosci", []):
        wersje = "".join(f'<div class="version">{e(w["tresc"])} <span class="kto">{e(_ile_mediow(len(w["artykuly"])).replace("inne ", ""))}</span></div>'
                         for w in s["wersje"])
        fakty.append(f'<li class="fact dis"><span class="ico i-dis" aria-hidden="true">{ikony["dis"]}</span>'
                     f'<div><p><strong>Sporne:</strong> {e(s["czego_dotyczy"])}</p><div class="versions">{wersje}</div></div></li>')
    if r.get("bez_faktow"):
        fakty = [f'<li class="fact rep"><span class="ico i-one" aria-hidden="true">{ikony["rep"]}</span><div><p>Brak faktów do sprawdzenia: '
                 f'to opinia albo ocena.</p></div></li>']
    opinie = "".join(f"<li>{e(o)}</li>" for o in r.get("opinie", [])) or "<li>Brak.</li>"
    media = "".join(f'<li><a href="{e(a["link"])}" rel="noopener">{e(a["tytul"])}</a><br><small>{e(a["zrodlo"]["nazwa"])} · {_ocena(a["zrodlo"])}</small></li>'
                    for a in r["artykuly"] if a.get("dotyczy") is not False) or "<li>Nie znaleźliśmy tej historii w innych mediach.</li>"
    zrodlo = f'<a href="{e(r["link"])}" rel="noopener">{e(r["zrodlo"]["nazwa"])}</a>' if r.get("link") else e(r["zrodlo"]["nazwa"])
    przyklad = '<div class="notice" style="margin-bottom:16px">Przykład na fikcyjnych danych.</div>' if r.get("przyklad") else ""
    return (f'<article id="zb-{e(r["id"])}" class="story zb-karta">{przyklad}'
            f'<div class="zb-head"><h3>{e(r["tytul"])}</h3><span class="zb-src">Źródło: <strong>{zrodlo}</strong> · {_ocena(r["zrodlo"])} · zbadane {e(r["data"])}</span></div>'
            f'<div class="zb-grid"><div><h4>Fakty z tego newsa</h4><ul class="facts">{"".join(fakty)}</ul></div>'
            f'<div><h4>Opinie i oceny</h4><ul class="zb-op">{opinie}</ul>'
            f'<h4 style="margin-top:20px">Ta sama historia w innych mediach</h4><ul class="zb-media">{media}</ul></div></div></article>')


def sekcja_glowna(ikony):
    """Sekcja „Zbadane newsy” na stronie głównej."""
    lista = zbadane()
    if not lista:
        return ""
    return (f'<style>{CSS}</style><section class="zb-sekcja" id="zbadane" aria-labelledby="zbadane-h">'
            '<h2 id="zbadane-h">Zbadane newsy</h2><p>Newsy wklejone przez czytelników. Każdy badamy raz, '
            'potem każdy, kto wklei ten sam, trafia tutaj. <a href="zbadaj.html">Zbadaj news</a></p>'
            + "".join(karta(r, ikony) for r in lista) + "</section>")


JS = """<script>
var ZB=%s,STOP=new Set(ZB.stop);
function zbRdzenie(t){return new Set((t.toLowerCase().match(/[a-ząćęłńóśźż0-9]+/g)||[]).filter(function(s){return s.length>=4&&!STOP.has(s)}).map(function(s){return s.slice(0,6)}))}
function zbHistoria(t){var m=zbRdzenie(t);if(m.size<ZB.min)return null;
 for(var i=0;i<ZB.historie.length;i++){var h=ZB.historie[i][1];for(var j=0;j<h.length;j++){var w=0;h[j].forEach(function(s){if(m.has(s))w++});
  if(w>=ZB.min&&w>=ZB.prog*Math.min(m.size,h[j].length))return ZB.historie[i][0]}}return null}
function zbTekst(t,n){return t.toLowerCase().replace(/[^\\p{L}\\p{N}]+/gu,' ').trim().slice(0,n||200)}
function zbLink(l){l=l.trim();if(!l)return'';if(l.indexOf('://')<0)l='https://'+l;try{var u=new URL(l)}catch(x){return''}
 var h=u.hostname.toLowerCase().replace(/^www\\./,''),p;try{p=decodeURIComponent(u.pathname)}catch(x){p=u.pathname}return h+p.replace(/\\/+$/,'')}
document.getElementById('zb').addEventListener('submit',function(ev){ev.preventDefault();
 var l=document.getElementById('zb-link').value,t=document.getElementById('zb-tekst').value.trim(),m=document.getElementById('zb-msg'),w=document.getElementById('zb-wynik');
 if(!l.trim()&&!t){m.hidden=false;w.hidden=true;document.getElementById('zb-link').focus();return}
 m.hidden=true;var k=[],pierwsza=t.split('\\n')[0];
 if(zbLink(l))k.push('l:'+zbLink(l));if(zbTekst(t).length>=40)k.push('t:'+zbTekst(t));if(zbTekst(pierwsza).length>=20)k.push('h:'+zbTekst(pierwsza));
 for(var i=0;i<k.length;i++){if(ZB.klucze[k[i]]){location.href='index.html#zb-'+ZB.klucze[k[i]];return}}
 var h=pierwsza&&zbHistoria(pierwsza);if(h){location.href='index.html#zb-'+h;return}
 w.hidden=false;w.focus();});
</script>"""


def tresc(ikony):
    lista = zbadane()
    indeks = {k: r["id"] for r in reversed(lista) for k in r.get("klucze", [])}
    # ta sama historia z innego medium: rdzenie słów tytułów (reguła jak w badaj.ta_sama_historia)
    granica = (dt.date.today() - dt.timedelta(days=badaj.DNI_HISTORII)).isoformat()
    historie = [[r["id"], [sorted(badaj.rdzenie(t)) for t in badaj.tytuly_historii(r)]]
                for r in lista if r.get("przyklad") or r.get("data", "") >= granica]
    stale = {"stop": sorted(badaj.grupuj.STOP), "prog": badaj.PROG_TEJ_SAMEJ_HISTORII, "min": badaj.MIN_WSPOLNYCH_TEMATU}
    przyklad = next((r for r in lista if r.get("przyklad")), None)
    podpowiedz = (f' Żeby zobaczyć, jak działa odesłanie, wklej przykładowy link: <code>{e(przyklad["link"])}</code>.'
                  if przyklad else "")
    return (
        f"<style>{CSS}</style>"
        '<section class="intro"><div><div class="date">Zbadaj news</div><h1>Sprawdź jeden konkretny news</h1>'
        "<p>Wklej link albo tekst. Rozłożymy news na fakty i opinie, znajdziemy tę samą historię w innych mediach "
        "i pokażemy, kto jeszcze podaje każdy fakt.</p></div></section>"
        '<div class="doc-body"><section class="block"><h2>Wklej news</h2>'
        '<form id="zb" class="zb-form" novalidate>'
        '<div><label for="zb-link">Link do artykułu</label><input id="zb-link" type="url" inputmode="url" autocomplete="off" placeholder="https://"></div>'
        '<div><label for="zb-tekst">albo tekst newsa</label><textarea id="zb-tekst" placeholder="Wklej tytuł i treść"></textarea></div>'
        '<p id="zb-msg" class="zb-msg" role="alert" hidden>Podaj link albo wklej tekst.</p>'
        '<button class="cta" type="submit">Zbadaj</button></form>'
        '<div id="zb-wynik" class="notice zb-wynik" tabindex="-1" role="status" hidden>Ten news nie był jeszcze badany. '
        'Wkrótce badanie ruszy tutaj samo, a wynik trafi na stronę główną, do sekcji „Zbadane newsy”. '
        '<a href="index.html#zbadane">Zobacz zbadane newsy</a></div>'
        f'<p class="note">Każdą historię badamy tylko raz. Gdy ktoś wklei ten sam news albo tę samą historię z innego medium, od razu zobaczy gotowy wynik.{podpowiedz}</p>'
        "</section></div>" + JS % json.dumps({"klucze": indeks, "historie": historie, **stale}, ensure_ascii=False).replace("</", "<\\/"))
