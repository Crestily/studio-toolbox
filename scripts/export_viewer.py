# One self-contained HTML page showing a set of meshes in soft clay light, drag to rotate, scroll or
# pinch to zoom. No external loads: the geometry is packed into the page, the renderer is plain WebGL.
# General: any meshes in gl coordinates (x right, y up, z toward the viewer), each with a colour.
# python3 scripts/export_viewer.py OUT.html --mesh name=/tmp/mc_form.npz:0.86,0.84,0.80 --mesh eye=/tmp/mc_eye.npz:0.96,0.95,0.97
import sys, base64, json
import numpy as np

out = sys.argv[1]
specs = []; _a = sys.argv[2:]
for _i, _t in enumerate(_a):
    if _t == '--mesh' and _i + 1 < len(_a):
        specs.append(_a[_i + 1])
title = 'studio mesh'

def pack(path):
    # path may name the extracted mesh plus a relaxed vertex file, as mesh_scene.py caches them
    if '|' in path:
        path, rx = path.split('|')
    else:
        rx = None
    d = np.load(path)
    v = np.asarray(d['v'], np.float64) if rx is None else np.load(rx)
    d = {'v': v, 'f': d['f']}
    f = np.asarray(d['f'], np.int64)
    # world (front -x, up +z) to gl (right +x, up +y, toward viewer +z): a proper rotation, so winding stays
    g = np.stack([-v[:, 1], v[:, 2], -v[:, 0]], 1)
    lo = g.min(0); hi = g.max(0)
    return g, f, lo, hi

parts, LO, HI = [], None, None
for sp in specs:
    head, col = sp.split(':')
    name, path = head.split('=', 1)
    g, f, lo, hi = pack(path)
    LO = lo if LO is None else np.minimum(LO, lo); HI = hi if HI is None else np.maximum(HI, hi)
    c = np.array([float(x) for x in col.split(',')])
    parts.append((name, g, f, c))

centre = (LO + HI) / 2.0
extent = float(np.max(HI - LO))
scale = 1.0 / (extent / 2.0)          # normalise so the model spans about -1..1
data = {'centre': centre.tolist(), 'radius': 1.0, 'parts': []}
for name, g, f, c in parts:
    p = ((g - centre) * scale).astype(np.float32)
    q = np.round(p * 32000.0).astype(np.int16)         # 1/32000 of half the model: well under 0.01 mm
    idx = f.astype(np.uint32).ravel()
    data['parts'].append({'name': name, 'n': int(len(q)), 'ni': int(len(idx)),
                          'pos': base64.b64encode(q.tobytes()).decode(),
                          'idx': base64.b64encode(idx.tobytes()).decode(),
                          'color': c.tolist()})
js = json.dumps(data, separators=(',', ':'))

HTML = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<title>__TITLE__</title>
<style>
  html,body{margin:0;height:100%;background:#f2f0ec;overflow:hidden;touch-action:none;
    font:14px/1.4 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;color:#5b5550}
  #c{display:block;width:100vw;height:100vh;touch-action:none;cursor:grab}
  #c.drag{cursor:grabbing}
  #hint{position:fixed;left:0;right:0;bottom:14px;text-align:center;pointer-events:none;
    font-size:13px;letter-spacing:.02em;opacity:.55}
  #err{position:fixed;inset:0;display:none;align-items:center;justify-content:center;padding:24px;text-align:center}
</style></head>
<body>
<canvas id="c"></canvas>
<div id="hint">drag to rotate &nbsp;·&nbsp; scroll or pinch to zoom</div>
<div id="err">This page needs WebGL, which this browser did not give it.</div>
<script>
const DATA = __DATA__;
const cv = document.getElementById('c');
const gl = cv.getContext('webgl', {antialias:true, alpha:false, preserveDrawingBuffer:true})
        || cv.getContext('experimental-webgl', {antialias:true});
if (!gl) { document.getElementById('err').style.display = 'flex'; }
const extIdx32 = gl ? gl.getExtension('OES_element_index_uint') : null;

