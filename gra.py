"""Gra z patyczaków na projektorze: okno, sterowanie i rysowanie."""

import math
from pathlib import Path

import pygame

from ksztalty import kat, obroc, wierzcholki, zwykly
from swiat import (
    KROK, MAKS_ZYCIE, PRZESUNIECIA, SZEROKOSC, WYSOKOSC, Edytor, Patyczak,
    rozstrzygnij_ciosy, wczytaj_mape, zapisz_mape,
)

PLIK_MAPY = Path(__file__).with_name("mapa.json")
TLO = (0, 0, 0)  # czarny, bo projektor nie świeci wtedy na ścianę
KOLOR_PLATFORM = (235, 235, 235)
KOLOR_EDYTORA = (255, 200, 40)
KOLORY_GRACZY = [(60, 190, 255), (255, 95, 80)]
# lewo, prawo, skok, kucanie, cios
KLAWISZE = [
    (pygame.K_a, pygame.K_d, pygame.K_w, pygame.K_s, pygame.K_c),
    (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN, pygame.K_COMMA),
]
NAZWY_GRACZY = ["niebieski", "czerwony"]
PRZYCISK_SKOKU, PRZYCISK_CIOSU = 0, 2
PRZERWA_PO_RUNDZIE = 3  # sekundy
MARTWA_STREFA = 0.25
CZAS_PODPOWIEDZI = 12

PODPOWIEDZ_GRY = (
    "G1: A D W, S kucanie, C cios    "
    "G2: strzałki, przecinek cios    "
    "Tab: platformy    F11: ekran    Esc: wyjście"
)
PODPOWIEDZ_EDYTORA = (
    "USTAWIANIE    środek: przesuń    krawędź: zmień rozmiar    "
    "puste: nowa    prawy: usuń    kółko: obrót    K: kształt    Tab: graj"
)


def ruch_pada(pad):
    """Kierunek z krzyżaka lub lewej gałki pada, od -1 do 1."""
    if pad.get_numhats() and pad.get_hat(0)[0]:
        return pad.get_hat(0)[0]
    os_x = pad.get_axis(0) if pad.get_numaxes() else 0
    return max(-1, min(os_x, 1)) if abs(os_x) > MARTWA_STREFA else 0


def pad_kuca(pad):
    """Krzyżak lub lewa gałka w dół."""
    if pad.get_numhats() and pad.get_hat(0)[1] < 0:
        return True
    return pad.get_numaxes() > 1 and pad.get_axis(1) > 0.5


