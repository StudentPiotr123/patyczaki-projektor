"""Testy: .\\.venv\\Scripts\\python.exe -m unittest"""

import os
import tempfile
import unittest
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame

from gra import Gra, ruch_pada
from swiat import (
    SZEROKOSC, WYSOKOSC, Edytor, Patyczak, domyslna_mapa, rozstrzygnij_ciosy,
    wczytaj_mape, zapisz_mape,
)


class TestRuchu(unittest.TestCase):
    def setUp(self):
        self.podloga = pygame.Rect(0, 600, SZEROKOSC, 40)
        self.g = Patyczak(0, "red")
        self.g.wstaw([self.podloga])

    def kroki(self, ile, ruch=0, platformy=None):
        for _ in range(ile):
            self.g.krok(ruch, platformy or [self.podloga])

    def test_stoi_na_platformie(self):
        self.kroki(120)
        self.assertTrue(self.g.na_ziemi)
        self.assertEqual(self.g.cialo.bottom, 600)

    def test_skok_i_ladowanie(self):
        self.kroki(5)
        self.g.skocz()
        najwyzej = 600
        for _ in range(120):
            self.kroki(1)
            najwyzej = min(najwyzej, self.g.cialo.bottom)
        self.assertAlmostEqual(600 - najwyzej, 135, delta=6)
        self.assertEqual(self.g.cialo.bottom, 600)

    def test_brak_drugiego_skoku_w_powietrzu(self):
        self.kroki(5)
        self.g.skocz()
        self.kroki(30)
        predkosc = self.g.vy
        self.g.skocz()
        self.kroki(1)
        self.assertGreater(self.g.vy, predkosc)

    def test_przeszkoda_zatrzymuje(self):
        kubek = pygame.Rect(800, 500, 60, 100)
        self.kroki(240, 1, [self.podloga, kubek])
        self.assertEqual(self.g.cialo.right, kubek.left)

    def test_sufit(self):
        polka = pygame.Rect(0, 480, SZEROKOSC, 30)
        self.kroki(5)
        self.g.skocz()
        for _ in range(60):
            self.kroki(1, 0, [self.podloga, polka])
            self.assertGreaterEqual(self.g.cialo.top, polka.bottom)

    def test_wybicie_od_boku_przeszkody(self):
        sciana = pygame.Rect(600, 200, 60, 250)
        for bok, strona in [("right", -1), ("left", 1)]:
            with self.subTest(bok=bok):
                self.g.wstaw([self.podloga])
                setattr(self.g.cialo, bok, sciana.left if strona == -1 else sciana.right)
                self.g.cialo.y = 300
                self.g.skocz()
                self.kroki(1, 0, [self.podloga, sciana])
                self.assertLess(self.g.vy, 0)
                self.assertGreater(self.g.vx * strona, 0)

    def test_przejscie_przez_boki(self):
        for start, ruch in [(SZEROKOSC - 1, 1), (1, -1)]:
            with self.subTest(ruch=ruch):
                self.g.cialo.center = (start, 568)
                self.kroki(1, ruch)
                self.assertAlmostEqual(self.g.cialo.centerx, (start + ruch * 2.75) % SZEROKOSC, 1)
                self.assertEqual(self.g.cialo.bottom, 600)

    def test_spada_na_dol_i_wraca_z_gory(self):
        waska = pygame.Rect(600, 300, 60, 30)
        self.g.cialo.center = (100, WYSOKOSC - 1)
        self.g.vy = 600
        self.kroki(1, 0, [waska])
        self.assertLess(self.g.cialo.centery, 10)
        self.assertEqual(self.g.cialo.centerx, 100)
        self.assertGreater(self.g.vy, 600)

    def test_platforma_po_drugiej_stronie_zatrzymuje(self):
        sciana = pygame.Rect(0, 500, 40, 100)
        self.g.cialo.bottomright = (SZEROKOSC - 5, 600)
        self.kroki(60, 1, [self.podloga, sciana])
        self.assertEqual(self.g.cialo.right, SZEROKOSC)

    def test_pusta_mapa(self):
        for _ in range(600):
            self.g.krok(0, [])

    def test_gracze_startuja_osobno(self):
        drugi = Patyczak(1, "blue")
        mapa = domyslna_mapa()
        self.g.wstaw(mapa)
        drugi.wstaw(mapa)
        self.assertFalse(self.g.cialo.colliderect(drugi.cialo))


