"""Pronóstico del tiempo (modelo GFS, vía Open-Meteo) para el centro del Valle de México.

Para no hacer trampa, desde 2024 se usa el pronóstico emitido UN DÍA ANTES de cada hora.
Antes de esa fecha no existe ese archivo y se usa el pronóstico de corto plazo, solo para entrenar.
"""
from pathlib import Path
import time
import pandas as pd, requests

LAT, LON = 19.40, -99.15
VARS = ["temperature_2m", "relative_humidity_2m", "shortwave_radiation", "cloud_cover",
        "wind_speed_10m", "wind_direction_10m", "precipitation"]
CORTE = pd.Timestamp("2024-03-01")

def _pedir(url, ini, fin, sufijo=""):
    p = dict(latitude=LAT, longitude=LON, start_date=f"{ini:%Y-%m-%d}", end_date=f"{fin:%Y-%m-%d}",
             hourly=",".join(v + sufijo for v in VARS), timezone="Etc/GMT+6",
             wind_speed_unit="ms", models="gfs_seamless")
    for intento in range(3):
        r = requests.get(url, params=p, timeout=90)
        if r.ok:
            break
        time.sleep(3 * (intento + 1))
    r.raise_for_status()
    t = pd.DataFrame(r.json()["hourly"])
    t.columns = [c.replace(sufijo, "") if sufijo else c for c in t.columns]
    t["time"] = pd.to_datetime(t["time"])
    return t

def descargar(ini, fin):
    """Serie horaria [ini, fin]; las horas son fijas UTC-6, como en la red de monitoreo."""
    ini, fin = pd.Timestamp(ini), pd.Timestamp(fin)
    partes = []
    if ini < CORTE:
        partes.append(_pedir("https://historical-forecast-api.open-meteo.com/v1/forecast", ini, min(fin, CORTE - pd.Timedelta(days=1))))
    if fin >= CORTE:
        partes.append(_pedir("https://previous-runs-api.open-meteo.com/v1/forecast", max(ini, CORTE), fin, "_previous_day1"))
    return pd.concat(partes, ignore_index=True)

if __name__ == "__main__":
    t = descargar("2021-04-01", pd.Timestamp.now().normalize() + pd.Timedelta(days=1))
    t.to_pickle(Path(__file__).parent / "datos" / "clima.pkl")
    print(t.isna().groupby(t.time.dt.to_period("Q")).mean().round(2).to_string()); print(t.tail(3).to_string())
