"""Testy: .\\.venv\\Scripts\\python.exe -m unittest test_bronie"""

import random
import time
import unittest

import pygame

import bronie as modul
from bronie import (
    MAKS_LEZACYCH, MIECZ, ODSTEP_POJAWIANIA, PISTOLET, RODZAJE, WLOCZNIA,
    Bronie, Lezaca, Pocisk, Trzymana, miejsca_ladowania, osiagalne,
)
from ksztalty import ELIPSA, PROSTOKAT, utworz, wolne
from swiat import (
    KROK, MAKS_ZYCIE, OBRAZENIA, SZEROKOSC, WYSOKOSC, Patyczak, domyslna_mapa,
    rozstrzygnij_ciosy, zawiniete,
)

PODLOGA = pygame.Rect(0, 620, SZEROKOSC, 40)


class Podstawa(unittest.TestCase):
    def setUp(self):
        self.mapa = [PODLOGA]
        self.b = Bronie(random.Random(1))
        self.gracze = [Patyczak(i, "red") for i in range(4)]
        for i, g in enumerate(self.gracze):
            self.postaw(g, 100 + 300 * i)

    def postaw(self, g, x, spod=620):
        g.cialo.midbottom = (x, spod)

    def daj(self, g, rodzaj, zostalo=None):
        self.b.trzymane[g.numer] = Trzymana(rodzaj, zostalo or RODZAJE[rodzaj].uzycia)

    def kroki(self, ile, gracze=None):
        """Same bronie; gracze stoją w miejscu."""
        zdarzenia = []
        for _ in range(ile):
            for g in self.gracze:
                g.od_ciosu += KROK
            zdarzenia += self.b.krok(gracze or self.gracze, self.mapa)
        return zdarzenia

    def typy(self, zdarzenia, *pomin):
        return [z.typ for z in zdarzenia if z.typ not in pomin]

    def atak(self, g):
        """Jeden cały atak razem z odpoczynkiem."""
        g.od_ciosu = 1.0
        g.uderz()
        return self.kroki(70)


