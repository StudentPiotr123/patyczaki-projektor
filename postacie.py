"""Postacie graczy i zasady ich wybierania przed walką, bez rysowania.

Wszyscy wybierają jednocześnie. Zatwierdzony kolor jest zajęty: inni go przeskakują.
Gdy wszyscy są gotowi, po krótkim odliczaniu zaczyna się walka.
"""

from dataclasses import dataclass, replace

CZAS_ODLICZANIA = 2.0
# Tyle nie przyjmujemy zatwierdzenia od gracza, któremu ktoś właśnie zabrał kolor,
# żeby przy wciśnięciu obu naraz nie zatwierdził koloru, którego nie widział.
BLOKADA_PO_ZABRANIU = 0.3


@dataclass
class Postac:
    """Wygląd patyczaka jednego gracza. Tu dojdzie np. czapka."""
    kolor: str


class Wybor:
    def __init__(self, propozycje, kolory):
        """propozycje: po jednej Postac na gracza; kolory: nazwy do wyboru, po kolei."""
        self.kolory = list(kolory)
        self.postacie = [replace(p) for p in propozycje]
        self.gotowi = [False] * len(self.postacie)
        self.blokady = [0.0] * len(self.postacie)
        self.odliczanie = None  # sekundy do walki albo None

    def zajety(self, kolor, gracz):
        """Czy kolor zatwierdził ktoś inny."""
        return any(
            gotowy and i != gracz and postac.kolor == kolor
            for i, (gotowy, postac) in enumerate(zip(self.gotowi, self.postacie))
        )

    def zmien(self, gracz, kierunek):
        """Następny wolny kolor w lewo (-1) lub w prawo (1)."""
        if self.gotowi[gracz]:
            return False
        numer = self.kolory.index(self.postacie[gracz].kolor)
        for _ in self.kolory:
            numer = (numer + kierunek) % len(self.kolory)
            if not self.zajety(self.kolory[numer], gracz):
                self.postacie[gracz].kolor = self.kolory[numer]
                break
        return True

    def zatwierdz(self, gracz):
        kolor = self.postacie[gracz].kolor
        if self.gotowi[gracz] or self.blokady[gracz] > 0 or self.zajety(kolor, gracz):
            return False
        self.gotowi[gracz] = True
        for inny, postac in enumerate(self.postacie):
            if not self.gotowi[inny] and postac.kolor == kolor:
                postac.kolor = self._najblizszy_wolny(inny)
                self.blokady[inny] = BLOKADA_PO_ZABRANIU
        return True

    def _najblizszy_wolny(self, gracz):
        numer = self.kolory.index(self.postacie[gracz].kolor)
        for odstep in range(1, len(self.kolory)):
            for kierunek in (1, -1):
                kolor = self.kolory[(numer + kierunek * odstep) % len(self.kolory)]
                if not self.zajety(kolor, gracz):
                    return kolor
        return self.postacie[gracz].kolor

    def cofnij(self, gracz):
        """Zwalnia kolor; False, gdy gracz nie miał czego cofać."""
        if not self.gotowi[gracz]:
            return False
        self.gotowi[gracz] = False
        self.odliczanie = None
        return True

    def krok(self, czas, moze_ruszyc=True):
        """Odlicza; True, gdy pora zaczynać walkę."""
        self.blokady = [max(0.0, b - czas) for b in self.blokady]
        if not (moze_ruszyc and all(self.gotowi)):
            self.odliczanie = None
            return False
        if self.odliczanie is None:
            self.odliczanie = CZAS_ODLICZANIA
        self.odliczanie -= czas
        return self.odliczanie <= 0