class TestWalki(unittest.TestCase):
    def setUp(self):
        self.podloga = pygame.Rect(0, 600, SZEROKOSC, 40)
        self.a, self.b = Patyczak(0, "red"), Patyczak(1, "blue")
        self.a.cialo.bottomleft = (400, 600)
        self.b.cialo.bottomleft = (440, 600)
        self.b.zwrot = -1

    def ciosy(self, platformy=None):
        rozstrzygnij_ciosy([self.a, self.b], platformy or [self.podloga])

    def test_trafienie_i_odrzut(self):
        self.a.uderz()
        self.ciosy()
        self.assertEqual((self.a.zycie, self.b.zycie), (100, 90))
        self.b.krok(0, [self.podloga])
        self.assertGreater(self.b.cialo.x, 440)

    def test_pudlo_tylem_i_z_daleka(self):
        for x, zwrot in [(440, -1), (600, 1)]:
            with self.subTest(x=x, zwrot=zwrot):
                self.b.cialo.x, self.a.zwrot, self.a.od_ciosu = x, zwrot, 1.0
                self.a.uderz()
                self.ciosy()
                self.assertEqual(self.b.zycie, 100)

    def test_przerwa_miedzy_ciosami(self):
        self.a.uderz()
        self.ciosy()
        self.a.uderz()
        self.ciosy()
        self.assertEqual(self.b.zycie, 90)

    def test_przeszkoda_oslania(self):
        self.b.cialo.x = 450
        sciana = pygame.Rect(429, 500, 20, 100)
        self.a.uderz()
        self.ciosy([self.podloga, sciana])
        self.assertEqual(self.b.zycie, 100)

    def test_cios_przez_krawedz(self):
        self.a.cialo.bottomright = (SZEROKOSC - 2, 600)
        self.b.cialo.bottomleft = (5, 600)
        self.a.uderz()
        self.ciosy()
        self.assertEqual(self.b.zycie, 90)

    def test_kucanie_unika_ciosu_ale_nie_niskiego(self):
        for _ in range(3):
            self.a.krok(0, [self.podloga])
            self.b.krok(0, [self.podloga], kucanie=True)
        self.assertEqual((self.b.cialo.h, self.b.cialo.bottom), (32, 600))
        self.a.uderz()
        self.ciosy()
        self.assertEqual(self.b.zycie, 100)
        self.a.od_ciosu = 1.0
        self.a.krok(0, [self.podloga], kucanie=True)
        self.a.uderz()
        self.ciosy()
        self.assertEqual(self.b.zycie, 90)

    def test_pod_niskim_sufitem_nie_wstaje(self):
        for _ in range(3):
            self.b.krok(0, [self.podloga], kucanie=True)
        daszek = pygame.Rect(400, 540, 120, 24)
        self.b.krok(0, [self.podloga, daszek])
        self.assertTrue(self.b.kuca)
        self.b.krok(0, [self.podloga])
        self.assertEqual((self.b.kuca, self.b.cialo.h), (False, 64))

    def test_jednoczesne_ciosy(self):
        self.a.uderz()
        self.b.uderz()
        self.ciosy()
        self.assertEqual((self.a.zycie, self.b.zycie), (90, 90))


