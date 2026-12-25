"""Kształty platform: elipsy i obrócone prostokąty.

Zwykły prostokąt to nadal pygame.Rect. Platforma to Rect z kształtem i kątem:
x, y, w, h opisują figurę przed obrotem, obrót jest wokół jej środka.
"""

import math
from functools import lru_cache

import pygame

PROSTOKAT, ELIPSA = "prostokat", "elipsa"
KSZTALTY = (PROSTOKAT, ELIPSA)
PUNKTY_ELIPSY = 32
LUZ = 0.01  # samo dotykanie nie jest zderzeniem


class Platforma(pygame.Rect):
    def __init__(self, rect, ksztalt=PROSTOKAT, kat=0):
        super().__init__(rect)
        self.ksztalt = ksztalt
        self.kat = kat  # stopnie, zgodnie z ruchem wskazówek zegara

    def copy(self):
        return Platforma((self.x, self.y, self.w, self.h), self.ksztalt, self.kat)

    def move(self, *przesuniecie):
        return Platforma(
            pygame.Rect(self.x, self.y, self.w, self.h).move(*przesuniecie),
            self.ksztalt, self.kat,
        )


def rodzaj(p):
    return getattr(p, "ksztalt", PROSTOKAT)


def kat(p):
    return getattr(p, "kat", 0)


def zwykly(p):
    """Nieobrócony prostokąt, obsługiwany tak jak dawniej."""
    return rodzaj(p) == PROSTOKAT and not kat(p)


def utworz(rect, ksztalt=PROSTOKAT, kat_obrotu=0):
    """Platforma o danym kształcie; dla zwykłego prostokąta zwykły Rect."""
    # Prostokąt i elipsa po obrocie o 180 stopni wyglądają tak samo.
    kat_obrotu %= 180
    if ksztalt == PROSTOKAT and not kat_obrotu:
        return pygame.Rect(rect)
    return Platforma(rect, ksztalt, kat_obrotu)


def obroc(x, y, stopnie):
    r = math.radians(stopnie)
    return (
        x * math.cos(r) - y * math.sin(r),
        x * math.sin(r) + y * math.cos(r),
    )


@lru_cache(maxsize=2048)
def _wierzcholki(x, y, w, h, ksztalt, stopnie):
    sx, sy = x + w / 2, y + h / 2
    if ksztalt == ELIPSA:
        lokalne = [
            (w / 2 * math.cos(a), h / 2 * math.sin(a))
            for a in (2 * math.pi * i / PUNKTY_ELIPSY for i in range(PUNKTY_ELIPSY))
        ]
    else:
        lokalne = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
    punkty = []
    for lx, ly in lokalne:
        ox, oy = obroc(lx, ly, stopnie)
        punkty.append((sx + ox, sy + oy))
    xs, ys = [a for a, _ in punkty], [b for _, b in punkty]
    return tuple(punkty), (min(xs), min(ys), max(xs), max(ys))


def obwiednia(p):
    """Najmniejszy prostokąt o poziomych bokach, w którym mieści się figura."""
    if zwykly(p):
        return p
    x0, y0, x1, y1 = _wierzcholki(p.x, p.y, p.w, p.h, rodzaj(p), kat(p))[1]
    lewa, gora = math.floor(x0), math.floor(y0)
    return pygame.Rect(lewa, gora, math.ceil(x1) - lewa, math.ceil(y1) - gora)


def wypchniecie(p, x, y, promien):
    """Jak wysunąć kółko z figury: (kierunek x, kierunek y, o ile) albo None."""
    punkty = wierzcholki(p)
    najblizszy = None
    for i, b in enumerate(punkty):
        a = punkty[i - 1]
        nx, ny = b[1] - a[1], a[0] - b[0]
        dlugosc = math.hypot(nx, ny)
        if not dlugosc:
            continue
        nx, ny = nx / dlugosc, ny / dlugosc
        odleglosc = nx * (x - a[0]) + ny * (y - a[1])
        if odleglosc >= promien:
            return None
        if najblizszy is None or odleglosc > najblizszy[2]:
            najblizszy = nx, ny, odleglosc
    nx, ny, odleglosc = najblizszy
    return nx, ny, promien - odleglosc


def wierzcholki(p):
    """Narożniki wielokąta opisującego figurę (elipsa jest przybliżona)."""
    return _wierzcholki(p.x, p.y, p.w, p.h, rodzaj(p), kat(p))[0]


def _zakres(punkty, os, od, do):
    """Od kąd do kąd sięga wielokąt na drugiej osi w pasie od..do na osi `os`."""
    inna = 1 - os
    wartosci = []
    for i, b in enumerate(punkty):
        a = punkty[i - 1]
        if od <= b[os] <= do:
            wartosci.append(b[inna])
        for granica in (od, do):
            if (a[os] - granica) * (b[os] - granica) < 0:
                t = (granica - a[os]) / (b[os] - a[os])
                wartosci.append(a[inna] + t * (b[inna] - a[inna]))
    return (min(wartosci), max(wartosci)) if wartosci else None


def zakres_y(p, lewa, prawa):
    """(góra, dół) figury w pionowym pasie lewa..prawa albo None."""
    return _zakres(wierzcholki(p), 0, lewa + LUZ, prawa - LUZ)


def zakres_x(p, gora, dol):
    """(lewa, prawa) strona figury w poziomym pasie gora..dol albo None."""
    return _zakres(wierzcholki(p), 1, gora + LUZ, dol - LUZ)


def koliduje(cialo, p):
    if zwykly(p):
        return cialo.colliderect(p)
    x0, y0, x1, y1 = _wierzcholki(p.x, p.y, p.w, p.h, rodzaj(p), kat(p))[1]
    if (cialo.right <= x0 or cialo.left >= x1
            or cialo.bottom <= y0 or cialo.top >= y1):
        return False
    zakres = zakres_y(p, cialo.left, cialo.right)
    return (zakres is not None
            and zakres[1] > cialo.top + LUZ and zakres[0] < cialo.bottom - LUZ)


def wolne(cialo, przeszkody):
    return not any(koliduje(cialo, p) for p in przeszkody)


def przecina(p, a, b):
    """Czy odcinek a-b przechodzi przez figurę."""
    if zwykly(p):
        return bool(p.clipline((a, b)))
    punkty = wierzcholki(p)
    wejscie, wyjscie = 0.0, 1.0
    for i, q in enumerate(punkty):
        o = punkty[i - 1]
        # Normalna na zewnątrz wypukłego wielokąta.
        nx, ny = q[1] - o[1], o[0] - q[0]
        odleglosc = nx * (a[0] - o[0]) + ny * (a[1] - o[1])
        zmiana = nx * (b[0] - a[0]) + ny * (b[1] - a[1])
        if not zmiana:
            if odleglosc > 0:
                return False
            continue
        t = -odleglosc / zmiana
        if zmiana < 0:
            wejscie = max(wejscie, t)
        else:
            wyjscie = min(wyjscie, t)
        if wejscie > wyjscie:
            return False
    return True
