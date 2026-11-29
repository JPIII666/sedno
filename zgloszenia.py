"""Odwołania od ocen źródeł i wątpliwości co do faktów (GitHub Issues).

Zasady są w metodologii (sekcja "Odwołania i zgłoszenia"). Ten plik robi dwie rzeczy:

    python zgloszenia.py przyjmij   # uruchamia GitHub Actions przy nowym zgłoszeniu:
                                    # sprawdza dowód, nadaje numer i termin, dodaje etykiety
    python zgloszenia.py pobierz    # pobiera wszystkie zgłoszenia do dane/zgloszenia.json
                                    # (z tego pliku strona robi publiczny rejestr)

Twoja decyzja w zgłoszeniu: komentarz zaczynający się od "DECYZJA:" oraz jedna etykieta:
uwzglednione, czesciowo albo odrzucone. Opcjonalnie w komentarzu linia "Wynik: 62,5 -> 67,5".
Inne etykiety, które możesz dodać ręcznie: u-rady, duplikat, niezgodne, redakcja-potwierdzona.

Nie potrzebuje żadnych bibliotek ani klucza AI. Token GitHuba daje GitHub Actions.
"""
import datetime as dt
import json
import os
import re
import sys
import urllib.parse
import urllib.request

import ustawienia as U

PLIK = os.path.join(U.KATALOG, "dane", "zgloszenia.json")

# typ -> (prefiks numeru, nazwa na stronie)
TYPY = {"odwolanie": ("ODW", "Odwołanie od oceny"), "watpliwosc": ("WAT", "Wątpliwość co do faktu")}
DECYZJE = {"uwzglednione": "uwzględnione", "czesciowo": "uwzględnione częściowo", "odrzucone": "odrzucone"}
LINK = re.compile(r"https?://[^\s<>()\"']+\.[^\s<>()\"']+")
BRAK = {"", "_no response_", "brak", "-"}

STOPKA = ("\n\n---\n_Wiadomość automatyczna. Zasady: "
          "[metodologia, sekcja „Odwołania i zgłoszenia”](https://{strona}/metodologia.html#odwolania)._")


# --- Odczyt formularza ------------------------------------------------------

def pola(tresc):
    """Treść zgłoszenia z formularza GitHuba ("### Pytanie\\n\\nodpowiedź") -> {pytanie: odpowiedź}."""
    out = {}
    for blok in re.split(r"^### ", tresc or "", flags=re.M)[1:]:
        tytul, _, wartosc = blok.partition("\n")
        wartosc = wartosc.strip()
        out[tytul.strip()] = "" if wartosc.lower() in BRAK else wartosc
    return out


def pole(p, poczatek):
    """Wartość pola, którego pytanie zaczyna się od podanych słów (odporne na drobne zmiany pytań)."""
    for k, v in p.items():
        if k.lower().startswith(poczatek.lower()):
            return v
    return ""


def typ(zgl):
    etykiety = {e["name"] if isinstance(e, dict) else e for e in zgl.get("labels", [])}
    for t in TYPY:
        if t in etykiety:
            return t
    tytul = (zgl.get("title") or "").lower()
    if tytul.startswith("[odwołanie]"):
        return "odwolanie"
    if tytul.startswith("[wątpliwość]"):
        return "watpliwosc"
    return None


def numer(zgl):
    rok = zgl["created_at"][:4]
    return f'{TYPY[typ(zgl)][0]}-{rok}-{zgl["number"]:03d}'


def termin(zgl):
    """Data, do której ma być decyzja (metodologia: fakt 7 dni, ocena 30 dni)."""
    start = dt.date.fromisoformat(zgl["created_at"][:10])
    return start + dt.timedelta(days=U.TERMIN_DNI[typ(zgl)])


def dowody(p):
    return LINK.findall(pole(p, "Link do dowodu") + "\n" + pole(p, "Dodatkowe dowody"))


# --- Przyjęcie zgłoszenia ---------------------------------------------------

