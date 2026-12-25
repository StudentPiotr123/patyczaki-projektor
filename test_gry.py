"""Testy: .\\.venv\\Scripts\\python.exe -m unittest"""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame

from ksztalty import ELIPSA, Platforma, przecina, zakres_y
from bronie import MIECZ, PISTOLET, RODZAJE, WLOCZNIA, Lezaca, Pocisk, Trzymana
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


class TestKsztaltow(unittest.TestCase):
    def setUp(self):
        self.podloga = pygame.Rect(0, 600, SZEROKOSC, 40)
        self.g = Patyczak(0, "red")

    def postaw(self, x, platformy, dol=600):
        self.g.cialo.midbottom = (x, dol)
        for _ in range(5):
            self.g.krok(0, platformy)

    def powierzchnia(self, figura):
        return zakres_y(figura, self.g.cialo.left, self.g.cialo.right)[0]

    def test_ladowanie_na_elipsie_i_skosie(self):
        for figura in (Platforma((500, 400, 200, 100), ELIPSA),
                       Platforma((450, 400, 300, 30), kat=20)):
            with self.subTest(ksztalt=figura.ksztalt):
                self.g.cialo.midbottom = (600, 200)
                self.g.vy = 0
                for _ in range(120):
                    self.g.krok(0, [figura])
                self.assertTrue(self.g.na_ziemi)
                self.assertAlmostEqual(self.g.cialo.bottom, self.powierzchnia(figura), 2)

    def test_chodzenie_po_skosie_w_obie_strony(self):
        skos = Platforma((300, 385, 600, 30), kat=25)
        self.postaw(400, [skos], 200)
        for _ in range(60):
            self.g.krok(0, [skos])
        for ruch in (1, -1):
            with self.subTest(ruch=ruch):
                start = self.g.cialo.center
                for _ in range(60):
                    self.g.krok(ruch, [skos])
                    self.assertTrue(self.g.na_ziemi)
                self.assertAlmostEqual(abs(self.g.cialo.centerx - start[0]), 165, delta=1)
                self.assertGreater((self.g.cialo.centery - start[1]) * ruch, 60)

    def test_zjazd_ze_skosu_na_podloge_bez_odrywania(self):
        for kat_deski, x, ruch in [(35, 790, 1), (145, 510, -1), (60, 720, 1)]:
            with self.subTest(kat=kat_deski):
                mapa = [self.podloga, Platforma((340, 500, 600, 30), kat=kat_deski)]
                self.g.cialo.midbottom = (x, 0)
                for _ in range(300):
                    self.g.krok(0, mapa)
                for _ in range(200):
                    self.g.krok(ruch, mapa)
                    self.assertTrue(self.g.na_ziemi)

    def test_skok_ze_skosu(self):
        skos = Platforma((300, 385, 600, 30), kat=25)
        self.postaw(500, [skos], 300)
        for _ in range(60):
            self.g.krok(0, [skos])
        self.g.skocz()
        self.g.krok(0, [skos])
        self.assertLess(self.g.vy, 0)

    def test_bok_elipsy_i_stromej_deski_zatrzymuje(self):
        for figura in (Platforma((700, 450, 150, 150), ELIPSA),
                       Platforma((650, 530, 200, 30), kat=80)):
            with self.subTest(ksztalt=figura.ksztalt):
                self.postaw(500, [self.podloga, figura])
                for _ in range(240):
                    self.g.krok(1, [self.podloga, figura])
                self.assertLess(self.g.cialo.centerx, figura.centerx)
                self.assertEqual(self.g.cialo.bottom, 600)

    def test_wybicie_od_boku_elipsy_ale_nie_od_lagodnego_skosu(self):
        kubek = Platforma((600, 200, 100, 300), ELIPSA)
        self.g.cialo.midright = (kubek.left - 1, kubek.centery)
        self.assertEqual(self.g.sciana([kubek]), 1)
        skos = Platforma((300, 385, 600, 30), kat=20)
        self.g.cialo.midbottom = (600, 0)
        self.g.cialo.bottom = zakres_y(skos, 586, 614)[0] - 0.5
        self.assertEqual(self.g.sciana([skos]), 0)

    def test_pod_skosem_nie_wstaje(self):
        daszek = Platforma((400, 540, 200, 24), kat=10)
        self.g.cialo.midbottom = (500, 600)
        self.g.ustaw_kucanie(True, [])
        self.g.ustaw_kucanie(False, [self.podloga, daszek])
        self.assertTrue(self.g.kuca)

    def test_zaslanianie_ciosu(self):
        a, b = Patyczak(0, "red"), Patyczak(1, "blue")
        a.cialo.bottomleft, b.cialo.bottomleft = (400, 600), (450, 600)
        kula = Platforma((429, 550, 20, 40), ELIPSA)
        a.uderz()
        rozstrzygnij_ciosy([a, b], [kula])
        self.assertEqual(b.zycie, 100)
        self.assertFalse(przecina(kula, (400, 500), (500, 500)))

    def test_glowa_o_spod_nie_przenosi_na_wierzch(self):
        deska = Platforma((150, 520, 320, 30), kat=155)
        kula = Platforma((300, 280, 180, 100), ELIPSA, 30)
        self.g.cialo.topleft = (415, 392.4)
        self.g.na_ziemi = True
        for _ in range(60):
            przed = self.g.cialo.centery
            self.g.krok(1, [deska, kula])
            self.assertLess(abs(self.g.cialo.centery - przed), 20)

    def test_skos_przez_krawedz_planszy(self):
        deska = Platforma((SZEROKOSC - 100, 500, 200, 30), kat=10)
        self.g.cialo.midbottom = (30, 300)
        for _ in range(120):
            self.g.krok(0, [deska])
        self.assertTrue(self.g.na_ziemi)

    def test_zapis_i_wczytanie(self):
        with tempfile.TemporaryDirectory() as folder:
            plik = Path(folder) / "mapa.json"
            mapa = [pygame.Rect(1, 2, 30, 40),
                    Platforma((100, 100, 80, 40), ELIPSA, 30),
                    Platforma((-100, 300, 300, 30), kat=90)]
            zapisz_mape(plik, mapa)
            wczytana = wczytaj_mape(plik)
            self.assertEqual(wczytana, mapa)
            self.assertEqual([getattr(p, "kat", 0) for p in wczytana], [0, 30, 90])
            self.assertIs(type(wczytana[0]), pygame.Rect)
            plik.write_text('[[1, 2, 30, 40, "gwiazda", 0]]')
            self.assertEqual(wczytaj_mape(plik), domyslna_mapa())

    def test_edytor_ksztalt_obrot_i_rozmiar(self):
        e = Edytor([pygame.Rect(400, 300, 200, 40)])
        e.zmien_ksztalt((500, 320))
        self.assertEqual(e.platformy[0].ksztalt, ELIPSA)
        e.zmien_ksztalt((500, 320))
        self.assertIs(type(e.platformy[0]), pygame.Rect)
        e.obroc_platforme((500, 320), 6)
        self.assertEqual(e.platformy[0].kat, 90)
        # Po obrocie o 90 stopni prawy koniec deski jest na dole.
        e.chwyc((500, 418))
        e.przeciagnij((500, 468))
        e.pusc()
        p = e.platformy[0]
        self.assertEqual((p.w, p.h, p.center), (250, 40, (500, 345)))

    def test_edytor_przez_zdarzenia(self):
        with tempfile.TemporaryDirectory() as folder:
            gra = Gra(Path(folder) / "mapa.json", od_razu=True)

            def zdarzenie(typ, **dane):
                gra.obsluz(pygame.Event(typ, dane))

            zdarzenie(pygame.KEYDOWN, key=pygame.K_TAB)
            zdarzenie(pygame.MOUSEMOTION, pos=(300, 515))
            zdarzenie(pygame.KEYDOWN, key=pygame.K_k)
            zdarzenie(pygame.MOUSEWHEEL, y=-1)
            gra.rysuj()
            p = gra.platformy[1]
            self.assertEqual((p.ksztalt, p.kat), (ELIPSA, 15))
            zdarzenie(pygame.KEYDOWN, key=pygame.K_TAB)
            gra.rysuj()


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
        gra = Gra(self.plik, od_razu=True)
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
        gra = Gra(self.plik, od_razu=True)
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


