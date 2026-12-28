"""Kreskówkowe rysunki broni i efektów: same kształty i ich rysowanie, bez pamięci obrazków.

Styl wybrał autor gry, opis jest w styl_grafiki.md. Rysunek to lista części w pikselach gry:
uchwyt broni jest w (0, 0), broń celuje w prawo, y rośnie w dół. Najpierw powstaje jasna
obwódka całej sylwetki, potem każda część z ciemnym konturem, a na niej cienie i kreski.
"""

import math
import random
from typing import NamedTuple

import pygame

from bronie import BAZOOKA, MIECZ, PISTOLET, WLOCZNIA

KONTUR = (28, 24, 34)
OBWODKA = (250, 244, 228)
GRUBOSC_KONTURU, GRUBOSC_OBWODKI = 1.7, 1.1

STAL, STAL_CIEN, STAL_BLASK = (178, 188, 208), (122, 132, 156), (240, 246, 255)
KLINGA, KLINGA_CIEN = (212, 222, 238), (150, 162, 188)
DREWNO, DREWNO_CIEN, DREWNO_BLASK = (206, 138, 72), (150, 92, 44), (240, 184, 116)
BRAZ, BRAZ_CIEN, BRAZ_BLASK = (226, 156, 62), (164, 102, 36), (255, 212, 134)
POMARANCZ, POMARANCZ_CIEN = (255, 134, 42), (206, 88, 22)
OLIWKA, OLIWKA_CIEN, OLIWKA_BLASK = (158, 172, 88), (108, 120, 54), (212, 222, 146)
KREM, KREM_CIEN = (246, 232, 198), (200, 180, 140)
OGIEN, ZAR, ISKRA = (255, 124, 30), (255, 206, 66), (255, 250, 214)
DYM, DYM_CIEN = (196, 192, 198), (146, 142, 152)


class Bryla(NamedTuple):
    """Część z własnym konturem. miekko: ile razy zaokrąglić rogi."""
    kolor: tuple
    punkty: list
    miekko: int = 1


class Plama(NamedTuple):
    """Cień, odblask lub szczegół wewnątrz bryły, bez konturu."""
    kolor: tuple
    punkty: list


class Kreska(NamedTuple):
    punkty: list
    grubosc: float = 1.0
    kolor: tuple = KONTUR


class Drut(NamedTuple):
    """Cienki element z własnym konturem, na przykład osłona spustu."""
    kolor: tuple
    punkty: list
    grubosc: float = 2.0


def kolo(x, y, r, ile=14):
    return [(x + r * math.cos(math.tau * i / ile), y + r * math.sin(math.tau * i / ile))
            for i in range(ile)]


