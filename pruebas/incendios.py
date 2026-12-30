"""Incendios activos cerca del valle, vistos por los satélites VIIRS (producto diario HMS de NOAA).

Se probó si ayudaban a predecir los picos de ozono y NO mejoran, así que el modelo no los usa.
Solo se guardan recuentos por día en datos/incendios.csv, y se usan hasta el día ANTERIOR, porque el
archivo de hoy todavía está incompleto a las 17 h.

    python pruebas/incendios.py    repite la comparación, con 2023 y 2024 (unos 3 minutos)
"""
import io
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, pandas as pd, requests
from requests.adapters import HTTPAdapter

F = Path(__file__).parents[1] / "datos" / "incendios.csv"
BASE = "https://satepsanone.nesdis.noaa.gov/pub/FIRE/web/HMS/Fire_Points/Text"
LAT, LON = 19.40, -99.15
COLS = ["f100", "f250", "potencia"]   # focos a menos de 100 y 250 km, y potencia (MW) a menos de 250 km

def _dia(s, d):
    try:
        r = s.get(f"{BASE}/{d:%Y/%m}/hms_fire{d:%Y%m%d}.txt", timeout=60)
        if r.status_code == 404:
            return None
        r.raise_for_status()
    except requests.RequestException:
        return None
    L = r.text.splitlines(); L = [x for x in L[1:] if "VIIRS" in x and x.lstrip().startswith(("-96", "-97", "-98", "-99", "-100", "-101", "-102"))]
    if not L:
        return {"dia": f"{d:%Y-%m-%d}", **dict.fromkeys(COLS, 0)}
    t = pd.read_csv(io.StringIO("\n".join(L)), header=None, usecols=[0, 1, 7], names=["lon", "lat", "a", "b", "c", "m", "e", "frp"], skipinitialspace=True)
    km = np.hypot((t.lon - LON) * 105, (t.lat - LAT) * 110.6)
    return {"dia": f"{d:%Y-%m-%d}", "f100": int((km < 100).sum()), "f250": int((km < 250).sum()), "potencia": round(float(t.frp[(km < 250) & (t.frp > 0)].sum()), 1)}

def actualizar(hoy, inicio="2021-03-25", hilos=8):
    """Añade los días cerrados que falten (hasta ayer)."""
    t = pd.read_csv(F, parse_dates=["dia"]) if F.exists() else pd.DataFrame(columns=["dia"] + COLS)
    ayer = pd.Timestamp(hoy) - pd.Timedelta(days=1)
    ya = set(pd.to_datetime(t.dia)); faltan = [d for d in pd.date_range(inicio, ayer) if d not in ya]
    if len(ya) > 100:
        faltan = [d for d in faltan if d > ayer - pd.Timedelta(days=60)]
    if faltan:
        s = requests.Session(); s.mount("https://", HTTPAdapter(pool_maxsize=hilos, max_retries=3))
        with ThreadPoolExecutor(hilos) as ex:
            n = pd.DataFrame([f for f in ex.map(lambda d: _dia(s, d), faltan) if f])
        if len(n):
            n["dia"] = pd.to_datetime(n.dia); t = pd.concat([t, n]) if len(t) else n
            t = t.sort_values("dia"); t.to_csv(F, index=False, lineterminator="\n")
    return t.set_index("dia").reindex(columns=COLS)

if __name__ == "__main__":
    import sys; sys.path.insert(0, str(Path(__file__).parents[1]))
    import modelo as M
    r = M.variables(pd.read_pickle(M.D / "completo.pkl"), pd.read_pickle(M.D / "clima.pkl"))[1]
    i = np.log1p(pd.read_csv(F, parse_dates=["dia"]).set_index("dia").asfreq("D"))
    con = r.join(i.shift(1).add_prefix("inc_"), on="dia").join(i.shift(1).rolling(3, 1).mean().add_prefix("inc3_"), on="dia")
    for n, R in (("sin incendios", r), ("con incendios", con)):
        e = []
        for a in pd.date_range("2023-01-01", "2024-10-01", freq="QS"):
            tr = R[R.dia < a - pd.Timedelta(days=1)].dropna(subset=["y", "reg_o3_hoy"])
            te = R[(R.dia >= a) & (R.dia < a + pd.DateOffset(months=3))].dropna(subset=["y", "reg_o3_hoy"]); k = M.cols(R)
            arb = [M.HGB(learning_rate=0.04, max_iter=200, max_leaf_nodes=8, min_samples_leaf=25, l2_regularization=5, max_features=0.5, random_state=s)
                   .fit(tr[k], tr.y, sample_weight=M.peso(tr.y, 110)).predict(te[k]) for s in range(8)]
            e.append(pd.DataFrame(dict(y=te.y, e=(np.mean(arb, 0) + M.lineal().fit(tr[k], tr.y).predict(te[k])) / 2 - te.y)))
        e = pd.concat(e); alto = e[e.y > M.ALTO]
        print(f"{n}: error medio {e.e.abs().mean():.2f} ppb; en días de más de {M.ALTO}: {alto.e.abs().mean():.2f}")
