"""Zasady gry bez rysowania: mapa, ruch patyczaków i edytor platform."""

import json
import math
import os
from functools import lru_cache

import pygame

from ksztalty import (
    KSZTALTY, PROSTOKAT, kat, koliduje, obroc, obwiednia, przecina, rodzaj, utworz,
    wolne, zakres_x, zakres_y, zwykly,
)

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

MAKS_ZYCIE = 12  # punkty życia
OBRAZENIA = 1  # tyle punktów zabiera cios pięścią
ZASIEG_CIOSU = 30  # jak daleko przed patyczaka sięga pięść
CZAS_CIOSU = 0.15  # jak długo widać wyciągniętą rękę
PRZERWA_CIOSU = 0.4  # odstęp między ciosami
ODRZUT = 420
HAMOWANIE_ODRZUTU = 1800
PODBICIE = 260  # lekki podskok trafionego

WZROST = 64
WZROST_KUCANIA = 32  # tak nisko, że cios stojącego przechodzi nad głową
PREDKOSC_KUCANIA = 130

PROG = 6  # tyle pikseli patyczak wchodzi po skosie w jednym kroku (ok. 60 stopni)
KROK_OBROTU = 15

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


MARGINES_KOPII = 200  # tak daleko za ekranem kopie platform mogą jeszcze kogoś dotknąć


def przeszkody_w_grze(platformy):
    """Jak zawiniete(), ale bez dalekich kopii i zapamiętane, bo woła to każdy krok."""
    return _przeszkody_w_grze(tuple((*p, rodzaj(p), kat(p)) for p in platformy))


@lru_cache(maxsize=8)
def _przeszkody_w_grze(opis):
    okolica = EKRAN.inflate(2 * MARGINES_KOPII, 2 * MARGINES_KOPII)
    platformy = [utworz(p[:4], *p[4:]) for p in opis]
    return tuple(p for p in zawiniete(platformy) if okolica.colliderect(obwiednia(p)))


def domyslna_mapa():
    return [pygame.Rect(p) for p in DOMYSLNA_MAPA]


def wczytaj_mape(plik):
    """Wczytuje mapę, a gdy pliku nie ma lub jest uszkodzony, daje domyślną."""
    try:
        dane = json.loads(plik.read_text(encoding="utf-8-sig"))
        platformy = [_z_zapisu(p) for p in dane]
    except (OSError, ValueError, TypeError, RecursionError):
        return domyslna_mapa()
    return [p for p in platformy if _poprawna(p)]


def _z_zapisu(dane):
    """[x, y, w, h] to prostokąt; inne kształty mają jeszcze nazwę i kąt."""
    if not isinstance(dane, list) or len(dane) != 6:
        return pygame.Rect(dane)
    *rect, ksztalt, obrot = dane
    if ksztalt not in KSZTALTY:
        raise ValueError(f"nieznany kształt: {ksztalt}")
    if not math.isfinite(obrot):
        raise ValueError("niepoprawny kąt")
    return utworz(pygame.Rect(rect), ksztalt, obrot)


def _poprawna(p):
    if not (MIN_ROZMIAR <= p.w <= SZEROKOSC and MIN_ROZMIAR <= p.h <= WYSOKOSC):
        return False
    # Po obrocie ramka może wystawać za ekran, wystarczy, że środek jest na nim.
    return EKRAN.collidepoint(p.center) if kat(p) else EKRAN.contains(p)


