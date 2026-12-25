"""Animacje patyczaków: szkielet, ruchy, ciosy, bezwładne ciało i efekty.

Moduł tylko patrzy na Patyczaka ze swiat.py i nigdy go nie zmienia, więc zasady
gry są niezależne od wyglądu. Poza opisana jest zawsze dla postaci zwróconej
w prawo, od punktu między stopami; oś y rośnie w dół.
"""

import math
import random
from functools import lru_cache

import pygame

from bronie import (
    BAZOOKA, MIECZ, PISTOLET, RODZAJE, STRZELAJACE, WLOCZNIA, WYSOKOSC_ATAKU,
    WYSOKOSC_ATAKU_KUCAJAC,
)
from bronie_grafika import DLUGOSC, OS_LUFY, SIEGA, rysuj_bron, rysuj_licznik, wklej_bron
from ksztalty import koliduje, obwiednia, wypchniecie, zakres_y, zwykly
from swiat import KROK, PREDKOSC, PREDKOSC_SKOKU, SZEROKOSC, WYSOKOSC, PRZESUNIECIA

TAU = 2 * math.pi
NOGA, REKA, TULOW, SZYJA, GLOWA = 14.0, 12.0, 18.0, 11.0, 9.0
GRUBOSC = 4.5

# Kolejność stawów w szkielecie (P = bliższa kończyna, L = dalsza).
(S_GLOWA, S_BARKI, S_BIODRA, S_LOKIEC_P, S_DLON_P, S_LOKIEC_L, S_DLON_L,
 S_KOLANO_P, S_STOPA_P, S_KOLANO_L, S_STOPA_L) = range(11)

OKNO_KOMBO = 0.8  # tyle sekund po ciosie następny cios jest kolejnym w serii


# --- Matematyka ------------------------------------------------------------

def mieszaj(a, b, u):
    return a + (b - a) * u


def mieszaj_pozy(a, b, u):
    return [x + (y - x) * u for x, y in zip(a, b)]


def ogranicz(x, a, b):
    return max(a, min(x, b))


def gladko(u):
    u = ogranicz(u, 0.0, 1.0)
    return u * u * (3 - 2 * u)


def krzywa(klucze, u):
    """Zamknięta gładka krzywa przez punkty (czas, x, y), czas w zakresie 0-1."""
    n = len(klucze)
    i = n - 1
    while i and klucze[i][0] > u:
        i -= 1

    def klucz(j):
        t, x, y = klucze[j % n]
        return t + j // n, x, y

    k0, k1, k2, k3 = (klucz(i + d) for d in (-1, 0, 1, 2))
    h = k2[0] - k1[0]
    s = (u - k1[0]) / h
    wynik = []
    for o in (1, 2):
        m1 = (k2[o] - k0[o]) / (k2[0] - k0[0]) * h
        m2 = (k3[o] - k1[o]) / (k3[0] - k1[0]) * h
        wynik.append(
            (2 * s**3 - 3 * s**2 + 1) * k1[o] + (s**3 - 2 * s**2 + s) * m1
            + (3 * s**2 - 2 * s**3) * k2[o] + (s**3 - s**2) * m2
        )
    return wynik


def konczyna(a, cel, dlugosc, zgiecie):
    """Staw środkowy i koniec kończyny z dwóch równych kości; kości nigdy się nie rozciągają."""
    dx, dy = cel[0] - a[0], cel[1] - a[1]
    d = math.hypot(dx, dy) or 0.001
    zasieg = min(d, 2 * dlugosc * 0.995)
    ux, uy = dx / d, dy / d
    h = math.sqrt(dlugosc**2 - (zasieg / 2) ** 2) * zgiecie
    # Tuż przy barku lub biodrze kończyna wygląda na skierowaną do widza;
    # bez tego łokieć przeskakiwałby na drugą stronę.
    h *= gladko(d / 11)
    staw = (a[0] + ux * zasieg / 2 + uy * h, a[1] + uy * zasieg / 2 - ux * h)
    return staw, (a[0] + ux * zasieg, a[1] + uy * zasieg)


# --- Pozy ------------------------------------------------------------------
# Liczby w pozie: biodra x, y; pochylenie tułowia; pochylenie głowy;
# dłoń P i L względem barków; stopa P i L względem podłoża.

def poza(b, t, g, p, l, sp, sl):
    return [*b, t, g, *p, *l, *sp, *sl]


STOI = poza((0, -27), 0.03, 0, (5, 21), (-5, 21), (6, 0), (-6, 0))
GARDA = poza((0, -23.5), 0.16, -0.05, (14, -3), (9, 3), (10, 0), (-11, 0))
HAMUJE = poza((-3, -21), -0.32, 0.25, (14, 3), (-13, 5), (15, 0), (-9, 0))
LADUJE = poza((0, -12), 0.75, -0.75, (4, 23), (-17, -11), (13, 0), (-13, 0))
KULKA = poza((-3, -11), 1.05, 0.5, (8, 12), (6, 13), (8, -4), (3, -2))

WZLOT_BIEG = poza((0, -29), 0.22, -0.15, (13, -12), (-13, 6), (13, -14), (-12, 0))
WZLOT = poza((0, -30), 0.02, -0.12, (9, -20), (-7, -19), (4, -1), (-4, 1))
SZCZYT = poza((0, -30), 0.18, -0.1, (16, -5), (-15, -3), (9, -12), (-7, -8))
SPADA = poza((0, -29), 0.10, 0.12, (15, -17), (-15, -16), (7, -4), (-6, -8))
SCIANA = poza((-1, -29), 0.05, -0.15, (12, -14), (13, -2), (13, -14), (12, -3))
WYGRANA = poza((0, -27), -0.08, -0.12, (9, -21), (-10, -20), (8, 0), (-8, 0))

KUCA = poza((-8, -8.5), 1.22, -1.05, (12, 3), (8, 8), (9, 0), (-9, 0))
OBERWAL_W_TYL = poza((-5, -25), -0.65, -0.55, (17, -4), (15, 7), (13, -5), (5, -1))
OBERWAL_W_PRZOD = poza((5, -25), 0.75, -0.6, (-14, 6), (-15, -3), (-3, -1), (-13, -5))
OBERWAL_MOCNO = poza((-4, -29), -0.5, -0.6, (18, -9), (16, 4), (18, -22), (12, -13))

# Cios: (czas, poza). Dłoń lub stopa dolatuje w ok. 0,05 s, potem powrót do gardy.
CIOSY = {
    "prosty": [
        (0.00, poza((-1, -23), 0.02, 0, (3, 3), (8, 4), (9, 0), (-12, 0))),
        (0.05, poza((9, -21.5), 0.36, -0.2, (24, -2), (6, 6), (19, 0), (-13, 0))),
        (0.13, poza((10, -21), 0.40, -0.2, (24, -1), (5, 7), (19, 0), (-13, 0))),
        (0.34, GARDA),
    ],
    "z tylu": [
        (0.00, poza((1, -22), -0.05, 0, (12, 0), (-9, 5), (14, 0), (-12, 0))),
        (0.05, poza((11, -21), 0.48, -0.3, (3, 9), (24, -3), (18, 0), (-14, 0))),
        (0.14, poza((12, -20.5), 0.55, -0.3, (1, 10), (24, 0), (18, 0), (-14, 0))),
        (0.36, GARDA),
    ],
    "kopniak": [
        (0.00, poza((4, -25), -0.10, 0, (8, 4), (12, 2), (13, -20), (0, 0))),
        (0.05, poza((14, -26), -0.62, 0.35, (-9, 12), (14, 6), (43, -34), (4, 0))),
        (0.14, poza((14, -26), -0.68, 0.35, (-12, 10), (15, 4), (43, -37), (4, 0))),
        (0.24, poza((7, -25), -0.15, 0.1, (6, 6), (12, 2), (17, -15), (0, 0))),
        (0.38, GARDA),
    ],
    "podbrodkowy": [
        (0.00, poza((5, -16), 0.55, -0.1, (2, 17), (10, 2), (14, 0), (-10, 0))),
        (0.06, poza((12, -28), 0.05, -0.3, (18, -15), (-4, 12), (15, 0), (-1, -1))),
        (0.17, poza((12, -30), -0.18, -0.35, (9, -22), (-9, 12), (13, -3), (3, -1))),
        (0.40, GARDA),
    ],
    "obrotowy": [
        (0.00, poza((4, -25), 0.10, 0, (10, 4), (8, 6), (0, 0), (10, -18))),
        (0.05, poza((14, -27), -0.75, 0.4, (-12, 8), (13, 8), (4, 0), (43, -38))),
        (0.15, poza((13, -27), -0.60, 0.3, (-14, 3), (15, 3), (4, 0), (41, -28))),
        (0.30, poza((5, -20), 0.20, 0, (14, 5), (-14, 5), (5, 0), (-10, -4))),
        (0.44, GARDA),
    ],
    "z rozbiegu": [
        (0.00, poza((0, -26), 0.20, 0, (10, 2), (-10, 4), (12, -17), (-8, -3))),
        (0.05, poza((11, -26), -0.70, 0.4, (-14, 2), (12, 6), (40, -24), (4, -14))),
        (0.22, poza((10, -24), -0.65, 0.4, (-15, -2), (13, 4), (39, -22), (4, -11))),
        (0.38, poza((0, -24), 0.25, 0, (12, 2), (-10, 6), (14, -3), (-10, 0))),
    ],
    "z wyskoku": [
        (0.00, poza((0, -30), 0.10, 0, (10, 0), (-8, 4), (10, -22), (-4, -12))),
        (0.05, poza((10, -31), -0.75, 0.45, (-15, 0), (12, 7), (39, -24), (3, -20))),
        (0.22, poza((9, -30), -0.65, 0.4, (-16, -4), (13, 4), (38, -20), (2, -18))),
        (0.38, SZCZYT),
    ],
    "salto": [
        (0.00, poza((3, -30), 0.10, 0, (12, 2), (-10, 2), (12, -26), (0, -14))),
        (0.05, poza((9, -31), -0.35, 0.2, (-14, 4), (12, 8), (36, -40), (0, -18))),
        (0.26, poza((2, -30), 0.45, 0.2, (9, 12), (8, 12), (18, -12), (5, -16))),
        (0.40, SZCZYT),
    ],
    "z kucek": [
        (0.00, poza((-8, -9), 1.00, -0.9, (3, 4), (9, 6), (9, 0), (-10, 0))),
        (0.05, poza((0, -10), 1.20, -1.1, (24, -1), (2, 9), (17, 0), (-11, 0))),
        (0.13, poza((1, -10), 1.22, -1.1, (24, 0), (1, 10), (17, 0), (-11, 0))),
        (0.32, KUCA),
    ],
    "podciecie": [
        (0.00, poza((-4, -9), 0.70, -0.6, (10, 8), (-4, 14), (4, -3), (-8, 0))),
        (0.05, poza((15, -10), -0.80, 0.6, (12, 2), (-13, 16), (43, -5), (12, 0))),
        (0.16, poza((14, -10), -0.75, 0.6, (14, 0), (-13, 16), (42, -3), (12, 0))),
        (0.38, KUCA),
    ],
}
SERIA_W_KUCKACH = ["z kucek", "podciecie"]
SERIA_STOJAC = ["prosty", "z tylu", "kopniak", "podbrodkowy", "obrotowy"]
SERIA_W_BIEGU = ["prosty", "z tylu", "z rozbiegu"]
SERIA_W_POWIETRZU = ["z wyskoku", "salto"]
MOCNE = {"podbrodkowy", "obrotowy", "z rozbiegu", "salto", "podciecie"}
KONIEC_CIOSU = {  # która kończyna uderza, od niej idzie smuga
    "prosty": S_DLON_P, "z tylu": S_DLON_L, "kopniak": S_STOPA_P,
    "podbrodkowy": S_DLON_P, "obrotowy": S_STOPA_L, "z rozbiegu": S_STOPA_P,
    "z wyskoku": S_STOPA_P, "salto": S_STOPA_P,
    "z kucek": S_DLON_P, "podciecie": S_STOPA_P,
}


