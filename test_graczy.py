"""Testy gry dla 2-4 osób: zasady, broń, przydział kontrolerów i menu."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame

import gra as modul_gry
import menu as m
from bronie import MIECZ, RODZAJE, Trzymana
from swiat import MAKS_ZYCIE, domyslna_mapa, rozstaw, rozstrzygnij_ciosy, wynik_rundy, Patyczak


class Pad:
    def __init__(self, numer, os_x=0.0):
        self.numer, self.os_x = numer, os_x

    def get_instance_id(self):
        return self.numer

    def get_numhats(self):
        return 0

    def get_numbuttons(self):
        return 11

    def get_numaxes(self):
        return 2

    def get_axis(self, os_):
        return self.os_x if os_ == 0 else 0.0


class Baza(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.f = Path(folder.name)
        self.plik = self.f / "mapa.json"
        self.plik.write_text("[[0, 620, 1280, 40]]")

    def gra(self, graczy, padow=0):
        ustawienia = m.Ustawienia(self.f / "ustawienia.json")
        ustawienia.liczba_graczy = graczy
        ustawienia.zapisz()
        with mock.patch.object(modul_gry, "Dzwieki") as klasa:
            gra = modul_gry.Gra(self.plik)
        self.nagrane = klasa.return_value
        for i in range(padow):
            self.podlacz(gra, i)
        gra.zacznij_mecz()
        return gra

    def podlacz(self, gra, numer):
        with mock.patch.object(pygame.joystick, "Joystick", lambda _: Pad(numer)):
            gra.obsluz(pygame.Event(pygame.JOYDEVICEADDED, device_index=numer))

    def odlacz(self, gra, numer):
        gra.obsluz(pygame.Event(pygame.JOYDEVICEREMOVED, instance_id=numer))

    def kroki(self, gra, ile):
        for _ in range(ile):
            gra.krok()

    def obok_siebie(self, gra):
        """Pierwszy z lewej, patrzy w prawo na pozostałych stojących tuż przed nim."""
        self.kroki(gra, 3)
        for g in gra.gracze:
            g.cialo.bottomleft = (400 if g.numer == 0 else 425 + g.numer * 2, 620)
            g.zwrot = 1 if g.numer == 0 else -1


class TestZasad(Baza):
    def test_runde_wygrywa_ostatni_zywy(self):
        for graczy in (2, 3, 4):
            with self.subTest(graczy=graczy):
                gra = self.gra(graczy, graczy - 2)
                self.assertEqual(len(gra.gracze), graczy)
                for g in gra.gracze[:-2]:
                    g.zycie = 0
                    gra.sprawdz_koniec()
                    self.assertIsNone(gra.koniec)
                gra.gracze[-2].zycie = 0
                gra.sprawdz_koniec()
                nazwa = gra.menu.nazwy_graczy()[-1]
                self.assertEqual(gra.koniec, f"Wygrywa {nazwa}!")
                self.assertEqual(gra.menu.mecz.wynik, [0] * (graczy - 1) + [1])
                gra.rysuj()

    def test_remis_gdy_ostatni_padna_razem(self):
        for graczy in (2, 3, 4):
            with self.subTest(graczy=graczy):
                gra = self.gra(graczy, graczy - 2)
                for g in gra.gracze:
                    g.zycie = 0
                gra.sprawdz_koniec()
                self.assertEqual(gra.koniec, "Remis!")
                self.assertEqual(gra.menu.mecz.wynik, [0] * graczy)

    def test_zasada_w_jednym_miejscu(self):
        gracze = [Patyczak(i, "red") for i in range(3)]
        self.assertEqual(wynik_rundy(gracze), (False, None))
        gracze[0].zycie = gracze[2].zycie = 0
        self.assertEqual(wynik_rundy(gracze), (True, 1))

    def test_pokonany_nie_bije_nie_obrywa_i_nie_steruje(self):
        gra = self.gra(3, 1)
        self.obok_siebie(gra)
        trup = gra.gracze[1]
        trup.zycie = 0
        trup.uderz()
        gra.gracze[0].uderz()
        self.assertEqual(rozstrzygnij_ciosy(gra.gracze, gra.platformy), [(0, 2)])
        self.assertEqual((trup.zycie, gra.gracze[0].zycie), (0, MAKS_ZYCIE))
        x = trup.cialo.x
        gra.obsluz(pygame.Event(pygame.KEYDOWN, key=pygame.K_UP))
        with mock.patch.object(gra, "ruch_gracza", return_value=1):
            self.kroki(gra, 20)
        self.assertEqual((trup.cialo.x, trup.cialo.bottom), (x, 620))

    def test_cios_i_miecz_trafiaja_kilku_naraz(self):
        for graczy in (3, 4):
            with self.subTest(graczy=graczy):
                gra = self.gra(graczy, graczy - 2)
                self.obok_siebie(gra)
                a = gra.gracze[0]
                a.uderz()
                gra.krok()
                self.assertEqual([g.zycie for g in gra.gracze[1:]], [90] * (graczy - 1))
                gra.nowa_runda()
                self.obok_siebie(gra)
                gra.bronie.trzymane[0] = Trzymana(MIECZ, RODZAJE[MIECZ].uzycia)
                a.uderz()
                self.kroki(gra, 60)
                self.assertEqual([g.zycie for g in gra.gracze[1:]], [80] * (graczy - 1))
                self.assertEqual(a.zycie, MAKS_ZYCIE)


class TestStartu(Baza):
    def test_dwaj_staja_jak_dawniej(self):
        mapa = domyslna_mapa()
        nowi, dawni = ([Patyczak(i, "red") for i in range(2)] for _ in range(2))
        rozstaw(nowi, mapa)
        for g in dawni:
            g.wstaw(mapa)
        self.assertEqual([g.cialo for g in nowi], [g.cialo for g in dawni])

    def test_wiecej_graczy_staje_osobno_na_platformach(self):
        for graczy in (3, 4):
            for mapa in (domyslna_mapa(), [pygame.Rect(0, 620, 1280, 40)]):
                with self.subTest(graczy=graczy, platform=len(mapa)):
                    gracze = [Patyczak(i, "red") for i in range(graczy)]
                    rozstaw(gracze, mapa)
                    for i, a in enumerate(gracze):
                        self.assertEqual(a.cialo.collidelist(mapa), -1)
                        for b in gracze[i + 1:]:
                            self.assertGreater(
                                abs(a.cialo.centerx - b.cialo.centerx)
                                + abs(a.cialo.centery - b.cialo.centery), 100)


class TestKontrolerow(Baza):
    def test_przydzial(self):
        self.assertEqual(modul_gry.kolejnosc_padow(2), [0, 1])
        self.assertEqual(modul_gry.kolejnosc_padow(3), [2, 0, 1])
        self.assertEqual(modul_gry.kolejnosc_padow(4), [2, 3, 0, 1])

    def test_dwaj_gracze_jak_dotad(self):
        gra = self.gra(2, 2)
        self.assertEqual([gra.pad_gracza(i).numer for i in (0, 1)], [0, 1])

    def test_trzech_z_jednym_padem(self):
        gra = self.gra(3, 1)
        self.assertFalse(gra.w_menu)
        self.assertEqual(gra.pad_gracza(2).numer, 0)
        self.assertIsNone(gra.pad_gracza(0))
        self.kroki(gra, 3)
        trzeci = gra.gracze[2]
        gra.obsluz(pygame.Event(pygame.JOYBUTTONDOWN, button=0, instance_id=0))
        self.kroki(gra, 5)
        self.assertLess(trzeci.vy, 0)
        self.assertEqual(gra.gracze[0].vy, 0)

    def test_bez_kontrolera_mecz_nie_rusza(self):
        for graczy, padow, brak in [(3, 0, "gracza 3."), (4, 0, "gracza 3 i 4."),
                                    (4, 1, "gracza 4.")]:
            with self.subTest(graczy=graczy, padow=padow):
                gra = self.gra(graczy, padow)
                self.assertTrue(gra.w_menu)
                self.assertFalse(gra.mecz_trwa)
                self.assertIn(brak, gra.menu.komunikat)
                gra.obsluz(pygame.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
                self.assertTrue(gra.w_menu)
                gra.rysuj()
                # Tab z edytora też nie zaczyna meczu.
                gra.w_menu, gra.edycja = False, True
                gra.przelacz_edycje()
                self.assertTrue(gra.w_menu)

    def test_odlaczenie_w_walce_wstrzymuje_nastepna_runde(self):
        gra = self.gra(4, 2)
        self.kroki(gra, 10)
        self.odlacz(gra, 0)
        self.kroki(gra, 100)
        gra.rysuj()
        self.assertFalse(gra.w_menu)
        for g in gra.gracze[1:]:
            g.zycie = 0
        gra.sprawdz_koniec()
        self.kroki(gra, 800)
        self.assertIsNotNone(gra.koniec)
        self.assertEqual(gra.menu.mecz.wynik, [1, 0, 0, 0])
        self.podlacz(gra, 5)
        self.kroki(gra, 2)
        self.assertIsNone(gra.koniec)
        self.assertEqual(gra.menu.mecz.wynik, [1, 0, 0, 0])

    def test_odlaczenie_przy_dwoch_nic_nie_wstrzymuje(self):
        gra = self.gra(2, 1)
        self.odlacz(gra, 0)
        gra.gracze[1].zycie = 0
        gra.sprawdz_koniec()
        self.kroki(gra, 400)
        self.assertIsNone(gra.koniec)


class TestMenuIEkranu(Baza):
    def test_wybor_liczby_graczy_jest_zapamietany(self):
        plik = self.f / "ustawienia.json"
        nowe = lambda: m.Menu(None, None, m.Ustawienia(plik), m.Mapy(self.plik, self.f / "mapy"))
        menu = nowe()
        self.assertEqual(menu.liczba_graczy, 2)
        menu.obsluz(pygame.Event(pygame.KEYDOWN, key=pygame.K_DOWN))
        for oczekiwane in (3, 4, 2, 3):
            menu.obsluz(pygame.Event(pygame.KEYDOWN, key=pygame.K_RIGHT))
            self.assertEqual(menu.liczba_graczy, oczekiwane)
            self.assertEqual(len(menu.scena.gracze), oczekiwane)
        self.assertEqual(nowe().liczba_graczy, 3)
        plik.write_text('{"liczba_graczy": 7}')
        self.assertEqual(nowe().liczba_graczy, 2)

    def test_paski_zycia_i_wynik_sie_nie_nakladaja(self):
        gra = self.gra(4, 2)
        gra.rysuj()
        for numer, (x, y) in enumerate([(100, 25), (1180, 25), (100, 51), (1180, 51)]):
            self.assertEqual(tuple(gra.ekran.get_at((x, y)))[:3], gra.gracze[numer].kolor)


if __name__ == "__main__":
    unittest.main()
