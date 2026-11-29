# Sedno – prototyp (nazwa robocza)

Strona, która zbiera artykuły z polskich mediów, łączy je w historie i pokazuje tylko te fakty,
które podają niezależne, rzetelne źródła. Opinie i oceny są odfiltrowane, ale widoczne pod przyciskiem.

## Jak to działa (4 kroki, każdy w osobnym pliku)

| Krok | Plik | Co robi |
|---|---|---|
| 1 | `pobierz.py` | Pobiera artykuły z ostatnich 36 h z kanałów RSS z `dane/zrodla.csv` |
| 2 | `grupuj.py` | Łączy artykuły o tym samym wydarzeniu (podobieństwo słów). Zostawia historie z 3+ artykułami od 2+ niezależnych właścicieli |
| 3 | `fakty.py` | Claude rozbiera artykuły na twierdzenia i opinie. **Status liczy kod, nie AI**: „potwierdzone” = jedno źródło 80+ i drugie, niezależne, 60+ |
| 4 | `strona.py` | Generuje statyczną stronę w folderze `site/` |
| – | `rada.py` | Osobno, na żądanie: rada agentów ocenia źródła (patrz niżej) |
| – | `politycy_zbierz.py` | Osobno: konta X polityków i ocena ich wypowiedzi (patrz niżej) |

Wszystkie progi i ustawienia są w `ustawienia.py`. Oceny źródeł wpisujesz w `dane/oceny.csv`
(kolumna `wynik`, 0–100; `ocena_tymczasowa` = `nie`, gdy ocena jest zatwierdzona).
Kolumna `grupa_niezaleznosci` pozwala ręcznie poprawić, które źródła mają wspólnego właściciela.

## Rada nadzorcza (ocena źródeł przez kilku agentów AI)

`rada.py` ocenia jedno źródło według 12 kryteriów metodologii. Zamiast jednego modelu obraduje rada:

1. **Ocena.** Czterech specjalistów (przejrzystość, warsztat, korekty i orzeczenia, trafność) niezależnie ocenia swoje kryteria.
2. **Przegląd.** Każdy czyta cudze oceny i może zgłosić sprzeciw. Strażnik symetrii pilnuje, żeby oceniać pracę z faktami, a nie poglądy.
3. **Decyzja.** Przewodniczący rozstrzyga tylko spory. Przegrany głos trafia na stronę jako zdanie odrębne (zakładka „Rada”).

Agenci widzą tylko **teczkę dowodów** (`dane/teczki/<id>.json`, wzór: `PRZYKLAD.json`) i muszą podać numery dowodów.
Kod zamienia ocenę bez dowodu na „brak danych” i odrzuca sprzeciw bez dowodu, więc modele nie mogą się po prostu przegadać.
Wynik liczy kod według wzoru z metodologii. Ocena rady to propozycja: do `dane/oceny.csv` wpisujesz ją sam.

```bash
python rada.py PRZYKLAD --na-sucho            # test bez klucza i bez kosztów
python rada.py PL052                          # prawdziwe obrady (Haiku, ok. 0,01 USD za źródło)
RADA_MODEL=claude-opus-5-5 python rada.py PL052   # dokładniej, ok. 40 razy drożej
python rada.py --porownaj dane/oceny_reczne.csv   # zgodność rady z oceną ręczną, kryterium po kryterium
python rada.py --z-dowodow ../ocena/dowody.json   # szkice teczek z wyniku zbierz_dowody.py
python test_rada.py                           # testy reguł rady
```

Protokoły obrad zapisują się w `dane/rada/` i pojawiają się na stronie po następnym zbudowaniu.
Plik do porównania (`dane/oceny_reczne.csv`) ma kolumny `id,kryterium,ocena,link,uwagi`;
klucze kryteriów są w `kryteria.py`, a ocena to `1`, `0,5`, `0` albo `brak`.

## Politycy na X (ocena rzetelności wypowiedzi)

Podstrona `politycy.html`. Oceniamy sprawdzalne twierdzenia z wpisów posłów, senatorów i ministrów, nie poglądy.
Reguły są w `politycy.py` (na górze pliku, wszystkie liczby można zmieniać):

- Wpis dzielimy na twierdzenia: fakt, opinia, obietnica, prognoza, niesprawdzalne. Oceniamy tylko fakty.
  AI dostaje tekst z zamaskowanym nazwiskiem, partią i loginem.
