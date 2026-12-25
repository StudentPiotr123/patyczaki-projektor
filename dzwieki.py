"""Dźwięki i muzyka gry, w całości wygenerowane tym kodem.

Użycie w grze (po pygame.init()):
    dzwieki = Dzwieki()
    dzwieki.graj("trafienie")
    dzwieki.start_muzyki()

Uruchomienie samego pliku odtwarza wszystko po kolei.
Po zmianie brzmienia: dzwieki.py --generuj (zapisuje pliki w folderze dzwieki/).
"""

import io
import math
import random
import sys
import wave
from array import array
from pathlib import Path

import pygame

FOLDER = Path(__file__).with_name("dzwieki")
PROBKI = 22050  # próbek na sekundę
GLOSNOSC_DZWIEKOW = 0.7
GLOSNOSC_MUZYKI = 0.35


# --- Klocki do budowania dźwięków: każdy zwraca listę liczb od -1 do 1 ---

def ton(czas, od, do=None, zanik=5.0, alikwoty=(1.0,)):
    """Ton płynnie zmieniający wysokość; alikwoty to głośność kolejnych składowych."""
    do = od if do is None else do
    ile = int(czas * PROBKI)
    faza, wynik = 0.0, []
    for i in range(ile):
        t = i / ile
        faza += 2 * math.pi * od * (do / od) ** t / PROBKI
        fala = sum(a * math.sin(faza * (n + 1)) for n, a in enumerate(alikwoty))
        wynik.append(fala * math.exp(-zanik * t))
    return wynik


def szum(czas, od, do=None, zanik=5.0, ziarno=1, narastanie=0.0):
    """Szum przepuszczony przez filtr; od i do to jego jasność w hercach."""
    do = od if do is None else do
    los = random.Random(ziarno)
    ile = int(czas * PROBKI)
    stan, wynik = 0.0, []
    for i in range(ile):
        t = i / ile
        jasnosc = od * (do / od) ** t
        stan += (1 - math.exp(-2 * math.pi * jasnosc / PROBKI)) * (los.uniform(-1, 1) - stan)
        glosnosc = t / narastanie if t < narastanie else math.exp(-zanik * (t - narastanie))
        wynik.append(stan * glosnosc)
    return wynik


