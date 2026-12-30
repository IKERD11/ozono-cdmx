/* Mapa 3D del valle. Uso: await Mapa3D(contenedor, R, zonas, {color, alTocar}) -> {elegir, acercar, inicio}
   zonas[i] = {n, v (ppb o undefined), medida (tiene estación), nombre, r (contorno en km)} en el mismo orden que R.z */
async function Mapa3D(el, R, zonas, op) {
  const T = T3, EX = 2.9, BASE = 2.228, FONDO = -9, { an: AN, al: AL, nx, ny } = R, NEUTRO = '#ebe9f5';
  const bin = async (s, C) => { const b = Uint8Array.from(atob(s), c => c.charCodeAt(0)); return new C(await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer()) };
  const km = u => { const o = new Float32Array(u.length); for (let i = 0; i < u.length; i++) o[i] = u[i] / 65535 * R.esc - 1; return o };
  // ---- relieve
  const by = await bin(R.h, Uint8Array), N = nx * ny, Hm = new Float32Array(N);
  for (let j = 0, ini = 0; j < ny; j++) { let a = 0; for (let i = 0; i < nx; i++) { const k = j * nx + i, d = (by[k] | by[N + k] << 8) << 16 >> 16; if (!i) { ini += d; a = ini } else a += d; Hm[k] = (a / 1000 - BASE) * EX } }
  const alt = (x, y) => { const u = Math.max(0, Math.min(nx - 1.001, x / AN * (nx - 1))), v = Math.max(0, Math.min(ny - 1.001, y / AL * (ny - 1))), i = u | 0, j = v | 0, a = u - i, b = v - j, k = j * nx + i; return (Hm[k] * (1 - a) + Hm[k + 1] * a) * (1 - b) + (Hm[k + nx] * (1 - a) + Hm[k + nx + 1] * a) * b };
  const suave = (A, r) => { const P = new Float32Array(N), Q = new Float32Array(N); for (let j = 0; j < ny; j++) { let s = 0; const f = i => A[j * nx + Math.max(0, Math.min(nx - 1, i))]; for (let i = -r; i <= r; i++) s += f(i); for (let i = 0; i < nx; i++) { P[j * nx + i] = s / (2 * r + 1); s += f(i + r + 1) - f(i - r) } } for (let i = 0; i < nx; i++) { let s = 0; const f = j => P[Math.max(0, Math.min(ny - 1, j)) * nx + i]; for (let j = -r; j <= r; j++) s += f(j); for (let j = 0; j < ny; j++) { Q[j * nx + i] = s / (2 * r + 1); s += f(j + r + 1) - f(j - r) } } return Q };
  const m1 = suave(suave(Hm, 4), 4), m2 = suave(suave(Hm, 16), 16), nor = new Uint8Array(N * 4), luz = new Uint8Array(N * 4), dx = AN / (nx - 1), dy = AL / (ny - 1);
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
    const k = j * nx + i, gx = (Hm[j * nx + Math.min(nx - 1, i + 1)] - Hm[j * nx + Math.max(0, i - 1)]) / (2 * dx), gy = (Hm[Math.min(ny - 1, j + 1) * nx + i] - Hm[Math.max(0, j - 1) * nx + i]) / (2 * dy), l = 1 / Math.hypot(gx, gy, 1);
    nor.set([127.5 + 127.5 * -gx * l, 127.5 + 127.5 * l, 127.5 + 127.5 * gy * l, 255], k * 4);
    // valles algo más oscuros y crestas más claras: da volumen sin depender del sol
    const o = Math.max(.7, Math.min(1, .97 + .32 * (Hm[k] - m1[k]) + .10 * (Hm[k] - m2[k]))); luz.fill(255 * o, k * 4, k * 4 + 3); luz[k * 4 + 3] = 255;
  }
  const tex = d => { const t = new T.DataTexture(d, nx, ny, T.RGBAFormat); t.magFilter = T.LinearFilter; t.minFilter = T.LinearMipmapLinearFilter; t.generateMipmaps = true; t.anisotropy = 8; t.needsUpdate = true; return t }, tN = tex(nor), tL = tex(luz);
  // ---- escena
  const ren = new T.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' }); ren.toneMapping = T.NoToneMapping; ren.shadowMap.enabled = true; ren.shadowMap.type = T.PCFSoftShadowMap; ren.shadowMap.autoUpdate = false;
  const lienzo = ren.domElement, rot = document.createElement('div'); rot.className = 'rot'; el.append(lienzo, rot);
  const esc = new T.Scene(), cam = new T.PerspectiveCamera(24, 1, 15, 2600), sol = new T.DirectionalLight('#fffaf4', Math.PI * .80), cielo = new T.HemisphereLight('#f4f2ff', '#cfc6e2', Math.PI * .47);
  sol.position.set(-190, 235, -115); sol.castShadow = true; sol.shadow.mapSize.set(4096, 4096); Object.assign(sol.shadow.camera, { left: -185, right: 185, top: 185, bottom: -185, near: 10, far: 620 }); sol.shadow.radius = 3; sol.shadow.bias = -.0006; sol.shadow.normalBias = .3; esc.add(sol, cielo);
  const P3 = (p, z) => [p[0] - AN / 2, z, AL / 2 - p[1]];
  async function pieza(g, bisel) {
    const G = new T.Group(), xy = km(await bin(g.v, Uint16Array)), idx = await bin(g.i, g.g ? Uint32Array : Uint16Array), n = xy.length / 2, pos = new Float32Array(n * 3), uv = new Float32Array(n * 2);
    for (let i = 0; i < n; i++) { const x = xy[2 * i], y = xy[2 * i + 1]; pos.set(P3([x, y], alt(x, y)), 3 * i); uv[2 * i] = (x / AN * (nx - 1) + .5) / nx; uv[2 * i + 1] = (y / AL * (ny - 1) + .5) / ny }
    const a = new T.BufferGeometry(); a.setAttribute('position', new T.BufferAttribute(pos, 3)); a.setAttribute('uv', new T.BufferAttribute(uv, 2)); a.setAttribute('normal', new T.BufferAttribute(new Float32Array(n * 3).map((_, i) => i % 3 === 1 ? 1 : 0), 3)); a.setIndex(new T.BufferAttribute(idx, 1));
    const mt = new T.MeshLambertMaterial({ map: tL, normalMap: tN, normalMapType: T.ObjectSpaceNormalMap }), tapa = new T.Mesh(a, mt); G.add(tapa);
    // canto: bisel + pared, con degradado hacia abajo
    const b = km(await bin(g.b, Uint16Array)), e = await bin(g.e, Uint8Array), c = km(await bin(g.c, Uint16Array)), nb = b.length / 2, nc = c.length / 2, V = [], S = [], C = [], ring = [];
    for (let i = 0; i < nc; i++) ring.push([c[2 * i], c[2 * i + 1]]);
    let area = 0; for (let i = 0; i < nc - 1; i++) area += ring[i][0] * ring[i + 1][1] - ring[i + 1][0] * ring[i][1]; if (area < 0) ring.reverse();
    const nm = ring.map((p, i) => { const q = ring[(i - 1 + nc - 1) % (nc - 1)], r = ring[(i + 1) % (nc - 1)] || ring[1], x = r[1] - q[1], y = -(r[0] - q[0]), l = Math.hypot(x, y) || 1; return [x / l, y / l] });
    const cerca = (x, y) => { let m = 1e9, k = 0; for (let i = 0; i < nc; i++) { const d = (ring[i][0] - x) ** 2 + (ring[i][1] - y) ** 2; if (d < m) { m = d; k = i } } return nm[k] };
    for (let i = 0; i < nb; i++) { const x = b[2 * i], y = b[2 * i + 1], f = e[i], q = cerca(x, y), h = f ? .8 : .35; V.push(...P3([x, y], alt(x, y) - (f ? bisel : 0))); S.push(q[0] * h, Math.sqrt(1 - h * h), -q[1] * h); C.push(1, 1, 1) }
    const suelo = [];
    for (let i = 0; i < nc - 1; i++) { const p = ring[i], q = ring[i + 1], zp = alt(...p) - bisel, zq = alt(...q) - bisel, k = V.length / 3; for (const [w, z, s, t] of [[p, zp, nm[i], 1], [p, -9, nm[i], 0], [q, -9, nm[(i + 1) % (nc - 1)], 0], [p, zp, nm[i], 1], [q, -9, nm[(i + 1) % (nc - 1)], 0], [q, zq, nm[(i + 1) % (nc - 1)], 1]]) { if (!t) suelo.push([V.length / 3, alt(...w)]); V.push(...P3(w, z)); S.push(s[0], .12, -s[1]); const o = t ? .97 : .66; C.push(o, o, o) } }
    const w = new T.BufferGeometry(); w.setAttribute('position', new T.BufferAttribute(new Float32Array(V), 3)); w.setAttribute('normal', new T.BufferAttribute(new Float32Array(S), 3)); w.setAttribute('color', new T.BufferAttribute(new Float32Array(C), 3));
    const mw = new T.MeshLambertMaterial({ vertexColors: true, side: T.DoubleSide }), canto = new T.Mesh(w, mw); G.add(canto); for (const m of [tapa, canto]) { m.castShadow = m.receiveShadow = true; m.frustumCulled = false } esc.add(G);
    return { G, mt, mw, ring, pared(z) { const p = w.attributes.position; for (const [i, s] of suelo) p.setY(i, z == null ? s - .25 - G.position.y : z); p.needsUpdate = true } };
  }
  const foto = new Image(); foto.src = 'data:image/jpeg;base64,' + R.sat; await foto.decode(); const tS = new T.Texture(foto); tS.colorSpace = T.SRGBColorSpace; tS.anisotropy = 8; tS.needsUpdate = true;
  const suelo = await pieza(R.base, .12); suelo.mt.map = tS; suelo.mw.color.set('#e4e0f8'); suelo.pared(FONDO);
  const sombra = new T.Mesh(new T.PlaneGeometry(1400, 1400), new T.ShadowMaterial({ color: '#4a3f86', opacity: .2 })); sombra.rotation.x = -Math.PI / 2; sombra.position.y = FONDO - 3; sombra.receiveShadow = true; esc.add(sombra);
  const PZ = await Promise.all(R.z.map(async (g, i) => { if (!g.v || !zonas[i] || !zonas[i].v) return null; if (zonas[i].n !== g.n) throw Error('relieve.json no coincide con los límites'); const p = await pieza(g, .1), z = zonas[i], q = z.v; p.z = z; p.i = i; p.y = 0; p.meta = q ? .5 + 9 * (Math.min(q, 200) / 175) ** 2 : .13; if (!z.medida && q) p.meta *= .9;
    p.col = new T.Color(NEUTRO); if (q) p.col.lerp(new T.Color(op.color(q)), z.medida ? 1 : .5); p.mt.color.copy(p.col); p.mw.color.copy(p.col); return p }));
  // cuadrícula de qué zona hay en cada punto, para tocar y para saber qué queda tapado
  const cg = document.createElement('canvas'); cg.width = nx; cg.height = ny; const cx = cg.getContext('2d', { willReadFrequently: true }); cx.imageSmoothingEnabled = false;
  const traza = r => { cx.beginPath(); r.forEach(q => cx.lineTo(q[0] / AN * nx, q[1] / AL * ny)); cx.fill() }; cx.fillStyle = 'rgb(255,0,0)'; traza(suelo.ring);
  PZ.forEach(p => { if (!p) return; cx.fillStyle = `rgb(${p.i + 1},0,0)`; traza(p.ring) });
  const id = new Uint8Array(N), im = cx.getImageData(0, 0, nx, ny).data; for (let k = 0; k < N; k++) id[k] = im[k * 4 + 3] > 200 ? PZ[im[k * 4] - 1] ? im[k * 4] : 255 : 0;
  const zonaEn = (x, y) => x < 0 || y < 0 || x >= AN || y >= AL ? null : PZ[id[(y / AL * ny | 0) * nx + (x / AN * nx | 0)] - 1] || null, techo = (x, y) => { if (x < 0 || y < 0 || x >= AN || y >= AL || !id[(y / AL * ny | 0) * nx + (x / AN * nx | 0)]) return -99; const p = zonaEn(x, y); return alt(x, y) + (p ? p.y : 0) };
  // ---- cámara
  const ctl = new T.OrbitControls(cam, lienzo); Object.assign(ctl, { enableDamping: false, minPolarAngle: .12, maxPolarAngle: 1.22, screenSpacePanning: false, zoomSpeed: .9, rotateSpeed: .7 }); lienzo.style.touchAction = 'pan-y';
  let ancho = 0, alto = 0, sel = null, enc = null, pend = false, d0 = 100;
  const pinta = () => { if (pend) return; pend = true; requestAnimationFrame(() => { pend = false; ren.render(esc, cam); rotulos() }) };
  const dir = (az, po) => new T.Vector3(Math.sin(po) * Math.sin(az), Math.cos(po), Math.sin(po) * Math.cos(az));
  const AZ = -.3, PO = .80, media = r => { const m = k => { const a = r.map(q => q[k]); return (Math.min(...a) + Math.max(...a)) / 2 }; return new T.Vector3(...P3([m(0), m(1)], .6)) }, CV = media(R.valle), CR = media(suelo.ring);
  function encuadra(todo) { const ring = todo ? suelo.ring : R.valle, CEN = todo ? CR : CV; const [ml, mr, mt, mb] = op.margen ? op.margen(todo, ancho) : [0, 0, 0, 0], w = Math.max(200, ancho - ml - mr), h = Math.max(200, alto - mt - mb); let lo = 40, hi = 1500, c = [0, 0]; const v = dir(AZ, PO), H = op.holgura || 1; cam.clearViewOffset();
    for (let k = 0; k < 26; k++) { const d = (lo + hi) / 2, X = [], Y = []; cam.position.copy(CEN).addScaledVector(v, d); cam.lookAt(CEN); cam.updateMatrixWorld(); for (const q of ring) { const p = new T.Vector3(...P3(q, alt(...q))).project(cam); X.push(p.x / 2 * ancho); Y.push(-p.y / 2 * alto) }
      const m = A => [Math.min(...A), Math.max(...A)], [a, b] = m(X), [e, f] = m(Y); if (b - a <= w * H && f - e <= h * H) { hi = d; c = [(a + b) / 2, (e + f) / 2] } else lo = d }
    if (todo) return { p: cam.position.copy(CEN).addScaledVector(v, hi).clone(), t: CEN.clone(), c: [c[0] + (mr - ml) / 2, c[1] + (mb - mt) / 2] }; d0 = hi; return { p: CEN.clone().addScaledVector(v, d0), t: CEN.clone(), c: [c[0] + (mr - ml) / 2, c[1] + (mb - mt) / 2] } }
  const REG = { region: null, valle: null }; let off = [0, 0], vuelo = 0, actual = op.vista || "region";
  const situa = (p, t, o) => { off = o; cam.setViewOffset(ancho, alto, o[0], o[1], ancho, alto); cam.position.copy(p); ctl.target.copy(t); ctl.update(); pinta() };
  function vista(n, ms = 0) { actual = n; const B = REG[n]; if (!B) return; /* aún sin tamaño: se encuadra al mostrarse */ const a = { p: cam.position.clone(), t: ctl.target.clone(), c: off.slice() }, t0 = performance.now(), yo = ++vuelo; if (!ms) return situa(B.p, B.t, B.c); const f = () => { if (yo !== vuelo) return; const t = Math.min(1, (performance.now() - t0) / ms), k = t < .5 ? 4 * t ** 3 : 1 - (2 - 2 * t) ** 3 / 2; situa(a.p.clone().lerp(B.p, k), a.t.clone().lerp(B.t, k), a.c.map((x, i) => x + (B.c[i] - x) * k)); if (t < 1) requestAnimationFrame(f) }; f() }
  function inicio() { REG.region = encuadra(true); REG.valle = encuadra(false); ctl.minDistance = d0 * .22; ctl.maxDistance = REG.region.p.distanceTo(REG.region.t) * 1.15; vista(actual) }
  function mide() { const w = el.clientWidth, h = el.clientHeight; if (!w || !h || w === ancho && h === alto) return; const n = !ancho || w !== ancho; ancho = w; alto = h; ren.setPixelRatio(Math.min(2, devicePixelRatio || 1)); ren.setSize(w, h); cam.aspect = w / h; cam.updateProjectionMatrix(); if (n) inicio(); else pinta() }
  ctl.addEventListener('start', () => vuelo++); ctl.addEventListener('change', () => { const t = ctl.target; t.x = Math.max(-AN / 2, Math.min(AN / 2, t.x)); t.z = Math.max(-AL / 2, Math.min(AL / 2, t.z)); pinta() });
  // la rueda solo acerca después de tocar el mapa o con Ctrl si la página se desplaza, para no atrapar el desplazamiento de la página
  let activo = false; ctl.enableZoom = true; lienzo.addEventListener('wheel', e => { if (!activo && !e.ctrlKey && document.documentElement.scrollHeight > innerHeight + 4) e.stopImmediatePropagation() }, { capture: true }); document.addEventListener('pointerdown', e => { activo = e.target === lienzo && e.pointerType === 'mouse' }); 
  // ---- números: impresos dentro de su zona; si no caben se ocultan hasta acercarse
  const v3 = new T.Vector3(), pant = (x, y, z) => { v3.set(x - AN / 2, z, AL / 2 - y).project(cam); return [(v3.x + 1) / 2 * ancho, (1 - v3.y) / 2 * alto] };
  const dentro = (r, x, y) => { let s = false; for (let i = 0, j = r.length - 1; i < r.length; j = i++) { const [a, b] = r[i], [c, d] = r[j]; if ((b > y) !== (d > y) && x < (c - a) * (y - b) / (d - b) + a) s = !s } return s };
  const tapado = (x, y, z) => { const c = cam.position, X = c.x + AN / 2, Y = AL / 2 - c.z, L = Math.hypot(X - x, Y - y), s = (c.y - z) / L; for (let t = .6; t < 30; t += .3) { const h = techo(x + (X - x) / L * t, y + (Y - y) / L * t); if (h > z + s * t + .15) return true } return false };
  const mayor = {}; PZ.forEach(p => { if (p && p.z.medida) { const a = p.ring.reduce((s, q, i) => { const r = p.ring[(i + 1) % p.ring.length]; return s + q[0] * r[1] - r[0] * q[1] }, 0); if (!mayor[p.z.n] || a > mayor[p.z.n].a) mayor[p.z.n] = { a, p } } });
  const LB = Object.values(mayor).map(({ p }) => {
    const c = [], xs = p.ring.map(q => q[0]), ys = p.ring.map(q => q[1]), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys), st = Math.max(.35, Math.max(x1 - x0, y1 - y0) / 26);
    for (let x = x0; x <= x1; x += st) for (let y = y0; y <= y1; y += st) if (dentro(p.ring, x, y)) c.push([x, y, Math.min(...p.ring.map(q => Math.hypot(q[0] - x, q[1] - y)))]); c.sort((a, b) => b[2] - a[2]);
    const s = document.createElement('span'); s.innerHTML = `<b>${Math.round(p.z.v)}</b><i>${p.z.nombre}</i>`; if (p.z.v >= 105) s.className = 'cl'; rot.append(s); return { p, c: c.slice(0, 160), s, u: 0 } });
  const EB = (R.et || []).map(q => { const s = document.createElement('span'); s.className = q.k === 'v' ? 'vo' : 'es'; s.textContent = q.t; rot.append(s); return { ...q, s, w: 0 } });
  function rotulos() {
    const cajas = [];
    for (const L of LB) {
      const { p, c, s } = L, r = p.ring.map(q => pant(q[0], q[1], alt(...q) + p.y)), cab = (x, y, w, h) => { for (let i = 0; i <= 6; i++) { const t = i / 3 - 1; if (!dentro(r, x + t * w / 2, y - h / 2) || !dentro(r, x + t * w / 2, y + h / 2) || !dentro(r, x + (t < 0 ? -1 : 1) * w / 2, y + t * h / 2)) return false } return !r.some(q => Math.abs(q[0] - x) < w / 2 && Math.abs(q[1] - y) < h / 2) };
      let ok = null; const nl = String(Math.round(p.z.v)).length, nn = p.z.nombre.length;
      for (const [f, g] of [[25, 12.5], [21, 12], [21, 0], [17, 0], [14, 0], [11.5, 0]]) { const w = Math.max(nl * f * .6, g ? nn * g * .54 : 0) + (f < 14 ? 2 : 6), h = f * .8 + (g ? g + 5 : 0) + (f < 14 ? 1 : 4); for (const k of [L.u, ...c.keys()]) { const q = c[k]; if (!q) continue; const [x, y] = pant(q[0], q[1], alt(q[0], q[1]) + p.y); if (cab(x, y, w, h) && !tapado(q[0], q[1], alt(q[0], q[1]) + p.y)) { ok = [x, y, f, g]; L.u = k; break } } if (ok) break }
      s.hidden = !ok; if (ok) { s.style.transform = `translate(${ok[0].toFixed(1)}px,${ok[1].toFixed(1)}px) translate(-50%,-50%)`; s.style.fontSize = ok[2] + 'px'; s.lastChild.style.cssText = ok[3] ? `font-size:${ok[3]}px` : 'display:none' } L.ok = ok && { x: ok[0], y: ok[1], r }; if (ok) cajas.push([ok[0], ok[1], Math.max(nl * ok[2] * .6, ok[3] ? nn * ok[3] * .54 : 0), ok[2] + ok[3]]) }
    for (const q of EB) { const z = techo(q.x, q.y); let [x, y] = pant(q.x, q.y, z); if (q.k === "v") y -= 16; const w = q.w ||= q.s.offsetWidth || q.t.length * 9, h = 18, ok = x > w / 2 && x < ancho - w / 2 && y > h && y < alto - h && !cajas.some(c => Math.abs(c[0] - x) < (c[2] + w) / 2 + 5 && Math.abs(c[1] - y) < (c[3] + h) / 2 + 4) && !tapado(q.x, q.y, z + .4); q.s.style.visibility = ok ? "" : "hidden"; if (ok) { cajas.push([x, y, w, h]); q.s.style.transform = `translate(${x.toFixed(1)}px,${y.toFixed(1)}px) translate(-50%,-50%)` } }
  }
  // ---- tocar
  function bajo(e) { const b = lienzo.getBoundingClientRect(), o = cam.position; v3.set((e.clientX - b.left) / b.width * 2 - 1, 1 - (e.clientY - b.top) / b.height * 2, .5).unproject(cam).sub(o).normalize(); let t = (30 - o.y) / v3.y; for (let i = 0; i < 2400; i++, t += .15) { const x = o.x + v3.x * t + AN / 2, y = AL / 2 - o.z - v3.z * t, z = o.y + v3.y * t; if (z < -10) return null; if (z <= techo(x, y)) return zonaEn(x, y) } return null }
  const tono = p => { if (!p) return; const k = p === sel ? 0 : p === enc ? .16 : 0; for (const m of [p.mt, p.mw]) { m.color.copy(p.col); if (k) m.color.lerp(new T.Color('#fff'), k) } };
  const pon = (p, y) => { p.y = p.G.position.y = y; p.pared() }; let anim = 0;
  function mueve(ms) { const A = PZ.filter(Boolean).map(p => [p, p.y, p.meta + (p === sel ? .9 : 0)]).filter(a => Math.abs(a[1] - a[2]) > .001), t0 = performance.now(), yo = ++anim; const f = () => { if (yo !== anim) return; const t = ms ? Math.min(1, (performance.now() - t0) / ms) : 1, k = 1 - (1 - t) ** 3; for (const [p, a, b] of A) pon(p, a + (b - a) * k); ren.shadowMap.needsUpdate = true; pinta(); if (t < 1) requestAnimationFrame(f) }; f() }
  const quieto = matchMedia('(prefers-reduced-motion:reduce)').matches;
  function elegir(i, ms = 260) { const p = PZ[i] || null; if (p === sel) return; sel = p; mueve(quieto ? 0 : ms) }
  let ab = null; lienzo.addEventListener('pointerdown', e => ab = [e.clientX, e.clientY]);
  lienzo.addEventListener('pointerup', e => { if (ab && Math.hypot(e.clientX - ab[0], e.clientY - ab[1]) < 6) { const p = bajo(e); if (p && p.z.v) op.alTocar(p.i) } ab = null });
  lienzo.addEventListener('pointermove', e => { if (e.pointerType !== 'mouse' || e.buttons) return; const p = bajo(e), q = p && p.z.v ? p : null; lienzo.style.cursor = q ? 'pointer' : 'grab'; if (q !== enc) { const a = enc; enc = q; tono(a); tono(q); pinta() } });
  lienzo.addEventListener('pointerleave', () => { const a = enc; enc = null; tono(a); pinta() });
  lienzo.tabIndex = 0; lienzo.setAttribute('role', 'img'); lienzo.setAttribute('aria-label', 'Mapa 3D del ozono previsto. Flechas para girar, más y menos para acercar.');
  function gira(da, dp, k = 1) { const s = cam.position.clone().sub(ctl.target), r = Math.max(ctl.minDistance, Math.min(ctl.maxDistance, s.length() * k)), a = Math.atan2(s.x, s.z) + da, p = Math.max(.12, Math.min(1.22, Math.acos(s.y / s.length()) + dp)); cam.position.copy(ctl.target).addScaledVector(dir(a, p), r); ctl.update(); pinta() }
  lienzo.addEventListener('keydown', e => { const k = { ArrowLeft: [-.15, 0], ArrowRight: [.15, 0], ArrowUp: [0, -.1], ArrowDown: [0, .1], '+': [0, 0, .85], '-': [0, 0, 1.18] }[e.key]; if (k) { e.preventDefault(); gira(...k) } });
  mide(); new ResizeObserver(mide).observe(el); if (quieto) mueve(0); else mueve(1100);
  return { elegir, acercar: k => { vuelo++; gira(0, 0, k) }, gira, vista: n => vista(n, quieto ? 0 : 1100), _: { esc, PZ, LB, cam, ren, bajo, pant, alt } };
}
