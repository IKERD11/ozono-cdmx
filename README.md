<p align="center"><img src="docs/imagenes/portada.webp" alt="Ozono CDMX: mapa 3D del Valle de México con el ozono previsto en cada zona"></p>

# Ozono CDMX

**¿A qué hora conviene salir a correr mañana en la Ciudad de México?**

Ozono CDMX toma lo que midieron hoy las estaciones oficiales y el pronóstico del tiempo, y calcula cuánto ozono habrá mañana en 23 puntos del Valle de México, hora por hora, y cuántas partículas finas (PM2.5). El resultado es una página interactiva con un mapa 3D, horas recomendadas y un registro de sus propios errores.

| 9,4 millones | 6 años | 23 | 727 |
|:---:|:---:|:---:|:---:|
| de mediciones horarias | de historia, 2021 a 2026 | estaciones con predicción | días de prueba |

> [!IMPORTANT]
> Es un proyecto experimental. No sustituye los avisos de la [CAMe](https://www.gob.mx/comisionambiental), que es quien declara las contingencias.

**Pruébalo sin instalar nada:** descarga [`demo/panel.html`](demo/panel.html) (botón *Download raw file*) y ábrelo en tu navegador. Es una muestra fija, con la predicción para el 30 de diciembre de 2026.

**En esta página:** [El problema](#el-problema) · [Cómo se ve](#el-mapa-de-mañana) · [Cómo funciona](#cómo-funciona) · [Qué tan bien acierta](#qué-tan-bien-acierta) · [Los datos](#de-dónde-salen-los-datos) · [Instalarlo](#úsalo-en-tu-computadora)

---

## El problema

El ozono a nivel del suelo no sale de los escapes: se forma en el aire cuando el sol calienta los gases de autos e industria. Por eso sube a mediodía, llega a su máximo por la tarde y empeora en primavera. Irrita los pulmones, sobre todo al hacer ejercicio.

![Calendario de seis años con el máximo diario de ozono](docs/imagenes/calendario.webp)

Cada cuadrito es un día. La mayoría pasa de 90 ppb, el límite de lo que la norma mexicana llama calidad «aceptable». La cifra ppb significa *partes por mil millones*: cuántas moléculas de ozono hay por cada mil millones de moléculas de aire.

Este proyecto intenta responder tres preguntas prácticas: **cuánto ozono habrá mañana, dónde y a qué hora**.

---

## El mapa de mañana

![Pestaña Mañana con el mapa 3D de la región](docs/imagenes/manana.webp)

La primera pantalla responde lo esencial: el máximo esperado en la ciudad, su nivel de calidad y la probabilidad de un día de ozono alto. El mapa usa relieve real e imagen de satélite; se puede girar, acercar y tocar.

Al acercarte al valle aparece la predicción de cada zona:

![Mapa 3D acercado al Valle de México](docs/imagenes/valle.webp)

Las zonas de color más suave no tienen estación propia, así que su valor se estima con las cercanas.

---

## Qué hacer con esa información

![Pestaña Qué hacer con el reloj de 24 horas](docs/imagenes/hacer.webp)

Un número en ppb no le dice mucho a casi nadie. Esta pantalla lo convierte en una decisión: eliges **dónde** vas a estar y **quién** sale, y te dice a qué hora conviene.

- El **reloj** muestra las 24 horas; cuanto más larga y naranja la barra, más ozono.
- El **anillo exterior** indica cuándo cuidarse con el deporte intenso.
- Los **consejos** cambian para población general, menores de 12 o embarazo, y mayores de 60 o personas con enfermedad del corazón o respiratoria. Vienen de la norma NOM-172-SEMARNAT-2023.

---

## Estación por estación

![Pestaña Estaciones con columnas 3D](docs/imagenes/estaciones.webp)

Las 23 estaciones en columnas 3D. La parte sólida es el máximo previsto, la transparente es hasta dónde podría subir y el aro negro marca lo medido hoy. Abajo se comparan las condiciones de mañana con las de un día típico de ozono alto.

---

## Partículas finas

![Pestaña Partículas con una muestra de aire](docs/imagenes/particulas.webp)

Las PM2.5 son polvo, humo y hollín tan finos que llegan al fondo de los pulmones. Aquí se predice su promedio de 24 horas en las estaciones que las miden. Cada mota del círculo es parte de esa cantidad: en morado, lo que cabe en el nivel bueno; en naranja, lo que sobra.

---

## Cómo funciona

![Diagrama: de los datos al panel](docs/imagenes/flujo.webp)

1. **Reúne los datos.** Descarga ozono, óxidos de nitrógeno, monóxido de carbono, partículas PM2.5, temperatura, humedad y viento.
2. **Prepara las pistas.** Ozono de hoy y de los últimos días, contaminación de la mañana, sol, nubes, viento y lluvia previstos, época del año y día de la semana. También la atmósfera en altura: el grosor de la *capa de mezcla* (el aire donde se diluye la contaminación), la ventilación y el viento a unos 3 y 6 km sobre el nivel del mar.
3. **Predice.** Usa árboles de decisión con *gradient boosting* (`HistGradientBoostingRegressor`, de scikit-learn). El valor esperado es el promedio de uno de árboles, que da más peso a los días altos, y uno lineal; otros dos calculan el rango probable.
4. **Predice cada hora.** Otro modelo calcula las 24 horas con el tiempo previsto para cada una, y ajusta la curva al máximo del día.
5. **Predice las partículas.** Un modelo aparte estima el promedio de PM2.5 de mañana.
6. **Dibuja el panel.** Todo queda en un solo archivo HTML que funciona sin conexión.

### Sin mirar el futuro

El error más fácil en un proyecto así es dejar que el modelo vea, sin querer, datos que ese día aún no existían. Aquí se evita de tres formas:

![Línea de tiempo: qué datos puede usar la predicción](docs/imagenes/futuro.webp)

- Se entrena solo con el pasado y se prueba con el trimestre **siguiente**.
- Desde marzo de 2024, el clima es el que se había **pronosticado** un día antes, no el que ocurrió. Los datos en altura son, desde 2021, los pronósticos de NOAA tal como se emitieron a las 6 h de ese mismo día.
- [`prueba_sin_futuro.py`](prueba_sin_futuro.py) altera las mediciones posteriores a las 16 h y comprueba que las variables no cambian.

---

## Lo que predijo y lo que pasó

![Pestaña Historial](docs/imagenes/historial.webp)

Esta pantalla compara día por día la predicción con lo ocurrido en los últimos 120 días. Se puede filtrar por días de ozono alto o por los mayores fallos. Cada predicción nueva se guarda **antes** de conocer el resultado, en [`datos/predicciones.csv`](datos/predicciones.csv).

---

## Qué tan bien acierta

Un modelo solo vale la pena si gana a una regla simple. La más natural es suponer que mañana será como hoy, con lo medido hasta las 16 h.

![Error medio del modelo frente a reglas simples](docs/imagenes/error.webp)

| Prueba (2025 y 2026) | Este modelo | Mañana como hoy | Mejora |
|---|---:|---:|---:|
| Error por estación | **12,3 ppb** | 17,7 ppb | 31 % |
| Error del máximo de la ciudad | **12,8 ppb** | 19,1 ppb | 33 % |
| El valor real cae en el rango probable | 77 % | – | la meta era 80 % |
| Error de cada hora del día | **8,1 ppb** | 10,8 ppb | 25 % |
| Error en la hora del pico | 1,1 h | – | – |
| Error de PM2.5 (promedio de 24 h) | **4,0 µg/m³** | 5,7 µg/m³ | 30 % |

### También cuenta sus fallos

![Pestaña Fiabilidad](docs/imagenes/fiabilidad.webp)

Hubo 101 días por encima de 135 ppb. Avisando desde un 30 % de probabilidad, el modelo habría detectado 60, con 34 avisos de más.

Los datos de la atmósfera en altura y dar más peso a los días altos redujeron el error en los días de 136 a 154 ppb de 18,0 a 15,5. Donde todavía pierde es en los picos extremos:

![Error según el nivel de ozono](docs/imagenes/picos.webp)

Por encima de 154 ppb, el nivel de contingencia, se queda corto 27,5 ppb de media (antes, 30,2) y la regla simple lo hace mejor. Solo hay 21 días así en la prueba. Por eso el panel marca ese dato como **«poco fiable»**.

También se probaron los incendios vistos por satélite a menos de 250 km. No mejoraron la predicción, así que el modelo no los usa; [`pruebas/incendios.py`](pruebas/incendios.py) repite esa comparación.

---

## Se adapta a cada pantalla

![El panel en tableta y teléfono](docs/imagenes/dispositivos.webp)

Funciona en computadora, tableta y teléfono, con modo claro y oscuro. El logo también cambia: sol de día, luna de noche.

![Mapa en modo oscuro](docs/imagenes/manana-oscuro.webp)

---

## De dónde salen los datos

| Qué | Fuente |
|---|---|
| Contaminación y meteorología por hora | [Dirección de Monitoreo Atmosférico, SEDEMA CDMX](http://www.aire.cdmx.gob.mx), redes RAMA y REDMET |
| Pronóstico del tiempo | Modelo GFS, a través de [Open-Meteo](https://open-meteo.com) |
| Capa de mezcla, ventilación y viento en altura | [Archivo GFS de NOAA](https://registry.opendata.aws/noaa-gfs-bdp-pds/), AWS Open Data |
| Incendios (solo para la prueba) | [Hazard Mapping System, NOAA](https://www.ospo.noaa.gov/products/land/hms.html) |
| Coordenadas de las estaciones | [aire.zmvm](https://github.com/diegovalle/aire.zmvm) |
| Límites de alcaldías y municipios | [Datos Abiertos de la CDMX](https://datos.cdmx.gob.mx) y [mexico-geojson](https://github.com/PhantomInsights/mexico-geojson) |
| Relieve | [Terrain Tiles](https://registry.opendata.aws/terrain-tiles/), AWS Open Data |
| Imagen de satélite | [Sentinel-2 cloudless 2016](https://s2maps.eu), de EOX (contiene datos Copernicus Sentinel modificados) |
| Niveles de calidad y consejos | [NOM-172-SEMARNAT-2023](https://www.dof.gob.mx/nota_detalle.php?codigo=5715154&fecha=25/01/2024) |

Los datos de los meses más recientes son preliminares y la autoridad puede corregirlos. Las licencias de terceros están en [CREDITOS.md](CREDITOS.md).

---

## Úsalo en tu computadora

Necesitas [Python](https://www.python.org/downloads/) 3.11 o posterior y conexión a internet.

**Windows:** descarga el proyecto y haz doble clic en `iniciar.bat`.

**Mac o Linux:**

```bash
git clone https://github.com/IKERD11/ozono-cdmx.git
cd ozono-cdmx
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python programa.py
```

La primera vez tarda más, porque descarga seis años de datos y repite toda la evaluación. Ejecútalo **a partir de las 17 h**, hora del centro de México; antes predice el día en curso con los datos de ayer.

<details>
<summary><b>Qué hace cada archivo</b></summary>

| Archivo | Función |
|---|---|
| `programa.py` | Une todo y crea el panel. `--solo-panel` lo redibuja sin descargar; `--evaluar` repite la evaluación |
| `datos.py`, `leer.py` | Descargan y unen los datos oficiales |
| `clima.py` | Obtiene el pronóstico del tiempo |
| `modelo.py` | Variables, entrenamiento y evaluación |
| `altura.py` | Capa de mezcla, ventilación y viento en altura previstos |
| `horas.py` | Predice cada hora y mide su error |
| `particulas.py` | Predice las PM2.5 y mide su error |
| `prueba_sin_futuro.py` | Comprueba que no se usan datos futuros |
| `pruebas/incendios.py` | Comprueba si los incendios mejoran la predicción |
| `plantilla.html` | Diseño del panel |
| `recursos/` | Mapa y columnas 3D, relieve, logo y letra |
| `datos/` | Estaciones, límites, histórico en altura, incendios y registro de predicciones |
| `diseno/relieve.py` | Vuelve a crear el relieve; solo hace falta si cambia la región |

</details>

**Hecho con:** Python, pandas, scikit-learn, three.js, HTML, CSS y JavaScript sin *framework*.

---

¿Tienes una idea o encontraste un error? Abre un [issue](https://github.com/IKERD11/ozono-cdmx/issues).
