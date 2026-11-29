"""Podstrona jednego źródła: ocena rozbita na 12 kryteriów, dowody, właściciel.

Oceny kryteriów bierze z dane/oceny_reczne.csv (id,kryterium,ocena,link,uwagi).
Wynik liczy wzór z metodologii (kryteria.py), więc zgadza się z tabelą źródeł.
"""
import csv
import html
import os

import kryteria as K
import rada
import ustawienia as U
import zgloszenia

e = html.escape
PLIK = os.path.join(U.KATALOG, "dane", "oceny_reczne.csv")

CSS = """
/* Podstrona źródła */
.back{display:inline-flex;gap:6px;align-items:center;font-size:0.84375rem;color:var(--ink-2);text-decoration:none;margin-top:24px}
.back:hover{color:var(--ink)}
.src-head{display:flex;flex-wrap:wrap;align-items:center;gap:18px 28px;justify-content:space-between;padding-block:14px 20px}
.src-id{display:flex;align-items:center;gap:16px;min-width:0}
.src-id .logo-big{width:56px;height:56px;border-radius:16px;background:var(--surface);border:1px solid var(--line);display:grid;place-items:center;
  font:800 1.375rem/1 var(--f-head);color:var(--ink-2);position:relative;flex:none;overflow:hidden}
.src-id .logo-big img{position:absolute;inset:0;margin:auto;width:32px;height:32px;background:var(--surface)}
.src-id h1{margin:0;font:800 clamp(1.75rem,1.2rem + 1.8vw,2.5rem)/1.05 var(--f-head);letter-spacing:-.03em;text-wrap:balance}
.src-id a{color:var(--ink-3);font-size:0.875rem}
.big{display:flex;align-items:baseline;gap:6px}
.big .num{font:800 3.5rem/1 var(--f-head);letter-spacing:-.03em}
.big .num.hi{color:var(--ok)}.big .num.mid{color:var(--rep)}.big .num.lo{color:var(--dis)}.big .num.none{color:var(--ink-3)}
.big small{font:600 1.125rem/1 var(--f-head);color:var(--ink-3)}
.big-side{display:flex;flex-direction:column;align-items:flex-end;gap:8px}
.groups{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-bottom:18px}
.gcard{background:var(--surface-2);border-radius:14px;padding:14px 16px}
.gcard .gt{display:flex;justify-content:space-between;gap:8px;font-size:0.8125rem;color:var(--ink-2)}
.gcard .gt b{font:600 0.9375rem/1 var(--f-mono);color:var(--ink)}
.gbar{height:6px;border-radius:99px;background:var(--surface);margin-top:10px;overflow:hidden;display:flex}
.gbar i{display:block;height:100%;background:var(--accent)}
.gbar i.unk{background:repeating-linear-gradient(135deg,var(--ink-3) 0 3px,transparent 3px 6px);opacity:.55}
.facts-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px 24px;margin:0}
.facts-grid dt{font:600 0.6875rem/1.4 var(--f-mono);text-transform:uppercase;letter-spacing:.07em;color:var(--ink-3)}
.facts-grid dd{margin:2px 0 0;font-size:0.90625rem}
.sib{display:flex;flex-wrap:wrap;gap:6px;margin-top:6px}
.appear{list-style:none;margin:0;padding:0;display:flex;flex-direction:column}
.appear li{padding:10px 0;border-top:1px solid var(--line);font-size:0.90625rem}
.appear li:first-child{border-top:0;padding-top:0}
.appear small{display:block;color:var(--ink-3);font-size:0.78125rem;margin-top:2px}
.empty{display:flex;flex-direction:column;gap:6px;color:var(--ink-2)}
@media (max-width:53.75em){.groups,.facts-grid{grid-template-columns:minmax(0,1fr)}.big-side{align-items:flex-start}}
"""

OCENA_TXT = {"1": ("1", "g1"), "0.5": ("0,5", "g05"), "0": ("0", "g0"), "brak": ("brak danych", "gb")}


def _l(x):
    return f"{x:g}".replace(".", ",")