def poza_ciosu(klucze, t):
    for (t1, a), (t2, b) in zip(klucze, klucze[1:]):
        if t < t2:
            return mieszaj_pozy(a, b, gladko((t - t1) / (t2 - t1)))
    return klucze[-1][1]


# Tor stopy w jednym cyklu: trzy pierwsze punkty to kontakt z podłożem.
CHOD_STOPA = [(11, 0), (0, 0), (-11, 0), (-12, -5), (-3, -7), (8, -4)]
BIEG_STOPA = [(15, 0), (0, 0), (-16, 0), (-24, -13), (-9, -21), (15, -14)]
CHOD_CYKL, BIEG_CYKL = 50.0, 135.0  # piksele drogi na dwa kroki


def cykl(tempo):
    return mieszaj(CHOD_CYKL, BIEG_CYKL, tempo)


def poza_biegu(faza, tempo):
    """Od chodu (tempo 0) do sprintu (1); faza zależy od drogi, więc stopy się nie ślizgają."""
    punkty = [
        (mieszaj(a[0], b[0], tempo), mieszaj(a[1], b[1], tempo))
        for a, b in zip(CHOD_STOPA, BIEG_STOPA)
    ]
    podpor = (punkty[0][0] - punkty[2][0]) / cykl(tempo)
    reszta = 1 - podpor
    czasy = [0, podpor / 2, podpor] + [podpor + reszta * c for c in (0.22, 0.5, 0.78)]
    klucze = [(t, *p) for t, p in zip(czasy, punkty)]

    def stopa(u):
        x, y = krzywa(klucze, u % 1)
        return x, min(y, 0)

    def dlon(u):
        c = math.cos(TAU * u)
        w = (1 + c) / 2
        x = mieszaj(mieszaj(-7, 8, w), mieszaj(-14, 14, w), tempo)
        y = mieszaj(20, mieszaj(9, -2, w), tempo) + 5 * tempo * (1 - c * c)
        return x, y

    kolysanie = math.cos(2 * TAU * (faza - podpor / 2))
    return poza(
        (0, mieszaj(-26.3, -24.5, tempo) + mieszaj(0.6, 2.2, tempo) * kolysanie),
        mieszaj(0.06, 0.38, tempo) + 0.03 * kolysanie,
        mieszaj(0, -0.22, tempo),
        dlon(faza + 0.5), dlon(faza), stopa(faza), stopa(faza + 0.5),
    )


# --- Broń w ręce -----------------------------------------------------------
# Ta sama lista stawów co w pozie, a na końcu 13. liczba: kąt broni względem ciała
# (0 = przed siebie, ujemny = czubkiem w górę).

KAT_BRONI = 12

# Gdzie trzymana jest broń w spoczynku: dłoń P względem barków i kąt broni.
TRZYMANIE = {
    MIECZ: {
        "stoi": (11, 7, -0.95), "bieg": (4, 10, -2.35), "powietrze": (14, -4, -1.25),
        "kuca": (13, 3, -0.55), "wygrana": (7, -22, -1.5),
    },
    WLOCZNIA: {
        "stoi": (11, 9, -0.5), "bieg": (10, 10, -0.2), "powietrze": (13, 2, -0.55),
        "kuca": (13, 3, -0.3), "wygrana": (9, -18, -1.45),
    },
    PISTOLET: {
        "stoi": (17, 3, 0.1), "bieg": (15, 3, -0.15), "powietrze": (19, 0, 0.0),
        "kuca": (15, 0, -0.05), "wygrana": (7, -22, -1.5),
    },
    # Rura leży na ramieniu, druga dłoń podpiera ją z przodu.
    BAZOOKA: {
        "stoi": (8, 6, -0.12), "bieg": (7, 7, -0.2), "powietrze": (9, 5, -0.25),
        "kuca": (8, 5, -0.08), "wygrana": (8, -12, -1.1),
    },
}
CHWYT_WLOCZNI = 12  # druga dłoń trzyma drzewce tyle za pierwszą
WYPAD = poza((4, -22), 0.32, -0.2, (0, 0), (-9, 8), (17, 0), (-13, 0))
STRZAL = poza((-1, -23.5), 0.05, 0, (0, 0), (0, 0), (12, 0), (-12, 0))
ODRZUT_BAZOOKI = poza((-9, -21), -0.38, 0.1, (0, 0), (0, 0), (14, 0), (-19, 0))
PRZELADOWANIE = 0.7  # po takim czasie od strzału w lufie widać następną rakietę
TYL_BAZOOKI = -30
DOLOT = 0.035  # tyle po zamachu broń jest już w pełnym zasięgu


def barki(p):
    return p[0] + TULOW * math.sin(p[2]), p[1] - TULOW * math.cos(p[2])


def czas_uderzenia(rodzaj):
    return RODZAJE[rodzaj].zamach + DOLOT


def czas_calego_ataku(rodzaj):
    r = RODZAJE[rodzaj]
    return r.zamach + r.cios + r.powrot


def ruch_broni(rodzaj, z_dolu, t, spoczynek, zasieg, nisko=False):
    """Dłoń i kąt broni w chwili t ataku.

    zasieg to dłoń, przy której koniec poziomej broni jest dokładnie tam,
    gdzie bronie.py szuka trafienia.
    """
    r = RODZAJE[rodzaj]
    zx, zy = zasieg
    koniec = czas_calego_ataku(rodzaj)
    if rodzaj == PISTOLET:
        klucze = [(0, (zx, zy, 0)), (0.045, (zx - 7, zy - 5, -0.6)),
                  (0.16, (zx - 2, zy - 1, -0.1)), (koniec, spoczynek)]
    elif rodzaj == BAZOOKA:
        klucze = [(0, (zx, zy, 0)), (0.06, (zx - 14, zy - 4, -0.42)),
                  (0.2, (zx - 11, zy - 2, -0.3)), (0.5, (zx - 2, zy + 1, 0.08)),
                  (koniec, spoczynek)]
    elif rodzaj == WLOCZNIA:
        klucze = [(0, spoczynek), (r.zamach, (-5, zy, 0)), (r.zamach + DOLOT, (zx, zy, 0)),
                  (r.zamach + r.cios, (zx, zy, 0)), (koniec, spoczynek)]
    else:
        k = -1 if z_dolu else 1
        klucze = [(0, spoczynek), (r.zamach, (-6, zy - 13 * k, -2.3 * k)),
                  (r.zamach + DOLOT, (zx, zy, 0)),
                  (r.zamach + r.cios, (zx - 5, zy + (2 if nisko else 9) * k, (0.3 if nisko else 0.9) * k)), (koniec, spoczynek)]
    for (t1, a), (t2, b) in zip(klucze, klucze[1:]):
        if t < t2:
            return mieszaj_pozy(a, b, gladko((t - t1) / (t2 - t1)))
    return list(spoczynek)