class TestPojawiania(Podstawa):
    def test_co_ok_10_s_i_najwyzej_dwie(self):
        zdarzenia = []
        for krok in range(int(60 / KROK)):
            for z in self.b.krok(self.gracze[:0], self.mapa):
                zdarzenia.append((krok * KROK, z.typ))
            self.assertLessEqual(len(self.b.lezace), MAKS_LEZACYCH)
        self.assertEqual(zdarzenia, [])  # nikt nie żyje, więc nie ma dla kogo

        self.b.nowa_runda()
        for g in self.gracze:
            self.postaw(g, 640)
        czasy = []
        for krok in range(int(60 / KROK)):
            # Gracze już uzbrojeni, więc nikt nie podnosi.
            for g in self.gracze:
                self.b.trzymane.setdefault(g.numer, Trzymana(MIECZ, 10))
            for z in self.b.krok(self.gracze, self.mapa):
                if z.typ == "pojawienie":
                    czasy.append(krok * KROK)
        self.assertEqual(len(czasy), MAKS_LEZACYCH)
        od, do = ODSTEP_POJAWIANIA
        for odstep in (czasy[0], czasy[1] - czasy[0]):
            self.assertTrue(od - 0.1 <= odstep <= do + 0.1)

    def test_spada_i_laduje_na_powierzchni(self):
        mapy = {
            "domyślna": domyslna_mapa(),
            "kształty": [
                utworz((100, 500, 300, 120), ELIPSA),
                utworz((500, 450, 300, 40), PROSTOKAT, 30),
                utworz((900, 300, 200, 90), ELIPSA, 120),
                pygame.Rect(0, 660, SZEROKOSC, 40),
            ],
        }
        for nazwa, mapa in mapy.items():
            with self.subTest(mapa=nazwa):
                przeszkody = zawiniete(mapa)
                for i, g in enumerate(self.gracze):
                    g.wstaw(mapa)
                miejsca = miejsca_ladowania(mapa, osiagalne(self.gracze, mapa))
                self.assertGreater(len(miejsca), 20)
                for x, start, y in miejsca:
                    ramka = Lezaca(MIECZ, x, y, y).obszar
                    self.assertTrue(wolne(ramka, przeszkody))
                    self.assertFalse(wolne(ramka.move(0, 1), przeszkody))
                    self.assertTrue(0 < ramka.top and ramka.bottom < WYSOKOSC)
                    # Cała droga z góry jest wolna.
                    tor = pygame.FRect(ramka.x, 0, ramka.w, y)
                    self.assertTrue(start or wolne(tor, przeszkody))

    def test_wszystkie_rodzaje_wypadaja(self):
        rodzaje = set()
        for _ in range(40):
            self.b.nowa_runda()
            self.b.do_pojawienia = 0
            rodzaje |= {z.rodzaj for z in self.kroki(1) if z.typ == "pojawienie"}
        self.assertEqual(rodzaje, set(RODZAJE))

    def test_mapa_bez_podlogi_i_pusta(self):
        waska = [pygame.Rect(600, 400, 60, 30)]
        for g in self.gracze:
            g.wstaw(waska)
        miejsca = miejsca_ladowania(waska, osiagalne(self.gracze, waska))
        self.assertTrue(miejsca)
        self.assertTrue(all(572 < x < 688 and y == 400 for x, _, y in miejsca))
        self.mapa = []
        self.b.nowa_runda()
        self.kroki(int(30 / KROK))
        self.assertEqual(self.b.lezace, [])

    def test_nie_laduje_w_niedostepnym_miejscu(self):
        # Pełna podłoga i półka tak wysoko, że nie da się na nią doskoczyć.
        wysoka = pygame.Rect(500, 200, 200, 30)
        mapa = [PODLOGA, wysoka]
        self.assertNotIn(200, {y for _, _, y in miejsca_ladowania(
            mapa, osiagalne(self.gracze, mapa))})
        # Schodek pośrodku drogi otwiera dostęp, tak samo jak dziura w podłodze.
        for zmiana in (
            [PODLOGA, wysoka, pygame.Rect(300, 510, 100, 20), pygame.Rect(480, 405, 100, 20),
             pygame.Rect(300, 300, 100, 20)],
            [pygame.Rect(0, 620, 500, 40), wysoka],
        ):
            self.assertIn(200, {y for _, _, y in miejsca_ladowania(
                zmiana, osiagalne(self.gracze, zmiana))})

    def test_ciasna_szczelina_i_polka_pod_sama_gora(self):
        # Między ścianami jest za wąsko, a pod sufitem broń zaczyna spadać pod nim.
        mapa = [PODLOGA, pygame.Rect(400, 300, 50, 320), pygame.Rect(470, 300, 50, 320),
                pygame.Rect(800, 0, 200, 30)]
        miejsca = miejsca_ladowania(mapa, osiagalne(self.gracze, mapa))
        self.assertFalse([m for m in miejsca if 450 < m[0] < 470 and m[2] == 620])
        pod_polka = [m for m in miejsca if 814 <= m[0] <= 986]
        self.assertTrue(pod_polka)
        self.assertTrue(all(start >= 30 and y == 620 for _, start, y in pod_polka))

    def test_czas_liczenia_miejsc(self):
        mapa = domyslna_mapa() + [
            utworz((60 * i, 80 + 40 * i, 200, 60), ELIPSA, 15 * i) for i in range(1, 9)
        ]
        czasy = []
        for _ in range(3):  # pod obciążeniem pojedynczy pomiar bywa zawyżony
            start = time.process_time()  # czas procesora, niezależny od innych programów
            miejsca_ladowania(mapa, osiagalne(self.gracze, mapa))
            czasy.append(time.process_time() - start)
        self.assertLess(min(czasy), 0.5)