def zapisz_mape(plik, platformy):
    dane = [
        list(p) if zwykly(p) else [*p, rodzaj(p), kat(p)]
        for p in platformy
    ]
    # Najpierw obok, żeby przerwany zapis nie zniszczył poprzedniej mapy.
    tymczasowy = plik.with_name(plik.name + ".nowy")
    try:
        tymczasowy.write_text(json.dumps(dane), encoding="utf-8")
        os.replace(tymczasowy, plik)
    except OSError:
        tymczasowy.unlink(missing_ok=True)
        raise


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
        miejsca = []
        przeszkody = zawiniete(platformy)
        for p in platformy:
            miejsce = self.cialo.copy()
            miejsce.midbottom = p.midtop
            miejsce.clamp_ip((0, -WYSOKOSC, SZEROKOSC, 2 * WYSOKOSC))
            if not zwykly(p):
                zakres = zakres_y(p, miejsce.left, miejsce.right)
                if zakres is None:
                    continue
                miejsce.bottom = zakres[0]
            if wolne(miejsce, przeszkody):
                miejsca.append(miejsce)
        if miejsca:
            self.cialo = miejsca[(self.numer + 1) % len(miejsca)].copy()
        else:
            self.cialo.midbottom = (SZEROKOSC * (self.numer + 1) / 3, 0)

    def skocz(self):
        self.czas_od_skoku = 0.0

    def sciana(self, przeszkody):
        """Po której stronie jest bok przeszkody: -1 z lewej, 1 z prawej, 0 brak."""
        for strona in (-1, 1):
            obok = self.cialo.move(strona * ZASIEG_SCIANY, 0)
            for p in przeszkody:
                if not koliduje(obok, p):
                    continue
                # Łagodny skos, po którym da się wejść, nie jest ścianą.
                if zwykly(p) or obok.bottom - zakres_y(p, obok.left, obok.right)[0] > PROG:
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
        if chce or wolne(nowe, przeszkody):
            self.cialo = nowe
            self.kuca = chce

    def oberwij(self, kierunek):
        self.zycie = max(0, self.zycie - OBRAZENIA)
        self.odrzut = kierunek * ODRZUT
        self.vy = -PODBICIE
        self.na_ziemi = False

    def _wejdz_na_skos(self, p, przeszkody):
        """Przy chodzeniu pod górę podnosi patyczaka zamiast go zatrzymać."""
        gora = zakres_y(p, self.cialo.left, self.cialo.right)[0]
        if self.vy < 0 or self.cialo.bottom - gora > PROG:
            return False
        wyzej = self.cialo.copy()
        wyzej.bottom = gora
        if not wolne(wyzej, przeszkody):
            return False
        self.cialo = wyzej
        return True

    def _trzymaj_sie_skosu(self, przed_krokiem, przeszkody):
        """Schodząc ze skosu, także na płaską podłogę, patyczak się nie odrywa."""
        pod_stopami = przed_krokiem.move(0, 1)
        if not any(not zwykly(p) and koliduje(pod_stopami, p) for p in przeszkody):
            return
        nizej = self.cialo.move(0, PROG)
        powierzchnie = [
            p.top if zwykly(p) else zakres_y(p, nizej.left, nizej.right)[0]
            for p in przeszkody
            if koliduje(nizej, p)
        ]
        if not powierzchnie or min(powierzchnie) < self.cialo.bottom - 0.01:
            return
        cel = self.cialo.copy()
        cel.bottom = min(powierzchnie)
        if wolne(cel, przeszkody):
            self.cialo = cel
            self.vy = 0.0
            self.na_ziemi = True
            self.czas_od_ziemi = 0.0

    def krok(self, ruch, platformy, kucanie=False):
        """Jeden krok fizyki; ruch to liczba od -1 (lewo) do 1 (prawo)."""
        self.czas_od_ziemi += KROK
        self.czas_od_skoku += KROK
        self.od_ciosu += KROK
        przeszkody = przeszkody_w_grze(platformy)
        przed_krokiem = self.cialo.copy()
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
            if not koliduje(self.cialo, p):
                continue
            if zwykly(p):
                lewa, prawa = p.left, p.right
            elif self._wejdz_na_skos(p, przeszkody):
                continue
            else:
                lewa, prawa = zakres_x(p, self.cialo.top, self.cialo.bottom)
            if self.vx > 0:
                self.cialo.right = lewa
            elif self.vx < 0:
                self.cialo.left = prawa
        self.droga += abs(self.cialo.x - poprzedni_x)

        self.vy = min(self.vy + GRAWITACJA * KROK, MAKS_SPADANIE)
        self.cialo.y += self.vy * KROK
        stal = self.na_ziemi
        self.na_ziemi = False
        spada = self.vy > 0
        for p in przeszkody:
            if koliduje(self.cialo, p):
                if zwykly(p):
                    gora, dol = p.top, p.bottom
                    laduje = spada
                else:
                    gora, dol = zakres_y(p, self.cialo.left, self.cialo.right)
                    # Uderzenie głową w spód figury nie może przenieść na jej wierzch.
                    laduje = spada and self.cialo.bottom - gora <= dol - self.cialo.top
                if laduje:
                    self.cialo.bottom = gora
                    self.na_ziemi = True
                    self.czas_od_ziemi = 0.0
                else:
                    self.cialo.top = dol
                self.vy = 0.0
        if stal and spada and not self.na_ziemi:
            self._trzymaj_sie_skosu(przed_krokiem, przeszkody)

        # W klinie między figurami patyczak zostaje tam, gdzie był.
        skosy = [p for p in przeszkody if not zwykly(p)]
        if skosy and not wolne(self.cialo, skosy) and wolne(przed_krokiem, przeszkody):
            self.cialo = przed_krokiem
            self.vx = self.vy = 0.0
            self.na_ziemi = stal
            if stal:
                self.czas_od_ziemi = 0.0

        # Gdy środek patyczaka minie krawędź, pojawia się po przeciwnej stronie.
        self.cialo.center = (
            self.cialo.centerx % SZEROKOSC,
            self.cialo.centery % WYSOKOSC,
        )