const VS = `
attribute vec3 aPos; attribute vec3 aNrm;
uniform mat4 uMVP; uniform mat3 uNM;
varying vec3 vN; varying vec3 vV;
void main(){ vN = uNM * aNrm; vec4 p = uMVP * vec4(aPos, 1.0);
  vV = -p.xyz; gl_Position = p; }`;
const FS = `
precision highp float;
varying vec3 vN; varying vec3 vV;
uniform vec3 uColor; uniform float uWrap, uAmb, uKey, uFill, uRim;
const vec3 SKY = vec3(0.74, 0.75, 0.82);
const vec3 GND = vec3(0.76, 0.68, 0.58);
void main(){
  vec3 N = normalize(vN);
  vec3 L = normalize(vec3(-0.55, 0.45, 0.70));   /* studio key, fixed to the viewer */
  vec3 F = normalize(vec3(0.75, -0.35, 0.20));
  float diff = pow(clamp((dot(N, L) + uWrap) / (1.0 + uWrap), 0.0, 1.0), 1.15);
  float ndf = clamp(dot(N, F), 0.0, 1.0);
  float hemi = clamp(0.5 + 0.5 * N.y, 0.0, 1.0);
  vec3 amb = GND + (SKY - GND) * hemi;
  vec3 col = uColor * (amb * uAmb + diff * uKey + ndf * uFill);
  col += SKY * uRim * pow(1.0 - clamp(dot(N, normalize(vV)), 0.0, 1.0), 3.0);
  gl_FragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
}`;

function sh(t, src){ const s = gl.createShader(t); gl.shaderSource(s, src); gl.compileShader(s);
  if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); return s; }
let prog;
if (gl) {
  prog = gl.createProgram();
  gl.attachShader(prog, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, FS));
  gl.linkProgram(prog); gl.useProgram(prog);
  gl.enable(gl.DEPTH_TEST); gl.clearColor(0.949, 0.937, 0.914, 1.0);
}

function b64(s){ const bin = atob(s), n = bin.length, a = new Uint8Array(n);
  for (let i = 0; i < n; i++) a[i] = bin.charCodeAt(i); return a.buffer; }

function buildMesh(part){
  const q = new Int16Array(b64(part.pos));
  const n = part.n, pos = new Float32Array(n * 3);
  for (let i = 0; i < n * 3; i++) pos[i] = q[i] / 32000.0;
  const idx = new Uint32Array(b64(part.idx));
  const nrm = new Float32Array(n * 3);
  for (let t = 0; t < idx.length; t += 3){
    const a = idx[t]*3, b = idx[t+1]*3, c = idx[t+2]*3;
    const ux = pos[b]-pos[a], uy = pos[b+1]-pos[a+1], uz = pos[b+2]-pos[a+2];
    const vx = pos[c]-pos[a], vy = pos[c+1]-pos[a+1], vz = pos[c+2]-pos[a+2];
    const nx = uy*vz-uz*vy, ny = uz*vx-ux*vz, nz = ux*vy-uy*vx;
    nrm[a]+=nx; nrm[a+1]+=ny; nrm[a+2]+=nz;
    nrm[b]+=nx; nrm[b+1]+=ny; nrm[b+2]+=nz;
    nrm[c]+=nx; nrm[c+1]+=ny; nrm[c+2]+=nz;
  }
  for (let i = 0; i < n*3; i += 3){
    const l = Math.hypot(nrm[i], nrm[i+1], nrm[i+2]) || 1;
    nrm[i] /= l; nrm[i+1] /= l; nrm[i+2] /= l;
  }
  const vb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, vb); gl.bufferData(gl.ARRAY_BUFFER, pos, gl.STATIC_DRAW);
  const nb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, nb); gl.bufferData(gl.ARRAY_BUFFER, nrm, gl.STATIC_DRAW);
  const ib = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib);
  const big = (part.ni > 65535 || n > 65535) && !!extIdx32;
  const ind = big ? idx : (n > 65535 ? idx : new Uint16Array(idx));
  gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, ind, gl.STATIC_DRAW);
  return {vb, nb, ib, count: part.ni, type: big ? gl.UNSIGNED_INT : gl.UNSIGNED_SHORT,
          color: part.color};
}
const meshes = gl ? DATA.parts.map(buildMesh) : [];

