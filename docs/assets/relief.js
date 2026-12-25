// Relief: a yield curve history drawn as a lit 3D surface. No dependency, WebGL2.
// Usage: Relief(canvasElement, { data, overlay, onRead, yaw, pitch, dist, target })
(function () {
  const VS = `#version 300 es
in vec3 p; in vec3 n; in vec3 q; uniform mat4 m; out vec3 N, Q, P;
void main(){ N=n; Q=q; P=p; gl_Position=m*vec4(p,1.); }`;
  // q = (time 0..1, yield in percent, wall flag)
  const FS = `#version 300 es
precision highp float; in vec3 N, Q, P; uniform vec3 eye; uniform float sel; uniform vec3 bg; out vec4 o;
vec3 ramp(float y){
  vec3 a=vec3(.149,.071,.102), b=vec3(.451,.094,.141), c=vec3(.812,.243,.133), d=vec3(.957,.588,.271), e=vec3(1.,.878,.682);
  float t=clamp(y/6.,0.,1.)*4.;
  return t<1.?mix(a,b,t):t<2.?mix(b,c,t-1.):t<3.?mix(c,d,t-2.):mix(d,e,t-3.); }
void main(){
  vec3 V=normalize(eye-P), n=normalize(N); if(dot(n,V)<0.) n=-n;
  vec3 c=ramp(Q.y);
  float l=.42+.62*max(dot(n,normalize(vec3(-.45,.8,.55))),0.);
  float rim=pow(1.-max(dot(n,V),0.),3.);
  vec3 k=c*l+c*rim*.35;
  float w=fwidth(Q.y), g=abs(fract(Q.y-.5)-.5)/max(w,1e-4);
  k=mix(k, k*.45, (1.-smoothstep(.6,1.6,g))*.8*(1.-smoothstep(.25,.6,w)));
  if(Q.z>.5) k=mix(bg, c*.34, clamp(P.y/.5,0.,1.)*.9+.1);
  float s=abs(Q.x-sel)/max(fwidth(Q.x),1e-6);
  k=mix(k, vec3(1.), (1.-smoothstep(1.2,2.2,s)));
  o=vec4(k,1.); }`;
  const SX = 3.5, SZ = 1.35, SY = .165, SUB = 4;
  const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const norm = a => { const l = Math.hypot(...a) || 1; return a.map(v => v / l); };
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  function mul(a, b) { const r = new Float32Array(16); for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) for (let k = 0; k < 4; k++) r[j * 4 + i] += a[k * 4 + i] * b[j * 4 + k]; return r; }

  window.Relief = function (canvas, opt) {
    const D = opt.data, T = D.dates.length, t0 = Date.parse(D.dates[0]), t1 = Date.parse(D.dates[T - 1]);
    const U = D.dates.map(s => (Date.parse(s) - t0) / (t1 - t0));
    const lg = D.years.map(Math.log), M = lg.map(v => (v - lg[0]) / (lg[lg.length - 1] - lg[0]));
    // Depth 0 is the front (shortest maturity). Straight lines between quoted maturities, nothing smoothed.
    const cols = []; for (let j = 0; j < M.length - 1; j++) for (let s = 0; s < SUB; s++) cols.push([j, s / SUB]); cols.push([M.length - 2, 1]);
    const K = cols.length, at = (i, c) => { const [j, f] = cols[c], v = D.values[i]; return v[j] * (1 - f) + v[j + 1] * f; };
    const zOf = c => { const [j, f] = cols[c]; return M[j] * (1 - f) + M[j + 1] * f; };
    const X = u => (u - .5) * SX, Z = v => (.5 - v) * SZ, Y = y => y * SY;
    const gl = canvas.getContext('webgl2', { antialias: true, alpha: false });
    if (!gl) { canvas.dataset.failed = '1'; return null; }
    const pos = [], nor = [], ext = [], idx = [];
    for (let i = 0; i < T; i++) for (let c = 0; c < K; c++) {
      const i0 = Math.max(0, i - 2), i1 = Math.min(T - 1, i + 2), c0 = Math.max(0, c - 1), c1 = Math.min(K - 1, c + 1);
      const a = [X(U[i1]) - X(U[i0]), Y(at(i1, c) - at(i0, c)), 0], b = [0, Y(at(i, c1) - at(i, c0)), Z(zOf(c1)) - Z(zOf(c0))];
      pos.push(X(U[i]), Y(at(i, c)), Z(zOf(c))); nor.push(...norm(cross(a, b))); ext.push(U[i], at(i, c), 0);
      if (i < T - 1 && c < K - 1) { const p = i * K + c; idx.push(p, p + 1, p + K, p + 1, p + K + 1, p + K); }
    }
    const wall = (pts, n) => { const s = pos.length / 3; pts.forEach(([x, y, z, u, v]) => { pos.push(x, y, z, x, 0, z); nor.push(...n, ...n); ext.push(u, v, 1, u, v, 1); }); for (let i = 0; i < pts.length - 1; i++) { const p = s + 2 * i; idx.push(p, p + 1, p + 2, p + 1, p + 3, p + 2); } };
    wall(U.map((u, i) => [X(u), Y(at(i, 0)), Z(0), u, at(i, 0)]), [0, 0, 1]);
    for (const [i, s] of [[0, -1], [T - 1, 1]]) wall(cols.map((_, c) => [X(U[i]), Y(at(i, c)), Z(zOf(c)), U[i], at(i, c)]), [s, 0, 0]);
    const pr = gl.createProgram();
    [[gl.VERTEX_SHADER, VS], [gl.FRAGMENT_SHADER, FS]].forEach(([t, src]) => { const s = gl.createShader(t); gl.shaderSource(s, src); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); gl.attachShader(pr, s); });
    gl.linkProgram(pr); gl.useProgram(pr);
    [['p', pos], ['n', nor], ['q', ext]].forEach(([name, arr]) => { const l = gl.getAttribLocation(pr, name); gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(arr), gl.STATIC_DRAW); gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l, 3, gl.FLOAT, false, 0, 0); });
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint32Array(idx), gl.STATIC_DRAW);
    gl.enable(gl.DEPTH_TEST);
    const u = n => gl.getUniformLocation(pr, n), bg = opt.bg || [.071, .043, .055];
    const S = { yaw: opt.yaw ?? -.42, pitch: opt.pitch ?? .5, dist: opt.dist ?? 3.6, target: opt.target || [0, .3, 0], sel: T - 1 };
    const home = { yaw: S.yaw, pitch: S.pitch }, still = matchMedia('(prefers-reduced-motion: reduce)').matches;
    let W, H, mvp, queued = false;
    function camera() {
      const v = typeof opt.view === 'function' ? opt.view(W, H) : {}, dist = v.dist ?? S.dist, tg = v.target || S.target;
      const eye = [tg[0] + dist * Math.sin(S.yaw) * Math.cos(S.pitch), tg[1] + dist * Math.sin(S.pitch), tg[2] + dist * Math.cos(S.yaw) * Math.cos(S.pitch)];
      const f = norm(sub(tg, eye)), r = norm(cross(f, [0, 1, 0])), up = cross(r, f), n = .1, far = 30, t = 1 / Math.tan(.33), as = W / H;
      const view = new Float32Array([r[0], up[0], -f[0], 0, r[1], up[1], -f[1], 0, r[2], up[2], -f[2], 0, -dot(r, eye), -dot(up, eye), dot(f, eye), 1]);
      const off = v.shift || opt.shift || [0, 0];
      const proj = new Float32Array([t / as, 0, 0, 0, 0, t, 0, 0, -off[0], -off[1], (far + n) / (n - far), -1, 0, 0, 2 * far * n / (n - far), 0]);
      mvp = mul(proj, view); return eye;
    }
    const project = (x, y, z) => { const m = mvp, w = m[3] * x + m[7] * y + m[11] * z + m[15]; return [(1 + (m[0] * x + m[4] * y + m[8] * z + m[12]) / w) / 2 * W, (1 - (m[1] * x + m[5] * y + m[9] * z + m[13]) / w) / 2 * H]; };
    function draw() {
      queued = false; const dpr = Math.min(devicePixelRatio || 1, 2); W = canvas.clientWidth; H = canvas.clientHeight;
      if (canvas.width !== Math.round(W * dpr) || canvas.height !== Math.round(H * dpr)) { canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr); }
      const eye = camera(); gl.viewport(0, 0, canvas.width, canvas.height); gl.clearColor(...bg, 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.uniformMatrix4fv(u('m'), false, mvp); gl.uniform3fv(u('eye'), eye); gl.uniform1f(u('sel'), U[S.sel]); gl.uniform3fv(u('bg'), bg);
      gl.drawElements(gl.TRIANGLES, idx.length, gl.UNSIGNED_INT, 0);
      if (opt.overlay) labels();
    }
    const ask = () => { if (!queued) { queued = true; requestAnimationFrame(draw); } };
    function labels() {
      const out = [], step = W < 700 ? 6 : 3;
      for (let y = 2008; Date.parse(y + '-01-02') <= t1; y += step) { const k = (Date.parse(y + '-01-02') - t0) / (t1 - t0), [a, b] = project(X(Math.max(k, 0)), 0, Z(0) + .06); out.push(`<span style="left:${a.toFixed(1)}px;top:${b.toFixed(1)}px">${y}</span>`); }
      for (const m of W < 700 ? ['2Y', '30Y'] : ['2Y', '10Y', '30Y']) { const j = D.tenors.indexOf(m), [a, b] = project(X(1) + .05, Y(D.values[T - 1][j]), Z(M[j])); out.push(`<span class="mat" style="left:${a.toFixed(1)}px;top:${b.toFixed(1)}px">${m}</span>`); }
      opt.overlay.innerHTML = out.join('');
    }
    function read(i) { S.sel = Math.max(0, Math.min(T - 1, i)); if (opt.onRead) opt.onRead(S.sel, D); ask(); }
    let drag = null;
    canvas.addEventListener('pointerdown', e => { drag = [e.clientX, e.clientY, S.yaw, S.pitch]; canvas.setPointerCapture(e.pointerId); });
    canvas.addEventListener('pointerup', () => { drag = null; });
    canvas.addEventListener('pointercancel', () => { drag = null; });
    canvas.addEventListener('pointermove', e => {
      if (drag) { S.yaw = Math.max(-1.1, Math.min(1.1, drag[2] - (e.clientX - drag[0]) * .004)); if (e.pointerType === 'mouse') S.pitch = Math.max(.15, Math.min(1.2, drag[3] + (e.clientY - drag[1]) * .004)); ask(); return; }
      if (e.pointerType !== 'mouse' || !mvp) return;
      const b = canvas.getBoundingClientRect(), mx = e.clientX - b.left, my = e.clientY - b.top; let best = 40 * 40, hit = -1;
      for (let i = 0; i < T; i += 2) for (let c = 0; c < K; c += SUB) { const [a, d] = project(X(U[i]), Y(at(i, c)), Z(zOf(c))), q = (a - mx) ** 2 + (d - my) ** 2; if (q < best) { best = q; hit = i; } }
      if (hit >= 0 && hit !== S.sel) read(hit);
    });
    new ResizeObserver(ask).observe(canvas);
    // One slow settling move at load, then the surface only answers the reader.
    if (!still) { const from = home.yaw + .3, start = performance.now(), tick = now => { const k = Math.max(0, Math.min(1, (now - start) / 1400)), e = 1 - Math.pow(1 - k, 4); if (drag) return; S.yaw = from + (home.yaw - from) * e; draw(); if (k < 1) requestAnimationFrame(tick); }; S.yaw = from; requestAnimationFrame(tick); }
    read(T - 1);
    return { read, count: T, state: S, draw: ask };
  };
})();
