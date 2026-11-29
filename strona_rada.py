"""Podstrona "Rada": protokoły rady nadzorczej, spory i zdania odrębne.

Pokazuje prawdziwe protokoły z dane/rada/. Gdy ich nie ma, pokazuje przykład
na fikcyjnym medium (dane/rada_demo.json), wyraźnie oznaczony.
"""
import html
import json
import os

import kryteria as K
import rada
import ustawienia as U

e = html.escape

CSS = """
/* Rada nadzorcza */
.council{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,12.5rem),1fr));gap:10px}
.council .card h3{font-size:0.9375rem}.council .card small{display:block;font:600 0.6875rem/1.4 var(--f-mono);color:var(--accent);margin-bottom:6px;text-transform:uppercase;letter-spacing:.06em}
.tags{display:inline-flex;flex-wrap:wrap;gap:4px;vertical-align:middle;margin:2px 0 8px}
.voice .tags,.dissent .tags{margin:0 4px 0 2px}
.tag{font:600 0.6875rem/1 var(--f-mono);padding:3px 6px;border-radius:5px;background:var(--surface);color:var(--ink-3);border:1px solid var(--line);white-space:nowrap}
.verdict{display:flex;flex-wrap:wrap;align-items:center;gap:10px 16px;margin:4px 0 18px}
.verdict .num{font:800 2.75rem/1 var(--f-head);letter-spacing:-.02em}
.verdict .num.hi{color:var(--ok)}.verdict .num.mid{color:var(--rep)}.verdict .num.lo{color:var(--dis)}
.verdict .num small{font-size:1.125rem;color:var(--ink-3);font-weight:600}
.verdict .sub{font-size:0.84375rem;color:var(--ink-2)}
.grade{font:600 0.8125rem/1 var(--f-mono);padding:5px 8px;border-radius:7px;background:var(--surface-2);white-space:nowrap}
.g1{color:var(--ok)}.g05{color:var(--rep)}.g0{color:var(--dis)}.gb{color:var(--ink-3)}
.ev{display:inline-block;font:600 0.71875rem/1 var(--f-mono);padding:4px 6px;border-radius:6px;background:var(--surface-2);color:var(--ink-2);text-decoration:none;margin:0 4px 4px 0}
a.ev:hover{color:var(--ink);box-shadow:inset 0 0 0 1px var(--line)}
td.why{color:var(--ink-2);font-size:0.84375rem;min-width:240px}
td.why small{display:block;color:var(--ink-3);font-size:0.75rem;margin-top:4px}
.disputes{display:flex;flex-direction:column;gap:12px;margin-top:16px}
.dispute{background:var(--surface-2);border-radius:14px;padding:16px 18px}
.dispute h3{margin:0 0 10px;font:700 1rem/1.3 var(--f-head)}
.voice{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 12px;padding:10px 0;border-top:1px solid var(--line);font-size:0.875rem}
.voice:first-of-type{border-top:0;padding-top:0}
.voice b{font-weight:600}.voice p{grid-column:1/-1;margin:0;color:var(--ink-2)}
.voice.chair{background:var(--surface);border-radius:10px;padding:10px 12px;border-top:0;margin-top:6px}
.dissent{border-left:3px solid var(--rep);padding:12px 16px;background:var(--surface-2);border-radius:0 12px 12px 0;font-size:0.875rem}
.dissent+.dissent{margin-top:10px}
.dissent .who{font-weight:600}.dissent p{margin:6px 0 0;color:var(--ink-2)}
.block h3.sec{margin:26px 0 10px;font:700 1.125rem/1.3 var(--f-head)}
.evlist{list-style:none;margin:10px 0 0;padding:0;display:flex;flex-direction:column;gap:8px;font-size:0.84375rem;color:var(--ink-2)}
.evlist b{font-family:var(--f-mono);color:var(--ink);margin-right:6px}
"""

OCENA_TXT = {"1": ("1", "g1"), "0.5": ("0,5", "g05"), "0": ("0", "g0"), "brak": ("brak danych", "gb")}


def _l(x):
    return f"{x:g}".replace(".", ",")


def _ocena(o):
    t, k = OCENA_TXT[o]
    return f'<span class="grade {k}">{t}</span>'


def _dowody(ids, dowody):
    out = []
    for i in ids:
        d = dowody.get(i, {})
        tytul = e(d.get("opis", ""))
        if d.get("url"):
            out.append(f'<a class="ev" href="{e(d["url"])}" target="_blank" rel="noopener" title="{tytul}">{e(i)}</a>')
        else:
            out.append(f'<span class="ev" title="{tytul}">{e(i)}</span>')
    return "".join(out) or '<span class="ev">bez dowodu</span>'


CZLONKOWIE = {c["nazwa"]: c for c in rada.SKLAD}


