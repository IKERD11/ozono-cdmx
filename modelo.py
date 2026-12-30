"""Predice el ozono máximo de mañana por estación y la probabilidad de superar 135 y 154 ppb.

La predicción se emite con lo medido hasta las 16 h de hoy. La evaluación siempre entrena
con el pasado y prueba con el trimestre siguiente.
"""
import os
os.environ.setdefault("OMP_NUM_THREADS", "2")
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor as HGB
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, RidgeCV
from sklearn.metrics import average_precision_score, brier_score_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import altura

D = Path(__file__).parent / "datos"
CORTE_H, ALTO, UMBRAL = 16, 135, 154   # ppb: día de ozono alto / nivel de contingencia
FESTIVOS = {(1, 1), (5, 1), (9, 16), (12, 12), (12, 25)}

def variables(t, c):
    """Una fila por estación y día D, con objetivo en D+1."""
    est = pd.read_csv(D / "estaciones.csv").drop_duplicates("station_code").set_index("station_code")
    o = t[t.variable == "O3"]
    tarde = o[o.hora.between(12, 19)].groupby(["estacion", "fecha"]).valor.size()
    maximo = o.groupby(["estacion", "fecha"]).valor.max()
    maximo = maximo[tarde.reindex(maximo.index).fillna(0) >= 6]   # días con la tarde bien medida
    region = o.groupby("fecha").valor.max()
    n_reg = o[o.hora.between(12, 19)].groupby("fecha").size()
    region = region[n_reg.reindex(region.index).fillna(0) >= 60]
    dias = pd.date_range(t.fecha.min(), t.fecha.max())

    hoy = t[t.hora <= CORTE_H]
    oh = hoy[hoy.variable == "O3"]
    g = pd.DataFrame(index=dias)
    rmax = oh.groupby("fecha").valor.max().reindex(dias)
    g["reg_o3_hoy"], g["reg_o3_med"] = rmax, oh[oh.hora >= 11].groupby("fecha").valor.mean().reindex(dias)
    completo = region.reindex(dias)
    g["reg_o3_ayer"], g["reg_o3_3d"], g["reg_o3_7d"] = completo.shift(1), completo.shift(1).rolling(3, 1).mean(), completo.shift(1).rolling(7, 2).mean()
    for v in ["NO2", "NOX", "CO", "PM25"]:
        s = hoy[(hoy.variable == v) & hoy.hora.between(6, 10)].groupby("fecha").valor.mean().reindex(dias)
        g[f"{v}_manana"] = s
    for v in ["TMP", "RH", "WSP"]:
        g[f"{v}_tarde"] = hoy[(hoy.variable == v) & (hoy.hora >= 11)].groupby("fecha").valor.mean().reindex(dias)

    w = c.copy(); w["dia"] = w.time.dt.normalize(); w["h"] = w.time.dt.hour
    a = np.deg2rad(w.wind_direction_10m); w["u"], w["v"] = -w.wind_speed_10m * np.sin(a), -w.wind_speed_10m * np.cos(a)
    q = w[w.h.between(9, 16)].groupby("dia")
    p = pd.DataFrame({"p_tmax": q.temperature_2m.max(), "p_rh": q.relative_humidity_2m.mean(), "p_sol": q.shortwave_radiation.mean(),
                      "p_nubes": q.cloud_cover.mean(), "p_viento": q.wind_speed_10m.mean(), "p_u": q.u.mean(), "p_v": q.v.mean(),
                      "p_lluvia": q.precipitation.sum(min_count=1)}).reindex(dias.union([dias[-1] + pd.Timedelta(days=1)]))
    man = p.shift(-1).reindex(dias)
    g = g.join(man).join((man - p.reindex(dias))[["p_tmax", "p_sol", "p_viento"]].add_suffix("_cambio"))
    g = g.join(altura.variables(dias, g.p_tmax))
    m = dias + pd.Timedelta(days=1)
    ang = 2 * np.pi * m.dayofyear / 365.25
    g["est_sen"], g["est_cos"], g["dia_sem"] = np.sin(ang), np.cos(ang), m.dayofweek
    g["festivo"] = [int((x.month, x.day) in FESTIVOS) for x in m]

    reg = g.copy(); reg["y"] = completo.shift(-1); reg["persistencia"] = rmax
    piezas = []
    eh = oh.groupby(["estacion", "fecha"]).valor.max()
    n_hoy = oh[oh.hora >= 11].groupby(["estacion", "fecha"]).size()
    eh = eh[n_hoy.reindex(eh.index).fillna(0) >= 3]   # al menos 3 lecturas entre las 11 y las 16 h
    for e in maximo.index.get_level_values(0).unique():
        if e not in est.index:
            continue
        f = g.copy(); s = maximo[e].reindex(dias)
        f["o3_hoy"] = eh[e].reindex(dias)
        f["o3_ayer"], f["o3_7d"] = s.shift(1), s.shift(1).rolling(7, 2).mean()
        f["dif_reg"] = f.o3_hoy - f.reg_o3_hoy
        f["lat"], f["lon"], f["alt"] = est.loc[e, ["lat", "lon", "altitude"]].astype(float)
        f["y"], f["estacion"] = s.shift(-1), e
        piezas.append(f)
    pan = pd.concat(piezas).rename_axis("dia").reset_index()
    return pan[pan.dia >= "2021-04-01"], reg.rename_axis("dia").reset_index().query("dia >= '2021-04-01'")

