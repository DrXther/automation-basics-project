"""Interfejs graficzny (Dash) symulacji regulacji temperatury w zbiorniku CWU.

Interfejs udostępnia wyłącznie wielkości, które w rzeczywistym układzie są
ustawiane przez użytkownika lub uruchamiającego układ regulacji:
    * temperaturę zadaną,
    * scenariusz poboru ciepłej wody oraz czas poboru w scenariuszu "Zużycie",
    * strukturę (PI / PID) i nastawy regulatora.
Parametry fizyczne zbiornika są stałymi obiektu, dlatego są tylko wyświetlane.
"""

from dash import Dash, Input, Output, State, dcc, html
from plotly.subplots import make_subplots

from scenariusze import (CZAS_ZUZYCIA_DOMYSLNY_MIN, SCENARIUSZ_DOMYSLNY, SCENARIUSZE,
                         utworz_scenariusz)
from symulacja import (NASTAWY_DOMYSLNE, PASMO_K, T_ZAD_DOMYSLNA, TP, Nastawy,
                       oblicz_wskazniki, symuluj)
from zbiornik import ParametryZbiornika

PAR = ParametryZbiornika()

# Zakresy suwaków: (minimum, maksimum, krok).
ZAKRES_T_ZAD = (40, int(PAR.T_zad_maks), 1)  # [°C]
ZAKRES_CZASU_ZUZYCIA = (1, 20, 1)            # [min]
ZAKRES_K_P = (100, 5000, 100)     # [W/K]
ZAKRES_T_I = (300, 7200, 60)      # [s]
ZAKRES_T_D = (0, 300, 5)          # [s]

STRUKTURA_DOMYSLNA = "PI"
MAKS_PUNKTOW_WYKRESU = 3000       # ogranicza rozmiar danych przesyłanych do przeglądarki


def liczba(x: float, miejsca: int = 1) -> str:
    """Formatuje liczbę z przecinkiem dziesiętnym."""
    return f"{x:.{miejsca}f}".replace(".", ",").replace("-", "−")


def czas_tekst(sekundy: float, z_sekundami: bool = False) -> str:
    """Formatuje czas jako np. '1 h 5 min' lub, z sekundami, '4 min 28 s'.

    Pomija składniki równe zeru; bez sekund wynik jest zaokrąglany do pełnych minut.
    """
    calkowite = int(round(sekundy)) if z_sekundami else 60 * int(round(sekundy / 60.0))
    godziny, reszta = divmod(calkowite, 3600)
    minuty, sek = divmod(reszta, 60)
    czesci = [(godziny, "h"), (minuty, "min")] + ([(sek, "s")] if z_sekundami else [])
    tekst = " ".join(f"{wartosc} {jednostka}" for wartosc, jednostka in czesci if wartosc)
    return tekst or ("0 s" if z_sekundami else "0 min")


def suwak(id_: str, etykieta: str, zakres: tuple, wartosc: float, znaczniki: list) -> html.Div:
    """Tworzy suwak z etykietą i stale widoczną wartością."""
    mn, mx, krok = zakres
    # Odstęp pod suwakiem zapobiega zasłanianiu kolejnej etykiety przez pole z wartością.
    return html.Div([
        html.Label(etykieta, htmlFor=id_),
        dcc.Slider(id=id_, min=mn, max=mx, step=krok, value=wartosc,
                   marks={v: str(v) for v in znaczniki},
                   tooltip={"placement": "bottom", "always_visible": True}),
    ], style={"marginBottom": "30px"})


def tabela_parametrow() -> html.Table:
    """Tabela stałych parametrów obiektu."""
    wiersze = [
        ("Objętość zbiornika", f"{PAR.V_litry:.0f} L"),
        ("Moc znamionowa grzałki", f"{liczba(PAR.P_max / 1000.0)} kW"),
        ("Temperatura wody wodociągowej", f"{PAR.T_wod:.0f} °C"),
        ("Najwyższa temperatura zadana", f"{PAR.T_zad_maks:.0f} °C"),
        ("Straty ciepła do otoczenia", "pominięte (zbiornik izolowany)"),
        ("Okres próbkowania regulatora", f"{TP:.0f} s"),
    ]
    return html.Table(html.Tbody([html.Tr([html.Td(nazwa), html.Td(wartosc)])
                                  for nazwa, wartosc in wiersze]))


nastawy_poczatkowe = NASTAWY_DOMYSLNE[STRUKTURA_DOMYSLNA]

app = Dash(__name__, title="Regulacja temperatury CWU")

