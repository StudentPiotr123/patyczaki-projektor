# Chronologia aktualizacji kodu gry

Po każdej zmianie kodu dodaj wpis na górze listy, pod linią. Starszych wpisów nie usuwaj.

Wzór wpisu:

    ## 0.1.0 (RRRR-MM-DD)
    - Co dodano, zmieniono lub naprawiono

---

## 0.16.0 (2026-12-28)
- Kontrolery idą teraz kolejno do graczy 1-4, a klawiatura (WSAD i strzałki) tylko zastępuje brakujące.
- Przed meczem pojawia się ekran „Wybór postaci”: każdy jednocześnie wybiera kolor swojego patyczaka, zatwierdzony kolor jest zajęty, a walka rusza po krótkim odliczaniu.
- Zostały cztery kolory; wiersze kolorów zniknęły z Ustawień.
- Test czasu liczenia miejsc dla broni bierze najkrótszy z 3 pomiarów (limit bez zmian).
- W meczu nikt nie zmienia postaci; po odłączeniu kontrolera gracza może przejąć wolny zestaw klawiszy.
- Podpowiedzi w walce pokazują tylko to sterowanie, którego gracze używają.

## 0.15.0 (2026-12-28)
- Patyczaki mają 12 punktów życia, a cios pięścią zabiera 1 (dotąd rundę wygrywało 10 ciosów).
- Pocisk z pistoletu zabiera 1 punkt, miecz i włócznia po 2, wybuch bazooki od 5 w środku do 2 na brzegu.
- Mniej użyć: bazooka 1, włócznia 3, miecz 4. Pistolet nadal 6.

## 0.14.0 (2026-12-28)
- Nowy, kreskówkowy wygląd wszystkich broni w ręce, na planszy i na spadochronie: gruby kontur, jasna obwódka, większe kształty. Tak samo narysowane są pocisk, rakieta, błysk, odłamki i smuga miecza.
- Głowa patyczaka jest zawsze przed bronią, więc widać twarz.
- Pistolet: cofa się zamek, wypada łuska, jest mocny odrzut i obłoczek dymu. Miecz: większy zamach i rysowany sierp. Włócznia: cofnięcie, sprężyste pchnięcie i powrót. Bazooka: ciężki odrzut, ogień i dym z tyłu rury, a po strzale widać, że rura jest pusta.
- Wybuch ma rysowane fazy: błysk, kula ognia, kłęby dymu. Fala nadal pokazuje prawdziwy promień rażenia.
- Podniesiona broń wyskakuje w dłoni jak na sprężynie, a upuszczona kurczy się zamiast gasnąć.
- Obrazki broni powstają raz przy starcie gry (ok. 1 s), żeby nic nie przycinało się w walce. Patyczaki rysują się szybciej.
- Zasady, zasięgi i obrażenia bez zmian.

## 0.13.0 (2026-12-25)
- Dodano bazookę: wolną rakietę z wybuchem, który rani obszarowo (także strzelca), odrzuca i ma własną animację oraz dźwięki wystrzału i wybuchu.
- Miecz pęka teraz po 5 trafieniach zamiast 10, a włócznia po 4 zamiast 8.

## 0.12.1 (2026-12-25)
- Kontrolery PlayStation i Switch: działa krzyżak, a do menu wraca Start zamiast wciśnięcia lewej gałki.
- Odłączenie kontrolera w meczu nie zamienia już postaci pozostałych graczy, a napis wskazuje właściwego gracza. Kontroler odłączony zaraz po podłączeniu nie zamyka gry.
- Usunięto przycięcie na początku rundy: miejsca lądowania broni są liczone przed walką. Krok gry przy 4 graczach jest ok. 3 razy szybszy.
- Dwóch graczy na mapie z jednym miejscem startu nie zaczyna już w tym samym punkcie.
- Uszkodzona mapa (niepoprawny kąt) lub ustawienia nie zamykają gry; pliki zapisane w Notatniku wczytują się poprawnie.
- Nieudany zapis mapy nie zamyka gry i nie niszczy poprzedniej mapy.
- Edytor nie zostawia niewidocznych platform, gdy nie dotrze do niego puszczenie myszy.
- Dodano testy tych poprawek (`test_poprawek.py`).

## 0.12.0 (2026-12-25)
- Dodano grę dla 2-4 osób: liczbę graczy wybiera się w menu i jest zapamiętywana.
- Każdy walczy z każdym; rundę wygrywa ostatni żywy. Pokonanego nie da się już trafić i nie steruje.
- Kontrolery przy 3-4 graczach trafiają najpierw do graczy 3 i 4; bez kontrolera dla nich mecz nie rusza, a po odłączeniu następna runda czeka.
- Przy 3-4 graczach punkty startu są rozłożone po planszy, a paski życia są w dwóch rzędach.
- Dodano testy gry wieloosobowej.

