"""Gotowe obrazki broni i efektów oraz rysowanie ich na planszy.

W grze:
    przygotuj()                         # raz na starcie, żeby nic się potem nie przycięło
    rysuj_lezace(ekran, bronie, czas)   # czas w sekundach, do kołysania
    rysuj_pociski(ekran, bronie)
Broń w ręce rysuje Malarz z animacje.py, gdy gra ustawi anim.bron.
Kształty są w rysunki_broni.py. Rysowanie z konturem jest drogie, więc każdy obrazek
powstaje raz, a w grze jest tylko obracany i wklejany.
"""

import math
from functools import lru_cache

import pygame

from bronie import (
    BAZOOKA, MIECZ, PISTOLET, PROMIEN_WYBUCHU, RODZAJE, SZEROKOSC_CIALA, WLOCZNIA,
    WYLOT_LUFY, ZASIEG_POCISKU,
)
from rysunki_broni import (
    BLYSK, CZAS_WYBUCHU, DLUGOSC, DREWNO, DYM, DYM_CIEN, KLINGA, KONTUR, LUSKA, OBWODKA, OGIEN,
    OLIWKA_CIEN, OS_LUFY, POCISK, POMARANCZ, PUSTA_BAZOOKA, RAKIETA, RAMA_PISTOLETU, RYSUNKI,
    SKOK_ZAMKA, STAL_CIEN, ZAMEK_PISTOLETU, ZAR, klatka_wybuchu, obrazek, odlamek, spadochron,
)
from swiat import PRZESUNIECIA, SZEROKOSC, WYSOKOSC

STAL = (215, 232, 250)
ZNACZNIK = (120, 255, 190)  # "to można podnieść"; nie jest kolorem żadnego gracza

# Od środka patyczaka do miejsca, w które trafia broń.
SIEGA = {
    **{r: SZEROKOSC_CIALA / 2 + RODZAJE[r].zasieg for r in (MIECZ, WLOCZNIA)},
    PISTOLET: WYLOT_LUFY,
    BAZOOKA: WYLOT_LUFY,
}
# Punkt równowagi (od uchwytu wzdłuż broni), wokół niego się obraca leżąca broń.
SRODEK = {MIECZ: 13, WLOCZNIA: 14, PISTOLET: 8, BAZOOKA: -13}
SKALA_LEZACEJ = {MIECZ: 1.1, WLOCZNIA: 1.0, PISTOLET: 1.4, BAZOOKA: 1.0}
KAT_LEZACEJ = -0.45
JASNOSC_SPADAJACEJ, JASNOSC_UPUSZCZONEJ = 0.7, 0.6

K = 3  # tyle razy większe są gotowe obrazki; po pomniejszeniu mają gładkie brzegi
WARIANTY = {PISTOLET: 4, BAZOOKA: 2}  # położenia zamka; bazooka z rakietą i pusta


def _czesci(rodzaj, wariant):
    if rodzaj == PISTOLET:
        dx = wariant * SKOK_ZAMKA
        return RAMA_PISTOLETU + [
            c._replace(punkty=[(x - dx, y) for x, y in c.punkty]) for c in ZAMEK_PISTOLETU]
    if rodzaj == BAZOOKA and wariant:
        return PUSTA_BAZOOKA
    return RYSUNKI[rodzaj]


def _przytnij(czesci, k):
    """Obrazek dokładnie na miarę rysunku i miejsce punktu (0, 0) na nim."""
    xs, ys = zip(*(p for c in czesci for p in c.punkty))
    lewa, gora = 4 - min(xs), 4 - min(ys)
    rozmiar = math.ceil((max(xs) + lewa + 4) * k), math.ceil((max(ys) + gora + 4) * k)
    return obrazek(czesci, k, rozmiar, (lewa * k, gora * k)), (lewa * k, gora * k)


@lru_cache(maxsize=None)
def _wzor(rodzaj, wariant=0):
    return _przytnij(_czesci(rodzaj, wariant), K)


