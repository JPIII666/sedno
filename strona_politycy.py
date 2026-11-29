"""Podstrona "Politycy": rzetelność wypowiedzi polityków na X.

Konta: dane/politycy/politycy.csv (politycy_zbierz.py konta). Wpisy i werdykty: dane/politycy/wpisy.json.
Dopóki nie ma prawdziwych werdyktów, wyniki pokazujemy na fikcyjnym przykładzie (dane/politycy_demo.json),
wyraźnie oznaczonym. Nie publikujemy wyników partii, tylko pokrycie, żeby było widać symetrię.
"""
import html
import json

import politycy as P

e = html.escape

CSS = """
/* Politycy */
.pol-table td small{display:block;color:var(--ink-3);font-size:12.5px;margin-top:2px}
.pol-score{font:800 22px/1 var(--f-head);letter-spacing:-.02em}
.pol-score.hi{color:var(--ok)}.pol-score.mid{color:var(--rep)}.pol-score.lo{color:var(--dis)}.pol-score.none{color:var(--ink-3);font-size:14px;font-weight:600}
.dist{display:flex;height:8px;border-radius:99px;overflow:hidden;background:var(--surface-2);min-width:120px;margin-top:6px}
.dist i{display:block;height:100%}
.v-prawda{background:var(--ok)}.v-czesciowa_prawda{background:color-mix(in srgb,var(--ok) 45%,var(--rep))}
.v-manipulacja{background:var(--rep)}.v-falsz{background:var(--dis)}.v-niezweryfikowane{background:var(--ink-3);opacity:.4}
.vk{display:inline-flex;align-items:center;gap:6px;font-size:12.5px;color:var(--ink-2);margin-right:12px}
.vk i{width:10px;height:10px;border-radius:3px;display:inline-block}
.claims{list-style:none;margin:10px 0 0;padding:0;display:flex;flex-direction:column;gap:8px}
.claims li{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 12px;background:var(--surface-2);border-radius:12px;padding:10px 14px;font-size:14px}
.claims li small{grid-column:1/-1;color:var(--ink-3);font-size:12.5px}
.claims .typ{font:600 11px/1.4 var(--f-mono);text-transform:uppercase;letter-spacing:.06em;color:var(--ink-3);display:block;margin-bottom:2px}
.post{border-top:1px solid var(--line);padding:16px 0}
.post:first-of-type{border-top:0}
.post blockquote{margin:0;font-size:15px;color:var(--ink);border-left:3px solid var(--line);padding-left:12px}
.post .meta{font-size:12.5px;color:var(--ink-3);margin-top:6px}
.vpill{font:600 12px/1 var(--f-mono);padding:5px 8px;border-radius:7px;white-space:nowrap;color:#fff;align-self:start}
.vpill.v-niezweryfikowane{color:var(--ink-2);background:var(--surface);box-shadow:inset 0 0 0 1px var(--line);opacity:1}
.vpill.none{background:transparent;color:var(--ink-3);box-shadow:inset 0 0 0 1px var(--line)}
.stat-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,150px),1fr));gap:10px;margin:12px 0}
.stat{background:var(--surface-2);border-radius:14px;padding:14px 16px}
.stat b{display:block;font:800 26px/1 var(--f-head)}.stat span{font-size:13px;color:var(--ink-2)}
tr.warn td{background:color-mix(in srgb,var(--rep) 10%,transparent)}
"""

STATUSY = {"potwierdzone": "potwierdzone", "wikidata": "Wikidata (imię, nazwisko i data urodzenia)",
           "wikidata_po_nazwisku": "Wikidata (tylko nazwisko)", "do_sprawdzenia": "do sprawdzenia", "brak": "nie znaleziono"}


def _l(x):
    return f"{x:g}".replace(".", ",")


def _poziom(w):
    if w is None:
        return "none"
    return "hi" if w >= 75 else "mid" if w >= 50 else "lo"


def _rozklad(v):
    suma = sum(v.values()) or 1
    paski = "".join(f'<i class="v-{k}" style="width:{100 * n / suma:.1f}%" title="{P.NAZWY_WERDYKTOW[k]}: {n}"></i>'
                    for k, n in v.items() if n)
    return f'<div class="dist">{paski}</div>'


def _konto(p):
    if not p.get("konto_x"):
        return '<span class="src">brak konta</span>'
    return f'<a href="https://x.com/{e(p["konto_x"])}" target="_blank" rel="noopener">@{e(p["konto_x"])}</a>'


