"""Wszystkie ustawienia prototypu w jednym miejscu. Zmieniaj śmiało."""
import os

# --- Model AI -------------------------------------------------------------
# Domyślnie najnowszy Claude Opus. Tańsza opcja: ustaw zmienną MODEL=claude-haiku-5-5
MODEL = os.environ.get("MODEL", "claude-opus-5-5")
WYSILEK = os.environ.get("WYSILEK", "low")  # low / medium / high – im wyżej, tym drożej i dokładniej

# Badanie newsa (badaj.py): najpierw tani filtr "czy jest tu fakt do sprawdzenia", potem MODEL
FILTR_MODEL = os.environ.get("FILTR_MODEL", "claude-haiku-5-5")

# --- Rada nadzorcza (rada.py) ----------------------------------------------
# Domyślnie najtańszy model: ok. 0,01 USD za ocenę jednego źródła (10 wywołań).
# Dokładniejsza ocena: RADA_MODEL=claude-opus-5-5 (ok. 40 razy drożej).
RADA_MODEL = os.environ.get("RADA_MODEL", "claude-haiku-5-5")
RADA_WYSILEK = os.environ.get("RADA_WYSILEK", "low")

# --- Pobieranie ------------------------------------------------------------
GODZIN_WSTECZ = 36          # bierzemy artykuły z ostatnich N godzin
POBIERAJ_TRESC = True       # próbuj pobrać pierwsze akapity artykułu (lepsze fakty niż sam lead z RSS)
MAX_ZNAKOW_TRESCI = 3000    # ile znaków treści artykułu wysyłamy do AI

# --- Grupowanie artykułów w historie --------------------------------------
PROG_PODOBIENSTWA = 0.22    # 0–1; wyżej = ostrzejsze grupowanie (mniej, ale pewniejszych historii)
MIN_ARTYKULOW = 3           # historia musi mieć co najmniej tyle artykułów...
MIN_NIEZALEZNYCH = 2        # ...z co najmniej tylu niezależnych właścicieli
MAX_HISTORII = 12           # ile historii wysyłamy do AI w jednym przebiegu (koszt!)
MAX_ARTYKULOW_W_HISTORII = 10

# --- Progi z metodologii ----------------------------------------------------
PROG_WYSOKI = 80            # potwierdzenie: jedno źródło 80+ ...
PROG_UMIARKOWANY = 60       # ... i drugie, niezależne, 60+
# Dopóki źródło nie ma prawdziwej oceny, przy liczeniu statusu traktujemy je tak,
# jakby miało ten wynik. 60 = najniższy próg "umiarkowanej" rzetelności, więc
# nieocenione źródło nigdy nie waży więcej niż ocenione (próbna ocena 28.11.2026:
# żadne medium nie ma 80+). Fakt potwierdzi dopiero źródło 80+ albo dokument pierwotny.
# Na stronie takie źródło jest pokazane jako "brak oceny", nie jako 60.
WYNIK_ZASTEPCZY = 60

# --- Pliki ------------------------------------------------------------------
KATALOG = os.path.dirname(os.path.abspath(__file__))
PLIK_ZRODLA = os.path.join(KATALOG, "dane", "zrodla.csv")
PLIK_OCENY = os.path.join(KATALOG, "dane", "oceny.csv")
PLIK_ARTYKULY = os.path.join(KATALOG, "dane", "artykuly.json")
PLIK_CACHE = os.path.join(KATALOG, "dane", "cache_fakty.json")
PLIK_HISTORIE = os.path.join(KATALOG, "dane", "historie.json")
PLIK_DEMO = os.path.join(KATALOG, "dane", "demo_historie.json")
KATALOG_STRONY = os.path.join(KATALOG, "site")

# --- Odwołania i zgłoszenia (zgloszenia.py, metodologia: "Odwołania i zgłoszenia") ---
REPO = os.environ.get("GITHUB_REPOSITORY", "JPIII666/sedno")   # tu trafiają zgłoszenia (GitHub Issues)
ADRES_STRONY = "jpiii666.github.io/sedno"
TERMIN_DNI = {"watpliwosc": 7, "odwolanie": 30}   # ile dni na decyzję
LIMIT_OTWARTYCH = 3        # tyle otwartych zgłoszeń naraz może mieć jedno konto
HAMULEC = 30               # powyżej tylu otwartych zgłoszeń odwołania czytelników czekają
EMAIL_ZGLOSZEN = ""        # adres Sedna dla redakcji i osób bez GitHuba; pusty = link ukryty
