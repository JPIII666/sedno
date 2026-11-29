"""Testy odwołań i zgłoszeń, bez sieci: python test_zgloszenia.py"""
import datetime as dt
import os
import unittest

import kryteria as K
import ustawienia as U
import zgloszenia as Z


def odwolanie(nr=7, dowod="https://example.org/korekty", kim="Czytelnik", **inne):
    body = (f"### Źródło\n\nPL052 – OKO.press\n\n### Kryterium\n\nPolityka korekt\n\n"
            f"### Co jest źle i jaka ocena byłaby właściwa\n\nSą sprostowania z datą.\n\n"
            f"### Link do dowodu\n\n{dowod}\n\n### Dodatkowe dowody (opcjonalnie)\n\n_No response_\n\n### Kim jesteś?\n\n{kim}")
    z = {"number": nr, "title": "[Odwołanie] OKO.press", "body": body, "created_at": "2026-12-01T10:00:00Z",
         "labels": [{"name": "zgloszenie"}, {"name": "odwolanie"}], "state": "open",
         "html_url": f"https://github.com/{U.REPO}/issues/{nr}"}
    z.update(inne)
    return z


def watpliwosc(nr=8, tresc="Sąd Apelacyjny oddalił zażalenie."):
    body = (f"### Link do historii (albo jej tytuł)\n\nSąd oddalił zażalenie\n\n### Treść twierdzenia\n\n{tresc}\n\n"
            "### Co jest nie tak?\n\nFakt jest nieprawdziwy\n\n### Wyjaśnienie\n\nTo było postanowienie.\n\n"
            "### Link do dowodu\n\nhttps://example.org/sad\n\n### Kim jesteś?\n\nCzytelnik")
    return {"number": nr, "title": "[Wątpliwość] Sąd", "body": body, "created_at": "2026-12-01T10:00:00Z",
            "labels": [], "state": "open", "html_url": f"https://github.com/{U.REPO}/issues/{nr}"}


class Przyjecie(unittest.TestCase):
    def test_numer_i_termin(self):
        self.assertEqual(Z.numer(odwolanie()), "ODW-2026-007")
        self.assertEqual(Z.termin(odwolanie()), dt.date(2026, 12, 31))   # 30 dni
        self.assertEqual(Z.termin(watpliwosc()), dt.date(2026, 12, 8))   # 7 dni, typ z tytułu
        self.assertEqual(Z.numer(watpliwosc()), "WAT-2026-008")

    def test_przyjete(self):
        p = Z.przyjmij(odwolanie())
        self.assertFalse(p["zamknij"])
        self.assertEqual(p["etykiety"], ["zgloszenie", "odwolanie"])
        self.assertIn("ODW-2026-007", p["komentarz"])
        self.assertIn("2026-12-31", p["komentarz"])

    def test_bez_dowodu_zamkniete(self):
        for zly in ("brak", "zobacz stopkę", "_No response_"):
            p = Z.przyjmij(odwolanie(dowod=zly))
            self.assertTrue(p["zamknij"], zly)
            self.assertIn("bez-dowodu", p["etykiety"])

    def test_limit_nowe_konto_redakcja_hamulec(self):
        self.assertIn("w-kolejce", Z.przyjmij(odwolanie(), otwarte_autora=3)["etykiety"])
        self.assertIn("nowe-konto", Z.przyjmij(odwolanie(), wiek_konta_dni=2)["etykiety"])
        self.assertIn("wstrzymane", Z.przyjmij(odwolanie(), otwarte_wszystkie=31)["etykiety"])
        # hamulec nie dotyczy redakcji ani wątpliwości co do faktów
        red = Z.przyjmij(odwolanie(kim="Redakcja ocenianego medium"), otwarte_wszystkie=31)["etykiety"]
        self.assertIn("redakcja", red)
        self.assertNotIn("wstrzymane", red)
        self.assertNotIn("wstrzymane", Z.przyjmij(watpliwosc(), otwarte_wszystkie=31)["etykiety"])

    def test_cudze_zgloszenie_pominiete(self):
        p = Z.przyjmij({"number": 1, "title": "Literówka w stopce", "body": "", "created_at": "2026-12-01T00:00:00Z"})
        self.assertEqual(p["etykiety"], [])


class Rejestr(unittest.TestCase):
    def test_w_toku_i_po_terminie(self):
        self.assertEqual(Z.wpis(odwolanie(), teraz=dt.date(2026, 12, 10))["stan"], "przyjęte")
        self.assertEqual(Z.wpis(odwolanie(), teraz=dt.date(2027, 1, 2))["stan"], "przekroczony termin")

    def test_decyzja_wlasciciela(self):
        z = odwolanie(labels=[{"name": "zgloszenie"}, {"name": "odwolanie"}, {"name": "uwzglednione"}], state="closed")
        kom = [{"author_association": "NONE", "body": "DECYZJA: podrzucam swoją"},
               {"author_association": "OWNER", "body": "DECYZJA: Sprostowania są od marca 2026.\nWynik: 62,5 -> 67,5"}]
        w = Z.wpis(z, kom)
        self.assertEqual((w["stan"], w["decyzja"]), ("rozstrzygnięte", "uwzględnione"))
        self.assertEqual(w["uzasadnienie"], "Sprostowania są od marca 2026.")
        self.assertEqual((w["wynik_przed"], w["wynik_po"]), ("62,5", "67,5"))

    def test_kto_bez_loginu(self):
        w = Z.wpis(odwolanie(kim="Redakcja ocenianego medium", user={"login": "jan"}))
        self.assertEqual(w["kto"], "redakcja (niepotwierdzona)")
        self.assertNotIn("jan", str(w))

    def test_znacznik_przy_fakcie(self):
        w = Z.wpis(watpliwosc(tresc="Sąd Apelacyjny oddalił zażalenie."))
        mapa = Z.otwarte_watpliwosci([w])
        self.assertIn(Z.norm("sąd apelacyjny oddalił zażalenie"), mapa)

    def test_link_wypelnia_pola(self):
        url = Z.link_watpliwosci("Fakt X", "Historia Y")
        self.assertIn("template=watpliwosc.yml", url)
        self.assertIn("twierdzenie=Fakt+X", url)


class Formularze(unittest.TestCase):
    def test_kryteria_w_formularzu(self):
        with open(os.path.join(U.KATALOG, ".github", "ISSUE_TEMPLATE", "odwolanie.yml"), encoding="utf-8") as f:
            tresc = f.read()
        for nazwa, *_ in K.KRYTERIA.values():
            self.assertIn(f"- {nazwa}\n", tresc)
        for pole in ("id: zrodlo", "id: dowod", "label: Link do dowodu", "label: Kim jesteś?"):
            self.assertIn(pole, tresc)


if __name__ == "__main__":
    unittest.main()
