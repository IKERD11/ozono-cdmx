"""Partículas PM2.5: predice el promedio de 24 horas de mañana en cada estación que las mide.

    python particulas.py   repite la evaluación
"""
import os
os.environ.setdefault("OMP_NUM_THREADS", "3")
import json
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd
import modelo as M

CORTES = [15, 25, 79, 130]   # NOM-172-SEMARNAT-2023, tabla 5, intervalos vigentes desde enero de 2026 (µg/m³)
FUERA = {"dia", "y", "estacion"}
cols = lambda Z: [k for k in Z if k not in FUERA]
nivel = lambda v: np.digitize(np.round(v), CORTES, right=True)

def variables(t, c, reg):
    """Una fila por estación y día D (lo medido hasta las 16 h), con objetivo en el promedio de D+1."""
    P = t[(t.variable == "PM25") & t.valor.between(0, 500)]
    P = P.assign(ts=P.fecha + pd.to_timedelta(P.hora, "h"))
    X = P.pivot_table(index="ts", columns="estacion", values="valor").asfreq("h")
    g = P.groupby(["estacion", "fecha"]).valor.agg(["mean", "size"])
    D = g["mean"][g["size"] >= 18].unstack(0)   # días con al menos 18 horas medidas
    est = pd.read_csv(M.D / "estaciones.csv").drop_duplicates("station_code").set_index("station_code")
    dias = pd.DatetimeIndex(sorted(reg.dia)); h16 = dias + pd.Timedelta(hours=M.CORTE_H)
    m24, m6 = X.rolling(24, min_periods=14).mean(), X.rolling(6, min_periods=3).mean()
    G = reg.drop(columns=["y", "persistencia"]).set_index("dia")
    G["red24"], G["red6"], G["redmax"] = m24.mean(axis=1).reindex(h16).values, m6.mean(axis=1).reindex(h16).values, m24.max(axis=1).reindex(h16).values
    red = D.mean(axis=1).reindex(dias)
    for k in (1, 2, 6):
        G[f"red_{k}d"] = red.shift(k)
    G["red_7d"] = red.shift(1).rolling(7, 2).mean()
    w = c.assign(dia=c.time.dt.normalize() - pd.Timedelta(days=1)); h = w.time.dt.hour; q = w.groupby("dia")
    G["w_viento"], G["w_lluvia"], G["w_rh"], G["w_tmin"] = q.wind_speed_10m.mean(), q.precipitation.sum(min_count=1), q.relative_humidity_2m.mean(), q.temperature_2m.min()
    G["w_vnoche"] = w[h <= 8].groupby("dia").wind_speed_10m.mean()
    z = []
    for e in X:
        if e not in est.index:
            continue
        f, d = G.copy(), D[e].reindex(dias) if e in D else pd.Series(np.nan, dias)
        f["p24"], f["p6"] = m24[e].reindex(h16).values, m6[e].reindex(h16).values
        f["p_ayer"], f["p_7d"] = d.shift(1), d.shift(1).rolling(7, 2).mean()
        f["lat"], f["lon"], f["alt"] = est.loc[e, ["lat", "lon", "altitude"]].astype(float)
        f["y"], f["estacion"] = d.shift(-1), e
        z.append(f)
    return pd.concat(z).rename_axis("dia").reset_index().dropna(subset=["p24"])

def ajustar(Z):
    Z = Z.dropna(subset=["y"]); X = Z[cols(Z)]
    return {"pred": M.hgb().fit(X, Z.y), "q10": M.hgb(loss="quantile", quantile=.1).fit(X, Z.y), "q90": M.hgb(loss="quantile", quantile=.9).fit(X, Z.y)}

def aplicar(m, Z):
    return Z[["dia", "estacion", "y", "p24"]].assign(**{k: np.maximum(v.predict(Z[cols(Z)]), 0) for k, v in m.items()})

def _pliegue(a):
    Z, ini, fin = a
    return aplicar(ajustar(Z[Z.dia < ini - pd.Timedelta(days=1)]), Z[(Z.dia >= ini) & (Z.dia < fin)])

def evaluar(Z):
    """2024 solo calibra el rango; se puntúa de 2025 en adelante."""
    tr = pd.date_range("2024-01-01", Z.dia.max() + pd.offsets.QuarterBegin(startingMonth=1), freq="QS")
    with ProcessPoolExecutor(4) as ex:
        r = list(ex.map(_pliegue, [(Z[Z.dia < b], a, b) for a, b in zip(tr[:-1], tr[1:])]))
    q = []
    for i in range(4, len(r)):
        k = M.ajuste_conformal(pd.concat(r[:i])); q.append(r[i].assign(q10=r[i].q10 - k, q90=r[i].q90 + k))
    return pd.concat(q), M.ajuste_conformal(pd.concat(r))

def metricas(r):
    r = r.dropna(subset=["y"]); a, p, h = nivel(r.y), nivel(r.pred), nivel(r.p24); mala = a >= 2
    return dict(n=len(r), dias=int(r.dia.nunique()), mae=float((r.pred - r.y).abs().mean()), mae_hoy=float((r.p24 - r.y).abs().mean()),
                cobertura=float(r.y.between(r.q10, r.q90).mean()), acierto=float((a == p).mean()), acierto_hoy=float((a == h).mean()),
                malos=int(mala.sum()), malos_vistos=int((mala & (p >= 2)).sum()), malos_falsos=int((~mala & (p >= 2)).sum()), malos_vistos_hoy=int((mala & (h >= 2)).sum()), malos_falsos_hoy=int((~mala & (h >= 2)).sum()))

def guardar(Z):
    r, k = evaluar(Z); s = dict(metricas(r), ajuste=k)
    (M.D / "pm25_prueba.json").write_text(json.dumps(s))
    return s

if __name__ == "__main__":
    t, c = pd.read_pickle(M.D / "completo.pkl"), pd.read_pickle(M.D / "clima.pkl")
    print(json.dumps(guardar(variables(t, c, M.variables(t, c)[1])), indent=1))