FUERA = {"dia", "y", "estacion", "persistencia"}
cols = lambda t: [c for c in t.columns if c not in FUERA]
def hgb(**k):
    return HGB(learning_rate=0.05, max_iter=300, max_leaf_nodes=15, min_samples_leaf=40, l2_regularization=5, random_state=0, **k)

def lineal():
    return make_pipeline(SimpleImputer(), StandardScaler(), RidgeCV(np.logspace(0, 4, 9)))

def peso(y, desde):
    """Los días altos son pocos: cuentan hasta 7 veces más para que el modelo no se quede corto en los picos."""
    return 1 + 3 * np.clip((y - desde) / 30, 0, 2)

def con_estacion(P):
    """Añade una columna por estación para el modelo lineal."""
    return P[cols(P)].join(pd.get_dummies(P.estacion, dtype=float))

def ajustar(pan, reg):
    P, R = pan.dropna(subset=["y", "o3_hoy"]), reg.dropna(subset=["y", "reg_o3_hoy"])
    m = {"media": hgb().fit(P[cols(P)], P.y, sample_weight=peso(P.y, 90)), "lineal": lineal().fit(con_estacion(P), P.y)}
    for q in (0.1, 0.9):
        m[q] = hgb(loss="quantile", quantile=q).fit(P[cols(P)], P.y)
    m["region"] = [HGB(learning_rate=0.04, max_iter=200, max_leaf_nodes=8, min_samples_leaf=25, l2_regularization=5,
                       max_features=0.5, random_state=s).fit(R[cols(R)], R.y, sample_weight=peso(R.y, 110)) for s in range(8)]
    m["region_lineal"] = lineal().fit(R[cols(R)], R.y)
    return m

def aplicar(m, pan, reg):
    P, R = pan.dropna(subset=["o3_hoy"]).copy(), reg.dropna(subset=["reg_o3_hoy"]).copy()
    if len(P):
        X = con_estacion(P).reindex(columns=m["lineal"].feature_names_in_, fill_value=0)
        a, q10, q90 = (m[k].predict(P[cols(pan)]) for k in ("media", 0.1, 0.9))
        P["pred"], P["q10"], P["q90"] = (a + m["lineal"].predict(X)) / 2, q10, q90
    if len(R):
        X = R[cols(reg)]
        R["pred"] = (np.mean([x.predict(X) for x in m["region"]], 0) + m["region_lineal"].predict(X)) / 2
    return P[["dia", "estacion", "y", "o3_hoy", "pred", "q10", "q90"]], R[["dia", "y", "persistencia", "pred"]]

def _pliegue(a):
    pan, reg, ini, fin = a
    # el objetivo de D es D+1: se entrena solo con días cuyo resultado ya se conocía
    corte = ini - pd.Timedelta(days=1)
    m = ajustar(pan[pan.dia < corte], reg[reg.dia < corte])
    P, R = aplicar(m, pan[(pan.dia >= ini) & (pan.dia < fin)], reg[(reg.dia >= ini) & (reg.dia < fin)])
    hist = pan[pan.dia < corte].dropna(subset=["y"])
    clim = hist.groupby(["estacion", (hist.dia + pd.Timedelta(days=1)).dt.month]).y.mean()
    P["clima"] = [clim.get(k, np.nan) for k in zip(P.estacion, (P.dia + pd.Timedelta(days=1)).dt.month)]
    return P, R

