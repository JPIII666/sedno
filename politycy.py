"""Ocena rzetelności wypowiedzi polityków (wpisy na X). Werdykt liczy kod, nie AI.

Lejek, żeby nie wydawać tokenów na wpisy bez faktów:
0. Filtr bez AI (bramka): odpada retweet, sam link, kilka słów i wpis bez żadnego
   znacznika faktu (liczby, daty, ustawy, głosowania, "wzrósł", "najwyższy"...). Koszt 0.
1. AI (najtańszy model, wiele wpisów w jednym zapytaniu) mówi, czy wpis zawiera fakt,
   który da się sprawdzić, i wypisuje tylko te fakty. Opinii nie przepisuje.
2. Do każdego faktu kod szuka źródeł: artykuły z archiwum mediów z naszej bazy
   (podobieństwo słów, bez AI) i dokumenty pierwotne dodane ręcznie. Brak kandydatów = brak wydatku.
3. AI czyta kandydatów i mówi, czy źródło potwierdza, przeczy, potwierdza częściowo czy nie dotyczy,
   i MUSI podać dosłowny cytat. Kod sprawdza, że cytat jest w tekście źródła; bez tego dowód odpada.
4. Werdykt liczy kod z rzetelności źródeł (te same progi co dla faktów na stronie głównej):
   prawda = potwierdza dokument pierwotny albo źródło 80+ i drugie, niezależne 60+, i nikt
   wiarygodny nie przeczy. Fałsz symetrycznie. Wiarygodne źródła po obu stronach = "sporne".
   Za mało źródeł = "niezweryfikowane". Fact-check (Demagog itd.) liczy się jak dokument pierwotny.
5. Wynik polityka 0–100 to średnia punktów z 24 miesięcy (nowsze ważą więcej), ściągnięta
   do 50, dopóki faktów jest mało. Nazwiska, partie i loginy są przed AI maskowane.
"""
import csv
import datetime as dt
import json
import math
import os
import random
import re
import unicodedata
from collections import Counter
from urllib.parse import urlparse

import ustawienia as U

KATALOG = os.path.join(U.KATALOG, "dane", "politycy")
PLIK_POLITYCY = os.path.join(KATALOG, "politycy.csv")
PLIK_WPISY = os.path.join(KATALOG, "wpisy.json")
PLIK_ARCHIWUM = os.path.join(KATALOG, "archiwum_artykulow.json")
PLIK_DEMO = os.path.join(U.KATALOG, "dane", "politycy_demo.json")

POLA_POLITYKA = ["id", "imie_nazwisko", "funkcja", "klub", "okreg", "konto_x", "zrodlo_konta",
                 "status_konta", "data_sprawdzenia", "zrodlo_danych", "uwagi"]

# --- Reguły (zmieniaj śmiało, wszystko jest jawne) -----------------------------------

WERDYKTY = {"prawda": 1.0, "czesciowa_prawda": 0.5, "manipulacja": 0.25, "falsz": 0.0}  # punkty
NAZWY_WERDYKTOW = {"prawda": "Prawda", "czesciowa_prawda": "Częściowa prawda", "manipulacja": "Manipulacja",
                   "falsz": "Fałsz", "sporne": "Sporne", "niezweryfikowane": "Niezweryfikowane"}
STANOWISKA = {"potwierdza": "potwierdza", "czesciowo": "potwierdza częściowo", "przeczy": "przeczy",
              "nie_dotyczy": "nie dotyczy"}
ETAPY = {"odrzucony_filtr": "odrzucone przez filtr bez AI", "bez_faktow": "AI: brak sprawdzalnych faktów",
         "z_faktami": "zawierają sprawdzalne fakty", "nowy": "czekają na analizę"}

PUNKTY_PO_SPROSTOWANIU = 0.5   # kto sam publicznie poprawi fałsz albo manipulację, dostaje 0,5
OKNO_DNI = 730                 # liczymy wypowiedzi z ostatnich 24 miesięcy
POLOWA_WAGI_DNI = 365          # wypowiedź sprzed roku waży połowę tego, co dzisiejsza
PRIOR_FAKTOW = 4               # "wirtualne" fakty po 0,5, żeby 2-3 werdykty nie dawały 0 albo 100
MIN_FAKTOW = 5                 # wynik pokazujemy od tylu ocenionych faktów
PROG_ROZJAZDU = 2.0            # raport symetrii: klub analizowany 2x częściej/rzadziej niż mediana

