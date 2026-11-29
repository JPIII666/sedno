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
.pol-table td small{display:block;color:var(--ink-3);font-size:0.78125rem;margin-top:2px}
.pol-score{font:800 1.375rem/1 var(--f-head);letter-spacing:-.02em}
.pol-score.hi{color:var(--ok)}.pol-score.mid{color:var(--rep)}.pol-score.lo{color:var(--dis)}.pol-score.none{color:var(--ink-3);font-size:0.875rem;font-weight:600}
.dist{display:flex;height:8px;border-radius:99px;overflow:hidden;background:var(--surface-2);min-width:120px;margin-top:6px}
.dist i{display:block;height:100%}
.v-prawda{background:var(--ok)}.v-czesciowa_prawda{background:color-mix(in srgb,var(--ok) 45%,var(--rep))}
.v-manipulacja{background:color-mix(in srgb,var(--rep) 50%,var(--dis))}.v-falsz{background:var(--dis)}.v-sporne{background:var(--rep)}.v-niezweryfikowane{background:var(--ink-3);opacity:.4}
.vk{display:inline-flex;align-items:center;gap:6px;font-size:0.78125rem;color:var(--ink-2);margin-right:12px}
.vk i{width:10px;height:10px;border-radius:3px;display:inline-block}
.claims{list-style:none;margin:10px 0 0;padding:0;display:flex;flex-direction:column;gap:8px}
.claims li{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 12px;background:var(--surface-2);border-radius:12px;padding:10px 14px;font-size:0.875rem}
.claims li small{grid-column:1/-1;color:var(--ink-3);font-size:0.78125rem}
.claims .typ{font:600 0.6875rem/1.4 var(--f-mono);text-transform:uppercase;letter-spacing:.06em;color:var(--ink-3);display:block;margin-bottom:2px}
.post{border-top:1px solid var(--line);padding:16px 0}
.post:first-of-type{border-top:0}
.post blockquote{margin:0;font-size:0.9375rem;color:var(--ink);border-left:3px solid var(--line);padding-left:12px}
.post .meta{font-size:0.78125rem;color:var(--ink-3);margin-top:6px}
.vpill{font:600 0.75rem/1 var(--f-mono);padding:5px 8px;border-radius:7px;white-space:nowrap;color:var(--ink);align-self:start;
  background:var(--surface);border:1px solid var(--line);border-inline-start:4px solid var(--vc,var(--ink-3))}
.vpill.v-prawda{--vc:var(--ok)}.vpill.v-czesciowa_prawda{--vc:color-mix(in srgb,var(--ok) 45%,var(--rep))}
.vpill.v-manipulacja{--vc:color-mix(in srgb,var(--rep) 50%,var(--dis))}.vpill.v-falsz{--vc:var(--dis)}.vpill.v-sporne{--vc:var(--rep)}
.vpill.v-niezweryfikowane{color:var(--ink-2);opacity:1}
.evs{grid-column:1/-1;list-style:none;margin:4px 0 0;padding:0;display:flex;flex-direction:column;gap:4px}
.evs li{display:block;background:var(--surface);border-radius:8px;padding:7px 10px;font-size:0.8125rem;color:var(--ink-2)}
.evs li.off{opacity:.55;text-decoration:line-through}
.evs q{color:var(--ink)}
.st{font:600 0.6875rem/1 var(--f-mono);padding:3px 6px;border-radius:5px;margin-right:6px;white-space:nowrap}
.st-potwierdza{color:var(--ok);border:1px solid var(--ok)}.st-czesciowo{color:var(--rep);border:1px solid var(--rep)}
.st-przeczy{color:var(--dis);border:1px solid var(--dis)}
.funnel{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,10rem),1fr));gap:10px;margin:14px 0 4px}
.funnel .stat small{display:block;color:var(--ink-3);font-size:0.75rem;margin-top:4px}
.stat-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,9.5rem),1fr));gap:10px;margin:12px 0}
.stat{background:var(--surface-2);border-radius:14px;padding:14px 16px}
.stat b{display:block;font:800 1.625rem/1 var(--f-head)}.stat span{font-size:0.8125rem;color:var(--ink-2)}
tr.warn td,tr.warn th{background:color-mix(in srgb,var(--rep) 10%,transparent)}
.dist-txt{display:block;color:var(--ink-2);font-size:0.75rem;margin-top:4px}
.pol-table th[scope="row"] small{display:block;color:var(--ink-3);font-size:0.78125rem;font-weight:400;margin-top:2px}
@media (forced-colors: active){
  .dist,.vpill,.stat,.claims li,.evs li{border:1px solid CanvasText}
  .dist i{border-inline-end:1px solid Canvas}
  .dist i,.vk i{forced-color-adjust:none}
  :is(.dist,.vk) .v-prawda{background:Highlight}:is(.dist,.vk) .v-falsz{background:CanvasText}
  :is(.dist,.vk) :is(.v-czesciowa_prawda,.v-manipulacja,.v-sporne,.v-niezweryfikowane){background:GrayText;opacity:1}
}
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
    opis = ", ".join(f"{P.NAZWY_WERDYKTOW[k].lower()} {n}" for k, n in v.items() if n) or "brak ocenionych faktów"
    return f'<div class="dist" aria-hidden="true">{paski}</div><small class="dist-txt">{e(opis)}</small>'


