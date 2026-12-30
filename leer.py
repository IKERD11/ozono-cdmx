"""Convierte los ZIP oficiales (un XLS por contaminante y año) en una tabla horaria larga."""
import io, sys, zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np, pandas as pd

RAIZ = Path(__file__).parent
CRUDOS = RAIZ / "datos" / "crudos"
VARIABLES = {"RAMA": ["O3", "NO2", "NOX", "CO", "PM25"], "REDMET": ["TMP", "RH", "WSP", "WDR"]}

def leer_uno(tarea):
    ruta, nombre, var = tarea
    with zipfile.ZipFile(ruta) as z:
        t = pd.read_excel(io.BytesIO(z.read(nombre)))
    t.columns = [str(c).strip().upper() for c in t.columns]
    t = t.rename(columns={"FECHA": "fecha", "HORA": "hora"})
    t["fecha"] = pd.to_datetime(t["fecha"], dayfirst=True)
    t = t.melt(["fecha", "hora"], var_name="estacion", value_name="valor")
    t["valor"] = pd.to_numeric(t["valor"], errors="coerce")
    t.loc[t["valor"] <= -99, "valor"] = np.nan  # -99 = sin dato
    t["variable"] = var
    return t.dropna(subset=["valor"])

def leer_todo():
    tareas = []
    for ruta in sorted(CRUDOS.glob("*RAMA.zip")) + sorted(CRUDOS.glob("*REDMET.zip")):
        red = ruta.stem[2:]
        with zipfile.ZipFile(ruta) as z:
            for n in z.namelist():
                var = Path(n).stem[4:].upper()
                if var in VARIABLES[red]:
                    tareas.append((ruta, n, var))
    with ProcessPoolExecutor(max_workers=4) as ex:
        return pd.concat(ex.map(leer_uno, tareas), ignore_index=True)

if __name__ == "__main__":
    t = leer_todo()
    t.to_pickle(RAIZ / "datos" / "horario.pkl")
    print(t.groupby("variable").valor.describe().round(1).to_string())
    print(t.groupby("variable").fecha.agg(["min", "max"]).to_string())
    print("horas", t.hora.min(), t.hora.max(), "duplicados", t.duplicated(["fecha", "hora", "estacion", "variable"]).sum())
    o = t[t.variable == "O3"]
    print(o.groupby([o.fecha.dt.year, "estacion"]).size().unstack(0).to_string())
    m = o.groupby("fecha").valor.max()
    print(m.groupby(m.index.year).agg(["size", "mean", "max", lambda s: (s > 154).sum()]).to_string())
