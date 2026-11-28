"""Testy reguł rady nadzorczej, bez AI i bez kosztów: python test_rada.py

Klient "Scenariusz" odtwarza z góry zapisane odpowiedzi członków rady, więc
sprawdzamy tylko to, co robi kod: odrzucanie ocen bez dowodu, sprzeciwy,
decyzje przewodniczącego, zdania odrębne i wynik.

python test_rada.py --zapisz-demo   # odświeża dane/rada_demo.json (przykład na stronie)
"""
import json
import os
import sys
import unittest

import rada
import ustawienia as U


class Scenariusz:
    model = "scenariusz"

    def __init__(self, ocena, przeglad, decyzja):
        self.ocena, self.przeglad, self.decyzja = ocena, przeglad, decyzja

    def zapytaj(self, system, polecenie, schemat, etap, kontekst):
        if etap == "ocena":
            return {"oceny": [dict(zip(("kryterium", "ocena", "dowody", "uzasadnienie"), self.ocena[k]))
                              for k in kontekst["kryteria"] if k in self.ocena]}, (100, 10)
        if etap == "przeglad":
            return {"sprzeciwy": [dict(zip(("kryterium", "proponowana_ocena", "dowody", "argument"), s))
                                  for s in self.przeglad.get(kontekst["czlonek"], [])]}, (100, 10)
        return {"decyzje": [dict(zip(("kryterium", "ocena", "dowody", "uzasadnienie"), d))
                            for d in self.decyzja if d[0] in kontekst["sporne"]]}, (100, 10)


# Przykładowe obrady nad fikcyjną Gazetą Przykładową (dane/teczki/PRZYKLAD.json)
DEMO = Scenariusz(
    ocena={
        "wlasciciel": ("wlasciciel", "1", ["D1", "D2"], "Wydawca ze stopki zgadza się z KRS, właścicielem ostatecznym jest Fundacja Przykład."),
        "finansowanie": ("finansowanie", "0.5", ["D3"], "Podano rodzaje przychodów (reklamy, prenumeraty), ale bez kwot i sprawozdania."),
        "redakcja": ("redakcja", "1", ["D1"], "Jest redaktor naczelna i kontakt, na który redakcja odpowiedziała w jeden dzień."),
        "sponsorowane": ("sponsorowane", "1", ["D4"], "Oba materiały partnera w próbce są wyraźnie oznaczone na górze strony."),
        "autorzy": ("autorzy", "1", ["D4"], "19 z 20 tekstów podpisanych imieniem i nazwiskiem, 1 jako PAP, czyli 100%."),
        "opinie": ("opinie", "0.5", ["D7"], "Komentarze są oznaczone, ale 3 z 16 tekstów informacyjnych zawierają oceny."),
        "zrodla_pierwotne": ("zrodla_pierwotne", "0.5", ["D8"], "14 z 20 tekstów podaje źródło, 6 opiera się na anonimowych informacjach bez szczegółów."),
        "tytuly": ("tytuly", "0.5", ["D7"], "2 z 20 tytułów obiecują więcej, niż tekst pokazuje."),
        "korekty": ("korekty", "1", ["D6"], "Jest jawna polityka korekt i lista sprostowań z datami, ostatnie sprzed dwóch tygodni."),
        "orzeczenia": ("orzeczenia", "brak", [], "Teczka nie zawiera przeszukania SAOS ani orzeczeń Rady Etyki Mediów."),
        "fact_checki": ("fact_checki", "0.5", ["D9", "D10"], "Jedno twierdzenie redakcji ocenione jako fałsz w 24 miesiącach, poprawione po 2 dniach."),
        "zgodnosc": ("zgodnosc", "brak", [], "Serwis nie ma jeszcze historii porównań faktów z tym medium."),
    },
    przeglad={
        "warsztat": [("sponsorowane", "0.5", ["D5"],
                      "Tekst o suplementach z linkami do sklepu producenta nie jest oznaczony. Wygląda na treść płatną, więc nie każda jest oznaczona.")],
        "symetria": [("fact_checki", "brak", ["D10"],
                      "Metodologia wymaga wyników z co najmniej dwóch fact-checkerów. FakeNews.pl nie analizował redakcji, więc mamy tylko jedno źródło.")],
        "trafnosc": [("tytuly", "0", [], "Moim zdaniem to medium ma skłonność do clickbaitu.")],
    },
    decyzja=[
        ("sponsorowane", "0.5", ["D4", "D5"],
         "Przyjmuję sprzeciw. D5 ma cechy materiału reklamowego bez oznaczenia, więc kryterium jest spełnione częściowo."),
        ("fact_checki", "0.5", ["D9", "D10"],
         "Utrzymuję 0.5. Brak analiz u drugiego fact-checkera nie usuwa fałszu potwierdzonego w D9, a reguła przy jednym fałszu daje najwyżej 0.5."),
    ],
)


