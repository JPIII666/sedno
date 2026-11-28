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

Wszystkie progi i ustawienia są w `ustawienia.py`. Oceny źródeł wpisujesz w `dane/oceny.csv`
(kolumna `wynik`, 0–100; `ocena_tymczasowa` = `nie`, gdy ocena jest zatwierdzona).
Kolumna `grupa_niezaleznosci` pozwala ręcznie poprawić, które źródła mają wspólnego właściciela.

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
