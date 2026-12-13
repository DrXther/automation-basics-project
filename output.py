from dash import Dash, html, dcc, Input, Output

import main as m  # model nagrzewania wody i regulator PI


def suwak(id_, opis, mn, mx, krok, wart, znaczniki):
    return html.Div([
        html.Label(opis),
        dcc.Slider(id=id_, min=mn, max=mx, step=krok, value=wart, marks=znaczniki,
                   tooltip={"placement": "bottom", "always_visible": True}),
    ], style={"marginBottom": "18px"})


app = Dash(__name__)

app.layout = html.Div([
    html.H3("Nagrzewanie wody — sterowanie ręczne / regulator PI"),
    dcc.RadioItems(id="tryb", value=m.tryb, inline=True,
                   options=[{"label": " ręczny  ", "value": "reczny"},
                            {"label": " automatyczny (PI)", "value": "auto"}],
                   style={"marginBottom": "18px"}),

    # parametry obiektu — w obu trybach
    suwak("masa", "m — masa wody [kg]", 0.5, 2.5, 0.01, m.m,
          {v: str(v) for v in (0.5, 1, 1.5, 2, 2.5)}),
    suwak("T0", "T₀ — temperatura początkowa wody [°C]", 20, 40, 0.1, m.T[0],
          {v: str(v) for v in range(20, 41, 5)}),
    suwak("T_ot", "T_ot — temperatura otoczenia [°C]", 15, 30, 0.1, m.T_ot,
          {v: str(v) for v in range(15, 31, 5)}),
    suwak("P", "P — moc grzałki [W] (ręczny: moc stała, automatyczny: moc maksymalna)",
          500, 3000, 10, m.P, {v: str(v) for v in range(500, 3001, 500)}),

    # nastawy regulatora — tylko w trybie automatycznym
    html.Div(id="panel_auto", children=[
        html.Hr(),
        suwak("T_zad", "T* — temperatura zadana [°C]", 20, 95, 0.5, m.T_zad,
              {v: str(v) for v in range(20, 96, 15)}),
        suwak("k_p", "k_p — wzmocnienie regulatora [W/°C]", 10, 1000, 1, m.k_p,
              {v: str(v) for v in (10, 250, 500, 750, 1000)}),
        suwak("T_i", "T_i — czas zdwojenia [s]", 10, 1000, 1, m.T_i,
              {v: str(v) for v in (10, 250, 500, 750, 1000)}),
    ]),

    html.Div(id="info", style={"margin": "12px 0"}),
    dcc.Graph(id="wykres", style={"height": "650px"}),
], style={"maxWidth": "900px", "margin": "auto", "fontFamily": "sans-serif"})


@app.callback(Output("panel_auto", "style"), Input("tryb", "value"))
def pokaz_panel(tryb):
    return {"display": "block"} if tryb == "auto" else {"display": "none"}


@app.callback(
    Output("wykres", "figure"),
    Output("info", "children"),
    Input("tryb", "value"),
    Input("masa", "value"),
    Input("T0", "value"),
    Input("T_ot", "value"),
    Input("P", "value"),
    Input("T_zad", "value"),
    Input("k_p", "value"),
    Input("T_i", "value"),
)
def aktualizuj(tryb, masa, T0, T_ot, P, T_zad, k_p, T_i):
    t, T, e, u = m.symulacja(tryb, masa, T0, T_ot, P, T_zad, k_p, T_i)

    dane = [
        {"x": t, "y": T, "mode": "lines", "name": "T(t)"},
        {"x": [0, t[-1]], "y": [T_ot, T_ot], "mode": "lines", "name": "T_ot",
         "line": {"dash": "dot", "color": "gray"}},
    ]
    if tryb == "auto":
        dane.append({"x": [0, t[-1]], "y": [T_zad, T_zad], "mode": "lines", "name": "T*",
                     "line": {"dash": "dot"}})
    dane.append({"x": t, "y": u, "mode": "lines", "name": "u(t) — moc grzałki",
                 "xaxis": "x2", "yaxis": "y2"})

    fig = {
        "data": dane,
        "layout": {
            "grid": {"rows": 2, "columns": 1, "pattern": "independent"},
            "xaxis": {"range": [0, t[-1]], "matches": "x2", "showticklabels": False},
            "yaxis": {"title": {"text": "T [°C]"}, "domain": [0.4, 1]},
            "xaxis2": {"title": {"text": "t [s]"}, "range": [0, t[-1]]},
            "yaxis2": {"title": {"text": "u [W]"}, "range": [-100, 3100], "domain": [0, 0.32]},
            # 100 °C — model nie uwzględnia wrzenia, linia pokazuje, kiedy wynik traci sens
            "shapes": [{"type": "line", "xref": "paper", "yref": "y", "x0": 0, "x1": 1,
                        "y0": 100, "y1": 100,
                        "line": {"dash": "dash", "color": "red", "width": 1}}],
            "margin": {"t": 20},
        },
    }

    if tryb == "auto":
        info = f"T(10 min) = {T[-1]:.2f} °C,  uchyb końcowy = {e[-1]:.2f} °C,  "
        if T0 < T_zad:
            info += f"przeregulowanie = {max(max(T) - T_zad, 0):.2f} °C"
        else:  # woda startuje powyżej T* — grzałka nie chłodzi, czeka na stygnięcie
            info += "start powyżej T* (woda może tylko stygnąć)"
    else:
        info = f"T(10 min) = {T[-1]:.2f} °C,  przyrost = {T[-1] - T0:.2f} °C"
    if max(T) >= 100:
        t100 = next(ti for ti, Ti in zip(t, T) if Ti >= 100)
        info += f"  —  uwaga: 100 °C po {t100:.0f} s (model nie uwzględnia wrzenia)"
    return fig, info


if __name__ == "__main__":
    app.run(debug=True)
