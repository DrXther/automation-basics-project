"""Scenariusze poboru ciepłej wody ze zbiornika.

Pobór opisany jest chwilą rozpoczęcia, czasem trwania i stałym strumieniem
wody pobieranej ze zbiornika. Ta sama objętość wody wodociągowej dopływa
jednocześnie do zbiornika.

Rodzaje poborów przyjęto z profilu obciążenia M, stosowanego do badania
podgrzewaczy wody (rozporządzenie Komisji (UE) nr 814/2013, załącznik III,
tabela 1). Profil definiuje pobór przez energię użyteczną Q_tap oraz strumień
użyteczny f:
    * pobór mały -- Q_tap = 0,105 kWh, f = 3 L/min,
    * pobór duży -- Q_tap = 1,4 kWh,   f = 6 L/min.
Czas trwania poboru wyznaczono jako czas, w którym strumień f wody o temperaturze
T_ODNIESIENIA dostarcza energię Q_tap ponad poziom wody wodociągowej.
"""

import math
from dataclasses import dataclass

from zbiornik import ParametryZbiornika

L_MIN_NA_M3_S = 1.0 / 60000.0  # przelicznik: 1 L/min = 1/60000 m^3/s
T_ODNIESIENIA = 55.0           # temperatura wody do wyznaczenia czasu poborów [°C]


@dataclass(frozen=True)
class Pobor:
    """Pojedynczy pobór ciepłej wody o stałym strumieniu."""

    start_s: float    # chwila rozpoczęcia, licząc od początku symulacji [s]
    czas_s: float     # czas trwania [s]
    q_lmin: float     # strumień wody pobieranej ze zbiornika [L/min]
    opis: str

    @property
    def koniec_s(self) -> float:
        return self.start_s + self.czas_s

    @property
    def objetosc_l(self) -> float:
        return self.q_lmin * self.czas_s / 60.0


@dataclass(frozen=True)
class Scenariusz:
    """Warunki pojedynczej symulacji: stan początkowy, horyzont i lista poborów."""

    nazwa: str
    opis: str
    czas_s: float        # horyzont symulacji [s]
    start_zimny: bool    # True: zbiornik świeżo napełniony wodą wodociągową,
                         # False: woda nagrzana do temperatury zadanej
    pobory: tuple = ()

    def przeplyw(self, t: float) -> float:
        """Zwraca strumień pobieranej wody q(t) [m^3/s] w chwili t [s]."""
        q_lmin = sum(p.q_lmin for p in self.pobory if p.start_s <= t < p.koniec_s)
        return q_lmin * L_MIN_NA_M3_S

    @property
    def koniec_ostatniego_poboru_s(self) -> float:
        """Chwila zakończenia ostatniego poboru [s]; 0, gdy scenariusz nie zawiera poborów."""
        return max((p.koniec_s for p in self.pobory), default=0.0)


def czas_poboru_s(Q_tap_kwh: float, f_lmin: float,
                  par: ParametryZbiornika = ParametryZbiornika()) -> float:
    """Czas [s], w którym strumień f [L/min] wody o temperaturze T_ODNIESIENIA
    dostarcza energię użyteczną Q_tap [kWh]; zaokrąglony do pełnych sekund."""
    energia_na_m3 = par.rho * par.c_w * (T_ODNIESIENIA - par.T_wod)  # [J/m^3]
    objetosc_m3 = Q_tap_kwh * 3.6e6 / energia_na_m3
    return round(objetosc_m3 / (f_lmin * L_MIN_NA_M3_S))


# Pobory z profilu obciążenia M: (Q_tap [kWh], f [L/min]).
POBOR_MALY = (0.105, 3.0)
POBOR_DUZY = (1.4, 6.0)

START_POBOROW_S = 600.0        # pierwsze 10 min symulacji pokazuje stan ustalony
CZAS_ZUZYCIA_DOMYSLNY_MIN = 5  # domyślny czas poboru w scenariuszu "Zużycie" [min]


def _pobor_maly(start_s: float) -> Pobor:
    return Pobor(start_s, czas_poboru_s(*POBOR_MALY), POBOR_MALY[1], "pobór mały")


def _pobor_duzy(start_s: float) -> Pobor:
    return Pobor(start_s, czas_poboru_s(*POBOR_DUZY), POBOR_DUZY[1], "pobór duży")


