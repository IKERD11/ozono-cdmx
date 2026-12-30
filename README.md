<p align="center"><img src="docs/imagenes/portada.webp" alt="Ozono CDMX: mapa 3D del Valle de México con el ozono previsto en cada zona"></p>

# Ozono CDMX

**¿A qué hora conviene salir a correr mañana en la Ciudad de México?**

Ozono CDMX toma lo que midieron hoy las estaciones oficiales y el pronóstico del tiempo, y calcula cuánto ozono habrá mañana en 23 puntos del Valle de México. El resultado es una página interactiva con un mapa 3D, horas recomendadas y un registro de sus propios errores.

| 9,4 millones | 6 años | 23 | 727 |
|:---:|:---:|:---:|:---:|
| de mediciones horarias | de historia, 2021 a 2026 | estaciones con predicción | días de prueba |

> [!IMPORTANT]
> Es un proyecto experimental. No sustituye los avisos de la [CAMe](https://www.gob.mx/comisionambiental), que es quien declara las contingencias.

**Pruébalo sin instalar nada:** descarga [`demo/panel.html`](demo/panel.html) (botón *Download raw file*) y ábrelo en tu navegador. Es una muestra fija, con la predicción para el 30 de diciembre de 2026.

**En esta página:** [El problema](#el-problema) · [Cómo se ve](#el-mapa-de-mañana) · [Cómo funciona](#cómo-funciona) · [Qué tan bien acierta](#qué-tan-bien-acierta) · [Los datos](#de-dónde-salen-los-datos) · [Instalarlo](#úsalo-en-tu-computadora) · [Qué falta](#qué-se-puede-mejorar)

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

## Cómo funciona

```mermaid
flowchart LR
    A["Estaciones oficiales<br/>contaminación y clima<br/>hasta las 16 h"] --> C["34 variables<br/>por estación y día"]
    B["Pronóstico del tiempo<br/>para mañana (GFS)"] --> C
    C --> D["Modelo por estación"]
    C --> E["Modelo de la ciudad"]
    D --> F["Máximo previsto<br/>y rango probable"]
    E --> G["Probabilidad de pasar<br/>de 135 y 154 ppb"]
    F --> H["Curva de 24 horas"]
    F --> I(["Panel interactivo"])
    G --> I
    H --> I
    style I fill:#ff5a1f,color:#0f0f11,stroke:#ff5a1f
    style D fill:#c9c3f5,color:#0f0f11,stroke:#8579d6
    style E fill:#c9c3f5,color:#0f0f11,stroke:#8579d6
```

1. **Reúne los datos.** Descarga ozono, óxidos de nitrógeno, monóxido de carbono, partículas PM2.5, temperatura, humedad y viento.
2. **Prepara las pistas.** Ozono de hoy y de los últimos días, contaminación de la mañana, sol, nubes, viento y lluvia previstos, época del año y día de la semana.
3. **Predice.** Usa árboles de decisión con *gradient boosting* (`HistGradientBoostingRegressor`, de scikit-learn). Uno calcula el valor esperado y otros dos, el rango probable.
4. **Reparte por horas.** Aplica al máximo previsto la forma habitual del día en esa estación y época del año.
5. **Dibuja el panel.** Todo queda en un solo archivo HTML que funciona sin conexión.

### Sin mirar el futuro

El error más fácil en un proyecto así es dejar que el modelo vea, sin querer, datos que ese día aún no existían. Aquí se evita de tres formas:

```mermaid
flowchart LR
    subgraph P["Lo que ya se sabe"]
        A["Historia hasta ayer"] --> B["Hoy, hasta las 16 h"]
        W["Pronóstico emitido<br/>un día antes"]
    end
    B --> M{{"Predicción"}}
    W --> M
    M --> R["Mañana:<br/>máximo de ozono"]
    X["Mediciones después<br/>de las 16 h"] -. "prohibido" .-x M
    style M fill:#ff5a1f,color:#0f0f11,stroke:#ff5a1f
    style X fill:#0f0f11,color:#ffffff,stroke:#0f0f11
```

- Se prueba siempre con el trimestre **siguiente** al que se usó para entrenar.
- Desde marzo de 2024, el clima es el que se había **pronosticado** un día antes, no el que ocurrió.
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
| Error por estación | **12,9 ppb** | 17,7 ppb | 27 % |
| Error del máximo de la ciudad | **13,8 ppb** | 19,1 ppb | 28 % |
| El valor real cae en el rango probable | 77 % | – | la meta era 80 % |
| Error en la hora del pico | 1,1 h | – | – |

### También cuenta sus fallos

![Pestaña Fiabilidad](docs/imagenes/fiabilidad.webp)

Hubo 101 días por encima de 135 ppb. Avisando desde un 30 % de probabilidad, el modelo habría detectado 61, con 43 avisos de más.

Donde todavía pierde es en los picos extremos:

![Error según el nivel de ozono](docs/imagenes/picos.webp)

Por encima de 154 ppb, el nivel de contingencia, se queda corto unos 30 ppb y la regla simple lo hace mejor. Solo hay 21 días así en la prueba. Por eso el panel marca ese dato como **«poco fiable»**.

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
| `horas.py` | Reparte el máximo por horas y mide su error |
| `prueba_sin_futuro.py` | Comprueba que no se usan datos futuros |
| `plantilla.html` | Diseño del panel |
| `recursos/` | Mapa y columnas 3D, relieve, logo y letra |
| `datos/` | Estaciones, límites y registro de predicciones |
| `diseno/relieve.py` | Vuelve a crear el relieve; solo hace falta si cambia la región |

</details>

**Hecho con:** Python, pandas, scikit-learn, three.js, HTML, CSS y JavaScript sin *framework*.

---

## Qué se puede mejorar

- [ ] **Predecir mejor los picos.** Es el fallo más importante. Ayudarían datos de capa de mezcla, viento en altura e incendios.
- [ ] **Actualizarse solo cada tarde** y publicarse como sitio web.
- [ ] **Agregar partículas PM2.5**, que ya se descargan pero solo se usan como pista.
- [ ] **Predecir dos o tres días**, no solo mañana.
- [ ] **Enviar avisos** cuando se espere un día alto en tu zona.
- [ ] **Una prueba definitiva.** El modelo de probabilidades se eligió viendo 2025 y 2026, el mismo periodo con que se evalúa. Lo que de verdad cuenta son las predicciones guardadas desde ahora.
- [ ] **Curva horaria propia.** Hoy las horas siguen la forma habitual del día; no se predicen una a una.

¿Tienes una idea o encontraste un error? Abre un [issue](https://github.com/IKERD11/ozono-cdmx/issues).