def przyjmij(zgl, otwarte_autora=0, otwarte_wszystkie=0, wiek_konta_dni=None):
    """Co zrobić z nowym zgłoszeniem: {etykiety, komentarz, zamknij}. Bez sieci, łatwe do testów."""
    t = typ(zgl)
    if t is None:
        return {"etykiety": [], "komentarz": "", "zamknij": False}
    p = pola(zgl.get("body"))
    nr, dni = numer(zgl), U.TERMIN_DNI[t]
    etykiety = ["zgloszenie", t]

    if not dowody(p):
        return {"etykiety": etykiety + ["bez-dowodu"], "zamknij": True, "komentarz": (
            f"**{nr}: zamknięte, brak dowodu.**\n\nKażde zgłoszenie musi mieć link do publicznego dowodu "
            "(artykuł, sprostowanie, KRS, werdykt fact-checkera, orzeczenie). Możesz złożyć je ponownie z linkiem.")}

    uwagi = []
    if otwarte_autora >= U.LIMIT_OTWARTYCH:
        etykiety.append("w-kolejce")
        uwagi.append(f"Masz już {otwarte_autora} otwarte zgłoszenia (limit {U.LIMIT_OTWARTYCH}), "
                     "więc to czeka, aż któreś zostanie rozstrzygnięte. Termin liczymy od tego momentu.")
    if wiek_konta_dni is not None and wiek_konta_dni < 7:
        etykiety.append("nowe-konto")
        uwagi.append("Konto jest młodsze niż 7 dni, więc zgłoszenie trafia na koniec kolejki.")
    redakcja = pole(p, "Kim jesteś").lower().startswith("redakcja ocenianego")
    if redakcja:
        etykiety.append("redakcja")
        uwagi.append("Zgłoszenie redakcji. Żeby to potwierdzić, napisz z adresu w domenie redakcji "
                     f"({U.EMAIL_ZGLOSZEN or 'adres podamy wkrótce'}) i podaj numer {nr}.")
    elif t == "odwolanie" and otwarte_wszystkie > U.HAMULEC:
        etykiety.append("wstrzymane")
        uwagi.append(f"Otwartych zgłoszeń jest ponad {U.HAMULEC}. Odwołania czytelników czekają, "
                     "aż kolejka się zmniejszy. Redakcje i wątpliwości co do faktów przyjmujemy dalej.")

    co = (f"źródło {pole(p, 'Źródło')}, kryterium „{pole(p, 'Kryterium')}”" if t == "odwolanie"
          else f"twierdzenie „{pole(p, 'Treść twierdzenia')[:200]}”")
    dalej = ("Rada agentów oceni ponownie tylko zaskarżone kryterium, potem decyzję podejmie człowiek."
             if t == "odwolanie" else
             "Do czasu decyzji fakt ma na stronie znacznik „zgłoszona wątpliwość”. Rada agentów sprawdzi dowód, "
             "potem decyzję podejmie człowiek.")
    komentarz = (f"**Przyjęte jako {nr}.** Dotyczy: {co}.\n\nTermin decyzji: **{termin(zgl).isoformat()}** "
                 f"({dni} dni). {dalej} Decyzja z uzasadnieniem trafi tutaj i do publicznego rejestru.")
    if uwagi:
        komentarz += "\n\n" + "\n".join(f"- {u}" for u in uwagi)
    return {"etykiety": etykiety, "komentarz": komentarz, "zamknij": False}


# --- Wpis do rejestru -------------------------------------------------------

def wpis(zgl, komentarze=(), teraz=None):
    """Zgłoszenie z GitHuba -> wiersz publicznego rejestru (bez loginów czytelników)."""
    t = typ(zgl)
    p = pola(zgl.get("body"))
    etykiety = {e["name"] if isinstance(e, dict) else e for e in zgl.get("labels", [])}
    teraz = teraz or dt.date.today()

    decyzja = next((c for c in reversed(list(komentarze))
                    if c.get("author_association") in ("OWNER", "MEMBER", "COLLABORATOR")
                    and c.get("body", "").lstrip().upper().startswith("DECYZJA:")), None)
    uzasadnienie = re.sub(r"^\s*DECYZJA:\s*", "", decyzja["body"], flags=re.I).strip() if decyzja else ""
    wynik = re.search(r"Wynik:\s*([\d,.]+)\s*(?:->|→)\s*([\d,.]+)", uzasadnienie)
    uzasadnienie = re.sub(r"\n?Wynik:.*", "", uzasadnienie).strip()

    rozstrzygniecie = next((DECYZJE[k] for k in DECYZJE if k in etykiety), "")
    if "bez-dowodu" in etykiety:
        stan = "zamknięte: brak dowodu"
    elif "niezgodne" in etykiety:
        stan = "zamknięte: niezgodne z zasadami"
    elif "duplikat" in etykiety:
        stan = "połączone z innym zgłoszeniem"
    elif rozstrzygniecie:
        stan = "rozstrzygnięte"
    elif zgl.get("state") == "closed":
        stan = "zamknięte"
    elif teraz > termin(zgl):
        stan = "przekroczony termin"
    elif "wstrzymane" in etykiety or "w-kolejce" in etykiety:
        stan = "w kolejce"
    elif "u-rady" in etykiety:
        stan = "u rady"
    else:
        stan = "przyjęte"

    kim = pole(p, "Kim jesteś").lower()
    if kim.startswith("redakcja ocenianego"):
        kto = "redakcja" if "redakcja-potwierdzona" in etykiety else "redakcja (niepotwierdzona)"
    elif kim.startswith("inna redakcja"):
        kto = "inna redakcja lub fact-checker"
    else:
        kto = "czytelnik"

    return {
        "numer": numer(zgl), "url": zgl["html_url"], "typ": t, "kto": kto,
        "zrodlo": pole(p, "Źródło"), "kryterium": pole(p, "Kryterium"),
        "twierdzenie": pole(p, "Treść twierdzenia"), "historia": pole(p, "Link do historii"),
        "data": zgl["created_at"][:10], "termin": termin(zgl).isoformat(), "stan": stan,
        "decyzja": rozstrzygniecie, "uzasadnienie": uzasadnienie[:600],
        "wynik_przed": wynik.group(1) if wynik else "", "wynik_po": wynik.group(2) if wynik else "",
        "otwarte": zgl.get("state") == "open",
    }


