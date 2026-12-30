"""Curva por horas: reparte el máximo previsto según la forma habitual del ozono en cada estación y época."""
import numpy as np, pandas as pd

def formas(t, dia, ventana=30, hasta=None):
    """Fracción media del máximo diario a cada hora (1-24) por estación, en días de la misma época del año."""
    o = t[t.variable == "O3"]
    o = o[o.fecha < (hasta if hasta is not None else dia)]
    d = (o.fecha.dt.dayofyear - pd.Timestamp(dia).dayofyear).abs()
    o = o[np.minimum(d, 365 - d) <= ventana]
    g = o.groupby(["estacion", "fecha"]).valor
    mx, n = g.transform("max"), g.transform("size")
    o = o[(n >= 20) & (mx >= 30)]
    f = (o.valor / mx).groupby([o.estacion, o.hora]).mean().unstack().reindex(columns=range(1, 25)).interpolate(axis=1, limit_direction="both")
    return f.div(f.max(axis=1), axis=0)   # la hora más alta vale 1: coincide con el máximo previsto

if __name__ == "__main__":   # comprobación: horas de 2025-2026 usando solo formas anteriores a 2025
    from pathlib import Path
    D = Path(__file__).parent / "datos"
    t = pd.read_pickle(D / "completo.pkl"); P = pd.read_pickle(D / "evaluacion.pkl")[0]
    o = t[(t.variable == "O3") & (t.fecha >= "2025-01-01")][["estacion", "fecha", "hora", "valor"]]
    P = P.assign(fecha=P.dia + pd.Timedelta(days=1))[["estacion", "fecha", "pred"]]
    r = []
    for mes in range(1, 13):
        f = formas(t, pd.Timestamp(2025, mes, 15), hasta=pd.Timestamp("2025-01-01")).stack().rename("f").reset_index()
        q = P[P.fecha.dt.month == mes].merge(o, on=["estacion", "fecha"]).merge(f, on=["estacion", "hora"])
        r.append(q.assign(est=q.pred * q.f))
    r = pd.concat(r); r["err"] = (r.est - r.valor).abs()
    ayer = o.assign(fecha=o.fecha + pd.Timedelta(days=1)).rename(columns={"valor": "ayer"})
    r = r.merge(ayer, on=["estacion", "fecha", "hora"])
    print("días", r.fecha.nunique(), "horas", len(r))
    print("error medio, todas las horas: %.1f | igual que ayer: %.1f" % (r.err.mean(), (r.ayer - r.valor).abs().mean()))
    s = r[r.hora.between(11, 20)]; print("error medio, 11 a 20 h: %.1f | igual que ayer: %.1f" % (s.err.mean(), (s.ayer - s.valor).abs().mean()))
    g = r.groupby(["estacion", "fecha"]); ok = g.valor.transform("size") >= 20; r = r[ok]; g = r.groupby(["estacion", "fecha"])
    a, b = r.loc[g.est.idxmax()].hora.to_numpy(), r.loc[g.valor.idxmax()].hora.to_numpy()
    import json; (D / "horas_prueba.json").write_text(json.dumps(dict(dias=int(r.fecha.nunique()), mae=float(s.err.mean()), pico=float(np.abs(a - b).mean()))))
    print("hora del pico: error medio %.1f h; a 2 h o menos %.0f %%" % (np.abs(a - b).mean(), 100 * (np.abs(a - b) <= 2).mean()))
    al = r[r.valor > 90]; print("horas reales >90: %.0f %% entre 13 y 18 h; antes de las 11 h: %.1f %%" % (100 * al.hora.between(13, 18).mean(), 100 * (al.hora < 11).mean()))