def wczytaj_kryteria():
    """id źródła -> {klucz kryterium: {ocena, link, uwagi}}"""
    out = {}
    if not os.path.exists(PLIK):
        return out
    with open(PLIK, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["kryterium"] in K.KRYTERIA and r["ocena"].strip() in K.OCENY:
                out.setdefault(r["id"], {})[r["kryterium"]] = {
                    "ocena": r["ocena"].strip(), "link": r["link"].strip(), "uwagi": r["uwagi"].strip()}
    return out


def plik(zrodlo_id):
    return f"zrodlo-{zrodlo_id}.html"


def _poziom(w):
    if w is None:
        return "none", "Brak oceny"
    if w >= U.PROG_WYSOKI:
        return "hi", "Wysoka rzetelność"
    if w >= U.PROG_UMIARKOWANY:
        return "mid", "Umiarkowana"
    if w >= 40:
        return "lo", "Niska"
    return "lo", "Bardzo niska"


def tresc(z, zrodla, oceny, historie, fav, wiersz_csv):
    kr = oceny.get(z["id"], {})
    poziom, nazwa_poziomu = _poziom(z["wynik"])
    num = _l(z["wynik"]) if z["wynik"] is not None else "?"
    braki = sum(1 for k in K.KRYTERIA if kr.get(k, {}).get("ocena", "brak") == "brak")
    znaczki = [f'<span class="pill p-{"ok" if poziom == "hi" else "rep" if poziom == "mid" else "dis" if poziom == "lo" else "rep"}">{nazwa_poziomu}</span>']
    if z["wynik"] is not None and z["tymczasowa"]:
        znaczki.append('<span class="pill p-rep">Ocena próbna</span>')
    if kr and braki:
        znaczki.append(f'<span class="pill p-rep">Niepełna: {braki} z 12 kryteriów bez danych</span>')

    glowa = (f'<a class="back" href="zrodla.html">← Wszystkie źródła</a>'
             f'<section class="src-head"><div class="src-id"><span class="logo-big">{e(z["nazwa"][:1])}'
             f'{fav(z["domena"])}</span><div><h1>{e(z["nazwa"])}</h1>'
             f'<a href="https://{e(z["domena"])}" target="_blank" rel="noopener">{e(z["domena"])}</a></div></div>'
             f'<div class="big-side"><div class="big"><span class="num {poziom}">{num}</span><small>/100</small></div>'
             f'<div class="legend">{"".join(znaczki)}</div></div></section>')

    if kr:
        grupy = {}
        for k, (n, waga, g, _, _) in K.KRYTERIA.items():
            o = kr.get(k, {}).get("ocena", "brak")
            gr = grupy.setdefault(g, [0, 0, 0])
            gr[1] += waga
            if o == "brak":
                gr[2] += waga * 0.5
            gr[0] += K.punkty(o) * waga
        karty = "".join(
            f'<div class="gcard"><div class="gt"><span>{e(g)}</span><b>{_l(p)}/{m}</b></div>'
            f'<div class="gbar"><i style="width:{100 * (p - b) / m:.1f}%"></i><i class="unk" style="width:{100 * b / m:.1f}%"></i></div></div>'
            for g, (p, m, b) in grupy.items())
        wiersze, grupa = [], None
        for k, (n, waga, g, jak, pelne) in K.KRYTERIA.items():
            if g != grupa:
                grupa = g
                wiersze.append(f'<tr class="grp"><td colspan="5">{e(g)} · {grupy[g][1]} pkt</td></tr>')
            d = kr.get(k, {"ocena": "brak", "link": "", "uwagi": ""})
            t, kl = OCENA_TXT[d["ocena"]]
            link = f' <a class="ev" href="{e(d["link"])}" target="_blank" rel="noopener">źródło</a>' if d["link"] else ""
            wiersze.append(
                f'<tr><th scope="row">{e(n)}<small class="crit">{e(pelne)}</small></th><td class="w">{waga}</td>'
                f'<td><span class="grade {kl}">{t}</span></td><td class="w">{_l(K.punkty(d["ocena"]) * waga)}</td>'
                f'<td class="why">{e(d["uwagi"]) or "–"}{link}</td></tr>')
        ocena = (f'<section class="block"><h2>Ocena kryterium po kryterium</h2>'
                 '<p>Każde kryterium dostaje 1, 0,5 albo 0. Brak danych liczymy jako 0,5 i pokazujemy na pasku jako kreskowanie, '
                 'żeby niesprawdzone punkty nie wyglądały na pewne.</p>'
                 f'<div class="groups">{karty}</div><div class="tablewrap" tabindex="0" role="region" aria-labelledby="cap-kryteria"><table>'
                 f'<caption id="cap-kryteria" class="vh">Ocena {e(z["nazwa"])} według 12 kryteriów</caption><thead><tr>'
                 '<th scope="col">Kryterium</th><th scope="col">Waga</th><th scope="col">Ocena</th><th scope="col">Punkty</th>'
                 '<th scope="col">Dowód i uzasadnienie</th></tr></thead><tbody>'
                 + "".join(wiersze) + '</tbody></table></div>'
                 + (f'<p class="note">Ocena z {e(wiersz_csv.get("data_oceny") or "brak daty")}. Szczegóły i ograniczenia próbnej oceny są w '
                    '<a href="metodologia.html">metodologii</a>.</p>') + '</section>')
    else:
        lista = "".join(f'<li>{e(n)} <span class="src">({w} pkt)</span></li>' for n, w, *_ in K.KRYTERIA.values())
        ocena = ('<section class="block"><h2>Jeszcze nie oceniliśmy tego źródła</h2><div class="empty">'
                 '<p>Przy potwierdzaniu faktów liczymy je ostrożnie, jak źródło o umiarkowanej rzetelności '
                 f'({U.WYNIK_ZASTEPCZY} pkt). Ocena obejmie 12 kryteriów z <a href="metodologia.html">metodologii</a>:</p>'
                 f'<ul>{lista}</ul></div></section>')

    rodzenstwo = [s for s in zrodla.values() if s["grupa"] == z["grupa"] and s["id"] != z["id"]]
    sib = ""
    if rodzenstwo:
        sib = ('<dt>Ten sam właściciel</dt><dd>Przy potwierdzaniu faktów liczą się razem jako jedno źródło:<div class="sib">'
               + "".join(f'<a class="chip" href="{plik(s["id"])}"><span class="n">{e(s["nazwa"])}</span></a>' for s in rodzenstwo)
               + '</div></dd>')
    pola = [("Wydawca", wiersz_csv.get("wydawca")), ("Właściciel ostateczny", z["wlasciciel"]),
            ("Forma własności", z["forma_wlasnosci"]), ("Finansowanie", wiersz_csv.get("model_finansowania")),
            ("Typ i zasięg", ", ".join(x for x in (wiersz_csv.get("typ"), wiersz_csv.get("zasieg")) if x)),
            ("Uwagi", wiersz_csv.get("uwagi"))]
    dl = "".join(f'<div><dt>{n}</dt><dd>{e(v)}</dd></div>' for n, v in pola if v)
    o_zrodle = (f'<section class="block"><h2>Kto za tym stoi</h2><dl class="facts-grid">{dl}<div>{sib}</div></dl>'
                f'<p class="note">Dane z bazy źródeł, stan: {e(wiersz_csv.get("dane_wlascicielskie_status") or "brak informacji")}.</p></section>')

    wystapienia = []
    for h in historie:
        for a in h["artykuly"]:
            if a["zrodlo_id"] == z["id"] and a.get("dotyczy", True):
                n = sum(1 for t in h["twierdzenia"] if a["nr"] in t["artykuly"])
                wystapienia.append(f'<li><a href="{e(a["link"])}" target="_blank" rel="noopener">{e(a["tytul"])}</a>'
                                   f'<small>Historia: {e(h["tytul"])} · źródło {n} z {len(h["twierdzenia"])} faktów</small></li>')
    wyst = (f'<section class="block"><h2>W bieżących historiach</h2><ul class="appear" role="list">{"".join(wystapienia)}</ul></section>'
            if wystapienia else "")

    rada_link = ""
    if any(p.get("zrodlo_id") == z["id"] for p in rada.wczytaj_protokoly()):
        rada_link = (f'<section class="block"><h2>Obrady rady nadzorczej</h2><p>Rada agentów oceniła to źródło niezależnie. '
                     f'<a href="rada.html#{e(z["id"])}">Zobacz protokół, spory i zdania odrębne</a>.</p></section>')

    wpisy = [w for w in zgloszenia.wczytaj() if w["typ"] == "odwolanie" and (z["id"] in w["zrodlo"] or z["nazwa"].lower() in w["zrodlo"].lower())]
    uwzgl = sum(1 for w in wpisy if w["decyzja"] and w["decyzja"] != "odrzucone")
    licznik = (f' Dotąd {len(wpisy)} {"odwołanie" if len(wpisy) == 1 else "odwołania" if 2 <= len(wpisy) % 10 <= 4 and not 12 <= len(wpisy) % 100 <= 14 else "odwołań"}, '
               f'uwzględnione: {uwzgl}. <a href="odwolania.html">Zobacz rejestr</a>.' if wpisy else "")
    odwolanie = (f'<section class="block"><h2>Nie zgadzasz się z oceną?</h2><p>Każdy, także redakcja, może odwołać się od '
                 f'jednego kryterium, podając link do dowodu. Decyzja w {U.TERMIN_DNI["odwolanie"]} dni, jawna w rejestrze.{licznik}</p>'
                 f'<p><a class="ev" href="{e(zgloszenia.link_odwolania(z))}" target="_blank" rel="noopener">Odwołaj się od oceny</a> '
                 '<a class="ev" href="metodologia.html#odwolania">Zasady</a></p></section>')
    return (f'<style>{CSS}</style>{glowa}<div class="doc-body" style="padding-bottom:56px">'
            f'{ocena}{rada_link}{odwolanie}{o_zrodle}{wyst}</div>')
