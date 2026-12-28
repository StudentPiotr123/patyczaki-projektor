"""Testy wyglądu broni: .\\.venv\\Scripts\\python.exe -m unittest"""

import os
import unittest

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame

from bronie import BAZOOKA, RODZAJE, Bronie, Lezaca, Pocisk
from bronie_grafika import (
    SIEGA, SRODEK, WARIANTY, ZNACZNIK, _klatki_wybuchu, _obrocona, _wzor, przygotuj, rysuj_bron,
    rysuj_lezace, rysuj_licznik, rysuj_pociski,
)
from rysunki_broni import DLUGOSC, RAMA_PISTOLETU, RYSUNKI, ZAMEK_PISTOLETU
from swiat import SZEROKOSC, WYSOKOSC


class TestGrafikiBroni(unittest.TestCase):
    def setUp(self):
        self.ekran = pygame.Surface((SZEROKOSC, WYSOKOSC))
        self.bronie = Bronie()

    def zajete(self, x, y, w, h):
        """Ile pikseli w prostokącie nie jest czarnych."""
        wycinek = self.ekran.subsurface((x, y, w, h))
        return pygame.mask.from_threshold(wycinek, (0, 0, 0), (1, 1, 1, 255)).count() * -1 + w * h

    def zielone(self):
        """Ile punktów ma odcień znacznika podnoszenia."""
        r, g, b = ZNACZNIK
        return sum(
            kolor[1] > 100 and abs(kolor[0] * g - kolor[1] * r) < 700
            and abs(kolor[2] * g - kolor[1] * b) < 700
            for kolor in (self.ekran.get_at((x, y)) for x in range(360, 440) for y in range(420, 505)))

    def test_kazda_bron_ma_ksztalt_i_wymiary(self):
        for rodzaj in RODZAJE:
            czesci = RYSUNKI.get(rodzaj) or RAMA_PISTOLETU + ZAMEK_PISTOLETU
            self.assertAlmostEqual(
                max(x for c in czesci for x, _ in c.punkty), DLUGOSC[rodzaj], delta=0.1)
            self.assertIn(rodzaj, SRODEK)
            self.assertGreater(SIEGA[rodzaj], DLUGOSC[rodzaj])

    def test_spadajaca_wyglada_inaczej_niz_gotowa(self):
        for rodzaj in RODZAJE:
            for cel, gotowa in ((500, True), (600, False)):
                with self.subTest(rodzaj=rodzaj, gotowa=gotowa):
                    self.ekran.fill("black")
                    self.bronie.lezace = [Lezaca(rodzaj, 400, 500, cel)]
                    rysuj_lezace(self.ekran, self.bronie, 0.4)
                    self.assertGreater(self.zajete(360, 430, 80, 70), 300)
                    self.assertEqual(self.zielone() > 20, gotowa)

    def test_rozciagnieta_bron_ma_czubek_w_tym_samym_miejscu(self):
        for zwrot in (1, -1):
            konce = []
            for ile in (1.0, 1.17):
                self.ekran.fill("black")
                rysuj_bron(self.ekran, "wlocznia", (640, 300), 0, 3, zwrot, 0, ile)
                ramka = pygame.mask.from_threshold(
                    self.ekran, (0, 0, 0), (1, 1, 1, 255))
                ramka.invert()
                r = ramka.get_bounding_rects()[0]
                konce.append((r.right, r.width) if zwrot > 0 else (r.left, r.width))
            self.assertAlmostEqual(konce[0][0], konce[1][0], delta=4)
            self.assertGreater(konce[1][1], konce[0][1] + 20)

    def test_po_przygotowaniu_walka_niczego_nie_rysuje_od_zera(self):
        przygotuj()
        przed = [f.cache_info().misses for f in (_wzor, _klatki_wybuchu, _obrocona)]
        for rodzaj in RODZAJE:
            for wariant in range(WARIANTY.get(rodzaj, 1)):
                rysuj_bron(self.ekran, rodzaj, (300, 300), 0.3, wariant=wariant)
            self.bronie.lezace = [Lezaca(rodzaj, 400, 500, cel) for cel in (500, 600)]
            for i in range(20):
                rysuj_lezace(self.ekran, self.bronie, i / 7)
        _klatki_wybuchu(100)
        po = [f.cache_info().misses for f in (_wzor, _klatki_wybuchu, _obrocona)]
        self.assertEqual(przed, po)

    def test_lezaca_przy_krawedzi_widac_po_obu_stronach(self):
        self.bronie.lezace = [Lezaca("wlocznia", SZEROKOSC - 4, 500, 500)]
        rysuj_lezace(self.ekran, self.bronie, 0)
        self.assertGreater(self.zajete(0, 440, 40, 70), 20)
        self.assertGreater(self.zajete(SZEROKOSC - 40, 440, 40, 70), 20)

    def test_pocisk_i_slad(self):
        self.bronie.pociski = [Pocisk(5, 300, 1, 0, 600)]
        rysuj_pociski(self.ekran, self.bronie)
        self.assertGreater(self.zajete(0, 290, 12, 20), 10)
        self.assertGreater(self.zajete(SZEROKOSC - 30, 290, 30, 20), 10)  # ślad za krawędzią

    def test_swiezy_pocisk_nie_ma_sladu_za_lufa(self):
        self.bronie.pociski = [Pocisk(436, 300, 1, 0, 1200 - 36)]
        rysuj_pociski(self.ekran, self.bronie)
        self.assertEqual(self.zajete(370, 290, 50, 20), 0)

    def test_rakieta_jest_wieksza_od_pocisku_i_przechodzi_przez_krawedz(self):
        wielkosc = []
        for rodzaj in ("pistolet", BAZOOKA):
            self.ekran.fill("black")
            self.bronie.pociski = [Pocisk(500, 300, 1, 0, 600, rodzaj)]
            rysuj_pociski(self.ekran, self.bronie)
            wielkosc.append(self.zajete(440, 280, 100, 40))
        self.assertGreater(wielkosc[1], 2 * wielkosc[0])
        self.ekran.fill("black")
        self.bronie.pociski = [Pocisk(5, 300, 1, 0, 600, BAZOOKA)]
        rysuj_pociski(self.ekran, self.bronie)
        self.assertGreater(self.zajete(0, 290, 20, 20), 20)
        self.assertGreater(self.zajete(SZEROKOSC - 30, 290, 30, 20), 20)

    def test_licznik_pokazuje_ile_zostalo(self):
        for rodzaj, r in RODZAJE.items():
            for zostalo in (0, 1, r.uzycia):
                self.ekran.fill("black")
                rysuj_licznik(self.ekran, rodzaj, zostalo, 400, 300)
                wiersz = [sum(self.ekran.get_at((x, 303))[:3]) for x in range(340, 460)]
                self.assertEqual(sum(v > 300 for v in wiersz), 3 * zostalo)
                self.assertEqual(sum(v > 0 for v in wiersz), 3 * r.uzycia)


if __name__ == "__main__":
    unittest.main()