app.layout = html.Div([
    html.H2("Regulacja temperatury ciepłej wody użytkowej w zbiorniku elektrycznym"),
    html.P("Regulator PI/PID steruje mocą grzałki tak, aby utrzymać zadaną temperaturę "
           "wody mimo poboru ciepłej wody i dopływu zimnej wody z wodociągu."),

    html.H3("Parametry zbiornika (stałe)"),
    tabela_parametrow(),

    html.H3("Warunki pracy"),
    html.Label("Scenariusz poboru wody", htmlFor="scenariusz"),
    dcc.Dropdown(id="scenariusz", clearable=False, value=SCENARIUSZ_DOMYSLNY,
                 options=[{"label": nazwa, "value": k} for k, nazwa in SCENARIUSZE.items()]),
    html.Div(id="opis_scenariusza"),
    html.Div(id="panel_zuzycia", children=[
        suwak("czas_zuzycia", "Czas poboru [min]", ZAKRES_CZASU_ZUZYCIA,
              CZAS_ZUZYCIA_DOMYSLNY_MIN, [1, 5, 10, 15, 20]),
    ]),
    suwak("T_zad", "Temperatura zadana T_zad [°C]", ZAKRES_T_ZAD, T_ZAD_DOMYSLNA,
          range(ZAKRES_T_ZAD[0], ZAKRES_T_ZAD[1] + 1, 5)),

    html.H3("Regulator"),
    dcc.RadioItems(id="struktura", value=STRUKTURA_DOMYSLNA, inline=True,
                   options=[{"label": "PI", "value": "PI"},
                            {"label": "PID", "value": "PID"}]),
    suwak("k_p", "Wzmocnienie k_p [W/K]", ZAKRES_K_P, nastawy_poczatkowe.k_p,
          [100, 1000, 2000, 3000, 4000, 5000]),
    suwak("T_i", "Czas zdwojenia T_i [s]", ZAKRES_T_I, nastawy_poczatkowe.T_i,
          [300, 1800, 3600, 5400, 7200]),
    html.Div(id="panel_T_d", children=[
        suwak("T_d", "Czas wyprzedzenia T_d [s]", ZAKRES_T_D, NASTAWY_DOMYSLNE["PID"].T_d,
              range(ZAKRES_T_D[0], ZAKRES_T_D[1] + 1, 60)),
    ]),
    html.Button("Przywróć nastawy domyślne", id="domyslne"),

    html.H3("Wyniki"),
    html.Div(id="wskazniki"),
    dcc.Graph(id="wykres"),
])


@app.callback(Output("panel_zuzycia", "style"), Input("scenariusz", "value"))
def pokaz_czas_zuzycia(klucz):
    """Pokazuje suwak czasu poboru wyłącznie dla scenariusza "Zużycie"."""
    return {"display": "block"} if klucz == "zuzycie" else {"display": "none"}


@app.callback(Output("panel_T_d", "style"), Input("struktura", "value"))
def pokaz_T_d(struktura):
    """Ukrywa suwak czasu wyprzedzenia dla regulatora PI."""
    return {"display": "block"} if struktura == "PID" else {"display": "none"}


@app.callback(
    Output("k_p", "value"),
    Output("T_i", "value"),
    Output("T_d", "value"),
    Input("domyslne", "n_clicks"),
    State("struktura", "value"),
    prevent_initial_call=True,
)
def przywroc_nastawy(_, struktura):
    """Ustawia nastawy domyślne dla wybranej struktury regulatora."""
    nastawy = NASTAWY_DOMYSLNE[struktura]
    return nastawy.k_p, nastawy.T_i, NASTAWY_DOMYSLNE["PID"].T_d


@app.callback(Output("opis_scenariusza", "children"),
              Input("scenariusz", "value"), Input("czas_zuzycia", "value"))
def opisz_scenariusz(klucz, czas_zuzycia):
    """Wyświetla opis scenariusza i listę poborów wody."""
    scen = utworz_scenariusz(klucz, czas_zuzycia)
    elementy = [html.P(scen.opis)]
    if scen.pobory:
        elementy.append(html.Ul([
            html.Li(f"t = {czas_tekst(p.start_s)}: {p.opis}, {czas_tekst(p.czas_s, True)}, "
                    f"{liczba(p.q_lmin, 0)} L/min ({liczba(p.objetosc_l)} L)")
            for p in scen.pobory
        ]))
    return elementy


