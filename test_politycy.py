"""Testy reguł oceny polityków, bez sieci i bez kosztów: python test_politycy.py"""
import datetime as dt
import unittest

import politycy as P
import politycy_zbierz as Z

DZIS = dt.date(2026, 11, 29)


ZR = {"a85": dict(wynik=85, grupa="A"), "b70": dict(wynik=70, grupa="B"), "a65": dict(wynik=65, grupa="A"),
      "c_bez": dict(wynik=None, grupa="C"), "d50": dict(wynik=50, grupa="D")}


def dow(st, zid=None, url="", kto="redakcja", ok=True):
    return dict(stanowisko=st, zrodlo_id=zid, url=url, kto=kto, cytat_sprawdzony=ok, cytat="x")


def fakt(*dowody, **kw):
    return dict(typ="fakt", tresc="t", dowody=list(dowody), **kw)


def werdykt(*dowody, **kw):
    return P.ustal_werdykt(fakt(*dowody, **kw), ZR)[0]


class Bramka(unittest.TestCase):
    def test_odrzuca_bez_kosztow(self):
        self.assertTrue(P.bramka("RT @ktos: świetny tekst o budżecie na 2026 rok"))
        self.assertTrue(P.bramka("Wstyd! Tak się nie rządzi."))
        self.assertTrue(P.bramka("Dziękuję wszystkim za piękne spotkanie, jesteście wspaniali, do zobaczenia!"))
        self.assertTrue(P.bramka("https://x.com/a #hashtag @ktos @inny super"))
        self.assertTrue(P.bramka("Ten rząd to katastrofa i kompromitacja na skalę europejską, wstyd."))
        self.assertTrue(P.bramka("Oni mają absolutnie zero pomysłów na nasze miasto i nasz region."))

    def test_przepuszcza_fakty(self):
        self.assertIsNone(P.bramka("Bezrobocie spadło w październiku do 4,8 procent, najniżej w historii."))
        self.assertIsNone(P.bramka("Sejm przyjął wczoraj ustawę o ochronie ludności, teraz czas na Senat."))


class Werdykt(unittest.TestCase):
    def test_dokument_pierwotny_wystarczy_i_wygrywa_z_mediami(self):
        self.assertEqual(werdykt(dow("potwierdza", url="https://stat.gov.pl/x")), "prawda")
        self.assertEqual(werdykt(dow("przeczy", url="https://stat.gov.pl/x"), dow("potwierdza", "a85"),
                                 dow("potwierdza", "b70")), "falsz")
        self.assertEqual(werdykt(dow("czesciowo", url="https://isap.sejm.gov.pl/x")), "czesciowa_prawda")

    def test_media_80_i_niezalezne_60(self):
        self.assertEqual(werdykt(dow("potwierdza", "a85"), dow("potwierdza", "b70")), "prawda")
        self.assertEqual(werdykt(dow("przeczy", "a85"), dow("przeczy", "b70")), "falsz")  # symetria
        self.assertEqual(werdykt(dow("potwierdza", "a85"), dow("potwierdza", "a65")), "niezweryfikowane")  # ten sam właściciel
        self.assertEqual(werdykt(dow("potwierdza", "b70"), dow("potwierdza", "c_bez")), "niezweryfikowane")  # brak 80+
        self.assertEqual(werdykt(dow("potwierdza", "a85")), "niezweryfikowane")

    def test_sporne_i_czesciowe(self):
        self.assertEqual(werdykt(dow("potwierdza", "a85"), dow("potwierdza", "b70"), dow("przeczy", "c_bez")), "sporne")
        self.assertEqual(werdykt(dow("potwierdza", "a85"), dow("potwierdza", "b70"), dow("przeczy", "d50")), "prawda")
        self.assertEqual(werdykt(dow("potwierdza", "a85"), dow("czesciowo", "b70")), "czesciowa_prawda")

    def test_ai_bez_sprawdzonego_cytatu_odpada(self):
        self.assertEqual(werdykt(dow("potwierdza", "a85", kto="ai", ok=False), dow("potwierdza", "b70", kto="ai")),
                         "niezweryfikowane")
        self.assertEqual(werdykt(dow("potwierdza", "a85", kto="ai"), dow("potwierdza", "b70", kto="ai")), "prawda")

    def test_zrodlo_spoza_bazy_i_falszywa_domena(self):
        self.assertEqual(werdykt(dow("potwierdza", url="https://stat.gov.pl.evil.com/")), "niezweryfikowane")
        self.assertIsNone(P.rodzaj_dowodu("https://notgov.pl/"))
        self.assertEqual(P.rodzaj_dowodu("https://bdl.stat.gov.pl/x"), "zrodlo_pierwotne")

    def test_werdykt_fact_checkera_i_sprostowanie(self):
        t = fakt(werdykt_reczny=dict(werdykt="falsz", dowod_url="https://demagog.org.pl/w/1"))
        self.assertEqual(P.sprawdz_twierdzenie(t, ZR)["punkty"], 0.0)
        t["sprostowanie_url"] = "https://x.com/a/status/1"
        self.assertEqual(P.sprawdz_twierdzenie(t, ZR)["punkty"], 0.5)
        t = fakt(werdykt_reczny=dict(werdykt="falsz", dowod_url="https://blog.pl/"))
        self.assertIsNone(P.sprawdz_twierdzenie(t, ZR)["punkty"])

    def test_cytat(self):
        self.assertTrue(P.cytat_jest_w("stopa bezrobocia  wyniosła 5,0%", "GUS: „Stopa bezrobocia wyniosła 5,0%” w październiku"))
        self.assertFalse(P.cytat_jest_w("stopa bezrobocia wyniosła 4,8%", "Stopa bezrobocia wyniosła 5,0%"))
        self.assertFalse(P.cytat_jest_w("5,0%", "5,0%"))  # za krótki


