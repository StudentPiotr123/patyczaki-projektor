"""Testy: .\\.venv\\Scripts\\python.exe -m unittest test_dzwiekow"""

import os
import tempfile
import time
import unittest
import wave
from array import array
from pathlib import Path
from unittest import mock

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame

import dzwieki
import gra as modul_gry
import sterowanie
from dzwieki import FOLDER, MUZYKA, NAZWY, PRZEPISY, PROBKI, Dzwieki


def probki_z_pliku(nazwa):
    with wave.open(str(FOLDER / f"{nazwa}.wav")) as plik:
        assert plik.getparams()[:3] == (1, 2, PROBKI)
        return array("h", plik.readframes(plik.getnframes()))


def szczyt(probki):
    return max(map(abs, probki)) / 32767


class TestPlikow(unittest.TestCase):
    def test_glosnosc_plikow(self):
        for nazwa in (*NAZWY, MUZYKA):
            with self.subTest(nazwa=nazwa):
                self.assertTrue(0.2 <= szczyt(probki_z_pliku(nazwa)) <= 0.65)

    def test_brak_przesterowania_przy_kilku_naraz(self):
        # Najgorszy przypadek: szczyty dwóch najgłośniejszych dźwięków i muzyki trafiają na siebie.
        glosne = sorted(szczyt(probki_z_pliku(n)) for n in NAZWY)[-2:]
        suma = sum(glosne) * dzwieki.GLOSNOSC_DZWIEKOW
        suma += szczyt(probki_z_pliku(MUZYKA)) * dzwieki.GLOSNOSC_MUZYKI
        self.assertLessEqual(suma, 1.02)

    def test_brak_trzaskow_na_brzegach(self):
        for nazwa in NAZWY:
            with self.subTest(nazwa=nazwa):
                probki = probki_z_pliku(nazwa)
                self.assertLess(max(abs(probki[0]), abs(probki[-1])), 330)

    def test_petla_muzyki_bez_skoku(self):
        probki = probki_z_pliku(MUZYKA)
        najwiekszy = max(abs(a - b) for a, b in zip(probki, probki[1:]))
        self.assertLessEqual(abs(probki[-1] - probki[0]), najwiekszy)
        self.assertGreater(len(probki) / PROBKI, 15)

    def test_pliki_zgodne_z_kodem(self):
        for nazwa, przepis in {**PRZEPISY, MUZYKA: dzwieki._muzyka}.items():
            with self.subTest(nazwa=nazwa):
                nowe, stare = przepis(), probki_z_pliku(nazwa)
                self.assertEqual(len(nowe), len(stare))
                self.assertLessEqual(max(abs(a - b) for a, b in zip(nowe, stare)), 2)


