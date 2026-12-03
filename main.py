

T = [20] # tablica wartości temperatur wody w danych momentach [*C]  
P = 1000 # moc grzałki [W]
k = 5 # współczynnik strat ciepłą do otoczenia [W/*C]
T_ot = 22 # temperatura otoczenia [*C]
m = 1 # masa wody [kg]
c = 4000 # ciepło właściwe wody [J/(kg * *C)]

C = m * c # pojemność cieplna wody [J/*C]

dt = 0.5 # próbka czasowa

pointsNumber = int(10 * 60 / dt + 1)

for i in range(1,pointsNumber):
    dTdt = (P - k * (T[i-1] - T_ot)) / C
    T += [T[i-1] + dt * dTdt]   

print(T[-10:])
print("---")
print(T[:10])