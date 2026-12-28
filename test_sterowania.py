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
from menu import KOLORY, Ustawienia
from postacie import Postac, Wybor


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


class TestWyboru(unittest.TestCase):
    """Same zasady blokowania kolorów."""

    def wybor(self, *kolory):
        return Wybor([Postac(k) for k in kolory], KOLORY)

    def nazwy(self, wybor):
        return [p.kolor for p in wybor.postacie]

    def test_zajety_kolor_sie_przeskakuje_i_zwalnia(self):
        w = self.wybor("niebieski", "czerwony", "żółty", "zielony")
        self.assertTrue(w.zatwierdz(1))
        w.zmien(0, 1)
        self.assertEqual(self.nazwy(w)[0], "żółty")  # czerwony przeskoczony
        w.zmien(0, -1)
        self.assertEqual(self.nazwy(w)[0], "niebieski")
        self.assertFalse(w.zmien(1, 1))  # gotowy nie zmienia
        self.assertTrue(w.cofnij(1))
        self.assertFalse(w.cofnij(1))
        w.zmien(0, 1)
        self.assertEqual(self.nazwy(w)[0], "czerwony")

    def test_dwoch_naraz_dostaje_go_jeden(self):
        w = self.wybor("niebieski", "niebieski")
        self.assertTrue(w.zatwierdz(0))
        self.assertFalse(w.zatwierdz(1))  # to samo wciśnięcie "naraz"
        self.assertEqual(self.nazwy(w), ["niebieski", "czerwony"])
        w.krok(0.5)
        self.assertTrue(w.zatwierdz(1))

    def test_czterech_i_cztery_kolory(self):
        w = self.wybor(*["żółty"] * 4)
        for gracz in range(4):
            self.assertTrue(w.zatwierdz(gracz))
            w.krok(0.5)
        self.assertEqual(sorted(self.nazwy(w)), sorted(KOLORY))

    def test_odliczanie_przerywa_cofniecie_i_brak_sterowania(self):
        w = self.wybor("niebieski", "czerwony")
        w.zatwierdz(0)
        w.zatwierdz(1)
        self.assertFalse(w.krok(1.5))
        w.cofnij(1)
        self.assertIsNone(w.odliczanie)
        w.zatwierdz(1)
        self.assertFalse(w.krok(1.5))
        self.assertFalse(w.krok(5, moze_ruszyc=False))
        self.assertFalse(w.krok(1.9))
        self.assertTrue(w.krok(0.2))


