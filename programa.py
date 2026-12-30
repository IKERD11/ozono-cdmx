"""Actualiza los datos, predice mañana y genera panel.html.

    python programa.py              uso normal
    python programa.py --evaluar    repite además la evaluación histórica (tarda unos 4 minutos más)
"""
import base64, json, sys, webbrowser
from pathlib import Path
import numpy as np, pandas as pd
import altura, datos, horas, particulas, modelo as M

RAIZ, D = Path(__file__).parent, Path(__file__).parent / "datos"
NOMBRES = {"Mguel Hidalgo": "Miguel Hidalgo", "Santa fe": "Santa Fe", "Tlahuac": "Tláhuac", "Atizapan": "Atizapán"}
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
fecha_larga = lambda f: f"{DIAS[f.dayofweek]} {f.day} de {MESES[f.month - 1]} de {f.year}"
r1 = lambda x: None if pd.isna(x) else round(float(x), 1)

def dia_base(t):
    """Último día con lecturas de las 16 h: desde él se predice el siguiente."""
    o = t[(t.variable == "O3") & (t.hora == M.CORTE_H)].groupby("fecha").size()
    return o[o >= 10].index.max()

def pintar(d):
    """Crea panel.html a partir de los resultados y de plantilla.html."""
    for clave, f in (("alc", "alcaldias.json"), ("mun", "municipios.json"), ("zonas", "zonas.json")):
        d[clave] = json.loads((D / f).read_text(encoding="utf-8"))
    pag = (RAIZ / "plantilla.html").read_text(encoding="utf-8")
    rec = lambda f: (RAIZ / "recursos" / f).read_text(encoding="utf-8")
    letra = base64.b64encode((RAIZ / "recursos/outfit.woff2").read_bytes()).decode()
    logo = lambda f: base64.b64encode((RAIZ / "recursos" / f).read_bytes()).decode()
    for marca, texto in (("/*MOTOR3D*/", rec("motor3d.js")), ("/*MAPA3D*/", rec("mapa3d.js")), ("/*COLUMNAS3D*/", rec("columnas3d.js")), ("/*LETRA*/", letra), ("/*LOGO*/", logo("logo.svg")), ("/*LOGO2*/", logo("logo-oscuro.svg")),
                         ("/*RELIEVE*/null", rec("relieve.json")), ("/*DATOS*/null", json.dumps(d, ensure_ascii=False).replace("</", "<\\/"))):
        pag = pag.replace(marca, texto)
    (RAIZ / "panel.html").write_text(pag, encoding="utf-8")

