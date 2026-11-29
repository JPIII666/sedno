"""Ocena rzetelności wypowiedzi polityków (wpisy na X). Wynik liczy kod, nie AI.

Jak to działa (szczegóły na podstronie politycy.html i w README):
1. Wpis polityka rozbijamy na twierdzenia. Każde ma typ: fakt (sprawdzalny), opinia,
   obietnica, prognoza albo niesprawdzalne. Do wyniku liczą się tylko fakty.
2. Fakt dostaje werdykt: prawda, częściowa prawda, manipulacja albo fałsz.
   Werdykt liczy się TYLKO z linkiem do dowodu: artykułu fact-checkera
   (Demagog, Konkret24, FakeNews.pl, AFP Sprawdzam) albo źródła pierwotnego
   (GUS, ISAP, Sejm, Eurostat...). Werdykt bez takiego linku, albo zaproponowany
   przez AI i niezatwierdzony przez człowieka, kod zamienia na "niezweryfikowane".
3. Wynik polityka 0–100 to średnia punktów z ostatnich 24 miesięcy (nowsze ważą więcej),
   ściągnięta do środka (50), dopóki sprawdzonych faktów jest mało. Pokazujemy go
   dopiero od MIN_FAKTOW sprawdzonych faktów.
4. Te same reguły dla wszystkich. Przed wysłaniem do AI nazwiska, partie i loginy
   są zamaskowane. Raport symetrii pokazuje, czy któryś klub nie jest sprawdzany
   częściej niż inne (tego błędu fact-checkerzy nie unikają, więc go pokazujemy).
"""
import csv
import datetime as dt
import json
import os
import random
import re
from urllib.parse import urlparse

import ustawienia as U

KATALOG = os.path.join(U.KATALOG, "dane", "politycy")
PLIK_POLITYCY = os.path.join(KATALOG, "politycy.csv")
PLIK_WPISY = os.path.join(KATALOG, "wpisy.json")
PLIK_DEMO = os.path.join(U.KATALOG, "dane", "politycy_demo.json")

POLA_POLITYKA = ["id", "imie_nazwisko", "funkcja", "klub", "okreg", "konto_x", "zrodlo_konta",
                 "status_konta", "data_sprawdzenia", "zrodlo_danych", "uwagi"]

# --- Reguły (zmieniaj śmiało, wszystko jest jawne) -----------------------------------

WERDYKTY = {  # punkty za werdykt
    "prawda": 1.0,
    "czesciowa_prawda": 0.5,
    "manipulacja": 0.25,  # prawdziwe dane w mylącym kontekście
    "falsz": 0.0,
}
NAZWY_WERDYKTOW = {"prawda": "Prawda", "czesciowa_prawda": "Częściowa prawda", "manipulacja": "Manipulacja",
                   "falsz": "Fałsz", "niezweryfikowane": "Niezweryfikowane"}
TYPY = {"fakt": "Fakt sprawdzalny", "opinia": "Opinia", "obietnica": "Obietnica",
        "prognoza": "Prognoza", "niesprawdzalne": "Niesprawdzalne"}

# Sprostowanie: kto sam publicznie poprawi fałsz albo manipulację, dostaje 0,5 zamiast 0/0,25.
PUNKTY_PO_SPROSTOWANIU = 0.5

OKNO_DNI = 730          # liczymy wypowiedzi z ostatnich 24 miesięcy
POLOWA_WAGI_DNI = 365   # wypowiedź sprzed roku waży połowę tego, co dzisiejsza
PRIOR_FAKTOW = 4        # tyle "wirtualnych" faktów po 0,5 dokładamy, żeby 2-3 werdykty nie dawały 0 albo 100
MIN_FAKTOW = 5          # wynik pokazujemy od tylu sprawdzonych faktów
PROG_ROZJAZDU = 2.0     # raport symetrii: klub sprawdzany 2x częściej/rzadziej niż mediana = ostrzeżenie