class Upuszczona:
    """Broń, która wypadła z ręki: spada, odbija się i ciemnieje. Nie da się jej podnieść."""

    ZYCIE = 1.3

    def __init__(self, rodzaj, x, y, kat, vx, vy):
        self.rodzaj, self.x, self.y, self.kat = rodzaj, x, y, kat
        self.vx, self.vy = vx, vy
        self.obrot = 9 if vx > 0 else -9
        self.wiek = 0.0

    def krok(self, przeszkody):
        self.wiek += KROK
        self.vy = min(self.vy + 1700 * KROK, 900)
        for os_x in (True, False):
            stare = self.x, self.y
            if os_x:
                self.x += self.vx * KROK
            else:
                self.y += self.vy * KROK
            miejsce = pygame.FRect(self.x - 3, self.y - 3, 6, 6)
            if any(koliduje(miejsce, p) for p in przeszkody):
                self.x, self.y = stare
                if os_x:
                    self.vx *= -0.3
                else:
                    self.vy *= -0.3
                    self.vx *= 0.6
                    self.obrot *= 0.5
        self.kat += self.obrot * KROK
        self.x %= SZEROKOSC
        self.y %= WYSOKOSC

    def rysuj(self, ekran):
        jasnosc = 0.6 * (1 - self.wiek / self.ZYCIE)
        if jasnosc > 0.05:
            wklej_bron(ekran, self.rodzaj, self.x, self.y, self.kat, 1.0, jasnosc)


def szkielet(p, obrot=0.0, srodek=-28.0, bok=1.0):
    """Zamienia pozę na położenia stawów; bok od -1 do 1 to zwrot postaci."""
    biodra = (p[0], p[1])
    st, ct = math.sin(p[2]), math.cos(p[2])
    barki = (biodra[0] + TULOW * st, biodra[1] - TULOW * ct)
    kg = p[2] + p[3]
    glowa = (barki[0] + SZYJA * math.sin(kg), barki[1] - SZYJA * math.cos(kg))
    lp, dp = konczyna(barki, (barki[0] + p[4], barki[1] + p[5]), REKA, -1)
    ll, dl = konczyna(barki, (barki[0] + p[6], barki[1] + p[7]), REKA, -1)
    kp, sp = konczyna(biodra, (p[8], p[9]), NOGA, 1)
    kl, sl = konczyna(biodra, (p[10], p[11]), NOGA, 1)
    stawy = [glowa, barki, biodra, lp, dp, ll, dl, kp, sp, kl, sl]
    if obrot:
        c, s = math.cos(obrot), math.sin(obrot)
        stawy = [
            (x * c - (y - srodek) * s, srodek + x * s + (y - srodek) * c)
            for x, y in stawy
        ]
    # W połowie zwrotu widać postać od przodu: ręce i nogi rozchodzą się na boki.
    przod = math.sqrt(max(0.0, 1 - bok * bok))
    rozstaw = (0, 0, 0, 5, 6, -5, -6, 3, 4, -3, -4)
    return [(x * bok + r * przod, y) for (x, y), r in zip(stawy, rozstaw)]


# --- Stopy na skosach i kołach ---------------------------------------------

GLEBOKOSC_STOPY = 16  # niżej noga już nie sięga


def powierzchnia(przeszkody, x, y):
    """O ile poniżej y jest podłoże pod punktem x; None, gdy w zasięgu nogi go nie ma."""
    najwyzej = None
    for p in przeszkody:
        if zwykly(p):
            if not p.left <= x <= p.right:
                continue
            gora = p.top
        else:
            zakres = zakres_y(p, x - 1, x + 1)
            if zakres is None:
                continue
            gora = zakres[0]
        if -4 <= gora - y <= GLEBOKOSC_STOPY and (najwyzej is None or gora < najwyzej):
            najwyzej = gora
    return None if najwyzej is None else max(0.0, najwyzej - y)


# --- Animator --------------------------------------------------------------