/* ---- orbit ---- */
let yaw = -0.42, pitch = 0.06, zoom = 1.0;   // zoom multiplies the fitted distance, so any aspect fits
const FOV = 0.60;
function persp(fovy, aspect, near, far){
  const f = 1 / Math.tan(fovy / 2), nf = 1 / (near - far);
  return new Float32Array([f/aspect,0,0,0, 0,f,0,0, 0,0,(far+near)*nf,-1, 0,0,2*far*near*nf,0]);
}
function lookAt(eye, ctr, up){
  let zx = eye[0]-ctr[0], zy = eye[1]-ctr[1], zz = eye[2]-ctr[2];
  let l = Math.hypot(zx,zy,zz) || 1; zx/=l; zy/=l; zz/=l;
  let xx = up[1]*zz - up[2]*zy, xy = up[2]*zx - up[0]*zz, xz = up[0]*zy - up[1]*zx;
  l = Math.hypot(xx,xy,xz) || 1; xx/=l; xy/=l; xz/=l;
  const yx = zy*xz - zz*xy, yy = zz*xx - zx*xz, yz = zx*xy - zy*xx;
  return new Float32Array([xx,yx,zx,0, xy,yy,zy,0, xz,yz,zz,0,
    -(xx*eye[0]+xy*eye[1]+xz*eye[2]), -(yx*eye[0]+yy*eye[1]+yz*eye[2]), -(zx*eye[0]+zy*eye[1]+zz*eye[2]), 1]);
}
function mul(a,b){ const o = new Float32Array(16);
  for (let i=0;i<4;i++) for (let j=0;j<4;j++){ let s=0; for (let k=0;k<4;k++) s += a[k*4+j]*b[i*4+k]; o[i*4+j]=s; }
  return o; }
function rotM(yaw, pitch){
  const cy=Math.cos(yaw), sy=Math.sin(yaw), cp=Math.cos(pitch), sp=Math.sin(pitch);
  // pitch about x, then yaw about y
  return new Float32Array([cy,0,-sy, 0,1,0, sy,0,cy]).map ? null : null;
}
function modelM(yaw, pitch){
  const cy=Math.cos(yaw), sy=Math.sin(yaw), cp=Math.cos(pitch), sp=Math.sin(pitch);
  const Ry = [cy,0,-sy, 0,1,0, sy,0,cy];                 // column-major 3x3
  const Rx = [1,0,0, 0,cp,sp, 0,-sp,cp];
  const m = new Float32Array(9);
  for (let i=0;i<3;i++) for (let j=0;j<3;j++){ let s=0; for (let k=0;k<3;k++) s += Ry[k*3+j]*Rx[i*3+k]; m[i*3+j]=s; }
  return m;
}

let dragging = false, lastX = 0, lastY = 0, pinch = 0;
function down(x, y){ dragging = true; lastX = x; lastY = y; cv.classList.add('drag'); }
function move(x, y){ if(!dragging) return;
  yaw += (x - lastX) * 0.008; pitch += (y - lastY) * 0.008;
  pitch = Math.max(-1.35, Math.min(1.35, pitch)); lastX = x; lastY = y; draw(); }
function up(){ dragging = false; cv.classList.remove('drag'); }
cv.addEventListener('mousedown', e => down(e.clientX, e.clientY));
window.addEventListener('mousemove', e => move(e.clientX, e.clientY));
window.addEventListener('mouseup', up);
cv.addEventListener('wheel', e => { e.preventDefault();
  zoom = Math.max(0.45, Math.min(2.2, zoom * Math.exp(e.deltaY * 0.0012))); draw(); }, {passive:false});