def main():
    if "--solo-panel" in sys.argv:   # redibuja con los últimos resultados, sin descargar ni entrenar
        return pintar(json.loads((D / "panel.json").read_text(encoding="utf-8")))
    print("1/4  Descargando datos oficiales y pronóstico del tiempo...")
    t, c = datos.actualizar()
    altura.actualizar(datos.ahora().normalize())
    print("2/4  Preparando variables...")
    pan, reg = M.variables(t, c)
    ev = D / "evaluacion.pkl"
    if "--evaluar" in sys.argv or not ev.exists():
        print("     Evaluando con el pasado (unos 2 minutos)...")
        pd.to_pickle(M.evaluar(pan, reg), ev)
        if "--evaluar" in sys.argv:
            print("     Evaluando las partículas y la curva por horas (unos 2 minutos)...")
            particulas.guardar(particulas.variables(t, c, reg)); horas.guardar(t, c, pan)
    P, R, tP, tR = pd.read_pickle(ev)
    print("3/4  Entrenando y prediciendo...")
    base = dia_base(t); obj = base + pd.Timedelta(days=1)
    m = M.ajustar(pan[pan.dia < base], reg[reg.dia < base])
    p, r = M.aplicar(m, pan[pan.dia == base], reg[reg.dia == base])
    if p.empty or r.empty:
        sys.exit("No hay lecturas suficientes de hoy para predecir. Inténtalo más tarde.")
    k = M.ajuste_conformal(tP)
    p["q10"], p["q90"] = np.minimum(p.q10 - k, p.pred).clip(lower=0), np.maximum(p.q90 + k, p.pred)
    p135, p154 = (float(M.probabilidad(tR, r, u)[0]) for u in (M.ALTO, M.UMBRAL))

    est = pd.read_csv(D / "estaciones.csv").drop_duplicates("station_code").set_index("station_code")
    p = p.join(est[["station_name", "lat", "lon"]], on="estacion").sort_values("pred", ascending=False)
    p["station_name"] = p.station_name.replace(NOMBRES)

    # Registro de predicciones: cada una se guarda antes de conocer el resultado
    log = D / "predicciones.csv"
    fila = pd.DataFrame([dict(fecha=obj.date().isoformat(), emitida=datos.ahora().isoformat(timespec="minutes"),
                              pred_region=round(float(r.pred.iloc[0]), 1), p135=round(p135, 4), p154=round(p154, 4))])
    previo = pd.read_csv(log) if log.exists() else fila.iloc[:0]
    if datos.ahora() < obj + pd.Timedelta(hours=11):
        previo = pd.concat([previo[previo.fecha != fila.fecha[0]], fila]) if len(previo) else fila
        previo.to_csv(log, index=False)
    real = reg.assign(f=(reg.dia + pd.Timedelta(days=1)).dt.date.astype(str)).set_index("f").y
    reg_log = [dict(fecha=x.fecha, pred=x.pred_region, p135=x.p135, real=r1(real.get(x.fecha, np.nan))) for x in previo.tail(14).itertuples()]

    L = horas.tabla(t, c, pan)
    C = horas.curvas(horas.ajustar(L[L.dia < base]), L[L.dia == base])
    C = horas.al_maximo(C, p.set_index(["estacion", "dia"]).pred).droplevel("dia")
    curva = {e: [r1(v) for v in C.loc[e]] for e in p.estacion}

    Z = particulas.variables(t, c, reg)
    fp = D / "pm25_prueba.json"
    mp = json.loads(fp.read_text())
    q = particulas.aplicar(particulas.ajustar(Z[Z.dia < base]), Z[Z.dia == base])
    q["q10"], q["q90"] = np.minimum(q.q10 - mp["ajuste"], q.pred).clip(lower=0), np.maximum(q.q90 + mp["ajuste"], q.pred)
    q = q.join(est[["station_name", "lat"]], on="estacion").sort_values("pred", ascending=False)
    q["station_name"] = q.station_name.replace(NOMBRES)

    x = reg[reg.dia == base].iloc[0]
    altos = reg[reg.y > M.ALTO]
    cond = [dict(n=n, u=u, man=r1(x[v]), alto=r1(altos[v].mean()), tip=r1(reg[v].mean())) for n, v, u in [
        ("Temperatura máxima", "p_tmax", "°C"), ("Viento en altura", "alt_vel700", "m/s"), ("Humedad", "p_rh", "%"),
        ("Nubosidad", "p_nubes", "%"), ("Ozono máximo hoy", "reg_o3_hoy", "ppb")]]
    H = R[R.dia >= R.dia.max() - pd.Timedelta(days=119)]
    d = dict(obj=obj.date().isoformat(), mh=json.loads((D / "horas_prueba.json").read_text()), objetivo=fecha_larga(obj), base=fecha_larga(base), emitida=f"{datos.ahora():%d/%m/%Y %H:%M}",
             region=r1(r.pred.iloc[0]), p135=p135, p154=p154, hoy=r1(x.reg_o3_hoy),
             est=[dict(id=e.estacion, n=e.station_name, lat=e.lat, lon=e.lon, hoy=r1(e.o3_hoy), p=r1(e.pred), a=r1(e.q10), b=r1(e.q90), h=curva[e.estacion]) for e in p.itertuples()],
             pm=dict(m=mp, est=[dict(id=e.estacion, n=e.station_name, lat=e.lat, hoy=r1(e.p24), p=r1(e.pred), a=r1(e.q10), b=r1(e.q90)) for e in q.itertuples()]),
             cond=cond, m=M.metricas(P, R), log=reg_log,
             hist=dict(f=[(z + pd.Timedelta(days=1)).date().isoformat() for z in H.dia], real=[r1(v) for v in H.y], pred=[r1(v) for v in H.pred]))
    print("4/4  Creando el panel...")
    (D / "panel.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    pintar(d)
    print(f"\n{d['objetivo'].capitalize()}: ozono máximo previsto en la ciudad {d['region']:.0f} ppb")
    print(f"Probabilidad de ozono alto (>135): {p135:.1%} | de nivel de contingencia (>154): {p154:.1%}")
    if "--no-abrir" not in sys.argv:
        webbrowser.open((RAIZ / "panel.html").as_uri())

if __name__ == "__main__":
    main()