def _tagi(c):
    out = f'<span class="tag">{e(c["temperament"])}</span>'
    if c.get("sympatie"):
        out += f'<span class="tag">sympatie {e(c["sympatie"])}</span>'
    return out


def _kto(nazwa):
    """Imię członka z jawnym temperamentem i sympatiami."""
    c = CZLONKOWIE.get(nazwa)
    return e(nazwa) + (f' <span class="tags">{_tagi(c)}</span>' if c else "")


def _protokol(p):
    dowody = {d["id"]: d for d in p["dowody"]}
    k = {w["klucz"]: w for w in p["kryteria"]}
    poziom = "hi" if p["wynik"] >= U.PROG_WYSOKI else "mid" if p["wynik"] >= U.PROG_UMIARKOWANY else "lo"
    niepelna = (f'<span class="pill p-rep">Wynik niepełny: po uzupełnieniu braków od {_l(p["zakres"][0])} do {_l(p["zakres"][1])}</span>'
                if p["niepelna"] else "")
    model = "przykład" if p["tryb"] == "demo" else e(p["model"])
    glowa = (f'<h2>{e(p["nazwa"])}</h2><div class="verdict"><span class="num {poziom}">{_l(p["wynik"])}<small>/100</small></span>'
             f'{niepelna}<span class="sub">Obrady {e(p["data"])} · model {model} · {p["teczka"]["dowodow"]} dowodów w teczce · '
             f'zdań odrębnych: {len(p["zdania_odrebne"])}</span></div>')

    wiersze, grupa = [], None
    for w in p["kryteria"]:
        if w["grupa"] != grupa:
            grupa = w["grupa"]
            wiersze.append(f'<tr class="grp"><td colspan="5">{e(grupa)}</td></tr>')
        spor = ' <span class="pill p-dis">spór</span>' if w["sprzeciwy"] else ""
        uwaga = f'<small>{e(w["uwaga_kodu"])}</small>' if w.get("uwaga_kodu") else ""
        uzas = w["decyzja"]["uzasadnienie"] if w.get("decyzja") else w["uzasadnienie"]
        kto = PRZEW if w.get("decyzja") else w["autor"]
        dow = w["decyzja"]["dowody"] if w.get("decyzja") else w["dowody"]
        wiersze.append(f'<tr><th scope="row">{e(w["nazwa"])}{spor}</th><td class="w">{w["waga"]}</td><td>{_ocena(w["ocena"])}</td>'
                       f'<td class="why">{e(uzas)}<small>{e(kto)}</small>{uwaga}</td><td>{_dowody(dow, dowody)}</td></tr>')
    tabela = (f'<div class="tablewrap" tabindex="0" role="region" aria-label="Oceny rady: {e(p["nazwa"])}"><table>'
              '<thead><tr><th scope="col">Kryterium</th><th scope="col">Waga</th><th scope="col">Ocena</th>'
              '<th scope="col">Uzasadnienie</th><th scope="col">Dowody</th></tr></thead><tbody>' + "".join(wiersze) + "</tbody></table></div>")

    spory = []
    for w in p["kryteria"]:
        if not w["sprzeciwy"]:
            continue
        glosy = [f'<div class="voice"><b>{_kto(w["autor"])} ocena pierwotna</b>{_ocena(w["ocena_pierwotna"])}'
                 f'<p>{e(w["uzasadnienie"])} {_dowody(w["dowody"], dowody)}</p></div>']
        for s in w["sprzeciwy"]:
            glosy.append(f'<div class="voice"><b>{_kto(s["autor"])} sprzeciw</b>{_ocena(s["ocena"])}'
                         f'<p>{e(s["argument"])} {_dowody(s["dowody"], dowody)}</p></div>')
        d = w["decyzja"]
        glosy.append(f'<div class="voice chair"><b>{PRZEW}: decyzja</b>{_ocena(d["ocena"])}'
                     f'<p>{e(d["uzasadnienie"])} {_dowody(d["dowody"], dowody)}</p></div>')
        spory.append(f'<div class="dispute"><h3>{e(w["nazwa"])}</h3>{"".join(glosy)}</div>')
    spory = (f'<h3 class="sec">Spory w radzie</h3><div class="disputes">{"".join(spory)}</div>' if spory
             else '<p class="note">Rada była jednomyślna: nikt nie zgłosił udokumentowanego sprzeciwu.</p>')

    odrebne = "".join(
        f'<div class="dissent"><span class="who">{_kto(z["autor"])}</span> · {e(K.KRYTERIA[z["kryterium"]][0])}: '
        f'uważa, że powinno być {_ocena(z["ocena"])}, rada przyjęła {_ocena(k[z["kryterium"]]["ocena"])}'
        f'<p>{e(z["argument"])} {_dowody(z["dowody"], dowody)}</p></div>' for z in p["zdania_odrebne"])
    odrebne = f'<h3 class="sec">Zdania odrębne</h3>{odrebne}' if odrebne else ""

    odrzucone = "".join(f'<li><b>Tura {o["tura"]}</b>{e(o["autor"])} · {e(K.KRYTERIA[o["kryterium"]][0])}: {e(o["powod"])}.'
                        f'{" „" + e(o["argument"]) + "”" if o.get("argument") else ""}</li>' for o in p["odrzucone_przez_kod"])
    odrzucone = (f'<details class="more"><summary>Odrzucone przez kod ({len(p["odrzucone_przez_kod"])})</summary>'
                 f'<ul class="evlist" role="list">{odrzucone}</ul></details>' if odrzucone else "")
    link = ' <a href="{}" target="_blank" rel="noopener">link</a>'
    teczka = "".join(f'<li><b>{e(d["id"])}</b>{e(d["opis"])}{link.format(e(d["url"])) if d["url"] else ""}</li>'
                     for d in p["dowody"])
    teczka = f'<details class="more"><summary>Teczka dowodów ({len(p["dowody"])})</summary><ul class="evlist" role="list">{teczka}</ul></details>'
    return f'<section class="block" id="{e(p["zrodlo_id"])}">{glowa}{tabela}{spory}{odrebne}' \
           f'<div style="display:flex;flex-direction:column;gap:12px;margin-top:20px">{odrzucone}{teczka}</div></section>'