def _x(R):
    return (R[["pred", "persistencia"]].to_numpy() - 120) / 15

def _pers(R):
    return _x(R)[:, 1:]

def probabilidad(tr, te, umbral, x=_x):
    """Aprende de predicciones pasadas con qué frecuencia se superó el umbral."""
    tr = tr.dropna(subset=["y"])
    return LogisticRegression().fit(x(tr), tr.y > umbral).predict_proba(x(te))[:, 1]

def ajuste_conformal(P):
    """Cuánto hay que ensanchar el intervalo para que contenga el 80 % de los casos."""
    P = P.dropna(subset=["y"])
    return float(np.quantile(np.maximum(P.q10 - P.y, P.y - P.q90), 0.8))

def evaluar(pan, reg):
    tr = pd.date_range("2024-01-01", pan.dia.max() + pd.offsets.QuarterBegin(startingMonth=1), freq="QS")
    with ProcessPoolExecutor(4) as ex:
        r = list(ex.map(_pliegue, [(pan, reg, a, b) for a, b in zip(tr[:-1], tr[1:])]))
    Ps, Rs = [], []
    for i, (P, R) in enumerate(r):
        if i >= 4:   # 2024 solo calibra; se puntúa de 2025 en adelante
            pP, pR = pd.concat([x[0] for x in r[:i]]), pd.concat([x[1] for x in r[:i]])
            k = ajuste_conformal(pP); P["q10"], P["q90"] = P.q10 - k, P.q90 + k
            R = R.copy()
            for u in (ALTO, UMBRAL):
                R[f"p{u}"], R[f"pers{u}"] = probabilidad(pR, R, u), probabilidad(pR, R, u, _pers)
            Ps.append(P); Rs.append(R)
    todo_P, todo_R = pd.concat([x[0] for x in r]), pd.concat([x[1] for x in r])
    return pd.concat(Ps), pd.concat(Rs), todo_P, todo_R

def metricas(P, R):
    P, R = P.dropna(subset=["y", "clima"]), R.dropna(subset=["y"])
    mae = lambda a, b: float((a - b).abs().mean())
    s = {"desde": str(P.dia.min().date()), "hasta": str(P.dia.max().date()), "n": len(P), "dias": len(R),
         "mae": mae(P.y, P.pred), "mae_hoy": mae(P.y, P.o3_hoy), "mae_clima": mae(P.y, P.clima),
         "cobertura": float(((P.y >= P.q10) & (P.y <= P.q90)).mean()), "ancho": float((P.q90 - P.q10).mean()),
         "mae_reg": mae(R.y, R.pred), "mae_reg_hoy": mae(R.y, R.persistencia)}
    for u in (ALTO, UMBRAL):
        ev, p = R.y > u, R[f"p{u}"]
        d = {"eventos": int(ev.sum()), "brier": float(brier_score_loss(ev, p)), "brier_simple": float(brier_score_loss(ev, R[f"pers{u}"])),
             "ap": float(average_precision_score(ev, p)), "ap_simple": float(average_precision_score(ev, R[f"pers{u}"])), "avisos": {}}
        for c in (0.1, 0.3, 0.5):
            d["avisos"][str(c)] = {"avisos": int((p >= c).sum()), "aciertos": int(((p >= c) & ev).sum())}
        cajas = pd.cut(p, [0, .05, .15, .3, .5, 1], include_lowest=True)
        d["calibracion"] = [{"dicho": float(p[cajas == k].mean()), "real": float(ev[cajas == k].mean()), "n": int((cajas == k).sum())}
                            for k in cajas.cat.categories if (cajas == k).any()]
        s[str(u)] = d
    return s

if __name__ == "__main__":
    pan, reg = variables(pd.read_pickle(D / "completo.pkl"), pd.read_pickle(D / "clima.pkl"))
    P, R, tP, tR = evaluar(pan, reg)
    pd.to_pickle((P, R, tP, tR), D / "evaluacion.pkl")
    print(json.dumps(metricas(P, R), indent=1))