def _konto(p):
    if not p.get("konto_x"):
        return '<span class="src">brak konta</span>'
    return f'<a href="https://x.com/{e(p["konto_x"])}" target="_blank" rel="noopener">@{e(p["konto_x"])}</a>'


def _zrodlo_dowodu(d, zrodla):
    if P.rodzaj_dowodu(d.get("url")):
        d_ = P._domena(d["url"])
        return P.FACT_CHECKERY.get(d_, d_) + " (dokument pierwotny)" if d_ not in P.FACT_CHECKERY else P.FACT_CHECKERY[d_] + " (fact-check)"
    z = zrodla.get(d.get("zrodlo_id") or "")
    if not z:
        return "źródło spoza bazy"
    w = f'{z["wynik"]:.0f} pkt' if z.get("wynik") is not None else "bez oceny, liczone jak 60"
    return f'{z["nazwa"]} ({w})'


def _dowody(t, zrodla):
    li = []
    for d in t.get("dowody", []):
        odrzucony = d.get("kto") == "ai" and not d.get("cytat_sprawdzony")
        nazwa = e(_zrodlo_dowodu(d, zrodla))
        if d.get("url"):
            nazwa = f'<a href="{e(d["url"])}" target="_blank" rel="noopener">{nazwa}</a>'
        uw = " · cytatu nie ma w źródle, dowód odrzucony przez kod" if odrzucony else ""
        li.append(f'<li{" class=\"off\"" if odrzucony else ""}><span class="st st-{e(d["stanowisko"])}">'
                  f'{P.STANOWISKA.get(d["stanowisko"], "?")}</span>{nazwa}: <q>{e(d.get("cytat", ""))}</q>{uw}</li>')
    r = t.get("werdykt_reczny") or {}
    if r.get("dowod_url"):
        li.append(f'<li><span class="st st-{"przeczy" if r.get("werdykt") == "falsz" else "potwierdza"}">werdykt</span>'
                  f'<a href="{e(r["dowod_url"])}" target="_blank" rel="noopener">{e(_zrodlo_dowodu({"url": r["dowod_url"]}, zrodla))}</a>: '
                  f'{e(P.NAZWY_WERDYKTOW.get(r.get("werdykt"), ""))}</li>')
    if t.get("sprostowanie_url"):
        li.append(f'<li><span class="st st-czesciowo">sprostowanie</span><a href="{e(t["sprostowanie_url"])}" '
                  'target="_blank" rel="noopener">autor sam poprawił wpis</a></li>')
    return f'<ul class="evs">{"".join(li)}</ul>' if li else ""


