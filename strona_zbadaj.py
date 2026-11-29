"""Podstrona „Zbadaj news” (makieta). Formularz pokazuje przykładowy raport.

Na razie nic nie jest wysyłane. Po podłączeniu AI formularz będzie uruchamiał badaj.py,
a raport w tym samym układzie wypełnią prawdziwe dane.
"""
from html import escape as e

# Przykład poglądowy, dane fikcyjne
PRZYKLAD = {
    "tytul": "Rząd przyjął projekt ustawy o podwyżce płacy minimalnej od lipca",
    "zrodlo": "Przykładowy portal", "ocena": "68/100",
    "fakty": [
        ("ok", "Rada Ministrów przyjęła projekt ustawy o minimalnym wynagrodzeniu.", "4 media, 3 niezależnych właścicieli"),
        ("ok", "Projekt zakłada płacę minimalną 5 120 zł brutto od 1 lipca.", "3 media, 3 niezależnych właścicieli"),
        ("rep", "Projekt trafi do Sejmu w przyszłym tygodniu.", "1 inne medium"),
        ("one", "Z podwyżki skorzysta ok. 3,6 mln osób.", ""),
    ],
    "sporne": ("Kiedy podwyżka ma wejść w życie", [("1 lipca", "3 media"), ("1 sierpnia", "1 medium")]),
    "opinie": ["„To najodważniejsza decyzja tego rządu.”", "„Firmy nie udźwigną takiego wzrostu kosztów.”"],
    "media": [("Media A", "85/100"), ("Media B", "72,5/100"), ("Media C", "60/100"), ("Media D", "brak oceny")],
}

CSS = """
.zb-form{display:flex;flex-direction:column;gap:14px;max-width:720px}
.zb-form label{font-size:0.8125rem;font-weight:600;color:var(--ink-2);display:block;margin-bottom:6px}
.zb-form input,.zb-form textarea{width:100%;box-sizing:border-box;font:inherit;font-size:1rem;padding:10px 14px;border-radius:12px;
  border:1px solid var(--ink-3);background:var(--surface);color:var(--ink)}
.zb-form textarea{min-height:120px;resize:vertical}
.cta{align-self:flex-start;background:var(--ink);color:var(--bg);font:600 1rem/1 var(--f-body);padding:14px 24px;border-radius:999px;border:1px solid transparent;cursor:pointer}
.cta:hover{opacity:.9}
.zb-msg{color:var(--dis);font-size:0.875rem;margin:0}
.zb-head{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:baseline;justify-content:space-between;margin-bottom:16px}
.zb-head h2{margin:0}
.zb-src{font-size:0.875rem;color:var(--ink-2)}
.i-one{background:var(--surface-2);color:var(--ink-3)}
.fact .kto{display:block;font-size:0.8125rem;color:var(--ink-3);margin-top:4px}
.zb-media{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:8px}
.zb-media li{background:var(--surface-2);border-radius:999px;padding:6px 12px;font-size:0.8125rem;color:var(--ink-2)}
.zb-op{margin:0;padding-left:18px;color:var(--ink-2);font-size:0.9375rem}
.zb-grid{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:20px}
@media (max-width:820px){.zb-grid{grid-template-columns:1fr}}
"""

JS = """<script>
document.getElementById('zb').addEventListener('submit',function(ev){ev.preventDefault();
var l=document.getElementById('zb-link').value.trim(),t=document.getElementById('zb-tekst').value.trim(),m=document.getElementById('zb-msg');
if(!l&&!t){m.hidden=false;document.getElementById('zb-link').focus();return}
m.hidden=true;var r=document.getElementById('raport');r.hidden=false;r.focus();r.scrollIntoView({behavior:'smooth',block:'start'});});
</script>"""


def tresc(ikony):
    p = PRZYKLAD
    nazwy = {"ok": "Potwierdzone", "rep": "Podają też inne media", "one": "Tylko w tym artykule"}
    fakty = "".join(
        f'<li class="fact {k if k != "one" else "rep"}"><span class="ico i-{k}" aria-hidden="true">{ikony["ok" if k == "ok" else "rep"]}</span>'
        f'<div><p><span class="vh">{nazwy[k]}: </span>{e(t)}</p><span class="kto">{nazwy[k]}{" · " + e(kto) if kto else ""}</span></div></li>'
        for k, t, kto in p["fakty"])
    czego, wersje = p["sporne"]
    fakty += (f'<li class="fact dis"><span class="ico i-dis" aria-hidden="true">{ikony["dis"]}</span><div><p><strong>Sporne:</strong> {e(czego)}</p>'
              '<div class="versions">' + "".join(f'<div class="version">{e(w)} <span class="kto">{e(ile)}</span></div>' for w, ile in wersje)
              + "</div></div></li>")
    media = "".join(f"<li>{e(n)} · {e(o)}</li>" for n, o in p["media"])
    opinie = "".join(f"<li>{e(o)}</li>" for o in p["opinie"])
    return (
        f"<style>{CSS}</style>"
        '<section class="intro"><div><div class="date">Zbadaj news</div><h1>Sprawdź jeden konkretny news</h1>'
        "<p>Wklej link albo tekst. Rozłożymy news na fakty i opinie, znajdziemy tę samą historię w innych mediach "
        "i pokażemy, kto jeszcze podaje każdy fakt.</p></div></section>"
        '<div class="doc-body">'
        '<section class="block"><h2>Wklej news</h2>'
        '<form id="zb" class="zb-form" novalidate>'
        '<div><label for="zb-link">Link do artykułu</label><input id="zb-link" type="url" inputmode="url" autocomplete="off" placeholder="https://"></div>'
        '<div><label for="zb-tekst">albo tekst newsa</label><textarea id="zb-tekst" placeholder="Wklej tytuł i treść"></textarea></div>'
        '<p id="zb-msg" class="zb-msg" role="alert" hidden>Podaj link albo wklej tekst.</p>'
        '<button class="cta" type="submit">Zbadaj</button></form></section>'
        '<section id="raport" class="block" tabindex="-1" hidden aria-labelledby="raport-h">'
        '<div class="notice" style="margin-bottom:16px">Wersja poglądowa: tak będzie wyglądał raport. Poniżej przykład na fikcyjnych danych.</div>'
        f'<div class="zb-head"><h2 id="raport-h">{e(p["tytul"])}</h2><span class="zb-src">Źródło: <strong>{e(p["zrodlo"])}</strong> · rzetelność {e(p["ocena"])}</span></div>'
        '<div class="zb-grid">'
        f'<div><h3>Fakty z tego newsa</h3><ul class="facts">{fakty}</ul></div>'
        f'<div><h3>Opinie i oceny</h3><ul class="zb-op">{opinie}</ul>'
        f'<h3 style="margin-top:20px">Ta sama historia w innych mediach</h3><ul class="zb-media">{media}</ul></div>'
        "</div>"
        '<p class="note">„Potwierdzone” znaczy: podaje to źródło z oceną 80+ i drugie, niezależne, z oceną 60+. '
        "Status mówi, kto jeszcze podaje fakt, a nie wyrokuje, czy to prawda.</p>"
        "</section></div>" + JS)
