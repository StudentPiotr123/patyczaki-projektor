# Aktualny stan gry

Każdy agent czyta ten plik przed pracą i aktualizuje go po pracy. Opisuje stan na teraz: nieaktualne informacje popraw lub usuń. Historia zmian kodu jest w `wersja.md`, a założenia gry w `CLAUDE.md`.

**Ostatnia aktualizacja:** 2026-12-28

## W skrócie

Wersja 0.15.0 działa: menu, mecze do kilku wygranych rund, zapisywane mapy, platformy (prostokąty, skosy, elipsy) ustawiane myszką i od dwóch do czterech płynnie animowanych patyczaków, które skaczą i walczą pięściami oraz bronią spadającą na planszę, z dźwiękami i muzyką.

## Uruchamianie

- Gra: dwuklik w `graj.bat` albo `.\.venv\Scripts\python.exe gra.py`.
- Testy: `.\.venv\Scripts\python.exe -m unittest` (227 testów, wszystkie przeszły 2026-12-28). Szybciej: każdy moduł `test_...` osobno i równolegle.
- Samo menu do obejrzenia: `.\.venv\Scripts\python.exe menu.py`.

## Sterowanie

- Gracz 1: A i D ruch, W skok, S kucanie, C cios. Gracz 2: strzałki (góra skok, dół kucanie), przecinek cios.
- Kontrolery: lewa gałka lub krzyżak (w dół kucanie), przycisk 0 skok (zwykle A), 2 cios (X), 7 powrót do menu (Start). Pady PlayStation i Switch zgłaszają krzyżak jako przyciski 11-14, a Start jako 6; gra rozpoznaje je po braku krzyżaka i co najmniej 15 przyciskach. Inne pady mogą mieć inne numery przycisków. Przy 2 graczach pierwszy podłączony steruje graczem 1, drugi graczem 2.
- Gracze 3 i 4 grają tylko na kontrolerach. Przy 3-4 graczach kontrolery trafiają kolejno do gracza 3, 4 (jeśli gra), 1 i 2, więc 3 osoby wystarczy obsłużyć jednym padem i klawiaturą. Bez kontrolera dla gracza 3 lub 4 menu to pisze i mecz nie rusza; po odłączeniu w walce następna runda czeka na kontroler. W trakcie meczu odłączony kontroler zostawia wolne miejsce (`None` w `gra.pady`), więc pozostali zachowują swoje postacie, a podłączony ponownie wraca do tego samego gracza. Jeśli dla gracza 3 lub 4 brakuje kontrolera, a ma go ktoś grający też na klawiaturze, następna runda przesuwa przydział.
- Kucanie: tylko na ziemi, wolny chód, pod niskim sufitem nie da się wstać. Cios stojącego nie trafia kucającego, cios z kucków trafia.
- Menu: strzałki lub WSAD, Enter lub spacja, Esc wstecz; myszka; kontroler: krzyżak lub gałka, 0 wybiera, 1 cofa.
- Mecz: wygrywa, kto pierwszy zdobędzie ustaloną liczbę rund (domyślnie 3, w ustawieniach 1 do 9). Remis nie daje punktu.
- Liczba graczy (2-4, domyślnie 2): wiersz w menu głównym. Każdy walczy z każdym, rundę wygrywa ostatni żywy, remis, gdy ostatni padną razem. Zasada jest w jednym miejscu: `wynik_rundy` w `swiat.py` (propozycja menedżera projektu, można zmienić).
- Walka: każdy ma 12 punktów życia (`MAKS_ZYCIE` w `swiat.py`), cios pięścią zabiera 1; przez przeszkodę nie da się uderzyć, nowa runda po 3 s. Upadek nie odbiera życia.
- Bronie: co 8-12 s z góry spada pistolet, włócznia, miecz lub (o połowę rzadziej) bazooka (na planszy leżą najwyżej dwie). Podnosi się przez wejście, używa przyciskiem ciosu; uzbrojony nie podnosi kolejnej. Pocisk z pistoletu zabiera 1 punkt życia, włócznia i miecz po 2. Pistolet ma 6 strzałów, włócznia pęka po 3 trafieniach, miecz po 4; potem wracają pięści. Kucnięcie chroni przed atakiem stojącego. Nowa runda usuwa wszystkie bronie.
- Bazooka: 1 strzał, wolna rakieta i wolny atak. Rakieta wybucha na platformie, graczu i na końcu zasięgu; wybuch (promień 100 px) zabiera 5 punktów życia blisko środka (do 35 px), 3 dalej (do 70 px) i 2 na brzegu, rani też strzelca, działa przez krawędzie planszy, a platforma przed nim osłania. Kucnięcie nie chroni przed wybuchem, ale rakieta przelatuje nad kucającym.
- Krawędzie planszy są połączone: wyjście z boku, z dołu lub z góry przenosi na przeciwną stronę.
- Wybicie: skok w powietrzu tuż przy boku przeszkody wyrzuca w górę i od niej. Można tak wielokrotnie, także od tej samej ściany.
- Tab: ustawianie platform (powrót przez Tab zaczyna nową rundę i zachowuje wynik meczu). M: wyciszenie i przywrócenie dźwięku. F2: zwolnione tempo do oglądania ruchów. F11: pełny ekran. Esc: powrót do menu, rozpoczęty mecz przepada.
- Ustawianie: środek przesuwa, krawędź lub róg zmienia rozmiar, przeciągnięcie w pustym miejscu rysuje nową platformę, prawy przycisk usuwa. Kółko myszy obraca figurę pod kursorem co 15 stopni, K lub środkowy przycisk zmienia prostokąt w elipsę (w pustym miejscu: kształt nowych).

