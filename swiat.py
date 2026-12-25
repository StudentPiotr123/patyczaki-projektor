"""Zasady gry bez rysowania: mapa, ruch patyczaków i edytor platform."""

import json

import pygame

SZEROKOSC, WYSOKOSC = 1280, 720
EKRAN = pygame.Rect(0, 0, SZEROKOSC, WYSOKOSC)
KROK = 1 / 120  # stały krok fizyki w sekundach

GRAWITACJA = 1900
PREDKOSC = 330
PREDKOSC_SKOKU = 720  # daje skok na ok. 135 pikseli
MAKS_SPADANIE = 1000
ZAPAS_SKOKU = 0.1  # skok wciśnięty chwilę za wcześnie lub za późno też działa

WYBICIE_OD_SCIANY = 520  # poziome odepchnięcie przy skoku od boku przeszkody
ZASIEG_SCIANY = 3  # jak blisko boku trzeba być, żeby się od niego wybić

MAKS_ZYCIE = 100
OBRAZENIA = 10
ZASIEG_CIOSU = 30  # jak daleko przed patyczaka sięga pięść
CZAS_CIOSU = 0.15  # jak długo widać wyciągniętą rękę
PRZERWA_CIOSU = 0.4  # odstęp między ciosami
ODRZUT = 420
HAMOWANIE_ODRZUTU = 1800
PODBICIE = 260  # lekki podskok trafionego

WZROST = 64
WZROST_KUCANIA = 32  # tak nisko, że cios stojącego przechodzi nad głową
PREDKOSC_KUCANIA = 130

MIN_ROZMIAR = 20
MARGINES = 10  # jak blisko krawędzi trzeba kliknąć, żeby zmienić rozmiar

DOMYSLNA_MAPA = [
    (140, 620, 1000, 40),
    (200, 500, 220, 30),
    (530, 400, 220, 30),
    (860, 500, 240, 30),
    (240, 290, 180, 30),
    (600, 550, 70, 70),
]


# Plansza jest zawinięta: za każdą krawędzią zaczyna się jej przeciwna strona.
PRZESUNIECIA = [
    (dx, dy)
    for dx in (-SZEROKOSC, 0, SZEROKOSC)
    for dy in (-WYSOKOSC, 0, WYSOKOSC)
]


def zawiniete(platformy):
    """Platformy wraz z kopiami za krawędziami, żeby zderzenia działały na styku."""
    return [p.move(d) for d in PRZESUNIECIA for p in platformy]


def domyslna_mapa():
    return [pygame.Rect(p) for p in DOMYSLNA_MAPA]


def wczytaj_mape(plik):
    """Wczytuje mapę, a gdy pliku nie ma lub jest uszkodzony, daje domyślną."""
    try:
        dane = json.loads(plik.read_text(encoding="utf-8"))
        platformy = [pygame.Rect(p) for p in dane]
    except (OSError, ValueError, TypeError):
        return domyslna_mapa()
    return [
        p for p in platformy
        if p.w >= MIN_ROZMIAR and p.h >= MIN_ROZMIAR and EKRAN.contains(p)
    ]


def zapisz_mape(plik, platformy):
    plik.write_text(json.dumps([list(p) for p in platformy]), encoding="utf-8")


