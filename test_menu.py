"""Testy menu: .\\.venv\\Scripts\\python.exe -m unittest test_menu"""

import itertools
import os
import random
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame

import menu as m
from gra import Gra
from ksztalty import ELIPSA, Platforma
from swiat import SZEROKOSC, WYSOKOSC, domyslna_mapa, wczytaj_mape, zapisz_mape


class FalszywyDzwiek:
    def __init__(self):
        self.klikniecia = 0

    def graj(self, nazwa):
        self.klikniecia += 1

    def ustaw_glosnosc_dzwiekow(self, g):
        self.dzwieki = g

    def ustaw_glosnosc_muzyki(self, g):
        self.muzyka = g

    def wycisz(self, w=True):
        self.wyciszone = w


class Baza(unittest.TestCase):
    def setUp(self):
        random.seed(1)
        pygame.init()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.f = Path(folder.name)
        self.obecna = self.f / "mapa.json"
        self.moja = [pygame.Rect(10, 20, 300, 40)]
        zapisz_mape(self.obecna, self.moja)
        self.mapy = m.Mapy(self.obecna, self.f / "mapy")
        self.dzwiek = FalszywyDzwiek()
        self.menu = self.nowe_menu()

    def nowe_menu(self, gracze=2):
        ustawienia = m.Ustawienia(self.f / "ustawienia.json")
        return m.Menu(self.dzwiek, gracze, ustawienia, self.mapy)

    def klawisz(self, *klawisze):
        for k in klawisze:
            akcja = self.menu.obsluz(pygame.Event(pygame.KEYDOWN, key=k))
        return akcja

    def tekst(self, tekst):
        self.menu.obsluz(pygame.Event(pygame.TEXTINPUT, text=tekst))

    def wybierz(self, tekst):
        """Wybiera wiersz o podanym tekście strzałkami i Enterem."""
        numer = [w.tekst for w in self.menu.wiersze].index(tekst)
        while self.menu.wybrany != numer:
            self.klawisz(pygame.K_DOWN)
        return self.klawisz(pygame.K_RETURN)


class TestMeczu(unittest.TestCase):
    def test_do_trzech_z_remisem(self):
        mecz = m.Mecz(2, 3)
        for kto in (0, None, 1, 0):
            mecz.runda(kto)
        self.assertIsNone(mecz.zwyciezca)
        mecz.runda(0)
        self.assertEqual((mecz.zwyciezca, mecz.wynik, mecz.rozegrane), (0, [3, 1], 5))
        mecz.runda(1)
        self.assertEqual(mecz.wynik, [3, 1])

    def test_czterech_graczy(self):
        mecz = m.Mecz(4, 1)
        mecz.runda(3)
        self.assertEqual((mecz.zwyciezca, mecz.wynik), (3, [0, 0, 0, 1]))


class TestUstawien(Baza):
    def test_kolory_jasne_i_odlegle(self):
        for rgb in m.KOLORY.values():
            r, g, b = rgb
            self.assertGreater(0.2126 * r + 0.7152 * g + 0.0722 * b, 95)
        for a, b in itertools.combinations(m.KOLORY, 2):
            odleglosc = sum((x - y) ** 2 for x, y in zip(m.KOLORY[a], m.KOLORY[b])) ** 0.5
            self.assertGreater(odleglosc, 110, f"{a} i {b}")

    def test_kolory_nigdy_sie_nie_powtarzaja(self):
        u = m.Ustawienia(self.f / "u.json")
        for _ in range(400):
            ilu = random.randint(2, 4)
            gracz, stary = random.randrange(ilu), None
            stary = u.kolory[gracz]
            u.zmien_kolor(gracz, random.choice((-1, 1)), ilu)
            self.assertNotEqual(u.kolory[gracz], stary)
            self.assertEqual(len(set(u.kolory)), 4)

    def test_zapamietane_na_dysku(self):
        self.menu.pokaz("ustawienia")
        self.klawisz(pygame.K_RIGHT, pygame.K_DOWN, pygame.K_LEFT)
        nowe = self.nowe_menu()
        self.assertEqual(nowe.ustawienia.do_ilu, 4)
        self.assertEqual(nowe.kolory(), self.menu.kolory())

    def test_uszkodzony_plik_daje_domyslne(self):
        plik = self.f / "u.json"
        for tresc in ("zepsute", "[]", "null", '{"do_ilu": true, "kolory": ["x"]}',
                      '{"do_ilu": 0, "glosnosc_muzyki": 7, "kolory": [[], 1, 2, 3]}',
                      '{"kolory": ["czerwony", "czerwony", "zielony", "niebieski"]}'):
            with self.subTest(tresc=tresc):
                plik.write_text(tresc, encoding="utf-8")
                u = m.Ustawienia(plik)
                self.assertEqual((u.do_ilu, u.glosnosc_muzyki), (3, 0.35))
                self.assertEqual(u.kolory, list(m.KOLORY)[:4])

    def test_glosnosc_trafia_do_dzwiekow(self):
        self.menu._zmien_glosnosc("glosnosc_muzyki", 1)
        self.assertEqual(self.menu.ustawienia.glosnosc_muzyki, 0.4)
        self.menu._zmien_glosnosc("glosnosc_muzyki", -1)
        self.menu._zmien_wyciszenie(1)
        self.menu._zastosuj_glosnosc()
        self.assertEqual((self.dzwiek.muzyka, self.dzwiek.wyciszone), (0.3, True))
        for _ in range(20):
            self.menu._zmien_glosnosc("glosnosc_dzwiekow", 1)
        self.assertEqual(self.menu.ustawienia.glosnosc_dzwiekow, 1)

    def test_blad_zapisu_nie_wywraca_menu(self):
        self.menu.pokaz("ustawienia")
        with mock.patch.object(m.Ustawienia, "zapisz", side_effect=OSError):
            self.klawisz(pygame.K_RIGHT)
        self.assertIn("Nie udało się", self.menu.komunikat)


