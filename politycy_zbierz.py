"""Zbieranie danych o politykach na X. Wszystko za darmo, bez klucza API X.

Uruchamiaj na swoim komputerze (sieć w chmurze Claude blokuje api.sejm.gov.pl i Wikidata):

    python3 politycy_zbierz.py konta
        Posłowie (API Sejmu), senatorowie (senat.gov.pl) i ministrowie (Wikidata),
        do tego ich konta X z Wikidata (właściwość P2002). Zapisuje dane/politycy/politycy.csv.
        Ręczne poprawki z dane/politycy/konta_recznie.csv mają pierwszeństwo.

    python3 politycy_zbierz.py wpis https://x.com/login/status/123 [--na-sucho]
        Pobiera treść jednego wpisu przez darmowy, publiczny oEmbed X (publish.twitter.com)
        i rozbija go na twierdzenia (AI albo --na-sucho bez kosztów). Dopisuje do dane/politycy/wpisy.json.
        Werdykty wpisujesz sam, z linkiem do fact-checku albo źródła pierwotnego.

    python3 politycy_zbierz.py fakt-checki
        Czyta RSS fact-checkerów i wypisuje artykuły o wpisach polityków z naszej bazy
        do dane/politycy/kandydaci.csv. To gotowe werdykty z dowodem do przepisania.

    python3 politycy_zbierz.py raport
        Wyniki polityków i raport symetrii (czy któryś klub nie jest sprawdzany częściej).
"""
import argparse
import csv
import datetime as dt
import html
import json
import os
import re
import sys
import unicodedata
from urllib.parse import quote

import politycy as P

UA = {"User-Agent": "Sedno-prototyp/0.1 (niekomercyjny serwis o rzetelnosci informacji)"}
SEJM = "https://api.sejm.gov.pl/sejm/term10/MP"
SENAT = "https://www.senat.gov.pl/sklad/senatorowie/"
WIKIDATA = "https://query.wikidata.org/sparql"
OEMBED = "https://publish.twitter.com/oembed?omit_script=1&dnt=true&url="
PLIK_RECZNE = os.path.join(P.KATALOG, "konta_recznie.csv")
PLIK_KANDYDACI = os.path.join(P.KATALOG, "kandydaci.csv")
KANALY_FC = {
    "Demagog": "https://demagog.org.pl/feed/",
    "FakeNews.pl": "https://fakenews.pl/feed/",
    "Konkret24": "https://konkret24.tvn24.pl/najnowsze.xml",
}

# Wszyscy Polacy z kontem X w Wikidata. Dopasowujemy potem po imieniu, nazwisku i dacie urodzenia.
Q_KONTA = """SELECT ?p ?pLabel ?x ?ur WHERE {
  ?p wdt:P31 wd:Q5; wdt:P27 wd:Q36; wdt:P2002 ?x.
  OPTIONAL { ?p wdt:P569 ?ur }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "pl,en". } }"""
# Obecni członkowie rządu: stanowisko "minister..." w Polsce, objęte od 13.12.2023, bez daty końca.
Q_MINISTROWIE = """SELECT DISTINCT ?p ?pLabel ?posLabel WHERE {
  ?p p:P39 ?st. ?st ps:P39 ?pos; pq:P580 ?od.
  FILTER NOT EXISTS { ?st pq:P582 ?do }
  FILTER(?od >= "2023-12-13T00:00:00Z"^^xsd:dateTime)
  ?pos wdt:P1001|wdt:P17 wd:Q36; rdfs:label ?l. FILTER(lang(?l) = "pl")
  FILTER(STRSTARTS(LCASE(?l), "minister") || STRSTARTS(LCASE(?l), "prezes rady ministrów") || STRSTARTS(LCASE(?l), "wiceprezes rady ministrów"))
  SERVICE wikibase:label { bd:serviceParam wikibase:language "pl". } }"""


def _get(url, **kw):
    import requests
    r = requests.get(url, headers=UA, timeout=60, **kw)
    r.raise_for_status()
    return r


def _sparql(q):
    return _get(WIKIDATA, params={"query": q, "format": "json"}).json()["results"]["bindings"]


def klucz(nazwa):
    """'Jan  Kowalski-Nowak' -> 'jan kowalski-nowak' (do porównywania nazwisk)."""
    n = unicodedata.normalize("NFC", nazwa).lower()
    return re.sub(r"\s+", " ", re.sub(r"\s*-\s*", "-", n)).strip()


