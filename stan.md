# Aktualny stan gry

Każdy agent czyta ten plik przed pracą i aktualizuje go po pracy. Opisuje stan na teraz: nieaktualne informacje popraw lub usuń. Historia zmian kodu jest w `wersja.md`, a założenia gry w `CLAUDE.md`.

**Ostatnia aktualizacja:** 2026-12-25

## W skrócie

Wersja 0.7.0 działa: jedna plansza, platformy ustawiane myszką i dwa płynnie animowane patyczaki, które skaczą i walczą.

## Uruchamianie

- Gra: dwuklik w `graj.bat` albo `.\.venv\Scripts\python.exe gra.py`.
- Testy: `.\.venv\Scripts\python.exe -m unittest` (37 testów gry i animacji, wszystkie przeszły 2026-12-25).

## Sterowanie

- Gracz 1: A i D ruch, W skok, S kucanie, C cios. Gracz 2: strzałki (góra skok, dół kucanie), przecinek cios.
- Kontrolery: lewa gałka lub krzyżak (w dół kucanie), przycisk 0 skok (zwykle A), 2 cios (X). Pierwszy podłączony steruje graczem 1, drugi graczem 2.
- Kucanie: tylko na ziemi, wolny chód, pod niskim sufitem nie da się wstać. Cios stojącego nie trafia kucającego, cios z kucków trafia.
- Walka: 10 ciosów wygrywa rundę, przez przeszkodę nie da się uderzyć, nowa runda po 3 s. Upadek nie odbiera życia.
- Krawędzie planszy są połączone: wyjście z boku, z dołu lub z góry przenosi na przeciwną stronę.
- Wybicie: skok w powietrzu tuż przy boku przeszkody wyrzuca w górę i od niej. Można tak wielokrotnie, także od tej samej ściany.
- Tab: ustawianie platform (wyjście z ustawiania zaczyna nową rundę). F2: zwolnione tempo do oglądania ruchów. F11: pełny ekran. Esc: wyjście.
- Ustawianie: środek przesuwa, krawędź lub róg zmienia rozmiar, przeciągnięcie w pustym miejscu rysuje nową platformę, prawy przycisk usuwa.

## Budowa kodu

- `swiat.py`: zasady bez rysowania (ruch, zderzenia, walka, edytor, zapis mapy). Stałe na górze pliku regulują skok i prędkość.
- `gra.py`: okno, sterowanie, rysowanie planszy i zatrzymanie przy trafieniu (stałe `STOP_...`).
- `animacje.py`: szkielet, pozy, ciosy, bezwładne ciało i efekty. Tylko obserwuje patyczaki, nie zmienia zasad. Pozy i ciosy to tabele liczb na górze pliku (`CIOSY`, `GARDA`, `BIEG_STOPA`).
- Kolejny cios w ciągu 0,8 s to następny z serii; różnią się tylko wyglądem.
- Plansza nie może się trząść, bo musi pasować do prawdziwych przedmiotów.
- `test_gry.py`, `test_animacji.py`: testy. Test losowej walki pilnuje, żeby kończyny nie przeskakiwały.
- Folder `animacje/`: robocza kopia, z której powstały animacje; tylko na dysku, nie dodawać do gita.
- `mapa.json`: mapa ustawiona na danym komputerze, poza gitem. Usunięcie pliku przywraca mapę domyślną.
- Platformy to na razie tylko prostokąty. Ruch liczy własny prosty kod, `pymunk` nie jest jeszcze używany.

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
- Rozważyć inne kształty niż prostokąt, np. koło.
- Dodać link do inspiracji w `CLAUDE.md`.
