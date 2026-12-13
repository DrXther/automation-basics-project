"""Symulacja układu regulacji temperatury wody w zbiorniku CWU.

Pętla symulacji w każdym kroku:
    1. pobiera pomiar temperatury T(n) i wyznacza uchyb e(n) = T_zad - T(n),
    2. wyznacza moc grzałki u(n) regulatorem PI/PID,
    3. odczytuje strumień poboru wody q(n) ze scenariusza,
    4. całkuje równanie bilansu energii metodą Eulera z krokiem Tp.

Okres próbkowania regulatora jest równy krokowi całkowania. Przy Tp = 1 s
iloczyn q*Tp/V nie przekracza 0,002, więc błąd metody Eulera jest pomijalny.
"""

from dataclasses import dataclass, field

from regulator import RegulatorPID
from scenariusze import Scenariusz
from zbiornik import ParametryZbiornika, pochodna_temperatury

TP = 1.0           # okres próbkowania regulatora i krok całkowania [s]
PASMO_K = 0.5      # szerokość pasma wokół T_zad do oceny czasu nagrzewania [K]
T_ZAD_DOMYSLNA = 55.0  # domyślna temperatura zadana [°C]


@dataclass(frozen=True)
class Nastawy:
    """Nastawy regulatora. Dla regulatora PI należy przyjąć T_d = 0."""

    k_p: float   # wzmocnienie [W/K]
    T_i: float   # czas zdwojenia [s]
    T_d: float   # czas wyprzedzenia [s]


# Nastawy domyślne. Wzmocnienie 2000 W/K oznacza pełną moc grzałki przy uchybie
# 1 K. Długi czas zdwojenia ogranicza sumę uchybów gromadzoną przy dochodzeniu
# do wartości zadanej, a więc i przeregulowanie, które w zbiorniku bez strat
# ciepła i bez poboru wody nie może zostać zredukowane.
NASTAWY_DOMYSLNE = {
    "PI": Nastawy(k_p=2000.0, T_i=3600.0, T_d=0.0),
    "PID": Nastawy(k_p=2000.0, T_i=3600.0, T_d=60.0),
}


@dataclass
class WynikSymulacji:
    """Przebiegi czasowe w chwilach próbkowania t(n) = n * Tp."""

    t: list = field(default_factory=list)   # czas [s]
    T: list = field(default_factory=list)   # temperatura wody [°C]
    e: list = field(default_factory=list)   # uchyb regulacji [K]
    u: list = field(default_factory=list)   # moc grzałki [W]
    q: list = field(default_factory=list)   # strumień poboru wody [m^3/s]


def symuluj(scenariusz: Scenariusz, T_zad: float, nastawy: Nastawy,
            par: ParametryZbiornika = ParametryZbiornika(), Tp: float = TP) -> WynikSymulacji:
    """Przeprowadza symulację zamkniętego układu regulacji dla danego scenariusza."""
    regulator = RegulatorPID(nastawy.k_p, nastawy.T_i, nastawy.T_d, Tp,
                             u_min=0.0, u_max=par.P_max)
    liczba_krokow = int(round(scenariusz.czas_s / Tp))

    T = par.T_wod if scenariusz.start_zimny else T_zad
    wynik = WynikSymulacji()
    for n in range(liczba_krokow + 1):
        t = n * Tp
        e = T_zad - T
        u = regulator.krok(e)
        q = scenariusz.przeplyw(t)

        wynik.t.append(t)
        wynik.T.append(T)
        wynik.e.append(e)
        wynik.u.append(u)
        wynik.q.append(q)

        T = T + Tp * pochodna_temperatury(T, u, q, par)

    return wynik


@dataclass(frozen=True)
class Wskazniki:
    """Wskaźniki jakości regulacji i bilans energii dla jednej symulacji."""

    T_min: float                # najniższa temperatura wody [°C]
    przeregulowanie: float      # największe przekroczenie T_zad [K], 0 gdy brak
    uchyb_koncowy: float        # e na końcu symulacji [K]
    czas_powrotu_s: float | None  # czas od startu (lub końca ostatniego poboru)
                                  # do osiągnięcia T_zad - PASMO_K; None, gdy nie osiągnięto
    energia_kwh: float          # energia oddana przez grzałkę [kWh]
    objetosc_l: float           # objętość pobranej ciepłej wody [L]


def oblicz_wskazniki(wynik: WynikSymulacji, scenariusz: Scenariusz, T_zad: float,
                     Tp: float = TP) -> Wskazniki:
    """Wyznacza wskaźniki jakości regulacji na podstawie przebiegów."""
    t_odniesienia = scenariusz.koniec_ostatniego_poboru_s
    czas_powrotu = None
    for t, T in zip(wynik.t, wynik.T):
        if t >= t_odniesienia and T >= T_zad - PASMO_K:
            czas_powrotu = t - t_odniesienia
            break

    return Wskazniki(
        T_min=min(wynik.T),
        przeregulowanie=max(0.0, max(wynik.T) - T_zad),
        uchyb_koncowy=wynik.e[-1],
        czas_powrotu_s=czas_powrotu,
        energia_kwh=sum(wynik.u[:-1]) * Tp / 3.6e6,
        objetosc_l=sum(wynik.q[:-1]) * Tp * 1000.0,
    )


if __name__ == "__main__":
    from scenariusze import SCENARIUSZE, utworz_scenariusz

    for klucz in SCENARIUSZE:
        scen = utworz_scenariusz(klucz)
        for struktura, nast in NASTAWY_DOMYSLNE.items():
            w = symuluj(scen, T_ZAD_DOMYSLNA, nast)
            s = oblicz_wskazniki(w, scen, T_ZAD_DOMYSLNA)
            powrot = "-" if s.czas_powrotu_s is None else f"{s.czas_powrotu_s / 60.0:5.1f} min"
            print(f"{klucz:14s} {struktura:3s}  T_min = {s.T_min:5.2f} °C  "
                  f"przeregulowanie = {s.przeregulowanie:4.2f} K  "
                  f"uchyb końcowy = {s.uchyb_koncowy:6.3f} K  czas powrotu = {powrot}  "
                  f"E = {s.energia_kwh:4.2f} kWh  V = {s.objetosc_l:5.1f} L")