class Animator:
    def __init__(self, efekty):
        self.efekty = efekty
        self.resetuj(None)

    def resetuj(self, g):
        zwrot = g.zwrot if g else 1
        self.czas = random.random() * 5
        self.stan = "stoi"
        self.wynik = [*STOI, 0.0]
        self.predkosci = [0.0] * 13
        self.roznica = [0.0] * 13  # zanikająca różnica po zmianie ruchu
        self.roznica_v = [0.0] * 13
        self.sztywnosc = 22.0
        self.kat_boku = 0.0 if zwrot > 0 else math.pi
        self.faza = self.tempo = 0.0
        self.garda = 0.0
        self.od_walki = 9.0
        self.czas_biegu = 0.0
        self.hamuje = self.laduje = self.przewrot = 0.0
        self.przysiad = self.przysiad_v = 0.0
        self.luzy = [0.0, 0.0]  # o ile opuścić każdą stopę do podłoża
        self.salto = None  # (postęp, czas trwania, kierunek)
        self.nr_salta = 0
        self.obrot = self.obrot_reszta = 0.0
        self.rodzaj_obrotu = None
        self.srodek_obrotu, self.podniesienie = -30.0, 0.0
        self.cios = None
        self.czas_ciosu = 0.0
        self.nr_ciosu = -1
        self.od_poczatku_ciosu = 9.0
        self.oberwal, self.nr_trafienia = 0.0, 0
        self.oberwal_poza = OBERWAL_W_TYL
        self.oberwie_mocno = False
        self.wygral = False
        self.cialo = None  # bezwładne ciało po przegranej
        self.smuga = []
        self.drzenie = 0.0
        self.p_droga = g.droga if g else 0.0
        self.p_vy = 0.0
        self.p_ziemia = True
        self.p_od_ciosu = g.od_ciosu if g else 1.0
        self.p_zycie = g.zycie if g else 100
        self.baza = self.p_baza = g.cialo.midbottom if g else (0, 0)
        self.stawy = szkielet(self.wynik, bok=zwrot)
        self.p_stawy = self.stawy
        self.bron = None  # Trzymana z bronie.py; gra ustawia to przed każdym krokiem
        self.rodzaj_broni = None  # co widać w ręce albo czym kończy się atak
        self.czas_ataku = None
        self.p_faza = None  # czas ataku według zasad, bez zatrzymań
        self.nr_ataku = 0
        self.nr_podmuchu = 0
        self.z_dolu = False  # cięcia mieczem idą na przemian z góry i z dołu
        self.pekla = False  # zużyta w trakcie ciosu, ruch jeszcze się kończy
        self.widac_bron = False
        self.wyciagniecie = 1.0  # broń po podniesieniu szybko rośnie w dłoni
        self.wysokosc_licznika = 64.0
        self.upuszczona = None
        self.smuga_broni = []
        self.kat_broni = self.p_kat_broni = 0.0
        self.bok = self.p_bok = float(zwrot)

    def _czubek(self, od_uchwytu):
        """Punkt na broni w tym samym układzie co stawy."""
        x, y = self.stawy[S_DLON_P]
        return (x + od_uchwytu * math.cos(self.kat_broni) * self.bok,
                y + od_uchwytu * math.sin(self.kat_broni))

    def _podmuch(self):
        """Ogień i dym z tyłu bazooki w chwili strzału."""
        kat, losuj = self.kat_broni, random.uniform
        c, s = math.cos(kat) * self.bok, math.sin(kat)
        os_y = OS_LUFY[BAZOOKA]
        x = self.baza[0] + self.stawy[S_DLON_P][0] + TYL_BAZOOKI * c - os_y * s * self.bok
        y = self.baza[1] + self.stawy[S_DLON_P][1] + TYL_BAZOOKI * s + os_y * math.cos(kat)
        strona = -1 if self.bok > 0 else 1
        for i in range(9):
            self.efekty.dym(
                x + strona * 3 * i, y + losuj(-3, 3), strona * losuj(60, 420), losuj(-50, 30),
                losuj(5, 10), losuj(0.3, 0.6))

    def _upusc_bron(self, vx, vy):
        if self.rodzaj_broni and self.widac_bron:
            x, y = self.stawy[S_DLON_P]
            kat = self.kat_broni if self.bok > 0 else math.pi - self.kat_broni
            self.upuszczona = Upuszczona(
                self.rodzaj_broni, self.baza[0] + x, self.baza[1] + y, kat, vx, vy)
        self._odloz_bron()

    def _odloz_bron(self):
        self.rodzaj_broni = self.czas_ataku = self.p_faza = None
        self.pekla = self.widac_bron = False

    def _sledz_bron(self, stop):
        """Uzgadnia broń w ręce i czas ataku z zasadami."""
        b = self.bron
        if b is None:
            if self.rodzaj_broni and not self.pekla:
                if self.rodzaj_broni in STRZELAJACE or self.czas_ataku is None:
                    self._upusc_bron(-60 * self.bok, -220)
                else:
                    self.pekla = True
            if self.pekla:
                self._posun_atak(self.czas_ataku + KROK, stop)
                if self.widac_bron and self.czas_ataku >= czas_uderzenia(self.rodzaj_broni):
                    self._rozprysnij()
                if self.czas_ataku >= czas_calego_ataku(self.rodzaj_broni):
                    self._odloz_bron()
            return
        if b.rodzaj != self.rodzaj_broni or self.pekla:
            self._odloz_bron()
            self.rodzaj_broni, self.widac_bron, self.wyciagniecie = b.rodzaj, True, 0.0
            self.cios = None
        nazwa, postep = b.faza()
        if nazwa == "spoczynek":
            self.czas_ataku = self.p_faza = None
            return
        r = RODZAJE[b.rodzaj]
        faza = {"zamach": 0, "cios": r.zamach, "powrot": r.zamach + r.cios}[nazwa]
        faza += postep * getattr(r, nazwa)
        if self.p_faza is None or faza < self.p_faza:
            self.nr_ataku += 1
            self.czas_ataku = faza
            self.od_walki = 0.0
            self.cios = self.salto = None
            self.hamuje = self.laduje = self.przewrot = 0.0
            self.smuga_broni = []
        else:
            self._posun_atak(max(faza, self.czas_ataku + KROK if stop else 0), stop)
        self.p_faza = faza

    def _posun_atak(self, t, stop):
        if stop:  # w czasie zatrzymania cios dolatuje do celu i tam czeka
            t = min(t, czas_uderzenia(self.rodzaj_broni))
        self.czas_ataku = max(self.czas_ataku, t)

    def _rozprysnij(self):
        """Broń pęka: odłamki lecą z całej jej długości."""
        dlugosc = DLUGOSC[self.rodzaj_broni]
        for i in range(9):
            x, y = self._czubek(dlugosc * (i / 8 * 1.3 - 0.3))
            self.efekty.odlamek(self.baza[0] + x, self.baza[1] + y, 1 if self.bok > 0 else -1)
        self.widac_bron = False

    def _z_bronia(self, g, stan, p):
        """Dokłada do ruchu ręce z bronią; zwraca (nazwa, poza z kątem broni)."""
        rodzaj = self.rodzaj_broni
        if rodzaj is None:
            return stan, [*p, 0.0]
        glowny = stan.split()[0]
        p = list(p)
        chwyty = TRZYMANIE[rodzaj]
        x, y, kat = chwyty.get(glowny, chwyty["powietrze"])
        if glowny in ("stoi", "kuca"):
            y += 0.8 * math.sin(self.czas * 4)
        elif glowny == "bieg":
            y += 2 * math.sin(2 * TAU * self.faza)
        if self.czas_ataku is not None:
            t, r = self.czas_ataku, RODZAJE[rodzaj]
            if not self.stan.startswith(f"atak {self.nr_ataku} "):
                # W kucki zawsze z góry, bo od dołu ostrze weszłoby w podłogę.
                self.z_dolu = self.nr_ataku % 2 == 1 and not g.kuca
            # Ciało pochyla się na cios i wraca razem z bronią.
            waga = 1 - gladko((t - r.zamach - r.cios) / r.powrot)
            if rodzaj == BAZOOKA:
                # Odrzut odchyla całe ciało do tyłu, potem powoli wraca do pionu.
                kop = gladko(t / 0.07) * (1 - gladko((t - 0.16) / 0.55))
                if glowny in ("stoi", "hamuje", "laduje"):
                    p = mieszaj_pozy(p, ODRZUT_BAZOOKI, kop)
                else:
                    p[2] -= 0.4 * kop
            elif glowny in ("stoi", "hamuje", "laduje"):
                p = mieszaj_pozy(p, STRZAL if rodzaj == PISTOLET else WYPAD, waga)
            elif glowny != "kuca":
                p[2] = mieszaj(p[2], max(p[2], 0.3), waga)
            bx, by = barki(p)
            wys = WYSOKOSC_ATAKU_KUCAJAC if g.kuca else WYSOKOSC_ATAKU
            zasieg = (SIEGA[rodzaj] - DLUGOSC[rodzaj] - bx,
                      wys - g.cialo.h - by - max(self.luzy) - OS_LUFY.get(rodzaj, 0))
            x, y, kat = ruch_broni(
                rodzaj, self.z_dolu, t, (x, y, kat), zasieg, nisko=g.kuca)
            # Od wysokości ciała zależy cel ciosu, więc jej zmiana to też nowy ruch.
            stan = f"atak {self.nr_ataku} {stan}" + (" nisko" if g.kuca else "")
            if rodzaj == PISTOLET:  # druga dłoń podtrzymuje pistolet
                p[6], p[7] = mieszaj(p[6], x - 3, waga), mieszaj(p[7], y + 4, waga)
        elif glowny in ("oberwal", "salto", "przewrot", "sciana"):
            x, y = p[4], p[5]
            stan = f"{stan} {rodzaj}"
        else:
            stan = f"{stan} {rodzaj}"
        p[4], p[5] = x, y
        if rodzaj == WLOCZNIA and glowny not in ("sciana", "wygrana"):
            p[6] = x - CHWYT_WLOCZNI * math.cos(kat)
            p[7] = y - CHWYT_WLOCZNI * math.sin(kat)
        elif rodzaj == BAZOOKA and glowny != "sciana":
            c, s = math.cos(kat), math.sin(kat)
            p[6], p[7] = x + 9 * c + 3 * s, y + 9 * s - 3 * c
        return stan, [*p, kat]

    def mocny_cios(self):
        return self.cios in MOCNE

    def _zacznij_cios(self, g):
        self.nr_ciosu = self.nr_ciosu + 1 if self.od_poczatku_ciosu < OKNO_KOMBO else 0
        if not g.na_ziemi:
            seria = SERIA_W_POWIETRZU
        elif g.kuca:
            seria = SERIA_W_KUCKACH
        elif abs(g.vx) > 0.4 * PREDKOSC:
            seria = SERIA_W_BIEGU
        else:
            seria = SERIA_STOJAC
        self.cios = seria[self.nr_ciosu % len(seria)]
        self.czas_ciosu = self.od_poczatku_ciosu = self.od_walki = 0.0
        self.oberwal = self.hamuje = self.laduje = self.przewrot = 0.0
        self.salto = None
        self.smuga = []

    def _zauwaz_zdarzenia(self, g):
        """Wykrywa skok, lądowanie, trafienie i hamowanie po zmianach stanu gracza."""
        x, y = g.cialo.midbottom
        if g.zycie < self.p_zycie:
            w_tyl = (g.odrzut or -g.zwrot) * g.zwrot < 0
            wybuch = abs(g.odrzut) > 400 and self.efekty.niedawny_wybuch(x, y - g.cialo.h / 2)
            if wybuch:
                self.oberwal_poza, self.oberwal = OBERWAL_MOCNO, 0.6
            elif self.oberwie_mocno and w_tyl:
                self.oberwal_poza, self.oberwal = OBERWAL_MOCNO, 0.42
            else:
                self.oberwal_poza = OBERWAL_W_TYL if w_tyl else OBERWAL_W_PRZOD
                self.oberwal = 0.3
            self.nr_trafienia += 1
            self.cios = self.salto = None
            self.od_walki = self.hamuje = self.laduje = self.przewrot = 0.0
            if wybuch:
                self.salto = [0.0, 0.55, -1 if w_tyl else 1]  # koziołkuje w powietrzu
            if g.zycie <= 0:
                self._upusc_bron(g.odrzut * 0.6, -380)
                sx, sy = g.cialo.midbottom
                vx, vy = g.odrzut * 1.15, -430 if self.oberwie_mocno else -330
                if wybuch:
                    vx, vy = math.copysign(800, g.odrzut), 500 if g.vy > 200 else -680
                self.cialo = BezwladneCialo([(sx + a, sy + b) for a, b in self.stawy], vx, vy)
        self.oberwie_mocno = False

        wyskok = -0.9 * PREDKOSC_SKOKU
        if g.vy < wyskok <= self.p_vy:
            self.stan = "wyskok"  # odbicie w powietrzu też zaczyna nowy, płynny ruch
            od_sciany = abs(g.odrzut) > 300 and not self.p_ziemia
            self.hamuje = self.laduje = self.przewrot = self.oberwal = 0.0
            self.przysiad = self.przysiad_v = 0.0
            if od_sciany:
                if self.czas_ataku is None:
                    self.salto = [-0.2, 0.5, 1]  # najpierw odwraca się od ściany
                self.efekty.pyl(x - g.zwrot * 14, y - 20, 6, g.zwrot)
            else:
                if self.tempo > 0.7 and self.czas_ataku is None:
                    # Co drugi skok z rozbiegu to salto.
                    self.nr_salta += 1
                    if self.nr_salta % 2 == 0:
                        self.salto = [-0.12, 0.52, 1]
                self.efekty.pyl(x, y, 5)
        if g.na_ziemi and not self.p_ziemia:
            sila = self.p_vy
            self.salto = None
            if self.cios in SERIA_W_POWIETRZU:
                self.cios = None
            if sila > 250:
                self.efekty.pyl(x, y, int(sila / 110))
                if sila > 800 and abs(g.vx) > 0.6 * PREDKOSC and not (
                    self.oberwal or self.rodzaj_broni in (MIECZ, WLOCZNIA)  # długa zawadza
                ):
                    self.przewrot = 0.42
                elif sila > 880 and not g.vx:
                    self.laduje = 0.4
                else:
                    self.przysiad_v = sila * 0.42
        biegnie = g.na_ziemi and abs(g.vx) > 0.6 * PREDKOSC and not g.odrzut
        if g.na_ziemi and not g.vx and self.czas_biegu > 0.2 and not self.cios and not g.kuca:
            self.hamuje = 0.24
            self.efekty.pyl(x + g.zwrot * 12, y, 5, g.zwrot)
        self.czas_biegu = self.czas_biegu + KROK if biegnie else 0.0
        self.p_vy, self.p_ziemia, self.p_zycie = g.vy, g.na_ziemi, g.zycie

    def _cel(self, g, przy_scianie):
        """Wybiera ruch i zwraca (nazwa, poza)."""
        if g.na_ziemi:
            if g.kuca:
                p = list(KUCA)
                if g.vx and not g.odrzut:
                    kroki = poza_biegu(self.faza, self.tempo)
                    for i in (8, 9, 10, 11):
                        p[i] = kroki[i] * 0.8
                    p[1] += math.sin(2 * TAU * self.faza)
                else:
                    p[1] += 0.5 * math.sin(self.czas * 5)
                nogi = ("kuca w ruchu" if g.vx and not g.odrzut else "kuca"), p
            elif abs(g.vx) > 15 and not g.odrzut:
                nogi = "bieg", poza_biegu(self.faza, self.tempo)
            elif self.wygral:
                p = list(WYGRANA)
                rytm = math.sin(self.czas * 9)
                p[1] += 2.5 * max(0, rytm)
                p[5] += 3 * rytm
                p[7] += 3 * rytm
                nogi = "wygrana", p
            else:
                p = mieszaj_pozy(STOI, GARDA, gladko(self.garda))
                oddech = math.sin(self.czas * mieszaj(2.2, 7.5, self.garda))
                p[1] += mieszaj(0.5, 0.9, self.garda) * oddech
                p[2] += 0.015 * oddech
                p[5] += 0.8 * oddech
                p[7] -= 0.8 * oddech
                nogi = "stoi", p
        elif przy_scianie:
            nogi = "sciana", SCIANA
        else:
            a = ogranicz(g.vy / PREDKOSC_SKOKU, -1, 1)
            if a < 0:
                start = mieszaj_pozy(WZLOT, WZLOT_BIEG, self.tempo)
                p = mieszaj_pozy(SZCZYT, start, gladko(-a))
            else:
                p = mieszaj_pozy(SZCZYT, SPADA, gladko(a))
                for i, przes in ((4, 0), (5, 1.6), (6, 2.5), (7, 4.1), (8, 1), (10, 3.6)):
                    p[i] += 2.5 * a * math.sin(self.czas * 13 + przes)
            nogi = "powietrze", p

        if self.oberwal > 0:
            u = gladko(self.oberwal / 0.16)
            return f"oberwal {self.nr_trafienia} {nogi[0]}", mieszaj_pozy(nogi[1], self.oberwal_poza, u)
        if self.cios:
            p = poza_ciosu(CIOSY[self.cios], self.czas_ciosu)
            if nogi[0] == "bieg" and self.cios in ("prosty", "z tylu"):
                # W biegu uderza tylko góra ciała, nogi biegną dalej.
                p = nogi[1][:2] + p[2:8] + nogi[1][8:]
                return f"cios {self.nr_ciosu} w biegu", p
            return f"cios {self.nr_ciosu}", p
        if self.salto and self.salto[0] > 0:
            zwiniecie = math.sin(math.pi * self.salto[0]) ** 0.6
            kulka = [*KULKA]
            for i in (1, 9, 11):
                kulka[i] -= 17
            return f"salto {nogi[0]}", mieszaj_pozy(nogi[1], kulka, zwiniecie)
        if self.przewrot > 0:
            return "przewrot", KULKA
        if self.laduje > 0:
            return "laduje", LADUJE
        if self.hamuje > 0 and nogi[0] == "stoi":
            return "hamuje", HAMUJE
        return nogi

    def krok(self, g, przeszkody=(), blisko=False, stop=False):
        """Jeden krok animacji. stop = zatrzymanie na trafieniu: rusza się tylko bijący."""
        self.p_baza, self.p_stawy = self.baza, self.stawy
        self.p_kat_broni, self.p_bok = self.kat_broni, self.bok
        if self.upuszczona:
            self.upuszczona.krok(przeszkody)
            if self.upuszczona.wiek > Upuszczona.ZYCIE:
                self.upuszczona = None
        if self.cialo:
            self.cialo.krok(przeszkody)
            self.baza = self.cialo.biodra()
            bx, by = self.baza
            self.stawy = [(p[0] - bx, p[1] - by) for p in self.cialo.punkty]
            self.smuga = []
            return
        self.baza = g.cialo.midbottom
        nowy_cios = g.od_ciosu < self.p_od_ciosu
        self.p_od_ciosu = g.od_ciosu
        self.od_poczatku_ciosu += KROK
        self._sledz_bron(stop)
        if nowy_cios and not self.bron:
            self._odloz_bron()
            self._zacznij_cios(g)
        if stop:
            if not self.cios and self.czas_ataku is None:
                self.drzenie = 2.5
                return
        else:
            self._zauwaz_zdarzenia(g)
            if self.cialo:
                return
        self.drzenie = 0.0

        self.czas += KROK
        self.od_walki += KROK
        zwrot = self.bron.zwrot(g) if self.bron else g.zwrot
        self.wyciagniecie = min(1.0, self.wyciagniecie + KROK / 0.12)
        self.wysokosc_licznika += (g.cialo.h - self.wysokosc_licznika) * 0.15
        droga, self.p_droga = g.droga - self.p_droga, g.droga
        szybkosc = ogranicz(abs(g.vx) / PREDKOSC, 0, 1)
        if g.na_ziemi:
            self.tempo += (szybkosc - self.tempo) * (1 - math.exp(-KROK * 13))
            if g.vx * zwrot < 0:
                droga = -droga  # w trakcie ataku bronią można biec tyłem
            self.faza = (self.faza + droga / cykl(self.tempo)) % 1
        chce_gardy = 1.0 if blisko or self.od_walki < 2.5 else 0.0
        self.garda += ogranicz(chce_gardy - self.garda, -KROK * 3, KROK * 6)
        for nazwa in ("oberwal", "hamuje", "laduje", "przewrot"):
            setattr(self, nazwa, max(0.0, getattr(self, nazwa) - KROK))
        if (g.vx and g.na_ziemi) or g.kuca:
            self.laduje = 0.0
        if self.cios:
            self.czas_ciosu += KROK
            if self.czas_ciosu > CIOSY[self.cios][-1][0]:
                self.cios = None

        # Zwrot: postać obraca się przez widok od przodu, zamiast przeskakiwać.
        cel_kata = 0.0 if zwrot > 0 else math.pi
        tempo_zwrotu = KROK * (55 if self.cios or self.czas_ataku is not None else 26)
        self.kat_boku += ogranicz(cel_kata - self.kat_boku, -tempo_zwrotu, tempo_zwrotu)

        przy_scianie = (
            not g.na_ziemi and g.vx * g.zwrot > 0 and g.vy > -500
            and g.sciana(przeszkody) == g.zwrot
        )
        if przy_scianie and g.vy > 150 and random.random() < 0.12:
            self.efekty.pyl(self.baza[0] + g.zwrot * 14, self.baza[1] - 8, 1)
        stan, cel = self._z_bronia(g, *self._cel(g, przy_scianie))
        if stan != self.stan:
            # Nowy ruch zaczyna się dokładnie tam, gdzie skończył poprzedni,
            # z tą samą prędkością kończyn; różnica płynnie zanika.
            self.roznica = [a - b for a, b in zip(self.wynik, cel)]
            self.roznica_v = [ogranicz(v, -350, 350) for v in self.predkosci]
            ten_sam_atak = stan.startswith("atak") and stan.split()[:2] == self.stan.split()[:2]
            self.sztywnosc = (
                45.0 if ten_sam_atak else  # np. wstanie z kucków w trakcie ciosu
                110.0 if stan.startswith("atak") and self.rodzaj_broni in STRZELAJACE
                else 75.0 if stan.startswith(("cios", "atak")) else 45.0 if stan.startswith("oberwal")
                else 32.0 if stan.split()[0] in ("powietrze", "przewrot", "laduje", "kuca") else 20.0
            )
            self.stan = stan
        w, e = self.sztywnosc, math.exp(-self.sztywnosc * KROK)
        nowy = []
        for i, wartosc in enumerate(cel):
            c = self.roznica_v[i] + w * self.roznica[i]
            self.roznica[i] = (self.roznica[i] + c * KROK) * e
            self.roznica_v[i] = (self.roznica_v[i] - w * c * KROK) * e
            nowy.append(wartosc + self.roznica[i])
        self.predkosci = [(a - b) / KROK for a, b in zip(nowy, self.wynik)]
        self.wynik = nowy

        # Ugięcie kolan po lądowaniu: sprężyna z lekkim odbiciem.
        self.przysiad_v += (-420 * self.przysiad - 30 * self.przysiad_v) * KROK
        self.przysiad = ogranicz(self.przysiad + self.przysiad_v * KROK, -3, 14)
        p = list(nowy)
        if g.na_ziemi and self.przysiad:
            p[1] += self.przysiad
            p[2] += 0.04 * self.przysiad
            p[3] -= 0.03 * self.przysiad
            p[5] -= 0.7 * self.przysiad
            p[7] -= 0.7 * self.przysiad

        bok = math.cos(self.kat_boku)
        if self.cios == "obrotowy" and self.czas_ciosu > 0.15:
            bok *= math.cos(TAU * gladko((self.czas_ciosu - 0.15) / 0.25))
        self.stawy = szkielet(p, self._krok_obrotu(), self.srodek_obrotu, bok)
        self.srodek_obrotu += ((-14 if self.przewrot else -30) - self.srodek_obrotu) * 0.15
        nizej = 0.0
        if g.na_ziemi:
            # Przy przewrocie i pochyleniu nic nie wchodzi w podłogę.
            nizej = max(max(y for _, y in self.stawy), self.stawy[S_GLOWA][1] + GLOWA, 0)
        self.podniesienie += (nizej - self.podniesienie) * 0.35
        self._dopasuj_luzy(g, p, bok, przeszkody)
        if any(self.luzy) and not self.obrot:
            prawy, lewy = self.luzy
            p = list(p)
            p[1] += max(prawy, lewy)  # biodra w dół, noga wyżej na skosie się ugina
            p[9] += prawy
            p[11] += lewy
            self.stawy = szkielet(p, bok=bok)
        self.stawy = [(x, y - self.podniesienie) for x, y in self.stawy]
        self.bok = bok
        self.kat_broni = nowy[KAT_BRONI] + self.obrot
        self._krok_smugi_broni()
        if (self.rodzaj_broni == BAZOOKA and self.czas_ataku is not None
                and self.nr_podmuchu != self.nr_ataku):
            self.nr_podmuchu = self.nr_ataku
            self._podmuch()
        if self.cios and self.czas_ciosu < 0.2:
            self.smuga.append(self.stawy[KONIEC_CIOSU[self.cios]])
            self.smuga = self.smuga[-9:]
        elif self.smuga:
            self.smuga.pop(0)

    def _krok_smugi_broni(self):
        r = RODZAJE.get(self.rodzaj_broni)
        if (self.rodzaj_broni == MIECZ and self.widac_bron and self.czas_ataku is not None
                and r.zamach * 0.8 < self.czas_ataku < r.zamach + r.cios):
            self.smuga_broni.append((self._czubek(12), self._czubek(DLUGOSC[MIECZ])))
            self.smuga_broni = self.smuga_broni[-8:]
        elif self.smuga_broni:
            self.smuga_broni.pop(0)

    def _dopasuj_luzy(self, g, p, bok, przeszkody):
        """Na skosie i kole prostokąt postaci dotyka tylko rogiem; stopy sięgają niżej."""
        cele = [0.0, 0.0]
        x, y = g.cialo.midbottom
        na_figurze = g.na_ziemi and any(
            not zwykly(f) and koliduje(g.cialo.move(0, 1), f) for f in przeszkody
        )
        if na_figurze:
            for i, nr in enumerate((8, 10)):
                if p[nr + 1] > -3:  # tylko stopa stojąca na ziemi
                    cele[i] = powierzchnia(przeszkody, x + p[nr] * bok, y) or 0.0
        self.luzy = [a + (c - a) * 0.35 for a, c in zip(self.luzy, cele)]
        self.luzy = [a if a > 0.05 else 0.0 for a in self.luzy]

    def _krok_obrotu(self):
        """Obrót całego ciała; przerwany domyka się krótszą drogą, bez przeskoku."""
        rodzaj, cel = None, 0.0
        if self.salto:
            self.salto[0] += KROK / self.salto[1]
            u, _, kierunek = self.salto
            rodzaj, cel = id(self.salto), kierunek * TAU * gladko(u)
            if u >= 1:
                self.salto = None
        elif self.przewrot > 0:
            rodzaj, cel = "przewrot", TAU * (1 - self.przewrot / 0.42)
        elif self.cios == "salto":
            rodzaj, cel = "cios", TAU * gladko((self.czas_ciosu - 0.03) / 0.34)
        elif self.oberwal > 0 and self.oberwal_poza is OBERWAL_MOCNO:
            u = ogranicz((1 - self.oberwal / 0.42) * 1.15, 0, 1)
            rodzaj, cel = "oberwal", -1.1 * math.sin(math.pi * u)
        if rodzaj != self.rodzaj_obrotu:
            self.rodzaj_obrotu = rodzaj
            self.obrot_reszta = (self.obrot - cel + math.pi) % TAU - math.pi
        self.obrot_reszta *= math.exp(-KROK * 18)
        if abs(self.obrot_reszta) < 0.002:
            self.obrot_reszta = 0.0
        self.obrot = cel + self.obrot_reszta
        return self.obrot


