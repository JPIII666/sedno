"""Krok 2: łączy artykuły o tym samym wydarzeniu w historie.

Prosta, jawna metoda bez zewnętrznych usług: podobieństwo słów (TF-IDF)
w tytule i leadzie oraz bliskość w czasie. AI w kroku 3 dodatkowo odrzuca
artykuły, które do historii nie pasują.
"""
import math
import re
from collections import Counter

import ustawienia as U

STOP = set("""
a aby ale albo ani aż bez bo by być był była było były będzie będą chce co czy dla do dwa
dziś gdy gdzie go i ich ile im ja jak jako jej jest jeszcze jego już kiedy kto która które
który ma mają może można mu na nad nas nie nich niż nim no o od oraz po pod podczas przed
przez przy roku się są ta tak także tam te tego tej ten też to tu tutaj tym tylko u w we wie
więcej wszystko z za ze że żeby r zł proc mln mld tys czytaj więcej zobacz także wideo foto
oto nowe nowy nowa sobota niedziela poniedziałek wtorek środa czwartek piątek
""".split())


def _slowa(tekst):
    out = []
    for s in re.findall(r"[a-ząćęłńóśźż0-9]+", tekst.lower()):
        if len(s) < 4 or s in STOP:
            continue
        out.append(s[:6])  # bardzo prosty "stemming": polska odmiana zmienia końcówki
    return out


def _wektory(artykuly):
    dok = [Counter(_slowa(a["tytul"] + " " + a["tytul"] + " " + a["lead"])) for a in artykuly]
    df = Counter(s for d in dok for s in d)
    n = len(dok)
    wektory = []
    for d in dok:
        v = {s: (1 + math.log(c)) * math.log(n / df[s]) for s, c in d.items() if df[s] > 1}
        norma = math.sqrt(sum(x * x for x in v.values())) or 1
        wektory.append({s: x / norma for s, x in v.items()})
    return wektory


def _cos(a, b):
    if len(a) > len(b):
        a, b = b, a
    return sum(x * b.get(s, 0) for s, x in a.items())


def grupuj(artykuly, zrodla):
    wektory = _wektory(artykuly)
    grupy = []  # każda: {"art": [indeksy], "srodek": wektor}
    for i in sorted(range(len(artykuly)), key=lambda i: artykuly[i]["czas"]):
        v = wektory[i]
        if not v:
            continue
        najlepsza, podob = None, 0.0
        for g in grupy:
            p = _cos(v, g["srodek"])
            if p > podob:
                najlepsza, podob = g, p
        if najlepsza and podob >= U.PROG_PODOBIENSTWA:
            najlepsza["art"].append(i)
            k = len(najlepsza["art"])
            s = {x: y * (k - 1) / k for x, y in najlepsza["srodek"].items()}
            for x, y in v.items():
                s[x] = s.get(x, 0) + y / k
            najlepsza["srodek"] = s
        else:
            grupy.append({"art": [i], "srodek": dict(v)})

    historie = []
    for g in grupy:
        arts = [artykuly[i] for i in g["art"]]
        # jeden artykuł na źródło (najnowszy), żeby żadne źródło nie dominowało
        na_zrodlo = {}
        for a in sorted(arts, key=lambda a: -a["czas"]):
            na_zrodlo.setdefault(a["zrodlo_id"], a)
        arts = list(na_zrodlo.values())
        niezalezne = {zrodla[a["zrodlo_id"]]["grupa"] for a in arts}
        if len(arts) < U.MIN_ARTYKULOW or len(niezalezne) < U.MIN_NIEZALEZNYCH:
            continue
        # preferuj różnorodność właścicieli, gdy artykułów jest za dużo
        arts.sort(key=lambda a: -a["czas"])
        wybrane, uzyte = [], set()
        for a in arts:
            if zrodla[a["zrodlo_id"]]["grupa"] not in uzyte:
                wybrane.append(a)
                uzyte.add(zrodla[a["zrodlo_id"]]["grupa"])
        wybrane += [a for a in arts if a not in wybrane]
        historie.append({
            "artykuly": wybrane[: U.MAX_ARTYKULOW_W_HISTORII],
            "niezaleznych": len(niezalezne),
            "czas": max(a["czas"] for a in arts),
        })
    historie.sort(key=lambda h: (-h["niezaleznych"], -h["czas"]))
    return historie[: U.MAX_HISTORII]
