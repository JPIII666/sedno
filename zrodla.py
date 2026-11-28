"""Wczytuje bazę źródeł i ich oceny rzetelności, liczy grupy niezależności."""
import csv
import re

import ustawienia as U

# Właściciele zbyt ogólni, żeby łączyć po nich źródła (np. dwa różne stowarzyszenia)
OGOLNI = {"", "stowarzyszenie", "fundacja", "spółdzielnia", "do weryfikacji"}


def _grupa(wlasciciel, id_):
    """Źródła jednego właściciela liczą się jako jedno (metodologia, krok 3)."""
    w = re.sub(r"\(.*?\)", "", wlasciciel or "").strip().rstrip(",").strip()
    if w.lower().startswith("do weryfikacji") or w.lower() in OGOLNI:
        return "zrodlo:" + id_
    return "wlasciciel:" + w


def wczytaj():
    """Zwraca słownik id -> dane źródła (nazwa, domena, grupa, wynik...)."""
    oceny = {}
    try:
        with open(U.PLIK_OCENY, encoding="utf-8") as f:
            oceny = {r["id"]: r for r in csv.DictReader(f)}
    except FileNotFoundError:
        pass

    zrodla = {}
    with open(U.PLIK_ZRODLA, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            o = oceny.get(r["id"], {})
            wynik = (o.get("wynik") or "").strip().replace(",", ".")
            wynik = float(wynik) if wynik else None
            zrodla[r["id"]] = {
                "id": r["id"],
                "nazwa": r["nazwa"],
                "domena": r["domena"],
                "typ": r["typ"],
                "wlasciciel": r["wlasciciel_ostateczny"],
                "forma_wlasnosci": r["forma_wlasnosci"],
                "rss_url": r["rss_url"].strip(),
                "grupa": (o.get("grupa_niezaleznosci") or "").strip()
                or _grupa(r["wlasciciel_ostateczny"], r["id"]),
                "wynik": wynik,  # None = brak oceny
                "tymczasowa": wynik is None or (o.get("ocena_tymczasowa", "tak").strip().lower() != "nie"),
                "link_do_dowodow": (o.get("link_do_dowodow") or "").strip(),
                "data_oceny": (o.get("data_oceny") or "").strip(),
            }
    return zrodla


def wynik_do_statusu(zrodlo):
    """Wynik używany do liczenia statusu faktu (zastępczy, gdy brak oceny)."""
    return zrodlo["wynik"] if zrodlo["wynik"] is not None else U.WYNIK_ZASTEPCZY
