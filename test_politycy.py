"""Testy reguł oceny polityków, bez sieci i bez kosztów: python test_politycy.py"""
import datetime as dt
import unittest

import politycy as P
import politycy_zbierz as Z

DZIS = dt.date(2026, 11, 29)


def fakt(w, url="https://demagog.org.pl/x", **kw):
    return dict(typ="fakt", tresc="t", werdykt=w, dowod_url=url, **kw)


class Reguly(unittest.TestCase):
    def test_bez_dowodu_nie_liczy_sie(self):
        t = P.sprawdz_twierdzenie(fakt("falsz", "https://jakis-portal.pl/a"))
        self.assertEqual(t["werdykt_przyjety"], "niezweryfikowane")
        self.assertIsNone(t["punkty"])

    def test_dowod_z_poddomeny_i_zrodlo_pierwotne(self):
        self.assertEqual(P.rodzaj_dowodu("https://www.demagog.org.pl/wypowiedzi/1"), "fact_checker")
        self.assertEqual(P.rodzaj_dowodu("https://bdl.stat.gov.pl/x"), "zrodlo_pierwotne")
        self.assertIsNone(P.rodzaj_dowodu("https://fakegov.pl.evil.com/"))
        self.assertIsNone(P.rodzaj_dowodu("https://notgov.pl/"))

    def test_ai_bez_zatwierdzenia(self):
        self.assertIsNone(P.sprawdz_twierdzenie(fakt("prawda", kto="ai"))["punkty"])
        self.assertEqual(P.sprawdz_twierdzenie(fakt("prawda", kto="ai", zatwierdzil="Jan"))["punkty"], 1.0)

    def test_opinia_nie_jest_oceniana(self):
        t = P.sprawdz_twierdzenie(dict(typ="opinia", tresc="t", werdykt="falsz", dowod_url="https://demagog.org.pl/"))
        self.assertIsNone(t["werdykt_przyjety"])

    def test_sprostowanie(self):
        self.assertEqual(P.sprawdz_twierdzenie(fakt("falsz", sprostowanie_url="https://x.com/a/status/1"))["punkty"], 0.5)
        self.assertEqual(P.sprawdz_twierdzenie(fakt("prawda", sprostowanie_url="https://x.com/a/status/1"))["punkty"], 1.0)

    def test_za_malo_faktow(self):
        w = [dict(data="2026-11-01", twierdzenia=[fakt("prawda")] * (P.MIN_FAKTOW - 1))]
        self.assertIsNone(P.wynik_polityka(w, DZIS)["wynik"])

    def test_sciaganie_do_srodka_i_symetria(self):
        dobre = [dict(data="2026-11-01", twierdzenia=[fakt("prawda")] * 6)]
        zle = [dict(data="2026-11-01", twierdzenia=[fakt("falsz")] * 6)]
        a, b = P.wynik_polityka(dobre, DZIS)["wynik"], P.wynik_polityka(zle, DZIS)["wynik"]
        self.assertTrue(50 < a < 100 and 0 < b < 50)
        self.assertAlmostEqual(a - 50, 50 - b)  # ta sama reguła w obie strony

    def test_stare_wypowiedzi_poza_oknem(self):
        w = [dict(data="2023-01-01", twierdzenia=[fakt("falsz")] * 9)]
        self.assertEqual(P.wynik_polityka(w, DZIS)["faktow"], 0)

    def test_maskowanie(self):
        pol = [dict(imie_nazwisko="Anna Przykładowa", konto_x="anna_p", klub="Klub Alfa")]
        m = P.maskuj("@anna_p: Przykładowej nie słuchajcie, Klub Alfa wygra. @inny", pol)
        for slowo in ("anna_p", "Przykładow", "Alfa", "@inny"):
            self.assertNotIn(slowo, m)

    def test_probka_powtarzalna(self):
        d = {"a": list(range(20)), "b": list(range(3))}
        self.assertEqual(P.wylosuj_probke(d, 5, 7), P.wylosuj_probke(d, 5, 7))
        self.assertEqual([len(v) for v in P.wylosuj_probke(d, 5, 7).values()], [5, 3])

    def test_raport_symetrii(self):
        pol = [dict(id="1", klub="A", konto_x="a"), dict(id="2", klub="B", konto_x="b"), dict(id="3", klub="C", konto_x="c")]
        wp = [dict(polityk="1", twierdzenia=[fakt("prawda")] * 9), dict(polityk="2", twierdzenia=[fakt("prawda")]),
              dict(polityk="3", twierdzenia=[fakt("prawda")])]
        kluby, _ = P.raport_symetrii(pol, wp)
        self.assertTrue(kluby["A"]["rozjazd"])
        self.assertFalse(kluby["B"]["rozjazd"])