class Patyczak:
    def __init__(self, numer, kolor):
        self.numer = numer
        self.kolor = kolor
        self.cialo = pygame.FRect(0, 0, 28, WZROST)
        self.vx = self.vy = 0.0
        self.na_ziemi = False
        self.zwrot = 1
        self.droga = 0.0  # przebyta droga, służy do animacji nóg
        self.czas_od_ziemi = 1.0
        self.czas_od_skoku = 1.0
        self.zycie = MAKS_ZYCIE
        self.odrzut = 0.0
        self.chce_uderzyc = False
        self.od_ciosu = 1.0  # czas od ostatniego ciosu
        self.kuca = False

    def wstaw(self, platformy):
        """Stawia patyczaka na platformie, nad którą jest wolne miejsce."""
        self.vx = self.vy = 0.0
        self.odrzut = 0.0
        self.chce_uderzyc = False
        self.od_ciosu = 1.0
        self.kuca = False
        self.cialo.h = WZROST
        self.na_ziemi = False
        self.czas_od_ziemi = self.czas_od_skoku = 1.0
        wolne = []
        przeszkody = zawiniete(platformy)
        for p in platformy:
            miejsce = self.cialo.copy()
            miejsce.midbottom = p.midtop
            miejsce.clamp_ip((0, -WYSOKOSC, SZEROKOSC, 2 * WYSOKOSC))
            if miejsce.collidelist(przeszkody) == -1:
                wolne.append(miejsce)
        if wolne:
            self.cialo = wolne[(self.numer + 1) % len(wolne)].copy()
        else:
            self.cialo.midbottom = (SZEROKOSC * (self.numer + 1) / 3, 0)

    def skocz(self):
        self.czas_od_skoku = 0.0

    def sciana(self, przeszkody):
        """Po której stronie jest bok przeszkody: -1 z lewej, 1 z prawej, 0 brak."""
        for strona in (-1, 1):
            if self.cialo.move(strona * ZASIEG_SCIANY, 0).collidelist(przeszkody) != -1:
                return strona
        return 0

    def uderz(self):
        if self.od_ciosu >= PRZERWA_CIOSU:
            self.od_ciosu = 0.0
            self.chce_uderzyc = True

    def bije(self):
        return self.od_ciosu < CZAS_CIOSU

    def piesc(self):
        """Obszar, który trafia cios."""
        # Cios z kucków idzie nisko, więc trafia także kucającego.
        obszar = pygame.FRect(0, 0, ZASIEG_CIOSU, 20)
        obszar.midleft = (self.cialo.right, self.cialo.top + (16 if self.kuca else 22))
        if self.zwrot < 0:
            obszar.right = self.cialo.left
        # Obejmuje też własne ciało, żeby trafiać przeciwnika stojącego tuż obok.
        return obszar.union((self.cialo.centerx, obszar.y, 1, obszar.h))

    def ustaw_kucanie(self, chce, przeszkody):
        """Kuca albo wstaje; pod niskim sufitem zostaje w kuckach."""
        if chce == self.kuca:
            return
        nowe = self.cialo.copy()
        nowe.h = WZROST_KUCANIA if chce else WZROST
        nowe.bottom = self.cialo.bottom
        if chce or nowe.collidelist(przeszkody) == -1:
            self.cialo = nowe
            self.kuca = chce

    def oberwij(self, kierunek):
        self.zycie = max(0, self.zycie - OBRAZENIA)
        self.odrzut = kierunek * ODRZUT
        self.vy = -PODBICIE
        self.na_ziemi = False

    def krok(self, ruch, platformy, kucanie=False):
        """Jeden krok fizyki; ruch to liczba od -1 (lewo) do 1 (prawo)."""
        self.czas_od_ziemi += KROK
        self.czas_od_skoku += KROK
        self.od_ciosu += KROK
        przeszkody = zawiniete(platformy)
        skacze = self.czas_od_skoku < ZAPAS_SKOKU
        # Kucać można tylko na ziemi; skok najpierw prostuje patyczaka.
        self.ustaw_kucanie(kucanie and self.na_ziemi and not skacze, przeszkody)
        if skacze and not self.kuca:
            if self.czas_od_ziemi < ZAPAS_SKOKU:
                self.vy = -PREDKOSC_SKOKU
                self.czas_od_ziemi = self.czas_od_skoku = 1.0
            elif strona := self.sciana(przeszkody):
                self.vy = -PREDKOSC_SKOKU
                self.odrzut = -strona * WYBICIE_OD_SCIANY
                self.zwrot = -strona
                self.czas_od_skoku = 1.0

        self.vx = ruch * (PREDKOSC_KUCANIA if self.kuca else PREDKOSC) + self.odrzut
        hamowanie = HAMOWANIE_ODRZUTU * KROK
        self.odrzut -= max(-hamowanie, min(self.odrzut, hamowanie))
        if ruch:
            self.zwrot = 1 if ruch > 0 else -1
        poprzedni_x = self.cialo.x
        self.cialo.x += self.vx * KROK
        for p in przeszkody:
            if self.cialo.colliderect(p):
                if self.vx > 0:
                    self.cialo.right = p.left
                elif self.vx < 0:
                    self.cialo.left = p.right
        self.droga += abs(self.cialo.x - poprzedni_x)

        self.vy = min(self.vy + GRAWITACJA * KROK, MAKS_SPADANIE)
        self.cialo.y += self.vy * KROK
        self.na_ziemi = False
        for p in przeszkody:
            if self.cialo.colliderect(p):
                if self.vy > 0:
                    self.cialo.bottom = p.top
                    self.na_ziemi = True
                    self.czas_od_ziemi = 0.0
                else:
                    self.cialo.top = p.bottom
                self.vy = 0.0

        # Gdy środek patyczaka minie krawędź, pojawia się po przeciwnej stronie.
        self.cialo.center = (
            self.cialo.centerx % SZEROKOSC,
            self.cialo.centery % WYSOKOSC,
        )