class TestPodnoszenia(Podstawa):
    def poloz(self, x, rodzaj=MIECZ, y=620):
        self.b.lezace.append(Lezaca(rodzaj, x, y, 620))

    def test_wejscie_podnosi(self):
        self.poloz(500, PISTOLET)
        self.assertEqual(self.kroki(3), [])
        self.postaw(self.gracze[0], 480)
        self.assertEqual(self.typy(self.kroki(2)), ["podniesienie"])
        self.assertEqual(self.b.bron(self.gracze[0]).rodzaj, PISTOLET)
        self.assertEqual(self.b.bron(self.gracze[0]).zostalo, 6)
        self.assertEqual(self.b.lezace, [])

    def test_uzbrojony_i_martwy_nie_podnosza(self):
        self.poloz(100)
        self.daj(self.gracze[0], WLOCZNIA)
        self.kroki(5)
        self.assertEqual(self.b.bron(self.gracze[0]).rodzaj, WLOCZNIA)
        self.b.trzymane.clear()
        self.gracze[0].zycie = 0
        self.kroki(5)
        self.assertEqual(len(self.b.lezace), 1)

    def test_spadajacej_nie_mozna_podniesc(self):
        self.poloz(100, y=590)
        self.assertEqual(self.kroki(3), [])
        self.assertEqual(self.typy(self.kroki(30)), ["ladowanie", "podniesienie"])

    def test_blizszy_wygrywa_a_przy_remisie_los(self):
        a, b = self.gracze[:2]
        self.poloz(500)
        self.postaw(a, 480)
        self.postaw(b, 510)
        self.kroki(1)
        self.assertIsNotNone(self.b.bron(b))
        self.postaw(b, 520)
        zwyciezcy = set()
        for _ in range(30):
            self.b.trzymane.clear()
            self.poloz(500)
            self.kroki(1)
            zwyciezcy |= set(self.b.trzymane)
        self.assertEqual(zwyciezcy, {0, 1})

    def test_przez_krawedz(self):
        self.poloz(5)
        self.postaw(self.gracze[3], SZEROKOSC - 10)
        self.kroki(1)
        self.assertIsNotNone(self.b.bron(self.gracze[3]))


