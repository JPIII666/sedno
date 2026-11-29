"""Badanie jednego newsa: wklejasz link albo tekst, Sedno sprawdza, co z niego jest faktem.

Użycie (na Macu: python3):
    python badaj.py https://www.rp.pl/...        # link do artykułu
    python badaj.py --tekst plik.txt             # tekst z pliku (np. gdy strona ma paywall)
    pbpaste | python badaj.py --tekst -          # tekst ze schowka (Mac)
    python badaj.py https://... --bez-ai         # bez klucza i bez kosztów: tylko źródło i inne media

Co robi:
 1. Pobiera artykuł i rozpoznaje źródło po domenie (ocena z dane/oceny.csv).
 2. Szuka tej samej historii w innych mediach: w naszych kanałach RSS (ostatnie 36 h)
    i w Google News (starsze newsy, media spoza bazy).
 3. AI (jak w fakty.py) rozbiera news na twierdzenia, oddziela opinie i wskazuje,
    które inne artykuły podają to samo. AI NIE decyduje, co jest potwierdzone:
    status liczy kod według tej samej reguły co na stronie głównej.
 4. Zapisuje raport w dane/badania/ (Markdown i JSON) i wypisuje go na ekran.

To samo działa z formularza „Zbadaj news” w zakładce Issues (workflow badanie.yml).
Jeden news to jedno wywołanie AI, ok. 0,05–0,10 USD na Opusie, dużo mniej na Haiku.
"""
import argparse
import datetime as dt
import html
import json
import os
import re
import sys
import unicodedata
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

import grupuj
import pobierz
import ustawienia as U
import zrodla as Z

SYSTEM = """Jesteś skrupulatnym redaktorem faktów. Czytelnik przesłał news do zbadania: to zawsze [Artykuł 1]. Pozostałe artykuły pochodzą z innych mediów i być może opisują to samo wydarzenie. Twoje zadanie to rozłożyć news z artykułu 1 na sprawdzalne fakty i opinie oraz pokazać, które inne artykuły podają te same fakty.

Zasady:
1. Oceń, które artykuły (od 2 wzwyż) naprawdę dotyczą tego samego, konkretnego wydarzenia co artykuł 1. Artykuł 1 zawsze ma dotyczy=true. Artykuł o innym wydarzeniu oznacz dotyczy=false i nie używaj go dalej.
2. Twierdzenia bierz TYLKO z artykułu 1. Twierdzenie to krótkie, samodzielne zdanie o sprawdzalnym fakcie: kto, co, kiedy, gdzie, ile. Pisz neutralnie, bez przymiotników ocennych, bez słów typu "skandaliczny", "druzgocący", "kłamstwo", "sukces". Ujmij wszystkie istotne fakty z artykułu 1, także te, których nie ma nigdzie indziej.
3. Przy każdym twierdzeniu podaj numery WSZYSTKICH artykułów, które je podają (zawsze 1 oraz inne, także gdy piszą to innymi słowami). Nie dopisuj artykułu, jeśli tego tam nie ma. Nie dodawaj faktów spoza tekstów, nawet jeśli je znasz. Artykuły czasem mają tylko tytuł: wtedy przypisuj je tylko do tego, co wynika z tytułu.
4. Cytat to fakt tylko w formie "X powiedział, że ...". Treść cudzej opinii nie staje się faktem.
5. Zdania oceniające, interpretacje, przypuszczenia, prognozy i tezy redakcji z artykułu 1 wpisz do "opinie" (krótko, artykul=1). Opinii z innych artykułów nie wpisuj.
6. Gdy inny artykuł podaje inną wersję faktu z artykułu 1 (inna liczba, data, sprawca, przebieg), wpisz to do "sprzecznosci" z obiema wersjami i numerami artykułów.
7. Pole "agencja": jeśli artykuł jest wyraźnie przedrukiem lub opiera się na depeszy agencji (np. PAP, IAR, Reuters, AFP), wpisz jej nazwę; w przeciwnym razie pusty tekst.
8. "tytul" to neutralny, rzeczowy tytuł wydarzenia (do 90 znaków).
9. Oceniasz fakty, nie poglądy. Tak samo traktujesz media i polityków każdej opcji.
Pisz po polsku."""