cv.addEventListener('touchstart', e => {
  if (e.touches.length === 1) down(e.touches[0].clientX, e.touches[0].clientY);
  else if (e.touches.length === 2){ dragging = false;
    pinch = Math.hypot(e.touches[0].clientX - e.touches[1].clientX, e.touches[0].clientY - e.touches[1].clientY); }
  e.preventDefault(); }, {passive:false});
cv.addEventListener('touchmove', e => {
  if (e.touches.length === 1) move(e.touches[0].clientX, e.touches[0].clientY);
  else if (e.touches.length === 2){
    const d = Math.hypot(e.touches[0].clientX - e.touches[1].clientX, e.touches[0].clientY - e.touches[1].clientY);
    if (pinch > 0) zoom = Math.max(0.45, Math.min(2.2, zoom * pinch / d));
    pinch = d; draw(); }
  e.preventDefault(); }, {passive:false});
cv.addEventListener('touchend', e => { up(); pinch = 0; e.preventDefault(); }, {passive:false});

function draw(){
  if (!gl) return;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const W = Math.round(cv.clientWidth * dpr), H = Math.round(cv.clientHeight * dpr);
  if (cv.width !== W || cv.height !== H){ cv.width = W; cv.height = H; }
  gl.viewport(0, 0, W, H);
  gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  const cp = Math.cos(pitch), sp = Math.sin(pitch);
  // frame the model on any aspect: fit the height and the width, then apply the user's zoom
  const half = Math.tan(FOV / 2);
  const fit = Math.max(1.15 / half, 1.05 / (half * (W / H)));
  const dist = fit * zoom;
  const eye = [Math.sin(yaw) * cp * dist, sp * dist, Math.cos(yaw) * cp * dist];
  const view = lookAt(eye, [0, 0, 0], [0, 1, 0]);
  const proj = persp(FOV, W / H, 0.1, 100);
  const M = modelM(yaw, pitch);
  const VP = mul(proj, view);
  const uMVP = gl.getUniformLocation(prog, 'uMVP'), uNM = gl.getUniformLocation(prog, 'uNM');
  gl.uniformMatrix4fv(uMVP, false, VP);
  gl.uniformMatrix3fv(uNM, false, M);
  gl.uniform1f(gl.getUniformLocation(prog, 'uWrap'), 0.60);
  gl.uniform1f(gl.getUniformLocation(prog, 'uAmb'), 0.42);
  gl.uniform1f(gl.getUniformLocation(prog, 'uKey'), 0.60);
  gl.uniform1f(gl.getUniformLocation(prog, 'uFill'), 0.14);
  gl.uniform1f(gl.getUniformLocation(prog, 'uRim'), 0.10);
  const aPos = gl.getAttribLocation(prog, 'aPos'), aNrm = gl.getAttribLocation(prog, 'aNrm');
  const uColor = gl.getUniformLocation(prog, 'uColor');
  for (const m of meshes){
    gl.bindBuffer(gl.ARRAY_BUFFER, m.vb); gl.enableVertexAttribArray(aPos);
    gl.vertexAttribPointer(aPos, 3, gl.FLOAT, false, 0, 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, m.nb); gl.enableVertexAttribArray(aNrm);
    gl.vertexAttribPointer(aNrm, 3, gl.FLOAT, false, 0, 0);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, m.ib);
    gl.uniform3fv(uColor, m.color);
    gl.drawElements(gl.TRIANGLES, m.count, m.type, 0);
    const e = gl.getError();
    if (e) document.getElementById('hint').textContent = 'gl error ' + e + ' on ' + m.count;
  }
}
window.addEventListener('resize', draw);
if (gl) draw();
</script></body></html>"""

html = HTML.replace('__TITLE__', title).replace('__DATA__', js)
open(out, 'w').write(html)
print(out, '%.2f MB' % (len(html) / 1e6), 'parts', [(p['name'], p['n'], p['ni']) for p in data['parts']])