RYSUNKI = {
    MIECZ: [
        Bryla(KLINGA, [(2, -4.8), (33, -4.2), (41, 0.2), (33, 4.4), (2, 4.8)], 0),
        Plama(KLINGA_CIEN, [(2, 0.7), (39, 0.5), (32.8, 3.6), (2, 4)]),
        Plama(STAL_BLASK, [(4, -3.9), (32, -3.4), (35, -2), (4, -2.3)]),
        Kreska([(5, 0.4), (31, 0.4)], 1.1),
        Kreska([(20, 4), (21.2, 2.2), (22.6, 3.9)], 0.9),
        Bryla(DREWNO, [(-10, -2.7), (0, -2.8), (0, 2.8), (-10, 2.7)]),
        Plama(DREWNO_CIEN, [(-9, 0.7), (-1, 0.7), (-1, 2), (-9, 1.9)]),
        Kreska([(-7.4, -2.2), (-5.6, 2.2)]), Kreska([(-4.2, -2.2), (-2.4, 2.2)]),
        Bryla(BRAZ, kolo(-11.4, 0, 3.4), 0),
        Plama(BRAZ_BLASK, kolo(-12.2, -1.1, 1.2)),
        Bryla(BRAZ, [
            (-1.2, -9.4), (2.4, -9.8), (4.4, -7), (3.6, 0), (4.4, 7), (2.4, 9.8), (-1.2, 9.4), (-0.4, 0)]),
        Plama(BRAZ_CIEN, [(0.6, 2.4), (3, 2.4), (3.5, 7), (2, 8.8), (0, 8.4)]),
        Plama(BRAZ_BLASK, [(0.2, -8.4), (1.8, -8.6), (2.4, -6.2), (0.8, -5.8)]),
    ],
    WLOCZNIA: [
        Bryla(DREWNO, [(-30, -2.8), (46, -2.6), (46, 2.6), (-30, 2.8)], 1),
        Plama(DREWNO_CIEN, [(-28, 0.6), (45, 0.6), (45, 1.9), (-28, 2.1)]),
        Kreska([(-14, -0.6), (-6, -0.8)], 0.9), Kreska([(12, -0.8), (22, -0.4)], 0.9),
        Bryla(BRAZ, [(-33, -3.8), (-26, -3.8), (-26, 3.8), (-33, 3.8)]),
        Bryla(KREM, [(35, 1), (41, 1), (39, 13), (36.4, 9.4), (32.6, 12.4)]),
        Bryla(KLINGA, [(43, -2.8), (48.5, -8.8), (64, 0), (48.5, 8.8), (43, 2.8)], 0),
        Plama(KLINGA_CIEN, [(44, 0.5), (61.6, 0.4), (49, 7.4), (44.4, 2.4)]),
        Plama(STAL_BLASK, [(47.4, -5.4), (49.2, -7.2), (56, -3.4), (54, -2.6)]),
        Kreska([(46, 0.2), (58, 0.2)], 1.1),
        Bryla(KREM, [(33, -4.6), (43.4, -4.8), (43.4, 4.8), (33, 4.6)]),
        Kreska([(36, -4), (37, 4)], 1.1), Kreska([(39.4, -4), (40.4, 4)], 1.1),
    ],
    BAZOOKA: [
        Drut(STAL_CIEN, [(2, -2), (3.4, 4.2), (8, 3.4), (8.6, -2)], 1.6),
        Bryla(STAL, [(-4.4, -4), (3, -4), (1.4, 8), (-6.2, 8.2)]),
        Kreska([(-4, 1.6), (0.4, 2)]), Kreska([(-4.6, 4.8), (0, 5.2)]),
        Bryla(STAL, [(11, -4), (16, -4), (15.4, 6.4), (11.4, 6.6)]),
        Bryla(POMARANCZ, [(17, -14), (22.4, -13.4), (28, -8), (22.4, -2.6), (17, -2)], 0),
        Bryla(OLIWKA_CIEN, [(-45, -13.4), (-53, -17.4), (-53.6, 1), (-45, -2.8)]),
        Bryla(OLIWKA, [(-47, -13.8), (17, -13.8), (17, -2.2), (-47, -2.2)]),
        Plama(OLIWKA_CIEN, [(-46, -5.8), (16, -5.8), (16, -3), (-46, -3)]),
        Plama(OLIWKA_BLASK, [(-44, -13), (8, -13), (8, -11.4), (-44, -11.4)]),
        Bryla(KREM, [(-26, -14.4), (-19, -14.4), (-19, -1.6), (-26, -1.6)]),
        Kreska([(-39, -8.6), (-31, -8.6)], 1.2), Kreska([(-14, -8.4), (0, -8.4)], 1.2),
        Bryla(STAL_CIEN, [(3, -20.6), (12, -20.8), (12.2, -15.4), (9.6, -13.8), (5, -13.8), (3, -15.4)]),
        Plama(ISKRA, [(9, -19.6), (11.4, -19.8), (11.4, -15.8), (9, -15.8)]),
        Bryla(OLIWKA_CIEN, [(12.4, -16), (19, -16.6), (19, 0.6), (12.4, 0)]),
    ],
}
def _przeskaluj(czesci, skala, linie):
    """Mniejszy rysunek; linie maleją słabiej, żeby zostały widoczne."""
    return [
        c._replace(punkty=[(x * skala, y * skala) for x, y in c.punkty],
                   **({"grubosc": c.grubosc * linie} if hasattr(c, "grubosc") else {}))
        for c in czesci]