# Szukanie źródeł (bez AI)
PROG_KANDYDATA = 0.12          # minimalne podobieństwo słów faktu i artykułu (0–1)
MAX_KANDYDATOW = 5             # najwyżej tyle źródeł na fakt idzie do AI (koszt!)
DNI_ARCHIWUM = 400             # tyle dni trzymamy artykuły w archiwum
WPISOW_NA_ZAPYTANIE = 20       # etap 1: tyle wpisów w jednym zapytaniu do AI

FACT_CHECKERY = {"demagog.org.pl": "Demagog", "konkret24.tvn24.pl": "Konkret24",
                 "fakenews.pl": "FakeNews.pl", "sprawdzam.afp.com": "AFP Sprawdzam"}
ZRODLA_PIERWOTNE = (
    "stat.gov.pl", "gov.pl", "sejm.gov.pl", "senat.gov.pl", "prezydent.pl", "dziennikustaw.gov.pl",
    "monitorpolski.gov.pl", "pkw.gov.pl", "nbp.pl", "nik.gov.pl", "trybunal.gov.pl", "sn.pl", "saos.org.pl",
    "zus.pl", "dane.gov.pl", "ec.europa.eu", "eur-lex.europa.eu", "europarl.europa.eu", "oecd.org", "imf.org",
    "worldbank.org", "who.int", "un.org", "nato.int",
)


def _domena(url):
    try:
        d = urlparse(url or "").netloc.lower()
    except ValueError:
        return ""
    return d[4:] if d.startswith("www.") else d


def rodzaj_dowodu(url):
    """'fact_checker', 'zrodlo_pierwotne' albo None."""
    d = _domena(url)
    if not d:
        return None
    if any(d == f or d.endswith("." + f) for f in FACT_CHECKERY):
        return "fact_checker"
    if any(d == z or d.endswith("." + z) for z in ZRODLA_PIERWOTNE):
        return "zrodlo_pierwotne"
    return None


# --- Etap 0: filtr bez AI ---------------------------------------------------------------

ZNACZNIKI = re.compile(
    r"\d|procent|\bzł|złotych|\bmln|\bmld|\btys|\beur(o|a)?\b|dolar|\bPLN|ustaw|rozporządz|głosowa|przyjął|przyjęła|przyjęto|"
    r"uchwal|podpisa|wzr[oó]s|spad[łl]|zmniejsz|zwiększ|podwoi|najwyższ|najniższ|najwięcej|najmniej|rekord|"
    r"budżet|deficyt|dług|inflacj|bezroboc|podat|emerytur|płac|wynagrodz|\bPKB|\bGUS|\bNBP|Eurostat|\bNIK\b|"
    r"\bsąd|wyrok|trybunał|raport|\bdane\b|statystyk|sondaż|\bwybor|frekwencj|\bstycz|\blut(y|ego|ym)\b|\bmar(zec|ca|cu)\b|"
    r"\bkwie(cień|tnia|tniu)\b|\bmaj(a|u)?\b|\bczerw(iec|ca|cu)\b|\blip(iec|ca|cu)\b|\bsierp|\bwrze(sień|śnia|śniu)\b|"
    r"\bpaździern|\blistopad|\bgrud|\bwczoraj|\bdziś rano|zatrzyma|aresztowa|oskarż|kontrakt|umow[aęy]|"
    r"pierwszy raz|nigdy wcześniej|jako jedyn", re.IGNORECASE)


def bramka(tekst):
    """Zwraca None, gdy wpis idzie dalej, albo powód odrzucenia. Bez AI, bez kosztów."""
    if re.match(r"\s*RT @", tekst):
        return "podanie dalej cudzego wpisu"
    czysty = re.sub(r"https?://\S+|[@#]\w+", " ", tekst)
    slowa = re.findall(r"[^\W\d_]{2,}|\d+", czysty)
    if len(slowa) < 6:
        return "za krótki (mniej niż 6 słów)"
    if not ZNACZNIKI.search(czysty):
        return "brak liczb, dat, nazw instytucji i innych znaczników faktu"
    return None