- Werdykt (prawda 1, częściowa prawda 0,5, manipulacja 0,25, fałsz 0) liczy się tylko z linkiem do fact-checkera
  (Demagog, Konkret24, FakeNews.pl, AFP Sprawdzam) albo źródła pierwotnego (GUS, ISAP, Sejm, Eurostat...).
  AI werdyktów nie wydaje; propozycja AI liczy się dopiero z polem `zatwierdzil`.
- Kto sam sprostuje fałsz, dostaje 0,5. Wynik: średnia z 24 miesięcy, wpis sprzed roku waży połowę,
  ściągnięta do 50 czterema wirtualnymi faktami; pokazywana od 5 sprawdzonych faktów.
- Symetria: wyników partii nie liczymy. Liczymy, ile sprawdzeń przypada na konto w każdym klubie, i oznaczamy rozjazd
  ponad 2 razy od mediany. `wylosuj_probke()` losuje każdemu politykowi tyle samo wpisów do sprawdzenia.

Bez płatnego API X. Uruchamiaj na swoim komputerze (sieć w chmurze Claude blokuje API Sejmu i Wikidata):

```bash
python3 politycy_zbierz.py konta          # posłowie (API Sejmu), senatorowie (senat.gov.pl), ministrowie i konta X (Wikidata)
python3 politycy_zbierz.py fakt-checki    # artykuły fact-checkerów o politykach z bazy -> dane/politycy/kandydaci.csv
python3 politycy_zbierz.py wpis https://x.com/login/status/123 --na-sucho   # treść wpisu przez darmowy oEmbed X
python3 politycy_zbierz.py raport         # wyniki i raport symetrii
python3 test_politycy.py                  # testy reguł
```

Konta z Wikidata mają status `wikidata` (zgodne imię, nazwisko i data urodzenia) albo `wikidata_po_nazwisku`.
Sprawdzone ręcznie konta wpisz do `dane/politycy/konta_recznie.csv` (`id,imie_nazwisko,konto_x,zrodlo_konta,status_konta,uwagi`);
mają pierwszeństwo. Werdykty wpisujesz w `dane/politycy/wpisy.json` (pola `werdykt`, `dowod_url`, `kto`, `zatwierdzil`, `sprostowanie_url`).
Dopóki nie ma prawdziwych werdyktów, podstrona pokazuje fikcyjny przykład z `dane/politycy_demo.json`.

## Uruchomienie na komputerze

```bash
pip install -r requirements.txt
python buduj.py --demo      # strona z danych przykładowych, bez klucza
python buduj.py --bez-ai    # pobiera RSS i pokazuje znalezione historie, bez kosztów
export ANTHROPIC_API_KEY=... # klucz z console.anthropic.com
python buduj.py             # pełny przebieg
```

Potem otwórz `site/index.html` w przeglądarce.

## Darmowy hosting na GitHub Pages

1. Utwórz repozytorium na GitHubie i wrzuć do niego cały ten folder.
2. **Settings → Pages → Source: GitHub Actions.**
3. **Settings → Secrets and variables → Actions → New repository secret**: nazwa `ANTHROPIC_API_KEY`, wartość: Twój klucz.
4. **Actions → Buduj strone → Run workflow.** Strona będzie pod `https://<login>.github.io/<repozytorium>/`.

Bez klucza strona też się zbuduje, ale pokaże dane demonstracyjne.
Odświeża się sama o 6:00 i 18:00 (plik `.github/workflows/strona.yml`).

## Koszt

GitHub Pages i Actions są darmowe dla publicznego repozytorium. Płacisz tylko za API Claude.
Domyślny model to Claude Opus 5.5 z niskim wysiłkiem. Szacunkowo ok. 0,05–0,10 USD za historię,
czyli przy 12 historiach i 2 przebiegach dziennie do ok. 1–2 USD dziennie (powtarzające się historie są brane z pamięci podręcznej).
Najtańsza opcja: w `ustawienia.py` zmień `MODEL` na `claude-haiku-5-5` (ok. 30–40 razy taniej, mniej dokładnie).
Warto ustawić miesięczny limit wydatków w console.anthropic.com.

## Znane ograniczenia prototypu

- Część mediów blokuje pobieranie RSS lub treści (paywall). Wtedy AI widzi tylko tytuł i lead.
- Grupowanie jest proste i czasem złączy dwa różne wydarzenia. AI wtedy odrzuca niepasujące artykuły.
- Dopóki źródła nie mają ocen, „potwierdzone” znaczy „podane przez 2+ niezależnych właścicieli”.
- Przedruki z agencji (PAP itd.) rozpoznaje AI z treści; to nie zawsze działa.