def slug(nazwa):
    n = unicodedata.normalize("NFKD", nazwa.replace("ł", "l").replace("Ł", "L"))
    return re.sub(r"[^a-z0-9]+", "-", n.encode("ascii", "ignore").decode().lower()).strip("-")


# --- Listy osób ---------------------------------------------------------------------------

def poslowie():
    out = []
    for m in _get(SEJM).json():
        if not m.get("active", True):
            continue
        out.append({"id": f"posel-{m['id']}", "imie_nazwisko": m.get("firstLastName") or f"{m['firstName']} {m['lastName']}",
                    "funkcja": "posel", "klub": m.get("club", ""), "okreg": m.get("districtName", ""),
                    "_ur": m.get("birthDate", ""), "zrodlo_danych": f"{SEJM}/{m['id']}"})
    return out


def senatorowie():
    """Lista z senat.gov.pl. Strona nie ma API, więc szukamy linków do profili senatorów."""
    t = _get(SENAT).text
    out, widziane = [], set()
    for href, nazwa in re.findall(r'href="([^"]*/senatorowie/senator,[^"]+)"[^>]*>\s*([^<]{4,80}?)\s*<', t):
        nazwa = html.unescape(re.sub(r"\s+", " ", nazwa)).strip()
        if klucz(nazwa) in widziane or not re.search(r"[A-ZŁŚŻŹĆŃÓĘĄ][a-ząćęłńóśźż]+ [A-ZŁŚŻŹĆŃÓĘĄ]", nazwa):
            continue
        widziane.add(klucz(nazwa))
        url = href if href.startswith("http") else "https://www.senat.gov.pl" + href
        out.append({"id": f"senator-{slug(nazwa)}", "imie_nazwisko": nazwa, "funkcja": "senator", "klub": "",
                    "okreg": "", "_ur": "", "zrodlo_danych": url})
    return out


def ministrowie():
    out = {}
    for r in _sparql(Q_MINISTROWIE):
        nazwa = r["pLabel"]["value"]
        if re.fullmatch(r"Q\d+", nazwa):
            continue
        o = out.setdefault(klucz(nazwa), {"id": f"minister-{slug(nazwa)}", "imie_nazwisko": nazwa, "funkcja": "minister",
                                          "klub": "", "okreg": "", "_ur": "", "zrodlo_danych": r["p"]["value"],
                                          "uwagi": []})
        o["uwagi"].append(r["posLabel"]["value"])
    for o in out.values():
        o["uwagi"] = "; ".join(sorted(set(o["uwagi"])))
    return list(out.values())


def konta_wikidata():
    """klucz nazwiska -> lista (login, data urodzenia, link do Wikidata)"""
    out = {}
    for r in _sparql(Q_KONTA):
        out.setdefault(klucz(r["pLabel"]["value"]), []).append(
            (r["x"]["value"], r.get("ur", {}).get("value", "")[:10], r["p"]["value"]))
    return out


def polacz(osoby):
    """Jedna osoba = jeden wiersz, nawet gdy jest posłem i ministrem."""
    po_kluczu = {}
    for o in osoby:
        k = klucz(o["imie_nazwisko"])
        if k in po_kluczu:
            s = po_kluczu[k]
            s["funkcja"] = ", ".join(dict.fromkeys(s["funkcja"].split(", ") + [o["funkcja"]]))
            for pole in ("klub", "okreg", "_ur", "uwagi"):
                s[pole] = s.get(pole) or o.get(pole, "")
        else:
            po_kluczu[k] = dict(o)
    return list(po_kluczu.values())


