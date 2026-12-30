"""Descarga y une todos los datos: archivo histórico oficial + consulta de los meses recientes."""
import html, re, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, pandas as pd, requests
import clima, leer

RAIZ = Path(__file__).parent
D = RAIZ / "datos"
BASE = "http://www.aire.cdmx.gob.mx"
CONSULTA = BASE + "/estadisticas-consultas/concentraciones/respuesta.php"
PARAM = {"O3": "o3", "NO2": "no2", "NOX": "nox", "CO": "co", "PM25": "pm2",
         "TMP": "tmp", "RH": "rh", "WSP": "wsp", "WDR": "wdr"}
ANIO_INICIAL = 2021

def ahora():
    return pd.Timestamp.now("Etc/GMT+6").tz_localize(None)

def bajar_archivos():
    """Baja los ZIP anuales que falten y los que hayan cambiado. Devuelve True si hay novedades."""
    leer.CRUDOS.mkdir(parents=True, exist_ok=True)
    nuevos = False
    for a in range(ANIO_INICIAL, ahora().year + 1):
        for red in ("RAMA", "REDMET"):
            n = f"{a % 100}{red}.zip"
            destino, url = leer.CRUDOS / n, f"{BASE}/descargas/Opendata/Bases_publicas/{red}/{n}"
            if destino.exists() and a < ahora().year - 1:
                continue
            cab = requests.head(url, timeout=60)
            if cab.status_code == 404 and a == ahora().year:
                continue  # en enero aún no existe el archivo del año
            cab.raise_for_status()
            if destino.exists() and destino.stat().st_size == int(cab.headers["Content-Length"]):
                continue
            r = requests.get(url, timeout=180); r.raise_for_status()
            destino.write_bytes(r.content); nuevos = True
    return nuevos

def consultar_mes(var, anio, mes):
    r = requests.get(CONSULTA, params=dict(qtipo="HORARIOS", parametro=PARAM[var], anio=anio, qmes=f"{mes:02d}"), timeout=90)
    r.raise_for_status()
    filas = [[html.unescape(re.sub(r"<[^>]*>", "", c)).replace("\xa0", " ").strip()
              for c in re.findall(r"<td[^>]*>(.*?)</td>", f, flags=re.S | re.I)]
             for f in re.split(r"<tr", r.content.decode("latin-1"), flags=re.I)]
    cab = next((f for f in filas if len(f) > 3 and f[0].lower() == "fecha"), None)
    if cab is None:
        return pd.DataFrame(columns=["fecha", "hora", "estacion", "valor", "variable"])
    cuerpo = [f for f in filas if len(f) == len(cab) and re.fullmatch(r"\d\d-\d\d-\d{4}", f[0])]
    t = pd.DataFrame(cuerpo, columns=["fecha", "hora"] + cab[2:]).melt(["fecha", "hora"], var_name="estacion", value_name="valor")
    t["fecha"] = pd.to_datetime(t.fecha, format="%d-%m-%Y")
    t["hora"] = t.hora.astype(int)
    t["valor"] = pd.to_numeric(t.valor, errors="coerce")
    t.loc[t.valor <= -99, "valor"] = np.nan
    t["variable"] = var
    return t.dropna(subset=["valor"])

def mes_con_cache(var, anio, mes):
    """Los meses ya cerrados se guardan 7 días; el mes en curso se consulta siempre."""
    f = D / "cache" / f"{var}_{anio}_{mes:02d}.pkl"
    if (anio, mes) == (ahora().year, ahora().month):
        return consultar_mes(var, anio, mes)
    if f.exists() and time.time() - f.stat().st_mtime < 7 * 86400:
        return pd.read_pickle(f)
    t = consultar_mes(var, anio, mes)
    if len(t):
        f.parent.mkdir(exist_ok=True); t.to_pickle(f)
    return t

def actualizar():
    pkl = D / "horario.pkl"
    if bajar_archivos() or not pkl.exists():
        leer.leer_todo().to_pickle(pkl)
    h = pd.read_pickle(pkl)
    hoy, tareas = ahora(), []
    for var in PARAM:
        mes = h[h.variable == var].fecha.max().to_period("M") + 1
        while mes <= hoy.to_period("M"):
            tareas.append((var, mes.year, mes.month)); mes += 1
    with ThreadPoolExecutor(4) as ex:
        rec = list(ex.map(lambda a: mes_con_cache(*a), tareas))
    t = pd.concat([h] + [r for r in rec if len(r)], ignore_index=True)
    t.to_pickle(D / "completo.pkl")
    c = clima.descargar("2021-04-01", hoy.normalize() + pd.Timedelta(days=1))
    c.to_pickle(D / "clima.pkl")
    return t, c

if __name__ == "__main__":
    t, c = actualizar()
    u = t[t.fecha >= "2026-09-01"]
    print(u.groupby(["variable", u.fecha.dt.month]).valor.agg(["size", "mean", "max"]).round(1).unstack().to_string())
    o = u[(u.variable == "O3") & (u.fecha >= "2026-12-01")]; print(o.groupby("fecha").valor.max().to_string())
    print("sin coordenadas:", set(t[t.variable == "O3"].estacion) - set(pd.read_csv(D / "estaciones.csv").station_code))