def rysuj_bron(powierzchnia, rodzaj, uchwyt, kat, skala=1.0, bok=1.0, wariant=0, rozciagniecie=1.0):
    """Broń z uchwytem w podanym punkcie; kat w radianach, bok od -1 do 1 to zwrot.

    rozciagniecie wydłuża broń od czubka do tyłu, więc czubek zostaje tam, gdzie trafia.
    Zwraca zajęty prostokąt.
    """
    obraz, (ux, uy) = _wzor(rodzaj, wariant)
    s, dl = skala / K, rozciagniecie
    if s < 0.02:
        return pygame.Rect(uchwyt, (1, 1))
    w, h = obraz.get_size()
    if abs(s - 1) > 0.01 or abs(dl - 1) > 0.01:
        obraz = pygame.transform.scale(obraz, (max(1, round(w * s * dl)), max(1, round(h * s))))
    c, sn = math.cos(kat), math.sin(kat)
    x, y = (w / 2 - ux) * s * dl + DLUGOSC[rodzaj] * skala * (1 - dl), (h / 2 - uy) * s
    if abs(kat) > 0.004:
        obraz = pygame.transform.rotate(obraz, -math.degrees(kat))
    if bok < 0:
        obraz = pygame.transform.flip(obraz, True, False)
    if abs(bok) < 0.98:
        obraz = pygame.transform.scale(
            obraz, (max(1, round(obraz.get_width() * abs(bok))), obraz.get_height()))
    return powierzchnia.blit(obraz, obraz.get_rect(
        center=(uchwyt[0] + (x * c - y * sn) * bok, uchwyt[1] + x * sn + y * c)))


def _przyciemnij(obraz, jasnosc):
    j = int(255 * jasnosc)
    obraz.fill((j, j, j, 255), special_flags=pygame.BLEND_RGBA_MULT)
    return obraz


@lru_cache(maxsize=1024)
def _obrocona(rodzaj, stopnie, dziesiate, jasnosc, wariant):
    """Gładka broń obrócona wokół środka, gotowa do wklejenia na planszę."""
    skala = dziesiate / 10
    czesci = _czesci(rodzaj, wariant)
    r = max(math.hypot(x - SRODEK[rodzaj], y) for c in czesci for x, y in c.punkty)
    r = int((r + 4) * skala) + 2
    duzy = pygame.Surface((6 * r, 6 * r), pygame.SRCALPHA)
    duzy.fill((*OBWODKA, 0))
    kat = math.radians(stopnie)
    przes = SRODEK[rodzaj] * skala * 3
    uchwyt = 3 * r - przes * math.cos(kat), 3 * r - przes * math.sin(kat)
    rysuj_bron(duzy, rodzaj, uchwyt, kat, 3 * skala, wariant=wariant)
    obraz = pygame.transform.smoothscale(duzy, (2 * r, 2 * r))
    return _przyciemnij(obraz, jasnosc) if jasnosc < 1 else obraz


def _wklej(ekran, obraz, x, y):
    """Obrazek ze środkiem w (x, y), także po drugiej stronie krawędzi planszy."""
    rama = obraz.get_rect(center=(round(x), round(y)))
    calosc = ekran.get_rect()
    for d in PRZESUNIECIA:
        if rama.move(d).colliderect(calosc):
            ekran.blit(obraz, rama.move(d))


def wklej_bron(ekran, rodzaj, x, y, kat, skala=1.0, jasnosc=1.0, wariant=0):
    """Rysuje broń ze środkiem w (x, y), także po drugiej stronie krawędzi."""
    # Co 3 stopnie i co 1/10 wielkości: tego nie widać, a obrazków jest niewiele.
    stopnie, dziesiate = 3 * round(math.degrees(kat) / 3) % 360, round(skala * 10)
    if dziesiate > 0:
        _wklej(ekran, _obrocona(rodzaj, stopnie, dziesiate, jasnosc, wariant), x, y)


def _na_brzegach(x, margines):
    """x oraz jego kopie, gdy rysunek wystaje za boczną krawędź."""
    kopie = [x]
    if x < margines:
        kopie.append(x + SZEROKOSC)
    if x > SZEROKOSC - margines:
        kopie.append(x - SZEROKOSC)
    return kopie


# --- Broń na planszy ----------------------------------------------------------

@lru_cache(maxsize=16)
def _spadochron(wahanie):
    return obrazek(spadochron(wahanie), 1, (76, 74), (38, 69))


def rysuj_lezace(ekran, bronie, czas):
    """Spadająca wisi na spadochronie i jest ciemniejsza; gotowa jest jasna i ma znacznik."""
    for i, b in enumerate(bronie.lezace):
        skala = SKALA_LEZACEJ[b.rodzaj]
        if b.spada:
            wahanie = math.sin(czas * 4 + i)
            _wklej(ekran, _spadochron(round(3 * wahanie)), b.x, b.y - 50)
            wklej_bron(ekran, b.rodzaj, b.x, b.y - 14, 0.12 * wahanie, skala, JASNOSC_SPADAJACEJ)
            continue
        kolysanie = math.sin(czas * 3.5 + i)
        puls = 0.75 + 0.25 * kolysanie
        kolor = tuple(int(v * puls) for v in ZNACZNIK)
        for x in _na_brzegach(b.x, 60):
            pygame.draw.ellipse(ekran, kolor, (x - 22, b.y - 7, 44, 9), 2)
            szczyt = b.y - 58 + 2 * kolysanie
            pygame.draw.polygon(
                ekran, kolor, [(x - 8, szczyt - 9), (x + 8, szczyt - 9), (x, szczyt)])
        wklej_bron(ekran, b.rodzaj, b.x, b.y - 24 + 2 * kolysanie, KAT_LEZACEJ, skala)