class TestBroniWGrze(unittest.TestCase):
    """Cały przebieg z bronią: podniesienie, atak, zużycie, wygrana i sprzątanie."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.plik = Path(folder.name) / "mapa.json"
        self.plik.write_text("[[0, 620, 1280, 40]]")
        self.gra = Gra(self.plik, od_razu=True)
        self.a, self.b = self.gra.gracze
        self.postaw(100, 1000)
        self.zagrane = []
        self.gra.dzwieki.graj = self.zagrane.append
        self.gra.bronie.do_pojawienia = 1000
        self.kroki(5)

    def postaw(self, xa, xb):
        self.a.cialo.midbottom, self.b.cialo.midbottom = (xa, 620), (xb, 620)
        self.a.zwrot, self.b.zwrot = 1, -1

    def daj(self, gracz, rodzaj, zostalo=None):
        self.gra.bronie.trzymane[gracz.numer] = Trzymana(
            rodzaj, zostalo or RODZAJE[rodzaj].uzycia)

    def kroki(self, ile):
        for _ in range(ile):
            self.gra.krok()
            if not _ % 5:
                self.gra.rysuj()

    def klawisz(self, klawisz):
        self.gra.obsluz(pygame.Event(pygame.KEYDOWN, {"key": klawisz}))

    def test_spada_podniesienie_atak_i_zuzycie(self):
        self.gra.bronie.do_pojawienia = 0
        los = self.gra.bronie.los
        with mock.patch.object(los, "choice", return_value=(300, 0, 620)), \
                mock.patch.object(los, "choices", return_value=[WLOCZNIA]):
            self.kroki(1)
        self.assertEqual(len(self.gra.bronie.lezace), 1)
        self.gra.bronie.do_pojawienia = 1000
        self.kroki(250)
        self.assertFalse(self.gra.bronie.lezace[0].spada)
        with mock.patch.object(self.gra, "ruch_gracza", lambda numer, _: 1 - numer):
            self.kroki(90)
        self.assertEqual(self.zagrane, ["podniesienie"])
        bron = self.gra.bronie.bron(self.a)
        self.assertEqual(bron.rodzaj, WLOCZNIA)
        self.assertIs(self.gra.animatory[0].bron, bron)
        self.assertIsNone(self.gra.animatory[1].bron)

        uzycia = RODZAJE[WLOCZNIA].uzycia
        for i in range(uzycia):
            self.a.vx = self.b.odrzut = 0
            self.b.zycie = 100
            self.postaw(500, 560)
            self.kroki(70)
            self.zagrane.clear()
            self.postaw(500, 560)
            self.klawisz(pygame.K_c)
            self.kroki(30)
            self.assertEqual(self.b.zycie, 80)
            oczekiwane = ["mocne_trafienie", "wlocznia"] + ["pekniecie"] * (i == uzycia - 1)
            self.assertEqual(
                sorted(d for d in self.zagrane if d != "ladowanie"), sorted(oczekiwane))
        self.assertIsNone(self.gra.bronie.bron(self.a))
        self.assertIsNone(self.gra.animatory[0].bron)
        # Wracają pięści.
        self.kroki(100)
        self.b.zycie = 100
        self.postaw(500, 540)
        self.klawisz(pygame.K_c)
        self.kroki(3)
        self.assertEqual(self.b.zycie, 90)

    def test_strzal_zatrzymuje_gre_na_chwile_i_wygrywa(self):
        self.daj(self.a, PISTOLET)
        self.b.zycie = 20
        self.postaw(300, 500)
        self.klawisz(pygame.K_c)
        self.kroki(1)
        self.assertEqual(self.zagrane, ["strzal"])
        for _ in range(60):
            self.gra.krok()
            if self.gra.koniec:
                break
        self.assertEqual(self.gra.koniec, "Wygrywa niebieski!")
        self.assertGreater(self.gra.stop, 0)
        self.assertTrue(self.gra.animatory[1].oberwie_mocno)
        self.assertEqual(self.gra.menu.mecz.wynik, [1, 0])
        self.assertEqual(sorted(self.zagrane), ["mocne_trafienie", "strzal", "wygrana"])
        # Nowa runda zaczyna się bez broni.
        self.kroki(420)
        self.assertIsNone(self.gra.koniec)
        self.assertEqual(self.gra.bronie.trzymane, {})
        self.assertEqual(self.gra.menu.mecz.wynik, [1, 0])

    def test_wygrana_meczu_bronia(self):
        self.gra.menu.mecz.wynik = [2, 0]
        self.daj(self.a, MIECZ)
        self.b.zycie = 10
        self.postaw(500, 550)
        self.klawisz(pygame.K_c)
        self.kroki(420)
        self.assertTrue(self.gra.w_menu)
        self.assertEqual(self.gra.menu.ekran, "koniec")

    def test_jednoczesne_trafienia_bronia_to_remis(self):
        for g in (self.a, self.b):
            self.daj(g, MIECZ)
            g.zycie = 20
        self.postaw(500, 550)
        self.klawisz(pygame.K_c)
        self.klawisz(pygame.K_COMMA)
        self.kroki(20)
        self.assertEqual(self.gra.koniec, "Remis!")
        self.assertEqual(self.zagrane.count("mocne_trafienie"), 1)
        self.assertEqual(self.zagrane.count("miecz"), 1)

    def test_zmiana_platform_usuwa_bronie(self):
        """Tab w trakcie meczu: nowa platforma mogłaby powstać na broni."""
        self.gra.bronie.lezace.append(Lezaca(MIECZ, 700, 620, 620))
        self.gra.bronie.pociski.append(Pocisk(300, 200, 1, 0))
        self.daj(self.a, WLOCZNIA)
        self.klawisz(pygame.K_TAB)
        self.kroki(30)
        for typ, dane in (
            (pygame.MOUSEBUTTONDOWN, {"button": 1, "pos": (640, 500)}),
            (pygame.MOUSEMOTION, {"pos": (760, 620)}),
            (pygame.MOUSEBUTTONUP, {"button": 1, "pos": (760, 620)}),
        ):
            self.gra.obsluz(pygame.Event(typ, dane))
        self.klawisz(pygame.K_TAB)
        b = self.gra.bronie
        self.assertEqual((b.lezace, b.pociski, b.trzymane), ([], [], {}))
        # Następna broń zna już nową platformę.
        self.kroki(1)
        self.assertFalse([m for m in b._miejsca if 640 < m[0] < 760 and m[2] > 500])

    def test_nowy_mecz_po_zmianie_mapy_bez_starych_broni(self):
        self.gra.bronie.lezace.append(Lezaca(MIECZ, 700, 620, 620))
        self.klawisz(pygame.K_ESCAPE)
        czas = self.gra.bronie.do_pojawienia
        self.kroki(60)
        self.assertEqual(self.gra.bronie.do_pojawienia, czas)  # w menu broń nie spada
        self.gra.zacznij_mecz()
        self.assertEqual(self.gra.bronie.lezace, [])

    def test_przycisk_start_na_padzie_wraca_do_menu(self):
        start = pygame.Event(pygame.JOYBUTTONDOWN, {"button": 7, "instance_id": 0})
        self.gra.obsluz(start)
        self.assertTrue(self.gra.w_menu)
        self.gra.obsluz(start)  # w menu nic nie robi
        self.assertTrue(self.gra.w_menu and self.gra.dziala)
        self.gra.zacznij_mecz()
        self.gra.koniec = "Remis!"
        self.gra.obsluz(start)
        self.assertTrue(self.gra.w_menu)


if __name__ == "__main__":
    unittest.main()