class TestOdtwarzania(unittest.TestCase):
    def setUp(self):
        pygame.mixer.quit()
        self.addCleanup(pygame.mixer.quit)

    def test_czas_przygotowania(self):
        pygame.mixer.init()
        start = time.perf_counter()
        d = Dzwieki()
        d.start_muzyki()
        self.assertLess(time.perf_counter() - start, 0.5)

    def test_odtwarza_kazdy(self):
        d = Dzwieki()
        for nazwa in NAZWY:
            with self.subTest(nazwa=nazwa):
                d.graj(nazwa)
                self.assertEqual(d._dzwieki[nazwa].get_num_channels(), 1)
                pygame.mixer.stop()

    def test_nieznana_nazwa(self):
        with self.assertRaises(ValueError):
            Dzwieki().graj("nie_ma")

    def test_start_i_stop_muzyki(self):
        d = Dzwieki()
        d.start_muzyki()
        self.assertTrue(pygame.mixer.music.get_busy())
        d.start_muzyki()
        d.stop_muzyki(0)
        self.assertFalse(pygame.mixer.music.get_busy())
        d.start_muzyki()
        self.assertTrue(pygame.mixer.music.get_busy())

    def test_osobne_glosnosci_i_wyciszenie(self):
        d = Dzwieki()
        d.start_muzyki()
        d.ustaw_glosnosc_dzwiekow(0.5)
        d.ustaw_glosnosc_muzyki(5)
        glosnosci = lambda: (d._dzwieki["cios"].get_volume(), pygame.mixer.music.get_volume())
        self.assertEqual(glosnosci(), (0.5, 1.0))
        d.przelacz_wyciszenie()
        self.assertEqual(glosnosci(), (0, 0))
        d.graj("cios")
        self.assertFalse(pygame.mixer.get_busy())
        d.ustaw_glosnosc_muzyki(0.25)
        self.assertEqual(glosnosci(), (0, 0))
        d.przelacz_wyciszenie()
        self.assertEqual(glosnosci(), (0.5, 0.25))

    def test_bez_urzadzenia_audio(self):
        with mock.patch.dict(os.environ, SDL_AUDIODRIVER="nie_ma_takiego"):
            d = Dzwieki()
        self.assertFalse(d.dostepne)
        for nazwa in NAZWY:
            d.graj(nazwa)
        d.start_muzyki()
        d.stop_muzyki()
        d.ustaw_glosnosc_dzwiekow(0.1)
        d.ustaw_glosnosc_muzyki(0.1)
        d.przelacz_wyciszenie()

    def test_brak_i_uszkodzone_pliki(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "cios.wav").write_bytes(b"zepsute")
            d = Dzwieki(Path(folder))
            d.graj("cios")
            d.graj("skok")
            d.start_muzyki()
            self.assertTrue(pygame.mixer.music.get_busy())
            d.stop_muzyki(0)
            pygame.mixer.music.unload()

    def test_szybki_powrot_muzyki_nie_blokuje(self):
        d = Dzwieki()
        d.start_muzyki()
        pygame.time.wait(50)
        d.graj("wygrana")
        d.zatrzymaj()
        start = time.perf_counter()
        d.start_muzyki()
        self.assertLess(time.perf_counter() - start, 0.15)
        self.assertTrue(pygame.mixer.music.get_busy())