class TestBroniBialej(Podstawa):
    def pojedynek(self, rodzaj, odstep):
        """Czy atak trafia przeciwnika, gdy między ciałami jest podany odstęp."""
        a, b = self.gracze[:2]
        self.daj(a, rodzaj)
        self.postaw(b, a.cialo.centerx + 28 + odstep)
        b.zycie = MAKS_ZYCIE
        self.atak(a)
        return MAKS_ZYCIE - b.zycie

    def test_obrazenia_i_zasieg(self):
        for rodzaj, zasieg in ((WLOCZNIA, 60), (MIECZ, 45)):
            with self.subTest(rodzaj=rodzaj):
                self.assertEqual(self.pojedynek(rodzaj, zasieg - 1), 2 * OBRAZENIA)
                self.assertEqual(self.pojedynek(rodzaj, zasieg + 1), 0)
                self.assertEqual(self.pojedynek(rodzaj, 0), 2 * OBRAZENIA)

    def test_odrzut_od_napastnika(self):
        a, b = self.gracze[:2]
        self.daj(a, MIECZ)
        self.postaw(b, a.cialo.centerx - 50)
        a.zwrot = -1
        self.atak(a)
        self.assertLess(b.odrzut, 0)

    def test_miecz_szybszy_od_wloczni(self):
        ataki = {}
        a = self.gracze[0]
        for rodzaj in (WLOCZNIA, MIECZ):
            self.daj(a, rodzaj)
            ile = 0
            for _ in range(int(3 / KROK)):
                a.uderz()  # trzymanie tempa najszybciej, jak się da
                ile += self.typy(self.kroki(1)).count("atak")
            ataki[rodzaj] = ile
            self.b.trzymane.clear()
        self.assertGreater(ataki[MIECZ], ataki[WLOCZNIA])

    def test_zuzycie_po_trafieniach_a_nie_po_pudlach(self):
        a, b = self.gracze[:2]
        for rodzaj, trafien in ((WLOCZNIA, 3), (MIECZ, 4)):
            with self.subTest(rodzaj=rodzaj):
                self.daj(a, rodzaj)
                self.postaw(b, 700)
                for _ in range(15):
                    self.atak(a)
                self.assertEqual(self.b.bron(a).zostalo, trafien)
                self.postaw(b, a.cialo.centerx + 40)
                zdarzenia = []
                for i in range(trafien):
                    self.assertIsNotNone(self.b.bron(a))
                    b.zycie = MAKS_ZYCIE
                    zdarzenia += self.atak(a)
                self.assertIsNone(self.b.bron(a))
                self.assertEqual(self.typy(zdarzenia).count("trafienie"), trafien)
                # Nowa broń może w tym czasie spaść na planszę; to nie dotyczy ataku.
                ataku = [t for t in self.typy(zdarzenia) if t not in ("pojawienie", "ladowanie")]
                self.assertEqual(ataku[-1], "zuzycie")
                self.assertEqual(self.typy(zdarzenia).count("zuzycie"), 1)

    def test_jeden_atak_trafia_kazdego_raz(self):
        a, b, c = self.gracze[:3]
        self.daj(a, WLOCZNIA)
        self.postaw(b, 140)
        self.postaw(c, 160)
        self.atak(a)
        self.assertEqual((b.zycie, c.zycie), (10, 10))
        self.assertEqual(self.b.bron(a).zostalo, 1)

    def test_kucanie(self):
        a, b = self.gracze[:2]
        for rodzaj in (WLOCZNIA, MIECZ):
            with self.subTest(rodzaj=rodzaj):
                b.ustaw_kucanie(True, [])
                self.assertEqual(self.pojedynek(rodzaj, 10), 0)
                a.ustaw_kucanie(True, [])
                self.assertEqual(self.pojedynek(rodzaj, 10), 2 * OBRAZENIA)
                b.ustaw_kucanie(False, [])
                self.assertEqual(self.pojedynek(rodzaj, 10), 2 * OBRAZENIA)
                a.ustaw_kucanie(False, [])

    def test_przeszkoda_oslania(self):
        for sciana in (pygame.Rect(125, 540, 20, 80), utworz((115, 550, 40, 70), ELIPSA)):
            self.mapa = [PODLOGA, sciana]
            self.assertEqual(self.pojedynek(WLOCZNIA, 45), 0)

    def test_przez_krawedz(self):
        a, b = self.gracze[:2]
        self.daj(a, WLOCZNIA)
        self.postaw(a, SZEROKOSC - 20)
        self.postaw(b, 40)
        self.atak(a)
        self.assertEqual(b.zycie, 10)

    def test_jednoczesne_trafienia(self):
        a, b = self.gracze[:2]
        for g in (a, b):
            self.daj(g, MIECZ)
            g.zycie = 1
            g.uderz()
        self.postaw(b, 150)
        b.zwrot = -1
        self.kroki(20)
        self.assertEqual((a.zycie, b.zycie), (0, 0))

    def test_piesci_nie_bija_razem_z_bronia(self):
        a, b, c = self.gracze[:3]
        self.daj(a, WLOCZNIA)
        self.postaw(b, 140)
        self.postaw(c, 700)
        a.uderz()
        self.b.krok(self.gracze, self.mapa)
        rozstrzygnij_ciosy(self.gracze, self.mapa)
        self.assertEqual(b.zycie, MAKS_ZYCIE)  # włócznia dopiero bierze zamach
        # Gracz bez broni nadal bije pięścią.
        self.postaw(c, 170)
        c.zwrot = -1
        c.uderz()
        self.b.krok(self.gracze, self.mapa)
        rozstrzygnij_ciosy(self.gracze, self.mapa)
        self.assertEqual(b.zycie, MAKS_ZYCIE - OBRAZENIA)

    def test_fazy_i_zwrot_dla_grafika(self):
        a = self.gracze[0]
        self.daj(a, WLOCZNIA)
        t = self.b.bron(a)
        self.assertEqual(t.faza(), ("spoczynek", 0.0))
        a.uderz()
        fazy = []
        for _ in range(80):
            self.kroki(1)
            nazwa, postep = t.faza()
            self.assertTrue(0 <= postep <= 1)
            if not fazy or fazy[-1] != nazwa:
                fazy.append(nazwa)
            if nazwa == "cios":
                a.zwrot = -1  # odwrócenie się nie obraca trwającego ataku
                self.assertEqual(t.zwrot(a), 1)
        self.assertEqual(fazy, ["zamach", "cios", "powrot", "spoczynek"])
        self.assertEqual(t.zwrot(a), -1)


