"""Zasady broni bez rysowania: spadanie, podnoszenie, ataki i pociski.

Podłączenie do gry:
    bronie = Bronie()
    bronie.nowa_runda()                      # przy każdej nowej rundzie
    zdarzenia = bronie.krok(gracze, platformy, walka=not koniec)

krok() wywołuj raz na krok fizyki: po gracz.krok(), a przed rozstrzygnij_ciosy().
Uzbrojonym zabiera chce_uderzyc, więc pięściami biją tylko gracze bez broni.
Zmiana platform powoduje ponowne liczenie miejsc lądowania (do ok. 0,1 s).

Stan do rysowania:
    bronie.lezace     lista Lezaca: rodzaj, x (środek), y (spód), spada
    bronie.pociski    lista Pocisk: x, y, zwrot, wlasciciel (numer gracza), rodzaj
    bronie.bron(g)    None albo Trzymana: rodzaj, zostalo, zwrot(g), faza()
Do dźwięków i efektów: zdarzenia zwracane przez krok().
"""

import math
import random
from collections import deque
from dataclasses import dataclass, field
from typing import NamedTuple

import pygame

from ksztalty import kat, koliduje, obwiednia, przecina, rodzaj, zakres_x, zakres_y
from swiat import (
    KROK, PRZESUNIECIA, SZEROKOSC, WYSOKOSC, WZROST, ZASIEG_CIOSU, przeszkody_w_grze, zawiniete,
)

PISTOLET, WLOCZNIA, MIECZ, BAZOOKA = "pistolet", "wlocznia", "miecz", "bazooka"
STRZELAJACE = (PISTOLET, BAZOOKA)

# Po tylu strzałach (broń palna) albo trafieniach (biała) broń znika.
UZYCIA_PISTOLETU, UZYCIA_WLOCZNI, UZYCIA_MIECZA, UZYCIA_BAZOOKI = 6, 3, 4, 1
# Jak często spada dana broń w porównaniu z innymi.
CZESTOSC = {PISTOLET: 2, WLOCZNIA: 2, MIECZ: 2, BAZOOKA: 1}

PREDKOSC_RAKIETY = 450
ZASIEG_RAKIETY = 900  # na końcu zasięgu wybucha
ROZMIAR_RAKIETY = 10
PROMIEN_WYBUCHU = 100
# (najdalej od środka wybuchu do ciała, punkty życia)
OBRAZENIA_WYBUCHU = ((35, 5), (70, 3), (PROMIEN_WYBUCHU, 2))
ODRZUT_WYBUCHU = 650
PODBICIE_WYBUCHU = 380

MAKS_LEZACYCH = 2  # razem z tymi, które jeszcze spadają
ODSTEP_POJAWIANIA = (8, 12)  # co ile sekund spada broń: od, do
PREDKOSC_BRONI = 320  # spadanie, piksele na sekundę
OBRAZENIA_BRONI = {PISTOLET: 1, WLOCZNIA: 2, MIECZ: 2}  # punkty życia; bazooka: wyżej

PREDKOSC_POCISKU = 1100
ZASIEG_POCISKU = 1200  # potem znika; mniej niż szerokość planszy, więc nie krąży
ROZMIAR_POCISKU = 6
WYLOT_LUFY = 36  # od środka patyczaka


class Rodzaj(NamedTuple):
    uzycia: int  # strzały pistoletu albo trafienia, po których broń pęka
    zasieg: float  # jak daleko przed patyczaka sięga; pistolet: 0
    zamach: float  # czasy faz ataku w sekundach
    cios: float
    powrot: float


RODZAJE = {
    PISTOLET: Rodzaj(UZYCIA_PISTOLETU, 0, 0.0, 0.08, 0.32),
    WLOCZNIA: Rodzaj(UZYCIA_WLOCZNI, 2 * ZASIEG_CIOSU, 0.10, 0.10, 0.35),
    MIECZ: Rodzaj(UZYCIA_MIECZA, 1.5 * ZASIEG_CIOSU, 0.05, 0.10, 0.25),
    BAZOOKA: Rodzaj(UZYCIA_BAZOOKI, 0, 0.0, 0.2, 1.0),
}

# Tak jak pięść: cios stojącego przechodzi nad kucającym, cios z kucków trafia każdego.
WYSOKOSC_ATAKU, WYSOKOSC_ATAKU_KUCAJAC = 22, 16  # od czubka głowy
GRUBOSC_ATAKU = 20