def _wpis(w, po_id):
    p = po_id.get(w["polityk"], {})
    li = []
    for t in w["twierdzenia"]:
        t = P.sprawdz_twierdzenie(t)
        if t["werdykt_przyjety"]:
            v = t["werdykt_przyjety"]
            pill = f'<span class="vpill v-{v}">{P.NAZWY_WERDYKTOW[v]}</span>'
        else:
            pill = '<span class="vpill none">nie oceniamy</span>'
        dow = ""
        if t.get("dowod_url"):
            nazwa = P.FACT_CHECKERY.get(P._domena(t["dowod_url"]), P._domena(t["dowod_url"]))
            dow = f' <a class="ev" href="{e(t["dowod_url"])}" target="_blank" rel="noopener">dowód: {e(nazwa)}</a>'
        if t.get("sprostowanie_url"):
            dow += f' <a class="ev" href="{e(t["sprostowanie_url"])}" target="_blank" rel="noopener">sprostowanie</a>'
        pod = " ".join(x for x in (t.get("uwaga_kodu"), ("Gdzie sprawdzić: " + t["gdzie_sprawdzic"]) if t.get("gdzie_sprawdzic") and not t["werdykt_przyjety"] else "") if x)
        punkty = f" · {_l(t['punkty'])} pkt" if t["punkty"] is not None else ""
        li.append(f'<li><div><span class="typ">{P.TYPY.get(t.get("typ"), "?")}{punkty}</span>{e(t["tresc"])}{dow}</div>{pill}'
                  + (f'<small>{e(pod)}</small>' if pod else "") + '</li>')
    link = f' · <a href="{e(w["url"])}" target="_blank" rel="noopener">wpis na X</a>' if w.get("url") else ""
    return (f'<div class="post"><blockquote>{e(w["tekst"])}</blockquote><div class="meta">{e(p.get("imie_nazwisko", ""))} · '
            f'{e(w["data"])}{link}</div><ul class="claims">{"".join(li)}</ul></div>')