def _wpis(w, po_id, zrodla):
    p = po_id.get(w["polityk"], {})
    li = []
    for t in w.get("twierdzenia", []):
        t = P.sprawdz_twierdzenie(t, zrodla)
        v = t["werdykt_przyjety"]
        punkty = f" · {_l(t['punkty'])} pkt" if t["punkty"] is not None else " · nie liczy się do wyniku"
        pod = t["uwaga_kodu"]
        if v == "niezweryfikowane" and t.get("gdzie_sprawdzic"):
            pod += " Gdzie sprawdzić: " + t["gdzie_sprawdzic"] + "."
        li.append(f'<li><div><span class="typ">Fakt{punkty}</span>{e(t["tresc"])}</div>'
                  f'<span class="vpill v-{v}">{P.NAZWY_WERDYKTOW[v]}</span><small>{e(pod)}</small>{_dowody(t, zrodla)}</li>')
    link = f' · <a href="{e(w["url"])}" target="_blank" rel="noopener">wpis na X</a>' if w.get("url") else ""
    return (f'<div class="post"><blockquote>{e(w["tekst"])}</blockquote><div class="meta">{e(p.get("imie_nazwisko", ""))} · '
            f'{e(w["data"])}{link}</div><ul class="claims">{"".join(li)}</ul></div>')


