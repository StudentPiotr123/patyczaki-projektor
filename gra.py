"""Gra z patyczaków na projektorze: okno, sterowanie i rysowanie."""

from pathlib import Path

import pygame

import bronie_grafika
from animacje import Animator, Efekty, Malarz
from bronie import BAZOOKA, Bronie
from dzwieki import Dzwieki
from ksztalty import kat, obroc, wierzcholki, zwykly
from menu import EDYTUJ, GRAJ, MAPA, WYJSCIE, Mapy, Menu, Ustawienia, napis, rysuj_wynik
from sterowanie import klawiatura, opis_braku_w_walce, podpowiedzi
from swiat import (
    KROK, MAKS_ZYCIE, PRZESUNIECIA, SZEROKOSC, WYSOKOSC, Edytor, Patyczak,
    przeszkody_w_grze, rozstaw, rozstrzygnij_ciosy, wczytaj_mape, wynik_rundy, zapisz_mape,
)

PLIK_MAPY = Path(__file__).with_name("mapa.json")
TLO = (0, 0, 0)  # czarny, bo projektor nie świeci wtedy na ścianę
KOLOR_PLATFORM = (235, 235, 235)
KOLOR_EDYTORA = (255, 200, 40)
# lewo, prawo, skok, kucanie, cios
KLAWISZE = [
    (pygame.K_a, pygame.K_d, pygame.K_w, pygame.K_s, pygame.K_c),
    (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN, pygame.K_COMMA),
]
PRZYCISK_SKOKU, PRZYCISK_CIOSU, PRZYCISK_MENU = 0, 2, 7
# Pady PlayStation i Switch zgłaszają krzyżak jako zwykłe przyciski, a Start ma inny numer
# (7 to u nich wciśnięcie lewej gałki).
PRZYCISK_MENU_BEZ_KRZYZAKA = 6
PRZYCISKI_KRZYZAKA = {11: (0, 1), 12: (0, -1), 13: (-1, 0), 14: (1, 0)}
PRZERWA_PO_RUNDZIE = 3  # sekundy
MARTWA_STREFA = 0.25
CZAS_PODPOWIEDZI = 12
STOP_TRAFIENIA = 0.055  # krótkie zatrzymanie w chwili trafienia, żeby cios było czuć
STOP_MOCNEGO = 0.09
STOP_KONCA = 0.15
ZWOLNIENIE = 0.2  # tempo gry po wciśnięciu F2
GLOSNE_LADOWANIE = 150  # prędkość spadania, od której słychać lądowanie

PODPOWIEDZ_EDYTORA = (
    "USTAWIANIE    środek: przesuń    krawędź: zmień rozmiar    "
    "puste: nowa    prawy: usuń    kółko: obrót    K: kształt    M: dźwięk    Tab: graj    Esc/Start: menu"
)


def krzyzak_z_przyciskow(pad):
    return not pad.get_numhats() and pad.get_numbuttons() > max(PRZYCISKI_KRZYZAKA)


def krzyzak(pad):
    """(x, y) krzyżaka: x w prawo, y w górę."""
    if pad.get_numhats():
        return pad.get_hat(0)
    if not krzyzak_z_przyciskow(pad):
        return 0, 0
    wcisniete = [k for nr, k in PRZYCISKI_KRZYZAKA.items() if pad.get_button(nr)]
    return sum(x for x, _ in wcisniete), sum(y for _, y in wcisniete)


def ruch_pada(pad):
    """Kierunek z krzyżaka lub lewej gałki pada, od -1 do 1."""
    if x := krzyzak(pad)[0]:
        return x
    os_x = pad.get_axis(0) if pad.get_numaxes() else 0
    return max(-1, min(os_x, 1)) if abs(os_x) > MARTWA_STREFA else 0


def pad_kuca(pad):
    """Krzyżak lub lewa gałka w dół."""
    if krzyzak(pad)[1] < 0:
        return True
    return pad.get_numaxes() > 1 and pad.get_axis(1) > 0.5