## Budowa kodu

- `swiat.py`: zasady bez rysowania (ruch, zderzenia, walka, edytor, zapis mapy). Stałe na górze pliku regulują skok i prędkość.
- Zderzenia w każdym kroku używają `przeszkody_w_grze` w `swiat.py`: platformy z kopiami za krawędziami, bez dalekich kopii i zapamiętane. `zawiniete` daje wszystkie kopie.
- Zapis mapy idzie najpierw do pliku obok, więc przerwany nie niszczy poprzedniej. Gdy się nie uda, gra działa dalej i pisze o tym na ekranie.
- `ksztalty.py`: elipsy i obrócone prostokąty. Zwykły prostokąt to `pygame.Rect`; inna figura to `Platforma` (Rect z `ksztalt` i `kat`), której rect NIE jest obwiednią, więc do zderzeń i rysowania służą funkcje z tego modułu.
- `menu.py`: menu, `Mecz`, `Ustawienia`, `Mapy` i patyczaki w tle. Opis interfejsu jest na górze pliku. Liczba graczy to `menu.liczba_graczy`; gra tworzy tylu patyczaków (`stworz_graczy`), przydział padów to `kolejnosc_padow` w `gra.py`, a start `rozstaw` w `swiat.py`.
- Kolory i nazwy graczy są w `menu.py` (`KOLORY`), a wybór w `ustawienia.json`. Nazwane mapy są w folderze `mapy/`. Oba poza gitem, obok `mapa.json`.
- W testach `Gra(plik, od_razu=True)` pomija menu; ustawienia i mapy powstają obok podanego pliku, więc testy nie ruszają danych gracza.
- `gra.py`: okno, sterowanie, rysowanie planszy i zatrzymanie przy trafieniu (stałe `STOP_...`).
- `bronie.py`: zasady broni bez rysowania; opis interfejsu i wszystkie liczby są na górze pliku. `gra.py` woła `krok()` po ruchu graczy, a przed `rozstrzygnij_ciosy`, i bierze dźwięki oraz trafienia ze zwróconych zdarzeń.
- Miejsca lądowania broni liczą się w `Bronie.nowa_runda(gracze, platformy)`, przed walką, i są pamiętane dla tej samej mapy i startów (do 0,1 s liczenia).
- Broń ląduje tylko tam, gdzie gracze mogą dojść (`osiagalne` w `bronie.py`, przybliżenie ruchu z `swiat.py`). Po zmianie wysokości skoku popraw też `WYSOKOSC_SKOKU` w `bronie.py`.
- `rysunki_broni.py`: same kształty broni, pocisków, wybuchu i spadochronu w stylu z `styl_grafiki.md` (listy części w pikselach gry) oraz ich rysowanie z konturem. Tu zmienia się wygląd.
- `bronie_grafika.py`: gotowe obrazki zrobione raz z tych kształtów (`przygotuj()` przy starcie gry, ok. 1 s), broń na planszy, pociski, kłęby dymu, klatki wybuchu i licznik użyć. Rysowanie z konturem jest drogie: nowy obrazek dodaj do `przygotuj()`, żeby nie powstawał w walce. Broń w ręce rysują `Animator` i `Malarz` na podstawie `anim.bron`; trzymanie i ruchy są w `animacje.py` (`TRZYMANIE`, `ruch_broni`). Zasięg na obrazie liczy się ze stałych w `bronie.py`. Zamek pistoletu, pustą rurę i rozciągnięcie wybiera `Malarz._wyglad`. Bazooka leży na ramieniu; wybuch to klasa `Wybuch` w `animacje.py`, a animator rozpoznaje trafienie wybuchem po `efekty.niedawny_wybuch` i odrzucie powyżej 400 (`ODRZUT_WYBUCHU` musi zostać większy).
- Spadająca broń wisi na spadochronie i jest ciemna, gotowa do podniesienia jest jasna z zielonym znacznikiem. Kreski nad głową to pozostałe użycia. Broń, która wypadła z ręki, to tylko efekt; nie da się jej podnieść.
- `animacje.py`: szkielet, pozy, ciosy, bezwładne ciało i efekty. Tylko obserwuje patyczaki, nie zmienia zasad. Pozy i ciosy to tabele liczb na górze pliku (`CIOSY`, `GARDA`, `BIEG_STOPA`).
- `dzwieki.py`: dźwięki i muzyka, wszystko generowane kodem (bez licencji z zewnątrz). Gotowe pliki są w folderze `dzwieki/`; po zmianie brzmienia uruchom `dzwieki.py --generuj`. Samo `dzwieki.py` odtwarza wszystko po kolei. Bez karty dźwiękowej gra działa po cichu.
- Skok, odbicie i lądowanie do dźwięku rozpoznaje `dzwiek_ruchu` w `gra.py` z `vy`, `odrzut` i `na_ziemi` przed krokiem i po nim. Przy przebudowie `swiat.py` te pola muszą zachować znaczenie.
- Muzyka gra w menu i w walce, w ustawianiu platform jest cisza.
- Kolejny cios w ciągu 0,8 s to następny z serii; różnią się tylko wyglądem.
- Plansza nie może się trząść, bo musi pasować do prawdziwych przedmiotów.
- `test_gry.py`, `test_animacji.py`, `test_dzwiekow.py`, `test_menu.py`, `test_bronie.py`, `test_bronie_grafika.py`, `test_graczy.py`, `test_poprawek.py`, `test_bazooki.py`: testy. Test losowej walki pilnuje, żeby kończyny nie przeskakiwały.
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