class Zbieranie(unittest.TestCase):
    def test_dopasowanie_kont(self):
        osoby = [dict(id="posel-1", imie_nazwisko="Jan Kowalski", _ur="1970-01-01"),
                 dict(id="posel-2", imie_nazwisko="Ewa Nowak", _ur="1980-02-02"),
                 dict(id="senator-x", imie_nazwisko="Adam Zieliński", _ur=""),
                 dict(id="posel-3", imie_nazwisko="Piotr Wiśniewski", _ur="1990-03-03")]
        wd = {"jan kowalski": [("jkowalski", "1970-01-01", "Q1"), ("jkowalski2", "1955-05-05", "Q2")],
              "ewa nowak": [("ewa_inna", "1999-09-09", "Q3")],
              "adam zieliński": [("azielinski", "1960-01-01", "Q4")]}
        reczne = {"posel-3": dict(konto_x="@pwis", zrodlo_konta="https://sejm.gov.pl", status_konta="")}
        o = {x["id"]: x for x in Z.dopasuj_konta(osoby, wd, reczne, "2026-11-29")}
        self.assertEqual((o["posel-1"]["konto_x"], o["posel-1"]["status_konta"]), ("jkowalski", "wikidata"))
        self.assertEqual(o["posel-2"]["konto_x"], "")  # inna data urodzenia = inna osoba
        self.assertEqual(o["senator-x"]["status_konta"], "wikidata_po_nazwisku")
        self.assertEqual((o["posel-3"]["konto_x"], o["posel-3"]["status_konta"]), ("pwis", "potwierdzone"))

    def test_polacz_posel_minister(self):
        o = Z.polacz([dict(id="posel-1", imie_nazwisko="Jan Kowalski", funkcja="posel", klub="KO"),
                      dict(id="minister-jan", imie_nazwisko="Jan  Kowalski", funkcja="minister", klub="", uwagi="Minister X")])
        self.assertEqual(len(o), 1)
        self.assertEqual(o[0]["funkcja"], "posel, minister")

    def test_oembed(self):
        dane = {"author_url": "https://twitter.com/anna_p",
                "html": '<blockquote class="twitter-tweet"><p lang="pl" dir="ltr">Bezrobocie 4,8%.<br>Tak &amp; tak.</p>'
                        '&mdash; Anna (@anna_p) <a href="https://twitter.com/anna_p/status/1">November 28, 2026</a></blockquote>'}
        self.assertEqual(Z.czytaj_oembed(dane), ("anna_p", "Bezrobocie 4,8%.\nTak & tak.", "2026-11-28"))

    def test_senat_parser(self):
        Z._get = lambda url, **kw: type("R", (), {"text": '<a href="/sklad/senatorowie/senator,1,11,jan-kowalski.html">Jan Kowalski</a>'
                                                          '<a href="/sklad/senatorowie/senator,1,11,jan-kowalski.html">Jan Kowalski</a>'})()
        self.assertEqual([s["imie_nazwisko"] for s in Z.senatorowie()], ["Jan Kowalski"])


if __name__ == "__main__":
    unittest.main()
