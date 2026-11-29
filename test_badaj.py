"""Testy badania newsa, bez sieci i bez klucza: python test_badaj.py"""
import unittest

import badaj as B
import badaj_issue as BI
import zrodla as Z


def art(id_, zrodlo_id, tytul, lead=""):
    return {"id": id_, "zrodlo_id": zrodlo_id, "tytul": tytul, "lead": lead, "link": f"https://x/{id_}", "czas": 0}


class Zrodlo(unittest.TestCase):
    def setUp(self):
        self.z = Z.wczytaj()

    def test_domena_i_subdomena(self):
        self.assertEqual(B.znajdz_zrodlo("https://www.rp.pl/polityka/art1", self.z)["id"], "PL027")
        self.assertEqual(B.znajdz_zrodlo("https://wiadomosci.onet.pl/kraj/x", self.z)["id"], "PL019")
        self.assertIsNone(B.znajdz_zrodlo("https://przyklad-spoza-bazy.pl/a", self.z))

    def test_spoza_bazy_nie_pomaga_w_potwierdzeniu(self):
        x = B.zrodlo_spoza_bazy("https://www.blog.example/a")
        self.assertEqual(x["domena"], "blog.example")
        self.assertTrue(x["spoza_bazy"])


class Podobne(unittest.TestCase):
    def test_wybiera_te_sama_historie_i_jedno_na_zrodlo(self):
        news = {"tytul": "Sejm przyjął ustawę o asystencji osobistej osób niepełnosprawnych",
                "lead": "", "tresc": "Posłowie przyjęli ustawę o asystencji osobistej.", "link": "https://n"}
        kandydaci = [
            art("a", "PL007", "Ustawa o asystencji osobistej przyjęta przez Sejm"),
            art("b", "PL007", "Sejm: asystencja osobista dla niepełnosprawnych przyjęta"),
            art("c", "PL027", "Asystencja osobista. Sejm przyjął ustawę"),
            art("d", "PL019", "Mecz reprezentacji Polski w piłce nożnej zakończony remisem"),
            art("e", "PL052", "Pogoda na weekend: śnieg w górach"),
        ]
        wynik = B.podobne(news, kandydaci, prog=0.1)
        zrodla = [w["zrodlo_id"] for w in wynik]
        self.assertIn("PL027", zrodla)
        self.assertEqual(zrodla.count("PL007"), 1)
        self.assertNotIn("PL019", zrodla)

    def test_zapytanie_google_bez_krotkich_slow(self):
        self.assertEqual(B.zapytanie_google("Sejm przyjął ustawę o asystencji"), "Sejm przyjął ustawę asystencji")


class Raport(unittest.TestCase):
    def setUp(self):
        self.z = Z.wczytaj()
        self.z["PL001"] = dict(self.z["PL001"], wynik=85.0)  # PAP 80+, żeby sprawdzić potwierdzenie
        self.news = dict(art("news", "PL027", "Sejm przyjął ustawę"), tresc="...")
        self.inne = [art("a", "PL001", "PAP: Sejm przyjął ustawę"), art("b", "PL007", "TVN24: ustawa"),
                     art("c", "PL019", "Inne wydarzenie")]
        self.ai = {
            "tytul": "Sejm przyjął ustawę o asystencji osobistej",
            "artykuly": [{"nr": 1, "dotyczy": True, "agencja": ""}, {"nr": 2, "dotyczy": True, "agencja": ""},
                         {"nr": 3, "dotyczy": True, "agencja": ""}, {"nr": 4, "dotyczy": False, "agencja": ""}],
            "twierdzenia": [
                {"tresc": "Za ustawą głosowało 400 posłów.", "artykuly": [1, 3]},
                {"tresc": "Sejm przyjął ustawę 28 listopada.", "artykuly": [1, 2, 3]},
                {"tresc": "Ustawa wejdzie w życie w 2027 roku.", "artykuly": [1]},
                {"tresc": "Ustawa dotyczy 100 tys. osób.", "artykuly": [4]},  # artykuł odrzucony -> tylko tu
            ],
            "sprzecznosci": [{"czego_dotyczy": "liczba głosów", "wersje": [
                {"tresc": "400", "artykuly": [1]}, {"tresc": "398", "artykuly": [2]}]}],
            "opinie": [{"tresc": "To przełomowa ustawa.", "artykul": 1}, {"tresc": "Opinia PAP", "artykul": 2}],
        }

    def test_statusy_liczy_kod(self):
        r = B.zloz(self.news, self.inne, self.z, self.ai)
        st = {t["tresc"]: t["status"] for t in r["twierdzenia"]}
        self.assertEqual(st["Sejm przyjął ustawę 28 listopada."], "potwierdzone")   # PAP 85 + Rz 75
        self.assertEqual(st["Za ustawą głosowało 400 posłów."], "podają też inne media")  # Rz 75 + TVN24 70
        self.assertEqual(st["Ustawa wejdzie w życie w 2027 roku."], "tylko w tym artykule")
        self.assertEqual(st["Ustawa dotyczy 100 tys. osób."], "tylko w tym artykule")
        self.assertEqual(r["twierdzenia"][0]["status"], "potwierdzone")
        self.assertEqual(r["opinie"], ["To przełomowa ustawa."])
        self.assertEqual([a["dotyczy"] for a in r["artykuly"]], [True, True, False])

    def test_ten_sam_wlasciciel_nie_potwierdza(self):
        self.inne[0] = art("a", "PL027", "Rzeczpospolita drugi raz")
        r = B.zloz(self.news, self.inne, self.z, self.ai)
        st = {t["tresc"]: t["status"] for t in r["twierdzenia"]}
        self.assertEqual(st["Sejm przyjął ustawę 28 listopada."], "podają też inne media")
        ai = dict(self.ai, twierdzenia=[{"tresc": "X", "artykuly": [1, 2]}])
        self.assertEqual(B.zloz(self.news, self.inne, self.z, ai)["twierdzenia"][0]["status"],
                         "podaje też to samo źródło lub przedruk")

    def test_markdown(self):
        md = B.markdown(B.zloz(self.news, self.inne, self.z, self.ai))
        self.assertIn("✅ Sejm przyjął ustawę 28 listopada.", md)
        self.assertIn("Opinie i interpretacje", md)
        self.assertIn("liczba głosów", md)
        self.assertIn("Rzeczpospolita", md)

    def test_bez_ai(self):
        md = B.markdown(B.zloz(self.news, self.inne, self.z, None))
        self.assertIn("Przebieg bez AI", md)
        self.assertIn("TVN24", md)


