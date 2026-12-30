/* Estaciones como columnas 3D. Uso: Columnas3D(contenedor, estaciones, {color, alTocar}) -> {elegir(id), ordenar(modo)}
   Altura = máximo previsto; parte transparente = hasta dónde podría subir; aro = lo medido hoy. */
function Columnas3D(el, est, op) {
  const T = T3, TOPE = Math.max(100, ...est.map(e => e.b)), K = Math.min(.14, 17 / TOPE), R = .86, PASO = 2.3, N = est.length, MED = (N - 1) / 2, quieto = matchMedia('(prefers-reduced-motion:reduce)').matches;
  const ren = new T.WebGLRenderer({ antialias: true, alpha: true }); ren.toneMapping = T.NoToneMapping; ren.shadowMap.enabled = true; ren.shadowMap.type = T.PCFSoftShadowMap;
  const lienzo = ren.domElement, rot = document.createElement('div'); rot.className = 'rot'; el.append(lienzo, rot); lienzo.style.touchAction = 'pan-y';
  const esc = new T.Scene(), cam = new T.PerspectiveCamera(11, 1, 5, 1500), sol = new T.DirectionalLight('#fffaf4', Math.PI * .78), cielo = new T.HemisphereLight('#f6f4ff', '#c9c0de', Math.PI * .5);
  sol.position.set(-26, 44, 34); sol.castShadow = true; sol.shadow.mapSize.set(2048, 2048); Object.assign(sol.shadow.camera, { left: -36, right: 36, top: 30, bottom: -30, near: 5, far: 160 }); sol.shadow.radius = 4; sol.shadow.normalBias = .05; esc.add(sol, cielo);
  const arco = x => 6 * (x / (MED * PASO)) ** 2, malla = (g, m) => { const o = new T.Mesh(g, m); esc.add(o); return o };
  // cilindro con el borde de arriba redondeado
  const cil = (h, r, b) => { const p = [[.0001, 0], [r, 0], [r, Math.max(0, h - b)]]; for (let i = 1; i <= 6; i++) { const a = i / 6 * Math.PI / 2; p.push([r - b + b * Math.cos(a), h - b + b * Math.sin(a)]) } p.push([.0001, h]); return new T.LatheGeometry(p.map(q => new T.Vector2(...q)), 48) };
  // cinta que sigue el arco: sirve de suelo y de líneas de referencia
  const cinta = (f, m) => { const v = [], ix = [], n = 80; for (let i = 0; i <= n; i++) { const x = (i / n * 2 - 1) * (MED * PASO + 1.9); for (const [y, z] of f) v.push(x, y, arco(x) + z); if (i < n) { const k = 2 * i; ix.push(k, k + 1, k + 2, k + 1, k + 3, k + 2) } } const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(new Float32Array(v), 3)); g.setIndex(ix); g.computeVertexNormals(); return malla(g, m) };
  const base = new T.MeshLambertMaterial({ color: op.suelo || '#ffffff', side: T.DoubleSide }); cinta([[0, -1.7], [0, 2.1]], base).receiveShadow = true;
  const piso = malla(new T.PlaneGeometry(300, 200), new T.ShadowMaterial({ color: '#4a3f86', opacity: .16 })); piso.rotation.x = -Math.PI / 2; piso.position.y = -.05; piso.receiveShadow = true;
  const guias = [[58, 'Buena<br>hasta 58'], [90, 'Aceptable<br>hasta 90'], [135, 'Mala<br>hasta 135'], [175, 'Muy mala<br>hasta 175']].filter(g => g[0] <= TOPE + 12);
  const et = (c, h) => { const s = document.createElement('span'); s.className = c; s.innerHTML = h; rot.append(s); return s };
  for (const g of guias) { g.m = cinta([[g[0] * K - .035, -1.7], [g[0] * K + .035, -1.7]], new T.MeshLambertMaterial({ color: '#8d86b8', emissive: '#8d86b8', emissiveIntensity: .5, side: T.DoubleSide })); g.s = et('gu', g[1]) }
  const C = est.map((e, i) => {
    const G = new T.Group(), col = new T.Color(op.color(e.p)), a = new T.Mesh(cil(e.p * K, R, .22), new T.MeshLambertMaterial({ color: col })), v = new T.Mesh(cil((e.b - e.p) * K, R * .96, .2), new T.MeshLambertMaterial({ color: col, transparent: true, opacity: .3, depthWrite: false })), h = new T.Mesh(cil(.13, R + .07, .05), new T.MeshLambertMaterial({ color: '#141416' }));
    v.position.y = e.p * K; h.position.y = e.hoy * K; a.castShadow = a.receiveShadow = true; G.add(a, v); if (e.hoy != null) G.add(h); esc.add(G);
    return { e, G, x: (i - MED) * PASO, ade: 0, i, num: et('nu' + (e.p >= 105 ? ' cl' : ''), ''), nom: et('no', e.c || e.n) }
  });
  const ctl = new T.OrbitControls(cam, lienzo); Object.assign(ctl, { enableDamping: false, enablePan: false, enableZoom: false, minAzimuthAngle: -.75, maxAzimuthAngle: .75, minPolarAngle: .75, maxPolarAngle: 1.45, rotateSpeed: .5 });
  let sel = null, modo = 'mayor', an = 0, al = 0, S = 1, pend = false, vuelo = 0; const v3 = new T.Vector3(), pr = (x, y, z) => { v3.set(x, y, z).project(cam); return [(v3.x + 1) / 2 * an, (1 - v3.y) / 2 * al] };
  const pon = (s, x, y) => { s.hidden = false; s.style.transform = `translate(${x}px,${y}px) translate(-50%,-50%)` };
  function rotulos() {
    const ocup = []; for (const g of guias) { const x = -(MED * PASO + 1.9), p = pr(x, g[0] * K * S, arco(x) - 1.7); g.s.hidden = false; g.s.style.transform = `translate(${p[0] - 12}px,${p[1]}px) translate(-100%,-50%)` }
    for (const c of C) {
      const z = arco(c.x), n = pr(c.x, Math.min(c.e.p, c.e.hoy ?? 999) * K * S - 1.05, z + c.ade), d = c.e.p - c.e.hoy; c.num.textContent = modo === 'cambio' ? (d >= 0 ? '+' : '−') + Math.abs(Math.round(d)) : Math.round(c.e.p); pon(c.num, ...n);
      // el nombre se ancla al suelo, no a la columna: elegir una no mueve ningún nombre
      const q = pr(c.x, 0, z + R + .5); c.q = q; if (c.nv != null) pon(c.nom, q[0], q[1] + c.nv);
    }
  }
  // Reparte los nombres en filas sin que se pisen. Solo al terminar de ordenar, girar o cambiar de tamaño, nunca en cada fotograma.
  function reparte() {
    if (!an) return;
    for (const c of C) if (!c.w) { c.nom.hidden = false; c.w = c.nom.offsetWidth; c.h = c.nom.offsetHeight }
    const orden = [...C].sort((a, b) => a.i - b.i), filas = [18, 54, 90, 36, 72, 106]; let mejor = null;
    for (const prim of [orden, [...orden].reverse(), [...orden].sort((a, b) => b.w - a.w), [...orden].sort((a, b) => a.i % 3 - b.i % 3 || a.i - b.i)]) for (const paso of [2, 3]) {
      const ocup = [], r = new Map(); let n = 0;
      for (const c of prim) { const q = c.q, k = c.i % paso; for (const dy of [filas[k], ...filas.filter((_, j) => j !== k)]) { const b = [q[0] - c.w / 2 - 1, q[1] + dy - c.h / 2, q[0] + c.w / 2 + 1, q[1] + dy + c.h / 2]; if (b[0] < 0 || b[2] > an || b[3] > al || ocup.some(o => o[0] < b[2] && b[0] < o[2] && o[1] < b[3] && b[1] < o[3])) continue; ocup.push(b); r.set(c, dy); n++; break } }
      if (!mejor || n > mejor.n) mejor = { n, r }; if (n === C.length) break;
    }
    for (const c of C) { c.cabe = mejor.r.has(c); c.nv = c.cabe ? mejor.r.get(c) : Math.min(18, al - c.q[1] - c.h / 2 - 2) }
    muestra(); rotulos(); rot.classList.remove('mov');
  }
  // si el nombre elegido no tiene hueco propio (columnas muy giradas), se apartan los que quedarían debajo
  const muestra = () => { const pisa = c => sel && !sel.cabe && c !== sel && Math.abs(c.q[0] - sel.q[0]) < (c.w + sel.w) / 2 + 2 && Math.abs(c.q[1] + c.nv - sel.q[1] - sel.nv) < (c.h + sel.h) / 2 + 2; for (const c of C) c.nom.style.visibility = c === sel || c.cabe && !pisa(c) ? '' : 'hidden' };
  const pinta = () => { if (pend || !an) return; pend = true; requestAnimationFrame(() => { pend = false; ren.render(esc, cam); rotulos() }) };
  function encuadra() {
    // en pantallas bajas las columnas se acortan para seguir ocupando todo el ancho
    S = Math.max(.58, Math.min(1, ((al - 118) / (an - 188) * 2 * (MED * PASO + 1.9) - 3) / (TOPE * K))); for (const c of C) c.G.scale.y = S; for (const g of guias) g.m.scale.y = S;
    const az = ctl.getAzimuthalAngle() || 0, po = an && cam.userData.ya ? ctl.getPolarAngle() : 1.27, X = MED * PASO + 1.9, H = TOPE * K * S, pts = []; cam.userData.ya = true;
    for (let i = -6; i <= 6; i++) { const x = X * i / 6; pts.push([x, 0, arco(x) + 2.1], [x, H, arco(x)]) }
    cam.aspect = an / al; const m = [128, 60, 22, al < 420 ? 104 : 116], c = new T.Vector3(0, H / 2, 2); let D = 160;
    for (let k = 0; k < 20; k++) { cam.position.set(c.x + D * Math.sin(po) * Math.sin(az), c.y + D * Math.cos(po), c.z + D * Math.sin(po) * Math.cos(az)); cam.lookAt(c); cam.updateMatrixWorld(); cam.updateProjectionMatrix(); let a = 1e9, b = -1e9, u = 1e9, d = -1e9; for (const p of pts) { const [x, y] = pr(...p); a = Math.min(a, x); b = Math.max(b, x); u = Math.min(u, y); d = Math.max(d, y) } const e = Math.max((b - a) / (an - m[0] - m[1]), (d - u) / (al - m[2] - m[3])), px = 2 * D * Math.tan(cam.fov * Math.PI / 360) / al; c.y -= ((u + d) / 2 - (m[2] + al - m[3]) / 2) * px * .9; D *= e }
    cam.position.set(c.x + D * Math.sin(po) * Math.sin(az), c.y + D * Math.cos(po), c.z + D * Math.sin(po) * Math.cos(az)); ctl.target.copy(c); ctl.update(); pinta();
  }
  function mueve(orden) {
    if (orden) rot.classList.add('mov');
    const v = ++vuelo, de = C.map(c => [c.x, c.ade]), a = C.map(c => [(c.i - MED) * PASO, c === sel ? 1 : 0]), t0 = performance.now(), dur = quieto || !an ? 0 : 650;
    const paso = t => { if (v !== vuelo) return; const u = dur ? Math.min(1, Math.max(0, (t - t0) / dur)) : 1, s = 1 - (1 - u) ** 3; C.forEach((c, i) => { c.x = de[i][0] + (a[i][0] - de[i][0]) * s; c.ade = de[i][1] + (a[i][1] - de[i][1]) * s; c.G.position.set(c.x, 0, arco(c.x) + c.ade) }); pinta(); if (u < 1) requestAnimationFrame(paso); else if (rot.classList.contains('mov')) { rotulos(); reparte() } }; paso(t0);
  }
  ctl.addEventListener('change', pinta); let giro = false;
  ctl.addEventListener('change', () => { if (giro) rot.classList.add('mov') }); ctl.addEventListener('start', () => giro = true); ctl.addEventListener('end', () => { giro = false; if (rot.classList.contains('mov')) { cam.updateMatrixWorld(); rotulos(); reparte() } });
  let p0 = null; lienzo.addEventListener('pointerdown', e => p0 = [e.clientX, e.clientY]);
  const bajo = e => { const b = lienzo.getBoundingClientRect(), x = e.clientX - b.left, y = e.clientY - b.top; let m = null, d = 1e9; for (const c of C) { const z = arco(c.x) + c.ade, s = pr(c.x, 0, z), t = pr(c.x, c.e.b * K * S, z), r = Math.abs(pr(c.x + R, 0, z)[0] - s[0]) + 3, f = Math.max(0, Math.min(1, (s[1] - y) / (s[1] - t[1]))), cx = s[0] + (t[0] - s[0]) * f, q = Math.abs(x - cx); if (y < s[1] + 74 && y > t[1] - 8 && q < r + 4 && q < d) { d = q; m = c } } return m };
  lienzo.addEventListener('pointerup', e => { if (p0 && Math.hypot(e.clientX - p0[0], e.clientY - p0[1]) < 6) { const c = bajo(e); if (c) op.alTocar(c.e.id) } p0 = null });
  lienzo.addEventListener('pointermove', e => { if (!e.buttons) lienzo.style.cursor = bajo(e) ? 'pointer' : 'grab' });
  new ResizeObserver(() => { const w = el.clientWidth, h = el.clientHeight; if (!w || !h || w === an && h === al) return; an = w; al = h; ren.setPixelRatio(Math.min(2, devicePixelRatio)); ren.setSize(an, al); encuadra(); for (const c of C) c.w = 0; cam.updateMatrixWorld(); rotulos(); reparte() }).observe(el);
  mueve(); document.fonts.ready.then(() => { for (const c of C) c.w = 0; if (an) { rotulos(); reparte() } });
  return {
    elegir(id) { sel = C.find(c => c.e.id === id) || null; for (const c of C) c.nom.classList.toggle('on', c === sel); if (C[0].q) muestra(); mueve() },
    ordenar(m) { modo = m; const f = { mayor: c => -c.e.p, cambio: c => -(c.e.p - c.e.hoy), norte: c => -c.e.lat }[m]; [...C].sort((a, b) => f(a) - f(b)).forEach((c, i) => c.i = i); mueve(true) },
    suelo(c) { base.color.set(c); if (an) pinta() },
    _: { C, cam, ren, esc, bajo }
  };
}