FACT_CHECKERY = {  # domena -> nazwa (sygnatariusze IFCN lub EFCSN działający w Polsce)
    "demagog.org.pl": "Demagog",
    "konkret24.tvn24.pl": "Konkret24",
    "fakenews.pl": "FakeNews.pl",
    "sprawdzam.afp.com": "AFP Sprawdzam",
}
# Źródła pierwotne: dokumenty i dane, a nie czyjeś opinie o nich.
ZRODLA_PIERWOTNE = (
    "stat.gov.pl", "bdl.stat.gov.pl", "gov.pl", "isap.sejm.gov.pl", "sejm.gov.pl", "api.sejm.gov.pl", "senat.gov.pl",
    "prezydent.pl", "dziennikustaw.gov.pl", "monitorpolski.gov.pl", "pkw.gov.pl", "nbp.pl", "nik.gov.pl",
    "trybunal.gov.pl", "sn.pl", "orzeczenia.ms.gov.pl", "saos.org.pl", "zus.pl", "mf.gov.pl", "dane.gov.pl",
    "ec.europa.eu", "eur-lex.europa.eu", "europarl.europa.eu", "oecd.org", "imf.org", "worldbank.org", "who.int",
    "un.org", "nato.int",
)


def _domena(url):
    try:
        d = urlparse(url).netloc.lower()
    except ValueError:
        return ""
    return d[4:] if d.startswith("www.") else d


def rodzaj_dowodu(url):
    """'fact_checker', 'zrodlo_pierwotne' albo None (dowód się nie liczy)."""
    d = _domena(url or "")
    if not d:
        return None
    if any(d == f or d.endswith("." + f) for f in FACT_CHECKERY):
        return "fact_checker"
    if any(d == z or d.endswith("." + z) for z in ZRODLA_PIERWOTNE):
        return "zrodlo_pierwotne"
    return None


def sprawdz_twierdzenie(t):
    """Stosuje reguły do jednego twierdzenia. Zwraca kopię z polami:
    werdykt_przyjety, punkty (None = nie liczy się do wyniku), uwaga_kodu."""
    t = dict(t)
    t["werdykt_przyjety"], t["punkty"], t["uwaga_kodu"] = None, None, ""
    if t.get("typ") != "fakt":
        return t  # opinie, obietnice, prognozy pokazujemy, ale nie oceniamy
    w = t.get("werdykt")
    if w not in WERDYKTY:
        t["werdykt_przyjety"] = "niezweryfikowane"
        return t
    dowod = rodzaj_dowodu(t.get("dowod_url"))
    if dowod is None:
        t["werdykt_przyjety"] = "niezweryfikowane"
        t["uwaga_kodu"] = "Werdykt bez linku do fact-checkera ani źródła pierwotnego nie liczy się do wyniku."
        return t
    if t.get("kto") == "ai" and not t.get("zatwierdzil"):
        t["werdykt_przyjety"] = "niezweryfikowane"
        t["uwaga_kodu"] = "Propozycja AI, czeka na sprawdzenie przez człowieka."
        return t
    t["werdykt_przyjety"] = w
    t["rodzaj_dowodu"] = dowod
    p = WERDYKTY[w]
    if t.get("sprostowanie_url") and w in ("falsz", "manipulacja"):
        p = max(p, PUNKTY_PO_SPROSTOWANIU)
        t["uwaga_kodu"] = "Autor sam sprostował wypowiedź, więc liczymy 0,5."
    t["punkty"] = p
    return t


def _data(s):
    return dt.date.fromisoformat(str(s)[:10])