# --- Pociski ------------------------------------------------------------------

@lru_cache(maxsize=None)
def _lecacy(rakieta, wariant, zwrot):
    """Obrazek pocisku albo rakiety i przesunięcie jego środka względem pozycji."""
    if rakieta:
        # Płomień skacze między trzema długościami, jak rysowany klatka po klatce.
        dlugosc = (0.75, 1.0, 1.25)[wariant]
        czesci = [
            c._replace(punkty=[(-19 + (x + 19) * dlugosc, y) for x, y in c.punkty])
            if c.kolor in (OGIEN, ZAR) else c for c in RAKIETA]
    else:
        czesci = POCISK if wariant else POCISK[1:]  # tuż za lufą jeszcze bez śladu
    obraz, (ux, _) = _przytnij(czesci, K)
    w, h = obraz.get_size()
    obraz = pygame.transform.smoothscale(obraz, (round(w / K), round(h / K)))
    if zwrot < 0:
        obraz = pygame.transform.flip(obraz, True, False)
    return obraz, (w / 2 - ux) / K * zwrot


def rysuj_pociski(ekran, bronie):
    for p in bronie.pociski:
        rakieta = p.rodzaj == BAZOOKA
        if rakieta:
            wariant = (0, 1, 2, 1)[int(p.zostalo / 16) % 4]
        else:
            wariant = int(ZASIEG_POCISKU - p.zostalo - WYLOT_LUFY > 14)
        obraz, dx = _lecacy(rakieta, wariant, p.zwrot)
        _wklej(ekran, obraz, p.x + dx, p.y)


# --- Dym, błysk, odłamki, wybuch ------------------------------------------------

BARWY_KLEBU = {"dym": (DYM_CIEN, DYM), "ogien": (OGIEN, ZAR)}
KONTUR_KLEBU, OBWODKA_KLEBU = 1.5, 2.5


@lru_cache(maxsize=None)
def _kolko(polowki, kolor, jasny=None):
    """Gładkie koło o promieniu podanym w połówkach piksela, z jaśniejszym środkiem."""
    r = polowki / 2
    bok = math.ceil(r) * 2 + 2
    duzy = pygame.Surface((4 * bok, 4 * bok), pygame.SRCALPHA)
    duzy.fill((*kolor, 0))
    pygame.draw.circle(duzy, kolor, (2 * bok, 2 * bok), 4 * r)
    if jasny:
        pygame.draw.circle(duzy, jasny, (2 * bok - 0.4 * r, 2 * bok - 0.9 * r), 2.8 * r)
    return pygame.transform.smoothscale(duzy, (bok, bok))


def rysuj_kleby(ekran, kleby):
    """Lista (x, y, promień, rodzaj). Stykające się kłęby mają jeden wspólny kontur."""
    def kolka(zapas, barwy):
        for x, y, r, rodzaj in kleby:
            obraz = _kolko(round(2 * (r + zapas)), *barwy(rodzaj))
            bok = obraz.get_width() / 2
            for xx in _na_brzegach(x, 30):
                ekran.blit(obraz, (xx - bok, y - bok))

    kolka(OBWODKA_KLEBU, lambda _: (OBWODKA,))
    kolka(KONTUR_KLEBU, lambda _: (KONTUR,))
    kolka(0, BARWY_KLEBU.get)


@lru_cache(maxsize=None)
def _blysk(dziesiate, zwrot):
    obraz = obrazek(BLYSK, K * dziesiate / 10, (300, 220), (75, 110))
    return obraz if zwrot > 0 else pygame.transform.flip(obraz, True, False)


def rysuj_blysk(powierzchnia, x, y, skala, zwrot):
    """Błysk przed lufą, na powiększonym płótnie postaci. Zwraca zajęty prostokąt."""
    obraz = _blysk(max(2, round(10 * skala)), zwrot)
    return powierzchnia.blit(obraz, obraz.get_rect(center=(x + 75 * zwrot, y)))


