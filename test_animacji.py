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
    BIEG_CYKL, CIOSY, KONIEC_CIOSU, S_GLOWA, S_STOPA_L, S_STOPA_P, STOI, Animator, BezwladneCialo,
    Efekty, Malarz, poza_biegu, szkielet,
)
from bronie import (
    BAZOOKA, MIECZ, PISTOLET, PROMIEN_WYBUCHU, RODZAJE, WLOCZNIA, WYLOT_LUFY, Bronie, Trzymana, obszar_ataku, wysokosc_ataku,
)
from rysunki_broni import DLUGOSC, OS_LUFY
from ksztalty import ELIPSA, Platforma, wypchniecie, zakres_y
from gra import Gra
from swiat import SZEROKOSC, WYSOKOSC, Patyczak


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
        self.gra.bronie.los.seed(3)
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


class TestBroni(unittest.TestCase):
    """Jeden patyczak z bronią, kroki w tej samej kolejności co w grze."""

    def setUp(self):
        self.podloga = [pygame.Rect(0, 600, SZEROKOSC, 40)]
        self.g = Patyczak(0, "red")
        self.g.cialo.midbottom = 400, 600
        self.g.zwrot = 1
        self.efekty = Efekty()
        self.anim = Animator(self.efekty)
        self.anim.resetuj(self.g)
        self.bronie = Bronie(random.Random(1))

    def daj(self, rodzaj, zostalo=None):
        self.trzymana = Trzymana(rodzaj, zostalo or RODZAJE[rodzaj].uzycia)
        self.bronie.trzymane[0] = self.trzymana
        self.kroki(60)

    def krok(self, vx=0, kuca=False, stop=False):
        self.g.krok(vx, self.podloga, kuca)
        self.bronie.krok([self.g], self.podloga)
        self.anim.bron = self.bronie.bron(self.g)
        self.anim.krok(self.g, self.podloga, stop=stop)

    def kroki(self, ile, **jak):
        for _ in range(ile):
            self.krok(**jak)

    def czubek(self):
        x, y = self.anim._czubek(DLUGOSC[self.anim.rodzaj_broni])
        return self.anim.baza[0] + x, self.anim.baza[1] + y

    def test_czubek_siega_tam_gdzie_trafia(self):
        for rodzaj in (MIECZ, WLOCZNIA):
            for kuca in (False, True):
                for zwrot in (1, -1):
                    with self.subTest(rodzaj=rodzaj, kuca=kuca, zwrot=zwrot):
                        self.setUp()
                        self.g.zwrot = zwrot
                        self.daj(rodzaj)
                        self.kroki(40, kuca=kuca)
                        self.g.uderz()
                        najdalej = 0, 0
                        for _ in range(40):
                            self.krok(kuca=kuca)
                            if self.trzymana.faza()[0] == "cios":
                                x, y = self.czubek()
                                najdalej = max(najdalej, ((x - self.g.cialo.centerx) * zwrot, y))
                        obszar = obszar_ataku(self.g, zwrot, RODZAJE[rodzaj].zasieg)
                        self.assertAlmostEqual(najdalej[0], obszar.w, delta=6)
                        self.assertAlmostEqual(najdalej[1], wysokosc_ataku(self.g), delta=6)

    def test_miecz_w_kucki_nie_wchodzi_w_podloge(self):
        self.daj(MIECZ)
        self.kroki(40, kuca=True)
        for _ in range(3):
            self.g.uderz()
            for _ in range(60):
                self.krok(kuca=True)
                self.assertLess(self.czubek()[1], 602)

    def test_pokonany_upuszcza_bron(self):
        self.daj(WLOCZNIA)
        while self.g.zycie > 0:
            self.g.oberwij(1)
        self.krok()
        self.assertIsNotNone(self.anim.cialo)
        self.assertFalse(self.anim.widac_bron)
        self.assertEqual(self.anim.upuszczona.rodzaj, WLOCZNIA)
        self.kroki(60)
        self.assertLessEqual(self.anim.upuszczona.y, 600)
        self.kroki(200)
        self.assertIsNone(self.anim.upuszczona)

    def test_zuzyta_wlocznia_peka_w_ciosie_i_wracaja_piesci(self):
        self.daj(WLOCZNIA)
        self.g.uderz()
        while self.trzymana.faza()[0] != "cios":
            self.krok()
        del self.bronie.trzymane[0]
        self.krok(stop=True)
        self.assertTrue(self.anim.widac_bron)  # cios jeszcze dolatuje do celu
        self.kroki(10)
        self.assertFalse(self.anim.widac_bron)
        self.assertTrue(any(c[0] in ("stal", "drewno") for c in self.efekty.czastki))
        self.kroki(80)
        self.assertIsNone(self.anim.rodzaj_broni)
        self.g.uderz()
        self.krok()
        # Pięści rozstrzyga gra; animacja rusza od wyzerowania od_ciosu.
        self.g.od_ciosu = 0.0
        self.anim.krok(self.g, self.podloga)
        self.assertIsNotNone(self.anim.cios)

    def test_pusty_pistolet_wypada_po_ostatnim_strzale(self):
        self.daj(PISTOLET, 1)
        self.g.uderz()
        self.krok()
        self.assertTrue(self.anim.widac_bron)
        self.kroki(80)
        self.assertIsNone(self.anim.rodzaj_broni)
        self.assertEqual(self.anim.upuszczona.rodzaj, PISTOLET)

    def test_nowa_runda_czysci_bron(self):
        self.daj(MIECZ)
        self.anim.bron = None
        self.anim.resetuj(self.g)
        self.assertFalse(self.anim.widac_bron)
        self.assertIsNone(self.anim.upuszczona)

    def test_losowe_ruchy_z_bronia_sa_plynne(self):
        random.seed(5)
        vx, kuca = 0, False
        for i in range(6000):
            if i % 300 == 0:
                rodzaj = random.choice(list(RODZAJE))
                self.trzymana = self.bronie.trzymane[0] = Trzymana(rodzaj, 3)
            if i % 25 == 0:
                vx, kuca = random.choice((-1, 0, 1)), random.random() < 0.2
                if random.random() < 0.7:
                    random.choice((self.g.skocz, self.g.uderz))()
            self.krok(vx=vx, kuca=kuca)
            if i % 300 == 150 and self.g.zycie > 0:
                self.efekty.wybuch(self.g.cialo.centerx + 30, self.g.cialo.centery, 100)
                self.g.zycie = 100
                self.g.oberwij(-1)
                self.g.odrzut, self.g.vy = -650, -380
            self.efekty.krok()
            skok = max(math.dist(p, q) for p, q in zip(self.anim.stawy, self.anim.p_stawy))
            self.assertLess(skok, 22, f"{self.anim.stan}, krok {i}")


    def test_pistolet_wyrzuca_luske_i_cofa_zamek(self):
        self.daj(PISTOLET)
        self.g.uderz()
        zamek = []
        for i in range(40):
            self.krok()
            zamek.append(Malarz._wyglad(self.anim)[0])
        self.assertEqual(sum(c[0] == "luska" for c in self.efekty.czastki), 1)
        self.assertEqual(max(zamek[:6]), 3)
        self.assertEqual(zamek[-1], 0)

    def test_lufa_jest_tam_gdzie_startuje_pocisk(self):
        for kuca in (False, True):
            for zwrot in (1, -1):
                with self.subTest(kuca=kuca, zwrot=zwrot):
                    self.setUp()
                    self.g.zwrot = zwrot
                    self.daj(PISTOLET)
                    self.kroki(40, kuca=kuca)
                    self.g.uderz()
                    self.krok(kuca=kuca)
                    x, y = self.anim._punkt_broni(DLUGOSC[PISTOLET], OS_LUFY[PISTOLET])
                    self.assertAlmostEqual((x - self.g.cialo.centerx) * zwrot, WYLOT_LUFY, delta=6)
                    self.assertAlmostEqual(y, wysokosc_ataku(self.g), delta=6)

    def test_bazooka_po_strzale_jest_pusta(self):
        self.daj(BAZOOKA)
        self.assertEqual(Malarz._wyglad(self.anim)[0], 0)
        self.g.uderz()
        self.kroki(20)
        self.assertEqual(Malarz._wyglad(self.anim)[0], 1)
        self.kroki(150)
        self.assertEqual(Malarz._wyglad(self.anim)[0], 0)  # druga rakieta załadowana

    def test_rysowanie_nie_ucina_postaci_ani_broni(self):
        malarz, ekran = Malarz(), pygame.Surface((SZEROKOSC, WYSOKOSC))
        for rodzaj in (None, *RODZAJE):
            for ruch, kuca, skok in ((0, False, False), (-1, False, True), (0, True, False)):
                with self.subTest(rodzaj=rodzaj, ruch=ruch, kuca=kuca):
                    self.setUp()
                    if rodzaj:
                        self.daj(rodzaj)
                    if skok:
                        self.g.skocz()
                    for i in range(120):
                        if i % 45 == 5:
                            self.g.uderz()
                        self.krok(ruch, kuca=kuca)
                        if i % 3 == 0:
                            malarz.rysuj(ekran, self.anim, (60, 190, 255), (0, 0, 0))
                            narysowane = malarz.plotno.get_bounding_rect()
                            # Rozmyty brzeg krótszy niż piksel gry może wystawać.
                            self.assertTrue(
                                malarz.zajete.inflate(6, 6).contains(narysowane),
                                (i, malarz.zajete, narysowane))

    def test_twarz_widac_przed_kazda_bronia(self):
        """Oko i cała głowa są przed bronią w spoczynku i w każdej chwili ataku."""
        malarz, ekran = Malarz(), pygame.Surface((SZEROKOSC, WYSOKOSC))
        for rodzaj in RODZAJE:
            for zwrot in (1, -1):
                with self.subTest(rodzaj=rodzaj, zwrot=zwrot):
                    self.setUp()
                    self.g.zwrot = zwrot
                    self.g.kolor = (60, 190, 255)
                    self.daj(rodzaj)
                    self.g.uderz()
                    for i in range(60):
                        self.krok()
                        if i % 5:
                            continue
                        ekran.fill("black")
                        malarz.rysuj(ekran, self.anim, self.g.kolor, (0, 0, 0))
                        gx, gy = self.anim.stawy[S_GLOWA]
                        x, y = self.anim.baza[0] + gx, self.anim.baza[1] + gy
                        for dx, dy in ((-5 * zwrot, 0), (0, 5), (0, -6)):
                            r, g, b = ekran.get_at((round(x + dx), round(y + dy)))[:3]
                            self.assertTrue(b > 150 and r < 110 or r + g + b < 200, (i, r, g, b))

    def test_bazooka_strzela_z_konca_lufy_i_odrzuca(self):
        for kuca in (False, True):
            for zwrot in (1, -1):
                with self.subTest(kuca=kuca, zwrot=zwrot):
                    self.setUp()
                    self.g.zwrot = zwrot
                    self.daj(BAZOOKA)
                    self.kroki(40, kuca=kuca)
                    self.g.uderz()
                    self.krok(kuca=kuca)
                    self.assertTrue(any(c[0] == "dym" for c in self.efekty.czastki))
                    self.assertTrue(all(  # podmuch leci do tyłu
                        (c[1] - self.g.cialo.centerx) * zwrot < 0 for c in self.efekty.czastki))
                    self.kroki(1, kuca=kuca)
                    wylot = (self.czubek()[0] - self.g.cialo.centerx) * zwrot
                    self.assertAlmostEqual(wylot, WYLOT_LUFY, delta=9)
                    self.kroki(10, kuca=kuca)
                    self.assertLess(self.anim.kat_broni, -0.25)  # lufę podrzuca
                    self.kroki(200, kuca=kuca)
                    self.assertGreater(self.anim.kat_broni, -0.2)

    def test_wybuch_odrzuca_pokonanego_dalej_niz_cios(self):
        drogi = []
        for wybuch in (False, True):
            self.setUp()
            self.podloga = [pygame.Rect(0, 600, SZEROKOSC, 40)]
            self.g.zycie = 10
            self.g.oberwij(1)
            self.anim.oberwie_mocno = True
            if wybuch:
                self.efekty.wybuch(360, 570, PROMIEN_WYBUCHU)
                self.g.odrzut, self.g.vy = 650, -380
            najdalej = 0
            for _ in range(90):
                self.anim.krok(self.g, self.podloga)
                najdalej = max(najdalej, self.anim.baza[0] - 400)
            drogi.append(najdalej)
        self.assertGreater(drogi[1], 1.4 * drogi[0])

    def test_zywy_po_wybuchu_koziolkuje_i_wraca(self):
        self.g.oberwij(-1)
        self.efekty.wybuch(440, 570, PROMIEN_WYBUCHU)
        self.g.odrzut, self.g.vy = -650, -380
        self.kroki(20)
        self.assertGreater(abs(self.anim.obrot), 0.8)
        for _ in range(200):
            self.krok()
            skok = max(math.dist(p, q) for p, q in zip(self.anim.stawy, self.anim.p_stawy))
            self.assertLess(skok, 22, self.anim.stan)
        self.assertEqual(self.anim.stan, "stoi")