class Filtr(unittest.TestCase):
    def test_raport_bez_faktow(self):
        z = Z.wczytaj()
        news = dict(art("news", "PL027", "Felieton o rządzie"), tresc="Uważam, że rząd jest słaby.")
        r = B.zloz(news, [], z, None)
        r["bez_faktow"] = "Tekst to opinia autora."
        md = B.markdown(r)
        self.assertIn("Brak weryfikowalnych faktów", md)
        self.assertNotIn("Przebieg bez AI", md)


class Pamiec(unittest.TestCase):
    def test_klucz_linku(self):
        for l in ("https://www.Example.pl/kraj/news/?utm_source=x#a", "example.pl/kraj/news", "http://example.pl/kraj/news/"):
            self.assertEqual(B.klucz_linku(l), "example.pl/kraj/news")

    def test_ten_sam_news_nie_jest_badany_drugi_raz(self):
        import json, os, tempfile
        with tempfile.TemporaryDirectory() as d:
            r = {"data": "2026-11-29", "z_ai": True, "tytul": "Sejm przyjął ustawę o asystencji osobistej",
                 "klucze": B.klucze("https://rp.pl/a/1", "", "Sejm przyjął ustawę o asystencji osobistej")}
            json.dump(r, open(os.path.join(d, "x.json"), "w"))
            json.dump(dict(r, z_ai=False, klucze=["l:bez-ai.pl/a"]), open(os.path.join(d, "y.json"), "w"))
            self.assertEqual(B.juz_zbadany("https://www.rp.pl/a/1/", katalog=d)["id"], "x")
            self.assertEqual(B.juz_zbadany("", "Sejm przyjął ustawę o asystencji osobistej\nTreść...", katalog=d)["id"], "x")
            self.assertIsNone(B.juz_zbadany("https://rp.pl/a/2", katalog=d))
            self.assertIsNone(B.juz_zbadany("https://bez-ai.pl/a", katalog=d))  # bez AI nie blokuje badania


class TaSamaHistoria(unittest.TestCase):
    def test_inne_medium_ta_sama_historia(self):
        r = {"tytul": "Rząd przyjął projekt ustawy o podwyżce płacy minimalnej od lipca",
             "artykuly": [{"tytul": "Płaca minimalna w górę od lipca. Rząd zdecydował", "dotyczy": True}]}
        self.assertTrue(B.ta_sama_historia("Płaca minimalna wzrośnie. Rząd przyjął projekt ustawy", r))
        self.assertFalse(B.ta_sama_historia("Sejm przyjął ustawę o asystencji osobistej", r))
        self.assertFalse(B.ta_sama_historia("Płaca", r))  # za mało słów

    def test_stara_historia_badana_od_nowa(self):
        import datetime as dt, json, os, tempfile
        t = "Rząd przyjął projekt ustawy o podwyżce płacy minimalnej od lipca"
        with tempfile.TemporaryDirectory() as d:
            for n, dni in (("swiezy", 1), ("stary", 10)):
                data = (dt.date.today() - dt.timedelta(days=dni)).isoformat()
                json.dump({"data": data, "z_ai": True, "tytul": t + " " + n, "klucze": [], "artykuly": []},
                          open(os.path.join(d, n + ".json"), "w"))
            self.assertEqual(B.juz_zbadany(tytul="Płaca minimalna: rząd przyjął projekt ustawy o podwyżce", katalog=d)["id"], "swiezy")
            os.remove(os.path.join(d, "swiezy.json"))
            self.assertIsNone(B.juz_zbadany(tytul="Płaca minimalna: rząd przyjął projekt ustawy o podwyżce", katalog=d))


class Formularz(unittest.TestCase):
    def test_link_i_tekst(self):
        body = "### Link do newsa\n\nhttps://www.rp.pl/a/b.\n\n### Tekst newsa (opcjonalnie)\n\n_No response_"
        self.assertEqual(BI.dane_z_formularza(body), ("https://www.rp.pl/a/b", ""))
        body = "### Link do newsa\n\n_No response_\n\n### Tekst newsa (opcjonalnie)\n\nTytuł\nTreść"
        self.assertEqual(BI.dane_z_formularza(body), ("", "Tytuł\nTreść"))

    def test_sam_link_bez_formularza(self):
        self.assertEqual(BI.dane_z_formularza("zobacz https://oko.press/x"), ("https://oko.press/x", ""))


if __name__ == "__main__":
    unittest.main()
