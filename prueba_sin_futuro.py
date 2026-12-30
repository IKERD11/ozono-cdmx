"""Comprueba que cambiar los datos posteriores a las 16 h del día D no altera las variables de D."""
import numpy as np, pandas as pd
import modelo as M
t, c = pd.read_pickle(M.D / "completo.pkl"), pd.read_pickle(M.D / "clima.pkl")
t, c = t[t.fecha >= "2026-01-01"], c[c.time >= "2026-01-01"]
dia = pd.Timestamp("2026-04-20")
futuro = (t.fecha > dia) | ((t.fecha == dia) & (t.hora > M.CORTE_H))
t2 = t.copy(); t2.loc[futuro, "valor"] = t2.loc[futuro, "valor"] * 3 + 50
for a, b in zip(M.variables(t, c), M.variables(t2, c)):
    x, y = a[a.dia == dia], b[b.dia == dia]
    pd.testing.assert_frame_equal(x[M.cols(a)], y[M.cols(b)])
    assert not np.allclose(x.y.dropna(), y.y.dropna()), "la prueba no alteró el resultado de mañana"
print("OK: ninguna variable usa mediciones futuras")
