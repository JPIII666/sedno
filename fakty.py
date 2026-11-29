"""Krok 3: AI (Claude) rozbiera artykuły na sprawdzalne twierdzenia i oddziela opinie.

Ważne: AI NIE decyduje, co jest "potwierdzone". AI tylko mówi, które artykuły
podają dane twierdzenie. Status (potwierdzone / zgłaszane / sporne) liczy kod
niżej, według jawnych progów z metodologii. Dzięki temu reguła jest sprawdzalna.
"""
import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor

import anthropic

import pobierz
import ustawienia as U
from zrodla import wynik_do_statusu

SYSTEM = """Jesteś skrupulatnym redaktorem faktów. Dostajesz kilka artykułów z różnych polskich mediów, które prawdopodobnie opisują to samo wydarzenie. Twoje zadanie to rozdzielić sprawdzalne fakty od opinii, ocen i narracji.

Zasady:
1. Najpierw oceń, które artykuły naprawdę dotyczą tego samego, konkretnego wydarzenia. Artykuł o innym wydarzeniu oznacz jako dotyczy=false i nie używaj go dalej.
2. Twierdzenie to krótkie, samodzielne zdanie o sprawdzalnym fakcie: kto, co, kiedy, gdzie, ile. Pisz je neutralnie, bez przymiotników ocennych, bez słów typu "skandaliczny", "druzgocący", "kłamstwo", "sukces".
3. Przy każdym twierdzeniu podaj numery WSZYSTKICH artykułów, które to twierdzenie podają (także innymi słowami). Nie dopisuj artykułu, jeśli go tam nie ma. Nie dodawaj faktów spoza tekstów, nawet jeśli je znasz.
4. Cytat to fakt tylko w formie "X powiedział, że ...". Treść cudzej opinii nie staje się faktem.
5. Zdania oceniające, interpretacje, przypuszczenia i tezy redakcji wpisz do "opinie" (krótko, z numerem artykułu). To pokaże czytelnikowi, co odfiltrowaliśmy.
6. Gdy artykuły podają sprzeczne wersje tego samego faktu (inna liczba, data, sprawca), wpisz to do "sprzecznosci" z obiema wersjami i numerami artykułów.
7. Pole "agencja": jeśli artykuł jest wyraźnie przedrukiem lub opiera się na depeszy agencji (np. PAP, IAR, Reuters, AFP), wpisz jej nazwę; w przeciwnym razie pusty tekst.
8. "tytul" to neutralny, rzeczowy tytuł wydarzenia (do 90 znaków).
Pisz po polsku."""

SCHEMAT = {
    "type": "object",
    "additionalProperties": False,
    "required": ["tytul", "artykuly", "twierdzenia", "sprzecznosci", "opinie"],
    "properties": {
        "tytul": {"type": "string"},
        "artykuly": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["nr", "dotyczy", "agencja"],
                "properties": {
                    "nr": {"type": "integer"},
                    "dotyczy": {"type": "boolean"},
                    "agencja": {"type": "string"},
                },
            },
        },
        "twierdzenia": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["tresc", "artykuly"],
                "properties": {
                    "tresc": {"type": "string"},
                    "artykuly": {"type": "array", "items": {"type": "integer"}},
                },
            },
        },
        "sprzecznosci": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["czego_dotyczy", "wersje"],
                "properties": {
                    "czego_dotyczy": {"type": "string"},
                    "wersje": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "required": ["tresc", "artykuly"],
                            "properties": {
                                "tresc": {"type": "string"},
                                "artykuly": {"type": "array", "items": {"type": "integer"}},
                            },
                        },
                    },
                },
            },
        },
        "opinie": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["tresc", "artykul"],
                "properties": {"tresc": {"type": "string"}, "artykul": {"type": "integer"}},
            },
        },
    },
}

# Modele, które obsługują automatyczne przełączenie na inny model po odmowie
MODELE_Z_FALLBACK = ("claude-opus-5-5", "claude-sonnet-5-5", "claude-fable-5-2", "claude-opus-5")