# Gdzie na platformie można stanąć na starcie przy 3-4 graczach (ułamki szerokości).
MIEJSCA_NA_PLATFORMIE = (0.5, 0.1, 0.9, 0.3, 0.7)


def _odstep_zawiniety(a, b):
    """Odległość dwóch punktów na zawiniętej planszy."""
    dx, dy = abs(a[0] - b[0]) % SZEROKOSC, abs(a[1] - b[1]) % WYSOKOSC
    return math.hypot(min(dx, SZEROKOSC - dx), min(dy, WYSOKOSC - dy))


def rozstaw(gracze, platformy):
    """Ustawia graczy na starcie.

    Dwóch staje na dwóch platformach. Więcej osób, a także dwóch, gdy jest tylko jedno
    takie miejsce, staje jak najdalej od siebie.
    """
    for g in gracze:
        g.wstaw(platformy)
    if len(gracze) <= 2 and not any(
        a.cialo.colliderect(b.cialo) for a, b in zip(gracze, gracze[1:])
    ):
        return
    przeszkody = zawiniete(platformy)
    miejsca = []
    for p in platformy:
        for ulamek in MIEJSCA_NA_PLATFORMIE:
            miejsce = gracze[0].cialo.copy()
            miejsce.midbottom = (p.left + ulamek * p.w, p.top)
            if not zwykly(p):
                zakres = zakres_y(p, miejsce.left, miejsce.right)
                if zakres is None:
                    continue
                miejsce.bottom = zakres[0]
            if EKRAN.contains(miejsce) and wolne(miejsce, przeszkody):
                miejsca.append(miejsce)
    if not miejsca:
        for g in gracze:
            g.cialo.midbottom = (SZEROKOSC * (g.numer + 1) / (len(gracze) + 1), 0)
        return
    # Pierwszy przy lewej krawędzi planszy, każdy następny tam, gdzie najdalej do reszty.
    wybrane = [min(miejsca, key=lambda m: m.centerx)]
    while len(wybrane) < len(gracze):
        wybrane.append(max(miejsca, key=lambda m: min(
            _odstep_zawiniety(m.center, w.center) for w in wybrane
        )))
    for g, miejsce in zip(gracze, wybrane):
        g.cialo = miejsce.copy()


def wynik_rundy(gracze):
    """Zasada końca rundy: (czy koniec, numer zwycięzcy albo None przy remisie).

    Każdy walczy z każdym; wygrywa ostatni żywy, remis, gdy ostatni padną razem.
    """
    zywi = [g for g in gracze if g.zycie > 0]
    if len(zywi) > 1:
        return False, None
    return True, zywi[0].numer if zywi else None


def rozstrzygnij_ciosy(gracze, platformy):
    """Sprawdza wszystkie ciosy naraz, więc gracze mogą trafić się jednocześnie.

    Pokonani nie biją i nie da się ich trafić. Zwraca pary (bijący, trafiony).
    """
    trafienia = []
    przeszkody = przeszkody_w_grze(platformy)
    for napastnik in gracze:
        if not napastnik.chce_uderzyc:
            continue
        napastnik.chce_uderzyc = False
        if napastnik.zycie <= 0:
            continue
        for cel in gracze:
            if cel is napastnik or cel.zycie <= 0:
                continue
            piesc = napastnik.piesc()
            # Cios sięga też przez krawędź planszy.
            for d in PRZESUNIECIA:
                cialo = cel.cialo.move(d)
                if not piesc.colliderect(cialo):
                    continue
                # Przez przeszkodę nie da się uderzyć.
                linia = (napastnik.cialo.center, cialo.center)
                if not any(przecina(p, *linia) for p in przeszkody):
                    trafienia.append((napastnik, cel, napastnik.zwrot))
                    break
    for _, cel, kierunek in trafienia:
        cel.oberwij(kierunek)
    return [(napastnik.numer, cel.numer) for napastnik, cel, _ in trafienia]