def rozstrzygnij_ciosy(gracze, platformy):
    """Sprawdza wszystkie ciosy naraz, więc gracze mogą trafić się jednocześnie."""
    trafienia = []
    przeszkody = zawiniete(platformy)
    for napastnik in gracze:
        if not napastnik.chce_uderzyc:
            continue
        napastnik.chce_uderzyc = False
        for cel in gracze:
            if cel is napastnik:
                continue
            piesc = napastnik.piesc()
            # Cios sięga też przez krawędź planszy.
            for d in PRZESUNIECIA:
                cialo = cel.cialo.move(d)
                if not piesc.colliderect(cialo):
                    continue
                # Przez przeszkodę nie da się uderzyć.
                linia = (napastnik.cialo.center, cialo.center)
                if not any(p.clipline(linia) for p in przeszkody):
                    trafienia.append((cel, napastnik.zwrot))
                    break
    for cel, kierunek in trafienia:
        cel.oberwij(kierunek)


class Edytor:
    """Przesuwanie, rozciąganie, dodawanie i usuwanie platform myszką."""

    def __init__(self, platformy):
        self.platformy = platformy
        self.wybrana = None
        self.krawedzie = ""  # np. "lg" = lewa i górna; puste = przesuwanie
        self.start = None
        self.nowa = False
        self.oryginal = None

    def _znajdz(self, poz):
        x, y = poz
        for p in reversed(self.platformy):
            if not p.inflate(2 * MARGINES, 2 * MARGINES).collidepoint(poz):
                continue
            mx, my = min(MARGINES, p.w // 4), min(MARGINES, p.h // 4)
            krawedzie = ""
            if x < p.left + mx:
                krawedzie += "l"
            elif x >= p.right - mx:
                krawedzie += "p"
            if y < p.top + my:
                krawedzie += "g"
            elif y >= p.bottom - my:
                krawedzie += "d"
            return p, krawedzie
        return None, ""

    def chwyc(self, poz):
        self.start = poz
        self.wybrana, self.krawedzie = self._znajdz(poz)
        self.nowa = self.wybrana is None
        if self.nowa:
            self.wybrana = pygame.Rect(poz, (0, 0))
            self.platformy.append(self.wybrana)
        self.oryginal = self.wybrana.copy()

    def przeciagnij(self, poz):
        if self.wybrana is None:
            return
        p, o = self.wybrana, self.oryginal
        x = max(0, min(poz[0], SZEROKOSC))
        y = max(0, min(poz[1], WYSOKOSC))
        dx, dy = x - self.start[0], y - self.start[1]
        if self.nowa:
            p.update(min(x, self.start[0]), min(y, self.start[1]), abs(dx), abs(dy))
        elif not self.krawedzie:
            p.topleft = (o.x + dx, o.y + dy)
            p.clamp_ip(EKRAN)
        else:
            lewa, prawa, gora, dol = o.left, o.right, o.top, o.bottom
            if "l" in self.krawedzie:
                lewa = max(0, min(lewa + dx, prawa - MIN_ROZMIAR))
            if "p" in self.krawedzie:
                prawa = min(SZEROKOSC, max(prawa + dx, lewa + MIN_ROZMIAR))
            if "g" in self.krawedzie:
                gora = max(0, min(gora + dy, dol - MIN_ROZMIAR))
            if "d" in self.krawedzie:
                dol = min(WYSOKOSC, max(dol + dy, gora + MIN_ROZMIAR))
            p.update(lewa, gora, prawa - lewa, dol - gora)

    def pusc(self):
        p = self.wybrana
        if p is not None and (p.w < MIN_ROZMIAR or p.h < MIN_ROZMIAR):
            self._usun_platforme(p)
        self.wybrana = None

    def usun(self, poz):
        self.pusc()
        p, _ = self._znajdz(poz)
        if p is not None:
            self._usun_platforme(p)

    def _usun_platforme(self, platforma):
        # Porównanie "is", bo dwie platformy mogą mieć identyczne wymiary.
        self.platformy[:] = [p for p in self.platformy if p is not platforma]
