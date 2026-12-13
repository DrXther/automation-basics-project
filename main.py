"""Punkt wejścia projektu: uruchamia aplikację Dash (domyślnie http://127.0.0.1:8050)."""

from interfejs import app

if __name__ == "__main__":
    app.run(debug=True)