def dopasuj_konta(osoby, wd, reczne, dzis):
    """Przypisuje konta X. Kolejność: ręczne (sprawdzone) > Wikidata z datą urodzenia > Wikidata po nazwisku."""
    for o in osoby:
        o.update({"konto_x": "", "zrodlo_konta": "", "status_konta": "brak", "data_sprawdzenia": dzis})
        r = reczne.get(o["id"]) or reczne.get(klucz(o["imie_nazwisko"]))
        if r:
            o.update({"konto_x": r["konto_x"].lstrip("@"), "zrodlo_konta": r.get("zrodlo_konta", ""),
                      "status_konta": r.get("status_konta") or "potwierdzone"})
            if r.get("uwagi"):
                o["uwagi"] = "; ".join(x for x in (o.get("uwagi"), r["uwagi"]) if x)
            continue
        kand = wd.get(klucz(o["imie_nazwisko"]), [])
        if o.get("_ur"):
            z_data = [k for k in kand if k[1] == o["_ur"]]
            if z_data:
                kand, status = z_data, "wikidata"
            else:
                status = "wikidata_po_nazwisku"
                kand = kand if not any(k[1] for k in kand) else []  # inna data urodzenia = inna osoba
        else:
            status = "wikidata_po_nazwisku"
        loginy = sorted({k[0] for k in kand})
        if len(loginy) == 1:
            o.update({"konto_x": loginy[0], "zrodlo_konta": kand[0][2], "status_konta": status})
        elif len(loginy) > 1:
            o.update({"status_konta": "do_sprawdzenia", "zrodlo_konta": kand[0][2],
                      "uwagi": "; ".join(x for x in (o.get("uwagi"), "kilka kont w Wikidata: " + ", ".join(loginy)) if x)})
    return osoby


def wczytaj_reczne():
    if not os.path.exists(PLIK_RECZNE):
        return {}
    with open(PLIK_RECZNE, encoding="utf-8") as f:
        out = {}
        for r in csv.DictReader(f):
            if r.get("konto_x"):
                out[r["id"] or klucz(r["imie_nazwisko"])] = r
                if r.get("imie_nazwisko"):
                    out[klucz(r["imie_nazwisko"])] = r
        return out


def cmd_konta():
    osoby, bledy = [], []
    for nazwa, f in (("posłowie (API Sejmu)", poslowie), ("senatorowie (senat.gov.pl)", senatorowie),
                     ("ministrowie (Wikidata)", ministrowie)):
        try:
            lista = f()
            print(f"  {nazwa}: {len(lista)}")
            osoby += lista
        except Exception as ex:  # jedna lista nie może zatrzymać reszty
            bledy.append(nazwa)
            print(f"  {nazwa}: BŁĄD {ex}")
    print("  konta X z Wikidata...")
    wd = konta_wikidata()
    osoby = dopasuj_konta(polacz(osoby), wd, wczytaj_reczne(), dt.date.today().isoformat())
    P.zapisz_politykow(sorted(osoby, key=lambda o: (o["funkcja"], o["imie_nazwisko"])))
    statusy = {}
    for o in osoby:
        statusy[o["status_konta"]] = statusy.get(o["status_konta"], 0) + 1
    print(f"Zapisano {len(osoby)} osób do {P.PLIK_POLITYCY}. Konta: {statusy}")
    if bledy:
        print("Nie udało się pobrać: " + ", ".join(bledy) + ". Uzupełnij ręcznie w konta_recznie.csv.")


# --- Wpisy ------------------------------------------------------------------------------------

MIESIACE_EN = "January February March April May June July August September October November December".split()


def czytaj_oembed(dane):
    """Odpowiedź oEmbed -> (login, tekst, data ISO). Działa bez klucza i bez logowania."""
    h = dane["html"]
    p = re.search(r"<p[^>]*>(.*?)</p>", h, re.S)
    tekst = html.unescape(re.sub(r"<br\s*/?>", "\n", p.group(1)) if p else "")
    tekst = re.sub(r"<[^>]+>", "", tekst).strip()
    login = dane.get("author_url", "").rstrip("/").rsplit("/", 1)[-1]
    data = ""
    m = re.search(r">(" + "|".join(MIESIACE_EN) + r") (\d{1,2}), (\d{4})</a>", h)
    if m:
        data = dt.date(int(m.group(3)), MIESIACE_EN.index(m.group(1)) + 1, int(m.group(2))).isoformat()
    return login, tekst, data


def cmd_wpis(url, na_sucho, polityk=None):
    login, tekst, data = czytaj_oembed(_get(OEMBED + quote(url, safe="")).json())
    politycy = P.wczytaj_politykow()
    if not polityk:
        polityk = next((p["id"] for p in politycy if p["konto_x"].lower() == login.lower()), None)
    if not polityk:
        sys.exit(f"Konto @{login} nie jest w dane/politycy/politycy.csv. Podaj --polityk ID.")
    wpisy = P.wczytaj_wpisy()
    if any(w["url"] == url for w in wpisy):
        sys.exit("Ten wpis już jest w wpisy.json.")
    tw = [dict(t, werdykt="", dowod_url="", kto="", zatwierdzil="", sprostowanie_url="")
          for t in P.wyodrebnij(tekst, politycy, na_sucho)]
    wpisy.append({"url": url, "polityk": polityk, "data": data or dt.date.today().isoformat(), "tekst": tekst,
                  "zrodlo_wpisu": "oembed", "twierdzenia": tw})
    P.zapisz_wpisy(wpisy)
    print(f"Dopisano wpis @{login} z {data}: {len(tw)} twierdzeń. Uzupełnij werdykty w {P.PLIK_WPISY}.")


