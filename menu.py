"""Menu, mecze, kolory graczy, zapisane mapy i ustawienia.

Podłączenie do gry:
    menu = Menu(dzwieki=dzwieki)     # liczba graczy z ustawień; można ją też podać
    menu.liczba_padow = n            # gdy gra liczy kontrolery; zasady w sterowanie.py
    menu.nowy_mecz()                 # na początku każdego meczu, także po GRAJ
    akcja = menu.obsluz(zdarzenie)   # None albo jedna z wartości:
        GRAJ     zacznij mecz: po wyborze postaci (wtedy zwraca to menu.krok()) albo od
                 razu przy rewanżu; wynik jest w menu.mecz, kolory w menu.kolory()
        EDYTUJ   otwórz ustawianie platform; potem menu.pokaz("start")
        MAPA     wczytano mapę: podmień platformy gry na menu.platformy
                 (platformy[:] = menu.platformy), plik mapa.json jest już zmieniony
        WYJSCIE  zamknij program
    akcja = menu.krok()              # co KROK sekund; None albo GRAJ
    menu.rysuj(ekran, alfa)

    menu.mecz.runda(numer_gracza)    # po rundzie; None oznacza remis
    rysuj_wynik(ekran, menu.mecz, menu.kolory())     # w trakcie walki
    if menu.mecz.zwyciezca is not None:
        menu.pokaz("koniec")         # rewanż zwraca GRAJ

Kontrolery musi otworzyć program główny (pygame.joystick.Joystick), menu czyta zdarzenia.
Uruchomienie samego pliku pokazuje menu do obejrzenia.
"""

import json
import math
import os
import random
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable

import pygame

from animacje import Animator, Efekty, Malarz
from postacie import Postac, Wybor
from sterowanie import (
    KLAWISZE, ZESTAWY, brakuje_kontrolerow, klawiatura, opis_braku_przed_meczem,
)
from swiat import (
    KROK, MAKS_ZYCIE, SZEROKOSC, WYSOKOSC, Patyczak, domyslna_mapa,
    rozstrzygnij_ciosy, wczytaj_mape, zapisz_mape, zawiniete,
)

GRAJ, EDYTUJ, MAPA, WYJSCIE = "graj", "edytuj", "mapa", "wyjscie"

TU = Path(__file__).parent
PLIK_MAPY = TU / "mapa.json"
FOLDER_MAP = TU / "mapy"
PLIK_USTAWIEN = TU / "ustawienia.json"

TLO = (0, 0, 0)  # czarny, bo projektor nie świeci wtedy na ścianę
JASNY, SZARY, OSTRZEZENIE = (240, 240, 240), (135, 135, 135), (255, 200, 40)
MIN_GRACZY, MAKS_GRACZY = 2, 4

MAKS_RUND = 9
MAKS_NAZWA = 24
WIDOCZNE_WIERSZE = 8
CZAS_KOMUNIKATU = 4


# Jasne na czerni i odległe od siebie, także przy daltonizmie; pierwsze dwa jak w grze.
KOLORY = {
    "niebieski": (60, 190, 255),
    "czerwony": (255, 80, 65),
    "żółty": (255, 225, 40),
    "zielony": (0, 230, 150),
}


# --- Mecz ------------------------------------------------------------------

class Mecz:
    """Liczy wygrane rundy; wygrywa pierwszy, kto zdobędzie ich do_ilu."""

    def __init__(self, liczba_graczy=2, do_ilu=3):
        self.do_ilu = do_ilu
        self.wynik = [0] * liczba_graczy
        self.rozegrane = 0

    def runda(self, zwyciezca):
        """Zapisuje rundę; zwyciezca to numer gracza od 0, None oznacza remis."""
        if self.zwyciezca is not None:
            return
        self.rozegrane += 1
        if zwyciezca is not None:
            self.wynik[zwyciezca] += 1

    @property
    def zwyciezca(self):
        """Numer zwycięzcy meczu albo None, gdy mecz trwa."""
        for numer, wygrane in enumerate(self.wynik):
            if wygrane >= self.do_ilu:
                return numer
        return None


_czcionki = {}


def napis(ekran, tekst, rozmiar, kolor, **miejsce):
    """Rysuje tekst; miejsce jak w get_rect, np. center=(x, y)."""
    if not pygame.font.get_init():
        _czcionki.clear()
        pygame.font.init()
    if rozmiar not in _czcionki:
        _czcionki[rozmiar] = pygame.font.Font(None, rozmiar)
    obraz = _czcionki[rozmiar].render(tekst, True, kolor)
    return ekran.blit(obraz, obraz.get_rect(**miejsce))