def wynik_polityka(wpisy, dzis=None):
    """wpisy jednego polityka -> słownik z wynikiem i liczbami. Wynik None = za mało danych."""
    dzis = dzis or dt.date.today()
    suma_w = suma_wp = 0.0
    licz = {k: 0 for k in NAZWY_WERDYKTOW}
    typy = {k: 0 for k in TYPY}
    faktow = 0
    for wpis in wpisy:
        wiek = (dzis - _data(wpis["data"])).days
        for t in wpis["twierdzenia"]:
            t = sprawdz_twierdzenie(t)
            typy[t.get("typ", "niesprawdzalne") if t.get("typ") in TYPY else "niesprawdzalne"] += 1
            if t["werdykt_przyjety"]:
                licz[t["werdykt_przyjety"]] += 1
            if t["punkty"] is None or wiek > OKNO_DNI or wiek < 0:
                continue
            w = 0.5 ** (wiek / POLOWA_WAGI_DNI)
            suma_w += w
            suma_wp += w * t["punkty"]
            faktow += 1
    wynik = None
    if faktow >= MIN_FAKTOW:
        wynik = round(100 * (suma_wp + PRIOR_FAKTOW * 0.5) / (suma_w + PRIOR_FAKTOW), 1)
    surowy = round(100 * suma_wp / suma_w, 1) if suma_w else None
    return {"wynik": wynik, "surowy": surowy, "faktow": faktow, "werdykty": licz, "typy": typy,
            "wpisow": len(wpisy)}


def raport_symetrii(politycy, wpisy):
    """Na klub: ilu polityków, ile kont, ile wpisów przeanalizowanych, ile sprawdzonych faktów.
    Ostrzega, gdy klub jest sprawdzany wyraźnie częściej lub rzadziej niż mediana."""
    kluby = {}
    for p in politycy:
        k = kluby.setdefault(p.get("klub") or "bez klubu", {"politykow": 0, "kont": 0, "wpisow": 0, "faktow": 0})
        k["politykow"] += 1
        k["kont"] += 1 if p.get("konto_x") else 0
    po_id = {p["id"]: p for p in politycy}
    for w in wpisy:
        p = po_id.get(w["polityk"])
        if not p:
            continue
        k = kluby[p.get("klub") or "bez klubu"]
        k["wpisow"] += 1
        k["faktow"] += sum(1 for t in w["twierdzenia"] if sprawdz_twierdzenie(t)["punkty"] is not None)
    for k in kluby.values():
        k["na_konto"] = k["faktow"] / k["kont"] if k["kont"] else 0
    wartosci = sorted(k["na_konto"] for k in kluby.values() if k["kont"])
    mediana = wartosci[len(wartosci) // 2] if wartosci else 0
    for k in kluby.values():
        k["rozjazd"] = bool(mediana and k["kont"] and
                            (k["na_konto"] > mediana * PROG_ROZJAZDU or k["na_konto"] < mediana / PROG_ROZJAZDU))
    return kluby, mediana


def wylosuj_probke(wpisy_po_polityku, na_osobe, ziarno):
    """Symetryczna próbka do sprawdzenia: każdy polityk dostaje tyle samo losowych wpisów,
    niezależnie od partii i od tego, czy ktoś o nim pisał. Ziarno publikujemy, więc
    każdy może powtórzyć losowanie."""
    los = random.Random(ziarno)
    return {pid: los.sample(w, min(na_osobe, len(w))) for pid, w in sorted(wpisy_po_polityku.items())}


def maskuj(tekst, politycy):
    """Usuwa z tekstu nazwiska, loginy i nazwy klubów, zanim zobaczy go AI."""
    zamiany = []
    for p in politycy:
        if p.get("konto_x"):
            zamiany.append((re.escape("@" + p["konto_x"]), "[KONTO]"))
        czesci = p["imie_nazwisko"].split()
        if czesci:
            zamiany.append((re.escape(p["imie_nazwisko"]), "[OSOBA]"))
            n = czesci[-1]
            if len(n) > 3:  # odmiana: Kowalski -> Kowalskiego, Nowacka -> Nowackiej
                rdzen = n[:-1] if len(n) > 5 and n[-1].lower() in "aeiouyąęó" else n
                zamiany.append((r"\b" + re.escape(rdzen) + r"\w*", "[OSOBA]"))
        if p.get("klub") and len(p["klub"]) > 1:
            zamiany.append((r"\b" + re.escape(p["klub"]) + r"\b", "[UGRUPOWANIE]"))
    zamiany.append((r"@\w{2,15}", "[KONTO]"))
    for wzor, na in zamiany:
        tekst = re.sub(wzor, na, tekst, flags=re.IGNORECASE)
    return tekst


# --- Wyodrębnianie twierdzeń przez AI (opcjonalne) -------------------------------------

SYSTEM = """Dostajesz wpis polityka z serwisu X. Nazwiska, ugrupowania i loginy są zamaskowane i nie zgaduj ich.
Rozbij wpis na osobne twierdzenia i każdemu nadaj typ:
- fakt: da się sprawdzić w danych lub dokumentach (liczby, daty, kto co zrobił, co jest w ustawie),
- opinia: ocena, wartościowanie, interpretacja,
- obietnica: co autor lub jego strona zrobi,
- prognoza: co się stanie w przyszłości,
- niesprawdzalne: fakt, którego nie da się sprawdzić w dostępnych źródłach.
Zapisz twierdzenie neutralnie, bez przymiotników ocennych. Przy fakcie podaj, gdzie można go sprawdzić
(np. GUS, ISAP, stenogram Sejmu). NIE oceniaj prawdziwości: werdykt wydaje fact-checker albo człowiek z dowodem.
Pisz po polsku."""

SCHEMAT = {
    "type": "object", "additionalProperties": False, "required": ["twierdzenia"],
    "properties": {"twierdzenia": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["tresc", "typ", "gdzie_sprawdzic"],
        "properties": {"tresc": {"type": "string"}, "typ": {"type": "string", "enum": list(TYPY)},
                       "gdzie_sprawdzic": {"type": "string"}}}}},
}


