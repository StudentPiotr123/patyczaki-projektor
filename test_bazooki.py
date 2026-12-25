"""Testy bazooki: rakieta, wybuch, osłona, zawijanie i koniec rundy."""

import os
import random
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame

import bronie as modul
import gra as modul_gry
from bronie import BAZOOKA, MIECZ, PISTOLET, RODZAJE, WLOCZNIA, Bronie, Trzymana
from swiat import KROK, MAKS_ZYCIE, SZEROKOSC, Patyczak

PODLOGA = pygame.Rect(0, 620, SZEROKOSC, 40)


class Baza(unittest.TestCase):
    def setUp(self):
        self.mapa = [PODLOGA]
        self.b = Bronie(random.Random(1))
        self.b.do_pojawienia = 1e9
        self.gracze = [Patyczak(i, "red") for i in range(4)]
        for i, g in enumerate(self.gracze):
            self.postaw(g, 100 + 300 * i)

    def postaw(self, g, x, spod=620, zwrot=1):
        g.cialo.midbottom = (x, spod)
        g.zwrot = zwrot

    def tylko(self, *x):
        """Zostawia tylu graczy, ile podano pozycji."""
        self.gracze = self.gracze[:len(x)]
        for g, miejsce in zip(self.gracze, x):
            self.postaw(g, miejsce)
        return self.gracze

    def kroki(self, ile):
        zdarzenia = []
        for _ in range(ile):
            for g in self.gracze:
                g.od_ciosu += KROK
            zdarzenia += self.b.krok(self.gracze, self.mapa)
        return zdarzenia

    def strzel(self, g, ile=400):
        self.b.trzymane.setdefault(g.numer, Trzymana(BAZOOKA, RODZAJE[BAZOOKA].uzycia))
        g.od_ciosu = 1.0
        g.uderz()
        return self.kroki(ile)

    def wybuchy(self, zdarzenia):
        return [z for z in zdarzenia if z.typ == "wybuch"]

    def zycia(self):
        return [g.zycie for g in self.gracze]


class TestLiczb(Baza):
    def test_uzycia(self):
        self.assertEqual(
            [RODZAJE[r].uzycia for r in (PISTOLET, WLOCZNIA, MIECZ, BAZOOKA)], [6, 4, 5, 2])

    def test_bazooka_spada_o_polowe_rzadziej(self):
        ile = dict.fromkeys(RODZAJE, 0)
        self.gracze = self.tylko(640)
        self.kroki(1)
        for _ in range(1400):
            self.b.lezace.clear()
            self.b.do_pojawienia = 0
            for z in self.kroki(1):
                if z.typ == "pojawienie":
                    ile[z.rodzaj] += 1
        inne = (ile[PISTOLET] + ile[WLOCZNIA] + ile[MIECZ]) / 3
        self.assertTrue(0.38 < ile[BAZOOKA] / inne < 0.65, ile)