class TestMap(Baza):
    def test_wczytanie_zachowuje_niezapisana_mape(self):
        self.mapy.zapisz("Biurko")
        inna = [pygame.Rect(50, 60, 70, 80)]
        zapisz_mape(self.obecna, inna)
        platformy, kopia = self.mapy.wczytaj("Biurko")
        self.assertEqual((platformy, wczytaj_mape(self.obecna)), (self.moja, self.moja))
        self.assertEqual(self.mapy.odczytaj(kopia), inna)
        # Teraz obecna mapa jest już zapisana, więc kolejna kopia nie powstaje.
        self.assertIsNone(self.mapy.wczytaj(kopia)[1])

    def test_uszkodzona_mapa_nie_zastepuje_obecnej(self):
        self.mapy.zapisz("Zła")
        (self.f / "mapy" / "mapa-Zła.json").write_text("zepsute", encoding="utf-8")
        with self.assertRaises(m.BladMapy):
            self.mapy.wczytaj("Zła")
        self.assertEqual(wczytaj_mape(self.obecna), self.moja)
        self.assertEqual(self.mapy.lista(), ["Zła"])

    def test_nieudana_kopia_nie_rusza_obecnej(self):
        self.mapy.zapisz("A")
        inna = [pygame.Rect(50, 60, 70, 80)]
        zapisz_mape(self.obecna, inna)
        with mock.patch("menu.shutil.copyfile", side_effect=OSError):
            with self.assertRaises(m.BladMapy):
                self.mapy.wczytaj("A")
        self.assertEqual(wczytaj_mape(self.obecna), inna)

    def test_mapa_domyslna_i_pusta_sa_poprawne(self):
        for nazwa, platformy in (("Domyślna", domyslna_mapa()), ("Pusta", [])):
            zapisz_mape(self.obecna, platformy)
            self.mapy.zapisz(nazwa)
            self.assertEqual(self.mapy.odczytaj(nazwa), platformy)

    def test_nazwy(self):
        self.assertEqual(self.mapy.popraw_nazwe('  ../Pół:ka* "1" '), "Półka 1")
        for zla in ("", "../x", " a"):
            with self.assertRaises(m.BladMapy):
                self.mapy.zapisz(zla)
        self.mapy.zapisz("CON")
        self.mapy.zapisz("biurko")
        self.assertTrue(self.mapy.istnieje("Biurko"))
        self.assertEqual(self.mapy.lista(), ["biurko", "CON"])

    def test_zapis_i_usuniecie_przez_menu(self):
        self.wybierz("Mapy")
        self.wybierz("Zapisz obecną mapę")
        self.assertEqual(self.menu.nazwa, "Mapa 1")
        self.klawisz(*[pygame.K_BACKSPACE] * 6)
        self.tekst(" ")
        self.tekst("Półka/")
        self.klawisz(pygame.K_RETURN)
        self.assertEqual(self.mapy.lista(), ["Półka"])
        self.wybierz("Półka")
        self.wybierz("Usuń")
        self.klawisz(pygame.K_RETURN)  # domyślnie wybrane jest Nie
        self.assertEqual(self.mapy.lista(), ["Półka"])
        self.wybierz("Usuń")
        self.wybierz("Tak")
        self.assertEqual(self.mapy.lista(), [])
        self.assertEqual(wczytaj_mape(self.obecna), self.moja)

    def test_zastapienie_pyta(self):
        self.mapy.zapisz("Mapa")
        zapisz_mape(self.obecna, [])
        self.menu.pokaz("nazwa")
        self.menu.nazwa = "Mapa"
        self.klawisz(pygame.K_RETURN, pygame.K_ESCAPE)
        self.assertEqual(self.mapy.odczytaj("Mapa"), self.moja)
        self.assertEqual((self.menu.ekran, self.menu.nazwa), ("nazwa", "Mapa"))
        self.klawisz(pygame.K_RETURN)
        self.wybierz("Tak")
        self.assertEqual(self.mapy.odczytaj("Mapa"), [])

    def test_wczytanie_przez_menu_zwraca_akcje(self):
        self.mapy.zapisz("A")
        self.wybierz("Mapy")
        self.wybierz("A")
        self.assertEqual(self.wybierz("Wczytaj"), m.MAPA)
        self.assertEqual(self.menu.platformy, self.moja)


