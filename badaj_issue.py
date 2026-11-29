"""Uruchamia GitHub Actions przy formularzu „Zbadaj news”: bada news i odpisuje komentarzem."""
import json
import os
import traceback

import badaj
import ustawienia as U
import zgloszenia as ZG


def dane_z_formularza(body):
    p = ZG.pola(body)
    link = ZG.pole(p, "Link do newsa")
    tekst = ZG.pole(p, "Tekst newsa")
    m = ZG.LINK.search(link or "")
    if not m and not tekst:
        m = ZG.LINK.search(body or "")  # ktoś wkleił sam link bez formularza
    return (m.group(0).rstrip(".,;") if m else ""), tekst


def main():
    with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as f:
        zgl = json.load(f)["issue"]
    n = zgl["number"]
    link, tekst = dane_z_formularza(zgl.get("body"))
    try:
        if not link and not tekst:
            raise SystemExit("Brak linku i tekstu.")
        raport, md = badaj.badaj(link, tekst)
        if raport.get("juz_zbadany"):
            md = (f"**Ta historia była już zbadana ({raport['data']}), więc nie badam jej ponownie.** "
                  "Poniżej zapisany wynik.\n\n" + md)
        if raport.get("z_ai") and not raport.get("juz_zbadany"):
            badaj.zapisz(raport, md)  # workflow zapisuje go w repozytorium, strona pokaże go w „Zbadanych newsach”
        etykieta = "zbadane"
    except SystemExit as e:
        md, etykieta = f"**Nie udało się zbadać newsa.** {e}\n\nPodaj link albo wklej tekst.", "blad-badania"
    except Exception:
        traceback.print_exc()
        md, etykieta = "**Błąd podczas badania.** Szczegóły są w logu GitHub Actions.", "blad-badania"
    ZG._api("POST", f"/repos/{U.REPO}/issues/{n}/comments", {"body": md[:65000]})
    ZG._api("POST", f"/repos/{U.REPO}/issues/{n}/labels", {"labels": [etykieta]})
    print(md)


if __name__ == "__main__":
    main()