# --- Bezwładne ciało -------------------------------------------------------

class BezwladneCialo:
    """Pokonany patyczak: stawy połączone kośćmi, które spadają i obijają się o platformy."""

    KOSCI = [
        (S_BARKI, S_BIODRA, TULOW), (S_BARKI, S_GLOWA, SZYJA),
        (S_BARKI, S_LOKIEC_P, REKA), (S_LOKIEC_P, S_DLON_P, REKA),
        (S_BARKI, S_LOKIEC_L, REKA), (S_LOKIEC_L, S_DLON_L, REKA),
        (S_BIODRA, S_KOLANO_P, NOGA), (S_KOLANO_P, S_STOPA_P, NOGA),
        (S_BIODRA, S_KOLANO_L, NOGA), (S_KOLANO_L, S_STOPA_L, NOGA),
    ]

    def __init__(self, punkty, vx, vy):
        self.punkty = [list(p) for p in punkty]
        dol = max(y for _, y in punkty)
        self.poprzednie = []
        for x, y in punkty:
            # Góra ciała leci szybciej niż stopy, więc ciało się przewraca.
            sila = 0.55 + 0.75 * (dol - y) / 64
            self.poprzednie.append([x - vx * sila * KROK, y - vy * KROK])

    def biodra(self):
        return tuple(self.punkty[S_BIODRA])

    def krok(self, przeszkody):
        for p, o in zip(self.punkty, self.poprzednie):
            vx, vy = (p[0] - o[0]) * 0.998, (p[1] - o[1]) * 0.998
            o[:] = p
            p[0] += ogranicz(vx, -8, 8)
            p[1] += ogranicz(vy + 1700 * KROK * KROK, -8, 8)
        x, y = self.punkty[S_BIODRA]
        okolica = pygame.Rect(int(x) - 80, int(y) - 80, 160, 160)
        bliskie = [r for r in przeszkody if okolica.colliderect(obwiednia(r))]
        for _ in range(5):
            for a, b, dlugosc in self.KOSCI:
                self._kosc(a, b, dlugosc, dlugosc)
            self._kosc(S_GLOWA, S_BIODRA, 24, 99)  # szyja i kręgosłup się nie składają
            for a, b in ((S_BIODRA, S_STOPA_P), (S_BIODRA, S_STOPA_L)):
                self._kosc(a, b, 11, 99)
            for i, p in enumerate(self.punkty):
                self._zderz(p, self.poprzednie[i], GLOWA if i == S_GLOWA else 2, bliskie)
        # Zawinięta plansza: całe ciało przechodzi na drugą stronę naraz.
        x, y = self.punkty[S_BIODRA]
        dx, dy = x % SZEROKOSC - x, y % WYSOKOSC - y
        if dx or dy:
            for p in self.punkty + self.poprzednie:
                p[0] += dx
                p[1] += dy

    def _kosc(self, a, b, najmniej, najwiecej):
        p, q = self.punkty[a], self.punkty[b]
        dx, dy = q[0] - p[0], q[1] - p[1]
        d = math.hypot(dx, dy) or 0.001
        k = (d - ogranicz(d, najmniej, najwiecej)) / d / 2
        p[0] += dx * k
        p[1] += dy * k
        q[0] -= dx * k
        q[1] -= dy * k

    @staticmethod
    def _zderz(p, o, r, przeszkody):
        for m in przeszkody:
            if not zwykly(m):
                wynik = wypchniecie(m, p[0], p[1], r)
                if wynik:
                    nx, ny, ile = wynik
                    p[0] += nx * ile
                    p[1] += ny * ile
                    if ny < -0.5:
                        o[0] += (p[0] - o[0]) * 0.07  # tarcie
                continue
            lewo, prawo = p[0] - (m.left - r), (m.right + r) - p[0]
            gora, dol = p[1] - (m.top - r), (m.bottom + r) - p[1]
            if min(lewo, prawo, gora, dol) <= 0:
                continue
            if min(gora, dol) <= min(lewo, prawo):
                p[1] += -gora if gora < dol else dol
                o[0] += (p[0] - o[0]) * 0.07  # tarcie
            else:
                p[0] += -lewo if lewo < prawo else prawo


