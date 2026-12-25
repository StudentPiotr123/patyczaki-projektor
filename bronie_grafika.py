"""Wygląd broni: kształty, broń na planszy, pociski i licznik użyć.

W grze:
    rysuj_lezace(ekran, bronie, czas)   # czas w sekundach, do kołysania
    rysuj_pociski(ekran, bronie)
Broń w ręce rysuje Malarz z animacje.py, gdy gra ustawi anim.bron.
"""

import math
from functools import lru_cache

import pygame

from bronie import (
    BAZOOKA, MIECZ, PISTOLET, RODZAJE, ROZMIAR_POCISKU, SZEROKOSC_CIALA, WLOCZNIA, WYLOT_LUFY,
    ZASIEG_POCISKU,
)
from swiat import PRZESUNIECIA, SZEROKOSC, WYSOKOSC

STAL, DREWNO, ZLOTO = (215, 232, 250), (205, 140, 65), (255, 200, 60)
POMARANCZ, CIEMNA_STAL = (255, 130, 40), (150, 160, 178)
OLIWKA, CIEMNA_OLIWKA = (150, 165, 85), (95, 105, 55)
CZERWIEN = (255, 85, 50)
ZNACZNIK = (120, 255, 190)  # "to można podnieść"; nie jest kolorem żadnego gracza

# Uchwyt jest w punkcie (0, 0), broń celuje w prawo, y rośnie w dół.
KSZTALTY = {
    MIECZ: [
        (DREWNO, [(-7, -1.8), (3, -1.8), (3, 1.8), (-7, 1.8)]),
        (ZLOTO, [(-10, -2.6), (-6, -2.6), (-6, 2.6), (-10, 2.6)]),
        (STAL, [(5, -2.8), (26, -2.8), (31, 0), (26, 2.8), (5, 2.8)]),
        (ZLOTO, [(2, -7.5), (5.5, -7.5), (5.5, 7.5), (2, 7.5)]),
    ],
    WLOCZNIA: [
        (DREWNO, [(-22, -1.7), (38, -1.7), (38, 1.7), (-22, 1.7)]),
        (STAL, [(35, 0), (39, -5.5), (48, 0), (39, 5.5)]),
        (POMARANCZ, [(31, -2.8), (35, -2.8), (35, 2.8), (31, 2.8)]),
    ],
    PISTOLET: [
        (CIEMNA_STAL, [(-4, -1), (3, -1), (1, 8), (-5.5, 8)]),
        (STAL, [(-5, -5.5), (12, -5.5), (12, -0.5), (-5, -0.5)]),
        (POMARANCZ, [(9, -5.5), (12, -5.5), (12, -0.5), (9, -0.5)]),
    ],
    # Gruba rura leży na ramieniu, a uchwyt jest pod nią.
    BAZOOKA: [
        (CIEMNA_STAL, [(-2.5, -4), (2, -4), (1, 5), (-3.5, 5)]),
        (CIEMNA_OLIWKA, [(-30, -13), (-23, -11), (-23, -3), (-30, -1)]),
        (OLIWKA, [(-24, -11.5), (22, -11.5), (22, -2.5), (-24, -2.5)]),
        (CIEMNA_OLIWKA, [(18, -13), (23, -13), (23, -1), (18, -1)]),
        (STAL, [(4, -16), (10, -16), (10, -11.5), (4, -11.5)]),
        (CZERWIEN, [(23, -11), (26, -10.5), (31, -7), (26, -3.5), (23, -3)]),  # głowica
    ],
}
# Od uchwytu do końca broni i od środka patyczaka do miejsca, w które trafia.
DLUGOSC = {MIECZ: 31, WLOCZNIA: 48, PISTOLET: 12, BAZOOKA: 31}
OS_LUFY = {PISTOLET: -3, BAZOOKA: -7}  # wysokość lufy względem uchwytu
SIEGA = {
    **{r: SZEROKOSC_CIALA / 2 + RODZAJE[r].zasieg for r in (MIECZ, WLOCZNIA)},
    PISTOLET: WYLOT_LUFY,
    BAZOOKA: WYLOT_LUFY,
}
SRODEK = {MIECZ: 10, WLOCZNIA: 13, PISTOLET: 3, BAZOOKA: 0}  # punkt równowagi, wokół niego się obraca