class TestRakiety(Baza):
    def test_dwa_strzaly_i_znika(self):
        a, = self.tylko(100)
        self.strzel(a)
        zdarzenia = self.strzel(a)
        self.assertEqual(self.b.trzymane, {})
        self.assertIn("klik", [z.dzwiek for z in zdarzenia])

    def test_wolniejsza_od_pocisku_i_ma_rodzaj(self):
        a, = self.tylko(100)
        self.strzel(a, 1)
        rakieta, = self.b.pociski
        self.assertEqual(rakieta.rodzaj, BAZOOKA)
        x = rakieta.x
        self.kroki(12)
        self.assertLess(rakieta.x - x, modul.PREDKOSC_POCISKU * KROK * 12 / 2)

    def test_wybucha_na_koncu_zasiegu(self):
        a, = self.tylko(100)
        wybuch, = self.wybuchy(self.strzel(a))
        self.assertAlmostEqual(wybuch.x, 100 + modul.ZASIEG_RAKIETY, delta=4)
        self.assertEqual((wybuch.promien, wybuch.dzwiek), (modul.PROMIEN_WYBUCHU, "wybuch"))

    def test_na_graczu_zabiera_cztery_ciosy_i_odrzuca(self):
        a, b = self.tylko(100, 500)
        self.strzel(a)
        self.assertEqual(self.zycia(), [100, 60])
        self.assertGreater(b.odrzut, 0)

    def test_na_brzegu_dwa_ciosy_a_dalej_nic(self):
        a, b, c, d = self.tylko(100, 500, 590, 660)
        self.strzel(a)
        self.assertEqual(self.zycia(), [100, 60, 80, 100])

    def test_rani_strzelca_i_wybucha_tuz_przy_scianie(self):
        a, b = self.tylko(400, 520)
        self.mapa = [PODLOGA, pygame.Rect(430, 500, 20, 120)]
        wybuch, = self.wybuchy(self.strzel(a, 30))
        self.assertLess(wybuch.x, 430)
        self.assertEqual(self.zycia(), [60, 100])  # za ścianą bezpiecznie
        self.assertLess(a.odrzut, 0)

    def test_platforma_oslania(self):
        a, b = self.tylko(100, 500)
        polka = pygame.Rect(440, 540, 120, 10)  # nad głową celu
        self.mapa = [PODLOGA, polka]
        self.postaw(b, 500)
        self.postaw(a, 100, 540)
        self.strzel(a)  # rakieta leci nad półką i wybucha daleko za celem
        self.assertEqual(b.zycie, 100)
        rakieta = modul.Pocisk(500, 500, 1, 0, 0.0, BAZOOKA)  # wybuch tuż nad półką
        self.b.pociski.append(rakieta)
        self.kroki(1)
        self.assertEqual(b.zycie, 100)

    def test_przelatuje_nad_kucajacym_a_kucanie_nie_chroni_przed_wybuchem(self):
        a, b = self.tylko(100, 500)
        b.ustaw_kucanie(True, [])
        wybuch, = self.wybuchy(self.strzel(a))
        self.assertGreater(wybuch.x, 900)
        self.assertEqual(b.zycie, 100)
        self.b.pociski.append(modul.Pocisk(500, 578, 1, 0, 0.0, BAZOOKA))
        self.kroki(1)
        self.assertEqual(b.zycie, 60)

    def test_przez_krawedz_i_tylko_raz(self):
        a, b = self.tylko(600, 8)
        self.b.pociski.append(modul.Pocisk(1270, 590, 1, 0, 0.0, BAZOOKA))
        zdarzenia = self.kroki(1)
        self.assertEqual(b.zycie, 60)
        self.assertEqual([z.cel for z in zdarzenia if z.typ == "trafienie"], [1])
        self.assertGreater(b.odrzut, 0)  # od wybuchu, przez krawędź w prawo

    def test_kilku_naraz(self):
        a, b, c, d = self.tylko(100, 500, 540, 460)
        self.b.pociski.append(modul.Pocisk(505, 590, 1, 0, 0.0, BAZOOKA))
        self.kroki(1)
        self.assertEqual(a.zycie, 100)
        self.assertTrue(all(g.zycie == 60 for g in (b, c, d)), self.zycia())


class TestWGrze(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        plik = Path(folder.name) / "mapa.json"
        plik.write_text("[[0, 620, 1280, 40]]")
        with mock.patch.object(modul_gry, "Dzwieki"):
            self.gra = modul_gry.Gra(plik, od_razu=True)
        self.gra.bronie.do_pojawienia = 1e9
        for _ in range(3):
            self.gra.krok()
        self.a, self.b = self.gra.gracze

    def wybuch(self, x):
        self.gra.bronie.pociski.append(modul.Pocisk(x, 590, 1, 0, 0.0, BAZOOKA))
        self.gra.krok()

    def test_wybuch_pokazany_i_zatrzymuje_gre(self):
        self.a.cialo.midbottom = (100, 620)
        self.b.cialo.midbottom = (600, 620)
        with mock.patch.object(self.gra.efekty, "wybuch") as efekt:
            self.wybuch(600)
        self.assertEqual(efekt.call_args.args[2], modul.PROMIEN_WYBUCHU)
        self.assertEqual(self.gra.stop, modul_gry.STOP_MOCNEGO)
        for _ in range(200):
            self.gra.krok()
            self.gra.rysuj()

    def test_samobojstwo_daje_wygrana_przeciwnikowi(self):
        self.a.cialo.midbottom, self.a.zycie = (600, 620), 40
        self.b.cialo.midbottom = (100, 620)
        self.wybuch(620)
        self.assertEqual(self.a.zycie, 0)
        self.assertEqual(self.gra.menu.mecz.wynik, [0, 1])
        for _ in range(600):
            self.gra.krok()
            self.gra.rysuj()

    def test_obaj_naraz_to_remis(self):
        self.a.cialo.midbottom, self.a.zycie = (590, 620), 40
        self.b.cialo.midbottom, self.b.zycie = (640, 620), 40
        self.wybuch(615)
        self.assertEqual((self.a.zycie, self.b.zycie, self.gra.koniec), (0, 0, "Remis!"))
        self.assertEqual(self.gra.menu.mecz.wynik, [0, 0])
        self.assertEqual(MAKS_ZYCIE, 100)


if __name__ == "__main__":
    unittest.main()
