"""Model cieplny elektrycznego zbiornika ciepłej wody użytkowej (CWU).

Obiekt regulacji to ciśnieniowy zbiornik (bojler) podłączony do instalacji
wodociągowej. Pobranie ciepłej wody z zbiornika powoduje dopływ takiej samej
objętości wody zimnej z wodociągu, więc objętość wody w zbiorniku jest stała,
a zmienia się jedynie jej temperatura.

Założenia upraszczające:
    * zbiornik zawsze całkowicie wypełniony wodą (dopływ = odpływ),
    * idealne wymieszanie wody: w całej objętości panuje jedna temperatura T,
    * zbiornik idealnie zaizolowany: brak strat ciepła do otoczenia,
    * stała gęstość i stałe ciepło właściwe wody.

Bilans energii wody w zbiorniku:

    rho * c_w * V * dT/dt = P(t) + rho * c_w * q(t) * (T_wod - T(t))

    T      temperatura wody w zbiorniku [°C]
    P      moc oddawana przez grzałkę [W]
    q      strumień objętości wody pobieranej (i jednocześnie dopływającej) [m^3/s]
    V      objętość zbiornika [m^3]
    T_wod  temperatura wody wodociągowej [°C]

Przy braku poboru (q = 0) obiekt jest członem całkującym: temperatura rośnie
proporcjonalnie do energii dostarczonej przez grzałkę i nie maleje samoczynnie.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ParametryZbiornika:
    """Stałe parametry fizyczne zbiornika i wody."""

    V: float = 0.100        # objętość zbiornika [m^3] (100 L)
    P_max: float = 2000.0   # moc znamionowa grzałki [W]
    T_wod: float = 10.0     # temperatura wody wodociągowej [°C]
    T_zad_maks: float = 65.0  # najwyższa temperatura zadana dopuszczona przez sterownik [°C]
    rho: float = 1000.0     # gęstość wody [kg/m^3]
    c_w: float = 4186.0     # ciepło właściwe wody [J/(kg·K)]

    @property
    def pojemnosc_cieplna(self) -> float:
        """Pojemność cieplna wody w zbiorniku C = rho * c_w * V [J/K]."""
        return self.rho * self.c_w * self.V

    @property
    def V_litry(self) -> float:
        """Objętość zbiornika w litrach."""
        return self.V * 1000.0


def pochodna_temperatury(T: float, P: float, q: float, par: ParametryZbiornika) -> float:
    """Zwraca szybkość zmian temperatury wody dT/dt [K/s].

    Argumenty:
        T   -- bieżąca temperatura wody w zbiorniku [°C]
        P   -- moc grzałki [W]
        q   -- strumień objętości pobieranej wody [m^3/s]
        par -- parametry zbiornika
    """
    moc_odplywu = par.rho * par.c_w * q * (par.T_wod - T)  # [W], ujemna przy T > T_wod
    return (P + moc_odplywu) / par.pojemnosc_cieplna
