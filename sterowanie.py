"""Kto czym steruje. Wszystkie zasady przydziału są w tym pliku.

- Kontrolery idą kolejno do graczy 1, 2, 3, 4, niezależnie od liczby graczy.
- Klawiatura jest tylko zastępstwem: dwa zestawy klawiszy dla graczy bez kontrolera,
  WSAD dla pierwszego, strzałki dla drugiego. Gracz z kontrolerem nie ma klawiszy.
- W trakcie meczu nikt nie zmienia postaci. Odłączony kontroler zostawia miejsce i wraca
  do tego samego gracza. Wolny zestaw klawiszy może od razu przejąć gracza bez
  kontrolera, ale zestawu, którym ktoś gra, nikt mu nie odbiera.
- Gdy komuś brakuje sterowania, mecz nie rusza, a trwający czeka z następną rundą.
"""

import pygame

ZESTAWY = ("WSAD", "Strzałki")  # nazwy zestawów klawiszy, numery jak w KLAWISZE
# lewo, prawo, skok, kucanie, cios
KLAWISZE = [
    (pygame.K_a, pygame.K_d, pygame.K_w, pygame.K_s, pygame.K_c),
    (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN, pygame.K_COMMA),
]


def klawiatura(liczba_graczy, z_padem, dotad=None):
    """{numer gracza: numer zestawu klawiszy}.

    z_padem to numery graczy (od 0), którzy mają kontroler; dotad to przydział, który
    obowiązuje w trwającym meczu i którego nie wolno nikomu odebrać.
    """
    wynik = {
        g: zestaw for g, zestaw in (dotad or {}).items()
        if g < liczba_graczy and g not in z_padem
    }
    wolne = [z for z in range(len(ZESTAWY)) if z not in wynik.values()]
    for gracz in range(liczba_graczy):
        if wolne and gracz not in z_padem and gracz not in wynik:
            wynik[gracz] = wolne.pop(0)
    return wynik


def brakuje_kontrolerow(liczba_graczy, liczba_padow):
    """Ilu kontrolerów brakuje, żeby każdy miał czym grać przed meczem."""
    return max(0, liczba_graczy - liczba_padow - len(ZESTAWY))


def opis_braku_przed_meczem(ile):
    czego = "1 kontrolera" if ile == 1 else f"{ile} kontrolerów"
    return f"Brakuje {czego}. Podłącz albo zmień liczbę graczy w menu."


def opis_braku_w_walce(numery):
    """numery: gracze liczeni od 1, którymi nikt nie steruje."""
    kto = " i ".join(map(str, numery))
    return f"Brak kontrolera dla gracza {kto}. Podłącz go albo wyjdź do menu (Start, Esc)."


def podpowiedzi(liczba_graczy, z_padem, klawisze):
    """Dwie linie podpowiedzi w walce: tylko to, czego gracze naprawdę używają."""
    czesci = [
        f"G{g + 1}: " + ("A D W, S kucanie, C cios/broń" if z == 0
                         else "strzałki, przecinek cios/broń")
        for g, z in sorted(klawisze.items())
    ]
    pady = [f"G{g + 1}" for g in range(liczba_graczy) if g in z_padem]
    if pady:
        czesci.append(f"{', '.join(pady)} (kontroler): gałka, A skok, X cios/broń")
    if klawisze:
        ogolne = "Tab: platformy    M: dźwięk    F2: zwolnij    F11: ekran    Esc: menu"
    else:
        ogolne = "Start: menu"
    return "    ".join(czesci), ogolne
