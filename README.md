# automation-basics-project

Projekt na laboratorium z podstaw automatyki: regulacja temperatury ciepłej wody
użytkowej (CWU) w elektrycznym zbiorniku ciśnieniowym (bojlerze) za pomocą
regulatora PI lub PID.

## Obiekt regulacji

Zbiornik o pojemności 100 L z grzałką 2 kW, podłączony do instalacji wodociągowej.
Pobranie ciepłej wody powoduje dopływ takiej samej objętości wody zimnej (10 °C),
więc objętość wody w zbiorniku jest stała, a zmienia się jej temperatura.
Pobór wody stanowi zakłócenie, które regulator kompensuje mocą grzałki.

Założenia upraszczające:

- zbiornik zawsze całkowicie wypełniony (dopływ = odpływ),
- idealne wymieszanie wody (jedna temperatura w całej objętości),
- brak strat ciepła do otoczenia (zbiornik idealnie zaizolowany),
- stała gęstość i ciepło właściwe wody.

Bilans energii:

```
rho * c_w * V * dT/dt = u(t) + rho * c_w * q(t) * (T_wod - T(t))
```

| Symbol | Znaczenie | Wartość |
|---|---|---|
| V | objętość zbiornika | 0,1 m³ (100 L) |
| u | moc grzałki (sygnał sterujący) | 0 – 2000 W |
| q | strumień pobieranej ciepłej wody | wg scenariusza [m³/s] |
| T_wod | temperatura wody wodociągowej | 10 °C |
| rho | gęstość wody | 1000 kg/m³ |
| c_w | ciepło właściwe wody | 4186 J/(kg·K) |

Przy braku poboru (q = 0) obiekt jest członem całkującym: temperatura nie maleje
samoczynnie, a grzałka nie może chłodzić wody. Każde przeregulowanie utrzymuje się
więc do najbliższego poboru wody, co wymusza nastawy ograniczające przeregulowanie.

## Regulator

Dyskretny regulator PID w postaci pozycyjnej (Tp = 1 s):

```
e(n) = T_zad - T(n)
u(n) = k_p * [ e(n) + Tp/T_i * sum e(j) + T_d/Tp * (e(n) - e(n-1)) ]
```

- sygnał sterujący ograniczony do przedziału 0 – 2000 W,
- anti-windup przez całkowanie warunkowe: suma uchybów nie jest zwiększana,
  gdy grzałka pracuje w nasyceniu,
- regulator PI to przypadek T_d = 0.

Nastawy domyślne: k_p = 2000 W/K, T_i = 3600 s, dla PID dodatkowo T_d = 60 s.

## Scenariusze poboru wody

Rodzaje poborów przyjęto z profilu obciążenia M, według którego bada się
podgrzewacze wody (rozporządzenie Komisji (UE) nr 814/2013, załącznik III,
tabela 1). Profil określa pobór przez energię użyteczną Q_tap i strumień f:

| Pobór | Q_tap | f | Czas przy 55 °C | Objętość |
|---|---|---|---|---|
| mały | 0,105 kWh | 3 L/min | 40 s | 2,0 L |
| duży | 1,4 kWh | 6 L/min | 4 min 28 s | 26,8 L |

Czas poboru to czas, w którym strumień f wody o temperaturze 55 °C dostarcza
energię Q_tap ponad poziom wody wodociągowej (10 °C).

| Scenariusz | Stan początkowy | Przebieg |
|---|---|---|
| Nagrzewanie po napełnieniu zbiornika | 10 °C | brak poboru |
| Zużycie | T_zad | od 10. minuty ciągły pobór 6 L/min przez czas wybrany w interfejsie (1–20 min) |
| Cykl symulacyjny | T_zad | 5 poborów małych co 2 min (od 10. min), pobór duży (22. min), pobór mały (30. min) |

Cykl symulacyjny sprawdza regulator przy nakładających się zakłóceniach.
Skompensowanie jednego poboru małego wymaga ok. 3 min pracy grzałki z pełną mocą,
więc pobory co 2 min następują, zanim temperatura wróci do zadanej. Ostatni pobór
mały przypada na okres nagrzewania po poborze dużym, gdy grzałka jest w nasyceniu.

Horyzont symulacji dobierany jest tak, aby objąć ponowne nagrzanie wody
po ostatnim poborze.

## Struktura plików

| Plik | Zawartość |
|---|---|
| `zbiornik.py` | parametry i równanie bilansu energii zbiornika |
| `regulator.py` | regulator PI/PID z ograniczeniem i anti-windup |
| `scenariusze.py` | rodzaje poborów i scenariusze poboru wody |
| `symulacja.py` | pętla symulacji, nastawy domyślne, wskaźniki jakości |
| `interfejs.py` | interfejs graficzny w Dash |
| `main.py` | punkt wejścia aplikacji |

## Uruchomienie

```
pip install -r requirements.txt
python main.py
```

Aplikacja jest dostępna pod adresem http://127.0.0.1:8050.

Podsumowanie wszystkich scenariuszy w konsoli, bez interfejsu:

```
python symulacja.py
```

## Źródła

- Rozporządzenie Komisji (UE) nr 814/2013 z dnia 2 sierpnia 2013 r. w sprawie
  wykonania dyrektywy 2009/125/WE w odniesieniu do wymogów dotyczących
  ekoprojektu dla podgrzewaczy wody i zasobników ciepłej wody, załącznik III,
  tabela 1 (profile obciążenia).