## 0.11.0 (2026-12-25)
- Dodano bronie spadające na planszę: pistolet, włócznię i miecz. Podnosi się je przez wejście, a używa przyciskiem ciosu.
- Trafienie bronią zabiera tyle co 2 ciosy; zużyta broń znika i wracają pięści.
- Dodano wygląd broni: spadochron przy spadaniu, zielony znacznik broni do podniesienia, kreski pozostałych użyć nad głową, pociski ze śladem oraz pękanie i wypadanie z ręki.
- Dodano ruchy z bronią (miecz tnie na przemian z góry i z dołu) oraz dźwięki miecza, podniesienia i pęknięcia broni.
- Naprawiono przeskok nóg między krokiem w kucki a postojem.
- Przycisk 7 (Start) na kontrolerze wraca z walki do menu.

## 0.10.0 (2026-12-25)
- Gra zaczyna się w menu: Graj, Ustaw platformy, Mapy, Ustawienia, Wyjście. Działa na klawiaturę, myszkę i kontroler.
- Dodano mecze do ustalonej liczby wygranych rund (domyślnie 3), wynik na górze ekranu, ekran końca i rewanż.
- Dodano zapis, wczytywanie z podglądem i usuwanie nazwanych map; niezapisana obecna mapa trafia przed wczytaniem innej do kopii.
- Dodano wybór kolorów graczy oraz zapamiętywane głośności i wyciszenie; klawisz M zmienia to samo ustawienie.
- Esc wraca do menu zamiast zamykać grę. Czerwony gracz ma nieco inny odcień.
- Naprawiono przeskok animacji, gdy patyczak kończył salto przy ścianie.

## 0.9.0 (2026-12-25)
- Dodano nowe kształty platform: elipsy i koła oraz obracane prostokąty (skosy), także działające przez krawędzie planszy.
- Po skosach i kołach można chodzić, skakać i wybijać się od ich stromych boków; zasłaniają ciosy, a stopy w animacji sięgają podłoża.
- W edytorze kółko myszy obraca figurę co 15 stopni, a K lub środkowy przycisk zmienia prostokąt w elipsę.
- Stare mapy z samymi prostokątami wczytują się bez zmian.

## 0.8.0 (2026-12-25)
- Dodano dźwięki: cios, trafienie, mocne trafienie, skok, odbicie od ściany, lądowanie, początek rundy i wygrana.
- Dodano muzykę podczas walki; w ustawianiu platform jest cisza.
- Dodano klawisz M, który wycisza i przywraca dźwięk.
- Dodano testy dźwięków, także bez karty dźwiękowej.

## 0.7.0 (2026-12-25)
- Dodano animacje ruchu: bieg bez ślizgania stóp, hamowanie, zwrot, salta, lądowanie, przewrót i kucanie.
- Dodano serie różnych ciosów stojąc, w biegu, w powietrzu i w kuckach; obrażenia bez zmian.
- Dodano iskry, pył, smugi, krótkie zatrzymanie przy trafieniu oraz bezwładny upadek pokonanego.
- Obraz jest wygładzany między krokami fizyki, do 144 klatek na sekundę.
- Dodano klawisz F2, który zwalnia grę, i znikający ślad straconego życia na pasku.

## 0.6.0 (2026-12-25)
- Usunięto blok.

## 0.5.0 (2026-12-25)
- Dodano kucanie: cios stojącego przeciwnika przechodzi nad głową, cios z kucków trafia także kucającego.
- Dodano blok, który chroni przed obrażeniami i odrzutem.
- Zmieniono klawisze ciosu: gracz 1 C (dotąd S), gracz 2 przecinek (dotąd strzałka w dół).

## 0.4.0 (2026-12-25)
- Dodano wybicie od boków przeszkód: skok w powietrzu przy ściance wyrzuca patyczaka w górę i od niej.

## 0.3.0 (2026-12-25)
- Plansza jest zawinięta: wyjście za krawędź (boczną, dolną lub górną) przenosi patyczaka na przeciwną stronę bez utraty pędu.
- Zderzenia i ciosy działają także przez krawędź.

## 0.2.0 (2026-12-25)
- Dodano walkę: ciosy (S, strzałka w dół, przycisk 2 na kontrolerze), życie i odrzut trafionego.
- Przez przeszkodę nie da się uderzyć.
- Dodano wygraną i remis oraz nową rundę po 3 sekundach.
- Dodano testy walki.

## 0.1.0 (2026-12-25)
- Dodano planszę z sześcioma platformami.
- Dodano dwa patyczaki: chodzenie, skok, zderzenia z platformami i powrót po upadku.
- Dodano sterowanie klawiaturą i kontrolerami.
- Dodano tryb ustawiania platform myszką z automatycznym zapisem mapy.
- Dodano testy i plik `graj.bat` do uruchamiania gry.