def wyodrebnij(tekst, politycy, na_sucho=False):
    """Tekst wpisu -> lista twierdzeń (bez werdyktów). na_sucho: prosta reguła, bez kosztów."""
    tekst = maskuj(tekst, politycy)
    if na_sucho:
        zdania = [z.strip() for z in re.split(r"(?<=[.!?])\s+", tekst) if len(z.strip()) > 15]
        return [{"tresc": z, "typ": "fakt" if re.search(r"\d", z) else "opinia",
                 "gdzie_sprawdzic": "[na sucho] zdanie z liczbą uznane za fakt"} for z in zdania]
    import anthropic
    odp = anthropic.Anthropic().messages.create(
        model=U.RADA_MODEL, max_tokens=4000, system=SYSTEM,
        messages=[{"role": "user", "content": tekst}],
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMAT}})
    if odp.stop_reason in ("refusal", "max_tokens"):
        raise RuntimeError(f"AI nie odpowiedziało ({odp.stop_reason})")
    return json.loads(next(b.text for b in odp.content if b.type == "text"))["twierdzenia"]


# --- Pliki -----------------------------------------------------------------------------

def wczytaj_politykow(plik=PLIK_POLITYCY):
    if not os.path.exists(plik):
        return []
    with open(plik, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def zapisz_politykow(politycy, plik=PLIK_POLITYCY):
    os.makedirs(os.path.dirname(plik), exist_ok=True)
    with open(plik, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=POLA_POLITYKA, extrasaction="ignore")
        w.writeheader()
        w.writerows(politycy)


def wczytaj_wpisy(plik=PLIK_WPISY):
    if not os.path.exists(plik):
        return []
    with open(plik, encoding="utf-8") as f:
        return json.load(f)


def zapisz_wpisy(wpisy, plik=PLIK_WPISY):
    os.makedirs(os.path.dirname(plik), exist_ok=True)
    with open(plik, "w", encoding="utf-8") as f:
        json.dump(wpisy, f, ensure_ascii=False, indent=1)