class Wynik(unittest.TestCase):
    def prawdy(self, n, st="potwierdza"):
        return [dict(data="2026-11-01", twierdzenia=[fakt(dow(st, url="https://stat.gov.pl/"))] * n)]

    def test_za_malo_faktow(self):
        self.assertIsNone(P.wynik_polityka(self.prawdy(P.MIN_FAKTOW - 1), ZR, DZIS)["wynik"])

    def test_sciaganie_do_srodka_i_symetria(self):
        a = P.wynik_polityka(self.prawdy(6), ZR, DZIS)["wynik"]
        b = P.wynik_polityka(self.prawdy(6, "przeczy"), ZR, DZIS)["wynik"]
        self.assertTrue(50 < a < 100 and 0 < b < 50)
        self.assertAlmostEqual(a - 50, 50 - b)

    def test_stare_poza_oknem(self):
        w = [dict(data="2023-01-01", twierdzenia=[fakt(dow("przeczy", url="https://stat.gov.pl/"))] * 9)]
        self.assertEqual(P.wynik_polityka(w, ZR, DZIS)["faktow"], 0)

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
        f = fakt(dow("potwierdza", url="https://stat.gov.pl/"))
        wp = [dict(polityk="1", twierdzenia=[f] * 9), dict(polityk="2", twierdzenia=[f]), dict(polityk="3", twierdzenia=[f])]
        kluby, _ = P.raport_symetrii(pol, wp, ZR)
        self.assertTrue(kluby["A"]["rozjazd"])
        self.assertFalse(kluby["B"]["rozjazd"])


class Lejek(unittest.TestCase):
    def test_kandydaci_po_jednym_na_wlasciciela(self):
        t = dt.datetime(2026, 11, 20).timestamp()
        arch = [dict(zrodlo_id="a85", tytul="Bezrobocie w październiku spadło do 5,0 proc.", lead="Dane GUS o bezrobociu", link="1", czas=t),
                dict(zrodlo_id="a65", tytul="Bezrobocie w październiku spadło", lead="GUS bezrobocie", link="2", czas=t),
                dict(zrodlo_id="b70", tytul="Bezrobocie spadło w październiku", lead="nowe dane", link="3", czas=t),
                dict(zrodlo_id="b70", tytul="Mecz reprezentacji w Warszawie", lead="piłka nożna", link="4", czas=t),
                dict(zrodlo_id="a85", tytul="Bezrobocie spadło", lead="", link="5", czas=t - 400 * 86400)]
        k = P.znajdz_kandydatow("Bezrobocie w październiku 2026 spadło do 4,8%", "2026-11-25", arch, ZR)
        linki = [a["link"] for _, a in k]
        self.assertEqual(len(linki), 2)  # po jednym z grupy A i B; mecz i stary artykuł odpadają
        self.assertIn("3", linki)
        self.assertTrue({"1", "2"} & set(linki) and not {"4", "5"} & set(linki))

    def test_na_sucho_bez_faktow_bez_dalszych_krokow(self):
        wp = [dict(tekst="Dziękuję za spotkanie."), dict(tekst="Bezrobocie spadło do 4,8 proc. w październiku.")]
        f = P.wyodrebnij_fakty(wp, [], P.KlientNaSucho())
        self.assertEqual([len(x) for x in f], [0, 1])

    def test_ocen_zrodla_sprawdza_cytat(self):
        class K:
            def zapytaj(self, *a):
                return {"zrodla": [{"nr": 1, "stanowisko": "przeczy", "cytat": "stopa bezrobocia wyniosła 5,0 proc."},
                                   {"nr": 2, "stanowisko": "potwierdza", "cytat": "zmyślony cytat którego nie ma"},
                                   {"nr": 3, "stanowisko": "nie_dotyczy", "cytat": ""}]}
        a = lambda i: dict(link=str(i), zrodlo_id="a85", tytul="t")
        d = P.ocen_zrodla("f", [(a(1), "W październiku stopa bezrobocia wyniosła 5,0 proc."), (a(2), "inny tekst"),
                                (a(3), "mecz")], K())
        self.assertEqual([(x["url"], x["cytat_sprawdzony"]) for x in d], [("1", True), ("2", False)])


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