# --- Etap 2: szukanie źródeł w archiwum (bez AI) ------------------------------------------

_STOP = set("""a aby ale albo ani bez bo by być był była było były będzie będą co czy dla do gdy gdzie go i ich ile
im jak jako jej jest jeszcze jego już kiedy kto która które który ma mają może można na nad nas nie niż o od oraz
po pod przed przez przy się są ta tak także tam te tego tej ten też to tu tym tylko w we z za ze że żeby""".split())


def _slowa(tekst):
    return [s[:6] for s in re.findall(r"[a-ząćęłńóśźż0-9]+", tekst.lower()) if len(s) >= 3 and s not in _STOP]


def znajdz_kandydatow(fakt, data, archiwum, zrodla, dni=60):
    """Artykuły z archiwum najbardziej podobne do faktu, z okna +-dni od wpisu, najwyżej jeden
    na właściciela (niezależność). Zwraca listę (podobieństwo, artykuł)."""
    d0 = _data(data)
    okno = [a for a in archiwum if a.get("zrodlo_id") in zrodla
            and abs((dt.date.fromtimestamp(a["czas"]) - d0).days) <= dni]
    if not okno:
        return []
    dok = [Counter(_slowa(a["tytul"] + " " + a.get("lead", ""))) for a in okno]
    df = Counter(s for d in dok for s in d)
    n = len(dok) + 1
    idf = lambda s: math.log(n / (1 + df.get(s, 0))) + 1

    def wektor(c):
        v = {s: (1 + math.log(k)) * idf(s) for s, k in c.items()}
        norma = math.sqrt(sum(x * x for x in v.values())) or 1
        return {s: x / norma for s, x in v.items()}

    q = wektor(Counter(_slowa(fakt)))
    wyniki = sorted(((sum(x * wektor(d).get(s, 0) for s, x in q.items()), a) for d, a in zip(dok, okno)),
                    key=lambda p: -p[0])
    out, grupy = [], set()
    for p, a in wyniki:
        g = zrodla[a["zrodlo_id"]]["grupa"]
        if p < PROG_KANDYDATA or len(out) >= MAX_KANDYDATOW:
            break
        if g not in grupy:
            grupy.add(g)
            out.append((round(p, 3), a))
    return out


def _norm(t):
    t = unicodedata.normalize("NFC", t).lower()
    t = re.sub(r"[„”“\"'’‘«»]", "", t)
    return re.sub(r"\s+", " ", t).strip()


def cytat_jest_w(cytat, tekst):
    """Kod sprawdza, że AI nie zmyśliło cytatu: musi być dosłownie w tekście źródła (min. 20 znaków)."""
    c = _norm(cytat or "")
    return len(c) >= 20 and c in _norm(tekst or "")


# --- Etap 4: werdykt liczy kod ------------------------------------------------------------------

def _waga_dowodu(d, zrodla):
    """(siła, grupa niezależności) albo None, gdy dowód się nie liczy."""
    if d.get("kto") == "ai" and not d.get("cytat_sprawdzony"):
        return None
    r = rodzaj_dowodu(d.get("url"))
    if r:
        return 100, "pierwotne:" + _domena(d["url"])
    z = zrodla.get(d.get("zrodlo_id") or "")
    if not z:
        return None
    return (z["wynik"] if z.get("wynik") is not None else U.WYNIK_ZASTEPCZY), z["grupa"]


def _silna(strona):
    """Dokument pierwotny albo źródło 80+ i drugie, niezależne 60+ (jak na stronie głównej)."""
    if any(s >= 100 for s, _ in strona):
        return True
    for s, g in strona:
        if s >= U.PROG_WYSOKI and any(s2 >= U.PROG_UMIARKOWANY and g2 != g for s2, g2 in strona):
            return True
    return False


def _slaba(strona):
    return any(s >= U.PROG_UMIARKOWANY for s, _ in strona)


