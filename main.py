

T = [20] # tablica wartości temperatur wody w danych momentach [*C]
P = 1000 # moc grzałki [W] (w trybie automatycznym: moc maksymalna)
k = 5 # współczynnik strat ciepłą do otoczenia [W/*C]
T_ot = 22 # temperatura otoczenia [*C]
m = 1 # masa wody [kg]
c = 4000 # ciepło właściwe wody [J/(kg * *C)]

C = m * c # pojemność cieplna wody [J/*C]

dt = 0.5 # próbka czasowa

pointsNumber = int(10 * 60 / dt + 1)

# Tryb pracy: "reczny" (stała moc P, pętla otwarta) lub "auto" (regulator PI)
tryb = "auto"

# Regulator PI (domyślne nastawy)
T_zad = 60 # temperatura zadana T*(n) [*C]
k_p = 100  # wzmocnienie regulatora [W/*C]
T_i = 600  # czas zdwojenia [s]

# Model:
# C * dT/dt = P(n) - k * (T(n) - T_ot)
#
# Regulator PI, algorytm pozycyjny:
# e(n) = T*(n) - T(n)
# u(n) = k_p * ( e(n) + dt/T_i * sum_{j=0}^{n} e(j) ),  u(n) ograniczone do <0; P>
# Grzałka tylko grzeje: nie da się "dać" ujemnej mocy, a mocy nie ma więcej niż P.


def symulacja(tryb=tryb, m=m, T_0=T[0], T_ot=T_ot, P=P, T_zad=T_zad, k_p=k_p, T_i=T_i):
    """Symulacja nagrzewania wody przez 10 minut.

    tryb="reczny" -> grzałka pracuje ze stałą mocą P (pętla otwarta),
    tryb="auto"   -> moc wyznacza regulator PI, w zakresie <0; P>.
    Zwraca listy: t [s], T [*C], e [*C], u [W].
    """
    C = m * c

    t, T, e, u = [], [T_0], [], []
    suma_e = 0.0

    for i in range(pointsNumber):
        e_n = T_zad - T[i]

        if tryb == "auto":
            suma_e += e_n
            u_n = k_p * (e_n + dt / T_i * suma_e)
            u_n = min(P, max(0.0, u_n))  # nasycenie: grzałka 0..P
        else:
            u_n = P

        t.append(i * dt)
        e.append(e_n)
        u.append(u_n)

        if i < pointsNumber - 1:
            dTdt = (u_n - k * (T[i] - T_ot)) / C
            T.append(T[i] + dt * dTdt)

    return t, T, e, u


if __name__ == "__main__":
    t, T, e, u = symulacja()

    print(T[-10:])
    print("---")
    print(T[:10])
    print("---")
    print(u[-10:])
