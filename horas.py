"""Curva por horas: un modelo propio predice el ozono de cada hora de mañana en cada estación.

Aprende de la hora, el tiempo previsto para ESA hora, la atmósfera en altura, lo medido hoy hasta las 16 h y lo habitual de la
última semana. Después la curva se ajusta para que su punto más alto coincida con el máximo previsto.

    python horas.py        repite la evaluación (unos 2 minutos)
"""
import os
os.environ.setdefault("OMP_NUM_THREADS", "3")
import json, warnings
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor as HGB
import modelo as M

BASE = ["reg_o3_hoy", "reg_o3_med", "reg_o3_ayer", "reg_o3_3d", "reg_o3_7d", "NO2_manana", "NOX_manana", "CO_manana", "p_tmax", "p_rh", "p_sol",
        "p_nubes", "p_viento", "p_u", "p_v", "p_lluvia", "est_sen", "est_cos", "dia_sem", "o3_hoy", "o3_ayer", "o3_7d", "dif_reg", "lat", "lon", "alt"]
FUERA = {"dia", "estacion", "y"}
cols = lambda L: [k for k in L if k not in FUERA]

def tiempo(c):
    """Pronóstico de cada hora de mañana. La hora 1 de la red es el promedio de 0 a 1 h."""
    w = c.copy(); a = np.deg2rad(w.wind_direction_10m)
    w["h"], w["dia"] = w.time.dt.hour + 1, w.time.dt.normalize() - pd.Timedelta(days=1)
    w["hu"], w["hv"] = -w.wind_speed_10m * np.sin(a), -w.wind_speed_10m * np.cos(a)
    w = w.rename(columns=dict(temperature_2m="ht", relative_humidity_2m="hr", shortwave_radiation="hs", cloud_cover="hn", precipitation="hl"))
    w["hsa"], w["hla"] = w.groupby("dia").hs.cumsum(), w.groupby("dia").hl.cumsum()
    return w[["dia", "h", "ht", "hr", "hs", "hn", "hl", "hu", "hv", "hsa", "hla"]]

def tabla(t, c, pan):
    """24 filas por estación y día D: una por cada hora de D+1."""
    o = t[t.variable == "O3"]
    W = o.pivot_table(index=["estacion", "fecha"], columns="hora", values="valor").reindex(columns=range(1, 25)).astype("float32")
    P = pan.dropna(subset=["o3_hoy"])[["dia", "estacion"] + BASE + [k for k in pan if k.startswith("alt_")]]
    dia = lambda k: W.reindex(pd.MultiIndex.from_arrays([P.estacion, P.dia + pd.Timedelta(days=k)])).to_numpy()
    hoy = dia(0).copy(); hoy[:, M.CORTE_H:] = np.nan   # de hoy solo se conoce hasta las 16 h
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        semana = np.nanmean(np.stack([dia(-k) for k in range(1, 8)]), 0)
    L = P.loc[P.index.repeat(24)].reset_index(drop=True)
    L["h"] = np.tile(np.arange(1, 25), len(P))
    L["y"], L["ayer"], L["hoy"], L["semana"] = dia(1).ravel(), dia(-1).ravel(), hoy.ravel(), semana.ravel()
    L["ultima"] = np.repeat(hoy[:, M.CORTE_H - 1], 24)
    L = L.merge(tiempo(c), on=["dia", "h"], how="left")
    L[cols(L)] = L[cols(L)].astype("float32")
    return L

def ajustar(L):
    L = L.dropna(subset=["y"])
    return HGB(max_iter=400, learning_rate=0.08, max_leaf_nodes=31, min_samples_leaf=100, l2_regularization=5, max_features=0.5, random_state=0).fit(L[cols(L)], L.y)

def curvas(m, L):
    """Serie (estación, día) x hora con la predicción de cada hora."""
    v = L[["estacion", "dia", "h"]].assign(v=np.maximum(m.predict(L[cols(L)]), 0))
    return v.pivot(index=["estacion", "dia"], columns="h", values="v")

def al_maximo(C, pred):
    """Ajusta cada curva para que su hora más alta sea el máximo previsto. Las horas bajas casi no se tocan."""
    mx = C.max(axis=1); f = (pred.reindex(C.index) / mx).fillna(1)
    peso = C.div(mx, axis=0) ** 2
    return C.mul(1 + peso.mul(f - 1, axis=0))

def _pliegue(a):
    L, ini, fin = a
    return curvas(ajustar(L[L.dia < ini - pd.Timedelta(days=1)]), L[(L.dia >= ini) & (L.dia < fin)])

def evaluar(t, c, pan, P):
    """Horas de 2025 en adelante, cada trimestre con un modelo que solo vio el pasado."""
    L = tabla(t, c, pan)
    tr = pd.date_range("2025-01-01", L.dia.max() + pd.offsets.QuarterBegin(startingMonth=1), freq="QS")
    with ProcessPoolExecutor(4) as ex:
        C = pd.concat(ex.map(_pliegue, [(L[L.dia < b], a, b) for a, b in zip(tr[:-1], tr[1:])]))
    A = al_maximo(C, P.set_index(["estacion", "dia"]).pred)
    r = pd.concat([C.stack().rename("libre"), A.stack().rename("est")], axis=1).reset_index()
    o = t[t.variable == "O3"].set_index(["estacion", "fecha", "hora"]).valor; o = o[~o.index.duplicated()]
    en = lambda d: o.reindex(pd.MultiIndex.from_arrays([r.estacion, r.dia + pd.Timedelta(days=d), r.h])).to_numpy()
    r["real"], r["ayer"] = en(1), en(0)   # "ayer" es el día anterior completo: una ventaja que el modelo no tiene
    return r.dropna(subset=["real"])

def metricas(r):
    e = lambda q, k: float((q[k] - q.real).abs().mean())
    s = r.dropna(subset=["ayer"]); d = s[s.h.between(11, 20)]
    g = r.groupby(["estacion", "dia"]); q = r[g.real.transform("size") >= 20]; g = q.groupby(["estacion", "dia"])
    x = np.abs(q.loc[g.est.idxmax()].h.to_numpy() - q.loc[g.real.idxmax()].h.to_numpy())
    return dict(dias=int(r.dia.nunique()), todas=e(s, "est"), libre=e(s, "libre"), ayer=e(s, "ayer"), mae=e(d, "est"), mae_libre=e(d, "libre"), mae_ayer=e(d, "ayer"),
                pico=float(x.mean()), pico2=float((x <= 2).mean()))

def guardar(t, c, pan):
    s = metricas(evaluar(t, c, pan, pd.read_pickle(M.D / "evaluacion.pkl")[0]))
    (M.D / "horas_prueba.json").write_text(json.dumps(s))
    return s

if __name__ == "__main__":
    t, c = pd.read_pickle(M.D / "completo.pkl"), pd.read_pickle(M.D / "clima.pkl")
    print(json.dumps(guardar(t, c, M.variables(t, c)[0]), indent=1))
