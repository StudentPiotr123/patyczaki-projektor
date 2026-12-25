"""Testy animacji: .\\.venv\\Scripts\\python.exe -m unittest"""

import math
import os
import random
import tempfile
import unittest
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame

from animacje import (
    BIEG_CYKL, CIOSY, KONIEC_CIOSU, S_STOPA_L, S_STOPA_P, STOI, Animator, BezwladneCialo,
    Efekty, poza_biegu, szkielet,
)
from ksztalty import ELIPSA, Platforma, wypchniecie, zakres_y
from gra import Gra
from swiat import SZEROKOSC, Patyczak


class TestAnimacji(unittest.TestCase):
    def setUp(self):
        random.seed(3)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.gra = Gra(Path(folder.name) / "mapa.json", od_razu=True)
        self.gra.platformy[:] = [pygame.Rect(0, 600, SZEROKOSC, 40)]
        self.a, self.b = self.gra.gracze
        self.a.cialo.midbottom, self.b.cialo.midbottom = (400, 600), (445, 600)
        self.a.zwrot, self.b.zwrot = 1, -1
        self.ruch = [0, 0]
        self.gra.ruch_gracza = lambda numer, _: self.ruch[numer]
        self.anim_a, self.anim_b = self.gra.animatory
        self.anim_a.resetuj(self.a)
        self.anim_b.resetuj(self.b)

    def kroki(self, ile):
        for _ in range(ile):
            self.gra.krok()

    def test_kazdy_cios_ma_koniec_i_rosnace_czasy(self):
        self.assertEqual(set(CIOSY), set(KONIEC_CIOSU))
        for nazwa, klucze in CIOSY.items():
            czasy = [t for t, _ in klucze]
            self.assertEqual(czasy, sorted(set(czasy)), nazwa)
            self.assertTrue(all(len(p) == 12 for _, p in klucze), nazwa)

    def test_stopa_nie_slizga_sie_w_biegu(self):
        # W czasie podporu stopa cofa się względem ciała tak szybko, jak ciało biegnie.
        a, b = poza_biegu(0.05, 1)[8], poza_biegu(0.15, 1)[8]
        self.assertAlmostEqual(a - b, 0.1 * BIEG_CYKL, delta=2.5)

    def test_trafiony_wraca_do_siebie(self):
        self.a.uderz()
        self.kroki(20)
        self.assertTrue(self.anim_b.stan.startswith("oberwal"))
        self.kroki(80)
        self.assertEqual(self.anim_b.stan, "stoi")

    def test_kolejne_ciosy_tworza_serie(self):
        nazwy = []
        for _ in range(5):
            self.a.uderz()
            self.kroki(1)
            nazwy.append(self.anim_a.cios)
            self.kroki(60)
        self.assertEqual(len(set(nazwy)), 5)

    def test_ladowanie_ugina_kolana(self):
        self.a.skocz()
        najwiecej = 0
        for _ in range(130):
            self.kroki(1)
            najwiecej = max(najwiecej, self.anim_a.przysiad)
        self.assertGreater(najwiecej, 4)
        self.assertLess(abs(self.anim_a.przysiad), 1)

    def test_pokonany_pada_i_nowa_runda_go_stawia(self):
        self.b.zycie = 10
        self.a.uderz()
        self.kroki(200)
        cialo = self.anim_b.cialo
        self.assertIsNotNone(cialo)
        self.assertGreater(cialo.punkty[0][1], 560)  # głowa leży nisko
        self.assertTrue(all(y <= 601 for _, y in cialo.punkty))
        for i, j, dlugosc in BezwladneCialo.KOSCI:
            self.assertAlmostEqual(math.dist(cialo.punkty[i], cialo.punkty[j]), dlugosc, delta=3)
        self.kroki(220)
        self.assertIsNone(self.anim_b.cialo)

    def test_losowa_gra_jest_plynna(self):
        """Długa losowa walka: bez błędów i bez skoków kończyn między krokami."""
        self.gra.platformy.append(pygame.Rect(600, 380, 200, 60))
        najwiecej, rekord = 0, ""
        for i in range(12000):
            if i % 25 == 0:
                self.ruch = [random.choice((-1, 0, 1)) for _ in range(2)]
                kuca = [random.random() < 0.2 for _ in range(2)]
                self.gra.czy_kuca = lambda numer, _, k=kuca: k[numer]
                for g in self.gra.gracze:
                    if not self.gra.koniec and random.random() < 0.6:
                        random.choice((g.skocz, g.uderz))()
            runda = self.gra.koniec
            self.gra.krok()
            if i % 40 == 0:
                self.gra.rysuj(random.random())
            for anim in self.gra.animatory:
                for x, y in anim.stawy:
                    self.assertTrue(math.isfinite(x) and math.isfinite(y))
                if anim.cialo or runda:
                    continue
                skok = max(math.dist(p, q) for p, q in zip(anim.stawy, anim.p_stawy))
                if skok > najwiecej:
                    najwiecej, rekord = skok, (
                        f"{anim.stan}, krok {i}, obrót {anim.obrot:.2f}, bok {anim.kat_boku:.2f}"
                    )
        self.assertLess(najwiecej, 22, rekord)


class TestNaKsztaltach(unittest.TestCase):
    def postaw(self, platformy, x, y):
        g = Patyczak(0, "red")
        g.cialo.midbottom = (x, y)
        for _ in range(90):
            g.krok(0, platformy)
        anim = Animator(Efekty())
        anim.resetuj(g)
        for _ in range(120):
            anim.krok(g, platformy)
        return g, anim

    def test_stopy_siegaja_skosu(self):
        skos = [Platforma((300, 385, 600, 30), kat=25)]
        g, anim = self.postaw(skos, 600, 200)
        for nr in (S_STOPA_P, S_STOPA_L):
            x, y = anim.stawy[nr]
            podloze = zakres_y(skos[0], anim.baza[0] + x - 1, anim.baza[0] + x + 1)[0]
            self.assertAlmostEqual(anim.baza[1] + y, podloze, delta=2.5)

    def test_na_prostokacie_bez_zmian(self):
        _, anim = self.postaw([pygame.Rect(0, 600, 1280, 40)], 600, 500)
        self.assertEqual(anim.luzy, [0.0, 0.0])

    def test_bezwladne_cialo_nie_wpada_w_kolo(self):
        kula = Platforma((540, 500, 200, 120), ELIPSA)
        punkty = [(640 + dx, 420 + dy) for dx, dy in szkielet(STOI)]
        cialo = BezwladneCialo(punkty, 0, 0)
        for _ in range(400):
            cialo.krok([kula])
            for x, y in cialo.punkty:
                wynik = wypchniecie(kula, x, y, 0)
                self.assertTrue(wynik is None or wynik[2] < 4)


if __name__ == "__main__":
    unittest.main()