KAWALKI = {
    "stal": odlamek(KLINGA), "ciemny": odlamek(STAL_CIEN), "drewno": odlamek(DREWNO),
    "pomarancz": odlamek(POMARANCZ), "oliwka": odlamek(OLIWKA_CIEN), "luska": LUSKA,
}


@lru_cache(maxsize=None)
def _kawalek(rodzaj, pietnastki, cwiartki):
    kat, skala = math.radians(15 * pietnastki), cwiartki / 4
    return obrazek(KAWALKI[rodzaj], skala, (20, 20), (10, 10), kat=kat)


def rysuj_kawalek(ekran, rodzaj, x, y, obrot, skala=1.0):
    """Odłamek albo łuska."""
    cwiartki = round(4 * skala)
    if cwiartki > 0:
        obraz = _kawalek(rodzaj, round(math.degrees(obrot) / 15) % 24, cwiartki)
        for xx in _na_brzegach(x, 12):
            ekran.blit(obraz, (round(xx) - 10, round(y) - 10))


# Początek wybuchu jest szybki, więc klatki są tam gęściej niż przy gasnącym dymie.
_CZASY = [i / 80 for i in range(28)] + [
    0.35 + i / 40 for i in range(round((CZAS_WYBUCHU - 0.35) * 40))]


@lru_cache(maxsize=2)
def _klatki_wybuchu(promien):
    bok = 2 * (int(promien) + 14)
    klatki = []
    for t in _CZASY:
        klatka = pygame.Surface((bok, bok), pygame.SRCALPHA)
        klatka.fill((*OBWODKA, 0))
        for czesci in klatka_wybuchu(t, promien):
            klatka.blit(obrazek(czesci, 1, (bok, bok), (bok / 2, bok / 2), n=2), (0, 0))
        klatki.append(klatka)
    return klatki


def rysuj_wybuch(ekran, x, y, promien, wiek):
    klatki = _klatki_wybuchu(promien)
    nr = int(wiek * 80) if wiek < 0.35 else 28 + int((wiek - 0.35) * 40)
    if nr < len(klatki):
        bok = klatki[nr].get_width() / 2
        ekran.blit(klatki[nr], (round(x - bok), round(y - bok)))


def rysuj_licznik(ekran, rodzaj, zostalo, x, y):
    """Rząd kresek nad głową: jasne to użycia, które zostały, ciemne już zużyte."""
    ile = RODZAJE[rodzaj].uzycia
    kolor = {PISTOLET: POMARANCZ, BAZOOKA: (255, 85, 50)}.get(rodzaj, STAL)
    lewa = round(x - (ile * 5 - 2) / 2)  # całe piksele, żeby odstępy były równe
    # Przy górnej krawędzi licznik zostaje na ekranie.
    y = max(4, y % WYSOKOSC)
    for i in range(ile):
        for xx in _na_brzegach(lewa + i * 5, 30):
            pygame.draw.rect(
                ekran, kolor if i < zostalo else (70, 70, 70), (round(xx), round(y), 3, 7))


@lru_cache(maxsize=1)
def przygotuj():
    """Rysuje z góry wszystko, co pojawia się w walce. Trwa ułamek sekundy, tylko raz."""
    for rodzaj in RODZAJE:
        for wariant in range(WARIANTY.get(rodzaj, 1)):
            _wzor(rodzaj, wariant)
        dziesiate = round(10 * SKALA_LEZACEJ[rodzaj])
        stopnie = 3 * round(math.degrees(KAT_LEZACEJ) / 3) % 360
        _obrocona(rodzaj, stopnie, dziesiate, 1.0, 0)
        for kat in range(-6, 7, 3):
            _obrocona(rodzaj, kat % 360, dziesiate, JASNOSC_SPADAJACEJ, 0)
    for wahanie in range(-3, 4):
        _spadochron(wahanie)
    for zwrot in (1, -1):
        for wariant in range(3):
            _lecacy(True, wariant, zwrot)
        for wariant in range(2):
            _lecacy(False, wariant, zwrot)
        for dziesiate in range(2, 13):
            _blysk(dziesiate, zwrot)
    for polowki in range(1, 32):
        for barwy in ((OBWODKA,), (KONTUR,), *BARWY_KLEBU.values()):
            _kolko(polowki, *barwy)
    for rodzaj in KAWALKI:
        for kat in range(24):
            for cwiartki in range(1, 5):
                _kawalek(rodzaj, kat, cwiartki)
    _klatki_wybuchu(PROMIEN_WYBUCHU)