def ustal_werdykt(t, zrodla):
    """Twierdzenie -> (werdykt, uzasadnienie). Najpierw ręczny werdykt z dowodem, potem reguła na źródłach."""
    r = t.get("werdykt_reczny") or {}
    if r.get("werdykt") in WERDYKTY and rodzaj_dowodu(r.get("dowod_url")):
        return r["werdykt"], "Werdykt " + ("fact-checkera" if rodzaj_dowodu(r["dowod_url"]) == "fact_checker"
                                           else "redakcji na podstawie dokumentu pierwotnego") + "."
    strony = {"potwierdza": [], "czesciowo": [], "przeczy": []}
    for d in t.get("dowody", []):
        w = _waga_dowodu(d, zrodla)
        if w and d.get("stanowisko") in strony:
            strony[d["stanowisko"]].append(w)
    P, C, N = strony["potwierdza"], strony["czesciowo"], strony["przeczy"]
    pierw_tak = any(s >= 100 for s, _ in P + C)
    pierw_nie = any(s >= 100 for s, _ in N)
    if pierw_tak and pierw_nie:
        return "sporne", "Dokumenty pierwotne mówią co innego."
    if pierw_nie:
        return "falsz", "Przeczy mu dokument pierwotny."
    if pierw_tak:
        if any(s >= 100 for s, _ in P):
            return "prawda", "Potwierdza go dokument pierwotny."
        return "czesciowa_prawda", "Dokument pierwotny potwierdza go tylko częściowo."
    if _silna(P + C) and _slaba(N) or _silna(N) and _slaba(P + C):
        return "sporne", "Rzetelne źródła są po obu stronach."
    if _silna(P) and not C:
        return "prawda", "Potwierdzają go niezależne, rzetelne źródła."
    if _silna(P + C):
        return "czesciowa_prawda", "Rzetelne źródła potwierdzają go częściowo."
    if _silna(N):
        return "falsz", "Przeczą mu niezależne, rzetelne źródła."
    return "niezweryfikowane", "Za mało niezależnych, rzetelnych źródeł."


def sprawdz_twierdzenie(t, zrodla):
    """Kopia twierdzenia z polami werdykt_przyjety, punkty (None = nie liczy się), uwaga_kodu."""
    t = dict(t)
    t["werdykt_przyjety"], t["punkty"], t["uwaga_kodu"] = None, None, ""
    if t.get("typ", "fakt") != "fakt":
        return t
    w, why = ustal_werdykt(t, zrodla)
    t["werdykt_przyjety"], t["uwaga_kodu"] = w, why
    if w in WERDYKTY:
        p = WERDYKTY[w]
        if t.get("sprostowanie_url") and w in ("falsz", "manipulacja"):
            p = max(p, PUNKTY_PO_SPROSTOWANIU)
            t["uwaga_kodu"] += " Autor sam sprostował wypowiedź, więc liczymy 0,5."
        t["punkty"] = p
    return t


def _data(s):
    return dt.date.fromisoformat(str(s)[:10])


def wynik_polityka(wpisy, zrodla, dzis=None):
    """Wpisy jednego polityka -> wynik (None = za mało danych) i liczby do pokazania."""
    dzis = dzis or dt.date.today()
    suma_w = suma_wp = 0.0
    licz = {k: 0 for k in NAZWY_WERDYKTOW}
    etapy = {k: 0 for k in ETAPY}
    faktow = 0
    for wpis in wpisy:
        etapy[wpis.get("etap", "z_faktami")] += 1
        wiek = (dzis - _data(wpis["data"])).days
        for t in wpis.get("twierdzenia", []):
            t = sprawdz_twierdzenie(t, zrodla)
            if t["werdykt_przyjety"]:
                licz[t["werdykt_przyjety"]] += 1
            if t["punkty"] is None or not 0 <= wiek <= OKNO_DNI:
                continue
            w = 0.5 ** (wiek / POLOWA_WAGI_DNI)
            suma_w += w
            suma_wp += w * t["punkty"]
            faktow += 1
    wynik = round(100 * (suma_wp + PRIOR_FAKTOW * 0.5) / (suma_w + PRIOR_FAKTOW), 1) if faktow >= MIN_FAKTOW else None
    return {"wynik": wynik, "faktow": faktow, "werdykty": licz, "etapy": etapy, "wpisow": len(wpisy)}


