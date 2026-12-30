"""Prepara recursos/relieve.json: la forma 3D fija del valle (relieve real y bordes de cada zona).
Solo hace falta repetirlo si cambian los límites. Necesita pillow, scipy y shapely (no son
necesarios para usar el panel). Si Windows dice que la ruta es demasiado larga, instala shapely en una carpeta corta
y ponla en PYTHONPATH."""
import base64, csv, io, json, zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, requests, shapely
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, map_coordinates, median_filter, zoom
from shapely.geometry import Point, Polygon
R = Path(__file__).resolve().parent.parent; D = R / "datos"
KX, KY, ESC = 111.32 * np.cos(np.radians(19.4)), 110.6, 340
PASO, CELDA, HUECO, BISEL = .24, .4, .07, .13      # km
VALLE = [-99.52, -98.61, 19.02, 19.82]             # marco para calcular qué zonas tienen estación cerca
ESTADOS = ["México", "Ciudad de México", "Hidalgo", "Morelos", "Tlaxcala", "Puebla", "Querétaro", "Michoacán de Ocampo", "Guerrero"]
NOMBRES = [("Estado de México", -99.95, 19.62, "e"), ("Hidalgo", -98.93, 20.12, "e"), ("Morelos", -99.05, 18.72, "e"), ("Tlaxcala", -98.17, 19.43, "e"), ("Puebla", -98.36, 19.13, "e"),
           ("Popocatépetl", -98.628, 19.023, "v"), ("Iztaccíhuatl", -98.642, 19.179, "v"), ("Nevado de Toluca", -99.758, 19.108, "v"), ("La Malinche", -98.032, 19.231, "v")]
km = lambda g: shapely.transform(g, lambda c: c * [KX, KY])

def region():
    """Municipios de Edomex, CDMX, Morelos, Tlaxcala y los vecinos a menos de 13 km: [estado, polígono en km]."""
    c = D / "region.json"
    if not c.exists():
        def baja(e):
            r = requests.get(f"https://raw.githubusercontent.com/PhantomInsights/mexico-geojson/main/2023/states/{e}.json", timeout=90); r.raise_for_status()
            return [(e, shapely.make_valid(km(shapely.geometry.shape(f["geometry"]).simplify(.0008)))) for f in r.json()["features"]]
        with ThreadPoolExecutor(5) as ex: T = [m for e in ex.map(baja, ESTADOS) for m in e]
        nuc = shapely.union_all([g for e, g in T if e in ESTADOS[:2]]).simplify(.5)
        T = [(e, g) for e, g in T if e in ("México", "Ciudad de México", "Morelos", "Tlaxcala") or g.centroid.distance(nuc) < 13]
        c.write_text(json.dumps([[e, shapely.to_wkt(g, rounding_precision=2)] for e, g in T], ensure_ascii=False), encoding="utf-8")
    return [(e, shapely.make_valid(shapely.from_wkt(g))) for e, g in json.loads(c.read_text(encoding="utf-8"))]
REG = region(); SIL = shapely.union_all([g for _, g in REG]).buffer(1.2).buffer(-2).buffer(1, quad_segs=6); SIL = Polygon(max(shapely.get_parts(SIL), key=lambda g: g.area).exterior).simplify(.06)
_b = SIL.bounds; X0, Y0, X1, Y1 = (_b[0] - 1) / KX, (_b[1] - 1) / KY, (_b[2] + 1) / KX, (_b[3] + 1) / KY
AN, AL = (X1 - X0) * KX, (Y1 - Y0) * KY; O0 = np.array([X0 * KX, Y0 * KY]); mueve = lambda g: shapely.transform(g, lambda c: c - O0)

def satelite():
    """Sentinel-2 cloudless 2016 de EOX (CC BY 4.0), aclarado, con los límites de estados y municipios dibujados."""
    W = 3072; H = round(W * AL / AN); c = D / "satelite.jpg"
    if not c.exists():
        u = f"https://tiles.maps.eox.at/wms?service=wms&request=getmap&version=1.1.1&layers=s2cloudless&styles=&format=image/jpeg&srs=EPSG:4326&bbox={X0},{Y0},{X1},{Y1}&width={W}&height={H}"
        r = requests.get(u, timeout=90); r.raise_for_status(); assert r.headers["content-type"].startswith("image"), r.text[:300]; c.write_bytes(r.content)
    a = np.asarray(Image.open(c).convert("RGB")).astype(float) / 255; a = np.clip(a * 1.3, 0, 1) ** .54; g = a.mean(2, keepdims=True); a = g + (a - g) * 1.25; a = a * .90 + np.array([.93, .92, .97]) * .10
    im = Image.fromarray((np.clip(a, 0, 1) * 255).astype("u1")); k = 2; cap = Image.new("L", (W * k, H * k), 0); d = ImageDraw.Draw(cap); px = lambda c: [(x / AN * W * k, (1 - y / AL) * H * k) for x, y in c]
    def linea(g, v, w):
        for q in shapely.get_parts(shapely.get_parts(shapely.boundary(g))): d.line(px(np.array(q.coords)), fill=v, width=w, joint="curve")
    for e, g in REG: linea(mueve(g), 70, 3)
    for e in ESTADOS: linea(mueve(shapely.union_all([g.buffer(.12) for n, g in REG if n == e]).buffer(-.12)), 225, 7)
    im.paste((255, 255, 255), (0, 0), cap.resize((W, H), Image.LANCZOS)); b = io.BytesIO(); im.save(b, "JPEG", quality=78, optimize=True); return base64.b64encode(b.getvalue()).decode()

