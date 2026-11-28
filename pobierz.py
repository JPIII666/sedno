"""Krok 1: pobiera najnowsze artykuły z kanałów RSS wszystkich źródeł."""
import calendar
import hashlib
import html
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser

import feedparser
import requests

import ustawienia as U

UA = {"User-Agent": "Mozilla/5.0 (compatible; fakty-prototyp/0.1)"}


def czysty_tekst(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def _jeden_kanal(zrodlo):
    try:
        r = requests.get(zrodlo["rss_url"], headers=UA, timeout=20)
        r.raise_for_status()
        kanal = feedparser.parse(r.content)
    except Exception as e:
        return zrodlo, [], f"{type(e).__name__}"
    granica = time.time() - U.GODZIN_WSTECZ * 3600
    wynik = []
    for e in kanal.entries:
        t = e.get("published_parsed") or e.get("updated_parsed")
        ts = calendar.timegm(t) if t else None
        if ts is None or ts < granica or ts > time.time() + 3600:
            continue
        link = e.get("link", "").strip()
        if not link:
            continue
        wynik.append({
            "id": hashlib.sha1(link.encode()).hexdigest()[:12],
            "zrodlo_id": zrodlo["id"],
            "tytul": czysty_tekst(e.get("title")),
            "lead": czysty_tekst(e.get("summary"))[:600],
            "link": link,
            "czas": ts,
        })
    return zrodlo, wynik, "ok"


def pobierz_kanaly(zrodla):
    z_rss = [z for z in zrodla.values() if z["rss_url"]]
    artykuly, raport = {}, []
    with ThreadPoolExecutor(16) as pula:
        for zrodlo, lista, status in pula.map(_jeden_kanal, z_rss):
            raport.append((zrodlo["nazwa"], status, len(lista)))
            for a in lista:
                artykuly.setdefault(a["id"], a)
    for nazwa, status, n in sorted(raport):
        print(f"  {nazwa:40s} {status:20s} {n} art.")
    lista = sorted(artykuly.values(), key=lambda a: -a["czas"])
    with open(U.PLIK_ARTYKULY, "w", encoding="utf-8") as f:
        json.dump(lista, f, ensure_ascii=False, indent=1)
    return lista


class _Akapity(HTMLParser):
    """Zbiera tekst z <p>, pomija skrypty, menu i stopki."""
    POMIN = {"script", "style", "nav", "footer", "aside", "form", "noscript"}

    def __init__(self):
        super().__init__()
        self.akapity, self._w_p, self._pomin, self._bufor = [], 0, 0, []

    def handle_starttag(self, tag, attrs):
        if tag in self.POMIN:
            self._pomin += 1
        elif tag == "p":
            self._w_p, self._bufor = 1, []

    def handle_endtag(self, tag):
        if tag in self.POMIN and self._pomin:
            self._pomin -= 1
        elif tag == "p" and self._w_p:
            t = re.sub(r"\s+", " ", "".join(self._bufor)).strip()
            if len(t) > 60:
                self.akapity.append(t)
            self._w_p = 0

    def handle_data(self, data):
        if self._w_p and not self._pomin:
            self._bufor.append(data)


def tresc_artykulu(link):
    """Najlepsza próba pobrania pierwszych akapitów. Gdy się nie uda, zwraca ''."""
    try:
        r = requests.get(link, headers=UA, timeout=15)
        r.raise_for_status()
        try:
            tekst = r.content.decode("utf-8")  # większość polskich stron to UTF-8
        except UnicodeDecodeError:
            tekst = r.text
        p = _Akapity()
        p.feed(tekst)
        return " ".join(p.akapity)[: U.MAX_ZNAKOW_TRESCI]
    except Exception:
        return ""