PROG_BADANIA = 0.2           # podobieństwo słów, od którego artykuł uznajemy za kandydata
MIN_WSPOLNYCH_SLOW = 2       # ...i co najmniej tyle wspólnych słów (jedno wspólne słowo to przypadek)
MAX_PODOBNYCH = 12           # ile innych artykułów wysyłamy do AI
KATALOG_BADAN = os.path.join(U.KATALOG, "dane", "badania")
UA = pobierz.UA


# --- 1. Artykuł -------------------------------------------------------------

def domena(link):
    d = urllib.parse.urlparse(link or "").netloc.lower().split(":")[0]
    return d[4:] if d.startswith("www.") else d


def znajdz_zrodlo(link, zrodla):
    """Źródło z bazy po domenie (także subdomeny, np. wiadomosci.onet.pl -> onet.pl)."""
    d = domena(link)
    if not d:
        return None
    najlepsze = None
    for z in zrodla.values():
        zd = (z["domena"] or "").lower().removeprefix("www.")
        if zd and (d == zd or d.endswith("." + zd)):
            if najlepsze is None or len(zd) > len(najlepsze["domena"]):
                najlepsze = z
    return najlepsze


def zrodlo_spoza_bazy(link_albo_nazwa):
    """Źródło, którego nie ma w bazie: bez oceny i nie pomaga w potwierdzeniu faktu."""
    d = domena(link_albo_nazwa) or link_albo_nazwa or "nieznane"
    return {"id": "X:" + d, "nazwa": d, "domena": d, "grupa": "domena:" + d, "wynik": None, "rss_url": "",
            "tymczasowa": True, "spoza_bazy": True, "link_do_dowodow": "", "data_oceny": ""}


def _meta(tekst_html, nazwa):
    for wzor in (rf'<meta[^>]+(?:property|name)=["\']{nazwa}["\'][^>]+content=["\']([^"\']*)',
                 rf'<meta[^>]+content=["\']([^"\']*)["\'][^>]+(?:property|name)=["\']{nazwa}["\']'):
        m = re.search(wzor, tekst_html, flags=re.I)
        if m:
            return html.unescape(m.group(1)).strip()
    return ""


def pobierz_artykul(link):
    """{tytul, lead, tresc, link}. Gdy strona nie daje się pobrać, tytuł i treść są puste."""
    import requests
    try:
        r = requests.get(link, headers=UA, timeout=20)
        r.raise_for_status()
        try:
            t = r.content.decode("utf-8")
        except UnicodeDecodeError:
            t = r.text
    except Exception as e:
        print(f"  Nie pobrałem strony ({type(e).__name__}). Wklej tekst: --tekst")
        return {"tytul": "", "lead": "", "tresc": "", "link": link}
    tytul = _meta(t, "og:title")
    if not tytul:
        m = re.search(r"<title[^>]*>(.*?)</title>", t, flags=re.S | re.I)
        tytul = pobierz.czysty_tekst(m.group(1)) if m else ""
    lead = _meta(t, "og:description") or _meta(t, "description")
    p = pobierz._Akapity()
    p.feed(t)
    tresc = " ".join(p.akapity)[: U.MAX_ZNAKOW_TRESCI * 2]
    return {"tytul": tytul, "lead": lead, "tresc": tresc, "link": link}


def artykul_z_tekstu(tekst, link=""):
    tekst = tekst.strip()
    pierwsza, _, reszta = tekst.partition("\n")
    tytul = pierwsza.strip() if len(pierwsza) <= 200 and reszta.strip() else tekst[:120]
    return {"tytul": tytul, "lead": "", "tresc": tekst[: U.MAX_ZNAKOW_TRESCI * 2], "link": link}


# --- 2. Ta sama historia w innych mediach ------------------------------------