class TestPistoletu(Podstawa):
    def test_szesc_strzalow(self):
        a = self.gracze[0]
        self.daj(a, PISTOLET)
        a.zwrot = -1
        self.mapa = [PODLOGA, pygame.Rect(20, 400, 20, 220)]
        zdarzenia = []
        for i in range(6):
            zdarzenia += self.atak(a)
        self.assertEqual(self.typy(zdarzenia).count("atak"), 6)
        self.assertEqual(self.typy(zdarzenia).count("zuzycie"), 1)
        self.assertIsNone(self.b.bron(a))
        self.assertEqual(self.typy(self.atak(a)), [])

    def test_trafia_najblizszego(self):
        a, b, c = self.gracze[:3]
        self.daj(a, PISTOLET)
        self.atak(a)
        self.assertEqual((b.zycie, c.zycie), (11, 12))
        self.assertGreater(b.odrzut, 0)
        self.assertEqual(self.b.pociski, [])

    def test_przeciwnik_i_sciana_tuz_przed_lufa(self):
        a, b = self.gracze[:2]
        self.daj(a, PISTOLET)
        self.postaw(b, 128)
        self.atak(a)
        self.assertEqual(b.zycie, 11)
        self.mapa = [PODLOGA, pygame.Rect(114, 400, 20, 220)]
        self.postaw(b, 150)
        self.atak(a)
        self.assertEqual(b.zycie, 11)

    def test_platformy_zatrzymuja(self):
        a, b = self.gracze[:2]
        for sciana in (
            pygame.Rect(250, 400, 20, 220),
            utworz((240, 480, 40, 140), ELIPSA),
            utworz((150, 560, 200, 20), PROSTOKAT, 75),
            pygame.Rect(200, 576, 100, 20),  # cienka półka na wysokości lufy
        ):
            with self.subTest(sciana=sciana):
                self.mapa = [PODLOGA, sciana]
                self.daj(a, PISTOLET)
                self.assertIn("odprysk", self.typy(self.atak(a)))
                self.assertEqual(b.zycie, 12)

    def test_przelatuje_nad_niska_przeszkoda(self):
        self.mapa = [PODLOGA, pygame.Rect(200, 600, 40, 20)]
        self.daj(self.gracze[0], PISTOLET)
        self.atak(self.gracze[0])
        self.assertEqual(self.gracze[1].zycie, 11)

    def test_nic_nie_przeskakuje_przy_zadnym_ustawieniu(self):
        """Najcieńsza ściana i najwęższy cel w każdym położeniu względem kroków pocisku."""
        a, b = self.gracze[:2]
        for i in range(40):
            for zwrot in (-1, 1):
                self.postaw(a, 600)
                a.zwrot = zwrot
                self.daj(a, PISTOLET)
                self.postaw(b, 600 + zwrot * (200 + i * 0.5))
                b.zycie = 12
                self.mapa = [PODLOGA]
                self.b.pociski.clear()
                a.od_ciosu = 1.0
                a.uderz()
                self.kroki(40, [a, b])
                self.assertEqual(b.zycie, 11)
                self.b.trzymane.clear()
                self.daj(a, PISTOLET)
                self.mapa = [PODLOGA, pygame.Rect(600 + zwrot * (100 + i), 500, 20, 120)]
                a.od_ciosu = 1.0
                a.uderz()
                self.kroki(40, [a, b])
                self.assertEqual(b.zycie, 11)
                self.b.trzymane.clear()

    def test_kucanie_unika_strzalu_stojacego(self):
        a, b = self.gracze[:2]
        b.ustaw_kucanie(True, [])
        self.daj(a, PISTOLET)
        self.kroki(1)
        a.uderz()
        self.kroki(40, [a, b])
        self.assertEqual(b.zycie, 12)
        a.ustaw_kucanie(True, [])
        a.od_ciosu = 1.0
        a.uderz()
        self.kroki(60, [a, b])
        self.assertEqual(b.zycie, 11)

    def test_przez_krawedz_i_znika(self):
        a, b = self.gracze[:2]
        self.daj(a, PISTOLET)
        self.postaw(a, SZEROKOSC - 100)
        self.postaw(b, 100)
        a.uderz()
        self.kroki(40, [a, b])
        self.assertEqual(b.zycie, 11)
        # Bez celu pocisk znika przed pełnym okrążeniem i nie trafia strzelca.
        a.od_ciosu = 1.0
        a.uderz()
        self.kroki(60, [a])
        self.assertEqual(len(self.b.pociski), 1)
        self.kroki(int(modul.ZASIEG_POCISKU / modul.PREDKOSC_POCISKU / KROK), [a])
        self.assertEqual(self.b.pociski, [])
        self.assertEqual(a.zycie, 12)

    def test_przy_gornej_krawedzi(self):
        a, b = self.gracze[:2]
        self.mapa = []
        a.cialo.center, b.cialo.center = (100, 5), (300, 5)
        self.daj(a, PISTOLET)
        a.uderz()
        self.kroki(30, [a, b])
        self.assertEqual(b.zycie, 11)

    def test_martwi_nie_zatrzymuja_pociskow(self):
        a, b, c = self.gracze[:3]
        b.zycie = 0
        self.daj(a, PISTOLET)
        self.atak(a)
        self.assertEqual(c.zycie, 11)