def rysuj_bron(powierzchnia, rodzaj, uchwyt, kat, skala=1.0, bok=1.0, jasnosc=1.0, pusta=False):
    """Broń z uchwytem w podanym punkcie; kat w radianach, bok od -1 do 1 to zwrot.

    pusta: bazooka bez rakiety w lufie.
    """
    c, s = math.cos(kat) * skala, math.sin(kat) * skala
    for kolor, punkty in KSZTALTY[rodzaj][:-1 if pusta else None]:
        pygame.draw.polygon(
            powierzchnia, tuple(int(v * jasnosc) for v in kolor),
            [(uchwyt[0] + (x * c - y * s) * bok, uchwyt[1] + x * s + y * c) for x, y in punkty],
        )


@lru_cache(maxsize=512)
def _obrazek(rodzaj, stopnie, skala, jasnosc):
    """Gładka broń obrócona wokół środka, gotowa do wklejenia."""
    r = int((max(DLUGOSC[rodzaj], 24) + SRODEK[rodzaj]) * skala) + 2
    duzy = pygame.Surface((6 * r, 6 * r), pygame.SRCALPHA)
    duzy.fill((*[int(v * jasnosc) for v in STAL], 0))
    kat = math.radians(stopnie)
    przes = SRODEK[rodzaj] * skala * 3
    uchwyt = 3 * r - przes * math.cos(kat), 3 * r - przes * math.sin(kat)
    rysuj_bron(duzy, rodzaj, uchwyt, kat, 3 * skala, 1.0, jasnosc)
    return pygame.transform.smoothscale(duzy, (2 * r, 2 * r))


def wklej_bron(ekran, rodzaj, x, y, kat, skala=1.0, jasnosc=1.0):
    """Rysuje broń ze środkiem w (x, y), także po drugiej stronie krawędzi."""
    obraz = _obrazek(rodzaj, round(math.degrees(kat)) % 360, skala, round(jasnosc, 1))
    rama = obraz.get_rect(center=(round(x), round(y)))
    calosc = ekran.get_rect()
    for d in PRZESUNIECIA:
        if rama.move(d).colliderect(calosc):
            ekran.blit(obraz, rama.move(d))


def _na_brzegach(x, margines):
    """x oraz jego kopie, gdy rysunek wystaje za boczną krawędź."""
    kopie = [x]
    if x < margines:
        kopie.append(x + SZEROKOSC)
    if x > SZEROKOSC - margines:
        kopie.append(x - SZEROKOSC)
    return kopie


SKALA_LEZACEJ = {MIECZ: 1.15, WLOCZNIA: 1.0, PISTOLET: 1.7, BAZOOKA: 1.15}


def rysuj_lezace(ekran, bronie, czas):
    """Spadająca wisi na spadochronie i jest ciemna; gotowa jest jasna i ma znacznik."""
    for i, b in enumerate(bronie.lezace):
        skala = SKALA_LEZACEJ[b.rodzaj]
        if b.spada:
            wahanie = math.sin(czas * 4 + i)
            wklej_bron(ekran, b.rodzaj, b.x + 3 * wahanie, b.y - 14, 0.12 * wahanie, skala, 0.6)
            for x in _na_brzegach(b.x, 60):
                _spadochron(ekran, x, b.y - 24, 3 * wahanie)
            continue
        kolysanie = math.sin(czas * 3.5 + i)
        wklej_bron(ekran, b.rodzaj, b.x, b.y - 20 + 2 * kolysanie, -0.45, skala)
        puls = 0.75 + 0.25 * kolysanie
        kolor = tuple(int(v * puls) for v in ZNACZNIK)
        for x in _na_brzegach(b.x, 60):
            pygame.draw.ellipse(ekran, kolor, (x - 20, b.y - 6, 40, 8), 2)
            szczyt = b.y - 50 + 2 * kolysanie
            pygame.draw.polygon(
                ekran, kolor, [(x - 7, szczyt - 8), (x + 7, szczyt - 8), (x, szczyt)])