def rysuj_wynik(ekran, mecz, kolory, srodek=(SZEROKOSC // 2, 28), rozmiar=52):
    """Wygrane rundy w kolorach graczy, np. 2 : 1, i do ilu trwa mecz."""
    odstep = rozmiar * 1.3
    x = srodek[0] - odstep * (len(mecz.wynik) - 1) / 2
    for i, (wygrane, kolor) in enumerate(zip(mecz.wynik, kolory)):
        napis(ekran, str(wygrane), rozmiar, kolor, center=(x + i * odstep, srodek[1]))
        if i:
            napis(ekran, ":", rozmiar, SZARY, center=(x + (i - 0.5) * odstep, srodek[1] - 3))
    napis(ekran, f"do {mecz.do_ilu}", max(22, rozmiar // 3), SZARY,
          midtop=(srodek[0], srodek[1] + rozmiar * 0.4))



# --- Ustawienia ------------------------------------------------------------

def _zapisz_tekst(plik, tekst):
    """Podmienia plik dopiero po udanym zapisie, więc przerwanie go nie psuje."""
    tymczasowy = plik.with_name(plik.name + ".tmp")
    tymczasowy.write_text(tekst, encoding="utf-8")
    os.replace(tymczasowy, plik)


class Ustawienia:
    def __init__(self, plik=PLIK_USTAWIEN):
        self.plik = plik
        self.do_ilu = 3
        self.liczba_graczy = MIN_GRACZY
        self.glosnosc_dzwiekow = 0.7
        self.glosnosc_muzyki = 0.35
        self.wyciszone = False
        self.postacie = self._poprawne_postacie([])  # ostatnie wybory, po jednej na gracza
        try:
            dane = json.loads(plik.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError, RecursionError):
            return
        if isinstance(dane, dict):
            self._przyjmij(dane)

    def _przyjmij(self, dane):
        """Bierze z pliku tylko poprawne wartości, reszta zostaje domyślna."""
        do_ilu = dane.get("do_ilu")
        if type(do_ilu) is int and 1 <= do_ilu <= MAKS_RUND:
            self.do_ilu = do_ilu
        graczy = dane.get("liczba_graczy")
        if type(graczy) is int and MIN_GRACZY <= graczy <= MAKS_GRACZY:
            self.liczba_graczy = graczy
        for nazwa in ("glosnosc_dzwiekow", "glosnosc_muzyki"):
            wartosc = dane.get(nazwa)
            if type(wartosc) in (int, float) and 0 <= wartosc <= 1:
                setattr(self, nazwa, wartosc)
        if type(dane.get("wyciszone")) is bool:
            self.wyciszone = dane["wyciszone"]
        postacie = dane.get("postacie")
        if isinstance(postacie, list):
            nazwy = [p.get("kolor") if isinstance(p, dict) else None for p in postacie]
        else:
            nazwy = dane.get("kolory")  # tak zapisywały to starsze wersje
        if isinstance(nazwy, list):
            self.postacie = self._poprawne_postacie(nazwy)

    @staticmethod
    def _poprawne_postacie(nazwy):
        """Cztery różne kolory: poprawne z listy zostają, reszta to kolejne wolne."""
        wybrane = [None] * MAKS_GRACZY
        for i, nazwa in enumerate(nazwy[:MAKS_GRACZY]):
            if isinstance(nazwa, str) and nazwa in KOLORY and nazwa not in wybrane:
                wybrane[i] = nazwa
        wolne = [n for n in KOLORY if n not in wybrane]
        return [Postac(nazwa or wolne.pop(0)) for nazwa in wybrane]

    def zapamietaj(self, wybrane):
        """Postacie grających; niegrający dostają kolory, które zostały."""
        nazwy = [p.kolor for p in wybrane]
        nazwy += [p.kolor for p in self.postacie[len(wybrane):]]
        self.postacie = self._poprawne_postacie(nazwy)

    def zapisz(self):
        dane = {k: v for k, v in vars(self).items() if k not in ("plik", "postacie")}
        dane["postacie"] = [asdict(p) for p in self.postacie]
        _zapisz_tekst(self.plik, json.dumps(dane, ensure_ascii=False, indent=2))


# --- Zapisane mapy ---------------------------------------------------------

class BladMapy(Exception):
    """Zrozumiały dla gracza opis, dlaczego nie udała się operacja na mapie."""


class Mapy:
    """Nazwane mapy w osobnym folderze; obecna mapa gry to nadal mapa.json."""

    PRZEDROSTEK = "mapa-"  # dzięki niemu nazwa "CON" nie myli się Windowsowi z urządzeniem

    def __init__(self, obecna=PLIK_MAPY, folder=FOLDER_MAP):
        self.obecna, self.folder = obecna, folder

    @staticmethod
    def popraw_nazwe(nazwa):
        """Zostawia litery, cyfry, spacje, myślniki i podkreślenia."""
        czysta = "".join(z for z in nazwa if z.isalnum() or z in " -_")
        return " ".join(czysta.split())[:MAKS_NAZWA].strip()

    def _plik(self, nazwa):
        if not nazwa or nazwa != self.popraw_nazwe(nazwa):
            raise BladMapy("Ta nazwa mapy jest niepoprawna.")
        return self.folder / f"{self.PRZEDROSTEK}{nazwa}.json"

    def lista(self):
        nazwy = (
            p.stem[len(self.PRZEDROSTEK):] for p in self.folder.glob(self.PRZEDROSTEK + "*.json")
        )
        return sorted((n for n in nazwy if n and n == self.popraw_nazwe(n)), key=str.casefold)

    def istnieje(self, nazwa):
        return nazwa.casefold() in map(str.casefold, self.lista())

    def wolna_nazwa(self, poczatek="Mapa"):
        numer = 1
        while self.istnieje(f"{poczatek} {numer}"):
            numer += 1
        return f"{poczatek} {numer}"

    def zapisz(self, nazwa):
        """Zapisuje obecną mapę gry pod nazwą; istniejącą o tej nazwie zastępuje."""
        self._zapisz_platformy(self._plik(nazwa), wczytaj_mape(self.obecna))

    def _zapisz_platformy(self, plik, platformy):
        tymczasowy = plik.with_name(plik.name + ".tmp")
        try:
            plik.parent.mkdir(parents=True, exist_ok=True)
            zapisz_mape(tymczasowy, platformy)
            os.replace(tymczasowy, plik)
        except OSError as blad:
            raise BladMapy("Nie udało się zapisać mapy na dysku.") from blad

    def odczytaj(self, nazwa):
        """Platformy zapisanej mapy; uszkodzony plik to błąd, a nie mapa domyślna."""
        plik = self._plik(nazwa)
        platformy = wczytaj_mape(plik)
        if platformy == domyslna_mapa():
            # Tak wygląda też wynik dla zepsutego pliku, więc porównujemy treść.
            probny = plik.with_name(plik.name + ".tmp")
            try:
                zapisz_mape(probny, platformy)
                zgodny = probny.read_bytes() == plik.read_bytes()
                probny.unlink()
            except OSError:
                zgodny = False
            if not zgodny:
                raise BladMapy(f"Mapa „{nazwa}” jest uszkodzona.")
        return platformy

    def wczytaj(self, nazwa):
        """Ustawia zapisaną mapę jako obecną.

        Zwraca (platformy, kopia). Gdy obecna mapa nie była nigdzie zapisana,
        najpierw trafia do kopii o podanej nazwie; w innym razie kopia to None.
        """
        platformy = self.odczytaj(nazwa)
        kopia = self._zabezpiecz_obecna()
        self._zapisz_platformy(self.obecna, platformy)
        return platformy, kopia

    def _zabezpiecz_obecna(self):
        try:
            if not self.obecna.exists():
                return None
            tresc = self.obecna.read_bytes()
            if any(self._plik(n).read_bytes() == tresc for n in self.lista()):
                return None
            kopia = self.wolna_nazwa("Poprzednia")
            # Dosłowna kopia pliku nie traci niczego, nawet gdy zapis jest nietypowy.
            shutil.copyfile(self.obecna, self._plik(kopia))
        except OSError as blad:
            raise BladMapy("Nie udało się zachować obecnej mapy, więc jej nie zmieniam.") from blad
        return kopia

    def usun(self, nazwa):
        try:
            self._plik(nazwa).unlink(missing_ok=True)
        except OSError as blad:
            raise BladMapy("Nie udało się usunąć mapy.") from blad


# --- Patyczaki w tle -------------------------------------------------------

class Scena:
    """Patyczaki biegają i walczą na dole ekranu. Rysuje tylko postacie i cienką podłogę."""

    PODLOGA = 690

    def __init__(self, kolory):
        self.platformy = [pygame.Rect(-SZEROKOSC, self.PODLOGA, 3 * SZEROKOSC, 200)]
        self.przeszkody = zawiniete(self.platformy)
        self.efekty = Efekty()
        self.malarz = Malarz()
        self.zwyciezca = None
        self.gracze = [Patyczak(i, k) for i, k in enumerate(kolory)]
        self.animatory = [Animator(self.efekty) for _ in self.gracze]
        self.ruch = [0] * len(self.gracze)
        self.do_decyzji = [random.uniform(0.3, 1.2) for _ in self.gracze]
        for g, anim in zip(self.gracze, self.animatory):
            x = SZEROKOSC * (g.numer + 1) / (len(self.gracze) + 1)
            g.cialo.midbottom = (x, self.PODLOGA)
            g.zwrot = 1 if x < SZEROKOSC / 2 else -1
            anim.resetuj(g)

    def ustaw_kolory(self, kolory):
        for g, kolor in zip(self.gracze, kolory):
            g.kolor = kolor

    def swietuj(self, numer):
        """Zostawia na scenie tylko cieszącego się zwycięzcę; None przywraca walkę."""
        self.zwyciezca = numer
        for i, anim in enumerate(self.animatory):
            anim.wygral = i == numer
        if numer is not None:
            g = self.gracze[numer]
            g.cialo.midbottom = (SZEROKOSC / 2, self.PODLOGA)
            g.odrzut = g.vy = 0.0
            self.animatory[numer].resetuj(g)
            self.animatory[numer].wygral = True

    def _zdecyduj(self, i):
        """Prosty charakter: podejdź do najbliższego, uderz, czasem odskocz lub odpocznij."""
        g = self.gracze[i]
        dystans, cel = min(
            (abs(r.cialo.centerx - g.cialo.centerx), n)
            for n, r in enumerate(self.gracze) if n != i
        )
        strona = 1 if self.gracze[cel].cialo.centerx > g.cialo.centerx else -1
        los = random.random()
        self.do_decyzji[i] = random.uniform(0.25, 0.8)
        if dystans < 60 and los < 0.7:
            self.ruch[i] = 0
            g.zwrot = strona
            g.uderz()
        elif los < 0.6:
            self.ruch[i] = strona
        elif los < 0.75:
            self.ruch[i] = -strona
            g.skocz()
        elif los < 0.85:
            g.skocz()
        else:
            self.ruch[i] = 0
            self.do_decyzji[i] = random.uniform(0.8, 1.8)

    def krok(self):
        self.efekty.krok()
        if self.zwyciezca is not None:
            g = self.gracze[self.zwyciezca]
            g.krok(0, self.platformy)
            self.animatory[self.zwyciezca].krok(g, self.przeszkody)
            return
        for i, g in enumerate(self.gracze):
            self.do_decyzji[i] -= KROK
            if self.do_decyzji[i] <= 0:
                self._zdecyduj(i)
            g.krok(self.ruch[i], self.platformy)
        rozstrzygnij_ciosy(self.gracze, self.platformy)
        for g, anim in zip(self.gracze, self.animatory):
            trafiony = g.zycie < MAKS_ZYCIE
            anim.krok(g, self.przeszkody, True)
            if trafiony:
                kierunek = 1 if g.odrzut > 0 else -1
                self.efekty.trafienie(
                    g.cialo.centerx - kierunek * 8, g.cialo.top + 24, kierunek, False
                )
                g.zycie = MAKS_ZYCIE  # w menu nikt nie przegrywa

    def rysuj(self, ekran, alfa=1.0):
        pygame.draw.line(ekran, (90, 90, 90), (0, self.PODLOGA), (SZEROKOSC, self.PODLOGA), 2)
        for i, (g, anim) in enumerate(zip(self.gracze, self.animatory)):
            if self.zwyciezca in (None, i):
                self.malarz.rysuj(ekran, anim, g.kolor, TLO, alfa)
        self.efekty.rysuj(ekran)


# --- Menu ------------------------------------------------------------------

@dataclass
class Wiersz:
    tekst: str
    wybierz: Callable = None  # Enter lub kliknięcie; może zwrócić akcję dla gry
    zmien: Callable = None  # strzałki w lewo i prawo: zmien(-1) lub zmien(1)
    wartosc: str = ""
    kolor: tuple = None
    mapa: str = None  # nazwa mapy do podglądu


def zarys_platformy(ekran, p):
    pygame.draw.rect(ekran, (235, 235, 235), p, 6, 8)


class Menu:
    """Ekrany: start, postacie, mapy, mapa, nazwa, pytanie, ustawienia i koniec."""

    def __init__(self, dzwieki=None, liczba_graczy=None, ustawienia=None, mapy=None,
                 rysuj_platforme=zarys_platformy):
        self.dzwieki = dzwieki
        self.ustawienia = ustawienia or Ustawienia()
        if liczba_graczy is None:
            liczba_graczy = self.ustawienia.liczba_graczy
        if not MIN_GRACZY <= liczba_graczy <= MAKS_GRACZY:
            raise ValueError(f"Liczba graczy musi być od {MIN_GRACZY} do {MAKS_GRACZY}.")
        self.liczba_graczy = liczba_graczy
        self.liczba_padow = None  # None: nikt nie liczy kontrolerów
        self.miejsca_padow = None  # numery graczy z padem; None: pierwszych liczba_padow
        self.wybor = None  # trwający wybór postaci
        self.mapy = mapy or Mapy()
        self.rysuj_platforme = rysuj_platforme
        self.platformy = None  # ostatnio wczytana mapa, patrz akcja MAPA
        self.mecz = Mecz(liczba_graczy, self.ustawienia.do_ilu)
        self.scena = Scena(self.kolory())
        self.komunikat, self.czas_komunikatu = "", 0.0
        self.nazwa = ""  # wpisywana lub wybrana nazwa mapy
        self.pytanie = ("", None, "start")  # treść, co zrobić na tak, dokąd wrócić
        self._osie = {}  # wychylone gałki, żeby jedno wychylenie było jednym ruchem
        self._podglady = {}
        self._zastosuj_glosnosc()
        self.pokaz("start")

    def kolory(self):
        """Kolory RGB kolejnych graczy."""
        return [KOLORY[n] for n in self.nazwy_graczy()]

    def nazwy_graczy(self):
        """Nazwy kolorów kolejnych graczy, np. do napisu o wygranej."""
        return [p.kolor for p in self.ustawienia.postacie[:self.liczba_graczy]]

    def pokaz(self, ekran, wybrany=0):
        poprzedni = getattr(self, "ekran", None)
        self.ekran = ekran
        self.wybrany = wybrany
        self.przewiniecie = 0
        self._osie.clear()
        if ekran in ("start", "postacie", "ustawienia", "koniec"):
            self.czas_komunikatu = 0.0  # wiadomości o mapach zostają przy mapach
        self._odswiez()
        if ekran == "koniec" or poprzedni == "koniec":
            self.scena.swietuj(self.mecz.zwyciezca if ekran == "koniec" else None)

    def _odswiez(self):
        self.tytul, self.wiersze = getattr(self, f"_ekran_{self.ekran}")()
        self.wybrany = max(0, min(self.wybrany, len(self.wiersze) - 1))
        self._przewin()

    def _przewin(self):
        self.przewiniecie = max(
            0, self.wybrany - WIDOCZNE_WIERSZE + 1, min(self.przewiniecie, self.wybrany)
        )

    def nowy_mecz(self):
        """Zeruje wynik; gra woła to na początku każdego meczu."""
        self.mecz = Mecz(self.liczba_graczy, self.ustawienia.do_ilu)
        self.scena.swietuj(None)

    def przelacz_wyciszenie(self):
        """Klawisz M: działa wszędzie i zmienia to samo ustawienie co menu."""
        self._zmien_wyciszenie(1)
        self._zapisz_ustawienia()

    # Treść ekranów: każdy zwraca tytuł i wiersze.

    def _ekran_start(self):
        return "PATYCZAKI", [
            Wiersz("Graj", self._graj),
            Wiersz("Liczba graczy", zmien=self._zmien_graczy, wartosc=str(self.liczba_graczy)),
            Wiersz("Ustaw platformy", lambda: EDYTUJ),
            Wiersz("Mapy", lambda: self.pokaz("mapy")),
            Wiersz("Ustawienia", lambda: self.pokaz("ustawienia")),
            Wiersz("Wyjście", lambda: WYJSCIE),
        ]

    def _ekran_postacie(self):
        # Wiersz jest dla myszki; klawisze i kontrolery obsługuje _na_wyborze.
        return "Wybór postaci", [Wiersz("Wróć", self._wroc)]
    def _ekran_mapy(self):
        self._podglady.clear()
        return "Mapy", [
            Wiersz("Zapisz obecną mapę", self._nazwij),
            *[Wiersz(n, lambda n=n: self._otworz_mape(n), mapa=n) for n in self.mapy.lista()],
            Wiersz("Wróć", self._wroc),
        ]

    def _ekran_mapa(self):
        return self.nazwa, [
            Wiersz("Wczytaj", self._wczytaj_mape, mapa=self.nazwa),
            Wiersz("Usuń", self._zapytaj_o_usuniecie, mapa=self.nazwa),
            Wiersz("Wróć", self._wroc, mapa=self.nazwa),
        ]

    def _ekran_nazwa(self):
        return "Nazwa mapy", [
            Wiersz("Zapisz", self._zapisz_mape), Wiersz("Wróć", self._wroc),
        ]

    def _ekran_pytanie(self):
        return self.pytanie[0], [Wiersz("Nie", self._wroc), Wiersz("Tak", self._potwierdz)]

    def _ekran_ustawienia(self):
        u = self.ustawienia
        wiersze = [Wiersz("Rundy do wygranej", zmien=self._zmien_rundy, wartosc=str(u.do_ilu))]
        return "Ustawienia", wiersze + [
            Wiersz("Głośność dźwięków", wartosc=f"{u.glosnosc_dzwiekow:.0%}",
                   zmien=lambda k: self._zmien_glosnosc("glosnosc_dzwiekow", k)),
            Wiersz("Głośność muzyki", wartosc=f"{u.glosnosc_muzyki:.0%}",
                   zmien=lambda k: self._zmien_glosnosc("glosnosc_muzyki", k)),
            Wiersz("Wyciszenie", zmien=self._zmien_wyciszenie,
                   wartosc="tak" if u.wyciszone else "nie"),
            Wiersz("Wróć", self._wroc),
        ]

    def _ekran_koniec(self):
        numer = self.mecz.zwyciezca
        tytul = "Koniec meczu" if numer is None else f"Mecz wygrywa {self.nazwy_graczy()[numer]}!"
        return tytul, [
            Wiersz("Rewanż", self._walcz), Wiersz("Menu główne", lambda: self.pokaz("start")),
        ]

    # Co robią wiersze.

    def _powiedz(self, tekst):
        self.komunikat, self.czas_komunikatu = tekst, CZAS_KOMUNIKATU

    def brakuje_padow(self):
        """Ilu kontrolerów brakuje do rozpoczęcia meczu; 0, gdy można grać."""
        if self.liczba_padow is None:
            return 0
        return brakuje_kontrolerow(self.liczba_graczy, self.liczba_padow)

    def powiedz_o_braku(self):
        self._powiedz(opis_braku_przed_meczem(self.brakuje_padow()))

    def _graj(self):
        self.wybor = Wybor(self.ustawienia.postacie[:self.liczba_graczy], KOLORY)
        self._wystartowal = False
        self._figurki = [self._figurka() for _ in range(self.liczba_graczy)]
        self.pokaz("postacie")

    def _walcz(self):
        if self.brakuje_padow():
            self.powiedz_o_braku()
            return None
        return GRAJ

    def _z_padem(self):
        if self.miejsca_padow is not None:
            return {g for g in self.miejsca_padow if g < self.liczba_graczy}
        return set(range(min(self.liczba_padow or 0, self.liczba_graczy)))

    def klawisze(self):
        """{numer gracza: zestaw klawiszy} przed walką."""
        return klawiatura(self.liczba_graczy, self._z_padem())

    def sterowanie(self):
        """Czym gra każdy gracz: "Kontroler 1", "WSAD", "Strzałki" albo "brak"."""
        z_padem, klawisze = self._z_padem(), self.klawisze()
        return [
            f"Kontroler {g + 1}" if g in z_padem
            else ZESTAWY[klawisze[g]] if g in klawisze else "brak"
            for g in range(self.liczba_graczy)
        ]

    def ustaw_pady(self, miejsca):
        """Gra mówi, którzy gracze mają kontroler. Komu zmieniło się sterowanie, ten
        musi zatwierdzić od nowa."""
        przed = self.sterowanie() if self.wybor else []
        self.miejsca_padow, self.liczba_padow = set(miejsca), len(miejsca)
        if self.ekran == "postacie":
            for gracz, (stare, nowe) in enumerate(zip(przed, self.sterowanie())):
                if stare != nowe:
                    self.wybor.cofnij(gracz)
    def _zmien_graczy(self, kierunek):
        ile = MAKS_GRACZY - MIN_GRACZY + 1
        self.liczba_graczy = MIN_GRACZY + (self.liczba_graczy - MIN_GRACZY + kierunek) % ile
        self.ustawienia.liczba_graczy = self.liczba_graczy
        self.mecz = Mecz(self.liczba_graczy, self.ustawienia.do_ilu)
        self.scena = Scena(self.kolory())

    def _wroc(self):
        if self.ekran == "start":
            self.wybrany = len(self.wiersze) - 1  # Esc nie zamyka gry, tylko wskazuje Wyjście
        elif self.ekran == "pytanie":
            self.pokaz(self.pytanie[2])
        elif self.ekran in ("mapa", "nazwa"):
            self.pokaz("mapy")
        else:
            self.pokaz("start", {"mapy": 3, "ustawienia": 4}.get(self.ekran, 0))

    def _nazwij(self):
        self.nazwa = self.mapy.wolna_nazwa()
        self.pokaz("nazwa")

    def _otworz_mape(self, nazwa):
        self.nazwa = nazwa
        self.pokaz("mapa")

    def _zapisz_mape(self):
        nazwa = self.mapy.popraw_nazwe(self.nazwa)
        if not nazwa:
            self._powiedz("Wpisz nazwę mapy.")
            return
        self.nazwa = nazwa
        if self.mapy.istnieje(nazwa):
            self.pytanie = (f"Zastąpić mapę „{nazwa}”?", self._zapisz_na_pewno, "nazwa")
            self.pokaz("pytanie")
        else:
            self._zapisz_na_pewno()

    def _zapisz_na_pewno(self):
        try:
            self.mapy.zapisz(self.nazwa)
            self._powiedz(f"Zapisano mapę „{self.nazwa}”.")
        except BladMapy as blad:
            self._powiedz(str(blad))
        self.pokaz("mapy")

    def _wczytaj_mape(self):
        try:
            self.platformy, kopia = self.mapy.wczytaj(self.nazwa)
        except BladMapy as blad:
            self._powiedz(str(blad))
            return None
        dopisek = f" Poprzednia jest zapisana jako „{kopia}”." if kopia else ""
        self._powiedz(f"Wczytano mapę „{self.nazwa}”.{dopisek}")
        self.pokaz("mapy")
        return MAPA

    def _zapytaj_o_usuniecie(self):
        self.pytanie = (f"Usunąć mapę „{self.nazwa}”?", self._usun_mape, "mapa")
        self.pokaz("pytanie")

    def _usun_mape(self):
        try:
            self.mapy.usun(self.nazwa)
            self._powiedz(f"Usunięto mapę „{self.nazwa}”.")
        except BladMapy as blad:
            self._powiedz(str(blad))
        self.pokaz("mapy")

    def _potwierdz(self):
        return self.pytanie[1]()

    def _zmien_rundy(self, kierunek):
        self.ustawienia.do_ilu = max(1, min(self.ustawienia.do_ilu + kierunek, MAKS_RUND))


    def _zmien_glosnosc(self, nazwa, kierunek):
        wartosc = round(getattr(self.ustawienia, nazwa) * 10 + kierunek * 0.51) / 10
        setattr(self.ustawienia, nazwa, max(0.0, min(wartosc, 1.0)))

    def _zmien_wyciszenie(self, _):
        self.ustawienia.wyciszone = not self.ustawienia.wyciszone

    def _zastosuj_glosnosc(self):
        if self.dzwieki:
            self.dzwieki.ustaw_glosnosc_dzwiekow(self.ustawienia.glosnosc_dzwiekow)
            self.dzwieki.ustaw_glosnosc_muzyki(self.ustawienia.glosnosc_muzyki)
            self.dzwieki.wycisz(self.ustawienia.wyciszone)

    # Sterowanie.

    def obsluz(self, z):
        """Przyjmuje zdarzenie pygame; zwraca akcję dla gry albo None."""
        if z.type == pygame.QUIT:
            return WYJSCIE
        if self.ekran == "postacie":
            return self._na_wyborze(z)
        if z.type == pygame.TEXTINPUT and self.ekran == "nazwa":
            self._wpisz(z.text)
        elif z.type == pygame.KEYDOWN:
            return self._klawisz(z.key)
        elif z.type == pygame.JOYBUTTONDOWN:
            if z.button == 0:
                return self._wybierz()
            if z.button == 1:
                self._cofnij()
        elif z.type == pygame.JOYHATMOTION:
            self._przesun(z.value[0], -z.value[1])
        elif z.type == pygame.JOYAXISMOTION and z.axis in (0, 1):
            self._galka(z)
        elif z.type == pygame.MOUSEMOTION:
            numer = self._pod_myszka(z.pos)
            if numer is not None and numer != self.wybrany:
                self.wybrany = numer
                self._klik()
        elif z.type == pygame.MOUSEWHEEL:
            self._przesun(0, -max(-1, min(z.y, 1)))
        elif z.type == pygame.MOUSEBUTTONDOWN and z.button == 1:
            return self._klik_myszka(z.pos)
        return None

    def _na_wyborze(self, z):
        """Każdy wybiera swoim sterowaniem; Esc albo B niegotowego wraca do menu."""
        if z.type == pygame.KEYDOWN:
            if z.key == pygame.K_ESCAPE:
                self._cofnij()
            elif z.key == pygame.K_m:
                self.przelacz_wyciszenie()
            for gracz, zestaw in self.klawisze().items():
                lewo, prawo, _, cofnij, zatwierdz = KLAWISZE[zestaw]
                if z.key in (lewo, prawo):
                    self._wybor_koloru(gracz, 1 if z.key == prawo else -1)
                elif z.key == zatwierdz and self.wybor.zatwierdz(gracz):
                    self._klik()
                elif z.key == cofnij and self.wybor.cofnij(gracz):
                    self._klik()
        elif z.type in (pygame.JOYBUTTONDOWN, pygame.JOYHATMOTION, pygame.JOYAXISMOTION):
            self._pad_na_wyborze(z)
        elif z.type == pygame.MOUSEBUTTONDOWN and z.button == 1:
            return self._klik_myszka(z.pos)
        return None

    def _pad_na_wyborze(self, z):
        # Gra dopisuje do zdarzenia numer gracza; bez niej numer pada to numer gracza.
        gracz = getattr(z, "gracz", getattr(z, "instance_id", -1))
        gra_w_to = gracz in self._z_padem()
        if z.type == pygame.JOYBUTTONDOWN:
            if z.button == 0 and gra_w_to and self.wybor.zatwierdz(gracz):
                self._klik()
            elif z.button == 1:
                if gra_w_to and self.wybor.cofnij(gracz):
                    self._klik()
                else:
                    self._cofnij()
        elif z.type == pygame.JOYHATMOTION:
            if gra_w_to and z.value[0]:
                self._wybor_koloru(gracz, z.value[0])
        elif z.axis == 0:
            klucz, kierunek = (gracz, "wybor"), 1 if z.value > 0 else -1
            if abs(z.value) < 0.35:
                self._osie.pop(klucz, None)
            elif abs(z.value) > 0.6 and self._osie.get(klucz) != kierunek:
                self._osie[klucz] = kierunek
                if gra_w_to:
                    self._wybor_koloru(gracz, kierunek)

    def _wybor_koloru(self, gracz, kierunek):
        if self.wybor.zmien(gracz, kierunek):
            self._klik()
    def _klawisz(self, klawisz):
        pisze = self.ekran == "nazwa"
        if klawisz in (pygame.K_RETURN, pygame.K_KP_ENTER):
            return self._wybierz()
        if klawisz == pygame.K_ESCAPE:
            self._cofnij()
        elif klawisz == pygame.K_BACKSPACE and pisze:
            self.nazwa = self.nazwa[:-1]
        elif klawisz in (pygame.K_UP, pygame.K_DOWN):
            self._przesun(0, 1 if klawisz == pygame.K_DOWN else -1)
        elif klawisz in (pygame.K_LEFT, pygame.K_RIGHT):
            self._przesun(1 if klawisz == pygame.K_RIGHT else -1, 0)
        elif not pisze:  # przy wpisywaniu nazwy litery i spacja są tekstem
            if klawisz == pygame.K_SPACE:
                return self._wybierz()
            if klawisz == pygame.K_m:
                self.przelacz_wyciszenie()
            kierunki = {pygame.K_w: (0, -1), pygame.K_s: (0, 1),
                        pygame.K_a: (-1, 0), pygame.K_d: (1, 0)}
            if klawisz in kierunki:
                self._przesun(*kierunki[klawisz])
        return None

    def _wpisz(self, tekst):
        czysty = "".join(z for z in tekst if z.isalnum() or z in " -_")
        self.nazwa = (self.nazwa + czysty).lstrip()[:MAKS_NAZWA]

    def _galka(self, z):
        pad = getattr(z, "instance_id", None)
        kierunek = 1 if z.value > 0 else -1
        if abs(z.value) < 0.35:
            self._osie.pop((pad, z.axis), None)
        elif abs(z.value) > 0.6 and self._osie.get((pad, z.axis)) != kierunek:
            self._przesun(*((kierunek, 0) if z.axis == 0 else (0, kierunek)))
            self._osie[(pad, z.axis)] = kierunek

    def _przesun(self, dx, dy):
        if dy:
            self.wybrany = (self.wybrany + dy) % len(self.wiersze)
            self._przewin()
            self._klik()
        elif dx and self.wiersze[self.wybrany].zmien:
            self._zmien(dx)

    def _zmien(self, kierunek):
        self.wiersze[self.wybrany].zmien(kierunek)
        self._zapisz_ustawienia()
        self._klik()

    def _zapisz_ustawienia(self):
        self._zastosuj_glosnosc()
        try:
            self.ustawienia.zapisz()
        except OSError:
            self._powiedz("Nie udało się zapisać ustawień na dysku.")
        self._odswiez()

    def _wybierz(self):
        wiersz = self.wiersze[self.wybrany]
        if wiersz.wybierz:
            self._klik()
            return wiersz.wybierz()
        self._zmien(1)
        return None

    def _cofnij(self):
        self._klik()
        self._wroc()

    def _klik(self):
        if self.dzwieki:
            self.dzwieki.graj("klik")

    # Układ i rysowanie.

    def _ramka(self, numer):
        """Miejsce wiersza na ekranie albo None, gdy jest przewinięty."""
        miejsce = numer - self.przewiniecie
        widoczne = min(len(self.wiersze), WIDOCZNE_WIERSZE)
        if not 0 <= miejsce < widoczne:
            return None
        wysokosc = min(62, 368 // widoczne)
        gora = {"nazwa": 290, "koniec": 290, "postacie": 646}.get(self.ekran, 190)
        ramka = pygame.Rect(0, gora + miejsce * wysokosc, 620, wysokosc)
        ramka.centerx = SZEROKOSC // 2
        return ramka

    def _pod_myszka(self, poz):
        for i in range(len(self.wiersze)):
            ramka = self._ramka(i)
            if ramka and ramka.collidepoint(poz):
                return i
        return None

    def _klik_myszka(self, poz):
        numer = self._pod_myszka(poz)
        if numer is None:
            return None
        self.wybrany = numer
        if self.wiersze[numer].zmien:
            ramka = self._ramka(numer)
            if poz[0] > ramka.right - 270:  # lewa połowa wartości zmniejsza, prawa zwiększa
                self._zmien(1 if poz[0] > ramka.right - 135 else -1)
            return None
        return self._wybierz()

    def krok(self):
        """Jeden krok animacji i odliczania, co KROK sekund; po odliczaniu zwraca GRAJ."""
        self.czas_komunikatu = max(0.0, self.czas_komunikatu - KROK)
        if self.ekran != "postacie":
            self.scena.krok()
            return None
        for figurka, gotowy in zip(self._figurki, self.wybor.gotowi):
            self._krok_figurki(figurka, gotowy)
        komplet = "brak" not in self.sterowanie()
        if self._wystartowal or not self.wybor.krok(KROK, komplet):
            return None
        self._wystartowal = True
        self.ustawienia.zapamietaj(self.wybor.postacie)
        self._zapisz_ustawienia()
        self.scena.ustaw_kolory(self.kolory())
        return GRAJ

    def rysuj(self, ekran, alfa=1.0):
        ekran.fill(TLO)
        if self.ekran != "postacie":  # tam patyczaki stoją w polach graczy
            self.scena.rysuj(ekran, alfa)
        rozmiar = 110 if self.ekran == "start" else 76
        kolor, wysokosc_tytulu = JASNY, 70 if self.ekran == "postacie" else 110
        if self.ekran == "koniec" and self.mecz.zwyciezca is not None:
            kolor = self.kolory()[self.mecz.zwyciezca]
        while rozmiar > 30 and len(self.tytul) * rozmiar * 0.45 > SZEROKOSC - 120:
            rozmiar -= 4
        napis(ekran, self.tytul, rozmiar, kolor, center=(SZEROKOSC // 2, wysokosc_tytulu))
        if self.ekran == "koniec":
            rysuj_wynik(ekran, self.mecz, self.kolory(), (SZEROKOSC // 2, 205), 90)
        if self.ekran == "nazwa":
            napis(ekran, self.nazwa + "_", 56, OSTRZEZENIE, center=(SZEROKOSC // 2, 215))
        if self.ekran == "postacie":
            self._rysuj_postacie(ekran, alfa)
        for i, wiersz in enumerate(self.wiersze):
            ramka = self._ramka(i)
            if ramka:
                self._rysuj_wiersz(ekran, wiersz, ramka, i == self.wybrany)
        self._rysuj_przewijanie(ekran)
        nazwa_mapy = self.wiersze[self.wybrany].mapa
        if nazwa_mapy:
            ekran.blit(self._podglad(nazwa_mapy), (970, 230))
        komunikat = self.komunikat if self.czas_komunikatu > 0 else ""
        # O braku kontrolera mówimy od razu i przez cały czas, a nie dopiero po "Graj".
        ekrany_meczu = ("start", "postacie", "koniec")
        if not komunikat and self.ekran in ekrany_meczu and self.brakuje_padow():
            komunikat = opis_braku_przed_meczem(self.brakuje_padow())
        if komunikat:
            y = 612 if self.ekran == "postacie" else 582
            napis(ekran, komunikat, 28, OSTRZEZENIE, center=(SZEROKOSC // 2, y))

    # Pola graczy na ekranie wyboru.

    def karta(self, gracz):
        """Miejsce pola gracza na ekranie."""
        szerokosc, odstep = 270, 20
        lewa = (SZEROKOSC - self.liczba_graczy * (szerokosc + odstep) + odstep) // 2
        return pygame.Rect(lewa + gracz * (szerokosc + odstep), 130, szerokosc, 430)

    def _figurka(self):
        """Patyczak stojący w polu gracza, na własnej małej kartce."""
        g = Patyczak(0, (0, 0, 0))
        g.cialo.midbottom = (50, 90)
        anim = Animator(Efekty())
        anim.resetuj(g)
        return g, anim

    def _krok_figurki(self, figurka, gotowy):
        g, anim = figurka
        podloga = [pygame.Rect(-100, 90, 300, 40)]
        g.krok(0, podloga)
        anim.wygral = gotowy  # gotowy się cieszy
        anim.krok(g, podloga)

    def _rysuj_postacie(self, ekran, alfa):
        jak = {
            "Kontroler": "lewo/prawo, A gotowe, B cofnij",
            "WSAD": "A D, C gotowe, S cofnij",
            "Strzałki": "strzałki, przecinek, w dół cofnij",
            "brak": "podłącz kontroler",
        }
        malarz = self.scena.malarz
        for i, czym in enumerate(self.sterowanie()):
            pole, gotowy = self.karta(i), self.wybor.gotowi[i]
            nazwa = self.wybor.postacie[i].kolor
            kolor, x = KOLORY[nazwa], pole.centerx
            pygame.draw.rect(ekran, kolor, pole, 10 if gotowy else 3, 16)
            napis(ekran, f"Gracz {i + 1}", 52, kolor, center=(x, pole.top + 36))
            napis(ekran, "brak kontrolera" if czym == "brak" else czym, 36,
                  OSTRZEZENIE if czym == "brak" else JASNY, center=(x, pole.top + 76))
            napis(ekran, jak[czym.split()[0]], 22, SZARY, center=(x, pole.top + 104))
            kartka = pygame.Surface((100, 100))
            g, anim = self._figurki[i]
            malarz.rysuj(kartka, anim, kolor, TLO, alfa)
            kartka = pygame.transform.smoothscale(kartka, (190, 190))
            kartka.set_colorkey(TLO)
            ekran.blit(kartka, kartka.get_rect(midtop=(x, pole.top + 108)))
            self._rysuj_kolory(ekran, i, x, pole.top + 312, gotowy)
            # Miejsce między kolorami a stanem jest dla następnych wierszy, np. czapek.
            napis(ekran, "GOTOWY" if gotowy else "wybiera", 52 if gotowy else 34,
                  JASNY if gotowy else SZARY, center=(x, pole.bottom - 30))
        if self.wybor.odliczanie is not None:
            tekst = f"Start za {max(1, math.ceil(self.wybor.odliczanie))}"
            napis(ekran, tekst, 60, JASNY, center=(SZEROKOSC // 2, 590))
        else:
            napis(ekran, "Walka ruszy, gdy wszyscy będą gotowi      Esc: menu", 28, SZARY,
                  center=(SZEROKOSC // 2, 584))

    def _rysuj_kolory(self, ekran, gracz, x, y, gotowy):
        """Nazwa koloru i kropki wszystkich kolorów; zajęte przez innych są przekreślone."""
        nazwa = self.wybor.postacie[gracz].kolor
        napis(ekran, nazwa, 36, KOLORY[nazwa], center=(x, y))
        if not gotowy:
            self._strzalka(ekran, x - 100, y, -1, JASNY)
            self._strzalka(ekran, x + 100, y, 1, JASNY)
        for numer, (inny, rgb) in enumerate(KOLORY.items()):
            srodek = (x + (numer - 1.5) * 42, y + 34)
            if self.wybor.zajety(inny, gracz):
                pygame.draw.circle(ekran, rgb, srodek, 12, 2)
                for dx in (-8, 8):
                    pygame.draw.line(ekran, SZARY, (srodek[0] - dx, srodek[1] - 8),
                                     (srodek[0] + dx, srodek[1] + 8), 3)
            else:
                pygame.draw.circle(ekran, rgb, srodek, 12)
            if inny == nazwa:
                pygame.draw.circle(ekran, JASNY, srodek, 17, 2)
    def _rysuj_wiersz(self, ekran, wiersz, ramka, wybrany):
        rozmiar = int(min(46, ramka.h * 0.82))
        kolor = JASNY if wybrany else SZARY
        y = ramka.centery
        if not wiersz.zmien:
            pole = napis(ekran, wiersz.tekst, rozmiar, kolor, center=ramka.center)
            if wybrany:
                for bok, k in ((pole.left - 34, 1), (pole.right + 34, -1)):
                    self._strzalka(ekran, bok, y, k, self.kolory()[0])
            return
        napis(ekran, wiersz.tekst, rozmiar, kolor, midleft=(ramka.left + 10, y))
        srodek = ramka.right - 135
        # Kolor gracza widać zawsze, także gdy wiersz nie jest wybrany.
        napis(ekran, wiersz.wartosc, rozmiar, wiersz.kolor or kolor, center=(srodek, y))
        if wybrany:
            self._strzalka(ekran, srodek - 118, y, -1, JASNY)
            self._strzalka(ekran, srodek + 118, y, 1, JASNY)

    @staticmethod
    def _strzalka(ekran, x, y, kierunek, kolor):
        pygame.draw.polygon(
            ekran, kolor, [(x - 6 * kierunek, y - 10), (x - 6 * kierunek, y + 10),
                           (x + 9 * kierunek, y)],
        )

    def _rysuj_przewijanie(self, ekran):
        """Kreski nad i pod listą mówią, że jest coś dalej."""
        if self.przewiniecie:
            napis(ekran, "...", 40, SZARY, midbottom=(SZEROKOSC // 2, 186))
        if self.przewiniecie + WIDOCZNE_WIERSZE < len(self.wiersze):
            napis(ekran, "...", 40, SZARY, midtop=(SZEROKOSC // 2, 548))

    def _podglad(self, nazwa):
        """Miniatura mapy; po wejściu na listę map powstaje od nowa."""
        if nazwa not in self._podglady:
            duzy = pygame.Surface((SZEROKOSC, WYSOKOSC))
            try:
                for p in self.mapy.odczytaj(nazwa):
                    self.rysuj_platforme(duzy, p)
            except BladMapy:
                napis(duzy, "uszkodzona", 160, OSTRZEZENIE, center=duzy.get_rect().center)
            maly = pygame.transform.smoothscale(duzy, (288, 162))
            pygame.draw.rect(maly, SZARY, maly.get_rect(), 1)
            self._podglady[nazwa] = maly
        return self._podglady[nazwa]


# --- Samodzielny pokaz -----------------------------------------------------

def pokaz(liczba_graczy=None):
    """Menu bez gry: Graj losuje rundy do końca meczu, reszta działa naprawdę."""
    pygame.init()
    ekran = pygame.display.set_mode(
        (SZEROKOSC, WYSOKOSC), pygame.SCALED | pygame.RESIZABLE
    )
    pygame.display.set_caption("Patyczaki: menu")
    try:
        from dzwieki import Dzwieki
        dzwieki = Dzwieki()
        dzwieki.start_muzyki()
    except ImportError:
        dzwieki = None
    menu = Menu(dzwieki, liczba_graczy)
    pady, zegar, zalegle = [], pygame.time.Clock(), 0.0
    while True:
        zalegle += min(zegar.tick(144) / 1000, 0.1)
        for z in pygame.event.get():
            if z.type == pygame.JOYDEVICEADDED:
                pady.append(pygame.joystick.Joystick(z.device_index))
            elif z.type == pygame.KEYDOWN and z.key == pygame.K_F11:
                pygame.display.toggle_fullscreen()
            akcja = menu.obsluz(z)
            if akcja == WYJSCIE:
                pygame.quit()
                return
            if akcja == GRAJ:
                menu.nowy_mecz()
                while menu.mecz.zwyciezca is None:
                    menu.mecz.runda(random.choice((None, *range(menu.liczba_graczy))))
                menu.pokaz("koniec")
            elif akcja == EDYTUJ:
                menu._powiedz("Tu gra otworzy ustawianie platform.")
        while zalegle >= KROK:
            if menu.krok() == GRAJ:
                menu.nowy_mecz()
                while menu.mecz.zwyciezca is None:
                    menu.mecz.runda(random.choice((None, *range(menu.liczba_graczy))))
                menu.pokaz("koniec")
            zalegle -= KROK
        menu.rysuj(ekran, zalegle / KROK)
        pygame.display.flip()


if __name__ == "__main__":
    pokaz()