RYSUNKI[WLOCZNIA] = _przeskaluj(RYSUNKI[WLOCZNIA], 0.87, 0.95)
# Pistolet ma osobno ramę i zamek, który przy strzale cofa się i odsłania lufę.
RAMA_PISTOLETU = [
    Drut(STAL_CIEN, [(2.2, 0.2), (3, 4.4), (7.2, 4), (8.2, 0.2)], 1.2),
    Bryla(DREWNO, [(-5.2, -1.5), (1.8, -1.5), (0.2, 4), (-2.2, 10.8), (-8.8, 10.4), (-8, 7.8), (-6, 3)]),
    Plama(DREWNO_CIEN, [(-7, 7), (-1.4, 6.6), (-2.6, 9.8), (-7.9, 9.5)]),
    Kreska([(-4.6, 2.8), (-0.6, 3.2)], 0.8), Kreska([(-5.8, 5.6), (-1.6, 6)], 0.8),
    Bryla(STAL_CIEN, [(-5.8, -2.2), (18.4, -2.2), (17.8, 0.8), (-5.2, 0.8)]),
    Bryla(STAL_CIEN, [(10, -5.8), (24, -5.8), (24, -2.8), (10, -2.8)], 0),
]
ZAMEK_PISTOLETU = [
    Bryla(STAL, [(-7.6, -4.8), (-9.2, -8), (-6.6, -8.6), (-4.6, -5.6)]),
    Bryla(POMARANCZ, [(20.4, -6.6), (21.4, -9.4), (23.6, -9.4), (24, -6.6)]),
    Bryla(STAL, [(-7.6, -7.2), (24.6, -7.3), (25, -1.7), (-6.6, -1.6)]),
    Plama(STAL_CIEN, [(-6.6, -3.4), (24.4, -3.5), (24.5, -2.2), (-6.2, -2.1)]),
    Plama(POMARANCZ, [(20.8, -6.8), (24.2, -6.8), (24.4, -2.2), (20.8, -2.1)]),
    Plama(STAL_BLASK, [(-6.2, -6.7), (19.8, -6.8), (19.8, -5.8), (-6, -5.7)]),
    Kreska([(20.6, -6.8), (20.6, -2.1)], 0.9),
    Kreska([(-4.6, -5.4), (-4, -2.8)], 0.9), Kreska([(-2.2, -5.4), (-1.6, -2.8)], 0.9),
    Plama(KONTUR, [(4, -5.5), (11, -5.5), (11, -3.7), (4, -3.7)]),
]
SKOK_ZAMKA = 2.4  # o tyle pikseli cofa się zamek w każdym z trzech położeń

DLUGOSC = {MIECZ: 41, WLOCZNIA: 55.7, PISTOLET: 25, BAZOOKA: 28}
OS_LUFY = {PISTOLET: -4.5, BAZOOKA: -8}

