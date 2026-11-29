"""Uruchamia cały proces: RSS -> historie -> fakty (AI) -> strona.

Użycie:
    python buduj.py            # pełny przebieg (potrzebny klucz ANTHROPIC_API_KEY)
    python buduj.py --bez-ai   # tylko pobranie i grupowanie, wypisuje historie (darmowe)
    python buduj.py --strona   # tylko przebudowa strony z zapisanych danych (darmowe)
    python buduj.py --demo     # strona z przykładowych danych z 28.11.2026 (darmowe, bez klucza)
"""
import json
import os
import sys

import fakty
import grupuj
import pobierz
import politycy
import strona
import zgloszenia
import ustawienia as U
import zrodla as Z


def main():
    zrodla = Z.wczytaj()
    tymczasowe = any(z["wynik"] is None or z["tymczasowa"] for z in zrodla.values() if z["rss_url"])

    demo = "--demo" in sys.argv
    if "--strona" in sys.argv or demo:
        with open(U.PLIK_DEMO if demo else U.PLIK_HISTORIE, encoding="utf-8") as f:
            gotowe = json.load(f)
    else:
        print("1/4 Pobieram RSS...")
        artykuly = pobierz.pobierz_kanaly(zrodla)
        print(f"    {len(artykuly)} artykułów z ostatnich {U.GODZIN_WSTECZ} h")
        politycy.dopisz_do_archiwum(artykuly)  # do sprawdzania wypowiedzi polityków

        print("2/4 Grupuję w historie...")
        historie = grupuj.grupuj(artykuly, zrodla)
        for h in historie:
            print(f"  [{h['niezaleznych']} niezal.] " + " | ".join(a["tytul"][:50] for a in h["artykuly"][:3]))
        if "--bez-ai" in sys.argv:
            return

        if not os.environ.get("ANTHROPIC_API_KEY"):
            sys.exit("Brak ANTHROPIC_API_KEY. Ustaw klucz albo uruchom z --bez-ai.")
        print(f"3/4 Wyciągam fakty ({U.MODEL})...")
        gotowe = fakty.przetworz(historie, zrodla)
        for h in gotowe:
            for a in h["artykuly"]:
                a.pop("tresc", None)  # nie publikujemy treści cudzych artykułów
        with open(U.PLIK_HISTORIE, "w", encoding="utf-8") as f:
            json.dump(gotowe, f, ensure_ascii=False, indent=1)

    print("4/4 Generuję stronę...")
    zgloszenia.pobierz()  # rejestr odwołań z GitHub Issues (bez sieci: ostatni zapisany)
    strona.generuj(gotowe, zrodla, tymczasowe, demo)
    print(f"Gotowe: {os.path.join(U.KATALOG_STRONY, 'index.html')}")


if __name__ == "__main__":
    main()
