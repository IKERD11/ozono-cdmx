"""Comprueba que cambiar los datos posteriores a las 16 h del día D no altera las variables de D."""
import numpy as np, pandas as pd
import horas, modelo as M, particulas

t, c = pd.read_pickle(M.D / "completo.pkl"), pd.read_pickle(M.D / "clima.pkl")
t, c = t[t.fecha >= "2026-01-01"], c[c.time >= "2026-01-01"]
dia = pd.Timestamp("2026-04-20")
futuro = (t.fecha > dia) | ((t.fecha == dia) & (t.hora > M.CORTE_H))
t2 = t.copy(); t2.loc[futuro, "valor"] = t2.loc[futuro, "valor"] * 3 + 50

def todas(t):
    pan, reg = M.variables(t, c)
    return dict(estaciones=(pan, M.cols), ciudad=(reg, M.cols), particulas=(particulas.variables(t, c, reg), particulas.cols),
                horas=(horas.tabla(t, c, pan[pan.dia == dia]), horas.cols))

A, B = todas(t), todas(t2)
for k, (a, cols) in A.items():
    b = B[k][0]; x, y = a[a.dia == dia], b[b.dia == dia]
    pd.testing.assert_frame_equal(x[cols(a)], y[cols(b)])
    assert len(x) and not np.allclose(x.y.dropna(), y.y.dropna()), f"{k}: la prueba no alteró el resultado de mañana"
    print(f"{k}: {len(cols(a))} variables, {len(x)} filas, OK")
print("OK: ninguna variable usa mediciones futuras")