def podobne(news, kandydaci, prog=PROG_BADANIA, ile=MAX_PODOBNYCH, zrodla=None):
    """Kandydaci najbardziej podobni do newsa (TF-IDF z grupuj.py), jeden artykuł na źródło.

    Wśród równie dobrych preferuje różnych właścicieli, żeby nie zebrać pięciu tytułów jednej grupy."""
    if not kandydaci:
        return []
    ja = {"tytul": news["tytul"], "lead": (news["lead"] or news["tresc"])[:600]}
    wektory = grupuj._wektory([ja] + [{"tytul": k["tytul"], "lead": k.get("lead", "")} for k in kandydaci])
    oceny = sorted(((grupuj._cos(wektory[0], w), i) for i, w in enumerate(wektory[1:])
                    if len(wektory[0].keys() & w.keys()) >= MIN_WSPOLNYCH_SLOW), reverse=True)
    wybrane, zrodla_uzyte, grupy = [], set(), set()
    for podob, i in oceny:
        k = kandydaci[i]
        if podob < prog:
            break
        if k["zrodlo_id"] in zrodla_uzyte or k["link"] == news["link"]:
            continue
        zrodla_uzyte.add(k["zrodlo_id"])
        wybrane.append(dict(k, podobienstwo=round(podob, 2)))
    if zrodla:  # najpierw po jednym z każdej grupy właścicielskiej, potem reszta
        pierwsze = []
        for k in wybrane:
            g = zrodla[k["zrodlo_id"]]["grupa"] if k["zrodlo_id"] in zrodla else k["zrodlo_id"]
            if g not in grupy:
                grupy.add(g)
                pierwsze.append(k)
        wybrane = pierwsze + [k for k in wybrane if k not in pierwsze]
    return wybrane[:ile]


def zapytanie_google(tytul, slow=7):
    """Najważniejsze słowa tytułu (bez krótkich i pospolitych), np. do Google News."""
    slowa = [s for s in re.findall(r"[\wąćęłńóśźż-]+", tytul or "", flags=re.I)
             if len(s) > 3 and s.lower() not in grupuj.STOP]
    return " ".join(slowa[:slow])


def google_news(tytul, zrodla):
    """Artykuły z Google News (tylko tytuły; RSS Google nie daje treści). Bez sieci: []."""
    import feedparser
    import requests
    q = zapytanie_google(tytul)
    if not q:
        return []
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": q, "hl": "pl", "gl": "PL", "ceid": "PL:pl"})
    try:
        r = requests.get(url, headers=UA, timeout=20)
        r.raise_for_status()
        kanal = feedparser.parse(r.content)
    except Exception as e:
        print(f"  Google News niedostępne ({type(e).__name__})")
        return []
    wynik = []
    for e in kanal.entries[:40]:
        zr = e.get("source") or {}
        adres = zr.get("href") or ""
        nazwa = zr.get("title") or domena(adres)
        z = znajdz_zrodlo(adres, zrodla) if adres else None
        if z is None:
            z = zrodlo_spoza_bazy(adres or nazwa)
            zrodla.setdefault(z["id"], z)
        tytul_e = pobierz.czysty_tekst(e.get("title"))
        if nazwa and tytul_e.endswith(" - " + nazwa):  # Google dopisuje " - Nazwa medium"
            tytul_e = tytul_e[: -len(nazwa) - 3]
        wynik.append({"id": "g" + str(abs(hash(e.get("link", ""))))[:11], "zrodlo_id": z["id"],
                      "tytul": tytul_e, "lead": "", "link": e.get("link", ""), "czas": 0, "z_google": True})
    return wynik


def kandydaci_rss(zrodla, swieze_godzin=3):
    """Artykuły z naszych kanałów RSS. Używa dane/artykuly.json, jeśli jest świeży."""
    if os.path.exists(U.PLIK_ARTYKULY):
        wiek = (dt.datetime.now().timestamp() - os.path.getmtime(U.PLIK_ARTYKULY)) / 3600
        if wiek < swieze_godzin:
            with open(U.PLIK_ARTYKULY, encoding="utf-8") as f:
                return json.load(f)
    return pobierz.pobierz_kanaly(zrodla)