PRZEW = rada.PRZEWODNICZACY


def tresc():
    protokoly = rada.wczytaj_protokoly()
    przyklad = not protokoly
    if przyklad:
        with open(os.path.join(U.KATALOG, "dane", "rada_demo.json"), encoding="utf-8") as f:
            protokoly = [json.load(f)]

    sklad = "".join(
        f'<div class="card"><small>{"przegląd wszystkich ocen" if not c["kryteria"] else ", ".join(K.KRYTERIA[k][0].lower() for k in c["kryteria"])}</small>'
        f'<h3>{e(c["nazwa"])}</h3><div class="tags">{_tagi(c)}</div><p>{e(c["nacisk"])}</p></div>' for c in rada.SKLAD)
    jak = ('<section class="block"><h2>Jak obraduje rada</h2><p>Źródło ocenia kilku agentów AI. Każdy odpowiada za inne kryteria '
           'metodologii, potem sprawdzają się nawzajem. Liczy się tylko to, co ma dowód w teczce: ocena bez dowodu staje się '
           '„brakiem danych”, a sprzeciw bez dowodu jest odrzucany. Pilnuje tego kod, nie AI.</p>'
           '<ol class="steps"><li><div><b>Ocena.</b> Czterech specjalistów niezależnie ocenia swoje kryteria na 1, 0,5 albo 0 '
           'i wskazuje dowody.</div></li><li><div><b>Przegląd.</b> Każdy czyta cudze oceny i może zgłosić sprzeciw z dowodem. '
           'Strażnik symetrii sprawdza, czy rada ocenia pracę z faktami, a nie poglądy.</div></li>'
           '<li><div><b>Decyzja.</b> Przewodniczący rozstrzyga spory na podstawie dowodów. Przegrany głos publikujemy jako '
           'zdanie odrębne. Wynik liczy wzór z metodologii.</div></li></ol>'
           '<h3 class="sec">Skład</h3><p>Członkowie różnią się temperamentem: logiczni liczą i sprawdzają dokumenty, '
           'emocjonalni czytają jak zwykły czytelnik i wyłapują straszenie czy sensację. Dwie osoby mają jawne, lekkie '
           'i przeciwne sympatie polityczne, żeby ich skrzywienia się równoważyły. Strażnik symetrii sprawdza obie, '
           'a każdy ich głos i tak musi mieć dowód.</p>'
           f'<div class="council">{sklad}</div>'
           '<p class="note">Ocena rady to propozycja. Do bazy źródeł trafia dopiero po sprawdzeniu przez człowieka.</p></section>')
    uwaga = ('<div class="notice"><span class="dot"></span><div><b>Przykład.</b> Rada nie oceniła jeszcze żadnego prawdziwego '
             'medium. Poniżej obrady nad fikcyjną Gazetą Przykładową, żeby pokazać, jak wyglądają spory i zdania odrębne.</div></div>'
             if przyklad else "")
    intro = ('<section class="intro"><div><div class="date">Rada nadzorcza</div><h1>Kto ocenia i gdzie się nie zgadza</h1>'
             '<p>Pokazujemy całe obrady: kto jak ocenił, na jakiej podstawie, kto się sprzeciwił i dlaczego. '
             'Rozbieżności nie chowamy.</p></div></section>')
    return f'<style>{CSS}</style>' + intro + uwaga + '<div class="doc-body" style="padding-bottom:56px">' + jak + \
        "".join(_protokol(p) for p in protokoly) + "</div>"
