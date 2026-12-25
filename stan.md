# Aktualny stan gry

Każdy agent czyta ten plik przed pracą i aktualizuje go po pracy. Opisuje stan na teraz: nieaktualne informacje popraw lub usuń. Historia zmian kodu jest w `wersja.md`, a założenia gry w `CLAUDE.md`.

**Ostatnia aktualizacja:** 2026-12-25

## W skrócie

Wersja 0.9.0 działa: jedna plansza, platformy (prostokąty, skosy, elipsy) ustawiane myszką i dwa płynnie animowane patyczaki, które skaczą i walczą, z dźwiękami i muzyką.

## Uruchamianie

- Gra: dwuklik w `graj.bat` albo `.\.venv\Scripts\python.exe gra.py`.
- Testy: `.\.venv\Scripts\python.exe -m unittest` (78 testów gry, animacji i dźwięków, wszystkie przeszły 2026-12-25).

## Sterowanie

- Gracz 1: A i D ruch, W skok, S kucanie, C cios. Gracz 2: strzałki (góra skok, dół kucanie), przecinek cios.
- Kontrolery: lewa gałka lub krzyżak (w dół kucanie), przycisk 0 skok (zwykle A), 2 cios (X). Pierwszy podłączony steruje graczem 1, drugi graczem 2.
- Kucanie: tylko na ziemi, wolny chód, pod niskim sufitem nie da się wstać. Cios stojącego nie trafia kucającego, cios z kucków trafia.
- Walka: 10 ciosów wygrywa rundę, przez przeszkodę nie da się uderzyć, nowa runda po 3 s. Upadek nie odbiera życia.
- Krawędzie planszy są połączone: wyjście z boku, z dołu lub z góry przenosi na przeciwną stronę.
- Wybicie: skok w powietrzu tuż przy boku przeszkody wyrzuca w górę i od niej. Można tak wielokrotnie, także od tej samej ściany.
- Tab: ustawianie platform (wyjście z ustawiania zaczyna nową rundę). M: wyciszenie i przywrócenie dźwięku. F2: zwolnione tempo do oglądania ruchów. F11: pełny ekran. Esc: wyjście.
- Ustawianie: środek przesuwa, krawędź lub róg zmienia rozmiar, przeciągnięcie w pustym miejscu rysuje nową platformę, prawy przycisk usuwa. Kółko myszy obraca figurę pod kursorem co 15 stopni, K lub środkowy przycisk zmienia prostokąt w elipsę (w pustym miejscu: kształt nowych).

## Budowa kodu

- `swiat.py`: zasady bez rysowania (ruch, zderzenia, walka, edytor, zapis mapy). Stałe na górze pliku regulują skok i prędkość.
- `ksztalty.py`: elipsy i obrócone prostokąty. Zwykły prostokąt to `pygame.Rect`; inna figura to `Platforma` (Rect z `ksztalt` i `kat`), której rect NIE jest obwiednią, więc do zderzeń i rysowania służą funkcje z tego modułu.
- `gra.py`: okno, sterowanie, rysowanie planszy i zatrzymanie przy trafieniu (stałe `STOP_...`).
- `animacje.py`: szkielet, pozy, ciosy, bezwładne ciało i efekty. Tylko obserwuje patyczaki, nie zmienia zasad. Pozy i ciosy to tabele liczb na górze pliku (`CIOSY`, `GARDA`, `BIEG_STOPA`).
- `dzwieki.py`: dźwięki i muzyka, wszystko generowane kodem (bez licencji z zewnątrz). Gotowe pliki są w folderze `dzwieki/`; po zmianie brzmienia uruchom `dzwieki.py --generuj`. Samo `dzwieki.py` odtwarza wszystko po kolei. Bez karty dźwiękowej gra działa po cichu.
- Skok, odbicie i lądowanie do dźwięku rozpoznaje `dzwiek_ruchu` w `gra.py` z `vy`, `odrzut` i `na_ziemi` przed krokiem i po nim. Przy przebudowie `swiat.py` te pola muszą zachować znaczenie.
- Muzyka gra w walce, w ustawianiu platform jest cisza. Dźwięki `klik`, `strzal` i `wlocznia` czekają na menu i broń.
- Kolejny cios w ciągu 0,8 s to następny z serii; różnią się tylko wyglądem.
- Plansza nie może się trząść, bo musi pasować do prawdziwych przedmiotów.
- `test_gry.py`, `test_animacji.py`, `test_dzwiekow.py`: testy. Test losowej walki pilnuje, żeby kończyny nie przeskakiwały.
- Folder `animacje/`: robocza kopia, z której powstały animacje; tylko na dysku, nie dodawać do gita.
- `mapa.json`: mapa ustawiona na danym komputerze, poza gitem. Usunięcie pliku przywraca mapę domyślną.
- Po skosie da się wejść do ok. 60 stopni; bardziej stromy działa jak ściana. Mapa z figurami nie wczyta się w wersji starszej niż 0.9.0.
- Ruch liczy własny prosty kod, `pymunk` nie jest jeszcze używany.

## Wykonane

- Repozytorium połączone z GitHubem: `StudentPiotr123/patyczaki-projektor`, gałąź `main`.
- Opisany pomysł na grę i poprawiony haczyk w `CLAUDE.md`.
- Utworzone pliki `stan.md` i `wersja.md`.
- Zainstalowany Python i biblioteki; test rysowania i fizyki przeszedł.

## Środowisko (sprawdzone 2026-12-25)

- Windows 10 Pro, 64-bit.
- Python 3.14.11 w `%LOCALAPPDATA%\Programs\Python\Python314`.
- Środowisko projektu: folder `.venv` (nie trafia do gita). Uruchamianie: `.\.venv\Scripts\python.exe plik.py`.
- Biblioteki (`requirements.txt`): `pygame-ce` 2.5.8 (grafika, dźwięk, kontrolery), `pymunk` 7.4.0 (fizyka).
- Odtworzenie na innym komputerze: `python -m venv .venv`, potem `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`.
- Dysk C: wolne ok. 14 GB.

## Do zrobienia

- Sprawdzić grę z prawdziwym kontrolerem i projektorem (jeszcze nie sprawdzone, także numer przycisku ciosu).
- Zagrać w dwie osoby i dopasować siłę, zasięg i tempo ciosów (stałe na górze `swiat.py`).
- Ocenić na żywo tempo i wygląd animacji (dotąd sprawdzane na pojedynczych klatkach).
- Ocenić ze słuchu brzmienie i głośność dźwięków, także na głośnikach projektora (stałe `GLOSNOSC_...` w `dzwieki.py`).
- Sprawdzić na żywo ustawianie i chodzenie po skosach i elipsach (dotąd testy i scenariusz z wysyłanymi zdarzeniami).
- Dodać link do inspiracji w `CLAUDE.md`.