def otwarte_watpliwosci(wpisy):
    """Znormalizowana treść twierdzenia -> wpis, dla wątpliwości jeszcze nierozstrzygniętych."""
    return {norm(w["twierdzenie"]): w for w in wpisy
            if w["typ"] == "watpliwosc" and w["otwarte"] and w["twierdzenie"] and not w["decyzja"]}


def norm(tekst):
    return re.sub(r"\W+", " ", (tekst or "").lower()).strip()


def wczytaj():
    if not os.path.exists(PLIK):
        return []
    with open(PLIK, encoding="utf-8") as f:
        return json.load(f)


# --- Linki "zgłoś" na stronie -----------------------------------------------

def link_odwolania(z):
    return _nowe("odwolanie.yml", f"[Odwołanie] {z['nazwa']}", zrodlo=f"{z['id']} – {z['nazwa']}")


def link_watpliwosci(twierdzenie, tytul_historii):
    return _nowe("watpliwosc.yml", f"[Wątpliwość] {tytul_historii[:80]}", twierdzenie=twierdzenie, historia=tytul_historii)


def _nowe(szablon, tytul, **pola_):
    q = urllib.parse.urlencode({"template": szablon, "title": tytul, **pola_})
    return f"https://github.com/{U.REPO}/issues/new?{q}"


# --- GitHub API (tylko w GitHub Actions albo z własnym tokenem) -------------

def _api(metoda, sciezka, dane=None):
    zad = urllib.request.Request(
        f"https://api.github.com{sciezka}", method=metoda,
        data=json.dumps(dane).encode() if dane is not None else None,
        headers={"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
                 **({"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"} if os.environ.get("GITHUB_TOKEN") else {})})
    with urllib.request.urlopen(zad, timeout=30) as r:
        return json.loads(r.read() or "null")


def _wszystkie(sciezka):
    out, strona = [], 1
    while True:
        znak = "&" if "?" in sciezka else "?"
        czesc = _api("GET", f"{sciezka}{znak}per_page=100&page={strona}")
        out += czesc
        if len(czesc) < 100:
            return out
        strona += 1


def _przyjmij_z_akcji():
    with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as f:
        zgl = json.load(f)["issue"]
    repo = U.REPO
    if typ(zgl) is None:
        print("To nie jest zgłoszenie z formularza, pomijam.")
        return
    autor = zgl["user"]["login"]
    otwarte = _wszystkie(f"/repos/{repo}/issues?state=open&labels=zgloszenie")
    otwarte_autora = sum(1 for o in otwarte if o["user"]["login"] == autor and o["number"] != zgl["number"])
    try:
        utworzone = _api("GET", f"/users/{urllib.parse.quote(autor)}")["created_at"]
        wiek = (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(utworzone.replace("Z", "+00:00"))).days
    except Exception:
        wiek = None
    plan = przyjmij(zgl, otwarte_autora, len(otwarte), wiek)
    n = zgl["number"]
    _api("POST", f"/repos/{repo}/issues/{n}/labels", {"labels": plan["etykiety"]})
    _api("POST", f"/repos/{repo}/issues/{n}/comments", {"body": plan["komentarz"] + STOPKA.format(strona=U.ADRES_STRONY)})
    if plan["zamknij"]:
        _api("PATCH", f"/repos/{repo}/issues/{n}", {"state": "closed", "state_reason": "not_planned"})
    print(f"{numer(zgl)}: {', '.join(plan['etykiety'])}{' (zamknięte)' if plan['zamknij'] else ''}")


def pobierz():
    """Pobiera zgłoszenia do dane/zgloszenia.json. Bez sieci zostawia poprzedni plik."""
    try:
        zgl = [z for z in _wszystkie(f"/repos/{U.REPO}/issues?state=all&labels=zgloszenie") if "pull_request" not in z]
        wpisy = []
        for z in zgl:
            if typ(z) is None:
                continue
            kom = _wszystkie(f"/repos/{U.REPO}/issues/{z['number']}/comments") if z.get("comments") else []
            wpisy.append(wpis(z, kom))
    except Exception as blad:
        print(f"    Nie pobrałem zgłoszeń ({blad}), używam zapisanych.")
        return wczytaj()
    wpisy.sort(key=lambda w: (w["data"], w["numer"]), reverse=True)
    with open(PLIK, "w", encoding="utf-8") as f:
        json.dump(wpisy, f, ensure_ascii=False, indent=1)
    print(f"    {len(wpisy)} zgłoszeń w rejestrze")
    return wpisy


if __name__ == "__main__":
    if sys.argv[1:] == ["przyjmij"]:
        _przyjmij_z_akcji()
    elif sys.argv[1:] == ["pobierz"]:
        pobierz()
    else:
        sys.exit(__doc__)