def indeksy_wykresu(q: list) -> list:
    """Wybiera próbki do wykresu: co k-tą oraz wszystkie chwile zmiany przepływu.

    Przerzedzenie zmniejsza ilość danych dla długich symulacji, a zachowanie
    próbek na granicach poborów zapewnia poprawne położenie ich początku i końca.
    """
    krok = max(1, len(q) // MAKS_PUNKTOW_WYKRESU)
    indeksy = set(range(0, len(q), krok))
    indeksy.add(len(q) - 1)
    for i in range(1, len(q)):
        if q[i] != q[i - 1]:
            indeksy.update((i - 1, i))
    return sorted(indeksy)


def utworz_wykres(wynik, T_zad: float, czas_s: float):
    """Tworzy wykres temperatury, mocy grzałki i strumienia poboru wody (oś czasu w minutach)."""
    idx = indeksy_wykresu(wynik.q)
    t_min = [wynik.t[i] / 60.0 for i in idx]
    t_konc = czas_s / 60.0
    T = [wynik.T[i] for i in idx]
    u_kw = [wynik.u[i] / 1000.0 for i in idx]
    q_lmin = [wynik.q[i] * 60000.0 for i in idx]

    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.06,
                        row_heights=[0.5, 0.25, 0.25])
    fig.add_scatter(x=t_min, y=T, mode="lines", name="T — temperatura wody", row=1, col=1)
    fig.add_scatter(x=[0, t_konc], y=[T_zad, T_zad], name="T_zad — temperatura zadana",
                    mode="lines", line={"dash": "dash"}, row=1, col=1)
    fig.add_scatter(x=t_min, y=u_kw, name="u — moc grzałki", mode="lines", line_shape="hv",
                    row=2, col=1)
    fig.add_scatter(x=t_min, y=q_lmin, name="q — pobór ciepłej wody", mode="lines", line_shape="hv",
                    row=3, col=1)

    q_maks = max(q_lmin)
    # Zakres osi temperatury dobierany automatycznie, aby widoczne były także
    # niewielkie zmiany temperatury wywołane krótkimi poborami.
    fig.update_yaxes(title_text="T [°C]", row=1, col=1)
    fig.update_yaxes(title_text="u [kW]", range=[-0.1, PAR.P_max / 1000.0 * 1.1], row=2, col=1)
    fig.update_yaxes(title_text="q [L/min]", range=[-0.5, max(q_maks * 1.1, 1.0)], row=3, col=1)
    fig.update_xaxes(range=[0, t_konc])
    fig.update_xaxes(title_text="t [min]", row=3, col=1)
    fig.update_layout(height=750, separators=", ", margin={"t": 30},
                      legend={"orientation": "h", "y": 1.06})
    return fig


def lista_wskaznikow(wsk, scen, T_zad: float) -> html.Ul:
    """Tworzy listę wskaźników jakości regulacji."""
    if scen.pobory:
        opis_czasu = f"Czas powrotu do T_zad − {liczba(PASMO_K)} K po ostatnim poborze"
    else:
        opis_czasu = f"Czas nagrzewania do T_zad − {liczba(PASMO_K)} K"
    czas = "nie osiągnięto" if wsk.czas_powrotu_s is None else czas_tekst(wsk.czas_powrotu_s)

    pozycje = [
        f"Najniższa temperatura wody: {liczba(wsk.T_min)} °C",
        f"{opis_czasu}: {czas}",
        f"Przeregulowanie: {liczba(wsk.przeregulowanie, 2)} K",
        f"Uchyb na końcu symulacji: {liczba(wsk.uchyb_koncowy, 2)} K",
        f"Pobrana ciepła woda: {liczba(wsk.objetosc_l, 0)} L",
        f"Energia oddana przez grzałkę: {liczba(wsk.energia_kwh, 2)} kWh",
    ]
    elementy = [html.Ul([html.Li(p) for p in pozycje])]
    if wsk.przeregulowanie > 0.01:
        elementy.append(html.P(
            "Temperatura powyżej zadanej obniża się wyłącznie podczas poboru wody: "
            "grzałka nie może chłodzić, a straty ciepła do otoczenia są pominięte."))
    return html.Div(elementy)


@app.callback(
    Output("wykres", "figure"),
    Output("wskazniki", "children"),
    Input("scenariusz", "value"),
    Input("czas_zuzycia", "value"),
    Input("T_zad", "value"),
    Input("struktura", "value"),
    Input("k_p", "value"),
    Input("T_i", "value"),
    Input("T_d", "value"),
)
def aktualizuj(klucz, czas_zuzycia, T_zad, struktura, k_p, T_i, T_d):
    """Przeprowadza symulację dla bieżących ustawień i odświeża wyniki."""
    scen = utworz_scenariusz(klucz, czas_zuzycia)
    nastawy = Nastawy(k_p=k_p, T_i=T_i, T_d=T_d if struktura == "PID" else 0.0)
    wynik = symuluj(scen, T_zad, nastawy, PAR)
    wsk = oblicz_wskazniki(wynik, scen, T_zad)
    return utworz_wykres(wynik, T_zad, scen.czas_s), lista_wskaznikow(wsk, scen, T_zad)