# --- Efekty ----------------------------------------------------------------

# Kolejne barwy ognia: od rozgrzanego środka do gasnącego dymu.
OGIEN = [
    (255, 250, 205), (255, 225, 110), (255, 165, 40), (245, 95, 25), (150, 45, 25), (62, 56, 56),
]
BARWY_OGNIA = [
    tuple(round(mieszaj(a, b, j / 6)) for a, b in zip(OGIEN[i], OGIEN[i + 1]))
    for i in range(len(OGIEN) - 1) for j in range(6)
]


@lru_cache(maxsize=1024)
def _klab(promien, kolor, krycie):
    """Gładkie półprzezroczyste koło; te same rozmiary i barwy powtarzają się w wybuchach."""
    r = 3 * promien
    duzy = pygame.Surface((2 * r + 6, 2 * r + 6), pygame.SRCALPHA)
    duzy.fill((*kolor, 0))
    pygame.draw.circle(duzy, (*kolor, krycie), (r + 3, r + 3), r)
    return pygame.transform.smoothscale(duzy, (2 * promien + 2, 2 * promien + 2))


def rysuj_klab(ekran, x, y, promien, kolor, krycie):
    # Zaokrąglenia trzymają liczbę różnych obrazków w ryzach, więc rysowanie jest szybkie.
    promien = round(promien) if promien < 12 else 2 * round(promien / 2)
    promien, krycie = max(1, promien), 34 * round(krycie / 34)
    if krycie > 0:
        ekran.blit(_klab(promien, tuple(kolor), krycie), (x - promien - 1, y - promien - 1))


