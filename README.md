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

## Zbadaj news (wklejasz link albo tekst)

`badaj.py` bada jeden news: rozpoznaje źródło i jego ocenę, szuka tej samej historii w innych mediach
(nasze kanały RSS z ostatnich 36 h i Google News), a AI rozkłada news na twierdzenia i opinie.
Najpierw tani filtr (Haiku, `FILTR_MODEL`) sprawdza, czy w tekście w ogóle jest fakt do sprawdzenia.
Gdy to sama opinia, droższy model nie jest wywoływany.
Jak na stronie głównej, **status liczy kod, nie AI**: ✅ potwierdzone (źródło 80+ i drugie, niezależne, 60+),
🟡 podają też inne niezależne media, 🟠 tylko ten sam właściciel albo przedruk, ⚪ tylko w tym artykule.

Najprościej: **Issues → New issue → „Zbadaj news”**, wklej link albo tekst. Po 1–2 minutach raport pojawi się
w komentarzu (workflow `badanie.yml`). Działa tylko dla właściciela repozytorium, bo każde badanie to wywołanie AI.
Bez klucza `ANTHROPIC_API_KEY` raport pokazuje tylko źródło i podobne artykuły.

Na komputerze (Mac: `python3`):

```bash
python3 badaj.py https://www.rp.pl/...         # link
pbpaste | python3 badaj.py --tekst -           # tekst ze schowka (gdy strona ma paywall)
python3 badaj.py https://... --bez-ai          # za darmo, bez klucza
python3 test_badaj.py                          # testy
```

Raporty zapisują się w `dane/badania/` (Markdown i JSON). Koszt: jedno wywołanie AI na news,
ok. 0,05–0,10 USD na Opusie (`MODEL=claude-haiku-5-5` dużo taniej).

## Odwołania i wątpliwości (GitHub Issues, za darmo)

Media i czytelnicy zgłaszają odwołania od ocen i wątpliwości co do faktów przez dwa formularze
w zakładce **Issues** (`.github/ISSUE_TEMPLATE/`). Zasady są w metodologii, sekcja „Odwołania i zgłoszenia”.

1. **Przyjęcie (automat).** Workflow `zgloszenia.yml` sprawdza link do dowodu, nadaje numer (np. `ODW-2026-007`)
   i termin (fakt 7 dni, ocena 30 dni), dodaje etykiety. Zgłoszenie bez dowodu zamyka sam.
2. **Rada.** Na razie uruchamiasz ją ręcznie (`python rada.py <id>`), bo bez klucza API nie działa.
   Możesz dodać etykietę `u-rady`.
3. **Twoja decyzja.** Komentarz zaczynający się od `DECYZJA:` (opcjonalnie linia `Wynik: 62,5 -> 67,5`)
   i jedna etykieta: `uwzglednione`, `czesciowo` albo `odrzucone`. Potem zamknij zgłoszenie.
   Zmienioną ocenę wpisujesz jak zwykle w `dane/oceny.csv`.
4. **Rejestr.** Przy każdym budowaniu strony `zgloszenia.py pobierz` ściąga zgłoszenia, a zakładka „Odwołania”
   pokazuje wszystkie, także odrzucone. Otwarta wątpliwość dodaje znacznik przy fakcie.

Inne etykiety do ręcznego użycia: `duplikat`, `niezgodne`, `redakcja-potwierdzona` (gdy redakcja potwierdzi się mailem).
Terminy, limity i adres mailowy są w `ustawienia.py`. Testy: `python test_zgloszenia.py`.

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