class TestSterowania(Baza):
    def test_ekran_startowy(self):
        self.assertEqual(
            [w.tekst for w in self.menu.wiersze],
            ["Graj", "Liczba graczy", "Ustaw platformy", "Mapy", "Ustawienia", "Wyjście"],
        )
        self.assertEqual(self.wybierz("Ustaw platformy"), m.EDYTUJ)
        self.assertIsNone(self.wybierz("Graj"))  # najpierw ekran sterowania
        self.assertEqual(self.menu.ekran, "sterowanie")
        self.assertEqual(self.klawisz(pygame.K_RETURN), m.GRAJ)
        self.klawisz(pygame.K_ESCAPE)
        self.assertEqual(self.menu.ekran, "start")
        self.assertIsNone(self.klawisz(pygame.K_ESCAPE))
        self.assertEqual(self.klawisz(pygame.K_RETURN), m.WYJSCIE)
        self.assertEqual(self.menu.obsluz(pygame.Event(pygame.QUIT)), m.WYJSCIE)

    def test_kontroler(self):
        def os_y(v):
            self.menu.obsluz(pygame.Event(pygame.JOYAXISMOTION, instance_id=0, axis=1, value=v))

        for v in (0.3, 0.7, 0.9, 0.5, 0.8):  # drżenie to nadal jedno wychylenie
            os_y(v)
        self.assertEqual(self.menu.wybrany, 1)
        os_y(0)
        os_y(1)
        for _ in range(2):
            self.menu.obsluz(pygame.Event(pygame.JOYHATMOTION, value=(0, -1)))
        self.assertEqual(self.menu.wybrany, 4)
        self.menu.obsluz(pygame.Event(pygame.JOYBUTTONDOWN, button=0))
        self.assertEqual(self.menu.ekran, "ustawienia")
        self.menu.obsluz(pygame.Event(pygame.JOYHATMOTION, value=(1, 0)))
        self.assertEqual(self.menu.ustawienia.do_ilu, 4)
        self.menu.obsluz(pygame.Event(pygame.JOYBUTTONDOWN, button=1))
        self.assertEqual((self.menu.ekran, self.menu.wybrany), ("start", 4))

    def test_myszka(self):
        def kliknij(poz):
            self.menu.obsluz(pygame.Event(pygame.MOUSEMOTION, pos=poz))
            return self.menu.obsluz(pygame.Event(pygame.MOUSEBUTTONDOWN, pos=poz, button=1))

        self.assertIsNone(kliknij((5, 5)))
        self.assertIsNone(kliknij(self.menu._ramka(0).center))
        self.assertEqual(kliknij(self.menu._ramka(0).center), m.GRAJ)  # "Walcz!"
        kliknij(self.menu._ramka(1).center)  # "Wróć"
        self.assertEqual(self.menu.ekran, "start")
        kliknij(self.menu._ramka(4).center)
        ramka = self.menu._ramka(0)
        kliknij((ramka.right - 20, ramka.centery))
        kliknij((ramka.right - 20, ramka.centery))
        kliknij((ramka.right - 250, ramka.centery))
        kliknij((ramka.left + 20, ramka.centery))  # sam opis niczego nie zmienia
        self.assertEqual(self.menu.ustawienia.do_ilu, 4)

    def test_koniec_i_rewanz(self):
        self.menu.ustawienia.do_ilu = 1
        self.menu.nowy_mecz()
        self.menu.mecz.runda(1)
        self.menu.pokaz("koniec")
        self.assertIn("czerwony", self.menu.tytul)
        self.assertEqual(self.menu.scena.zwyciezca, 1)
        self.assertEqual(self.wybierz("Rewanż"), m.GRAJ)
        self.menu.nowy_mecz()
        self.assertEqual(self.menu.mecz.wynik, [0, 0])
        self.assertIsNone(self.menu.scena.zwyciezca)
        self.menu.mecz.runda(0)
        self.menu.pokaz("koniec")
        self.wybierz("Menu główne")
        self.assertEqual((self.menu.ekran, self.menu.scena.zwyciezca), ("start", None))

    def test_losowe_zdarzenia_i_ciemne_tlo(self):
        """Losowe klikanie dla 2-4 graczy: bez błędów, a ekran zostaje prawie czarny."""
        for i in range(12):
            self.mapy.zapisz(f"Długa nazwa numer {i}")
        ekran = pygame.Surface((SZEROKOSC, WYSOKOSC))
        klawisze = [pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT,
                    pygame.K_RETURN, pygame.K_RETURN, pygame.K_ESCAPE, pygame.K_BACKSPACE]
        odwiedzone = set()
        for gracze in (2, 3, 4):
            self.menu = self.nowe_menu(gracze)
            for i in range(700):
                if i % 90 == 0:
                    self.menu.mecz.wynik[self.menu.liczba_graczy - 1] = self.menu.mecz.do_ilu
                    self.menu.pokaz("koniec")
                if random.random() < 0.3:
                    poz = (random.randrange(330, 950), random.randrange(190, 560))
                    for typ in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
                        self.menu.obsluz(pygame.Event(typ, pos=poz, button=1))
                else:
                    self.klawisz(random.choice(klawisze))
                self.tekst(random.choice("aż /"))
                self.menu.krok()
                self.assertIsNotNone(self.menu._ramka(self.menu.wybrany))
                self.assertEqual(len(set(self.menu.kolory())), self.menu.liczba_graczy)
                if self.menu.ekran not in odwiedzone or i % 25 == 0:
                    odwiedzone.add(self.menu.ekran)
                    self.menu.rysuj(ekran, 0.5)
                    jasnosc = sum(pygame.transform.average_color(ekran)[:3]) / 3
                    self.assertLess(jasnosc, 20, self.menu.ekran)
        self.assertEqual(len(odwiedzone), 8)