def szybko_potem_wolno(u):
    return 1 - (1 - ogranicz(u, 0, 1)) ** 3


class Wybuch:
    """Kula ognia, fala uderzeniowa, odłamki i dym. Po ZYCIE sekundach nic nie zostaje."""

    ZYCIE = 1.05
    CZAS_FALI = 0.17  # tyle fala biegnie od środka do granicy rażenia

    def __init__(self, x, y, promien):
        self.x, self.y, self.promien = x, y, promien
        self.wiek = 0.0
        losuj = random.uniform
        # [kąt, odległość, wielkość, opóźnienie]; odległość i wielkość w promieniach
        self.ogien = [
            [TAU * i / 13 + losuj(-0.2, 0.2), losuj(0.32, 0.6), losuj(0.2, 0.34), losuj(0, 0.06)]
            for i in range(13)
        ] + [[losuj(0, TAU), losuj(0, 0.2), losuj(0.36, 0.44), 0.0] for _ in range(4)]
        self.dym = [
            [losuj(0, TAU), losuj(0.15, 0.7), losuj(0.16, 0.3), losuj(0, 0.12)] for _ in range(11)
        ]
        # [kąt, prędkość, długość, życie]; lecą głównie w górę i na boki
        self.odlamki = [
            [losuj(-1.15 * math.pi, 0.15 * math.pi), losuj(330, 780), losuj(4, 9), losuj(0.45, 0.95)]
            for _ in range(16)
        ]
        self.iskry = [[losuj(0, TAU), losuj(500, 1100), losuj(0.14, 0.36)] for _ in range(22)]
        zasieg = 2.6 * promien
        ramka = pygame.Rect(x - zasieg, y - zasieg, 2 * zasieg, 2 * zasieg)
        plansza = pygame.Rect(0, 0, SZEROKOSC, WYSOKOSC)
        self.kopie = [d for d in PRZESUNIECIA if ramka.move(d).colliderect(plansza)]

    def odleglosc(self, x, y):
        dx, dy = abs(x - self.x) % SZEROKOSC, abs(y - self.y) % WYSOKOSC
        return math.hypot(min(dx, SZEROKOSC - dx), min(dy, WYSOKOSC - dy))

    def rysuj(self, ekran):
        for dx, dy in self.kopie:
            self._rysuj(ekran, self.x + dx, self.y + dy)

    def _rysuj(self, ekran, x, y):
        t, r = self.wiek, self.promien
        for kat, daleko, wielkosc, opoznienie in self.dym:
            u = (t - 0.14 - opoznienie) / (self.ZYCIE - 0.14 - 0.12)
            if 0 < u < 1:
                d = r * daleko * (0.75 + 0.35 * szybko_potem_wolno(u))
                rysuj_klab(
                    ekran, x + d * math.cos(kat), y + d * math.sin(kat) - 46 * u,
                    r * wielkosc * (0.7 + 0.6 * u), (88, 84, 86),
                    150 * (1 - u) * min(1, 6 * u),
                )
        for kat, daleko, wielkosc, opoznienie in self.ogien:
            u = (t - opoznienie) / 0.52
            if not 0 <= u < 1:
                continue
            d = r * daleko * szybko_potem_wolno(u * 2.2)
            rozmiar = r * wielkosc * szybko_potem_wolno(u * 4 + 0.25) * (1 - 0.55 * u * u)
            # Brzeg stygnie szybciej niż środek.
            nr = int((u * 1.14 + 0.26 * daleko) * len(BARWY_OGNIA))
            barwa = BARWY_OGNIA[min(nr, len(BARWY_OGNIA) - 1)]
            rysuj_klab(
                ekran, x + d * math.cos(kat), y + d * math.sin(kat) - 22 * u * u,
                rozmiar, barwa, 238 * min(1, 2.6 * (1 - u)),
            )
        if t < 0.07:  # rozgrzany środek, a nie błysk na cały ekran
            pygame.draw.aacircle(ekran, (255, 252, 225), (x, y), r * (0.2 + 2.6 * t))
        for kat, v, zycie in self.iskry:
            if t < zycie:
                a = v * 0.2 * (1 - math.exp(-5 * t))
                b = a + 22 * (1 - t / zycie) + 2
                c, s = math.cos(kat), math.sin(kat)
                pygame.draw.line(
                    ekran, (255, 215, 120), (x + a * c, y + a * s), (x + b * c, y + b * s), 2)
        for kat, v, dlugosc, zycie in self.odlamki:
            if t < zycie:
                d = v * 0.4 * (1 - math.exp(-2.5 * t))
                ox, oy = x + d * math.cos(kat), y + d * math.sin(kat) + 420 * t * t
                obrot = kat + t * (v / 28)
                sila = 1 - t / zycie
                kolor = (int(255 * sila ** 0.4), int(190 * sila), int(90 * sila))
                kx, ky = dlugosc * math.cos(obrot), dlugosc * math.sin(obrot)
                pygame.draw.line(ekran, kolor, (ox - kx, oy - ky), (ox + kx, oy + ky), 4)
        # Fala zatrzymuje się dokładnie na granicy rażenia i tam gaśnie.
        u = t / self.CZAS_FALI
        if u < 2.4:
            sila = 1 if u < 1 else 1 - (u - 1) / 1.4
            kolor = tuple(int(k * sila) for k in (255, 235, 190))
            zasieg, grubosc = r * szybko_potem_wolno(u), round(8 * (1 - u / 1.3))
            if grubosc > 3:  # samo aacircle jest przy grubej linii bardzo wolne
                pygame.draw.circle(ekran, kolor, (x, y), zasieg, grubosc)
                pygame.draw.aacircle(ekran, kolor, (x, y), zasieg, 1)
            else:
                pygame.draw.aacircle(ekran, kolor, (x, y), zasieg, 2)


class Efekty:
    """Pył, iskry i błyski. Plansza nigdy się nie trzęsie, bo musi pasować do przedmiotów."""

    def __init__(self):
        self.czastki = []  # [rodzaj, x, y, vx, vy, wiek, życie, rozmiar]
        self.blyski = []  # [x, y, wiek, siła, kąty promieni]
        self.wybuchy = []
        self.nr_dymu = 0

    def wybuch(self, x, y, promien):
        self.wybuchy.append(Wybuch(x, y, promien))

    def niedawny_wybuch(self, x, y):
        """Wybuch, który przed chwilą mógł trafić kogoś w tym miejscu, albo None."""
        bliskie = [
            w for w in self.wybuchy if w.wiek < 0.3 and w.odleglosc(x, y) < w.promien + 60
        ]
        return min(bliskie, key=lambda w: w.odleglosc(x, y), default=None)

    def dym(self, x, y, vx, vy, rozmiar, zycie):
        self.czastki.append(["dym", x, y, vx, vy, 0.0, zycie, rozmiar])

    def dym_rakiety(self, x, y, zwrot):
        """Wywoływane co krok lotu; smuga zostaje w powietrzu za rakietą."""
        self.nr_dymu += 1
        if self.nr_dymu % 2 == 0:
            losuj = random.uniform
            self.dym(
                x - zwrot * 24, y + losuj(-2, 2), -zwrot * losuj(10, 60), losuj(-26, 8),
                losuj(5, 8), losuj(0.45, 0.75),
            )

    def pyl(self, x, y, ile, kierunek=0):
        for _ in range(ile):
            vx = random.uniform(20, 90) * (kierunek or random.choice((-1, 1)))
            self.czastki.append([
                "pyl", x + random.uniform(-5, 5), y - 2, vx, random.uniform(-55, -8),
                0.0, random.uniform(0.2, 0.42), random.uniform(1.5, 3.5),
            ])

    def odlamek(self, x, y, kierunek):
        self.czastki.append([
            "odlamek", x, y, kierunek * random.uniform(-40, 260), random.uniform(-260, -40),
            0.0, random.uniform(0.3, 0.55), 3,
        ])

    def trafienie(self, x, y, kierunek, mocne):
        for _ in range(16 if mocne else 9):
            kat = random.gauss(0, 0.75)
            v = random.uniform(180, 620 if mocne else 430)
            self.czastki.append([
                "iskra", x, y, kierunek * v * math.cos(kat), v * math.sin(kat) - 60,
                0.0, random.uniform(0.12, 0.3), 2,
            ])
        katy = [TAU * i / 8 + random.uniform(-0.25, 0.25) for i in range(8)]
        self.blyski.append([x, y, 0.0, 1.5 if mocne else 1.0, katy])

    def krok(self):
        for c in self.czastki:
            c[5] += KROK
            c[1] = (c[1] + c[3] * KROK) % SZEROKOSC
            c[2] += c[4] * KROK
            hamulec = math.exp(-KROK * 5)
            c[3] *= hamulec
            c[4] = c[4] * hamulec + {"iskra": 500, "odlamek": 1100}.get(c[0], 0) * KROK
        self.czastki = [c for c in self.czastki if c[5] < c[6]]
        for b in self.blyski:
            b[2] += KROK
        self.blyski = [b for b in self.blyski if b[2] < 0.16]
        for w in self.wybuchy:
            w.wiek += KROK
        self.wybuchy = [w for w in self.wybuchy if w.wiek < w.ZYCIE]

    def rysuj(self, ekran):
        for rodzaj, x, y, vx, vy, wiek, zycie, rozmiar in self.czastki:
            sila = 1 - wiek / zycie
            if rodzaj == "dym":
                for dx in (0, SZEROKOSC, -SZEROKOSC):
                    if -30 < x + dx < SZEROKOSC + 30:
                        rysuj_klab(
                            ekran, x + dx, y, rozmiar * (1.9 - 0.9 * sila),
                            (255, 150, 60) if wiek < 0.05 else (120, 116, 114), 170 * sila)
            elif rodzaj == "pyl":
                j = int(150 * sila)
                pygame.draw.aacircle(ekran, (j, j, j), (x, y), rozmiar * (1.6 - 0.6 * sila))
            elif rodzaj == "odlamek":
                j = int(90 + 140 * sila)
                kat = wiek * 25 + x
                dx, dy = 5 * math.cos(kat), 5 * math.sin(kat)
                pygame.draw.line(ekran, (j, j, j), (x - dx, y - dy), (x + dx, y + dy), rozmiar)
            else:
                kolor = (255, int(140 + 110 * sila), int(190 * sila))
                pygame.draw.line(ekran, kolor, (x, y), (x - vx * 0.03, y - vy * 0.03), rozmiar)
        for w in self.wybuchy:
            w.rysuj(ekran)
        for x, y, wiek, sila, katy in self.blyski:
            u = wiek / 0.16
            a, b = 5 + 22 * u * sila, 5 + 27 * math.sqrt(u) * sila
            for kat in katy:
                c, s = math.cos(kat), math.sin(kat)
                pygame.draw.line(
                    ekran, (255, 250, 215), (x + a * c, y + a * s), (x + b * c, y + b * s),
                    max(1, round(3 * (1 - u))),
                )
            if u < 0.35:
                pygame.draw.aacircle(ekran, (255, 255, 255), (x, y), 7 * sila * (1 - u))