def dzwiek_ruchu(gracz, przed):
    """Nazwa dźwięku po kroku fizyki albo None; przed to (vy, odrzut, na_ziemi) sprzed kroku."""
    vy, odrzut, na_ziemi = przed
    # W czasie kroku tylko skok może rozpędzić patyczaka w górę...
    if gracz.vy < 0 and gracz.vy < vy:
        # ...a tylko wybicie od ściany może wzmocnić lub odwrócić odrzut.
        od_sciany = abs(gracz.odrzut) > abs(odrzut) or gracz.odrzut * odrzut < 0
        return "odbicie" if od_sciany else "skok"
    if gracz.na_ziemi and not na_ziemi and vy > GLOSNE_LADOWANIE:
        return "ladowanie"
    return None


def rysuj_platforme(ekran, p, grubosc=3):
    if zwykly(p):
        pygame.draw.rect(ekran, KOLOR_PLATFORM, p, grubosc, 4)
        return
    # Figura może wystawać za krawędź i wracać z drugiej strony.
    for d in PRZESUNIECIA:
        pygame.draw.polygon(ekran, KOLOR_PLATFORM, wierzcholki(p.move(d)), grubosc)


class Gra:
    """Trzy tryby: menu, ustawianie platform (edycja) i walka."""

    def __init__(self, plik_mapy=PLIK_MAPY, od_razu=False):
        """od_razu: pomija menu i zaczyna mecz. Ustawienia i mapy leżą obok pliku mapy."""
        pygame.init()
        tryb = (SZEROKOSC, WYSOKOSC), pygame.SCALED | pygame.RESIZABLE
        try:
            self.ekran = pygame.display.set_mode(*tryb, vsync=1)
        except pygame.error:
            self.ekran = pygame.display.set_mode(*tryb)
        pygame.display.set_caption("Patyczaki")
        self.czcionka = pygame.font.Font(None, 24)
        self.plik_mapy = plik_mapy
        self.platformy = wczytaj_mape(plik_mapy)
        self.edytor = Edytor(self.platformy)
        self.edycja = False
        self.kursor = (0, 0)  # ostatnia pozycja myszy w edytorze
        self.dziala = True
        self.czas = 0.0
        # Numer miejsca to numer gracza (zasady w sterowanie.py).
        # None: pad odłączony w trakcie meczu, jego miejsce czeka na ponowne podłączenie.
        self.pady = []
        self.klawiatury = {}  # numer gracza -> zestaw klawiszy, w trwającym meczu
        self.koniec_podpowiedzi = 0.0
        self.blad_zapisu = False
        self.dzwieki = Dzwieki()
        self.menu = Menu(
            self.dzwieki, None,
            Ustawienia(plik_mapy.with_name("ustawienia.json")),
            Mapy(plik_mapy, plik_mapy.with_name("mapy")),
            lambda ekran, p: rysuj_platforme(ekran, p, 7),  # grubo, bo to miniatura
        )
        self.menu.liczba_padow = 0
        self.w_menu = True
        self.mecz_trwa = False
        self.efekty = Efekty()
        self.malarz = Malarz()
        self.stworz_graczy()
        self.bronie = Bronie()
        bronie_grafika.przygotuj()
        self.zwolnione = False
        if od_razu:
            self.zacznij_mecz()
        else:
            self.otworz_menu()

    def stworz_graczy(self):
        self.gracze = [Patyczak(i, k) for i, k in enumerate(self.menu.kolory())]
        self.animatory = [Animator(self.efekty) for _ in self.gracze]

    def pad_gracza(self, numer):
        return self.pady[numer] if numer < len(self.pady) else None

    def z_padem(self):
        return {g.numer for g in self.gracze if self.pad_gracza(g.numer)}

    def przydziel_klawiature(self, od_nowa=False):
        """Rozdaje klawisze graczom bez pada i na nowo pokazuje podpowiedzi."""
        dotad = None if od_nowa else self.klawiatury
        nowe = klawiatura(len(self.gracze), self.z_padem(), dotad)
        if od_nowa or nowe != self.klawiatury:
            self.koniec_podpowiedzi = self.czas + CZAS_PODPOWIEDZI
        self.klawiatury = nowe

    def pad_zdarzenia(self, z):
        for pad in self.pady:
            if pad and pad.get_instance_id() == z.instance_id:
                return pad
        return None

    def podlacz_pad(self, z):
        try:
            pad = pygame.joystick.Joystick(z.device_index)
        except pygame.error:
            return  # zdążył się odłączyć
        if any(p and p.get_instance_id() == pad.get_instance_id() for p in self.pady):
            return
        if None in self.pady:
            self.pady[self.pady.index(None)] = pad
        else:
            self.pady.append(pad)
        self.zmiana_padow()

    def zmiana_padow(self):
        self.menu.liczba_padow = len(self.pady) - self.pady.count(None)
        self.menu.podswietlenia.clear()
        if self.mecz_trwa:
            self.przydziel_klawiature()

    def odlacz_pad(self, z):
        # W meczu pozostali zachowują swoje postacie.
        self.pady = [
            None if p and p.get_instance_id() == z.instance_id else p for p in self.pady
        ]
        if not self.mecz_trwa:
            self.zsun_pady()
        self.zmiana_padow()

    def zsun_pady(self):
        self.pady = [p for p in self.pady if p]

    def bez_sterowania(self):
        """Numery (od 1) graczy, którymi w tej chwili nie ma czym sterować."""
        return [
            g.numer + 1 for g in self.gracze
            if not self.pad_gracza(g.numer) and g.numer not in self.klawiatury
        ]

    def otworz_menu(self, ekran="start", wybrany=0):
        """Wraca do menu; rozpoczęty mecz przepada."""
        self.w_menu = True
        self.edycja = self.mecz_trwa = False
        self.zsun_pady()
        self.menu.pokaz(ekran, wybrany)
        self.dzwieki.start_muzyki()

    def zacznij_mecz(self):
        if self.menu.brakuje_padow():
            # Nie zaczynamy meczu z graczem, którym nikt nie steruje.
            self.otworz_menu()
            self.menu.powiedz_o_braku()
            return
        if len(self.gracze) != self.menu.liczba_graczy:
            self.stworz_graczy()
        self.menu.nowy_mecz()
        self.w_menu = self.edycja = False
        self.mecz_trwa = True
        self.czas = 0.0
        self.przydziel_klawiature(od_nowa=True)
        for gracz, kolor in zip(self.gracze, self.menu.kolory()):
            gracz.kolor = kolor
        self.nowa_runda()

    def po_rundzie(self):
        """Następna runda albo, gdy ktoś wygrał mecz, ekran końca."""
        if self.menu.mecz.zwyciezca is None:
            if self.bez_sterowania():
                # Runda poczeka, aż kontroler wróci; wynik meczu zostaje.
                self.koniec = self.koniec or "Przerwa"
                self.do_nowej_rundy = 0.0
                return
            self.nowa_runda()
        else:
            self.otworz_menu("koniec")

    def wykonaj(self, akcja):
        """Robi to, co wybrano w menu."""
        if akcja == GRAJ:
            self.zacznij_mecz()
        elif akcja == EDYTUJ:
            self.w_menu = False
            self.edycja = True
            self.dzwieki.zatrzymaj()
        elif akcja == MAPA:
            self.platformy[:] = self.menu.platformy
        elif akcja == WYJSCIE:
            self.dziala = False

    def nowa_runda(self):
        self.koniec = None  # napis po rundzie; None = walka trwa
        self.do_nowej_rundy = 0.0
        self.stop = 0.0  # ile jeszcze trwa zatrzymanie na trafieniu
        self.paski = [float(MAKS_ZYCIE)] * len(self.gracze)
        for gracz in self.gracze:
            gracz.zycie = MAKS_ZYCIE
        rozstaw(self.gracze, self.platformy)
        for gracz in self.gracze:
            gracz.zwrot = 1 if gracz.cialo.centerx < SZEROKOSC / 2 else -1
        self.bronie.nowa_runda(self.gracze, self.platformy)
        for anim, gracz in zip(self.animatory, self.gracze):
            anim.resetuj(gracz)
        self.dzwieki.graj("runda")
        self.dzwieki.start_muzyki()

    def zakoncz_edycje(self):
        self.edycja = False
        self.zapisz()

    def zapisz(self):
        self.edytor.pusc()
        try:
            zapisz_mape(self.plik_mapy, self.platformy)
            self.blad_zapisu = False
        except OSError:
            self.blad_zapisu = True  # gramy dalej, a napis mówi, co się stało

    def przelacz_edycje(self):
        if not self.edycja:
            self.edycja = True
            self.dzwieki.zatrzymaj()
            return
        self.zakoncz_edycje()
        if self.mecz_trwa:
            self.po_rundzie()
        else:
            self.zacznij_mecz()

    def wroc_do_menu(self):
        if self.edycja:
            self.zakoncz_edycje()
            self.otworz_menu(wybrany=2)  # wskazuje Ustaw platformy
        else:
            self.otworz_menu()

    def obsluz(self, z):
        if z.type == pygame.JOYDEVICEADDED:
            self.podlacz_pad(z)
        elif z.type == pygame.JOYDEVICEREMOVED:
            self.odlacz_pad(z)
        elif z.type == pygame.KEYDOWN and z.key == pygame.K_F11:
            pygame.display.toggle_fullscreen()
        elif self.w_menu:
            self.wykonaj(self.menu.obsluz(self.zdarzenie_dla_menu(z)))
        elif z.type == pygame.QUIT:
            self.dziala = False
        elif z.type == pygame.KEYDOWN:
            if z.key == pygame.K_ESCAPE:
                self.wroc_do_menu()
            elif z.key == pygame.K_TAB:
                self.przelacz_edycje()
            elif z.key == pygame.K_k and self.edycja:
                self.edytor.zmien_ksztalt(self.kursor)
            elif z.key == pygame.K_m:
                self.menu.przelacz_wyciszenie()
            elif z.key == pygame.K_F2:
                self.zwolnione = not self.zwolnione
            elif not self.edycja and not self.koniec:
                for numer, zestaw in self.klawiatury.items():
                    gracz = self.gracze[numer]
                    _, _, skok, _, cios = KLAWISZE[zestaw]
                    if gracz.zycie <= 0:
                        continue
                    if z.key == skok:
                        gracz.skocz()
                    elif z.key == cios:
                        gracz.uderz()
        elif z.type == pygame.JOYBUTTONDOWN and z.button == self.przycisk_menu(z):
            self.wroc_do_menu()
        elif z.type == pygame.JOYBUTTONDOWN and not self.edycja and not self.koniec:
            for gracz in self.gracze:
                pad = self.pad_gracza(gracz.numer)
                if not pad or pad.get_instance_id() != z.instance_id or gracz.zycie <= 0:
                    continue
                if z.button == PRZYCISK_SKOKU:
                    gracz.skocz()
                elif z.button == PRZYCISK_CIOSU:
                    gracz.uderz()
        elif self.edycja:
            self.kursor = getattr(z, "pos", self.kursor)
            if z.type == pygame.MOUSEWHEEL:
                self.edytor.obroc_platforme(self.kursor, -z.y)
            elif z.type == pygame.MOUSEBUTTONDOWN and z.button == 2:
                self.edytor.zmien_ksztalt(self.kursor)
            elif z.type == pygame.MOUSEBUTTONDOWN and z.button == 1:
                self.edytor.chwyc(z.pos)
            elif z.type == pygame.MOUSEBUTTONDOWN and z.button == 3:
                self.edytor.usun(z.pos)
            elif z.type == pygame.MOUSEMOTION:
                self.edytor.przeciagnij(z.pos)
            elif z.type == pygame.MOUSEBUTTONUP and z.button == 1:
                self.edytor.pusc()

    def przycisk_menu(self, z):
        pad = self.pad_zdarzenia(z)
        return PRZYCISK_MENU_BEZ_KRZYZAKA if pad and krzyzak_z_przyciskow(pad) else PRZYCISK_MENU

    def pokaz_kto_to(self, z):
        """Na ekranie sterowania odezwanie się kontrolera podświetla jego gracza."""
        if z.type == pygame.JOYBUTTONDOWN:
            if z.button in (0, 1, self.przycisk_menu(z)):
                return  # te zaczynają mecz albo cofają
        elif z.type == pygame.JOYHATMOTION:
            if z.value == (0, 0):
                return
        elif z.type != pygame.JOYAXISMOTION or z.axis > 1 or abs(z.value) < 0.6:
            return  # dalsze osie to często spusty, które odzywają się same
        pad = self.pad_zdarzenia(z)
        if pad:
            self.menu.podswietl(self.pady.index(pad))

    def zdarzenie_dla_menu(self, z):
        """Krzyżak złożony z przycisków zamienia na zwykły, a Start przed walką na A."""
        if self.menu.ekran == "sterowanie":
            self.pokaz_kto_to(z)
            if z.type == pygame.JOYBUTTONDOWN and z.button == self.przycisk_menu(z):
                return pygame.Event(
                    pygame.JOYBUTTONDOWN, button=0, instance_id=z.instance_id)
        if z.type == pygame.JOYBUTTONDOWN and z.button in PRZYCISKI_KRZYZAKA:
            pad = self.pad_zdarzenia(z)
            if pad and krzyzak_z_przyciskow(pad):
                return pygame.Event(
                    pygame.JOYHATMOTION, instance_id=z.instance_id, hat=0,
                    value=PRZYCISKI_KRZYZAKA[z.button],
                )
        return z

    def ruch_gracza(self, numer, wcisniete):
        if pad := self.pad_gracza(numer):
            return ruch_pada(pad)
        if numer not in self.klawiatury:
            return 0
        lewo, prawo = KLAWISZE[self.klawiatury[numer]][:2]
        return wcisniete[prawo] - wcisniete[lewo]

    def czy_kuca(self, numer, wcisniete):
        if pad := self.pad_gracza(numer):
            return pad_kuca(pad)
        return numer in self.klawiatury and bool(wcisniete[KLAWISZE[self.klawiatury[numer]][3]])

    def krok(self):
        if self.w_menu:
            self.menu.krok()
            return
        self.czas += KROK
        if self.edycja:
            return
        self.efekty.krok()
        self.paski = [
            max(g.zycie, p - 0.6 * MAKS_ZYCIE * KROK) for g, p in zip(self.gracze, self.paski)
        ]
        if self.koniec:
            self.do_nowej_rundy -= KROK
            czeka_na_pad = self.menu.mecz.zwyciezca is None and self.bez_sterowania()
            if self.do_nowej_rundy <= 0 and not czeka_na_pad:
                self.po_rundzie()
                return
        if self.stop > 0:
            self.stop -= KROK
            self.animuj(stop=self.stop > 0)
            return
        wcisniete = pygame.key.get_pressed()
        for gracz in self.gracze:
            # Po walce nikt nie steruje, ale zwycięzca może jeszcze dolecieć na ziemię.
            # Pokonany w trwającej rundzie też już nie steruje.
            steruje = not self.koniec and gracz.zycie > 0
            ruch = self.ruch_gracza(gracz.numer, wcisniete) if steruje else 0
            przed_krokiem = gracz.vy, gracz.odrzut, gracz.na_ziemi
            gracz.krok(
                ruch, self.platformy,
                steruje and self.czy_kuca(gracz.numer, wcisniete),
            )
            if gracz.zycie > 0 and (dzwiek := dzwiek_ruchu(gracz, przed_krokiem)):
                self.dzwieki.graj(dzwiek)
        # Bronie przed pięściami, bo zabierają uzbrojonym zwykły cios.
        zdarzenia = self.bronie.krok(self.gracze, self.platformy, walka=not self.koniec)
        trafienia_bronia = self.obsluz_bronie(zdarzenia)
        for p in self.bronie.pociski:
            if p.rodzaj == BAZOOKA:
                self.efekty.dym_rakiety(p.x, p.y, p.zwrot)
        przed = [g.zycie for g in self.gracze]
        bijacy = [i for i, g in enumerate(self.gracze) if g.chce_uderzyc]
        ciosy = rozstrzygnij_ciosy(self.gracze, self.platformy)
        trafieni = [i for i, g in enumerate(self.gracze) if g.zycie < przed[i]]
        for i in bijacy:
            if all(bil != i for bil, _ in ciosy):
                self.dzwieki.graj("cios")
        if not self.koniec:
            self.sprawdz_koniec()
        # Przy trafieniu najpierw dolatuje cios, a dopiero potem trafiony odlatuje.
        self.animuj(stop=bool(trafieni or trafienia_bronia))
        for i in trafieni:
            mocne = any(self.animatory[bil].mocny_cios() for bil, cel in ciosy if cel == i)
            self.dzwieki.graj("mocne_trafienie" if mocne else "trafienie")
            self.pokaz_trafienie(i, mocne)
        for z in trafienia_bronia:
            self.pokaz_trafienie(z.cel, mocne=True, blysk=z.rodzaj != BAZOOKA)

    def obsluz_bronie(self, zdarzenia):
        """Dźwięki i odpryski broni; zwraca same trafienia."""
        # Ten sam dźwięk dwa razy w jednym kroku byłby tylko głośniejszy.
        for dzwiek in {z.dzwiek for z in zdarzenia if z.dzwiek}:
            self.dzwieki.graj(dzwiek)
        for z in zdarzenia:
            if z.typ == "odprysk":
                self.efekty.pyl(z.x, z.y, 5, -z.kierunek)
            elif z.typ == "wybuch":
                self.efekty.wybuch(z.x, z.y, z.promien)
        return [z for z in zdarzenia if z.typ == "trafienie"]

    def animuj(self, stop=False):
        przeszkody = przeszkody_w_grze(self.platformy)
        for gracz, anim in zip(self.gracze, self.animatory):
            a = gracz.cialo
            # Gardę unosi się, gdy któryś żywy przeciwnik jest blisko.
            blisko = any(
                g is not gracz and g.zycie > 0
                and abs(a.centerx - g.cialo.centerx) < 170
                and abs(a.centery - g.cialo.centery) < 60
                for g in self.gracze
            )
            anim.bron = self.bronie.bron(gracz)
            anim.krok(gracz, przeszkody, blisko and not self.koniec, stop)

    def pokaz_trafienie(self, numer, mocne, blysk=True):
        cel, anim = self.gracze[numer], self.animatory[numer]
        anim.oberwie_mocno = mocne
        kierunek = 1 if cel.odrzut > 0 else -1
        if blysk:  # przy wybuchu błysk i tak zniknąłby w kuli ognia
            self.efekty.trafienie(
                cel.cialo.centerx - kierunek * 8, cel.cialo.top + (14 if cel.kuca else 24),
                kierunek, mocne,
            )
        nowy_stop = STOP_KONCA if self.koniec else STOP_MOCNEGO if mocne else STOP_TRAFIENIA
        self.stop = max(self.stop, nowy_stop)

    def sprawdz_koniec(self):
        koniec, zwyciezca = wynik_rundy(self.gracze)
        if not koniec:
            return
        self.menu.mecz.runda(zwyciezca)
        self.koniec = (
            "Remis!" if zwyciezca is None
            else f"Wygrywa {self.menu.nazwy_graczy()[zwyciezca]}!"
        )
        if zwyciezca is not None:
            self.dzwieki.graj("wygrana")
        self.do_nowej_rundy = PRZERWA_PO_RUNDZIE
        for gracz, anim in zip(self.gracze, self.animatory):
            anim.wygral = gracz.zycie > 0

    def rysuj(self, alfa=1.0):
        """alfa: ułamek następnego kroku fizyki, od 0 do 1, do wygładzenia ruchu."""
        if self.w_menu:
            self.menu.rysuj(self.ekran, alfa)
            return
        self.ekran.fill(TLO)
        for p in self.platformy:
            if self.edycja:
                self.rysuj_platforme_w_edycji(p)
            else:
                rysuj_platforme(self.ekran, p)
        if not self.edycja:
            bronie_grafika.rysuj_lezace(self.ekran, self.bronie, self.czas)
            for gracz, anim in zip(self.gracze, self.animatory):
                self.malarz.rysuj(self.ekran, anim, gracz.kolor, TLO, alfa)
                self.rysuj_zycie(gracz)
            bronie_grafika.rysuj_pociski(self.ekran, self.bronie)
            self.efekty.rysuj(self.ekran)
            rysuj_wynik(self.ekran, self.menu.mecz, self.menu.kolory())
            if self.koniec:
                self.rysuj_koniec()
            if brak := self.bez_sterowania():
                napis(self.ekran, opis_braku_w_walce(brak), 32, KOLOR_EDYTORA,
                      center=(SZEROKOSC // 2, 190))
        if self.blad_zapisu:
            napis(self.ekran, "Nie udało się zapisać mapy na dysku.", 32, KOLOR_EDYTORA,
                  center=(SZEROKOSC // 2, 230))
        if self.edycja:
            self.rysuj_napis(PODPOWIEDZ_EDYTORA, KOLOR_EDYTORA)
        elif self.czas < self.koniec_podpowiedzi:
            gora, dol = podpowiedzi(len(self.gracze), self.z_padem(), self.klawiatury)
            self.rysuj_napis(gora, (170, 170, 170), 20)
            self.rysuj_napis(dol, (170, 170, 170))

    def rysuj_napis(self, tekst, kolor, wyzej=0):
        obraz = self.czcionka.render(tekst, True, kolor, TLO)
        self.ekran.blit(
            obraz, obraz.get_rect(midbottom=(SZEROKOSC // 2, WYSOKOSC - 12 - wyzej)))

    def rysuj_zycie(self, g):
        # Gracze 1 i 2 u góry po lewej i prawej, 3 i 4 w drugim rzędzie pod nimi.
        pasek = pygame.Rect(0, 16 + 26 * (g.numer // 2), 300, 18)
        if g.numer % 2 == 0:
            pasek.left = 24
        else:
            pasek.right = SZEROKOSC - 24
        pelne = pasek.copy()
        pelne.w = pasek.w * g.zycie // MAKS_ZYCIE
        # Jasny kawałek pokazuje stracone życie i płynnie znika.
        stracone = pasek.copy()
        stracone.w = int(pasek.w * self.paski[g.numer] / MAKS_ZYCIE)
        pygame.draw.rect(self.ekran, KOLOR_PLATFORM, stracone)
        pygame.draw.rect(self.ekran, g.kolor, pelne)
        pygame.draw.rect(self.ekran, g.kolor, pasek, 2)

    def rysuj_koniec(self):
        obraz = pygame.font.Font(None, 96).render(self.koniec, True, KOLOR_PLATFORM, TLO)
        self.ekran.blit(obraz, obraz.get_rect(center=(SZEROKOSC // 2, 120)))

    def rysuj_platforme_w_edycji(self, p):
        figura = wierzcholki(p)
        pygame.draw.polygon(self.ekran, (70, 55, 10), figura)
        pygame.draw.polygon(self.ekran, KOLOR_EDYTORA, figura, 2)
        for punkt in (p.topleft, p.midtop, p.topright, p.midleft,
                      p.midright, p.bottomleft, p.midbottom, p.bottomright):
            x, y = obroc(punkt[0] - p.centerx, punkt[1] - p.centery, kat(p))
            pygame.draw.circle(
                self.ekran, KOLOR_EDYTORA, (p.centerx + x, p.centery + y), 5
            )

    def petla(self):
        zegar = pygame.time.Clock()
        zalegle = 0.0
        while self.dziala:
            # Po przycięciu komputera nadrabiamy najwyżej 0,1 s.
            czas_klatki = min(zegar.tick(144) / 1000, 0.1)
            zalegle += czas_klatki * (
                ZWOLNIENIE if self.zwolnione and not self.w_menu else 1
            )
            for zdarzenie in pygame.event.get():
                self.obsluz(zdarzenie)
            while zalegle >= KROK:
                self.krok()
                zalegle -= KROK
            self.rysuj(zalegle / KROK)
            pygame.display.flip()
        self.zapisz()
        pygame.quit()


if __name__ == "__main__":
    Gra().petla()