RAKIETA = [
    Bryla(OGIEN, [(-19, -7), (-28, -5.4), (-25, -2), (-39, 0), (-25, 2.4), (-28, 5.6), (-19, 7)], 0),
    Plama(ZAR, [(-19, -4), (-24, -2), (-31, 0), (-24, 2.2), (-19, 4)]),
    Bryla(OLIWKA, [(-10, -4), (-20, -12.6), (-22, -4)], 0),
    Bryla(OLIWKA, [(-10, 4), (-20, 12.6), (-22, 4)], 0),
    Bryla(KREM, [(-20, -5.8), (6, -5.8), (6, 5.8), (-20, 5.8)], 1),
    Plama(KREM_CIEN, [(-18.6, 1.8), (5, 1.8), (5, 4.6), (-18.6, 4.6)]),
    Bryla(POMARANCZ, [(3.4, -6.4), (9, -5.8), (16, 0), (9, 5.8), (3.4, 6.4)]),
    Kreska([(-12, -5), (-12, 5)], 1.3),
]
POCISK = [
    Bryla(ZAR, [(-6, -3.6), (-13, -1.6), (-22, 0), (-13, 1.6), (-6, 3.6)], 0),
    Bryla(BRAZ, [(-8, -4), (1, -4), (6.6, 0), (1, 4), (-8, 4)]),
    Plama(BRAZ_BLASK, [(-6, -2.8), (0.6, -2.8), (2, -1.4), (-6, -1.4)]),
]


def gwiazda(dlugosci, wciecie):
    """Kolce wokół (0, 0); wcięcie to odległość punktów między nimi."""
    n = len(dlugosci)
    punkty = []
    for i, r in enumerate(dlugosci):
        a = math.tau * i / n
        punkty.append((r * math.cos(a), r * math.sin(a)))
        a += math.pi / n
        punkty.append((wciecie * math.cos(a), wciecie * math.sin(a)))
    return punkty


BLYSK = [
    Bryla(OGIEN, [(x + 11, y) for x, y in gwiazda([27, 16, 14, 9, 8, 9, 14, 16], 7.6)], 0),
    Plama(ZAR, [(x + 11, y) for x, y in gwiazda([20, 11, 9, 6, 5, 6, 9, 11], 5.2)]),
    Plama(ISKRA, [(x + 10, y) for x, y in gwiazda([12, 6, 5, 4, 3, 4, 5, 6], 3.4)]),
]


# Po strzale zamiast głowicy widać ciemny wylot pustej rury.
PUSTA_BAZOOKA = [c for c in RYSUNKI[BAZOOKA] if c.kolor != POMARANCZ]
PUSTA_BAZOOKA.append(Bryla(KONTUR, [(19, -13), (21.5, -12), (21.5, -4), (19, -3)], 0))


# --- Rysowanie ----------------------------------------------------------------

def _zaokraglij(punkty, ile):
    """Ścina rogi; po dwóch przejściach są miękkie."""
    for _ in range(ile):
        nowe = []
        for (x1, y1), (x2, y2) in zip(punkty, [*punkty[1:], punkty[0]]):
            d = math.hypot(x2 - x1, y2 - y1) or 1
            u = min(0.28, 1.6 / d)  # ten sam promień przy krótkich i długich bokach
            nowe += [(x1 + (x2 - x1) * u, y1 + (y2 - y1) * u),
                     (x2 + (x1 - x2) * u, y2 + (y1 - y2) * u)]
        punkty = nowe
    return punkty


def _gruba_linia(pow_, kolor, punkty, r, zamknieta):
    pary = zip(punkty, [*punkty[1:], punkty[0]] if zamknieta else punkty[1:])
    for (x1, y1), (x2, y2) in pary:
        d = math.hypot(x2 - x1, y2 - y1)
        if d > 0.01:
            nx, ny = (y1 - y2) / d * r, (x2 - x1) / d * r
            pygame.draw.polygon(pow_, kolor, [
                (x1 + nx, y1 + ny), (x2 + nx, y2 + ny), (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)])
    for p in punkty:
        pygame.draw.circle(pow_, kolor, p, r)