def zloz(*warstwy, szczyt, dlugosc=None):
    """Miesza warstwy (początek w s, głośność, próbki) i ustawia najgłośniejszy punkt.

    Podana dlugosc (w próbkach) oznacza pętlę: wybrzmienia zawijają się na początek.
    """
    warstwy = [(int(start * PROBKI), g, p) for start, g, p in warstwy]
    petla = dlugosc is not None
    if not petla:
        dlugosc = max(start + len(p) for start, _, p in warstwy)
    suma = [0.0] * dlugosc
    for start, glosnosc, probki in warstwy:
        naj = max(map(abs, probki))
        brzeg = min(len(probki) // 4, 60)  # łagodne brzegi, żeby nie trzaskało
        for i, x in enumerate(probki):
            miekko = min(1.0, i / brzeg, (len(probki) - 1 - i) / brzeg)
            suma[(start + i) % dlugosc] += x / naj * glosnosc * miekko
    skala = szczyt * 32767 / max(map(abs, suma))
    return array("h", (round(x * skala) for x in suma))


# --- Przepisy na dźwięki. Szczyty są niskie, żeby kilka naraz nie przesterowało ---

def _cios():
    return zloz((0, 1, szum(0.16, 900, 3500, 5, 1, 0.35)), szczyt=0.3)


def _trafienie():
    return zloz(
        (0, 1, ton(0.16, 210, 70, 5)),
        (0, 0.6, szum(0.07, 3000, 800, 5, 2)),
        szczyt=0.45,
    )


def _mocne_trafienie():
    return zloz(
        (0, 1, ton(0.38, 170, 38, 4, (1, 0.35))),
        (0, 0.8, szum(0.16, 4500, 400, 5, 3)),
        (0.02, 0.35, szum(0.35, 500, 150, 4, 4)),
        szczyt=0.6,
    )


def _skok():
    return zloz((0, 1, ton(0.15, 260, 560, 3, (1, 0.2))), szczyt=0.25)


def _odbicie():
    return zloz(
        (0, 0.7, szum(0.05, 2500, 700, 5, 5)),
        (0.01, 1, ton(0.17, 380, 820, 3.5, (1, 0.3))),
        szczyt=0.32,
    )


def _ladowanie():
    return zloz(
        (0, 1, ton(0.11, 130, 60, 5)),
        (0, 0.5, szum(0.09, 900, 300, 5, 6)),
        szczyt=0.28,
    )


def _runda():
    gong = (1, 0.5, 0.25)
    return zloz(
        (0, 0.7, ton(0.22, 440, zanik=4, alikwoty=gong)),
        (0.25, 0.7, ton(0.22, 440, zanik=4, alikwoty=gong)),
        (0.5, 1, ton(0.7, 880, zanik=4, alikwoty=gong)),
        szczyt=0.42,
    )


def _wygrana():
    barwa = (1, 0.4, 0.2, 0.1)
    nuty = [(0, 523.25, 0.25), (0.14, 659.25, 0.25), (0.28, 783.99, 0.25),
            (0.44, 1046.5, 1.1), (0.44, 783.99, 1.1), (0.44, 659.25, 1.1)]
    return zloz(
        *[(start, 1, ton(czas, f, zanik=3.5, alikwoty=barwa)) for start, f, czas in nuty],
        szczyt=0.48,
    )


def _klik():
    return zloz((0, 1, ton(0.05, 1100, 800, 5, (1, 0.3))), szczyt=0.25)


def _strzal():
    return zloz(
        (0, 1, szum(0.05, 9000, 4000, 4, 7)),
        (0, 0.8, szum(0.4, 3000, 200, 7, 8)),
        (0, 0.7, ton(0.2, 190, 45, 5)),
        szczyt=0.55,
    )


def _wlocznia():
    return zloz(
        (0, 1, szum(0.2, 1500, 6000, 6, 9, 0.5)),
        (0.09, 0.35, ton(0.14, 900, 1500, 5, (1, 0, 0.4))),
        szczyt=0.36,
    )


def _miecz():
    return zloz(
        (0, 1, szum(0.17, 2500, 8000, 6, 11, 0.4)),
        (0.05, 0.3, ton(0.22, 1870, zanik=5)),
        (0.05, 0.2, ton(0.18, 3110, zanik=6)),
        szczyt=0.36,
    )


def _podniesienie():
    barwa = (1, 0.3, 0.1)
    return zloz(
        (0, 0.8, ton(0.12, 587.33, zanik=4, alikwoty=barwa)),
        (0.07, 1, ton(0.24, 880, zanik=4.5, alikwoty=barwa)),
        szczyt=0.32,
    )


def _pekniecie():
    return zloz(
        (0, 1, szum(0.05, 8000, 3000, 5, 12)),
        (0.05, 0.7, szum(0.08, 5000, 1500, 5, 13)),
        (0, 0.6, ton(0.12, 300, 110, 5)),
        (0.13, 0.3, ton(0.12, 1450, 1300, 6)),
        (0.21, 0.2, ton(0.1, 1900, 1750, 6)),
        szczyt=0.45,
    )


def _bazooka():
    return zloz(
        (0, 1, ton(0.3, 130, 55, 4, (1, 0.4))),
        (0, 0.9, szum(0.55, 600, 2600, 4, 14, 0.2)),
        (0, 0.4, szum(0.08, 5000, 1500, 5, 15)),
        szczyt=0.45,
    )


def _wybuch():
    return zloz(
        (0, 1, ton(0.55, 110, 28, 4, (1, 0.4))),
        (0, 0.9, szum(0.3, 5000, 300, 5, 16)),
        (0.02, 0.7, szum(0.85, 700, 90, 4, 17)),
        (0.12, 0.25, szum(0.3, 2500, 600, 5, 18)),
        szczyt=0.55,
    )


def _muzyka():
    """Osiem taktów w a-moll: bas, cichy rytm i rzadka melodia."""
    osemka = 5906  # próbek, czyli ok. 112 uderzeń na minutę
    s = osemka / PROBKI
    a, f, c, g = 110.0, 87.31, 130.81, 98.0
    bas = [a, a, f, f, c, c, g, g]
    # (takt, ósemka w takcie, wysokość)
    melodia = [
        (0, 0, 440.0), (0, 3, 523.25), (0, 6, 587.33), (1, 2, 659.25), (1, 6, 587.33),
        (2, 0, 523.25), (2, 3, 440.0), (3, 2, 349.23), (3, 6, 392.0),
        (4, 0, 392.0), (4, 3, 523.25), (4, 6, 659.25), (5, 2, 587.33), (5, 6, 523.25),
        (6, 0, 587.33), (6, 3, 493.88), (7, 2, 392.0), (7, 5, 440.0), (7, 7, 493.88),
    ]
    stopa = ton(0.16, 120, 45, 5)
    talerz = szum(0.04, 9000, zanik=6, ziarno=10)
    warstwy = []
    for takt, podstawa in enumerate(bas):
        nuta = ton(0.3, podstawa, zanik=3.5, alikwoty=(1, 0.5, 0.25))
        kwinta = ton(0.3, podstawa * 1.5, zanik=3.5, alikwoty=(1, 0.5, 0.25))
        for i in range(8):
            start = (takt * 8 + i) * s
            if i not in (1, 5):
                warstwy.append((start, 0.55, kwinta if i == 6 else nuta))
            if i in (0, 4):
                warstwy.append((start, 0.6, stopa))
            if i % 2:
                warstwy.append((start, 0.07, talerz))
    for takt, i, wysokosc in melodia:
        dzwiek = ton(0.9, wysokosc, zanik=5, alikwoty=(1, 0.3, 0.1))
        warstwy.append(((takt * 8 + i) * s, 0.3, dzwiek))
        warstwy.append(((takt * 8 + i + 3) * s, 0.09, dzwiek))  # echo
    return zloz(*warstwy, szczyt=0.6, dlugosc=64 * osemka)


PRZEPISY = {
    "cios": _cios,
    "trafienie": _trafienie,
    "mocne_trafienie": _mocne_trafienie,
    "skok": _skok,
    "odbicie": _odbicie,
    "ladowanie": _ladowanie,
    "runda": _runda,
    "wygrana": _wygrana,
    "klik": _klik,
    "strzal": _strzal,
    "wlocznia": _wlocznia,
    "miecz": _miecz,
    "podniesienie": _podniesienie,
    "pekniecie": _pekniecie,
    "bazooka": _bazooka,
    "wybuch": _wybuch,
}
NAZWY = tuple(PRZEPISY)
MUZYKA = "muzyka"


def zrob_wav(probki):
    dane = array("h", probki)
    if sys.byteorder == "big":
        dane.byteswap()
    bufor = io.BytesIO()
    with wave.open(bufor, "wb") as plik:
        plik.setnchannels(1)
        plik.setsampwidth(2)
        plik.setframerate(PROBKI)
        plik.writeframes(dane.tobytes())
    return bufor.getvalue()


def generuj(folder=FOLDER):
    """Tworzy od nowa wszystkie pliki dźwiękowe."""
    folder.mkdir(exist_ok=True)
    for nazwa, przepis in {**PRZEPISY, MUZYKA: _muzyka}.items():
        (folder / f"{nazwa}.wav").write_bytes(zrob_wav(przepis()))


class Dzwieki:
    """Odtwarza dźwięki. Bez karty dźwiękowej wszystkie metody po cichu nic nie robią."""

    def __init__(self, folder=FOLDER):
        self.folder = folder
        self.glosnosc_dzwiekow = GLOSNOSC_DZWIEKOW
        self.glosnosc_muzyki = GLOSNOSC_MUZYKI
        self.wyciszone = False
        self.muzyka_gra = False
        self._dzwieki = {}
        self._plik_muzyki = None
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            self.dostepne = True
        except (pygame.error, NotImplementedError):
            self.dostepne = False
            return
        for nazwa, przepis in PRZEPISY.items():
            self._dzwieki[nazwa] = self._wczytaj(nazwa, przepis)
        self._ustaw_glosnosc()

    def _wczytaj(self, nazwa, przepis):
        try:
            # Przez pamięć, bo pygame nie zamyka pliku, którego nie umie odczytać.
            dane = (self.folder / f"{nazwa}.wav").read_bytes()
            return pygame.mixer.Sound(io.BytesIO(dane))
        except (OSError, pygame.error):  # brak pliku lub plik uszkodzony
            return pygame.mixer.Sound(io.BytesIO(zrob_wav(przepis())))

    def graj(self, nazwa):
        if nazwa not in PRZEPISY:
            raise ValueError(f"Nie ma dźwięku: {nazwa}. Dostępne: {', '.join(NAZWY)}")
        if self.dostepne and not self.wyciszone:
            self._dzwieki[nazwa].play()

    def start_muzyki(self):
        """Włącza muzykę w pętli. Kolejne wywołania nie zaczynają jej od nowa."""
        if not self.dostepne or self.muzyka_gra:
            return
        pygame.mixer.music.stop()  # bez tego gra czekałaby na koniec wygaszania
        try:
            pygame.mixer.music.load(self.folder / f"{MUZYKA}.wav")
        except (OSError, pygame.error):
            self._plik_muzyki = self._plik_muzyki or zrob_wav(_muzyka())
            pygame.mixer.music.load(io.BytesIO(self._plik_muzyki), "wav")
        self._ustaw_glosnosc()
        pygame.mixer.music.play(-1)
        self.muzyka_gra = True

    def stop_muzyki(self, wygaszanie=0.4):
        """Zatrzymuje muzykę, domyślnie płynnie ją ściszając (czas w sekundach)."""
        if self.dostepne and self.muzyka_gra:
            if wygaszanie:
                pygame.mixer.music.fadeout(int(wygaszanie * 1000))
            else:
                pygame.mixer.music.stop()
        self.muzyka_gra = False

    def zatrzymaj(self):
        """Ucisza trwające dźwięki i zatrzymuje muzykę."""
        self.stop_muzyki()
        if self.dostepne:
            pygame.mixer.fadeout(200)

    def ustaw_glosnosc_dzwiekow(self, glosnosc):
        self.glosnosc_dzwiekow = max(0.0, min(glosnosc, 1.0))
        self._ustaw_glosnosc()

    def ustaw_glosnosc_muzyki(self, glosnosc):
        self.glosnosc_muzyki = max(0.0, min(glosnosc, 1.0))
        self._ustaw_glosnosc()

    def wycisz(self, wyciszone=True):
        """Wycisza wszystko; muzyka płynie dalej bezgłośnie i wraca po wycisz(False)."""
        self.wyciszone = wyciszone
        self._ustaw_glosnosc()

    def przelacz_wyciszenie(self):
        self.wycisz(not self.wyciszone)

    def _ustaw_glosnosc(self):
        if not self.dostepne:
            return
        for dzwiek in self._dzwieki.values():
            dzwiek.set_volume(0 if self.wyciszone else self.glosnosc_dzwiekow)
        pygame.mixer.music.set_volume(0 if self.wyciszone else self.glosnosc_muzyki)


def posluchaj():
    dzwieki = Dzwieki()
    if not dzwieki.dostepne:
        print("Nie znaleziono urządzenia dźwiękowego.")
        return
    for nazwa in NAZWY:
        print(nazwa, flush=True)
        dzwieki.graj(nazwa)
        pygame.time.wait(int(dzwieki._dzwieki[nazwa].get_length() * 1000) + 500)
    print("muzyka (jedna pętla i początek drugiej, Ctrl+C kończy)", flush=True)
    dzwieki.start_muzyki()
    pygame.time.wait(20000)
    dzwieki.stop_muzyki()
    pygame.time.wait(500)


if __name__ == "__main__":
    if "--generuj" in sys.argv:
        generuj()
        print(f"Zapisano pliki w {FOLDER}")
    else:
        try:
            posluchaj()
        except KeyboardInterrupt:
            pass
        pygame.quit()