def raport_symetrii(politycy, wpisy, zrodla):
    """Na klub: osoby, konta, wpisy przeanalizowane, fakty ocenione. Ostrzega, gdy klub ma
    wyraźnie więcej lub mniej ocenionych faktów na konto niż mediana."""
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
        k["faktow"] += sum(1 for t in w.get("twierdzenia", []) if sprawdz_twierdzenie(t, zrodla)["punkty"] is not None)
    for k in kluby.values():
        k["na_konto"] = k["faktow"] / k["kont"] if k["kont"] else 0
    wartosci = sorted(k["na_konto"] for k in kluby.values() if k["kont"])
    mediana = wartosci[len(wartosci) // 2] if wartosci else 0
    for k in kluby.values():
        k["rozjazd"] = bool(mediana and k["kont"] and
                            (k["na_konto"] > mediana * PROG_ROZJAZDU or k["na_konto"] < mediana / PROG_ROZJAZDU))
    return kluby, mediana


def wylosuj_probke(wpisy_po_polityku, na_osobe, ziarno):
    """Każdy polityk dostaje tyle samo losowych wpisów do analizy, niezależnie od partii.
    Ziarno publikujemy, więc każdy może powtórzyć losowanie."""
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


# --- AI: etap 1 (czy są fakty) i etap 3 (stanowisko źródła) ---------------------------------------

SYSTEM_FAKTY = """Dostajesz ponumerowane wpisy polityków z serwisu X. Nazwiska, ugrupowania i loginy są zamaskowane; nie zgaduj ich.
Dla każdego wpisu zdecyduj, czy zawiera FAKT, który da się sprawdzić w danych, dokumentach albo relacjach mediów
(liczby, daty, kto co zrobił lub powiedział, co jest w ustawie, wynik głosowania). Opinie, oceny, obietnice, prognozy,
pytania retoryczne i apele NIE są faktami: pomiń je i nic o nich nie pisz.
Dla wpisów z faktami wypisz każdy fakt jako krótkie, neutralne zdanie, które da się sprawdzić bez czytania wpisu
(dopisz, czego dotyczy i kiedy, jeśli wynika to z wpisu). Podaj, gdzie go sprawdzić (np. GUS, ISAP, głosowania Sejmu).
Nie oceniaj prawdziwości. Pisz po polsku."""

SCHEMAT_FAKTY = {
    "type": "object", "additionalProperties": False, "required": ["wpisy"],
    "properties": {"wpisy": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["nr", "fakty"],
        "properties": {"nr": {"type": "integer"}, "fakty": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["tresc", "gdzie_sprawdzic"],
            "properties": {"tresc": {"type": "string"}, "gdzie_sprawdzic": {"type": "string"}}}}}}}},
}

SYSTEM_STANOWISKO = """Dostajesz jedno twierdzenie i kilka ponumerowanych fragmentów źródeł.
Dla każdego źródła określ stanowisko wobec twierdzenia:
- potwierdza: źródło podaje to samo (te same liczby, daty, osoby, zdarzenie),
- czesciowo: zgadza się w części, ale różni się istotnym szczegółem (liczba, data, zakres),
- przeczy: źródło podaje coś, co wyklucza twierdzenie,
- nie_dotyczy: źródło mówi o czymś innym albo nie pozwala tego ocenić.
Przy potwierdza, czesciowo i przeczy MUSISZ przepisać dosłowny cytat ze źródła (co najmniej kilka słów), na którym się opierasz.
Bez dosłownego cytatu wybierz nie_dotyczy. Nie korzystaj z własnej wiedzy, tylko z fragmentów."""

SCHEMAT_STANOWISKO = {
    "type": "object", "additionalProperties": False, "required": ["zrodla"],
    "properties": {"zrodla": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["nr", "stanowisko", "cytat"],
        "properties": {"nr": {"type": "integer"}, "stanowisko": {"type": "string", "enum": list(STANOWISKA)},
                       "cytat": {"type": "string"}}}}},
}