class Gra:
    def __init__(self, plik_mapy=PLIK_MAPY):
        pygame.init()
        self.ekran = pygame.display.set_mode(
            (SZEROKOSC, WYSOKOSC), pygame.SCALED | pygame.RESIZABLE
        )
        pygame.display.set_caption("Patyczaki")
        self.czcionka = pygame.font.Font(None, 24)
        self.plik_mapy = plik_mapy
        self.platformy = wczytaj_mape(plik_mapy)
        self.edytor = Edytor(self.platformy)
        self.edycja = False
        self.kursor = (0, 0)  # ostatnia pozycja myszy w edytorze
        self.dziala = True
        self.czas = 0.0
        self.pady = []  # kolejność podłączenia = numer gracza
        self.gracze = [Patyczak(i, k) for i, k in enumerate(KOLORY_GRACZY)]
        self.nowa_runda()

    def nowa_runda(self):
        self.koniec = None  # napis po rundzie; None = walka trwa
        self.do_nowej_rundy = 0.0
        for gracz in self.gracze:
            gracz.zycie = MAKS_ZYCIE
            gracz.wstaw(self.platformy)
            gracz.zwrot = 1 if gracz.cialo.centerx < SZEROKOSC / 2 else -1

    def przelacz_edycje(self):
        self.edytor.pusc()
        self.edycja = not self.edycja
        if not self.edycja:
            zapisz_mape(self.plik_mapy, self.platformy)
            self.nowa_runda()

    def obsluz(self, z):
        if z.type == pygame.QUIT:
            self.dziala = False
        elif z.type == pygame.KEYDOWN:
            if z.key == pygame.K_ESCAPE:
                self.dziala = False
            elif z.key == pygame.K_TAB:
                self.przelacz_edycje()
            elif z.key == pygame.K_k and self.edycja:
                self.edytor.zmien_ksztalt(self.kursor)
            elif z.key == pygame.K_F11:
                pygame.display.toggle_fullscreen()
            elif not self.edycja and not self.koniec:
                for gracz, (_, _, skok, _, cios) in zip(self.gracze, KLAWISZE):
                    if z.key == skok:
                        gracz.skocz()
                    elif z.key == cios:
                        gracz.uderz()
        elif z.type == pygame.JOYDEVICEADDED:
            self.pady.append(pygame.joystick.Joystick(z.device_index))
        elif z.type == pygame.JOYDEVICEREMOVED:
            self.pady = [p for p in self.pady if p.get_instance_id() != z.instance_id]
        elif z.type == pygame.JOYBUTTONDOWN and not self.edycja and not self.koniec:
            for gracz, pad in zip(self.gracze, self.pady):
                if pad.get_instance_id() != z.instance_id:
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

    def ruch_gracza(self, numer, wcisniete):
        lewo, prawo = KLAWISZE[numer][:2]
        ruch = wcisniete[prawo] - wcisniete[lewo]
        if not ruch and numer < len(self.pady):
            ruch = ruch_pada(self.pady[numer])
        return ruch

    def czy_kuca(self, numer, wcisniete):
        if wcisniete[KLAWISZE[numer][3]]:
            return True
        return numer < len(self.pady) and pad_kuca(self.pady[numer])

    def krok(self):
        self.czas += KROK
        if self.edycja:
            return
        if self.koniec:
            self.do_nowej_rundy -= KROK
            if self.do_nowej_rundy <= 0:
                self.nowa_runda()
            return
        wcisniete = pygame.key.get_pressed()
        for gracz in self.gracze:
            gracz.krok(
                self.ruch_gracza(gracz.numer, wcisniete), self.platformy,
                self.czy_kuca(gracz.numer, wcisniete),
            )
        rozstrzygnij_ciosy(self.gracze, self.platformy)
        self.sprawdz_koniec()

    def sprawdz_koniec(self):
        zywi = [g for g in self.gracze if g.zycie > 0]
        if len(zywi) == len(self.gracze):
            return
        self.koniec = f"Wygrywa {NAZWY_GRACZY[zywi[0].numer]}!" if zywi else "Remis!"
        self.do_nowej_rundy = PRZERWA_PO_RUNDZIE

    def rysuj(self):
        self.ekran.fill(TLO)
        for p in self.platformy:
            if self.edycja:
                self.rysuj_platforme_w_edycji(p)
            elif zwykly(p):
                pygame.draw.rect(self.ekran, KOLOR_PLATFORM, p, 3, 4)
            else:
                # Figura może wystawać za krawędź i wracać z drugiej strony.
                for d in PRZESUNIECIA:
                    pygame.draw.polygon(
                        self.ekran, KOLOR_PLATFORM, wierzcholki(p.move(d)), 3
                    )
        if not self.edycja:
            for gracz in self.gracze:
                # Kopie za krawędziami: przy przejściu widać obie części postaci.
                for przesuniecie in PRZESUNIECIA:
                    self.rysuj_patyczaka(gracz, przesuniecie)
                self.rysuj_zycie(gracz)
            if self.koniec:
                self.rysuj_koniec()
        if self.edycja:
            self.rysuj_napis(PODPOWIEDZ_EDYTORA, KOLOR_EDYTORA)
        elif self.czas < CZAS_PODPOWIEDZI:
            self.rysuj_napis(PODPOWIEDZ_GRY, (170, 170, 170))

    def rysuj_napis(self, tekst, kolor):
        obraz = self.czcionka.render(tekst, True, kolor, TLO)
        self.ekran.blit(obraz, obraz.get_rect(midbottom=(SZEROKOSC // 2, WYSOKOSC - 12)))

    def rysuj_zycie(self, g):
        pasek = pygame.Rect(0, 16, 300, 18)
        if g.numer == 0:
            pasek.left = 24
        else:
            pasek.right = SZEROKOSC - 24
        pelne = pasek.copy()
        pelne.w = pasek.w * g.zycie // MAKS_ZYCIE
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

    def rysuj_patyczaka(self, g, przesuniecie=(0, 0)):
        cialo = g.cialo.move(przesuniecie)
        x, dol, gora = cialo.centerx, cialo.bottom, cialo.top
        biodra, barki = (x, dol - 24), (x, gora + 24)
        if g.kuca:
            biodra, barki = (x - 4 * g.zwrot, dol - 9), (x, gora + 19)

        def linia(a, b):
            pygame.draw.line(self.ekran, g.kolor, a, b, 4)

        linia(biodra, barki)
        if g.kuca:
            for dx in (-12, 12):  # ugięte nogi: kolano i stopa
                kolano = (x + dx, dol - 13)
                linia(biodra, kolano)
                linia(kolano, (x + dx * 0.6, dol - 2))
            y_dloni = dol - 8
            rece = (-9, 9)
        else:
            if not g.na_ziemi:
                nogi, rece = (-11, 11), (-15, 15)
                y_stop, y_dloni = dol - 5, gora + 14
            elif g.vx:
                wymach = math.sin(g.droga / 16)
                nogi, rece = (13 * wymach, -13 * wymach), (-12 * wymach, 12 * wymach)
                y_stop, y_dloni = dol - 2, gora + 38
            else:
                nogi, rece = (-8, 8), (-10, 10)
                y_stop, y_dloni = dol - 2, gora + 42
            for dx in nogi:
                linia(biodra, (x + dx, y_stop))

        if g.bije():
            piesc = (x + g.zwrot * 40, gora + (19 if g.kuca else 24))
            linia(barki, piesc)
            pygame.draw.circle(self.ekran, g.kolor, piesc, 6)
            linia(barki, (x - g.zwrot * 10, barki[1] + 14))
        else:
            for dx in rece:
                linia(barki, (x + dx, y_dloni))
        pygame.draw.circle(self.ekran, g.kolor, (x, gora + 10), 10)
        pygame.draw.circle(self.ekran, TLO, (x + 4 * g.zwrot, gora + 8), 2)

    def petla(self):
        zegar = pygame.time.Clock()
        zalegle = 0.0
        while self.dziala:
            # Po przycięciu komputera nadrabiamy najwyżej 0,1 s.
            zalegle += min(zegar.tick(60) / 1000, 0.1)
            for zdarzenie in pygame.event.get():
                self.obsluz(zdarzenie)
            while zalegle >= KROK:
                self.krok()
                zalegle -= KROK
            self.rysuj()
            pygame.display.flip()
        self.edytor.pusc()
        zapisz_mape(self.plik_mapy, self.platformy)
        pygame.quit()


if __name__ == "__main__":
    Gra().petla()