class TestDzwiekowWGrze(unittest.TestCase):
    """Podstawia nagrywarkę zamiast dźwięków i sprawdza, co zagrała gra."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.plik = Path(folder.name) / "mapa.json"
        # Podłoga i wysoka ściana.
        self.plik.write_text("[[0, 620, 1280, 40], [600, 200, 60, 420]]")
        with mock.patch.object(modul_gry, "Dzwieki") as klasa:
            self.gra = modul_gry.Gra(self.plik, od_razu=True)
        self.nagrane = klasa.return_value
        self.a, self.b = self.gra.gracze
        self.a.cialo.bottomleft, self.b.cialo.bottomleft = (100, 620), (900, 620)
        self.kroki(5)

    def kroki(self, ile):
        for _ in range(ile):
            self.gra.krok()

    def klawisz(self, klawisz):
        self.gra.obsluz(pygame.Event(pygame.KEYDOWN, {"key": klawisz}))

    def zagrane(self):
        nazwy = [w.args[0] for w in self.nagrane.graj.call_args_list]
        self.nagrane.graj.reset_mock()
        return nazwy

    def zbliz(self):
        self.b.cialo.bottomleft = (140, 620)
        self.a.zwrot = 1

    def test_poczatek_rundy(self):
        self.assertEqual(self.zagrane(), ["runda"])
        self.nagrane.start_muzyki.assert_called_once()

    def test_skok_i_ladowanie(self):
        self.zagrane()
        self.klawisz(pygame.K_w)
        self.kroki(10)
        self.assertEqual(self.zagrane(), ["skok"])
        self.kroki(200)
        self.assertEqual(self.zagrane(), ["ladowanie"])

    def test_odbicie_od_sciany(self):
        for strona in (-1, 1):
            for odrzut in (0, 420, -420):
                with self.subTest(strona=strona, odrzut=odrzut):
                    if strona < 0:
                        self.a.cialo.topright = (600, 400)
                    else:
                        self.a.cialo.topleft = (660, 400)
                    self.a.vy, self.a.odrzut = -200, odrzut
                    self.a.na_ziemi, self.a.czas_od_ziemi = False, 1.0
                    self.zagrane()
                    self.klawisz(pygame.K_w)
                    self.kroki(1)
                    self.assertEqual(self.zagrane(), ["odbicie"])

    def test_stanie_i_kucanie_bez_dzwieku(self):
        self.zagrane()
        self.kroki(60)
        with mock.patch.object(self.gra, "czy_kuca", return_value=True):
            self.kroki(30)
        self.kroki(30)
        self.assertEqual(self.zagrane(), [])

    def test_cios_w_powietrze(self):
        self.zagrane()
        self.klawisz(pygame.K_c)
        self.klawisz(pygame.K_c)
        self.kroki(20)
        self.assertEqual(self.zagrane(), ["cios"])

    def test_trafienie_zwykle_i_mocne(self):
        for mocne, nazwa in ((False, "trafienie"), (True, "mocne_trafienie")):
            with self.subTest(nazwa=nazwa):
                self.kroki(200)
                self.zbliz()
                self.zagrane()
                self.klawisz(pygame.K_c)
                with mock.patch.object(self.gra.animatory[0], "mocny_cios", return_value=mocne):
                    self.kroki(12)
                self.assertEqual(self.zagrane(), [nazwa])

    def test_wygrana_i_nowa_runda(self):
        self.zbliz()
        self.b.zycie = 1
        self.zagrane()
        self.klawisz(pygame.K_c)
        self.kroki(350)
        zagrane = self.zagrane()
        self.assertEqual(zagrane[0], "wygrana")
        self.assertIn(zagrane[1], ("trafienie", "mocne_trafienie"))
        self.assertEqual(len(zagrane), 2)
        self.kroki(60)
        self.assertEqual(self.zagrane(), ["runda"])

    def test_remis_bez_fanfary(self):
        self.a.zycie = self.b.zycie = 0
        self.zagrane()
        self.gra.sprawdz_koniec()
        self.assertEqual(self.zagrane(), [])

    def test_cisza_w_edytorze(self):
        self.zagrane()
        self.nagrane.reset_mock()
        self.klawisz(pygame.K_TAB)
        self.nagrane.zatrzymaj.assert_called_once()
        self.kroki(30)
        self.klawisz(pygame.K_w)
        self.klawisz(pygame.K_c)
        self.assertEqual(self.zagrane(), [])
        self.klawisz(pygame.K_TAB)
        self.assertEqual(self.zagrane(), ["runda"])
        self.nagrane.start_muzyki.assert_called_once()

    def test_klawisz_m(self):
        self.nagrane.wycisz.reset_mock()
        self.klawisz(pygame.K_m)
        self.nagrane.wycisz.assert_called_once_with(True)

    def test_podpowiedzi_mieszcza_sie_na_ekranie(self):
        teksty = [modul_gry.PODPOWIEDZ_EDYTORA]
        for graczy in (2, 3, 4):
            for padow in range(5):
                z_padem = set(range(min(padow, graczy)))
                klawisze = sterowanie.klawiatura(graczy, z_padem)
                gora, dol = sterowanie.podpowiedzi(graczy, z_padem, klawisze)
                teksty += [gora, dol]
                self.assertEqual("M: dźwięk" in dol, bool(klawisze))
        for tekst in teksty:
            self.assertLessEqual(self.gra.czcionka.size(tekst)[0], 1260, tekst)

    def test_cala_gra_bez_karty_dzwiekowej(self):
        pygame.quit()
        self.addCleanup(pygame.quit)
        with mock.patch.dict(os.environ, SDL_AUDIODRIVER="nie_ma_takiego"):
            self.gra = modul_gry.Gra(self.plik, od_razu=True)
        self.assertFalse(self.gra.dzwieki.dostepne)
        for klawisz in (pygame.K_w, pygame.K_c, pygame.K_m, pygame.K_TAB, pygame.K_TAB):
            self.klawisz(klawisz)
            self.kroki(20)


if __name__ == "__main__":
    unittest.main()