class KlientAI:
    def __init__(self, model=None):
        import anthropic
        self.k, self.model = anthropic.Anthropic(), model or U.RADA_MODEL
        self.tokeny = [0, 0]

    def zapytaj(self, system, tresc, schemat):
        odp = self.k.messages.create(
            model=self.model, max_tokens=8000, system=system, messages=[{"role": "user", "content": tresc}],
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": schemat}})
        if odp.stop_reason in ("refusal", "max_tokens"):
            raise RuntimeError(f"AI nie odpowiedziało ({odp.stop_reason})")
        self.tokeny[0] += odp.usage.input_tokens
        self.tokeny[1] += odp.usage.output_tokens
        return json.loads(next(b.text for b in odp.content if b.type == "text"))


class KlientNaSucho:
    """Udaje AI bez kosztów: zdanie z liczbą = fakt; stanowisko zawsze nie_dotyczy. Wyniki NIE są oceną."""
    model = "na-sucho"
    tokeny = [0, 0]

    def zapytaj(self, system, tresc, schemat):
        if system is SYSTEM_FAKTY:
            out = []
            for nr, tekst in re.findall(r"^\[(\d+)\] (.*)$", tresc, re.M):
                zd = [z.strip() for z in re.split(r"(?<=[.!?])\s+", tekst) if re.search(r"\d", z) and len(z) > 15]
                out.append({"nr": int(nr), "fakty": [{"tresc": z, "gdzie_sprawdzic": "[na sucho]"} for z in zd]})
            return {"wpisy": out}
        return {"zrodla": [{"nr": int(n), "stanowisko": "nie_dotyczy", "cytat": ""}
                           for n in re.findall(r"^\[(\d+)\]", tresc, re.M)]}


def wyodrebnij_fakty(wpisy, politycy, klient):
    """Etap 1, partiami po WPISOW_NA_ZAPYTANIE. wpisy: lista słowników z 'tekst'. Zwraca listy faktów."""
    wynik = []
    for i in range(0, len(wpisy), WPISOW_NA_ZAPYTANIE):
        partia = wpisy[i:i + WPISOW_NA_ZAPYTANIE]
        tresc = "\n".join(f"[{n}] " + maskuj(w["tekst"], politycy).replace("\n", " ") for n, w in enumerate(partia, 1))
        odp = {x["nr"]: x["fakty"] for x in klient.zapytaj(SYSTEM_FAKTY, tresc, SCHEMAT_FAKTY)["wpisy"]}
        wynik += [odp.get(n, []) for n in range(1, len(partia) + 1)]
    return wynik


def ocen_zrodla(fakt, kandydaci, klient):
    """Etap 3. kandydaci: lista (artykuł, tekst). Zwraca dowody; cytat sprawdza kod."""
    tresc = f"Twierdzenie: {fakt}\n\n" + "\n\n".join(f"[{n}] {t[:1500]}" for n, (_, t) in enumerate(kandydaci, 1))
    dowody = []
    for o in klient.zapytaj(SYSTEM_STANOWISKO, tresc, SCHEMAT_STANOWISKO)["zrodla"]:
        if not 1 <= o["nr"] <= len(kandydaci) or o["stanowisko"] == "nie_dotyczy":
            continue
        a, tekst = kandydaci[o["nr"] - 1]
        dowody.append({"url": a["link"], "zrodlo_id": a["zrodlo_id"], "tytul": a["tytul"], "stanowisko": o["stanowisko"],
                       "cytat": o["cytat"], "kto": "ai", "cytat_sprawdzony": cytat_jest_w(o["cytat"], tekst)})
    return dowody


def dopisz_do_archiwum(artykuly, plik=PLIK_ARCHIWUM):
    """Zachowuje tytuły i leady artykułów z RSS, żeby było z czym porównywać wypowiedzi polityków."""
    arch = {a["id"]: a for a in wczytaj_json(plik, [])}
    for a in artykuly:
        arch.setdefault(a["id"], {k: a.get(k) for k in ("id", "zrodlo_id", "tytul", "lead", "link", "czas")})
    granica = dt.datetime.now().timestamp() - DNI_ARCHIWUM * 86400
    zapisz_json([a for a in arch.values() if a["czas"] >= granica], plik)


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


def wczytaj_json(plik, domyslnie):
    if not os.path.exists(plik):
        return domyslnie
    with open(plik, encoding="utf-8") as f:
        return json.load(f)


def zapisz_json(dane, plik):
    os.makedirs(os.path.dirname(plik), exist_ok=True)
    with open(plik, "w", encoding="utf-8") as f:
        json.dump(dane, f, ensure_ascii=False, indent=1)
