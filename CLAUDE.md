# Gra z patyczaków na projektorze

Ten plik zawiera najważniejsze informacje o grze. Każdy agent czyta go i stosuje zawsze.

## Pomysł

- Mapa gry jest wyświetlana za pomocą projektora.
- Gracze sterują patyczakami za pomocą kontrolerów i walczą ze sobą.
- **Haczyk:** gracze na ekranie aplikacji mogą dostosować wielkość platform i przeszkód za pomocą prostych kształtów, aby odzwierciedlały rzeczywiste obiekty, na przykład książki, półki, ekran czy kubek. Dzięki temu gracze mają wrażenie, że ich patyczaki skaczą po prawdziwych przedmiotach.

## Zasady planszy

- Krawędzie są połączone: kto przekroczy granicę mapy, pojawia się po przeciwnej stronie.

## Inspiracja

Link do dodania (autor pomysłu podeśle go później).

## Obecny etap

Grywalna wersja 0.13.0: menu, mecze, zapisywane mapy, platformy o różnych kształtach ustawiane myszką i od 2 do 4 animowanych patyczaków, które walczą pięściami i bronią, z dźwiękami i muzyką. Szczegóły w `stan.md`.

## Pliki projektu i zasady dla agentów

- `CLAUDE.md`: najważniejsze, trwałe informacje o grze. Aktualizuj, gdy zmieniają się założenia.
- `stan.md`: aktualny stan gry. Przeczytaj go przed rozpoczęciem pracy i zaktualizuj po jej zakończeniu, tak aby nowy agent mógł zacząć bez znajomości wcześniejszych rozmów.
- `styl_grafiki.md`: styl rysowania i animacji broni wybrany przez autora (kreskówkowy, z grubym konturem). Przeczytaj przed każdą pracą nad wyglądem lub animacją broni.
- `wersja.md`: chronologia aktualizacji kodu gry. Dodaj wpis po każdej zmianie kodu.

## Komunikacja

Rozmawiamy po polsku.