class Edytor:
    """Przesuwanie, rozciąganie, obracanie, dodawanie i usuwanie platform."""

    def __init__(self, platformy):
        self.platformy = platformy
        self.wybrana = None
        self.krawedzie = ""  # np. "lg" = lewa i górna; puste = przesuwanie
        self.start = None
        self.nowa = False
        self.oryginal = None
        self.ksztalt = PROSTOKAT  # kształt nowo rysowanych platform

    def _znajdz(self, poz):
        for p in reversed(self.platformy):
            # Pozycja myszy w układzie nieobróconej platformy.
            x, y = obroc(poz[0] - p.centerx, poz[1] - p.centery, -kat(p))
            x, y = (x + p.centerx, y + p.centery) if kat(p) else poz
            if not p.inflate(2 * MARGINES, 2 * MARGINES).collidepoint(x, y):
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
        self.pusc()  # puszczenie myszy mogło nie dotrzeć do gry
        self.start = poz
        self.wybrana, self.krawedzie = self._znajdz(poz)
        self.nowa = self.wybrana is None
        if self.nowa:
            self.wybrana = utworz(pygame.Rect(poz, (0, 0)), self.ksztalt)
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
            if kat(p):
                p.center = (
                    max(0, min(p.centerx, SZEROKOSC - 1)),
                    max(0, min(p.centery, WYSOKOSC - 1)),
                )
            else:
                p.clamp_ip(EKRAN)
        elif kat(p):
            self._rozciagnij_obrocona(dx, dy)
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

    def _rozciagnij_obrocona(self, dx, dy):
        """Rozciąga wzdłuż boków figury; przeciwległy bok zostaje na miejscu."""
        p, o = self.wybrana, self.oryginal
        dx, dy = obroc(dx, dy, -kat(p))
        lewa, prawa, gora, dol = -o.w / 2, o.w / 2, -o.h / 2, o.h / 2
        if "l" in self.krawedzie:
            lewa = max(prawa - SZEROKOSC, min(lewa + dx, prawa - MIN_ROZMIAR))
        if "p" in self.krawedzie:
            prawa = min(lewa + SZEROKOSC, max(prawa + dx, lewa + MIN_ROZMIAR))
        if "g" in self.krawedzie:
            gora = max(dol - WYSOKOSC, min(gora + dy, dol - MIN_ROZMIAR))
        if "d" in self.krawedzie:
            dol = min(gora + WYSOKOSC, max(dol + dy, gora + MIN_ROZMIAR))
        sx, sy = obroc((lewa + prawa) / 2, (gora + dol) / 2, kat(p))
        w, h = round(prawa - lewa), round(dol - gora)
        srodek_x = max(0, min(o.x + o.w / 2 + sx, SZEROKOSC - 1))
        srodek_y = max(0, min(o.y + o.h / 2 + sy, WYSOKOSC - 1))
        p.update(round(srodek_x - w / 2), round(srodek_y - h / 2), w, h)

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

    def obroc_platforme(self, poz, kroki):
        """Obraca platformę pod kursorem o wielokrotność KROK_OBROTU."""
        self.pusc()
        p, _ = self._znajdz(poz)
        if p is not None:
            self._podmien(p, rodzaj(p), kat(p) + kroki * KROK_OBROTU)

    def zmien_ksztalt(self, poz):
        """Zmienia kształt platformy pod kursorem, a w pustym miejscu: nowych."""
        self.pusc()
        p, _ = self._znajdz(poz)
        obecny = self.ksztalt if p is None else rodzaj(p)
        self.ksztalt = KSZTALTY[(KSZTALTY.index(obecny) + 1) % len(KSZTALTY)]
        if p is not None:
            self._podmien(p, self.ksztalt, kat(p))

    def _podmien(self, stara, ksztalt, obrot):
        nowa = utworz(pygame.Rect(stara.x, stara.y, stara.w, stara.h), ksztalt, obrot)
        if not kat(nowa):
            nowa.clamp_ip(EKRAN)
        self.platformy[:] = [nowa if p is stara else p for p in self.platformy]

    def _usun_platforme(self, platforma):
        # Porównanie "is", bo dwie platformy mogą mieć identyczne wymiary.
        self.platformy[:] = [p for p in self.platformy if p is not platforma]