def rysuj_czesci(pow_, czesci, przeksztalc, k, jasnosc=1.0, obwodka=True):
    """Najpierw sylwetka z obwódką, potem części z konturami. k: pikseli na piksel gry."""
    def barwa(kolor):
        return tuple(int(v * jasnosc) for v in kolor)

    gotowe = []
    for c in czesci:
        punkty = c.punkty
        if isinstance(c, Bryla):
            punkty = _zaokraglij(punkty, c.miekko)
        gotowe.append((c, [przeksztalc(p) for p in punkty]))
    warstwy = [(OBWODKA, GRUBOSC_KONTURU + GRUBOSC_OBWODKI)] if obwodka else []
    for kolor, zapas in warstwy:
        for c, punkty in gotowe:
            if isinstance(c, Bryla):
                pygame.draw.polygon(pow_, barwa(kolor), punkty)
                _gruba_linia(pow_, barwa(kolor), punkty, zapas * k, True)
            elif isinstance(c, Drut):
                _gruba_linia(pow_, barwa(kolor), punkty, (c.grubosc / 2 + zapas) * k, False)
    for c, punkty in gotowe:
        if isinstance(c, Bryla):
            _gruba_linia(pow_, barwa(KONTUR), punkty, GRUBOSC_KONTURU * k, True)
            pygame.draw.polygon(pow_, barwa(c.kolor), punkty)
        elif isinstance(c, Plama):
            pygame.draw.polygon(pow_, barwa(c.kolor), punkty)
        elif isinstance(c, Kreska):
            _gruba_linia(pow_, barwa(c.kolor), punkty, c.grubosc / 2 * k, False)
        else:
            _gruba_linia(pow_, barwa(KONTUR), punkty, (c.grubosc / 2 + GRUBOSC_KONTURU) * k, False)
            _gruba_linia(pow_, barwa(c.kolor), punkty, c.grubosc / 2 * k, False)


def przeksztalcenie(x0, y0, kat, skala, bok=1.0):
    c, s = math.cos(kat) * skala, math.sin(kat) * skala
    return lambda p: (x0 + (p[0] * c - p[1] * s) * bok, y0 + p[0] * s + p[1] * c)


def _oblok(x, y, r):
    """Kłąb dymu z konturem: trzy koła i jaśniejszy środek."""
    kule = ((x - 0.6 * r, y + 0.2 * r, 0.75 * r), (x + 0.7 * r, y + 0.3 * r, 0.7 * r),
            (x, y - 0.2 * r, r))
    czesci = [Bryla(DYM_CIEN, kolo(*k, 22), 0) for k in kule]
    czesci += [Plama(DYM_CIEN, kolo(*k, 22)) for k in kule]
    return czesci + [Plama(DYM, kolo(a - 0.1 * c, b - 0.22 * c, 0.72 * c, 22)) for a, b, c in kule]


def _mieszaj(a, b, u):
    return tuple(round(x + (y - x) * u) for x, y in zip(a, b))


def _u(t, start, trwa):
    return min(1.0, max(0.0, (t - start) / trwa))


def sprezyscie(u):
    """Od 0 do 1 z małym przeskoczeniem celu, jak sprężyna."""
    u = min(1.0, max(0.0, u)) - 1
    return 1 + 2.7 * u ** 3 + 1.7 * u ** 2


CZAS_WYBUCHU = 1.05
# Zawsze ten sam układ kul i kłębów, dlatego klatki można przygotować raz.
_los = random.Random(7)
_KULE = [(0.0, 0.0, 0.40, 0.0)] + [
    (math.tau * i / 9 + _los.uniform(-0.12, 0.12), _los.uniform(0.36, 0.44),
     _los.uniform(0.20, 0.27), _los.uniform(0.0, 0.12)) for i in range(9)]
_KLEBY = [
    (math.tau * i / 6 + 0.35, _los.uniform(0.70, 0.76), _los.uniform(0.09, 0.13),
     _los.uniform(0.0, 0.08)) for i in range(6)]
ZGASZONY = (150, 74, 58)


