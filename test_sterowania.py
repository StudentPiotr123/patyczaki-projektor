"""Testy przydziału sterowania i ekranu przed walką (0.16.0)."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame

import gra as modul_gry
import sterowanie


class Pad:
    def __init__(self, numer):
        self.numer, self.os_x = numer, 0.0

    def get_instance_id(self):
        return self.numer

    def get_numhats(self):
        return 1

    def get_hat(self, _):
        return 0, 0

    def get_numbuttons(self):
        return 11

    def get_numaxes(self):
        return 2

    def get_axis(self, os_):
        return self.os_x if os_ == 0 else 0.0


class Klawisze:
    """Udaje pygame.key.get_pressed() z podanymi wciśniętymi klawiszami."""

    def __init__(self, *wcisniete):
        self.wcisniete = wcisniete

    def __getitem__(self, klawisz):
        return klawisz in self.wcisniete


class TestPrzydzialu(unittest.TestCase):
    def test_klawiatura_dla_pierwszych_bez_pada(self):
        for graczy in (2, 3, 4):
            for padow in range(5):
                z_padem = set(range(min(padow, graczy)))
                wynik = sterowanie.klawiatura(graczy, z_padem)
                bez = [g for g in range(graczy) if g not in z_padem]
                self.assertEqual(wynik, {g: z for z, g in enumerate(bez[:2])})
                self.assertEqual(
                    sterowanie.brakuje_kontrolerow(graczy, padow), max(0, len(bez) - 2))

    def test_nikomu_nie_odbiera_klawiszy(self):
        dotad = {1: 0, 2: 1}  # gracze 2 i 3 grają na klawiaturze
        self.assertEqual(sterowanie.klawiatura(3, set(), dotad), dotad)
        # Wolny zestaw dostaje ten, kto stracił pada.
        self.assertEqual(sterowanie.klawiatura(3, {1}, dotad), {2: 1, 0: 0})


class Baza(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.plik = Path(folder.name) / "mapa.json"
        self.plik.write_text("[[0, 620, 1280, 40]]")

    def gra(self, graczy, padow):
        self.plik.with_name("ustawienia.json").write_text(
            json.dumps({"liczba_graczy": graczy, "do_ilu": 1}))
        with mock.patch.object(modul_gry, "Dzwieki"):
            gra = modul_gry.Gra(self.plik)
        self.pady = []
        for numer in range(padow):
            self.podlacz(gra, numer)
        return gra

    def podlacz(self, gra, numer):
        pad = Pad(numer)
        self.pady.append(pad)
        with mock.patch.object(pygame.joystick, "Joystick", lambda _: pad):
            gra.obsluz(pygame.Event(pygame.JOYDEVICEADDED, device_index=0))
        return pad

    def odlacz(self, gra, numer):
        gra.obsluz(pygame.Event(pygame.JOYDEVICEREMOVED, instance_id=numer))

    def przycisk(self, gra, nr, pad=0):
        gra.obsluz(pygame.Event(pygame.JOYBUTTONDOWN, button=nr, instance_id=pad))

    def kroki(self, gra, ile):
        for _ in range(ile):
            gra.krok()


class TestEkranu(Baza):
    def test_kazdy_uklad_graczy_i_padow(self):
        for graczy in (2, 3, 4):
            for padow in range(5):
                with self.subTest(graczy=graczy, padow=padow):
                    gra = self.gra(graczy, padow)
                    gra.obsluz(pygame.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
                    if graczy - padow > 2:
                        self.assertEqual(gra.menu.ekran, "start")
                        self.assertIn("Brakuje", gra.menu.komunikat)
                        gra.rysuj()
                        continue
                    self.assertEqual(gra.menu.ekran, "sterowanie")
                    czym = [c for c, _ in gra.menu.sterowanie()]
                    z_padem = min(graczy, padow)
                    klawisze = ["WSAD", "Strzałki"][:graczy - z_padem]
                    self.assertEqual(
                        czym, [f"Kontroler {i + 1}" for i in range(z_padem)] + klawisze)
                    gra.rysuj()
                    gra.obsluz(pygame.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
                    self.assertFalse(gra.w_menu)
                    for numer in range(graczy):
                        self.assertEqual(
                            gra.pad_gracza(numer) is not None, numer < z_padem)
                        self.assertEqual(numer in gra.klawiatury, numer >= z_padem)
                    gra.rysuj()

    def test_podswietlenie_nie_zaczyna_meczu(self):
        gra = self.gra(3, 3)
        self.przycisk(gra, 0)
        for nr in (2, 3, 4, 5, 6):
            self.przycisk(gra, nr, pad=1)
            self.assertEqual(list(gra.menu.podswietlenia), [1])
            self.assertTrue(gra.w_menu)
        gra.menu.podswietlenia.clear()
        ruch = lambda **k: gra.obsluz(pygame.Event(pygame.JOYAXISMOTION, instance_id=2, **k))
        ruch(axis=4, value=-1.0)  # spust w spoczynku
        ruch(axis=0, value=0.2)
        self.assertEqual(gra.menu.podswietlenia, {})
        ruch(axis=0, value=0.9)
        gra.obsluz(pygame.Event(pygame.JOYHATMOTION, instance_id=0, hat=0, value=(0, -1)))
        self.assertEqual(sorted(gra.menu.podswietlenia), [0, 2])
        self.assertEqual((gra.menu.ekran, gra.menu.wybrany), ("sterowanie", 0))
        gra.rysuj()
        self.assertEqual(
            tuple(gra.ekran.get_at((gra.menu.karta(0).left + 20, 300)))[:3],
            gra.menu.kolory()[0])
        self.kroki(gra, 200)
        self.assertEqual(gra.menu.podswietlenia, {})

    def test_a_i_start_zaczynaja_b_cofa(self):
        for przycisk in (0, 7):
            gra = self.gra(2, 2)
            self.przycisk(gra, 0)
            self.przycisk(gra, 1, pad=1)
            self.assertEqual((gra.menu.ekran, gra.w_menu), ("start", True))
            self.przycisk(gra, 0)
            self.przycisk(gra, przycisk, pad=1)
            self.assertFalse(gra.w_menu)

    def test_odswieza_sie_przy_podlaczaniu(self):
        gra = self.gra(4, 2)
        self.przycisk(gra, 0)
        self.odlacz(gra, 0)
        self.assertEqual([c for c, _ in gra.menu.sterowanie()],
                         ["Kontroler 1", "WSAD", "Strzałki", "brak"])
        self.przycisk(gra, 0, pad=1)
        self.assertEqual((gra.menu.ekran, gra.w_menu), ("sterowanie", True))
        gra.rysuj()
        self.podlacz(gra, 5)
        self.assertEqual(gra.menu.sterowanie()[1][0], "Kontroler 2")
        self.przycisk(gra, 0, pad=1)
        self.assertFalse(gra.w_menu)


class TestWMeczu(Baza):
    def mecz(self, graczy, padow):
        gra = self.gra(graczy, padow)
        gra.zacznij_mecz()
        self.kroki(gra, 3)
        return gra

    def test_gracz_z_padem_nie_ma_klawiszy(self):
        gra = self.mecz(3, 1)
        wcisniete = Klawisze(pygame.K_d, pygame.K_s)
        self.assertEqual([gra.ruch_gracza(i, wcisniete) for i in range(3)], [0, 1, 0])
        self.assertEqual([gra.czy_kuca(i, wcisniete) for i in range(3)], [False, True, False])
        gra.obsluz(pygame.Event(pygame.KEYDOWN, key=pygame.K_c))
        self.assertEqual([g.chce_uderzyc for g in gra.gracze], [False, True, False])

    def test_odlaczenie_i_powrot_do_tej_samej_postaci(self):
        gra = self.mecz(4, 4)
        self.assertEqual(gra.klawiatury, {})
        self.odlacz(gra, 2)
        self.assertEqual(gra.klawiatury, {2: 0})  # klawisze przejmują od razu
        self.odlacz(gra, 0)
        self.assertEqual(gra.klawiatury, {2: 0, 0: 1})  # nikomu nic nie zabrano
        self.assertEqual(gra.bez_sterowania(), [])
        nowy = self.podlacz(gra, 7)
        self.assertIs(gra.pad_gracza(0), nowy)
        self.assertEqual(gra.klawiatury, {2: 0})
        self.assertIs(gra.pad_gracza(1), self.pady[1])
        self.assertIs(gra.pad_gracza(3), self.pady[3])

    def test_runda_czeka_gdy_brak_klawiszy(self):
        gra = self.mecz(3, 1)
        self.odlacz(gra, 0)
        self.assertEqual(gra.bez_sterowania(), [1])
        gra.menu.mecz.do_ilu = 3
        for g in gra.gracze[1:]:
            g.zycie = 0
        gra.sprawdz_koniec()
        self.kroki(gra, 800)
        gra.rysuj()
        self.assertIsNotNone(gra.koniec)
        self.podlacz(gra, 4)
        self.kroki(gra, 2)
        self.assertIsNone(gra.koniec)

    def test_cala_droga_bez_klawiatury(self):
        for graczy in (2, 3, 4):
            with self.subTest(graczy=graczy):
                gra = self.gra(graczy, graczy)
                self.przycisk(gra, 0)  # Graj
                self.przycisk(gra, 7)  # Walcz
                self.assertFalse(gra.w_menu)
                self.assertEqual(gra.klawiatury, {})
                self.przycisk(gra, 7)  # przerwij mecz
                self.assertTrue(gra.w_menu)
                self.przycisk(gra, 0)
                self.przycisk(gra, 0)
                for g in gra.gracze[1:]:
                    g.zycie = 0
                gra.sprawdz_koniec()
                self.kroki(gra, 600)
                self.assertEqual(gra.menu.ekran, "koniec")
                self.przycisk(gra, 0)  # Rewanż od razu do walki
                self.assertFalse(gra.w_menu)
                for g in gra.gracze[1:]:
                    g.zycie = 0
                gra.sprawdz_koniec()
                self.kroki(gra, 600)
                gra.obsluz(pygame.Event(pygame.JOYHATMOTION, instance_id=0, value=(0, -1)))
                self.przycisk(gra, 0)  # Menu główne
                self.assertEqual(gra.menu.ekran, "start")
                gra.wykonaj("edytuj")
                self.przycisk(gra, 7)
                self.assertTrue(gra.w_menu)
                self.assertFalse(gra.edycja)


if __name__ == "__main__":
    unittest.main()
