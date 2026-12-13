"""Dyskretny regulator PI/PID z ograniczeniem sygnału sterującego.

Algorytm pozycyjny (Tp -- okres próbkowania):

    e(n) = T_zad - T(n)
    u(n) = k_p * [ e(n) + Tp/T_i * sum_{j=0..n} e(j) + T_d/Tp * (e(n) - e(n-1)) ]

Regulator PI otrzymuje się dla T_d = 0.

Sygnał sterujący jest ograniczony do przedziału <u_min; u_max>, ponieważ grzałka
nie może chłodzić wody (u_min = 0) i nie może oddać mocy większej niż znamionowa
(u_max = P_max).

Zabezpieczenie przed nasyceniem całki (anti-windup) realizowane jest przez
całkowanie warunkowe: uchyb nie jest dodawany do sumy, jeżeli sygnał sterujący
znajduje się w nasyceniu, a dodanie uchybu pogłębiłoby to nasycenie. Bez tego
zabezpieczenia suma uchybów narasta podczas długiego nagrzewania pełną mocą,
co prowadzi do dużego przeregulowania. W zbiorniku bez strat ciepła
przeregulowanie nie zanika samoczynnie, ponieważ grzałka nie może chłodzić wody.
"""


class RegulatorPID:
    """Regulator PID w postaci pozycyjnej z całkowaniem warunkowym."""

    def __init__(self, k_p: float, T_i: float, T_d: float, Tp: float,
                 u_min: float, u_max: float):
        """Tworzy regulator.

        Argumenty:
            k_p   -- wzmocnienie [W/K]
            T_i   -- czas zdwojenia [s], musi być dodatni
            T_d   -- czas wyprzedzenia [s], 0 dla regulatora PI
            Tp    -- okres próbkowania [s]
            u_min -- dolne ograniczenie sygnału sterującego [W]
            u_max -- górne ograniczenie sygnału sterującego [W]
        """
        if T_i <= 0:
            raise ValueError("Czas zdwojenia T_i musi być dodatni.")
        if T_d < 0:
            raise ValueError("Czas wyprzedzenia T_d nie może być ujemny.")
        self.k_p = k_p
        self.T_i = T_i
        self.T_d = T_d
        self.Tp = Tp
        self.u_min = u_min
        self.u_max = u_max
        self.suma_e = 0.0
        self.e_poprz = None  # uchyb z poprzedniego kroku; brak przy pierwszym wywołaniu

    def krok(self, e: float) -> float:
        """Wyznacza sygnał sterujący u(n) dla uchybu e(n) i aktualizuje stan regulatora."""
        # W pierwszym kroku przyjmuje się e(n-1) = e(n), co eliminuje skok
        # sygnału sterującego od członu różniczkującego w chwili startu.
        e_poprz = e if self.e_poprz is None else self.e_poprz
        czlon_d = self.T_d / self.Tp * (e - e_poprz)

        suma_nowa = self.suma_e + e
        u = self.k_p * (e + self.Tp / self.T_i * suma_nowa + czlon_d)

        nasycenie_gorne = u > self.u_max and e > 0
        nasycenie_dolne = u < self.u_min and e < 0
        if nasycenie_gorne or nasycenie_dolne:
            # Całkowanie warunkowe: suma uchybów pozostaje bez zmian.
            u = self.k_p * (e + self.Tp / self.T_i * self.suma_e + czlon_d)
        else:
            self.suma_e = suma_nowa

        self.e_poprz = e
        return min(self.u_max, max(self.u_min, u))