class TestRundy(Podstawa):
    def test_nowa_runda_czysci(self):
        self.daj(self.gracze[0], MIECZ)
        self.b.lezace.append(Lezaca(MIECZ, 500, 620, 620))
        self.b.pociski.append(Pocisk(300, 300, 1, 0))
        self.b.nowa_runda()
        self.assertEqual((self.b.trzymane, self.b.lezace, self.b.pociski), ({}, [], []))

    def test_po_walce_nic_nie_rani(self):
        a, b = self.gracze[:2]
        self.daj(a, MIECZ)
        self.postaw(b, 140)
        self.b.pociski.append(Pocisk(300, 580, 1, 0))
        a.uderz()
        self.kroki(1)
        for _ in range(400):
            self.assertEqual(self.b.krok(self.gracze, self.mapa, walka=False), [])
        self.assertTrue(all(g.zycie == 12 for g in self.gracze))
        self.assertEqual(self.b.pociski, [])
        self.assertEqual(self.b.bron(a).faza()[0], "spoczynek")

    def test_bron_pokonanego_znika(self):
        self.daj(self.gracze[0], MIECZ)
        self.gracze[0].zycie = 0
        self.kroki(1)
        self.assertEqual(self.b.trzymane, {})

    def test_losowe_walki_od_2_do_4_graczy(self):
        """Prawdziwy ruch, kształty i broń razem: nic się nie psuje, a broń jest w użyciu."""
        from dzwieki import NAZWY
        los = random.Random(5)
        mapa = domyslna_mapa() + [
            utworz((30, 380, 140, 60), ELIPSA, 20), utworz((1050, 300, 200, 30), PROSTOKAT, 45)]
        typy = set()
        for ile in (2, 3, 4):
            gracze = [Patyczak(i, "red") for i in range(ile)]
            bron = Bronie(random.Random(ile))
            for g in gracze:
                g.wstaw(mapa)
            ruch = [0] * ile
            for krok in range(int(25 / KROK)):
                for i, g in enumerate(gracze):
                    if los.random() < 0.03:
                        ruch[i] = los.choice((-1, 0, 1))
                        if bron.lezace and not bron.bron(g):
                            ruch[i] = 1 if bron.lezace[0].x > g.cialo.centerx else -1
                    if los.random() < 0.02:
                        g.skocz()
                    if los.random() < 0.05:
                        g.uderz()
                    g.krok(ruch[i], mapa, los.random() < 0.05)
                    g.zycie = max(g.zycie, 5)
                for z in bron.krok(gracze, mapa):
                    typy.add(z.typ)
                    self.assertIn(z.dzwiek, (None, *NAZWY))
                    self.assertTrue(0 <= z.x <= SZEROKOSC)
                rozstrzygnij_ciosy(gracze, mapa)
                self.assertLessEqual(len(bron.lezace), MAKS_LEZACYCH)
                for p in bron.pociski:
                    self.assertTrue(0 <= p.x < SZEROKOSC and 0 <= p.y < WYSOKOSC)
        self.assertLessEqual({"pojawienie", "ladowanie", "podniesienie", "atak"}, typy)


if __name__ == "__main__":
    unittest.main()