# --- Rysowanie -------------------------------------------------------------

POWIEKSZENIE = 3  # postać powstaje w większym rozmiarze, dzięki czemu ma gładkie brzegi
POL = 84  # połowa boku obrazka postaci


class Malarz:
    def __init__(self):
        bok = 2 * POL * POWIEKSZENIE
        self.plotno = pygame.Surface((bok, bok), pygame.SRCALPHA)

    def rysuj(self, ekran, anim, kolor, tlo, alfa=1.0):
        """alfa: ułamek kroku fizyki, który minął; daje płynny ruch na każdym monitorze."""
        (x1, y1), (x2, y2) = anim.p_baza, anim.baza
        # Przy przejściu przez krawędź nie rysujemy przelotu przez całą planszę.
        x1 += round((x2 - x1) / SZEROKOSC) * SZEROKOSC
        y1 += round((y2 - y1) / WYSOKOSC) * WYSOKOSC
        x, y = mieszaj(x1, x2, alfa), mieszaj(y1, y2, alfa)
        x += random.uniform(-1, 1) * anim.drzenie
        if not anim.cialo:
            y -= 30  # obrazek jest wyśrodkowany na tułowiu, nie na stopach
        ix, iy = math.floor(x), math.floor(y)
        k = POWIEKSZENIE
        ox, oy = (POL + x - ix) * k, (POL + y - iy + (0 if anim.cialo else 30)) * k

        def punkt(p):
            return ox + p[0] * k, oy + p[1] * k

        stawy = [
            punkt((mieszaj(a[0], b[0], alfa), mieszaj(a[1], b[1], alfa)))
            for a, b in zip(anim.p_stawy, anim.stawy)
        ]
        r, g, b = kolor
        self.plotno.fill((r, g, b, 0))
        self._smuga([punkt(p) for p in anim.smuga], kolor)
        self._smuga_broni([(punkt(a), punkt(b)) for a, b in anim.smuga_broni])
        dalszy = (int(r * 0.68), int(g * 0.68), int(b * 0.68))
        self._linia(dalszy, stawy, S_BARKI, S_LOKIEC_L, S_DLON_L)
        self._linia(dalszy, stawy, S_BIODRA, S_KOLANO_L, S_STOPA_L)
        self._linia(kolor, stawy, S_BIODRA, S_BARKI, S_GLOWA)
        self._linia(kolor, stawy, S_BIODRA, S_KOLANO_P, S_STOPA_P)
        glowa = stawy[S_GLOWA]
        pygame.draw.circle(self.plotno, kolor, glowa, GLOWA * k)
        self._linia(kolor, stawy, S_BARKI, S_LOKIEC_P, S_DLON_P)
        if anim.widac_bron and not anim.cialo:
            self._bron(anim, stawy[S_DLON_P], kolor, alfa)
        # Oko patrzy tam, gdzie zwrócona jest postać, i obraca się razem z głową.
        gx, gy = glowa[0] - stawy[S_BARKI][0], glowa[1] - stawy[S_BARKI][1]
        d = math.hypot(gx, gy) or 1
        gx, gy, bok = gx / d, gy / d, math.cos(anim.kat_boku)
        oko = (glowa[0] + k * (-gy * 4.5 * bok + gx), glowa[1] + k * (gx * 4.5 * bok + gy))
        pygame.draw.circle(self.plotno, tlo, oko, 1.8 * k)

        obraz = pygame.transform.smoothscale(self.plotno, (2 * POL, 2 * POL))
        rama = obraz.get_rect(topleft=(ix - POL, iy - POL))
        for d in PRZESUNIECIA:
            if rama.move(d).colliderect(ekran.get_rect()):
                ekran.blit(obraz, rama.move(d))
        if anim.upuszczona:
            anim.upuszczona.rysuj(ekran)
        if anim.bron and not anim.cialo:
            gora = y + 30 - anim.wysokosc_licznika - 16
            rysuj_licznik(ekran, anim.bron.rodzaj, anim.bron.zostalo, x, gora)

    @staticmethod
    def _pusta(anim):
        """Czy w lufie bazooki nie widać rakiety."""
        return (anim.bron is None or anim.bron.zostalo <= 0) or (
            anim.czas_ataku is not None and anim.czas_ataku < PRZELADOWANIE)

    def _bron(self, anim, dlon, kolor, alfa):
        k = POWIEKSZENIE
        kat, bok = mieszaj(anim.p_kat_broni, anim.kat_broni, alfa), mieszaj(anim.p_bok, anim.bok, alfa)
        rysuj_bron(self.plotno, anim.rodzaj_broni, dlon, kat, k * gladko(anim.wyciagniecie), bok,
                   pusta=self._pusta(anim))
        pygame.draw.circle(self.plotno, kolor, dlon, GRUBOSC * k * 0.6)
        rodzaj = anim.rodzaj_broni
        if rodzaj in STRZELAJACE and anim.czas_ataku is not None and anim.czas_ataku < 0.045:
            # Mały błysk tuż przed lufą.
            sila = (1 - anim.czas_ataku / 0.06) * (1.7 if rodzaj == BAZOOKA else 1)
            wylot, os_y = DLUGOSC[rodzaj] + 1, OS_LUFY[rodzaj]
            x = dlon[0] + (wylot * math.cos(kat) - os_y * math.sin(kat)) * bok * k
            y = dlon[1] + (wylot * math.sin(kat) + os_y * math.cos(kat)) * k
            promienie = [(11, 0), (4, 0.5), (7, 1.0), (3, 1.7), (3, -1.7), (7, -1.0), (4, -0.5)]
            pygame.draw.polygon(self.plotno, (255, 205, 90), [
                (x + r * k * sila * math.cos(a) * bok, y + r * k * sila * math.sin(a))
                for r, a in promienie
            ])

    def _smuga_broni(self, pary):
        """Półprzezroczysty wachlarz za ostrzem miecza."""
        n = len(pary)
        for i, ((a1, b1), (a2, b2)) in enumerate(zip(pary, pary[1:]), 1):
            pygame.draw.polygon(
                self.plotno, (190, 215, 245, int(130 * i / n)), [a1, b1, b2, a2])

    def _linia(self, kolor, stawy, *numery):
        r = GRUBOSC * POWIEKSZENIE / 2
        punkty = [stawy[i] for i in numery]
        for a, b in zip(punkty, punkty[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            d = math.hypot(dx, dy)
            if d > 0.1:
                nx, ny = -dy / d * r, dx / d * r
                pygame.draw.polygon(self.plotno, kolor, [
                    (a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny),
                    (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny),
                ])
        for p in punkty:
            pygame.draw.circle(self.plotno, kolor, p, r)

    def _smuga(self, punkty, kolor):
        """Zwężająca się, zanikająca smuga za pięścią lub stopą."""
        n = len(punkty)
        for i, (a, b) in enumerate(zip(punkty, punkty[1:]), 1):
            u = i / n
            r = GRUBOSC * POWIEKSZENIE * 0.75 * u
            dx, dy = b[0] - a[0], b[1] - a[1]
            d = math.hypot(dx, dy)
            if d < 0.5:
                continue
            nx, ny = -dy / d * r, dx / d * r
            pygame.draw.polygon(self.plotno, (*kolor, int(150 * u)), [
                (a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny),
                (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny),
            ])
