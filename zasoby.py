"""Pobiera fonty i ikonki serwisów przy budowaniu strony i zapisuje je w site/.

Dzięki temu przeglądarka czytelnika nie łączy się z Google przy każdym
wejściu (prywatność, RODO) i strona nie zależy od cudzych serwerów.
Gdy pobranie się nie uda, strona i tak działa: fonty wracają do linku Google,
a zamiast ikonki widać pierwszą literę nazwy.
"""
import os
import re
from concurrent.futures import ThreadPoolExecutor

import requests

import ustawienia as U

URL_FONTOW = ("https://fonts.googleapis.com/css2?family=Schibsted+Grotesk:wght@500;700;800"
              "&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@500;600&display=swap")
# Nowoczesny User-Agent, żeby Google zwrócił pliki woff2 z podziałem na zakresy znaków
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36"}
LINK_ZDALNY = (f'<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
               f'<link rel="stylesheet" href="{URL_FONTOW.replace("&", "&amp;")}">')

_ikony = set()


def fonty():
    """Zwraca znacznik <link> do fontów: lokalnych, a gdy się nie da, z Google."""
    katalog = os.path.join(U.KATALOG_STRONY, "fonty")
    try:
        css = requests.get(URL_FONTOW, headers=UA, timeout=20).text
        adresy = sorted(set(re.findall(r"url\((https://fonts\.gstatic\.com/[^)]+\.woff2)\)", css)))
        if not adresy:
            raise ValueError("brak plików woff2")
        os.makedirs(katalog, exist_ok=True)

        def pobierz(url):
            nazwa = re.sub(r"[^A-Za-z0-9._-]", "_", url.split("/s/")[-1])
            sciezka = os.path.join(katalog, nazwa)
            if not os.path.exists(sciezka):
                r = requests.get(url, headers=UA, timeout=20)
                r.raise_for_status()
                with open(sciezka, "wb") as f:
                    f.write(r.content)
            return url, nazwa

        with ThreadPoolExecutor(8) as p:
            for url, nazwa in p.map(pobierz, adresy):
                css = css.replace(url, nazwa)
        with open(os.path.join(katalog, "fonty.css"), "w", encoding="utf-8") as f:
            f.write(css)
        return '<link rel="stylesheet" href="fonty/fonty.css">'
    except Exception as e:
        print(f"  Fonty: zostaję przy Google Fonts ({type(e).__name__})")
        return LINK_ZDALNY


def ikonki(domeny):
    """Pobiera ikonki serwisów do site/ikony/. Zapamiętuje, które się udały."""
    domeny = sorted(set(domeny))
    katalog = os.path.join(U.KATALOG_STRONY, "ikony")
    os.makedirs(katalog, exist_ok=True)

    def pobierz(d):
        sciezka = os.path.join(katalog, d + ".png")
        try:
            if not os.path.exists(sciezka):
                r = requests.get(f"https://www.google.com/s2/favicons?domain={d}&sz=64", headers=UA, timeout=15)
                r.raise_for_status()
                if not r.headers.get("content-type", "").startswith("image/"):
                    return None
                with open(sciezka, "wb") as f:
                    f.write(r.content)
            return d
        except Exception:
            return None

    with ThreadPoolExecutor(16) as p:
        ok = [d for d in p.map(pobierz, domeny) if d]
    _ikony.update(ok)
    print(f"  Ikonki: {len(ok)} z {len(domeny)}")


def ikonka(domena):
    """Ścieżka do lokalnej ikonki albo '' (wtedy strona pokazuje literę)."""
    return f"ikony/{domena}.png" if domena in _ikony else ""
