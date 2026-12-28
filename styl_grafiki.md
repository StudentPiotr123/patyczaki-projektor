# Styl graficzny broni

Wytyczne autora gry (2026-12-28). Obowiązują przy każdej broni, obecnej i nowej, oraz przy jej animacjach. Przeczytaj je przed zmianą `bronie_grafika.py` lub animacji broni w `animacje.py`.

**Decyzja autora:** wszystkie bronie mają mieć grafikę i animacje w stylu kreskówkowym, rysowanym, jak na obrazku wzorcowym.

**Wzór:** `wzory/styl_broni.png` (tylko na komputerze autora, poza gitem). Pokazuje pistolet, rewolwer, dwa pistolety maszynowe, obrzyna, karabin, karabin z lunetą, minigun i wyrzutnię rakiet. To obrazek ze stocku ze znakiem wodnym: bierzemy z niego styl, ale nie wklejamy go do gry, nie odrysowujemy i nie wysyłamy na GitHuba.

## Decyzje autora (2026-12-28)

- Broń w ręce ma być o ok. jedną trzecią większa niż w 0.13.0. Zasięg trafienia bez zmian.
- Patyczaki zostają takie jak są, bez grubego konturu.
- Najpierw obrazek ze wszystkimi broniami do akceptacji autora, dopiero potem animacje i zmiana w grze.
- Autor zaakceptował wersję 2 obrazka (`wzory/propozycja_broni_2.png`, przekazał menedżer): mniejsza włócznia, dłuższy i smuklejszy pistolet, twarz niezasłonięta bronią. Ten wygląd jest w grze od 0.14.0, w `rysunki_broni.py`.

## Cechy stylu ze wzoru

- Gruby, ciemny kontur wokół całej broni i cieńsze linie wewnątrz, lekko nierówne, jak rysowane ręką.
- Masywne, przesadzone proporcje: gruba lufa, duży uchwyt i spust, wyraźna muszka. Zaokrąglone, miękkie rogi.
- Płaskie kolory: baza, ciemniejszy cień od spodu i jasny odblask na górnej krawędzi. Bez gradientów i realistycznych tekstur.
- Kilka czytelnych szczegółów: szczeliny, śruby, magazynek, kreski na uchwycie.
- Każdą broń da się poznać po samej sylwetce.

## Dopasowanie do naszej gry (ustalenia menedżera)

- Tło z projektora jest czarne, a ciemne kolory na ścianie znikają. Samo przeniesienie czarnego konturu i ciemnoszarych broni ze wzoru byłoby niewidoczne. Potrzebne są jaśniejsze wypełnienia i cienka jasna obwódka na zewnątrz ciemnego konturu albo inne rozwiązanie o tym samym efekcie.
- Broń w grze jest mała, więc szczegółów ma być tyle, ile widać z kilku metrów. Sprawdzaj w prawdziwej wielkości, nie tylko w powiększeniu.
- Rodzaje broni mają się różnić także akcentem kolorystycznym. Nie używaj koloru, który myli się z kolorem gracza lub zielonym znacznikiem podnoszenia.
- Miecza i włóczni nie ma na wzorze: narysuj je w tym samym stylu.
- W tym samym stylu mają być też rakieta, pociski, błysk wystrzału, wybuch, odłamki i spadochron.

## Animacje

- Kreskówkowe i sprężyste: wyraźny zamach, mocny odrzut, lekkie rozciągnięcie i zgniecenie, szybki powrót.
- Ruchome części, gdy pasują: zamek pistoletu cofa się przy strzale, wypada łuska.
- Rysowany błysk i obłoczki dymu z konturem zamiast rozmytych efektów.

## Czego nie zmieniać

- Zasad, zasięgów i obrażeń z `bronie.py`; koniec broni na obrazie nadal zgadza się z zasięgiem trafienia.
- Plansza się nie trzęsie, a cały ekran nie błyska na biało.
- Wszystko rysuje kod, bez grafik z internetu. Gra ma zachować płynność przy 4 graczach.