def klatka_wybuchu(t, promien):
    """Rysunki od spodu w chwili t: kłęby dymu, kula ognia, błysk.

    Błysk -> kula ognia -> ogień ciemnieje -> dym, który kurczy się i znika.
    """
    rysunki = []
    for kat, daleko, wielkosc, opoznienie in _KLEBY:
        u = _u(t, 0.05 + opoznienie, 0.8)
        r = promien * wielkosc * sprezyscie(u * 5) * (1 - u ** 3)
        if u > 0 and r > 2.5:
            d = promien * (0.3 + (daleko - 0.3) * (1 - (1 - _u(u, 0, 0.35)) ** 3))
            rysunki.append(_oblok(d * math.cos(kat), d * math.sin(kat) - 12 * u, r))

    rosnie, spala = sprezyscie(t / 0.17), _u(t, 0.17, 0.3)
    kule = []
    for kat, daleko, wielkosc, opoznienie in _KULE:
        znika = _u(t, 0.44 + opoznienie, 0.44)
        r = promien * wielkosc * rosnie * (1 - 0.12 * spala) * (1 - znika ** 1.7)
        if r > 2.5:
            d = promien * daleko * rosnie * (1 + 0.22 * _u(t, 0.2, 0.5))
            kule.append((d * math.cos(kat), d * math.sin(kat) - 34 * _u(t, 0.3, 0.75), r))
    if kule:
        if spala < 0.5:
            brzeg = _mieszaj(OGIEN, (226, 78, 30), spala * 2)
        else:
            brzeg = _mieszaj((226, 78, 30), ZGASZONY, spala * 2 - 1)
        brzeg = _mieszaj(brzeg, DYM_CIEN, _u(t, 0.47, 0.13))
        czesci = [Bryla(brzeg, kolo(*k, 24), 0) for k in kule]
        czesci += [Plama(brzeg, kolo(*k, 24)) for k in kule]
        # Odblask na każdym kłębie: najpierw żar, potem jasny dym.
        jasny = _mieszaj((255, 146, 62), DYM, _u(t, 0.42, 0.18))
        if spala > 0.45:
            czesci += [Plama(_mieszaj(brzeg, jasny, _u(spala, 0.45, 0.4)),
                             kolo(x - 0.1 * r, y - 0.22 * r, 0.7 * r, 22)) for x, y, r in kule]
        if t < 0.47:
            # Jaśniejsze warstwy kurczą się do środka, aż ogień zgaśnie.
            for i, kolor in enumerate(((255, 166, 46), ZAR), 1):
                u = (1 - 0.27 * i) * (1 - spala ** (2.4 / i))
                if u > 0.08:
                    czesci += [
                        Plama(kolor, kolo(x * u - 0.1 * r * i, y * u - 0.16 * r * i, r * u, 22))
                        for x, y, r in kule]
        rysunki.append(czesci)

    if t < 0.24:
        blysk = promien / 100 * sprezyscie(t / 0.05 + 0.3) * (1 - _u(t, 0.1, 0.14) ** 2)
        kolce = [30, 20, 27, 19, 31, 21, 26, 18]
        if t < 0.07:  # pierwsza faza: wielka gwiazda z konturem
            rysunki.append([
                Bryla(OGIEN, [(x * 1.9 * blysk, y * 1.9 * blysk) for x, y in gwiazda(kolce, 15)], 0),
                Plama(ZAR, [(x * 1.5 * blysk, y * 1.5 * blysk) for x, y in gwiazda(kolce, 14)]),
                Plama(ISKRA, [(x * blysk, y * blysk) for x, y in gwiazda(kolce, 13)])])
        elif blysk > 0.1:
            rysunki.append([Plama(ISKRA, [(x * blysk, y * blysk) for x, y in gwiazda(kolce, 12)])])
    return rysunki


