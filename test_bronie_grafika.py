"""Testy wyglądu broni: .\\.venv\\Scripts\\python.exe -m unittest"""

import os
import unittest

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame

from bronie import BAZOOKA, RODZAJE, Bronie, Lezaca, Pocisk
from bronie_grafika import (
    DLUGOSC, KSZTALTY, SIEGA, SRODEK, rysuj_lezace, rysuj_licznik, rysuj_pociski,
)
from swiat import SZEROKOSC, WYSOKOSC


class TestGrafikiBroni(unittest.TestCase):
    def setUp(self):
        self.ekran = pygame.Surface((SZEROKOSC, WYSOKOSC))
        self.bronie = Bronie()

    def zajete(self, x, y, w, h):
        """Ile pikseli w prostokącie nie jest czarnych."""
        wycinek = self.ekran.subsurface((x, y, w, h))
        return pygame.mask.from_threshold(wycinek, (0, 0, 0), (1, 1, 1, 255)).count() * -1 + w * h

    def jasnosc(self):
        return max(sum(self.ekran.get_at((x, y))[:3])
                   for x in range(360, 440, 2) for y in range(440, 500, 2))

    def test_kazda_bron_ma_ksztalt_i_wymiary(self):
        for rodzaj in RODZAJE:
            self.assertEqual(
                max(x for _, punkty in KSZTALTY[rodzaj] for x, _ in punkty), DLUGOSC[rodzaj])
            self.assertIn(rodzaj, SRODEK)
            self.assertGreater(SIEGA[rodzaj], DLUGOSC[rodzaj])

    def test_spadajaca_wyglada_inaczej_niz_gotowa(self):
        for rodzaj in RODZAJE:
            with self.subTest(rodzaj):
                obrazy = []
                for cel in (500, 600):
                    self.ekran.fill("black")
                    self.bronie.lezace = [Lezaca(rodzaj, 400, 500, cel)]
                    rysuj_lezace(self.ekran, self.bronie, 0.4)
                    obrazy.append((pygame.image.tobytes(self.ekran, "RGB"), self.jasnosc()))
                self.assertNotEqual(obrazy[0][0], obrazy[1][0])
                self.assertGreater(obrazy[0][1], obrazy[1][1])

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
        self.assertEqual(self.zajete(380, 290, 50, 20), 0)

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
