# Créditos y licencias de terceros

| Recurso | Dónde se usa | Origen | Licencia |
|---|---|---|---|
| Mediciones de contaminantes y meteorología | Entrenamiento y predicción | [Dirección de Monitoreo Atmosférico, SEDEMA CDMX](http://www.aire.cdmx.gob.mx) | Datos públicos; citar la fuente |
| Coordenadas de las estaciones | `datos/estaciones.csv` | [aire.zmvm](https://github.com/diegovalle/aire.zmvm), de Diego Valle-Jones | BSD de 3 cláusulas |
| Pronóstico del tiempo (GFS, NOAA) | `clima.py` | [Open-Meteo](https://open-meteo.com) | CC BY 4.0 |
| Pronóstico en altura (GFS) | `altura.py`, `datos/altura.csv` | [NOAA, en AWS Open Data](https://registry.opendata.aws/noaa-gfs-bdp-pds/) | Datos públicos; citar la fuente |
| Incendios activos | `pruebas/incendios.py`, `datos/incendios.csv` | [Hazard Mapping System, NOAA/NESDIS](https://www.ospo.noaa.gov/products/land/hms.html) | Datos públicos; citar la fuente |
| Lector de pronósticos | Dependencia de `altura.py` | [ecCodes](https://github.com/ecmwf/eccodes-python), de ECMWF | Apache 2.0 |
| Límites de alcaldías | `datos/alcaldias.json` | [Datos Abiertos de la CDMX](https://datos.cdmx.gob.mx) | Datos abiertos; citar la fuente |
| Límites de municipios y estados | `datos/municipios.json`, `datos/region.json` | [mexico-geojson](https://github.com/PhantomInsights/mexico-geojson) | MIT |
| Relieve | `recursos/relieve.json` | [Terrain Tiles](https://registry.opendata.aws/terrain-tiles/), AWS Open Data | Ver las atribuciones de la fuente |
| Imagen de satélite | `recursos/relieve.json` | [Sentinel-2 cloudless 2016](https://s2maps.eu), de EOX IT Services GmbH. Contiene datos Copernicus Sentinel modificados | CC BY 4.0 |
| Motor 3D | `recursos/motor3d.js` (parte de three.js r170) | [three.js](https://threejs.org) | MIT, © three.js authors |
| Letra Outfit | `recursos/outfit.woff2` | [The Outfit Project](https://github.com/Outfitio/Outfit-Fonts) | SIL Open Font License 1.1 |

Los cortes de calidad del aire y los consejos de salud vienen de la **NOM-172-SEMARNAT-2023** (tablas 5, 6 y 12), publicada en el [Diario Oficial de la Federación](https://www.dof.gob.mx/nota_detalle.php?codigo=5715154&fecha=25/01/2024).

Los textos completos de las licencias MIT, BSD y OFL están en [`recursos/licencias/`](recursos/licencias/).