def spadochron(wahanie=0.0):
    """Czasza w kremowo-pomarańczowe kliny; ładunek wisi w (0, 0)."""
    czesci = []
    dol = [-33, -17, 0, 17, 33]
    for x in dol:
        czesci.append(Kreska([(x, -36), (wahanie, -5)], 1.3, KREM_CIEN))
    czesci.append(Bryla(KREM, [
        *[(33 * math.cos(a), -37 - 27 * math.sin(a)) for a in (math.pi * j / 14 for j in range(15))],
        (-25, -41), (-17, -36), (-8.5, -41), (0, -36), (8.5, -41), (17, -36), (25, -41)], 0))
    for lewa, prawa in ((-17, 0), (17, 33)):
        gora = [(0 + x * math.sin(t), -37 - 27 * math.cos(t))
                for x, t in ((prawa, u * math.pi / 14) for u in range(7, -1, -1))]
        lew = [(lewa * math.sin(t), -37 - 27 * math.cos(t)) for t in
               (u * math.pi / 14 for u in range(0, 8))]
        srodek = (lewa + prawa) / 2
        czesci.append(Plama(POMARANCZ, [*gora, *lew, (lewa, -36.4), (srodek, -41), (prawa, -36.4)]))
    for x in (-17, 0, 17):
        czesci.append(Kreska([
            (x * math.sin(t), -37 - 27 * math.cos(t)) for t in (u * math.pi / 14 for u in range(0, 8))
        ], 1.2))
    return czesci


def obrazek(czesci, k, rozmiar, srodek, jasnosc=1.0, obwodka=True, kat=0.0, n=4):
    """Gładki rysunek: powstaje n razy większy i jest pomniejszany."""
    w, h = rozmiar
    duzy = pygame.Surface((w * n, h * n), pygame.SRCALPHA)
    duzy.fill((*OBWODKA, 0) if obwodka else (*KONTUR, 0))
    rysuj_czesci(duzy, czesci, przeksztalcenie(srodek[0] * n, srodek[1] * n, kat, k * n), k * n,
                 jasnosc, obwodka)
    return pygame.transform.smoothscale(duzy, rozmiar)


def smuga_miecza(pary):
    """Rysowany sierp za ostrzem: wąski na początku, szeroki przy klindze."""
    if len(pary) < 3:
        return []

    def gladko(punkty):
        wynik = []
        for i in range(len(punkty) - 1):
            p0, p1 = punkty[max(0, i - 1)], punkty[i]
            p2, p3 = punkty[i + 1], punkty[min(len(punkty) - 1, i + 2)]
            for j in range(5):
                t = j / 5
                wynik.append(tuple(
                    0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                           + (3 * b - a - 3 * c + d) * t ** 3)
                    for a, b, c, d in zip(p0, p1, p2, p3)))
        return [*wynik, punkty[-1]]

    czubek, nasada = gladko([b for _, b in pary]), gladko([a for a, _ in pary])
    n = len(czubek) - 1

    def pas(od, do, start=0.0):
        """Część sierpa między ułamkami długości ostrza, licząc od czubka."""
        def brzeg(u):
            wynik = []
            for i in range(round(start * n), n + 1):
                postep = (i / n - start) / (1 - start)
                srodek = (od + do) / 2
                v = srodek + (u - srodek) * postep  # na początku pasek zbiega się w szpic
                wynik.append(tuple(c + (m - c) * v for c, m in zip(czubek[i], nasada[i])))
            return wynik
        return [*brzeg(od), *reversed(brzeg(do))]

    # Szeroki pas przy czubku i cienka kreska pędu bliżej ręki.
    return [Bryla(KREM, pas(0, 0.46), 0), Plama((255, 255, 255), pas(0.02, 0.24, 0.2)),
            Bryla(KREM, pas(0.68, 0.8, 0.45), 0)]

LUSKA = [Bryla(BRAZ, [(-3, -1.6), (3, -1.6), (3, 1.6), (-3, 1.6)], 0),
         Plama(BRAZ_BLASK, [(-2.4, -1.2), (2, -1.2), (2, -0.4), (-2.4, -0.4)])]


def odlamek(kolor):
    return [Bryla(kolor, [(-4.6, -2.4), (1, -3.4), (5.2, 0.4), (0.4, 3.2), (-3.4, 2.4)], 0)]