# --- 3. Fakty i status --------------------------------------------------------

def status_twierdzenia(nry, artykuly, zrodla, agencje):
    """Ta sama reguła co na stronie (fakty._status), plus „tylko w tym artykule”."""
    import fakty
    status, n = fakty._status(nry, {"artykuly": artykuly}, zrodla, agencje)
    inne = [nr for nr in nry if nr != 1 and nr in agencje]
    if status != "potwierdzone" and not inne:
        status = "tylko w tym artykule"
    elif status != "potwierdzone" and n < 2:
        status = "podaje też to samo źródło lub przedruk"
    elif status != "potwierdzone":
        status = "podają też inne media"
    return status, n


FILTR = """Oceń krótko, czy tekst zawiera choć jedno twierdzenie o fakcie, które da się sprawdzić w innych źródłach (kto, co, kiedy, gdzie, ile; także "X powiedział, że ..."). Sama opinia, ocena, prognoza, żart, apel czy pytanie to NIE jest weryfikowalny fakt. Nie oceniaj, czy twierdzenie jest prawdziwe, ani czyje poglądy wyraża."""
SCHEMAT_FILTRA = {"type": "object", "additionalProperties": False, "required": ["weryfikowalne", "powod"],
                  "properties": {"weryfikowalne": {"type": "boolean"}, "powod": {"type": "string"}}}


def filtr_weryfikowalnosci(news_art):
    """Tani pierwszy krok (Haiku, ok. 0,001 USD): czy w ogóle jest co sprawdzać.

    Gdy tekst to sama opinia, nie wysyłamy go do droższego modelu. Przy błędzie przepuszcza dalej."""
    import anthropic
    tekst = f"{news_art['tytul']}\n{news_art.get('lead', '')}\n{news_art.get('tresc', '')}"[:2000]
    try:
        odp = anthropic.Anthropic().messages.create(
            model=U.FILTR_MODEL, max_tokens=300, system=FILTR,
            messages=[{"role": "user", "content": tekst}],
            output_config={"format": {"type": "json_schema", "schema": SCHEMAT_FILTRA}})
        w = json.loads(next(b.text for b in odp.content if b.type == "text"))
        return bool(w["weryfikowalne"]), w["powod"]
    except Exception as e:
        print(f"    Filtr niedostępny ({type(e).__name__}), badam dalej")
        return True, ""


def zbadaj_ai(news_art, inne, zrodla):
    import anthropic
    import fakty
    artykuly = [news_art] + inne
    wynik, uzycie = fakty._zapytaj_ai(anthropic.Anthropic(), {"artykuly": artykuly}, zrodla, system=SYSTEM)
    return wynik, uzycie


def zloz(news_art, inne, zrodla, wynik_ai=None):
    """Raport jako słownik. wynik_ai=None oznacza przebieg bez AI."""
    artykuly = [news_art] + inne
    raport = {"data": dt.date.today().isoformat(), "link": news_art["link"], "tytul": news_art["tytul"],
              "zrodlo": _opis_zrodla(zrodla[news_art["zrodlo_id"]]), "z_ai": wynik_ai is not None,
              "model": U.MODEL if wynik_ai else "", "artykuly": [], "twierdzenia": [], "sprzecznosci": [],
              "opinie": []}
    agencje = {1: ""}
    if wynik_ai:
        raport["tytul"] = wynik_ai["tytul"] or raport["tytul"]
        agencje.update({a["nr"]: a["agencja"].strip() for a in wynik_ai["artykuly"] if a["dotyczy"]})
        agencje[1] = next((a["agencja"].strip() for a in wynik_ai["artykuly"] if a["nr"] == 1), "")
    for nr, a in enumerate(artykuly, 1):
        if nr == 1:
            continue
        raport["artykuly"].append({"nr": nr, "tytul": a["tytul"], "link": a["link"],
                                   "zrodlo": _opis_zrodla(zrodla[a["zrodlo_id"]]),
                                   "podobienstwo": a.get("podobienstwo"),
                                   "dotyczy": (nr in agencje) if wynik_ai else None,
                                   "agencja": agencje.get(nr, "")})
    if not wynik_ai:
        return raport
    for t in wynik_ai["twierdzenia"]:
        nry = sorted({nr for nr in t["artykuly"] if nr in agencje} | {1})
        status, n = status_twierdzenia(nry, artykuly, zrodla, agencje)
        raport["twierdzenia"].append({"tresc": t["tresc"], "artykuly": nry, "status": status, "niezaleznych": n})
    kolej = {"potwierdzone": 0, "podają też inne media": 1,
             "podaje też to samo źródło lub przedruk": 2, "tylko w tym artykule": 3}
    raport["twierdzenia"].sort(key=lambda t: (kolej[t["status"]], -t["niezaleznych"]))
    raport["sprzecznosci"] = [s for s in wynik_ai["sprzecznosci"] if len(s["wersje"]) >= 2]
    raport["opinie"] = [o["tresc"] for o in wynik_ai["opinie"] if o["artykul"] == 1]
    return raport