SZEROKOSC_CIALA = 28  # jak w Patyczak
SZEROKOSC_BRONI, WYSOKOSC_BRONI = SZEROKOSC_CIALA, 24  # obszar podnoszenia
ODSTEP_BRONI = 80  # dwie bronie nie spadają w to samo miejsce
NAJWYZSZE_MIEJSCE = 40  # wyżej broń byłaby ucięta przez krawędź ekranu

# Siatka, na której sprawdzamy, dokąd patyczak może dojść.
SIATKA_X, SIATKA_Y = 20, 10
WYSOKOSC_SKOKU = 125  # trochę mniej niż naprawdę, żeby broń nie leżała na styk


DZWIEKI_ATAKU = {
    PISTOLET: "strzal", WLOCZNIA: "wlocznia", MIECZ: "miecz", BAZOOKA: "bazooka",
}


class Zdarzenie(NamedTuple):
    """Co się stało w kroku.

    typ: "pojawienie", "ladowanie", "podniesienie", "atak", "trafienie",
    "odprysk" (pocisk w platformie), "wybuch" (rakieta; ma promien)
    albo "zuzycie" (broń pękła lub nie ma naboi).
    """
    typ: str
    rodzaj: str
    x: float
    y: float
    gracz: int | None = None  # kto podniósł, atakuje lub zużył
    cel: int | None = None  # kto oberwał
    kierunek: int = 0
    promien: float = 0

    @property
    def dzwiek(self):
        """Nazwa dźwięku z dzwieki.py albo None."""
        if self.typ == "atak":
            return DZWIEKI_ATAKU[self.rodzaj]
        if self.typ == "zuzycie":
            return "klik" if self.rodzaj in STRZELAJACE else "pekniecie"
        if self.typ == "trafienie" and self.rodzaj == BAZOOKA:
            return None  # słychać sam wybuch
        return {
            "podniesienie": "podniesienie", "trafienie": "mocne_trafienie", "wybuch": "wybuch",
        }.get(self.typ)


@dataclass
class Lezaca:
    rodzaj: str
    x: float  # środek
    y: float  # spód
    cel_y: float  # wysokość powierzchni, na której wyląduje

    @property
    def spada(self):
        return self.y < self.cel_y

    @property
    def obszar(self):
        return pygame.FRect(
            self.x - SZEROKOSC_BRONI / 2, self.y - WYSOKOSC_BRONI,
            SZEROKOSC_BRONI, WYSOKOSC_BRONI,
        )


@dataclass
class Pocisk:
    x: float
    y: float
    zwrot: int
    wlasciciel: int
    zostalo: float = ZASIEG_POCISKU
    rodzaj: str = PISTOLET


@dataclass
class Trzymana:
    rodzaj: str
    zostalo: int
    czas_ataku: float | None = None  # None: nie atakuje
    kierunek: int = 1  # strona, w którą idzie trwający atak
    czeka: bool = False  # cios wciśnięty w trakcie poprzedniego ataku
    trafieni: set = field(default_factory=set)  # w trwającym ataku

    def faza(self):
        """(nazwa, postęp 0..1); nazwa: "spoczynek", "zamach", "cios" lub "powrot"."""
        if self.czas_ataku is None:
            return "spoczynek", 0.0
        czas = self.czas_ataku
        for nazwa in ("zamach", "cios", "powrot"):
            dlugosc = getattr(RODZAJE[self.rodzaj], nazwa)
            if czas < dlugosc:
                return nazwa, czas / dlugosc
            czas -= dlugosc
        return "powrot", 1.0

    def zwrot(self, gracz):
        """W którą stronę rysować broń: w trakcie ataku strona jest ustalona."""
        return gracz.zwrot if self.czas_ataku is None else self.kierunek


def wysokosc_ataku(gracz):
    return gracz.cialo.top + (WYSOKOSC_ATAKU_KUCAJAC if gracz.kuca else WYSOKOSC_ATAKU)


def obszar_ataku(gracz, kierunek, zasieg):
    """Od środka ciała do końca broni, żeby trafiać też stojącego tuż obok."""
    dlugosc = gracz.cialo.w / 2 + zasieg
    x = gracz.cialo.centerx
    return pygame.FRect(
        x if kierunek > 0 else x - dlugosc,
        wysokosc_ataku(gracz) - GRUBOSC_ATAKU / 2, dlugosc, GRUBOSC_ATAKU,
    )


# --- Gdzie broń może wylądować ----------------------------------------------

KOLUMNY, WIERSZE = SZEROKOSC // SIATKA_X, WYSOKOSC // SIATKA_Y