def elevacion(z=10):
    c = D / "elevacion_region.npy"
    if c.exists(): return np.load(c)
    n = 2 ** z; fx = lambda l: (l + 180) / 360 * n; fy = lambda l: (1 - np.arcsinh(np.tan(np.radians(l))) / np.pi) / 2 * n
    a, b, p, q = int(fx(X0)), int(fx(X1)), int(fy(Y1)), int(fy(Y0)); M = np.zeros(((q - p + 1) * 256, (b - a + 1) * 256))
    def t(k):
        r = requests.get(f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{k[0]}/{k[1]}.png", timeout=40); r.raise_for_status()
        m = np.asarray(Image.open(io.BytesIO(r.content)).convert("RGB")).astype(float); return k, m[..., 0] * 256 + m[..., 1] + m[..., 2] / 256 - 32768
    with ThreadPoolExecutor(8) as ex:
        for (x, y), m in ex.map(t, [(x, y) for x in range(a, b + 1) for y in range(p, q + 1)]): M[(y - p) * 256:(y - p + 1) * 256, (x - a) * 256:(x - a + 1) * 256] = m
    gx, gy = np.meshgrid((fx(np.linspace(X0, X1, int(AN * 8))) - a) * 256, (fy(np.linspace(Y0, Y1, int(AL * 8))) - p) * 256)
    H = map_coordinates(M, [gy, gx], order=1, mode="nearest").astype("f4"); np.save(c, H); return H

def suelo():
    H = elevacion().astype(float)
    H = median_filter(H, 3)
    g = gaussian_filter(H, 5); des = np.sqrt(np.maximum(gaussian_filter((H - g) ** 2, 5), 0)); w = np.clip((des - 5) / 22, 0, 1)
    H = gaussian_filter(H, 3) * (1 - w) + gaussian_filter(H, .7) * w      # alisa el ruido de edificios en el llano
    ny, nx = round(AL / PASO) + 1, round(AN / PASO) + 1
    return np.round(zoom(H, (ny / H.shape[0], nx / H.shape[1]), order=1)[:ny, :nx]).astype("i4")

def anudar(r, cel):
    """Añade a un anillo los puntos donde cruza la cuadrícula, para que tapa y bisel encajen sin grietas."""
    out = []
    for a, b in zip(r[:-1], r[1:]):
        ts = {0.0}
        for k in (0, 1):
            lo, hi = sorted((a[k], b[k]))
            for n in range(int(np.ceil(lo / cel)), int(np.floor(hi / cel)) + 1):
                if hi > lo: ts.add(float((n * cel - a[k]) / (b[k] - a[k])))
        out += [a + (b - a) * t for t in sorted(ts) if t < 1]
    return np.array(out)

def tris(g):
    return [np.array(t.exterior.coords)[:3] for t in shapely.constrained_delaunay_triangles(g).geoms] if not g.is_empty else []

def malla(O, cel):
    """Tapa (cuadrícula recortada), bisel (triángulos, borde o no) y contorno exterior."""
    O = shapely.segmentize(O, .5); I = O.buffer(-BISEL, quad_segs=3)
    tapa, bis, cont = [], [], []
    for I1 in shapely.get_parts(I):
        if I1.area < .02: continue
        I1 = Polygon(anudar(np.array(I1.exterior.coords), cel), [anudar(np.array(h.coords), cel) for h in I1.interiors])
        a, b, c, d = I1.bounds; xs, ys = np.arange(np.floor(a / cel), np.ceil(c / cel)), np.arange(np.floor(b / cel), np.ceil(d / cel))
        gx, gy = [q.ravel() * cel for q in np.meshgrid(xs, ys)]; C = shapely.box(gx, gy, gx + cel, gy + cel); shapely.prepare(I1)
        den = shapely.contains(I1, C); par = shapely.intersects(I1, C) & ~den
        for x, y in zip(gx[den], gy[den]):
            q = np.array([[x, y], [x + cel, y], [x + cel, y + cel], [x, y + cel]]); tapa += [q[[0, 1, 2]], q[[0, 2, 3]]]
        for g in shapely.get_parts(shapely.intersection(I1, C[par])):
            if g.geom_type == "Polygon": tapa += tris(g)
            elif hasattr(g, "geoms"): tapa += [t for h in g.geoms if h.geom_type == "Polygon" for t in tris(h)]
        O = O.difference(I1)
    for g in shapely.get_parts(O):
        if g.geom_type == "Polygon": bis += tris(g)
    return tapa, bis, I

def ccw(t): return t if (t[1][0] - t[0][0]) * (t[2][1] - t[0][1]) - (t[1][1] - t[0][1]) * (t[2][0] - t[0][0]) > 0 else t[::-1]
def empaca(a): return base64.b64encode(zlib.compress(a.tobytes(), 9)).decode()
def q(p): return np.clip(np.round((p + [1, 1]) / ESC * 65535), 0, 65535).astype("u2")

def pieza(O, cel=CELDA):
    O = shapely.get_parts(O); O = max(O, key=lambda g: g.area); O = Polygon(O.exterior)
    tapa, bis, _ = malla(O, cel); borde = shapely.boundary(shapely.segmentize(O, .5)); shapely.prepare(borde)
    T = np.array([ccw(t) for t in tapa]).reshape(-1, 2); B = np.array([ccw(t) for t in bis if Polygon(t).area > 1e-7]).reshape(-1, 2)
    ext = (shapely.distance(shapely.points(B), borde) < 1e-4).astype("u1")
    v, i = np.unique(q(T), axis=0, return_inverse=True); c = np.array(shapely.segmentize(O, .5).exterior.coords)
    if Polygon(c).exterior.is_ccw is False: c = c[::-1]
    return dict(v=empaca(v), i=empaca(i.ravel().astype("u2" if len(v) < 65536 else "u4")), g=int(len(v) >= 65536), b=empaca(q(B)), e=empaca(ext), c=empaca(q(c)))

def main():
    H = suelo()
    Z = [(a["n"], k, a["p"]) for k, f in ((0, "municipios.json"), (1, "alcaldias.json")) for a in json.loads((D / f).read_text(encoding="utf-8"))]
    pol = [shapely.make_valid(Polygon([((x - X0) * KX, (y - Y0) * KY) for x, y in p])) for *_, p in Z]
    cd = shapely.union_all([p for p, z in zip(pol, Z) if z[1]]).buffer(.02)
    # qué se dibuja: las alcaldías, los municipios con estación o cercanos a una, y los que quedan rodeados por ellos
    zo = json.loads((D / "zonas.json").read_text(encoding="utf-8")); con = set(zo.values())
    E = shapely.MultiPoint([((float(r["lon"]) - X0) * KX, (float(r["lat"]) - Y0) * KY) for r in csv.DictReader(open(D / "estaciones.csv", encoding="utf-8")) if r["station_code"] in zo])
    usa = [bool(k) or n in con or p.centroid.distance(E) <= 9 for (n, k, _), p in zip(Z, pol)]
    for _ in range(3):
        U = shapely.union_all([p for p, u in zip(pol, usa) if u]).buffer(.15)
        usa = [u or p.boundary.intersection(U).length > .55 * p.length for p, u in zip(pol, usa)]
    U = shapely.union_all([p for p, u in zip(pol, usa) if u]).buffer(1.2).buffer(-1.0, quad_segs=8); U = max(shapely.get_parts(U), key=lambda g: g.area)
    valle = Polygon(U.exterior).simplify(.4); marco = mueve(SIL)
    out = []
    for (n, k, _), p, u in zip(Z, pol, usa):
        if not u: out.append(dict(n=n)); continue
        if not k: p = p.difference(cd)
        p = p.intersection(marco).simplify(.05).buffer(-HUECO - .16).buffer(.16, quad_segs=4).simplify(.012)
        if p.is_empty or max(g.area for g in shapely.get_parts(p)) < .4: out.append(dict(n=n)); continue
        out.append(dict(n=n, **pieza(p)))
    et = []
    for t, x, y, k in NOMBRES:
        x, y = (x - X0) * KX, (y - Y0) * KY
        if k == "v":      # a la cima real según el relieve
            i, j = int(x / PASO), int(y / PASO); r = 12; v = H[j - r:j + r + 1, i - r:i + r + 1]; dj, di = np.unravel_index(v.argmax(), v.shape); x, y = (i - r + di) * PASO, (j - r + dj) * PASO; print(t, v.max())
        et.append(dict(t=t, x=round(x, 2), y=round(y, 2), k=k))
    d = np.diff(H, axis=1, prepend=0); d[1:, 0] = np.diff(H[:, 0]); d = d.astype("<i2")
    js = dict(d2=VALLE, esc=ESC, et=et, valle=np.array(valle.exterior.coords).round(1).tolist(), sat=satelite(), an=AN, al=AL, nx=H.shape[1], ny=H.shape[0], h=empaca(np.frombuffer(d.tobytes(), "u1").reshape(-1, 2).T.copy()), base=pieza(marco, .7), z=out)
    t = json.dumps(js, ensure_ascii=False, separators=(",", ":")); (R / "recursos/relieve.json").write_text(t, encoding="utf-8")
    print(H.shape, H.min(), H.max(), "zonas", sum("v" in o for o in out), "sin dibujar", [o["n"] for o in out if "v" not in o], round(len(t) / 1e6, 2), "MB")
main()
