import contextlib
import io

from dash import Dash, html, dcc, Input, Output

# --- wartości z main.py (bez zmian w tamtym pliku) ---
# Import uruchamia main.py, więc wyciszamy jego print-y.
with contextlib.redirect_stdout(io.StringIO()):
    import main as m

T0_DOM = m.T[0]                         # temperatura początkowa wody [°C]
P_DOM, T_OT_DOM, M_DOM = m.P, m.T_ot, m.m
k, c, dt, N = m.k, m.c, m.dt, m.pointsNumber   # stałe, bez suwaków


def symulacja(masa, T0, T_ot, P):
    """Ta sama rekurencja co w main.py, ale dla parametrów z suwaków."""
    C = masa * c                        # pojemność cieplna wody [J/°C]
    T = [T0]
    for i in range(1, N):
        dTdt = (P - k * (T[i - 1] - T_ot)) / C
        T.append(T[i - 1] + dt * dTdt)
    t = [i * dt for i in range(N)]
    return t, T


def suwak(id_, opis, mn, mx, krok, wart, znaczniki):
    return html.Div([
        html.Label(opis),
        dcc.Slider(id=id_, min=mn, max=mx, step=krok, value=wart, marks=znaczniki,
                   tooltip={"placement": "bottom", "always_visible": True}),
    ], style={"marginBottom": "18px"})


app = Dash(__name__)

app.layout = html.Div([
    html.H3("Nagrzewanie wody grzałką"),
    suwak("masa", "m — masa wody [kg]", 0.5, 2.5, 0.01, M_DOM,
          {v: str(v) for v in (0.5, 1, 1.5, 2, 2.5)}),
    suwak("T0", "T₀ — temperatura początkowa wody [°C]", 20, 40, 0.1, T0_DOM,
          {v: str(v) for v in range(20, 41, 5)}),
    suwak("T_ot", "T_ot — temperatura otoczenia [°C]", 15, 30, 0.1, T_OT_DOM,
          {v: str(v) for v in range(15, 31, 5)}),
    suwak("P", "P — moc grzałki [W]", 500, 3000, 10, P_DOM,
          {v: str(v) for v in range(500, 3001, 500)}),
    html.Div(id="info", style={"margin": "12px 0"}),
    dcc.Graph(id="wykres", style={"height": "500px"}),
], style={"maxWidth": "900px", "margin": "auto", "fontFamily": "sans-serif"})


@app.callback(
    Output("wykres", "figure"),
    Output("info", "children"),
    Input("masa", "value"),
    Input("T0", "value"),
    Input("T_ot", "value"),
    Input("P", "value"),
)
def aktualizuj(masa, T0, T_ot, P):
    t, T = symulacja(masa, T0, T_ot, P)

    fig = {
        "data": [
            {"x": t, "y": T, "mode": "lines", "name": "T(t)"},
            {"x": [0, t[-1]], "y": [T_ot, T_ot], "mode": "lines", "name": "T_ot",
             "line": {"dash": "dot"}},
        ],
        "layout": {
            "xaxis": {"title": {"text": "t [s]"}, "range": [0, t[-1]]},
            "yaxis": {"title": {"text": "T [°C]"}},
            # 100 °C — model nie uwzględnia wrzenia, linia pokazuje, kiedy wynik traci sens
            "shapes": [{"type": "line", "xref": "paper", "x0": 0, "x1": 1,
                        "y0": 100, "y1": 100,
                        "line": {"dash": "dash", "color": "red", "width": 1}}],
            "margin": {"t": 20},
        },
    }

    info = f"T(10 min) = {T[-1]:.2f} °C,  przyrost = {T[-1] - T0:.2f} °C"
    if max(T) >= 100:
        t100 = next(ti for ti, Ti in zip(t, T) if Ti >= 100)
        info += f"  —  uwaga: 100 °C po {t100:.0f} s (model nie uwzględnia wrzenia)"
    return fig, info


if __name__ == "__main__":
    app.run(debug=True)