class TestEkranu(Baza):
    def na_wyborze(self, graczy, padow):
        gra = self.gra(graczy, padow)
        gra.obsluz(pygame.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
        self.assertEqual(gra.menu.ekran, "postacie")
        return gra

    def klawisz(self, gra, k):
        gra.obsluz(pygame.Event(pygame.KEYDOWN, key=k))

    def wszyscy_gotowi(self, gra, graczy, z_padem):
        for numer in range(graczy):
            if numer in z_padem:
                self.przycisk(gra, 0, pad=gra.pady[numer].get_instance_id())
            else:
                zestaw = gra.menu.klawisze()[numer]
                self.klawisz(gra, sterowanie.KLAWISZE[zestaw][4])
            self.kroki(gra, 50)

    def test_kazdy_uklad_graczy_i_padow(self):
        for graczy in (2, 3, 4):
            for padow in range(5):
                with self.subTest(graczy=graczy, padow=padow):
                    gra = self.na_wyborze(graczy, padow)
                    z_padem = min(graczy, padow)
                    klawisze = ["WSAD", "Strzałki"][:graczy - z_padem]
                    brak = ["brak"] * max(0, graczy - padow - 2)
                    self.assertEqual(
                        gra.menu.sterowanie(),
                        [f"Kontroler {i + 1}" for i in range(z_padem)] + klawisze + brak)
                    gra.rysuj()
                    z_padem = set(range(z_padem))
                    self.wszyscy_gotowi(gra, graczy - len(brak), z_padem)
                    self.kroki(gra, 300)
                    if brak:
                        self.assertTrue(gra.w_menu)
                        self.assertIsNone(gra.menu.wybor.odliczanie)
                        gra.rysuj()
                        continue
                    self.assertFalse(gra.w_menu)
                    self.assertEqual(len({g.kolor for g in gra.gracze}), graczy)
                    for numer in range(graczy):
                        self.assertEqual(gra.pad_gracza(numer) is not None, numer in z_padem)
                        self.assertEqual(numer in gra.klawiatury, numer not in z_padem)

    def test_kazdy_swoim_padem(self):
        gra = self.na_wyborze(2, 2)
        kursory = lambda: [p.kolor for p in gra.menu.wybor.postacie]
        gra.obsluz(pygame.Event(pygame.JOYHATMOTION, instance_id=1, hat=0, value=(1, 0)))
        self.assertEqual(kursory(), ["niebieski", "żółty"])
        for v in (0.9, 0.8, 0.0):  # jedno wychylenie to jeden kolor
            gra.obsluz(pygame.Event(
                pygame.JOYAXISMOTION, instance_id=0, axis=0, value=v))
        self.assertEqual(kursory(), ["czerwony", "żółty"])
        self.klawisz(gra, pygame.K_d)  # gracze z padami nie mają klawiszy
        self.klawisz(gra, pygame.K_c)
        self.assertEqual(kursory(), ["czerwony", "żółty"])
        self.assertEqual(gra.menu.wybor.gotowi, [False, False])
        self.przycisk(gra, 0, pad=0)
        self.przycisk(gra, 1, pad=0)  # cofa gotowość, nie wychodzi
        self.assertEqual((gra.menu.ekran, gra.menu.wybor.gotowi), ("postacie", [False, False]))
        self.przycisk(gra, 1, pad=1)  # niegotowy wraca do menu
        self.assertEqual(gra.menu.ekran, "start")

    def test_odlaczenie_po_zatwierdzeniu(self):
        gra = self.na_wyborze(2, 2)
        self.wszyscy_gotowi(gra, 2, {0, 1})
        self.assertIsNotNone(gra.menu.wybor.odliczanie)
        self.odlacz(gra, 0)
        self.assertEqual(gra.menu.wybor.gotowi, [False, True])  # drugi zostaje na swoim
        self.assertEqual(gra.menu.sterowanie(), ["WSAD", "Kontroler 2"])
        self.kroki(gra, 300)
        self.assertTrue(gra.w_menu)
        self.podlacz(gra, 5)
        self.assertEqual(gra.menu.sterowanie(), ["Kontroler 1", "Kontroler 2"])
        self.przycisk(gra, 0, pad=5)
        self.kroki(gra, 300)
        self.assertFalse(gra.w_menu)
        self.assertEqual(gra.pad_gracza(1).get_instance_id(), 1)

    def test_wyjscie_po_odlaczeniu_zsuwa_pady(self):
        gra = self.na_wyborze(2, 2)
        self.odlacz(gra, 0)
        self.klawisz(gra, pygame.K_ESCAPE)
        self.assertEqual([p.get_instance_id() for p in gra.pady], [1])

    def test_kolory_zostaja_na_rewanz_i_na_nastepny_raz(self):
        gra = self.na_wyborze(2, 0)
        self.klawisz(gra, pygame.K_a)  # w lewo od niebieskiego: zielony
        self.wszyscy_gotowi(gra, 2, set())
        self.kroki(gra, 300)
        kolory = [g.kolor for g in gra.gracze]
        self.assertEqual(kolory, [KOLORY["zielony"], KOLORY["czerwony"]])
        gra.gracze[1].zycie = 0
        gra.sprawdz_koniec()
        self.kroki(gra, 600)
        self.klawisz(gra, pygame.K_RETURN)  # rewanż od razu do walki
        self.assertFalse(gra.w_menu)
        self.assertEqual([g.kolor for g in gra.gracze], kolory)
        nastepnym_razem = Ustawienia(self.plik.with_name("ustawienia.json"))
        self.assertEqual([p.kolor for p in nastepnym_razem.postacie[:2]], ["zielony", "czerwony"])

    def test_stare_ustawienia(self):
        plik = self.plik.with_name("ustawienia.json")
        plik.write_text(json.dumps(
            {"liczba_graczy": 4, "kolory": ["fioletowy", "różowy", "niebieski", "czerwony"]}),
            encoding="utf-8")
        u = Ustawienia(plik)
        self.assertEqual(u.liczba_graczy, 4)
        self.assertEqual([p.kolor for p in u.postacie],
                         ["żółty", "zielony", "niebieski", "czerwony"])
        u.zapisz()
        self.assertEqual([p.kolor for p in Ustawienia(plik).postacie],
                         [p.kolor for p in u.postacie])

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

    def gotowi_padami(self, gra, graczy):
        for numer in range(graczy):
            self.przycisk(gra, 0, pad=numer)
        self.kroki(gra, 300)

    def test_cala_droga_bez_klawiatury(self):
        for graczy in (2, 3, 4):
            with self.subTest(graczy=graczy):
                gra = self.gra(graczy, graczy)
                self.przycisk(gra, 0)  # Graj
                self.gotowi_padami(gra, graczy)
                self.assertFalse(gra.w_menu)
                self.assertEqual(gra.klawiatury, {})
                self.przycisk(gra, 7)  # przerwij mecz
                self.assertTrue(gra.w_menu)
                self.przycisk(gra, 0)
                self.gotowi_padami(gra, graczy)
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