def tresc():
    import zrodla as Z
    prawdziwi = P.wczytaj_politykow()
    wpisy = P.wczytaj_wpisy()
    demo = P.wczytaj_json(P.PLIK_DEMO, {})
    przyklad = not wpisy
    if przyklad:
        politycy_wyn, wpisy, zrodla = demo["politycy"], demo["wpisy"], {z["id"]: z for z in demo["zrodla"]}
    else:
        politycy_wyn, zrodla = prawdziwi, Z.wczytaj()
    po_id = {p["id"]: p for p in politycy_wyn}

    intro = ('<section class="intro"><div><div class="date">Politycy na X</div><h1>Co mówią politycy i czy zgadza się to z faktami</h1>'
             '<p>Z wpisów posłów, senatorów i ministrów wyciągamy tylko to, co da się sprawdzić, i porównujemy ze źródłami: '
             'dokumentami, danymi i mediami o znanej rzetelności. Poglądów nie oceniamy. Te same reguły dla wszystkich klubów.</p></div></section>')
    uwagi = ""
    if przyklad:
        uwagi = ('<div class="notices"><div class="notice"><span class="dot"></span><div><b>Przykład na fikcyjnych osobach i mediach.</b> '
                 'Nie oceniliśmy jeszcze żadnego prawdziwego polityka. Osoby, kluby, media i wpisy są zmyślone, żeby pokazać reguły. '
                 'Linki do dokumentów prowadzą do stron głównych instytucji.</div></div></div>')

    etapy = {k: 0 for k in P.ETAPY}
    for w in wpisy:
        etapy[w.get("etap", "z_faktami")] += 1
    faktow = sum(len(w.get("twierdzenia", [])) for w in wpisy)
    lejek = (f'<div class="funnel"><div class="stat"><b>{len(wpisy)}</b><span>wpisów</span></div>'
             f'<div class="stat"><b>{etapy["odrzucony_filtr"]}</b><span>odpadło w filtrze</span><small>bez AI, koszt 0</small></div>'
             f'<div class="stat"><b>{etapy["bez_faktow"]}</b><span>bez faktów wg AI</span><small>tylko krótka odpowiedź taniego modelu</small></div>'
             f'<div class="stat"><b>{etapy["z_faktami"]}</b><span>z faktami</span><small>{faktow} faktów do sprawdzenia</small></div></div>')
    jak = ('<section class="block" id="jak"><h2>Jak sprawdzamy</h2><p>Większość wpisów to opinie, apele i podziękowania. Odsiewamy je jak najtaniej, '
           'zanim cokolwiek trafi do droższych kroków.</p>' + lejek + '<ol class="steps">'
           '<li><div><b>Filtr bez AI.</b> Odpada podanie dalej, sam link, kilka słów i wpis bez liczb, dat, nazw instytucji, '
           'ustaw, głosowań ani słów typu „wzrósł” czy „najwyższy”.</div></li>'
           f'<li><div><b>Czy jest fakt.</b> Najtańszy model AI czyta po {P.WPISOW_NA_ZAPYTANIE} wpisów naraz, bez nazwisk i partii, '
           'i wypisuje tylko fakty, które da się sprawdzić. Opinii nie przepisuje.</div></li>'
           '<li><div><b>Szukanie źródeł.</b> Kod szuka podobnych artykułów w archiwum mediów z naszej bazy, '
           f'najwyżej {P.MAX_KANDYDATOW} i po jednym na właściciela. Dokumenty pierwotne (GUS, ISAP, Sejm) dodaje redakcja. '
           'Gdy nic nie pasuje, fakt czeka, a AI nic nie kosztuje.</div></li>'
           '<li><div><b>Za czy przeciw.</b> AI mówi, czy źródło potwierdza, przeczy czy nie dotyczy, i musi przepisać dosłowny cytat. '
           'Kod sprawdza, że cytat naprawdę jest w źródle. Zmyślony cytat = dowód odrzucony.</div></li>'
           '<li><div><b>Werdykt liczy kod</b> według tabeli niżej. AI werdyktów nie wydaje.</div></li></ol>'
           '<div class="tablewrap" tabindex="0" role="region" aria-labelledby="cap-werdykty"><table>'
           '<caption id="cap-werdykty" class="vh">Werdykty, punkty i kiedy je przyznajemy</caption>'
           '<thead><tr><th scope="col">Werdykt</th><th scope="col">Punkty</th><th scope="col">Kiedy</th></tr></thead><tbody>'
           f'<tr><th scope="row">Prawda</th><td class="w">1</td><td class="why">Potwierdza dokument pierwotny albo źródło {P.U.PROG_WYSOKI}+ i drugie, niezależne {P.U.PROG_UMIARKOWANY}+, a żadne źródło {P.U.PROG_UMIARKOWANY}+ nie przeczy</td></tr>'
           '<tr><th scope="row">Częściowa prawda</th><td class="w">0,5</td><td class="why">Jak wyżej, ale część źródeł potwierdza tylko częściowo (inna liczba, data, zakres)</td></tr>'
           '<tr><th scope="row">Manipulacja</th><td class="w">0,25</td><td class="why">Tylko z werdyktem fact-checkera: prawdziwe dane w mylącym kontekście</td></tr>'
           f'<tr><th scope="row">Fałsz</th><td class="w">0</td><td class="why">Przeczy dokument pierwotny albo źródło {P.U.PROG_WYSOKI}+ i drugie, niezależne {P.U.PROG_UMIARKOWANY}+</td></tr>'
           '<tr><th scope="row">Sporne</th><td class="w">–</td><td class="why">Rzetelne źródła po obu stronach. Pokazujemy, nie liczymy</td></tr>'
           '<tr><th scope="row">Niezweryfikowane</th><td class="w">–</td><td class="why">Za mało niezależnych, rzetelnych źródeł. Pokazujemy, nie liczymy</td></tr>'
           f'<tr><th scope="row">Po sprostowaniu</th><td class="w">{_l(P.PUNKTY_PO_SPROSTOWANIU)}</td><td class="why">Autor sam publicznie poprawił fałsz lub manipulację</td></tr>'
           '</tbody></table></div>'
           f'<p class="note">Dokument pierwotny wygrywa z mediami. Werdykt fact-checkera (Demagog, Konkret24, FakeNews.pl, AFP) liczymy jak dokument. '
           f'Wynik polityka to średnia punktów z {P.OKNO_DNI // 365} lat, wpis sprzed roku waży połowę. Dokładamy {P.PRIOR_FAKTOW} wirtualne fakty po 0,5, '
           f'żeby kilka werdyktów nie dawało od razu 0 albo 100, i pokazujemy go od {P.MIN_FAKTOW} ocenionych faktów.</p></section>')

    wyniki = []
    for p in politycy_wyn:
        mw = [w for w in wpisy if w["polityk"] == p["id"]]
        if not mw:
            continue
        r = P.wynik_polityka(mw, zrodla)
        num = _l(r["wynik"]) if r["wynik"] is not None else "za mało danych"
        wyniki.append((r["wynik"] is None, -(r["wynik"] or 0), p["imie_nazwisko"],
                       f'<tr><th scope="row"><a href="#{e(p["id"])}">{e(p["imie_nazwisko"])}</a><small>{e(p["funkcja"])}'
                       f'{" · " + e(p["klub"]) if p.get("klub") else ""}</small></th><td>{_konto(p)}</td>'
                       f'<td><span class="pol-score {_poziom(r["wynik"])}">{num}</span></td>'
                       f'<td class="w">{r["faktow"]}<small>z {r["wpisow"]} wpisów</small></td><td>{_rozklad(r["werdykty"])}</td></tr>'))
    legenda = "".join(f'<span class="vk"><i class="v-{k}" aria-hidden="true"></i>{n}</span>' for k, n in P.NAZWY_WERDYKTOW.items())
    tab_wyn = ('<section class="block" id="wyniki"><h2>Wyniki</h2><p>Kolejność według wyniku. To nie jest ranking partii: wyników klubów nie liczymy.</p>'
               '<div class="tablewrap" tabindex="0" role="region" aria-labelledby="cap-wyniki"><table class="pol-table">'
               '<caption id="cap-wyniki" class="vh">Wyniki polityków według rzetelności wypowiedzi</caption>'
               '<thead><tr><th scope="col">Polityk</th><th scope="col">Konto</th><th scope="col">Wynik</th>'
               '<th scope="col">Ocenione fakty</th><th scope="col">Werdykty</th></tr></thead><tbody>'
               + "".join(w[-1] for w in sorted(wyniki)) + f'</tbody></table></div><p class="note">{legenda}</p></section>')

    kluby, mediana = P.raport_symetrii(politycy_wyn, wpisy, zrodla)
    wiersze = "".join(
        f'<tr{" class=\"warn\"" if k["rozjazd"] else ""}><th scope="row">{e(n)}</th><td class="w">{k["politykow"]}</td><td class="w">{k["kont"]}</td>'
        f'<td class="w">{k["wpisow"]}</td><td class="w">{k["faktow"]}</td><td class="w">{_l(round(k["na_konto"], 2))}</td>'
        f'<td>{"<span class=\"pill p-rep\">rozjazd</span>" if k["rozjazd"] else ""}</td></tr>'
        for n, k in sorted(kluby.items()))
    sym = ('<section class="block" id="symetria"><h2>Czy sprawdzamy wszystkich tak samo</h2>'
           f'<p>Ile ocenionych faktów przypada na jedno konto w każdym klubie. Gdy klub odstaje od mediany ({_l(round(mediana, 2))}) '
           f'ponad {_l(P.PROG_ROZJAZDU)} razy w górę lub w dół, oznaczamy rozjazd i losujemy do analizy tyle samo wpisów każdego polityka, aż się wyrówna.</p>'
           '<div class="tablewrap" tabindex="0" role="region" aria-labelledby="cap-symetria"><table>'
           '<caption id="cap-symetria" class="vh">Liczba ocenionych faktów w każdym klubie</caption>'
           '<thead><tr><th scope="col">Klub</th><th scope="col">Osób</th><th scope="col">Kont X</th><th scope="col">Wpisów</th>'
           f'<th scope="col">Ocenionych faktów</th><th scope="col">Na konto</th><th scope="col">Uwagi</th></tr></thead><tbody>{wiersze}</tbody></table></div></section>')

    szczegoly = []
    for p in politycy_wyn:
        mw = sorted((w for w in wpisy if w["polityk"] == p["id"]), key=lambda w: w["data"], reverse=True)
        z_f = [w for w in mw if w.get("twierdzenia")]
        bez = [w for w in mw if not w.get("twierdzenia")]
        if not mw:
            continue
        odsiane = ""
        if bez:
            li = "".join(f'<li><b>{e(w["data"])}</b>{e(w["tekst"])} <small>({e(w.get("powod") or P.ETAPY.get(w.get("etap"), ""))})</small></li>'
                         for w in bez)
            odsiane = f'<details class="more"><summary>Wpisy bez sprawdzalnych faktów ({len(bez)})</summary><ul class="evlist">{li}</ul></details>'
        szczegoly.append(f'<section class="block" id="{e(p["id"])}"><h2>{e(p["imie_nazwisko"])}</h2>'
                         f'<p class="note">{e(p["funkcja"])}{" · " + e(p["klub"]) if p.get("klub") else ""} · {_konto(p)}</p>'
                         + "".join(_wpis(w, po_id, zrodla) for w in z_f) + odsiane + '</section>')

    return (f'<style>{CSS}</style>' + intro + uwagi + '<div class="doc-body" style="padding-bottom:56px">' + jak + tab_wyn + sym
            + "".join(szczegoly) + _baza(prawdziwi) + SKAD + '</div>')