def _zapytaj_ai(klient, historia, zrodla, system=SYSTEM):
    teksty = []
    for nr, a in enumerate(historia["artykuly"], 1):
        z = zrodla[a["zrodlo_id"]]
        tresc = a.get("tresc") or a.get("lead") or "(tylko tytuł)"
        teksty.append(f"[Artykuł {nr}] Źródło: {z['nazwa']}\nTytuł: {a['tytul']}\nTreść: {tresc}")
    parametry = dict(
        model=U.MODEL,
        max_tokens=16000,
        system=system,
        messages=[{"role": "user", "content": "\n\n".join(teksty)}],
        output_config={"effort": U.WYSILEK, "format": {"type": "json_schema", "schema": SCHEMAT}},
    )
    if U.MODEL in MODELE_Z_FALLBACK:
        odp = klient.beta.messages.create(
            betas=["server-side-fallback-2026-07-01"], fallbacks="default", **parametry
        )
    else:
        odp = klient.messages.create(**parametry)
    if odp.stop_reason == "refusal":
        raise RuntimeError("model odmówił odpowiedzi")
    if odp.stop_reason == "max_tokens":
        raise RuntimeError("odpowiedź ucięta (max_tokens)")
    tekst = next(b.text for b in odp.content if b.type == "text")
    return json.loads(tekst), odp.usage


def _status(nry, historia, zrodla, agencje):
    """Reguła z metodologii: jedno źródło 80+ i drugie, niezależne, 60+."""
    grupy = {}
    for nr in nry:
        if not (1 <= nr <= len(historia["artykuly"])) or nr not in agencje:
            continue
        z = zrodla[historia["artykuly"][nr - 1]["zrodlo_id"]]
        # przedruk z agencji liczy się jako agencja, nie jako redakcja
        grupa = "agencja:" + agencje[nr].upper() if agencje[nr] else z["grupa"]
        grupy[grupa] = max(grupy.get(grupa, 0), wynik_do_statusu(z))
    wyniki = sorted(grupy.values(), reverse=True)
    if len(wyniki) >= 2 and wyniki[0] >= U.PROG_WYSOKI and wyniki[1] >= U.PROG_UMIARKOWANY:
        return "potwierdzone", len(grupy)
    return "zgłaszane", len(grupy)


def _klucz(historia):
    ids = ",".join(sorted(a["id"] for a in historia["artykuly"]))
    return hashlib.sha1((U.MODEL + ids).encode()).hexdigest()[:16]


def przetworz(historie, zrodla):
    cache = {}
    if os.path.exists(U.PLIK_CACHE):
        with open(U.PLIK_CACHE, encoding="utf-8") as f:
            cache = json.load(f)

    do_ai = [h for h in historie if _klucz(h) not in cache]
    if do_ai and U.POBIERAJ_TRESC:
        arts = [a for h in do_ai for a in h["artykuly"]]
        with ThreadPoolExecutor(12) as p:
            for a, t in zip(arts, p.map(lambda a: pobierz.tresc_artykulu(a["link"]), arts)):
                a["tresc"] = t if len(t) > len(a["lead"]) else ""

    klient = anthropic.Anthropic() if do_ai else None
    tokeny = [0, 0]
    for h in do_ai:
        try:
            wynik, uzycie = _zapytaj_ai(klient, h, zrodla)
            tokeny[0] += uzycie.input_tokens
            tokeny[1] += uzycie.output_tokens
            cache[_klucz(h)] = wynik
            print(f"  AI: {wynik['tytul']}")
        except Exception as e:
            print(f"  AI: pominięto historię ({type(e).__name__}: {e})")
    if do_ai:
        print(f"  Tokeny: wejście {tokeny[0]}, wyjście {tokeny[1]}")
        with open(U.PLIK_CACHE, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False)

    gotowe = []
    for h in historie:
        w = cache.get(_klucz(h))
        if not w:
            continue
        agencje = {a["nr"]: a["agencja"].strip() for a in w["artykuly"] if a["dotyczy"]}
        artykuly = [dict(a, nr=i, dotyczy=i in agencje, agencja=agencje.get(i, ""))
                    for i, a in enumerate(h["artykuly"], 1)]
        twierdzenia = []
        for t in w["twierdzenia"]:
            status, n = _status(t["artykuly"], h, zrodla, agencje)
            nry = [nr for nr in t["artykuly"] if nr in agencje]
            if nry:
                twierdzenia.append({"tresc": t["tresc"], "artykuly": nry, "status": status, "niezaleznych": n})
        if not twierdzenia:
            continue
        twierdzenia.sort(key=lambda t: (t["status"] != "potwierdzone", -t["niezaleznych"]))
        sprzecznosci = [s for s in w["sprzecznosci"] if len(s["wersje"]) >= 2]
        gotowe.append({
            "tytul": w["tytul"],
            "czas": h["czas"],
            "artykuly": artykuly,
            "twierdzenia": twierdzenia,
            "sprzecznosci": sprzecznosci,
            "opinie": [o for o in w["opinie"] if o["artykul"] in agencje],
        })
    return gotowe