def _opis_zrodla(z):
    return {"id": z["id"], "nazwa": z["nazwa"], "wynik": z["wynik"], "tymczasowa": z["tymczasowa"],
            "spoza_bazy": bool(z.get("spoza_bazy")), "link_do_dowodow": z.get("link_do_dowodow", "")}


# --- 4. Raport ---------------------------------------------------------------

IKONY = {"potwierdzone": "✅", "podają też inne media": "🟡",
         "podaje też to samo źródło lub przedruk": "🟠", "tylko w tym artykule": "⚪"}


def _ocena(z):
    if z["spoza_bazy"]:
        return "spoza naszej bazy"
    if z["wynik"] is None:
        return "jeszcze bez oceny"
    w = f"{z['wynik']:g}".replace(".", ",")
    return f"{w}/100" + (" (ocena tymczasowa)" if z["tymczasowa"] else "")


def markdown(r):
    z = r["zrodlo"]
    out = [f"## {r['tytul'] or 'News bez tytułu'}", ""]
    if r["link"]:
        out.append(f"Link: {r['link']}  ")
    out += [f"Źródło: **{z['nazwa']}**, rzetelność {_ocena(z)}", ""]

    if r["z_ai"]:
        t = r["twierdzenia"]
        ile = {s: sum(1 for x in t if x["status"] == s) for s in IKONY}
        out += ["### W skrócie", "",
                f"- Twierdzenia faktograficzne: {len(t)}. Potwierdzone: {ile['potwierdzone']}, "
                f"podają też inne media: {ile['podają też inne media']}, "
                f"tylko w tym artykule: {ile['tylko w tym artykule']}",
                f"- Opinie i interpretacje (nie fakty): {len(r['opinie'])}",
                f"- Sprzeczności z innymi mediami: {len(r['sprzecznosci'])}", ""]
        out += ["### Fakty z tego newsa", ""]
        for x in t:
            inne = [str(n) for n in x["artykuly"] if n != 1]
            gdzie = f" (artykuły {', '.join(inne)})" if inne else ""
            out.append(f"- {IKONY[x['status']]} {x['tresc']}  \n  _{x['status']}{gdzie}_")
        if not t:
            out.append("_AI nie znalazło w tym tekście sprawdzalnych faktów._")
        if r["sprzecznosci"]:
            out += ["", "### Sprzeczności", ""]
            for s in r["sprzecznosci"]:
                out.append(f"- **{s['czego_dotyczy']}**")
                for w in s["wersje"]:
                    out.append(f"  - {w['tresc']} (artykuły {', '.join(map(str, w['artykuly']))})")
        if r["opinie"]:
            out += ["", "### Opinie i interpretacje (odfiltrowane)", ""]
            out += [f"- {o}" for o in r["opinie"]]
    elif r.get("bez_faktow"):
        out += ["**Brak weryfikowalnych faktów.** Ten tekst to opinia, ocena albo prognoza, więc nie ma czego "
                f"potwierdzać w innych źródłach. Powód: {r['bez_faktow']}"]
    else:
        out += ["_Przebieg bez AI: pokazuję tylko źródło i podobne artykuły. "
                "Twierdzenia i opinie pojawią się, gdy ustawisz klucz ANTHROPIC_API_KEY._"]

    out += ["", "### To samo wydarzenie w innych mediach" if r["z_ai"] else
            "### Podobne artykuły w innych mediach (bez AI nie wiem, czy to na pewno to samo)", ""]
    pasuja = [a for a in r["artykuly"] if a["dotyczy"] is not False]
    if not pasuja:
        out.append("_Nie znalazłem tej historii w innych mediach (RSS z ostatnich "
                   f"{U.GODZIN_WSTECZ} h i Google News). To nie znaczy, że jest fałszywa: "
                   "może być nowa, lokalna albo ekskluzywna._")
    for a in pasuja:
        dop = f", przedruk {a['agencja']}" if a["agencja"] else ""
        out.append(f"{a['nr']}. [{a['tytul']}]({a['link']}): {a['zrodlo']['nazwa']}, {_ocena(a['zrodlo'])}{dop}")
    odrzucone = [a for a in r["artykuly"] if a["dotyczy"] is False]
    if odrzucone:
        out.append(f"\n_Artykuły o innym wydarzeniu, odrzucone przez AI: {len(odrzucone)}._")

    out += ["", "---", "_Jak czytać: ✅ potwierdzone = jedno źródło 80+ i drugie, niezależne, 60+ "
            "(reguła z metodologii, liczy ją kod, nie AI). 🟡 podają też inne, niezależne media, ale bez "
            "progu potwierdzenia. 🟠 powtarza je tylko ten sam właściciel albo przedruk. ⚪ tylko w tym artykule, "
            "nikt inny tego nie podał. Status mówi, kto jeszcze to podaje, a nie czy to prawda._"]
    if r["z_ai"]:
        out.append(f"_Model: {r['model']}. AI tylko przypisało twierdzenia do artykułów._")
    return "\n".join(out)