def _horyzont_s(pobory: tuple, par: ParametryZbiornika = ParametryZbiornika()) -> float:
    """Horyzont symulacji obejmujący pobory i ponowne nagrzanie wody.

    Szacowanie dla najwyższej temperatury zadanej T_zad_maks:
        * temperatura po poborze, bez udziału grzałki, z rozwiązania równania
          zbiornika: T = T_wod + (T_zad_maks - T_wod) * exp(-V_pobrana / V),
        * czas nagrzewania pełną mocą od tej temperatury do T_zad_maks,
          pomniejszony o łączny czas poborów (grzałka pracuje także w ich trakcie).
    Do wyniku dodano 15 min zapasu i zaokrąglono go w górę do 15 min.
    """
    koniec = max(p.koniec_s for p in pobory)
    objetosc_m3 = sum(p.objetosc_l for p in pobory) / 1000.0
    czas_poborow = sum(p.czas_s for p in pobory)
    T_po_poborze = par.T_wod + (par.T_zad_maks - par.T_wod) * math.exp(-objetosc_m3 / par.V)
    nagrzewanie = par.pojemnosc_cieplna * (par.T_zad_maks - T_po_poborze) / par.P_max
    nagrzewanie = max(0.0, nagrzewanie - czas_poborow)
    return math.ceil((koniec + nagrzewanie + 900.0) / 900.0) * 900.0


def nagrzewanie() -> Scenariusz:
    """Nagrzewanie wody od temperatury wodociągowej, bez poboru."""
    return Scenariusz(
        nazwa="Nagrzewanie po napełnieniu zbiornika",
        opis=("Zbiornik napełniony wodą wodociągową (10 °C), brak poboru wody. "
              "Sprawdza odpowiedź układu na wartość zadaną."),
        czas_s=4 * 3600.0,
        start_zimny=True,
    )


def zuzycie(czas_min: float) -> Scenariusz:
    """Ciągły pobór wody o strumieniu poboru dużego przez zadany czas."""
    pobory = (Pobor(START_POBOROW_S, czas_min * 60.0, POBOR_DUZY[1], "pobór ciągły"),)
    return Scenariusz(
        nazwa="Zużycie",
        opis=(f"Woda nagrzana do temperatury zadanej. Od 10. minuty ciągły pobór "
              f"o strumieniu {POBOR_DUZY[1]:.0f} L/min przez wybrany czas. Strumień "
              f"odpowiada poborowi dużemu z profilu obciążenia M (rozporządzenie "
              f"Komisji (UE) nr 814/2013)."),
        czas_s=_horyzont_s(pobory),
        start_zimny=False,
        pobory=pobory,
    )


def cykl_symulacyjny() -> Scenariusz:
    """Sekwencja poborów sprawdzająca regulator przy nakładających się zakłóceniach.

    Odstępy między poborami są krótsze niż czas potrzebny grzałce na
    skompensowanie poprzedniego poboru (pobór mały: ok. 3 min pracy z pełną
    mocą), więc kolejne zakłócenia następują, zanim regulator wróci do stanu
    ustalonego:
        1. seria pięciu poborów małych co 2 min,
        2. pobór duży,
        3. pobór mały ok. 3,5 min po zakończeniu poboru dużego, gdy grzałka
           pracuje jeszcze z pełną mocą.
    """
    seria = tuple(_pobor_maly(START_POBOROW_S + i * 120.0) for i in range(5))
    duzy = _pobor_duzy(22 * 60.0)
    koncowy = _pobor_maly(30 * 60.0)
    pobory = seria + (duzy, koncowy)
    return Scenariusz(
        nazwa="Cykl symulacyjny",
        opis=("Woda nagrzana do temperatury zadanej. Seria krótkich poborów, "
              "pobór duży i ponowny krótki pobór w trakcie nagrzewania. "
              "Rodzaje poborów według profilu obciążenia M (rozporządzenie "
              "Komisji (UE) nr 814/2013), odstępy skrócone tak, aby zakłócenia "
              "nakładały się na siebie."),
        czas_s=_horyzont_s(pobory),
        start_zimny=False,
        pobory=pobory,
    )


SCENARIUSZE = {
    "nagrzewanie": "Nagrzewanie po napełnieniu zbiornika",
    "zuzycie": "Zużycie",
    "cykl": "Cykl symulacyjny",
}
SCENARIUSZ_DOMYSLNY = "nagrzewanie"


def utworz_scenariusz(klucz: str, czas_zuzycia_min: float = CZAS_ZUZYCIA_DOMYSLNY_MIN) -> Scenariusz:
    """Zwraca scenariusz o podanym kluczu; czas poboru dotyczy scenariusza "Zużycie"."""
    if klucz == "nagrzewanie":
        return nagrzewanie()
    if klucz == "zuzycie":
        return zuzycie(czas_zuzycia_min)
    if klucz == "cykl":
        return cykl_symulacyjny()
    raise ValueError(f"Nieznany scenariusz: {klucz}")
