"""12 kryteriów z metodologii (tresci/metodologia.html). Wagi sumują się do 100.

Ten plik jest jedynym miejscem, gdzie są zapisane kryteria. Korzysta z niego rada
nadzorcza (rada.py) i porównanie z oceną ręczną.
"""

# klucz: (nazwa, waga, grupa, jak sprawdzamy, pełne punkty gdy)
KRYTERIA = {
    "wlasciciel": ("Właściciel ujawniony", 5, "Przejrzystość",
                   "Stopka, KRS, raporty giełdowe", "Właściciel ostateczny jest jawny i zgodny z KRS"),
    "finansowanie": ("Źródła finansowania", 5, "Przejrzystość",
                     "Strona „O nas”, sprawozdania", "Podane są główne źródła przychodów lub darczyńcy"),
    "redakcja": ("Redakcja i kontakt", 5, "Przejrzystość",
                 "Stopka redakcyjna", "Jest redaktor naczelny i działający kontakt do redakcji"),
    "autorzy": ("Autorzy podpisani", 5, "Przejrzystość",
                "Próbka 20 artykułów", "Co najmniej 90% tekstów ma imię i nazwisko autora lub agencję"),
    "sponsorowane": ("Oznaczanie treści sponsorowanych", 5, "Przejrzystość",
                     "Próbka 20 artykułów", "Każda treść płatna jest wyraźnie oznaczona"),
    "korekty": ("Polityka korekt", 10, "Praktyki redakcyjne",
                "Strona z zasadami, widoczne sprostowania", "Jest jawna polityka i realnie publikowane korekty z datą"),
    "opinie": ("Oddzielanie newsów od opinii", 10, "Praktyki redakcyjne",
               "Próbka 20 artykułów", "Opinie są oznaczone i nie ma ocen w tekście informacyjnym"),
    "zrodla_pierwotne": ("Cytowanie źródeł pierwotnych", 10, "Praktyki redakcyjne",
                         "Próbka 20 artykułów", "Kluczowe twierdzenia mają link lub nazwane źródło"),
    "tytuly": ("Tytuł zgodny z treścią", 5, "Praktyki redakcyjne",
               "Próbka 20 artykułów", "Tytuł nie obiecuje więcej, niż tekst dowodzi"),
    "fact_checki": ("Wyniki niezależnych fact-checków", 20, "Historia trafności",
                    "Demagog, AFP Sprawdzam, Konkret24, FakeNews.pl (co najmniej dwa)",
                    "Brak twierdzeń samej redakcji ocenionych jako fałsz w ostatnich 24 miesiącach"),
    "zgodnosc": ("Zgodność z innymi źródłami", 10, "Historia trafności",
                 "Porównanie faktów z historii na stronie Sedno", "Fakty redakcji potwierdzają inne rzetelne źródła"),
    "orzeczenia": ("Orzeczenia o nierzetelności", 10, "Historia trafności",
                   "Wyroki sądowe (SAOS), Rada Etyki Mediów",
                   "Brak prawomocnych przegranych o nieprawdę w 24 miesiącach"),
}

assert sum(k[1] for k in KRYTERIA.values()) == 100

# Ocena kryterium: 1, 0,5 albo 0. "brak" = brak danych: liczy się jako 0,5,
# a cały wynik jest oznaczony jako niepełny (metodologia, "Wzór i progi").
OCENY = ("1", "0.5", "0", "brak")


def punkty(ocena):
    return {"1": 1.0, "0.5": 0.5, "0": 0.0, "brak": 0.5}[ocena]


def opis(klucz):
    n, w, g, jak, pelne = KRYTERIA[klucz]
    return f"- {klucz} | {n} (waga {w}, grupa: {g}). Jak sprawdzamy: {jak}. Pełne punkty (1), gdy: {pelne}."