class TestWGrze(unittest.TestCase):
    """Cała droga: menu, ustawianie platform, mecz, koniec i rewanż."""

    def setUp(self):
        random.seed(2)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.f = Path(folder.name)
        self.plik = self.f / "mapa.json"
        self.gra = Gra(self.plik)
        self.addCleanup(self.gra.dzwieki.zatrzymaj)

    def klawisz(self, *klawisze):
        for k in klawisze:
            self.gra.obsluz(pygame.Event(pygame.KEYDOWN, key=k))

    def wybierz(self, tekst):
        numer = [w.tekst for w in self.gra.menu.wiersze].index(tekst)
        while self.gra.menu.wybrany != numer:
            self.klawisz(pygame.K_DOWN)
        self.klawisz(pygame.K_RETURN)

    def kroki(self, ile):
        for _ in range(ile):
            self.gra.krok()

    def graj(self):
        """"Graj" w menu i Enter na ekranie sterowania."""
        self.wybierz("Graj")
        self.klawisz(pygame.K_RETURN)

    def wygraj_runde(self, numer):
        """Pokonuje przeciwnika i czeka na to, co jest po rundzie."""
        self.gra.gracze[1 - numer].zycie = 0
        self.gra.sprawdz_koniec()
        self.gra.rysuj()
        self.kroki(400)

    def test_mecz_do_konca_i_rewanz(self):
        self.assertTrue(self.gra.w_menu)
        self.graj()
        self.assertFalse(self.gra.w_menu)
        for numer in (0, 1, 0):
            self.wygraj_runde(numer)
        self.assertFalse(self.gra.w_menu)
        self.assertEqual(self.gra.menu.mecz.wynik, [2, 1])
        self.wygraj_runde(0)
        self.assertTrue(self.gra.w_menu)
        self.assertEqual(self.gra.menu.ekran, "koniec")
        self.gra.rysuj()
        self.wybierz("Rewanż")
        self.assertFalse(self.gra.w_menu)
        self.assertEqual(self.gra.menu.mecz.wynik, [0, 0])
        self.assertTrue(all(g.zycie == 12 for g in self.gra.gracze))

    def test_remis_nie_daje_punktu(self):
        self.graj()
        for g in self.gra.gracze:
            g.zycie = 0
        self.gra.sprawdz_koniec()
        self.kroki(400)
        self.assertEqual(self.gra.menu.mecz.wynik, [0, 0])
        self.assertFalse(self.gra.w_menu)

    def test_esc_wraca_do_menu_a_wyjscie_zamyka(self):
        self.graj()
        self.klawisz(pygame.K_ESCAPE)
        self.assertTrue(self.gra.w_menu and self.gra.dziala)
        self.wybierz("Wyjście")
        self.assertFalse(self.gra.dziala)

    def test_zamkniecie_okna_w_kazdym_trybie(self):
        for ekran in (None, "Graj", "Ustaw platformy"):
            self.gra.otworz_menu()
            self.gra.dziala = True
            if ekran:
                self.wybierz(ekran)
            self.gra.obsluz(pygame.Event(pygame.QUIT))
            self.assertFalse(self.gra.dziala, ekran)

    def test_edycja_z_menu(self):
        ile = len(self.gra.platformy)
        self.wybierz("Ustaw platformy")
        self.assertTrue(self.gra.edycja)
        self.gra.edytor.usun(self.gra.platformy[0].center)
        self.klawisz(pygame.K_ESCAPE)
        self.assertTrue(self.gra.w_menu)
        self.assertFalse(self.gra.edycja)
        self.assertEqual(len(wczytaj_mape(self.plik)), ile - 1)
        self.klawisz(pygame.K_RETURN, pygame.K_TAB)  # znów edycja, a Tab zaczyna mecz
        self.assertFalse(self.gra.w_menu or self.gra.edycja)
        self.assertTrue(self.gra.mecz_trwa)

    def test_tab_w_meczu_zachowuje_wynik(self):
        self.graj()
        self.wygraj_runde(1)
        self.klawisz(pygame.K_TAB, pygame.K_TAB)
        self.assertEqual(self.gra.menu.mecz.wynik, [0, 1])
        self.gra.menu.mecz.wynik = [0, 2]
        self.gra.gracze[0].zycie = 0
        self.gra.sprawdz_koniec()
        # Edycja zaraz po ostatniej rundzie nie przeskakuje końca meczu.
        self.klawisz(pygame.K_TAB, pygame.K_TAB)
        self.assertEqual((self.gra.w_menu, self.gra.menu.ekran), (True, "koniec"))

    def test_wczytana_mapa_z_figurami_trafia_do_gry(self):
        figury = [pygame.Rect(0, 600, 1280, 40), Platforma((500, 300, 200, 120), ELIPSA),
                  Platforma((800, 300, 300, 30), kat=30)]
        (self.f / "mapy").mkdir()
        zapisz_mape(self.f / "mapy" / "mapa-Kubek.json", figury)
        zapisz_mape(self.plik, self.gra.platformy)
        self.wybierz("Mapy")
        self.wybierz("Kubek")
        self.gra.rysuj()  # podgląd figur
        self.wybierz("Wczytaj")
        self.assertEqual([getattr(p, "kat", 0) for p in self.gra.platformy], [0, 0, 30])
        self.assertIs(self.gra.edytor.platformy, self.gra.platformy)
        self.assertEqual(len(wczytaj_mape(self.plik)), 3)
        self.assertEqual(self.gra.menu.mapy.lista(), ["Kubek", "Poprzednia 1"])

    def test_kolory_i_nazwy_z_menu(self):
        self.gra.menu.ustawienia.zmien_kolor(0, 1, 2)
        self.graj()
        nazwa = self.gra.menu.nazwy_graczy()[0]
        self.assertNotEqual(nazwa, "niebieski")
        self.assertEqual(self.gra.gracze[0].kolor, m.KOLORY[nazwa])
        self.gra.gracze[1].zycie = 0
        self.gra.sprawdz_koniec()
        self.assertEqual(self.gra.koniec, f"Wygrywa {nazwa}!")

    def test_m_zgadza_sie_z_ustawieniem(self):
        self.graj()
        self.klawisz(pygame.K_m)
        self.assertTrue(self.gra.dzwieki.wyciszone)
        self.assertTrue(m.Ustawienia(self.f / "ustawienia.json").wyciszone)
        self.klawisz(pygame.K_ESCAPE)
        self.wybierz("Ustawienia")
        self.assertIn("tak", [w.wartosc for w in self.gra.menu.wiersze])
        self.klawisz(pygame.K_m)
        self.assertFalse(self.gra.dzwieki.wyciszone)
        self.assertIn("nie", [w.wartosc for w in self.gra.menu.wiersze])
        self.gra.menu.pokaz("nazwa")
        self.klawisz(pygame.K_m)  # przy wpisywaniu nazwy M to litera
        self.assertFalse(self.gra.dzwieki.wyciszone)


if __name__ == "__main__":
    unittest.main()