def tresc():
    prawdziwi = P.wczytaj_politykow()
    wpisy = P.wczytaj_wpisy()
    with open(P.PLIK_DEMO, encoding="utf-8") as f:
        demo = json.load(f)
    przyklad = not wpisy
    politycy_wyn = demo["politycy"] if przyklad else prawdziwi
    if przyklad:
        wpisy = demo["wpisy"]
    po_id = {p["id"]: p for p in politycy_wyn}

    intro = ('<section class="intro"><div><div class="date">Politycy na X</div><h1>Co mówią politycy i czy zgadza się to z faktami</h1>'
             '<p>Oceniamy sprawdzalne twierdzenia z wpisów posłów, senatorów i ministrów, nie ich poglądy. '
             'Każdy werdykt ma link do dowodu. Te same reguły dla wszystkich klubów.</p></div></section>')
    uwagi = []
    if przyklad:
        uwagi.append('<div class="notice"><span class="dot"></span><div><b>Przykład na fikcyjnych osobach.</b> Nie oceniliśmy jeszcze '
                     'żadnego prawdziwego polityka. Poniżej zmyślone osoby, kluby i wpisy, żeby pokazać, jak działają reguły. '
                     'Linki dowodów prowadzą do stron głównych instytucji.</div></div>')
    uwagi = f'<div class="notices">{"".join(uwagi)}</div>' if uwagi else ""

    jak = ('<section class="block"><h2>Jak oceniamy</h2><ol class="steps">'
           '<li><div><b>Rozbiór wpisu.</b> Wpis dzielimy na twierdzenia: fakt, opinia, obietnica, prognoza albo niesprawdzalne. '
           'Robi to AI, któremu ukrywamy nazwisko, partię i login autora. Opinii i obietnic nie oceniamy, ale je pokazujemy.</div></li>'
           '<li><div><b>Werdykt z dowodem.</b> Fakt dostaje werdykt tylko z linkiem do fact-checku (Demagog, Konkret24, FakeNews.pl, '
           'AFP Sprawdzam) albo do źródła pierwotnego (GUS, ISAP, Sejm, Eurostat i inne). AI werdyktów nie wydaje. '
           'Werdykt bez takiego linku kod zamienia na „niezweryfikowane”.</div></li>'
           f'<li><div><b>Wynik.</b> Średnia punktów z ostatnich {P.OKNO_DNI // 365} lat; wypowiedź sprzed roku waży połowę. '
           f'Dokładamy {P.PRIOR_FAKTOW} wirtualne fakty po 0,5, żeby kilka werdyktów nie dawało od razu 0 albo 100. '
           f'Wynik pokazujemy od {P.MIN_FAKTOW} sprawdzonych faktów.</div></li>'
           '<li><div><b>Symetria.</b> Fact-checkerzy sami wybierają, co sprawdzić, więc liczymy, ile sprawdzeń przypada na konto w każdym klubie, '
           'i pokazujemy rozjazdy. Do uzupełniania braków losujemy dla każdego polityka tyle samo wpisów.</div></li></ol>'
           '<div class="tablewrap"><table><thead><tr><th>Werdykt</th><th>Punkty</th><th>Kiedy</th></tr></thead><tbody>'
           '<tr><td>Prawda</td><td class="w">1</td><td class="why">Zgadza się z danymi lub dokumentem</td></tr>'
           '<tr><td>Częściowa prawda</td><td class="w">0,5</td><td class="why">Zgadza się w części albo z istotnym zaokrągleniem</td></tr>'
           '<tr><td>Manipulacja</td><td class="w">0,25</td><td class="why">Prawdziwe dane w mylącym kontekście</td></tr>'
           '<tr><td>Fałsz</td><td class="w">0</td><td class="why">Sprzeczne z danymi lub dokumentem</td></tr>'
           f'<tr><td>Po sprostowaniu</td><td class="w">{_l(P.PUNKTY_PO_SPROSTOWANIU)}</td><td class="why">Autor sam publicznie poprawił fałsz lub manipulację</td></tr>'
           '</tbody></table></div></section>')

    wyniki = []
    for p in politycy_wyn:
        mw = [w for w in wpisy if w["polityk"] == p["id"]]
        if not mw:
            continue
        r = P.wynik_polityka(mw)
        num = _l(r["wynik"]) if r["wynik"] is not None else "za mało danych"
        wyniki.append((r["wynik"] is None, -(r["wynik"] or 0), p["imie_nazwisko"],
                       f'<tr><td><a href="#{e(p["id"])}">{e(p["imie_nazwisko"])}</a><small>{e(p["funkcja"])}'
                       f'{" · " + e(p["klub"]) if p.get("klub") else ""}</small></td><td>{_konto(p)}</td>'
                       f'<td><span class="pol-score {_poziom(r["wynik"])}">{num}</span></td>'
                       f'<td class="w">{r["faktow"]}</td><td>{_rozklad(r["werdykty"])}</td></tr>'))
    legenda = "".join(f'<span class="vk"><i class="v-{k}"></i>{n}</span>' for k, n in P.NAZWY_WERDYKTOW.items())
    tab_wyn = ('<section class="block"><h2>Wyniki</h2><p>Kolejność według wyniku. To nie jest ranking partii: wyników klubów nie liczymy.</p>'
               '<div class="tablewrap"><table class="pol-table"><thead><tr><th>Polityk</th><th>Konto</th><th>Wynik</th>'
               '<th>Sprawdzone fakty</th><th>Werdykty</th></tr></thead><tbody>'
               + "".join(w[-1] for w in sorted(wyniki)) + f'</tbody></table></div><p class="note">{legenda}</p></section>')

    kluby, mediana = P.raport_symetrii(politycy_wyn, wpisy)
    wiersze = "".join(
        f'<tr{" class=\"warn\"" if k["rozjazd"] else ""}><td>{e(n)}</td><td class="w">{k["politykow"]}</td><td class="w">{k["kont"]}</td>'
        f'<td class="w">{k["wpisow"]}</td><td class="w">{k["faktow"]}</td><td class="w">{_l(round(k["na_konto"], 2))}</td>'
        f'<td>{"<span class=\"pill p-rep\">rozjazd</span>" if k["rozjazd"] else ""}</td></tr>'
        for n, k in sorted(kluby.items()))
    sym = ('<section class="block"><h2>Czy sprawdzamy wszystkich tak samo</h2>'
           f'<p>Ile sprawdzonych faktów przypada na jedno konto w każdym klubie. Gdy klub odstaje od mediany ({_l(round(mediana, 2))}) '
           f'ponad {_l(P.PROG_ROZJAZDU)} razy w górę lub w dół, oznaczamy rozjazd i losujemy dla jego polityków (albo dla pozostałych) więcej wpisów do sprawdzenia.</p>'
           '<div class="tablewrap"><table><thead><tr><th>Klub</th><th>Osób</th><th>Kont X</th><th>Wpisów</th><th>Sprawdzonych faktów</th>'
           f'<th>Na konto</th><th></th></tr></thead><tbody>{wiersze}</tbody></table></div></section>')

    szczegoly = []
    for p in politycy_wyn:
        mw = sorted((w for w in wpisy if w["polityk"] == p["id"]), key=lambda w: w["data"], reverse=True)
        if mw:
            szczegoly.append(f'<section class="block" id="{e(p["id"])}"><h2>{e(p["imie_nazwisko"])}</h2>'
                             f'<p class="note">{e(p["funkcja"])}{" · " + e(p["klub"]) if p.get("klub") else ""} · {_konto(p)}</p>'
                             + "".join(_wpis(w, po_id) for w in mw) + '</section>')

    # Baza kont
    if prawdziwi:
        funkcje, statusy = {}, {}
        for p in prawdziwi:
            for f_ in p["funkcja"].split(", "):
                funkcje[f_] = funkcje.get(f_, 0) + 1
            statusy[p["status_konta"]] = statusy.get(p["status_konta"], 0) + 1
        kafle = "".join(f'<div class="stat"><b>{n}</b><span>{ {"posel": "posłów", "senator": "senatorów", "minister": "ministrów"}.get(f_, f_)}</span></div>'
                        for f_, n in sorted(funkcje.items()))
        kafle += f'<div class="stat"><b>{sum(1 for p in prawdziwi if p["konto_x"])}</b><span>z kontem X</span></div>'
        rz = "".join(f'<tr><td>{e(p["imie_nazwisko"])}<small>{e(p["funkcja"])}</small></td><td>{e(p["klub"])}</td><td>{_konto(p)}</td>'
                     f'<td class="why">{e(STATUSY.get(p["status_konta"], p["status_konta"]))}'
                     + (f' <a class="ev" href="{e(p["zrodlo_konta"])}" target="_blank" rel="noopener">źródło</a>' if p.get("zrodlo_konta") else "")
                     + '</td></tr>' for p in prawdziwi)
        baza = ('<section class="block"><h2>Baza kont</h2>'
                f'<div class="stat-row">{kafle}</div><p>Status konta: <b>potwierdzone</b> = sprawdzone ręcznie na oficjalnej stronie '
                'lub profilu z oznaczeniem urzędowym; <b>Wikidata</b> = dopasowane automatycznie, czeka na sprawdzenie.</p>'
                '<div class="toolbar"><input id="szukaj" class="search" type="search" placeholder="Szukaj polityka lub klubu" aria-label="Szukaj polityka"></div>'
                '<div class="tablewrap"><table class="pol-table"><thead><tr><th>Osoba</th><th>Klub</th><th>Konto X</th><th>Status</th></tr></thead>'
                f'<tbody>{rz}</tbody></table></div></section>')
    else:
        baza = ('<section class="block"><h2>Baza kont</h2><p>Zbieramy konta X wszystkich posłów, senatorów i ministrów: listy osób z API Sejmu, '
                'strony Senatu i Wikidata, konta z Wikidata, a potem ręczne sprawdzenie każdego konta na oficjalnej stronie. '
                'Baza pojawi się tu po pierwszym przebiegu.</p></section>')

    skad = ('<section class="block"><h2>Skąd bierzemy wpisy</h2><p>Płatnego API X nie używamy. Wpisy trafiają do nas na trzy darmowe sposoby:</p>'
            '<ol class="steps"><li><div><b>Fact-checki.</b> Czytamy kanały Demagoga, Konkret24 i FakeNews.pl i wyłapujemy artykuły o wpisach polityków z bazy. '
            'Te mają gotowy werdykt i dowód.</div></li>'
            '<li><div><b>Losowa próbka.</b> Co miesiąc losujemy tyle samo wpisów każdego polityka (ziarno losowania publikujemy) i sprawdzamy je sami.</div></li>'
            '<li><div><b>Zgłoszenia.</b> Link do wpisu wystarczy: treść pobieramy przez publiczny, darmowy podgląd wpisów X (oEmbed).</div></li></ol></section>')

    return (f'<style>{CSS}</style>' + intro + uwagi + '<div class="doc-body" style="padding-bottom:56px">' + jak + tab_wyn + sym
            + "".join(szczegoly) + baza + skad + '</div>')
