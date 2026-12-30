"""Atmósfera en altura prevista para mañana: capa de mezcla, ventilación, viento y temperatura a 700 y 500 hPa.

Se lee el pronóstico GFS de NOAA emitido a las 12 UTC (6 h) del propio día, tal como se publicó, así que
la evaluación usa lo mismo que habría a las 17 h. El histórico ya resumido está en datos/altura.csv.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, pandas as pd, requests
from requests.adapters import HTTPAdapter

F = Path(__file__).parent / "datos" / "altura.csv"
BASE = "https://noaa-gfs-bdp-pds.s3.amazonaws.com"
LAT, LON = 19.40, -99.15
# plazo en horas: 30 = 12 h de mañana, 33 = 15 h de mañana
CAMPOS = {30: {"capa_12": ":HPBL:surface:", "ventila": ":VRATE:planetary boundary layer:", "t700": ":TMP:700 mb:",
               "u700": ":UGRD:700 mb:", "v700": ":VGRD:700 mb:", "z500": ":HGT:500 mb:", "u500": ":UGRD:500 mb:", "v500": ":VGRD:500 mb:"},
          33: {"capa_15": ":HPBL:surface:"}}
COLS = [k for c in CAMPOS.values() for k in c]

def valor(b):
    """Interpola un campo GRIB2 mundial de 1° en el centro de la ciudad."""
    import eccodes
    g = eccodes.codes_new_from_message(b)
    v = eccodes.codes_get_values(g).reshape(181, 360); eccodes.codes_release(g)
    y, x = 90 - LAT, LON % 360
    j, i = int(y), int(x); a, c = y - j, x - i
    return float(v[j, i] * (1 - a) * (1 - c) + v[j, i + 1] * (1 - a) * c + v[j + 1, i] * a * (1 - c) + v[j + 1, i + 1] * a * c)

def _dia(s, d):
    fila = {"dia": f"{d:%Y-%m-%d}"}
    try:
        for h, campos in CAMPOS.items():
            u = f"{BASE}/gfs.{d:%Y%m%d}/12/atmos/gfs.t12z.pgrb2.1p00.f{h:03d}"
            r = s.get(u + ".idx", timeout=30)
            if r.status_code == 404:
                return None
            r.raise_for_status(); L = r.text.splitlines()
            for k, m in campos.items():
                n = next((i for i, x in enumerate(L) if m in x), None)
                if n is None:
                    continue
                ini, fin = int(L[n].split(":")[1]), int(L[n + 1].split(":")[1]) - 1
                q = s.get(u, headers={"Range": f"bytes={ini}-{fin}"}, timeout=30); q.raise_for_status()
                fila[k] = round(valor(q.content), 2)
    except requests.RequestException:
        return None
    return fila

def actualizar(hoy, inicio="2021-03-31", hilos=16):
    """Añade los días que falten. Los que no se puedan leer quedan sin dato y se reintentan otro día."""
    t = pd.read_csv(F, parse_dates=["dia"]) if F.exists() else pd.DataFrame(columns=["dia"] + COLS)
    ya = set(pd.to_datetime(t.dia)); faltan = [d for d in pd.date_range(inicio, hoy) if d not in ya]
    if len(ya) > 100:   # en el uso diario no insiste con huecos antiguos
        faltan = [d for d in faltan if d > pd.Timestamp(hoy) - pd.Timedelta(days=60)]
    if faltan:
        s = requests.Session(); s.mount("https://", HTTPAdapter(pool_maxsize=hilos, max_retries=3))
        with ThreadPoolExecutor(hilos) as ex:
            n = pd.DataFrame([f for f in ex.map(lambda d: _dia(s, d), faltan) if f])
        if len(n):
            n["dia"] = pd.to_datetime(n.dia); t = pd.concat([t, n]) if len(t) else n
            t = t.sort_values("dia"); t.to_csv(F, index=False, lineterminator="\n")
    return t.set_index("dia")[COLS]

def variables(dias, tmax):
    """Variables del día D: lo previsto para D+1. tmax es la temperatura máxima prevista en la ciudad (°C)."""
    t = pd.read_csv(F, parse_dates=["dia"]).set_index("dia")[COLS].reindex(dias)
    t["vel700"], t["vel500"] = np.hypot(t.u700, t.v700), np.hypot(t.u500, t.v500)
    t["estab"], t["dz500"] = t.t700 - 273.15 - tmax, t.z500.diff()   # aire más estable: menos mezcla
    return t.add_prefix("alt_")