def cmd_fakt_checki():
    import feedparser
    politycy = P.wczytaj_politykow()
    po_loginie = {p["konto_x"].lower(): p for p in politycy if p["konto_x"]}
    po_nazwisku = {klucz(p["imie_nazwisko"]): p for p in politycy}
    wiersze = []
    for fc, url in KANALY_FC.items():
        try:
            kanal = feedparser.parse(_get(url).content)
        except Exception as ex:
            print(f"  {fc}: BŁĄD {ex}")
            continue
        for w in kanal.entries:
            tresc = " ".join([w.get("title", ""), w.get("summary", "")] +
                             [c.get("value", "") for c in w.get("content", [])])
            wpisy_x = re.findall(r"https?://(?:x|twitter)\.com/(\w{1,15})/status/(\d+)", tresc)
            znalezieni = {po_loginie[l.lower()]["id"]: f"https://x.com/{l}/status/{n}"
                          for l, n in wpisy_x if l.lower() in po_loginie}
            for k, p in po_nazwisku.items():
                if p["id"] not in znalezieni and k in klucz(tresc):
                    znalezieni[p["id"]] = ""
            for pid, wpis in znalezieni.items():
                wiersze.append({"fact_checker": fc, "data": w.get("published", "")[:16], "tytul": w.get("title", ""),
                                "link": w.get("link", ""), "polityk": pid, "wpis_url": wpis})
        print(f"  {fc}: {len(kanal.entries)} artykułów")
    os.makedirs(P.KATALOG, exist_ok=True)
    with open(PLIK_KANDYDACI, "w", encoding="utf-8", newline="") as f:
        d = csv.DictWriter(f, fieldnames=["fact_checker", "data", "tytul", "link", "polityk", "wpis_url"])
        d.writeheader()
        d.writerows(wiersze)
    print(f"{len(wiersze)} artykułów o politykach z bazy -> {PLIK_KANDYDACI}")


def cmd_raport(plik_wpisow=None):
    politycy = P.wczytaj_politykow()
    wpisy = P.wczytaj_wpisy(plik_wpisow or P.PLIK_WPISY)
    if not politycy and not wpisy:
        demo = json.load(open(P.PLIK_DEMO, encoding="utf-8"))
        politycy, wpisy = demo["politycy"], demo["wpisy"]
        print("(brak prawdziwych danych, liczę na fikcyjnym przykładzie)")
    for p in politycy:
        w = P.wynik_polityka([x for x in wpisy if x["polityk"] == p["id"]])
        if w["wpisow"]:
            print(f"  {p['imie_nazwisko']:<28} wynik {w['wynik'] if w['wynik'] is not None else 'za mało danych':<15} "
                  f"faktów {w['faktow']}, wpisów {w['wpisow']}")
    kluby, mediana = P.raport_symetrii(politycy, wpisy)
    print(f"Symetria (sprawdzone fakty na konto, mediana {mediana:.2f}):")
    for k, v in sorted(kluby.items()):
        print(f"  {k:<20} kont {v['kont']:>3}  faktów {v['faktow']:>3}  na konto {v['na_konto']:.2f}"
              + ("  <- ROZJAZD" if v["rozjazd"] else ""))


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = a.add_subparsers(dest="cmd", required=True)
    s.add_parser("konta")
    w = s.add_parser("wpis")
    w.add_argument("url")
    w.add_argument("--polityk")
    w.add_argument("--na-sucho", action="store_true")
    s.add_parser("fakt-checki")
    s.add_parser("raport")
    arg = a.parse_args()
    if arg.cmd == "konta":
        cmd_konta()
    elif arg.cmd == "wpis":
        if not arg.na_sucho and not os.environ.get("ANTHROPIC_API_KEY"):
            sys.exit("Brak ANTHROPIC_API_KEY. Bez kosztów: dodaj --na-sucho.")
        cmd_wpis(arg.url, arg.na_sucho, arg.polityk)
    elif arg.cmd == "fakt-checki":
        cmd_fakt_checki()
    else:
        cmd_raport()


if __name__ == "__main__":
    main()