def _baza(prawdziwi):
    if not prawdziwi:
        return ('<section class="block" id="baza"><h2>Baza kont</h2><p>Zbieramy konta X wszystkich posłów, senatorów i ministrów: listy osób z API Sejmu, '
                'strony Senatu i Wikidata, konta z Wikidata, a potem ręczne sprawdzenie każdego konta na oficjalnej stronie. '
                'Baza pojawi się tu po pierwszym przebiegu.</p></section>')
    funkcje = {}
    for p in prawdziwi:
        for f_ in p["funkcja"].split(", "):
            funkcje[f_] = funkcje.get(f_, 0) + 1
    nazwy = {"posel": "posłów", "senator": "senatorów", "minister": "ministrów"}
    kafle = "".join(f'<div class="stat"><b>{n}</b><span>{nazwy.get(f_, f_)}</span></div>' for f_, n in sorted(funkcje.items()))
    kafle += f'<div class="stat"><b>{sum(1 for p in prawdziwi if p["konto_x"])}</b><span>z kontem X</span></div>'
    rz = "".join(f'<tr><th scope="row">{e(p["imie_nazwisko"])}<small>{e(p["funkcja"])}</small></th><td>{e(p["klub"])}</td><td>{_konto(p)}</td>'
                 f'<td class="why">{e(STATUSY.get(p["status_konta"], p["status_konta"]))}'
                 + (f' <a class="ev" href="{e(p["zrodlo_konta"])}" target="_blank" rel="noopener">źródło</a>' if p.get("zrodlo_konta") else "")
                 + '</td></tr>' for p in prawdziwi)
    return ('<section class="block" id="baza"><h2>Baza kont</h2>'
            f'<div class="stat-row">{kafle}</div><p>Status konta: <b>potwierdzone</b> = sprawdzone ręcznie na oficjalnej stronie '
            'lub profilu z oznaczeniem urzędowym; <b>Wikidata</b> = dopasowane automatycznie, czeka na sprawdzenie.</p>'
            '<div class="toolbar"><label for="szukaj">Szukaj polityka lub klubu</label>'
            '<input id="szukaj" class="search" type="search" autocomplete="off"></div>'
            '<div class="tablewrap" tabindex="0" role="region" aria-labelledby="cap-konta"><table class="pol-table">'
            '<caption id="cap-konta" class="vh">Konta X posłów, senatorów i ministrów</caption>'
            '<thead><tr><th scope="col">Osoba</th><th scope="col">Klub</th><th scope="col">Konto X</th><th scope="col">Status</th></tr></thead>'
            f'<tbody>{rz}</tbody></table></div></section>')


SKAD = ('<section class="block" id="skad"><h2>Skąd bierzemy wpisy</h2><p>Płatnego API X nie używamy. Wpisy trafiają do nas za darmo:</p>'
        '<ol class="steps"><li><div><b>Losowa próbka.</b> Co miesiąc tyle samo wpisów każdego polityka, zebranych w przeglądarce '
        'i wczytanych z pliku. Ziarno losowania publikujemy.</div></li>'
        '<li><div><b>Zgłoszenia.</b> Link do wpisu wystarczy: treść pobieramy przez publiczny podgląd wpisów X (oEmbed).</div></li>'
        '<li><div><b>Fact-checki.</b> Gdy Demagog, Konkret24 albo FakeNews.pl sprawdzi wpis polityka z bazy, bierzemy ich werdykt z linkiem.</div></li></ol></section>')