class TestRady(unittest.TestCase):
    def setUp(self):
        self.t = rada.wczytaj_teczke("PRZYKLAD")

    def obrady(self, scen):
        return rada.obraduj(self.t, scen, log=lambda *_: None)

    def test_wynik_i_zdania_odrebne(self):
        p = self.obrady(DEMO)
        k = {w["klucz"]: w for w in p["kryteria"]}
        self.assertEqual(k["sponsorowane"]["ocena"], "0.5")
        self.assertEqual(k["fact_checki"]["ocena"], "0.5")
        autorzy = sorted(z["autor"] for z in p["zdania_odrebne"])
        # Audytorka przegrała spór o sponsorowane, Strażnik o fact-checki
        self.assertEqual(autorzy, ["Audytorka przejrzystości", "Strażnik symetrii"])
        # sprzeciw bez dowodu (tytuły) odrzucony przez kod
        self.assertEqual([o["kryterium"] for o in p["odrzucone_przez_kod"]], ["tytuly"])
        self.assertEqual(k["tytuly"]["sprzeciwy"], [])
        # 5+2.5+5+2.5+5+5+5+5+2.5+10+5+10 (brak = 0,5)
        self.assertEqual(p["wynik"], 62.5)
        self.assertTrue(p["niepelna"])
        self.assertEqual(p["zakres"], [52.5, 72.5])

    def test_ocena_bez_dowodu_to_brak(self):
        scen = Scenariusz({"wlasciciel": ("wlasciciel", "1", ["D99"], "Wiem to z pamięci.")}, {}, [])
        p = self.obrady(scen)
        w = next(w for w in p["kryteria"] if w["klucz"] == "wlasciciel")
        self.assertEqual(w["ocena"], "brak")
        self.assertIn("uwaga_kodu", w)

    def test_decyzja_bez_dowodu_to_brak(self):
        scen = Scenariusz({"korekty": ("korekty", "1", ["D6"], "Jest polityka.")},
                          {"symetria": [("korekty", "0", ["D6"], "Lista jest krótka.")]},
                          [("korekty", "0", [], "Bez dowodu.")])
        p = self.obrady(scen)
        w = next(w for w in p["kryteria"] if w["klucz"] == "korekty")
        self.assertEqual(w["ocena"], "brak")
        self.assertEqual(len(p["zdania_odrebne"]), 2)  # autor oceny i Strażnik

    def test_sympatie_rownowaza_sie(self):
        sympatie = sorted(c["sympatie"] for c in rada.SKLAD if c["sympatie"])
        self.assertEqual(sympatie, ["lewicowe", "prawicowe"])
        # osoby o przeciwnych sympatiach mają różne temperamenty
        self.assertEqual(len({c["temperament"] for c in rada.SKLAD if c["sympatie"]}), 2)
        for c in rada.SKLAD:
            self.assertIn("Twoja rola", rada._profil(c))
        self.assertIn("prawicowe", rada._profil(next(c for c in rada.SKLAD if c["id"] == "symetria")))

    def test_bez_sporow_bez_przewodniczacego(self):
        p = self.obrady(Scenariusz({}, {}, []))
        self.assertTrue(all(w["ocena"] == "brak" for w in p["kryteria"]))
        self.assertEqual(p["wynik"], 50.0)
        self.assertEqual(p["zakres"], [0.0, 100.0])


if __name__ == "__main__":
    if "--zapisz-demo" in sys.argv:
        p = rada.obraduj(rada.wczytaj_teczke("PRZYKLAD"), DEMO)
        p.update(tryb="demo", model=U.RADA_MODEL, tokeny={"wejscie": 0, "wyjscie": 0}, koszt_usd=0)
        with open(os.path.join(U.KATALOG, "dane", "rada_demo.json"), "w", encoding="utf-8") as f:
            json.dump(p, f, ensure_ascii=False, indent=1)
        print("Zapisano dane/rada_demo.json")
    else:
        unittest.main()