def _spadochron(ekran, x, y, wahanie):
    szary, linki = (170, 170, 170), (95, 95, 95)
    gora = y - 30
    for dx in (-22, -8, 8, 22):
        pygame.draw.aaline(ekran, linki, (x + dx, gora), (x + wahanie, y + 4))
    luk = [(x + 22 * math.cos(a), gora - 17 * math.sin(a))
           for a in (math.pi * j / 12 for j in range(13))]
    pygame.draw.polygon(ekran, (60, 60, 60), luk)
    pygame.draw.lines(ekran, szary, True, luk, 2)


def rysuj_pociski(ekran, bronie):
    """Jasny grot i krótki ślad, który nigdy nie zaczyna się przed lufą."""
    for p in bronie.pociski:
        if p.rodzaj == BAZOOKA:
            for x in _na_brzegach(p.x, 60):
                _rakieta(ekran, x, p.y, p.zwrot, p.zostalo)
            continue
        slad = min(34, max(0, ZASIEG_POCISKU - p.zostalo - WYLOT_LUFY))
        for x in _na_brzegach(p.x, 40):
            if slad:
                r = ROZMIAR_POCISKU / 2
                pygame.draw.polygon(ekran, POMARANCZ, [
                    (x, p.y - r), (x, p.y + r), (x - p.zwrot * slad, p.y)])
            pygame.draw.aacircle(ekran, (255, 245, 200), (x, p.y), ROZMIAR_POCISKU / 2 + 0.5)


def _rakieta(ekran, x, y, zwrot, faza):
    """Gruba rakieta z migoczącym ogniem; faza zmienia się w locie i porusza płomieniem."""
    def wielokat(kolor, punkty):
        pygame.draw.polygon(ekran, kolor, [(x + dx * zwrot, y + dy) for dx, dy in punkty])

    plomien = 17 + 6 * math.sin(faza * 0.35) + 3 * math.sin(faza * 0.83)
    wielokat(CZERWIEN, [(-15, -5.5), (-15, 5.5), (-15 - plomien, 0)])
    wielokat(ZLOTO, [(-15, -3.5), (-15, 3.5), (-15 - 0.6 * plomien, 0)])
    wielokat(CIEMNA_OLIWKA, [(-9, 0), (-17, -9), (-17, 9)])
    wielokat(STAL, [(-15, -4), (5, -4), (5, 4), (-15, 4)])
    wielokat(CZERWIEN, [(5, -4), (8, -3.5), (13, 0), (8, 3.5), (5, 4)])


def rysuj_licznik(ekran, rodzaj, zostalo, x, y):
    """Rząd kresek nad głową: jasne to użycia, które zostały, ciemne już zużyte."""
    ile = RODZAJE[rodzaj].uzycia
    kolor = {PISTOLET: POMARANCZ, BAZOOKA: CZERWIEN}.get(rodzaj, STAL)
    lewa = round(x - (ile * 5 - 2) / 2)  # całe piksele, żeby odstępy były równe
    # Przy górnej krawędzi licznik zostaje na ekranie.
    y = max(4, y % WYSOKOSC)
    for i in range(ile):
        for xx in _na_brzegach(lewa + i * 5, 30):
            pygame.draw.rect(
                ekran, kolor if i < zostalo else (70, 70, 70), (round(xx), round(y), 3, 7))