- Sprawdzić grę z projektorem (jeszcze nie sprawdzone). Autor potwierdził 2026-12-28, że prawdziwy kontroler działa; szczegółów (Start, gra w 3 osoby, odłączenie w walce) nie podał.
- Do decyzji autora: na zupełnie pustej mapie runda może się nie skończyć, bo po pierwszym trafieniu gracze spadają równie szybko na różnych wysokościach i nie mogą się już dosięgnąć. Pomaga Tab albo Esc.
- Zagrać w dwie osoby i dopasować siłę, zasięg i tempo ciosów (stałe na górze `swiat.py`).
- Ocenić na żywo tempo i wygląd animacji (dotąd sprawdzane na pojedynczych klatkach).
- Ocenić ze słuchu brzmienie i głośność dźwięków, także na głośnikach projektora (w grze: Ustawienia, domyślne w `menu.py`).
- Sprawdzić na żywo ustawianie i chodzenie po skosach i elipsach (dotąd testy i scenariusz z wysyłanymi zdarzeniami).
- Sprawdzić z prawdziwym kontrolerem menu i powrót do niego przyciskiem 7 (nie każdy pad ma tam Start).
- Ocenić w prawdziwej walce wyważenie broni (liczby na górze `bronie.py`), jej wygląd i dźwięki.
- Zagrać w 3-4 osoby na żywo (dotąd testy i automatyczna walka w oknie: ok. 95 klatek/s przy 4 graczach i wielu wybuchach, tyle samo co 0.13.0 w tej samej próbie).
- Dodać link do inspiracji w `CLAUDE.md`.