class TestEdytora(unittest.TestCase):
    def setUp(self):
        self.p = pygame.Rect(100, 100, 200, 100)
        self.e = Edytor([self.p])

    def przeciagnij(self, a, b):
        self.e.chwyc(a)
        self.e.przeciagnij(b)
        self.e.pusc()

    def test_przesuwanie(self):
        self.przeciagnij((200, 150), (250, 170))
        self.assertEqual(self.p, (150, 120, 200, 100))

    def test_zmiana_rozmiaru_z_kazdej_strony(self):
        for start, koniec, wynik in [
            ((100, 150), (80, 150), (80, 100, 220, 100)),
            ((300, 150), (340, 150), (100, 100, 240, 100)),
            ((200, 100), (200, 60), (100, 60, 200, 140)),
            ((300, 200), (350, 260), (100, 100, 250, 160)),
        ]:
            with self.subTest(start=start):
                self.p.update(100, 100, 200, 100)
                self.przeciagnij(start, koniec)
                self.assertEqual(self.p, wynik)

    def test_minimalny_rozmiar(self):
        self.przeciagnij((100, 150), (900, 150))
        self.assertEqual(self.p, (280, 100, 20, 100))

    def test_zostaje_na_ekranie(self):
        self.przeciagnij((200, 150), (5000, 5000))
        self.assertEqual(self.p.bottomright, (SZEROKOSC, WYSOKOSC))

    def test_nowa_platforma(self):
        self.przeciagnij((700, 500), (600, 440))
        self.assertEqual(self.e.platformy[1], (600, 440, 100, 60))

    def test_samo_klikniecie_nie_tworzy(self):
        self.przeciagnij((700, 500), (703, 502))
        self.assertEqual(len(self.e.platformy), 1)

    def test_usuwa_tylko_jedna_z_identycznych(self):
        self.e.platformy.append(self.p.copy())
        self.e.usun((200, 150))
        self.assertEqual(self.e.platformy, [self.p])


class TestCalejGry(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.plik = Path(folder.name) / "mapa.json"

    def test_zapis_i_uszkodzony_plik(self):
        zapisz_mape(self.plik, [pygame.Rect(1, 2, 30, 40)])
        self.assertEqual(wczytaj_mape(self.plik), [(1, 2, 30, 40)])
        for tresc in ("zepsute", "5", "[[1, 2]]", '[{"a": 1}]', "null"):
            with self.subTest(tresc=tresc):
                self.plik.write_text(tresc)
                self.assertEqual(wczytaj_mape(self.plik), domyslna_mapa())

    def test_edycja_przez_zdarzenia(self):
        gra = Gra(self.plik)
        ile = len(gra.platformy)

        def zdarzenie(typ, **dane):
            gra.obsluz(pygame.Event(typ, dane))

        zdarzenie(pygame.KEYDOWN, key=pygame.K_TAB)
        gra.rysuj()
        zdarzenie(pygame.MOUSEBUTTONDOWN, button=1, pos=(900, 100))
        zdarzenie(pygame.MOUSEMOTION, pos=(1000, 160))
        zdarzenie(pygame.MOUSEBUTTONUP, button=1, pos=(1000, 160))
        zdarzenie(pygame.KEYDOWN, key=pygame.K_TAB)
        self.assertEqual(len(wczytaj_mape(self.plik)), ile + 1)
        for _ in range(10):
            gra.krok()
        zdarzenie(pygame.KEYDOWN, key=pygame.K_w)
        zdarzenie(pygame.KEYDOWN, key=pygame.K_UP)
        for _ in range(5):
            gra.krok()
        gra.rysuj()
        self.assertTrue(all(g.vy < 0 for g in gra.gracze))

    def test_wygrana_i_nowa_runda(self):
        gra = Gra(self.plik)
        a, b = gra.gracze
        for _ in range(10):
            gra.krok()
        b.zycie = 10
        a.cialo.bottomleft = (400, 620)
        b.cialo.bottomleft = (440, 620)
        a.zwrot = 1
        gra.obsluz(pygame.Event(pygame.KEYDOWN, {"key": pygame.K_c}))
        gra.krok()
        gra.rysuj()
        self.assertEqual(gra.koniec, "Wygrywa niebieski!")
        for _ in range(400):
            gra.krok()
        self.assertIsNone(gra.koniec)
        self.assertEqual((a.zycie, b.zycie), (100, 100))

    def test_pad(self):
        class Pad:
            def __init__(self, os_x, krzyzak):
                self.os_x, self.krzyzak = os_x, krzyzak

            def get_numhats(self):
                return 1

            def get_hat(self, _):
                return (self.krzyzak, 0)

            def get_numaxes(self):
                return 2

            def get_axis(self, _):
                return self.os_x

        self.assertEqual(ruch_pada(Pad(0.1, 0)), 0)
        self.assertEqual(ruch_pada(Pad(-0.8, 0)), -0.8)
        self.assertEqual(ruch_pada(Pad(0, 1)), 1)


if __name__ == "__main__":
    unittest.main()