def _zajete(platformy):
    """Pola siatki, w których stojący patyczak zderza się z platformą."""
    zajete = set()
    cialo = pygame.FRect(0, 0, SZEROKOSC_CIALA, WZROST)
    for p in platformy:
        ramka = obwiednia(p)
        for i in range((ramka.left - SZEROKOSC_CIALA) // SIATKA_X, ramka.right // SIATKA_X + 1):
            for j in range((ramka.top - WZROST) // SIATKA_Y, ramka.bottom // SIATKA_Y + 1):
                cialo.topleft = i * SIATKA_X, j * SIATKA_Y
                if koliduje(cialo, p):
                    zajete.add((i % KOLUMNY, j % WIERSZE))
    return zajete


def osiagalne(gracze, platformy):
    """Pola siatki, do których gracze mogą dojść, doskoczyć lub spaść.

    To przybliżenie ruchu z swiat.py: skok ma ograniczoną wysokość, ściana pozwala
    wybić się ponownie, a w powietrzu ruch w bok też zużywa zapas skoku.
    """
    zajete = _zajete(platformy)
    zapas = {}  # pole -> ile jeszcze można wznieść się w górę
    kolejka = deque()

    def odwiedz(i, j, ile):
        pole = i % KOLUMNY, j % WIERSZE
        if pole not in zajete and ile > zapas.get(pole, -1):
            zapas[pole] = ile
            kolejka.append(pole)

    for g in gracze:
        i, j = int(g.cialo.left // SIATKA_X), int(g.cialo.top // SIATKA_Y)
        for di, dj in ((0, 0), (1, 0), (0, -1), (1, -1)):
            odwiedz(i + di, j + dj, 0)
    while kolejka:
        i, j = kolejka.popleft()
        ile = zapas[i, j]
        dol = (i, (j + 1) % WIERSZE) in zajete
        boki = [((i + s) % KOLUMNY, j) in zajete for s in (-1, 1)]
        if dol or any(boki):
            ile = zapas[i, j] = WYSOKOSC_SKOKU
        if ile >= SIATKA_Y:
            odwiedz(i, j - 1, ile - SIATKA_Y)
        for s, zajety_bok in zip((-1, 1), boki):
            if ile >= SIATKA_Y:
                odwiedz(i + s, j, ile - SIATKA_Y)
            elif not zajety_bok or not dol:
                odwiedz(i + s, j + 1, 0)
        odwiedz(i, j + 1, 0)
    return set(zapas)


def miejsca_ladowania(platformy, dostepne):
    """Lista (x, początek spadania, wysokość powierzchni) dla osiągalnych miejsc."""
    miejsca = []
    przeszkody = zawiniete(platformy)
    for i in range(KOLUMNY):
        lewa = i * SIATKA_X
        zakresy = sorted(
            z for p in przeszkody
            if (z := zakres_y(p, lewa, lewa + SZEROKOSC_BRONI)) and z[1] > 0
        )
        # Platformy przy samej górze ekranu broń omija, zaczynając pod nimi.
        poczatek = 0
        for gora, dol in zakresy:
            if gora < poczatek + NAJWYZSZE_MIEJSCE:
                poczatek = max(poczatek, dol)
                continue
            pole = i, int((gora - WZROST) // SIATKA_Y) % WIERSZE
            if gora < WYSOKOSC and pole in dostepne:
                start = poczatek + WYSOKOSC_BRONI if poczatek else 0
                miejsca.append((lewa + SZEROKOSC_BRONI / 2, start, gora))
            break
    return miejsca


# --- Bronie w grze ------------------------------------------------------------

class Bronie:
    def __init__(self, los=None):
        self.los = los or random.Random()
        self._klucz = None  # mapa i starty, dla których policzono miejsca lądowania
        self._miejsca = []
        self._przeszkody = []
        self._ramki = []
        self.nowa_runda()

    def nowa_runda(self, gracze=(), platformy=()):
        """Z graczami i platformami liczy miejsca lądowania od razu, a nie w trakcie walki."""
        self.lezace = []
        self.pociski = []
        self.trzymane = {}  # numer gracza -> Trzymana
        self.do_pojawienia = self.los.uniform(*ODSTEP_POJAWIANIA)
        self._mapa = None  # opis platform w tej rundzie; None: jeszcze nieznany
        self._zapamietaj_mape(gracze, platformy)

    def bron(self, gracz):
        return self.trzymane.get(gracz.numer)

    def krok(self, gracze, platformy, walka=True):
        """Jeden krok; zwraca listę Zdarzenie. walka=False po zakończonej rundzie."""
        zdarzenia = []
        self._opusc_bronie(zdarzenia)
        if not walka:
            self.pociski.clear()
            for trzymana in self.trzymane.values():
                trzymana.czeka = False
                self._posun_atak(trzymana)
            return zdarzenia

        zywi = [g for g in gracze if g.zycie > 0]
        for g in gracze:
            if g.zycie <= 0:
                self.trzymane.pop(g.numer, None)
        self._zapamietaj_mape(zywi, platformy)
        self._zrzuc_bron(zdarzenia)
        self._podnies(zywi, zdarzenia)

        # Najpierw zbieramy wszystkie trafienia, żeby gracze mogli trafić się jednocześnie.
        przeszkody = self._przeszkody
        trafienia = []
        for pocisk in self.pociski[:]:
            predkosc = PREDKOSC_RAKIETY if pocisk.rodzaj == BAZOOKA else PREDKOSC_POCISKU
            self._przesun_pocisk(pocisk, predkosc * KROK, zywi, trafienia, zdarzenia)
        for g in zywi:
            if trzymana := self.bron(g):
                self._atakuj(g, trzymana, zywi, przeszkody, trafienia, zdarzenia)
        for cel, kierunek, ciosy, wybuch_y in trafienia:
            for _ in range(ciosy):
                cel.oberwij(kierunek)
            if wybuch_y is not None:  # wybuch odrzuca mocniej i od swojego środka
                cel.odrzut = kierunek * ODRZUT_WYBUCHU
                pod_spodem = cel.cialo.centery > wybuch_y + cel.cialo.h / 2
                cel.vy = PODBICIE_WYBUCHU if pod_spodem else -PODBICIE_WYBUCHU
        return zdarzenia

    def _zapamietaj_mape(self, zywi, platformy):
        mapa = [(p.x, p.y, p.w, p.h, rodzaj(p), kat(p)) for p in platformy]
        if not zywi or mapa == self._mapa:
            return
        self._mapa = mapa
        # Następna runda na tej samej mapie zwykle zaczyna się z tych samych miejsc.
        klucz = mapa, [tuple(g.cialo) for g in zywi]
        if klucz == self._klucz:
            return
        self._klucz = klucz
        self._miejsca = miejsca_ladowania(platformy, osiagalne(zywi, platformy))
        self._przeszkody = przeszkody_w_grze(platformy)
        self._ramki = [obwiednia(p) for p in self._przeszkody]

    # --- Broń na planszy ---

    def _opusc_bronie(self, zdarzenia):
        for b in self.lezace:
            if b.spada:
                b.y = min(b.y + PREDKOSC_BRONI * KROK, b.cel_y)
                if not b.spada:
                    zdarzenia.append(Zdarzenie("ladowanie", b.rodzaj, b.x, b.y))

    def _zrzuc_bron(self, zdarzenia):
        if len(self.lezace) >= MAKS_LEZACYCH:
            return
        self.do_pojawienia -= KROK
        if self.do_pojawienia > 0:
            return
        self.do_pojawienia = self.los.uniform(*ODSTEP_POJAWIANIA)
        miejsca = [
            m for m in self._miejsca
            if all(self._odstep_x(m[0], b.x) >= ODSTEP_BRONI for b in self.lezace)
        ]
        if miejsca:
            x, y, cel_y = self.los.choice(miejsca)
            rodzaj = self.los.choices(list(RODZAJE), [CZESTOSC[r] for r in RODZAJE])[0]
            self.lezace.append(Lezaca(rodzaj, x, y, cel_y))
            zdarzenia.append(Zdarzenie("pojawienie", rodzaj, x, y))

    @staticmethod
    def _odstep_x(a, b):
        roznica = abs(a - b) % SZEROKOSC
        return min(roznica, SZEROKOSC - roznica)

    def _podnies(self, zywi, zdarzenia):
        for b in self.lezace[:]:
            if b.spada:
                continue
            chetni = [
                g for g in zywi
                if g.numer not in self.trzymane
                and any(b.obszar.colliderect(g.cialo.move(d)) for d in PRZESUNIECIA)
            ]
            if not chetni:
                continue
            # Gdy dwóch wejdzie naraz, wygrywa bliższy, a przy równej odległości los.
            g = min(chetni, key=lambda g: (
                self._odstep_x(g.cialo.centerx, b.x), self.los.random()))
            self.lezace.remove(b)
            self.trzymane[g.numer] = Trzymana(b.rodzaj, RODZAJE[b.rodzaj].uzycia)
            zdarzenia.append(Zdarzenie("podniesienie", b.rodzaj, b.x, b.y, g.numer))

    # --- Ataki ---

    @staticmethod
    def _posun_atak(trzymana):
        if trzymana.czas_ataku is None:
            return
        trzymana.czas_ataku += KROK
        r = RODZAJE[trzymana.rodzaj]
        if trzymana.czas_ataku >= r.zamach + r.cios + r.powrot:
            trzymana.czas_ataku = None

    def _atakuj(self, g, trzymana, zywi, przeszkody, trafienia, zdarzenia):
        self._posun_atak(trzymana)
        if g.chce_uderzyc:
            g.chce_uderzyc = False
            trzymana.czeka = True
        if trzymana.czas_ataku is None:
            if trzymana.zostalo <= 0:  # pistolet znika dopiero po ostatnim odrzucie
                self._zuzyj(g, trzymana, zdarzenia)
                return
            if not trzymana.czeka:
                return
            trzymana.czeka = False
            trzymana.czas_ataku = 0.0
            trzymana.kierunek = g.zwrot
            trzymana.trafieni.clear()
            g.od_ciosu = 0.0  # żeby animacja ciosu ruszyła razem z atakiem
            zdarzenia.append(Zdarzenie(
                "atak", trzymana.rodzaj, g.cialo.centerx, wysokosc_ataku(g),
                g.numer, kierunek=g.zwrot))
            if trzymana.rodzaj in STRZELAJACE:
                trzymana.zostalo -= 1
                self._strzel(g, trzymana.rodzaj, zywi, trafienia, zdarzenia)
        if trzymana.rodzaj not in STRZELAJACE and trzymana.faza()[0] == "cios":
            self._traf_z_bliska(g, trzymana, zywi, przeszkody, trafienia, zdarzenia)

    def _traf_z_bliska(self, g, trzymana, zywi, przeszkody, trafienia, zdarzenia):
        obszar = obszar_ataku(g, trzymana.kierunek, RODZAJE[trzymana.rodzaj].zasieg)
        for cel in zywi:
            if cel is g or cel.numer in trzymana.trafieni:
                continue
            for d in PRZESUNIECIA:
                cialo = cel.cialo.move(d)
                # Tak jak przy pięściach: przez przeszkodę nie da się uderzyć.
                if obszar.colliderect(cialo) and not any(
                        przecina(p, g.cialo.center, cialo.center) for p in przeszkody):
                    trzymana.trafieni.add(cel.numer)
                    trzymana.zostalo -= 1
                    trafienia.append((cel, trzymana.kierunek, OBRAZENIA_BRONI[trzymana.rodzaj], None))
                    zdarzenia.append(Zdarzenie(
                        "trafienie", trzymana.rodzaj, cel.cialo.centerx, wysokosc_ataku(g),
                        g.numer, cel.numer, trzymana.kierunek))
                    break
        if trzymana.zostalo <= 0:
            self._zuzyj(g, trzymana, zdarzenia)

    def _zuzyj(self, g, trzymana, zdarzenia):
        del self.trzymane[g.numer]
        zdarzenia.append(Zdarzenie(
            "zuzycie", trzymana.rodzaj, g.cialo.centerx, wysokosc_ataku(g), g.numer))

    # --- Pociski ---

    def _strzel(self, g, rodzaj_broni, zywi, trafienia, zdarzenia):
        pocisk = Pocisk(
            g.cialo.centerx, wysokosc_ataku(g) % WYSOKOSC, g.zwrot, g.numer,
            ZASIEG_RAKIETY if rodzaj_broni == BAZOOKA else ZASIEG_POCISKU, rodzaj_broni)
        self.pociski.append(pocisk)
        # Leci od środka ciała, więc nie przeskoczy ściany ani gracza tuż przed lufą.
        self._przesun_pocisk(pocisk, WYLOT_LUFY, zywi, trafienia, zdarzenia)

    def _przesun_pocisk(self, pocisk, droga, zywi, trafienia, zdarzenia):
        """Sprawdza całą drogę w kroku i zatrzymuje pocisk na tym, co jest najbliżej."""
        droga = min(droga, pocisk.zostalo)
        rozmiar = ROZMIAR_RAKIETY if pocisk.rodzaj == BAZOOKA else ROZMIAR_POCISKU
        gora, dol = pocisk.y - rozmiar / 2, pocisk.y + rozmiar / 2

        def odleglosc(lewa, prawa):
            """Ile pocisk przeleci, zanim dotknie czegoś od lewa do prawa; None: nie dotknie."""
            blizej, dalej = sorted(
                ((lewa - pocisk.x) * pocisk.zwrot, (prawa - pocisk.x) * pocisk.zwrot))
            return max(0, blizej) if dalej > 0 and blizej <= droga else None

        najblizej, trafiony = None, None
        # Najpierw szybkie sprawdzenie ramek, dokładny kształt tylko dla bliskich platform.
        tor = pygame.Rect(
            int(min(pocisk.x, pocisk.x + pocisk.zwrot * droga)) - 2, int(gora) - 2,
            int(droga) + 5, rozmiar + 5)
        for nr in tor.collidelistall(self._ramki):
            p = self._przeszkody[nr]
            zakres = zakres_x(p, gora, dol)
            ile = zakres and odleglosc(*zakres)
            if ile is not None and (najblizej is None or ile < najblizej):
                najblizej = ile
        for cel in zywi:
            if cel.numer == pocisk.wlasciciel:
                continue
            for d in PRZESUNIECIA:
                cialo = cel.cialo.move(d)
                if cialo.top >= dol or cialo.bottom <= gora:
                    continue
                ile = odleglosc(cialo.left, cialo.right)
                if ile is not None and (najblizej is None or ile < najblizej):
                    najblizej, trafiony = ile, cel

        przelecial = droga if najblizej is None else najblizej
        pocisk.x = (pocisk.x + pocisk.zwrot * przelecial) % SZEROKOSC
        pocisk.zostalo -= przelecial
        if najblizej is None and pocisk.zostalo > 0:
            return
        self.pociski = [p for p in self.pociski if p is not pocisk]
        if pocisk.rodzaj == BAZOOKA:
            self._wybuchnij(pocisk, zywi, trafienia, zdarzenia)
            return
        if trafiony:
            trafienia.append((trafiony, pocisk.zwrot, OBRAZENIA_BRONI[pocisk.rodzaj], None))
        if najblizej is not None:
            zdarzenia.append(Zdarzenie(
                "trafienie" if trafiony else "odprysk", PISTOLET, pocisk.x, pocisk.y,
                pocisk.wlasciciel, trafiony.numer if trafiony else None, pocisk.zwrot))

    def _wybuchnij(self, pocisk, zywi, trafienia, zdarzenia):
        """Rani wszystkich w promieniu, także strzelca; każdego tylko raz."""
        # Odrobinę przed miejscem zderzenia, żeby środek nie siedział w ścianie.
        x, y = (pocisk.x - pocisk.zwrot * 2) % SZEROKOSC, pocisk.y
        zdarzenia.append(Zdarzenie(
            "wybuch", BAZOOKA, x, y, pocisk.wlasciciel, kierunek=pocisk.zwrot,
            promien=PROMIEN_WYBUCHU))
        for cel in zywi:
            najblizsze = None  # (odległość, przesunięte ciało)
            for d in PRZESUNIECIA:
                cialo = cel.cialo.move(d)
                odleglosc = math.hypot(
                    x - max(cialo.left, min(x, cialo.right)),
                    y - max(cialo.top, min(y, cialo.bottom)))
                if (odleglosc <= PROMIEN_WYBUCHU
                        and (najblizsze is None or odleglosc < najblizsze[0])
                        and not self._osloniety((x, y), cialo)):
                    najblizsze = odleglosc, cialo
            if najblizsze is None:
                continue
            odleglosc, cialo = najblizsze
            ciosy = next(ile for granica, ile in OBRAZENIA_WYBUCHU if odleglosc <= granica)
            roznica = cialo.centerx - x
            kierunek = (1 if roznica > 0 else -1) if abs(roznica) > 1 else pocisk.zwrot
            trafienia.append((cel, kierunek, ciosy, y))
            zdarzenia.append(Zdarzenie(
                "trafienie", BAZOOKA, cel.cialo.centerx, cel.cialo.centery,
                pocisk.wlasciciel, cel.numer, kierunek))

    def _osloniety(self, srodek, cialo):
        """Platforma osłania, gdy zasłania i głowę, i tułów, i nogi."""
        return all(
            any(przecina(p, srodek, (cialo.centerx, wysokosc)) for p in self._przeszkody)
            for wysokosc in (cialo.top + 5, cialo.centery, cialo.bottom - 5))