def zapisz(r, md):
    os.makedirs(KATALOG_BADAN, exist_ok=True)
    ascii_ = unicodedata.normalize("NFKD", (r["tytul"] or "news").lower().replace("ł", "l"))
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_.encode("ascii", "ignore").decode())[:50].strip("-") or "news"
    baza = os.path.join(KATALOG_BADAN, f"{dt.datetime.now():%Y-%m-%d-%H%M}-{slug}")
    with open(baza + ".json", "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=1)
    with open(baza + ".md", "w", encoding="utf-8") as f:
        f.write(md + "\n")
    return baza + ".md"


# --- Pamięć zbadanych newsów ---------------------------------------------------
# Ten sam news (ten sam link, tekst albo tytuł) nie jest badany drugi raz: wracamy do zapisanego wyniku.
# Te same reguły ma formularz na stronie (strona_zbadaj.py, JS), żeby od razu odsyłać do gotowego raportu.

def norm_tekst(t, ile=200):
    return re.sub(r"[\W_]+", " ", (t or "").lower()).strip()[:ile]


def klucz_linku(link):
    """https://www.Onet.pl/a/b/?utm=1#x -> onet.pl/a/b (bez www, parametrów i końcowego /)."""
    link = (link or "").strip()
    if link and "://" not in link:
        link = "https://" + link
    u = urllib.parse.urlparse(link)
    if not u.netloc:
        return ""
    return domena(link) + urllib.parse.unquote(u.path).rstrip("/")


def klucze(link="", tekst="", tytul=""):
    k = []
    if klucz_linku(link):
        k.append("l:" + klucz_linku(link))
    if len(norm_tekst(tekst)) >= 40:
        k.append("t:" + norm_tekst(tekst))
    if len(norm_tekst(tytul)) >= 20:
        k.append("h:" + norm_tekst(tytul))
    return k


def wczytaj_zbadane(katalog=None):
    katalog = katalog or KATALOG_BADAN
    out = []
    if os.path.isdir(katalog):
        for n in sorted(os.listdir(katalog), reverse=True):
            if n.endswith(".json"):
                with open(os.path.join(katalog, n), encoding="utf-8") as f:
                    out.append(dict(json.load(f), id=n[:-5]))
    return out


PROG_TEJ_SAMEJ_HISTORII = 0.5   # część słów krótszego tytułu, która musi się powtórzyć
MIN_WSPOLNYCH_TEMATU = 3        # ...i co najmniej tyle wspólnych słów
DNI_HISTORII = 3                # po tylu dniach podobny tytuł to raczej nowy rozwój wydarzeń: badamy od nowa


def rdzenie(tekst):
    """Rdzenie ważnych słów (jak w grupuj.py: bez krótkich i pospolitych, 6 pierwszych liter)."""
    return set(grupuj._slowa(tekst or ""))


def tytuly_historii(r):
    """Tytuły, po których rozpoznajemy tę samą historię: tytuł raportu i artykuły innych mediów."""
    return [r.get("tytul", "")] + [a["tytul"] for a in r.get("artykuly", []) if a.get("dotyczy") is not False]


def ta_sama_historia(tytul, r):
    """Czy news o tym tytule opisuje tę samą historię co zbadany raport (z dowolnego medium)."""
    moje = rdzenie(tytul)
    for t in tytuly_historii(r):
        inne = rdzenie(t)
        wspolne = len(moje & inne)
        if wspolne >= MIN_WSPOLNYCH_TEMATU and wspolne >= PROG_TEJ_SAMEJ_HISTORII * min(len(moje), len(inne)):
            return True
    return False


def juz_zbadany(link="", tekst="", katalog=None, tytul=""):
    """Zapisany raport tego samego newsa albo tej samej historii z innego medium, albo None."""
    zbadane = [r for r in wczytaj_zbadane(katalog) if r.get("z_ai")]
    r = _ten_sam_news(link, tekst, zbadane)
    if r is None and (tytul or tekst):
        granica = (dt.date.today() - dt.timedelta(days=DNI_HISTORII)).isoformat()
        r = next((x for x in zbadane if x.get("data", "") >= granica
                  and ta_sama_historia(tytul or tekst.strip().split("\n", 1)[0], x)), None)
    return r


def _ten_sam_news(link, tekst, zbadane):
    """Zapisany raport tego samego newsa albo None."""
    pierwsza = (tekst or "").strip().split("\n", 1)[0]
    szukane = set(klucze(link, tekst, pierwsza))
    if not szukane:
        return None
    return next((r for r in zbadane if szukane & set(r.get("klucze", []))), None)


# --- Całość -------------------------------------------------------------------

def badaj(link="", tekst="", bez_ai=False, google=True):
    stary = juz_zbadany(link, tekst)
    if stary:
        print(f"Ten news był już zbadany ({stary['data']}): {stary['id']}. Nie badam ponownie.")
        return dict(stary, juz_zbadany=True), markdown(stary)
    zrodla = Z.wczytaj()
    print("1/4 Czytam news...")
    news = pobierz_artykul(link) if link and not tekst else artykul_z_tekstu(tekst, link)
    if link and tekst and not news["tytul"]:
        news["tytul"] = tekst[:120]
    if not (news["tresc"] or news["lead"] or news["tytul"]):
        sys.exit("Nie mam treści newsa. Wklej tekst (--tekst plik.txt albo pbpaste | python3 badaj.py --tekst -).")
    stary = juz_zbadany(tytul=news["tytul"]) if news["tytul"] else None
    if stary:
        print(f"Ta historia była już zbadana ({stary['data']}, z innego medium): {stary['id']}. Nie badam ponownie.")
        return dict(stary, juz_zbadany=True), markdown(stary)
    z = znajdz_zrodlo(link, zrodla) if link else None
    if z is None:
        z = zrodlo_spoza_bazy(link or "wklejony tekst")
        zrodla[z["id"]] = z
    news_art = {"id": "news", "zrodlo_id": z["id"], "tytul": news["tytul"], "lead": news["lead"],
                "tresc": news["tresc"], "link": link}
    print(f"    {news['tytul'][:90]} ({z['nazwa']})")

    print("2/4 Szukam tej samej historii w innych mediach...")
    kandydaci = [k for k in kandydaci_rss(zrodla) if k["zrodlo_id"] != z["id"]]
    if google:
        kandydaci += [k for k in google_news(news["tytul"], zrodla) if k["zrodlo_id"] != z["id"]]
    inne = podobne(news, kandydaci, zrodla=zrodla)
    print(f"    {len(inne)} podobnych artykułów")
    if inne and U.POBIERAJ_TRESC:
        z_tekstem = [a for a in inne if not a.get("z_google")]
        with ThreadPoolExecutor(8) as p:
            for a, t in zip(z_tekstem, p.map(lambda a: pobierz.tresc_artykulu(a["link"]), z_tekstem)):
                a["tresc"] = t if len(t) > len(a.get("lead", "")) else ""

    wynik_ai, bez_faktow = None, ""
    if bez_ai:
        print("3/4 Pomijam AI (--bez-ai)")
    elif not os.environ.get("ANTHROPIC_API_KEY"):
        print("3/4 Brak ANTHROPIC_API_KEY, pomijam AI")
    else:
        print(f"3/4 Czy jest co sprawdzać? ({U.FILTR_MODEL})")
        weryfikowalne, powod = filtr_weryfikowalnosci(news_art)
        if not weryfikowalne:
            print(f"    Nie: {powod}")
            bez_faktow = powod or "AI nie znalazło twierdzeń, które da się sprawdzić."
        else:
            print(f"    Rozbieram news na fakty i opinie ({U.MODEL})...")
            news_art["tresc"] = news_art["tresc"][: U.MAX_ZNAKOW_TRESCI * 2]
            wynik_ai, uzycie = zbadaj_ai(news_art, inne, zrodla)
            print(f"    Tokeny: wejście {uzycie.input_tokens}, wyjście {uzycie.output_tokens}")

    print("4/4 Raport")
    raport = zloz(news_art, inne, zrodla, wynik_ai)
    raport["klucze"] = klucze(link, tekst or news["tresc"], news["tytul"])
    for a in raport["artykuly"]:  # link innego medium o tej samej historii też prowadzi do tego raportu
        if a["dotyczy"] and not a["link"].startswith("https://news.google."):
            raport["klucze"] += klucze(a["link"], "", a["tytul"])
    if bez_faktow:
        raport["bez_faktow"] = bez_faktow
    md = markdown(raport)
    return raport, md


def main():
    ap = argparse.ArgumentParser(description="Zbadaj jeden news.")
    ap.add_argument("link", nargs="?", default="", help="link do artykułu")
    ap.add_argument("--tekst", help="plik z tekstem newsa albo - (wejście standardowe)")
    ap.add_argument("--bez-ai", action="store_true", help="bez klucza i bez kosztów")
    ap.add_argument("--bez-google", action="store_true", help="nie szukaj w Google News")
    ap.add_argument("--wynik", help="zapisz raport Markdown do tego pliku (dla GitHub Actions)")
    a = ap.parse_args()
    tekst = ""
    if a.tekst:
        tekst = sys.stdin.read() if a.tekst == "-" else open(a.tekst, encoding="utf-8").read()
    if not a.link and not tekst:
        sys.exit(__doc__)
    raport, md = badaj(a.link, tekst, a.bez_ai, not a.bez_google)
    plik = os.path.join(KATALOG_BADAN, raport["id"] + ".md") if raport.get("juz_zbadany") else zapisz(raport, md)
    if a.wynik:
        with open(a.wynik, "w", encoding="utf-8") as f:
            f.write(md + "\n")
    print("\n" + md + f"\n\nZapisane: {plik}")


if __name__ == "__main__":
    main()