class TestWybuchu(unittest.TestCase):
    def setUp(self):
        random.seed(4)
        self.efekty = Efekty()
        self.ekran = pygame.Surface((SZEROKOSC, WYSOKOSC))

    def rysuj(self):
        self.ekran.fill("black")
        self.efekty.rysuj(self.ekran)

    def jasne(self, ramka):
        lewa, gora, szerokosc, wysokosc = ramka
        return sum(
            max(self.ekran.get_at((x, y))[:3]) > 60
            for x in range(lewa, lewa + szerokosc, 4) for y in range(gora, gora + wysokosc, 4))

    def test_znika_po_okolo_sekundzie(self):
        self.efekty.wybuch(600, 300, 100)
        for _ in range(130):
            self.efekty.krok()
        self.rysuj()
        self.assertFalse(self.efekty.wybuchy)
        self.assertEqual(self.jasne((400, 100, 400, 400)), 0)

    def test_fala_konczy_sie_na_promieniu_razenia(self):
        self.efekty.wybuch(600, 300, 100)
        self.efekty.wybuchy[0].odlamki = []
        for i in range(60):
            self.efekty.krok()
            self.rysuj()
            if i == 20:
                self.assertGreater(max(self.ekran.get_at((600 + d, 300))[0]
                                       for d in range(97, 102)), 150)
            for dx, dy in ((104, 0), (-104, 0), (0, 104), (0, -104)):
                self.assertEqual(self.ekran.get_at((600 + dx, 300 + dy))[:3], (0, 0, 0))

    def test_przy_krawedzi_widac_po_obu_stronach(self):
        self.efekty.wybuch(10, 300, 100)
        for _ in range(15):
            self.efekty.krok()
        self.rysuj()
        self.assertGreater(self.jasne((0, 200, 100, 200)), 80)
        self.assertGreater(self.jasne((SZEROKOSC - 85, 200, 85, 200)), 80)

    def test_nie_blyska_na_cala_plansze(self):
        self.efekty.wybuch(600, 300, 100)
        for _ in range(12):
            self.efekty.krok()
            self.rysuj()
            jasne = self.jasne((0, 0, SZEROKOSC, WYSOKOSC)) * 16
            self.assertLess(jasne, 0.05 * SZEROKOSC * WYSOKOSC)

    def test_dym_rakiety_zostaje_i_gasnie(self):
        for i in range(20):
            self.efekty.dym_rakiety(300 + 4 * i, 300, 1)
        self.assertGreater(len(self.efekty.czastki), 5)
        for _ in range(100):
            self.efekty.krok()
        self.assertFalse(self.efekty.czastki)

    def test_niedawny_wybuch_dziala_przez_krawedz_i_szybko_mija(self):
        self.efekty.wybuch(5, 300, 100)
        self.assertIsNotNone(self.efekty.niedawny_wybuch(SZEROKOSC - 20, 300))
        self.assertIsNone(self.efekty.niedawny_wybuch(600, 300))
        for _ in range(40):
            self.efekty.krok()
        self.assertIsNone(self.efekty.niedawny_wybuch(5, 300))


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
