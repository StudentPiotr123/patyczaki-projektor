"""Testy błędów znalezionych przy sprawdzaniu całej gry (0.12.1)."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame

import bronie as modul_broni
import gra as modul_gry
import swiat
from ksztalty import ELIPSA, utworz
from menu import Ustawienia
from swiat import (
    Edytor, Patyczak, domyslna_mapa, rozstaw, wczytaj_mape, wolne, zapisz_mape, zawiniete,
)


class Pad:
    def __init__(self, numer, krzyzaki=1, przyciski=11, osie=6):
        self.numer, self.przyciski, self.osie = numer, przyciski, osie
        self.krzyzaki, self.wcisniete = krzyzaki, set()

    def get_instance_id(self):
        return self.numer

    def get_numhats(self):
        return self.krzyzaki

    def get_hat(self, _):
        return 0, 0

    def get_numaxes(self):
        return self.osie

    def get_axis(self, os_):
        if os_ >= self.osie:
            raise pygame.error("Invalid joystick axis")
        return 0.0

    def get_numbuttons(self):
        return self.przyciski

    def get_button(self, nr):
        if nr >= self.przyciski:
            raise pygame.error("Invalid joystick button")
        return nr in self.wcisniete


class Baza(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.plik = Path(folder.name) / "mapa.json"
        self.ustawienia = self.plik.with_name("ustawienia.json")

    def gra(self, graczy=2, pady=()):
        self.ustawienia.write_text(json.dumps({"liczba_graczy": graczy}))
        with mock.patch.object(modul_gry, "Dzwieki"):
            gra = modul_gry.Gra(self.plik)
        for pad in pady:
            self.podlacz(gra, pad)
        return gra

    def podlacz(self, gra, pad):
        with mock.patch.object(pygame.joystick, "Joystick", lambda _: pad):
            gra.obsluz(pygame.Event(pygame.JOYDEVICEADDED, device_index=0))

    def odlacz(self, gra, numer):
        gra.obsluz(pygame.Event(pygame.JOYDEVICEREMOVED, instance_id=numer))

    def przycisk(self, gra, nr, pad=0):
        gra.obsluz(pygame.Event(pygame.JOYBUTTONDOWN, button=nr, instance_id=pad))


class TestPadow(Baza):
    def test_krzyzak_z_przyciskow(self):
        """Pady PlayStation i Switch: krzyżak to przyciski 11-14, Start to 6."""
        pad = Pad(0, krzyzaki=0, przyciski=16)
        gra = self.gra(2, [pad])
        self.przycisk(gra, 12)
        self.assertEqual(gra.menu.wybrany, 1)
        self.przycisk(gra, 14)
        self.assertEqual(gra.menu.liczba_graczy, 3)
        self.przycisk(gra, 13)
        self.przycisk(gra, 11)
        self.assertEqual((gra.menu.liczba_graczy, gra.menu.wybrany), (2, 0))
        self.przycisk(gra, 0)
        self.assertEqual(gra.menu.ekran, "sterowanie")
        self.przycisk(gra, 0)
        self.assertFalse(gra.w_menu)
        for nr, ruch, kuca in ((13, -1, False), (14, 1, False), (12, 0, True), (11, 0, False)):
            pad.wcisniete = {nr}
            self.assertEqual((modul_gry.ruch_pada(pad), modul_gry.pad_kuca(pad)), (ruch, kuca))
        self.przycisk(gra, 7)  # wciśnięcie gałki nie może przerwać meczu
        self.assertFalse(gra.w_menu)
        self.przycisk(gra, 6)
        self.assertTrue(gra.w_menu)

    def test_start_na_padzie_xbox(self):
        gra = self.gra(2, [Pad(0)])
        gra.zacznij_mecz()
        self.przycisk(gra, 6)
        self.assertFalse(gra.w_menu)
        self.przycisk(gra, 7)
        self.assertTrue(gra.w_menu)

    def test_ubogie_pady_nie_psuja_gry(self):
        for osie, przyciski in ((0, 0), (1, 2), (2, 12)):
            with self.subTest(osie=osie, przyciski=przyciski):
                gra = self.gra(3, [Pad(0, 0, przyciski, osie)])
                for nr in range(16):
                    self.przycisk(gra, nr)
                gra.zacznij_mecz()
                for _ in range(20):
                    gra.krok()
                gra.rysuj()

    def test_odlaczenie_nie_zamienia_postaci(self):
        a, b, c = Pad(0), Pad(1), Pad(2)
        gra = self.gra(2, [a, b])
        gra.zacznij_mecz()
        self.odlacz(gra, 0)
        self.assertIsNone(gra.pad_gracza(0))
        self.assertIs(gra.pad_gracza(1), b)
        gra.nowa_runda()
        self.assertIs(gra.pad_gracza(1), b)
        self.podlacz(gra, c)
        self.assertIs(gra.pad_gracza(0), c)
        self.assertIs(gra.pad_gracza(1), b)

    def test_brak_pada_wskazuje_wlasciwego_gracza(self):
        gra = self.gra(4, [Pad(0), Pad(1), Pad(2), Pad(3)])
        gra.zacznij_mecz()
        for numer in (0, 1, 2):
            self.odlacz(gra, numer)
        # Dwa zestawy klawiszy ratują graczy 1 i 2, trzeciemu nie ma czego dać.
        self.assertEqual(gra.bez_sterowania(), [3])
        gra.rysuj()
        gra.nowa_runda()
        self.assertEqual(gra.bez_sterowania(), [3])
        self.assertEqual(gra.pad_gracza(3).numer, 3)  # nikt nie zmienił postaci

    def test_pad_odlaczony_zanim_sie_otworzyl(self):
        gra = self.gra()
        with mock.patch.object(pygame.joystick, "Joystick", side_effect=pygame.error("brak")):
            gra.obsluz(pygame.Event(pygame.JOYDEVICEADDED, device_index=0))
        self.assertEqual((gra.pady, gra.menu.liczba_padow), ([], 0))

    def test_odlaczenie_w_menu_zwalnia_miejsce(self):
        gra = self.gra(2, [Pad(0), Pad(1)])
        self.odlacz(gra, 0)
        self.assertEqual([p.numer for p in gra.pady], [1])
        self.assertEqual(gra.menu.liczba_padow, 1)


class TestPlikow(Baza):
    def test_uszkodzone_mapy(self):
        for tresc in ('[[10,10,50,50,"elipsa",NaN]]', '[[10,10,50,50,"elipsa",Infinity]]',
                      "[" * 100000):
            with self.subTest(tresc=tresc[:40]):
                self.plik.write_text(tresc)
                self.assertEqual(wczytaj_mape(self.plik), domyslna_mapa())

    def test_pliki_z_notatnika(self):
        """Notatnik potrafi dopisać na początku niewidoczny znacznik."""
        self.plik.write_text("[[10, 600, 900, 40]]", encoding="utf-8-sig")
        self.assertEqual(wczytaj_mape(self.plik), [pygame.Rect(10, 600, 900, 40)])
        self.ustawienia.write_text('{"liczba_graczy": 4}', encoding="utf-8-sig")
        self.assertEqual(Ustawienia(self.ustawienia).liczba_graczy, 4)

    def test_uszkodzone_ustawienia(self):
        self.ustawienia.write_text("[" * 100000)
        self.assertEqual(Ustawienia(self.ustawienia).liczba_graczy, 2)

    def test_nieudany_zapis_nie_zamyka_gry_i_nie_niszczy_mapy(self):
        zapisz_mape(self.plik, [pygame.Rect(10, 600, 900, 40)])
        gra = self.gra()
        gra.zacznij_mecz()
        gra.przelacz_edycje()
        gra.platformy.clear()
        with mock.patch.object(swiat.os, "replace", side_effect=PermissionError):
            gra.przelacz_edycje()
        self.assertFalse(gra.edycja)
        self.assertTrue(gra.blad_zapisu)
        gra.rysuj()
        self.assertEqual(wczytaj_mape(self.plik), [pygame.Rect(10, 600, 900, 40)])
        self.assertEqual(sorted(p.name for p in self.plik.parent.iterdir()),
                         ["mapa.json", "ustawienia.json"])
        gra.przelacz_edycje()
        gra.przelacz_edycje()
        self.assertFalse(gra.blad_zapisu)


class TestPlanszy(Baza):
    def test_dwaj_na_jednej_platformie_nie_stoja_w_sobie(self):
        for mapa in ([pygame.Rect(0, 620, 1280, 40)], [utworz((400, 300, 400, 200), ELIPSA)]):
            gracze = [Patyczak(i, "red") for i in range(2)]
            rozstaw(gracze, mapa)
            a, b = (g.cialo for g in gracze)
            self.assertFalse(a.colliderect(b))
            self.assertTrue(wolne(a, mapa) and wolne(b, mapa))

    def test_zgubione_puszczenie_myszy_nie_zostawia_okruchow(self):
        edytor = Edytor([])
        edytor.chwyc((100, 100))
        edytor.chwyc((600, 300))
        edytor.przeciagnij((700, 400))
        edytor.pusc()
        self.assertEqual(edytor.platformy, [pygame.Rect(600, 300, 100, 100)])

    def test_przeszkody_w_grze_pomijaja_tylko_dalekie_kopie(self):
        mapa = domyslna_mapa() + [utworz((1200, 640, 200, 60), ELIPSA, 30)]
        skrocone = swiat.przeszkody_w_grze(mapa)
        self.assertLess(len(skrocone), len(zawiniete(mapa)) / 2)
        for x in range(-100, 1380, 37):
            for y in range(-100, 820, 29):
                cialo = pygame.FRect(x, y, 28, 64)
                self.assertEqual(wolne(cialo, skrocone), wolne(cialo, zawiniete(mapa)))
        # Przesunięcie platformy w edytorze musi być od razu widoczne.
        mapa[0].x += 50
        self.assertIn(mapa[0], swiat.przeszkody_w_grze(mapa))

    def test_miejsca_broni_nie_sa_liczone_w_trakcie_walki(self):
        """Liczenie trwa do 0,1 s, więc przycinało początek każdej rundy."""
        gra = self.gra()
        prawdziwe = modul_broni.osiagalne
        with mock.patch.object(modul_broni, "osiagalne", side_effect=prawdziwe) as licz:
            gra.zacznij_mecz()
            self.assertEqual(licz.call_count, 1)
            for _ in range(30):
                gra.krok()
            gra.nowa_runda()  # ta sama mapa i te same starty
            for _ in range(30):
                gra.krok()
            self.assertEqual(licz.call_count, 1)
            self.assertTrue(gra.bronie._miejsca)
            gra.platformy[0].x += 40
            gra.nowa_runda()
            self.assertEqual(licz.call_count, 2)


if __name__ == "__main__":
    unittest.main()
