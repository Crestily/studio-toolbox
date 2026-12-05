"""General mesh path for the studio: bake a scene's distance field into a voxel grid once,
extract one closed triangle mesh with marching cubes, and write a self-contained HTML viewer
that draws that mesh as a smooth shaded solid (orbit / zoom / pan, no splat speckle).

No object knowledge lives here: a scene module supplies distance-field objects plus bounds.

usage:  python3 meshtool.py <scene_module> <out_html> [res] [--obj out.obj]
"""
import sys, os, time, json, base64
import numpy as np
from scipy import ndimage

# ---------------------------------------------------------------- 1. bake the field
def bake(objs, lo, hi, res=0.025, pad=0.05, chunk=300000):
    """Sample the min of every object's distance field on a regular grid. Returns grid, origin, res."""
    lo = np.asarray(lo, float) - pad
    hi = np.asarray(hi, float) + pad
    n = np.maximum(np.ceil((hi - lo) / res).astype(int), 1)
    ax = [lo[i] + np.arange(n[i]) * res for i in range(3)]
    X, Y, Z = np.meshgrid(ax[0], ax[1], ax[2], indexing='ij')
    P = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
    d = np.full(len(P), 1e9)
    for o in objs:
        sdf = o.sdf if hasattr(o, 'sdf') else o
        for i in range(0, len(P), chunk):
            d[i:i + chunk] = np.minimum(d[i:i + chunk], sdf(P[i:i + chunk]))
    return dict(grid=d.reshape(n).astype('float32'), origin=lo, res=res, n=n)


# ---------------------------------------------------------------- 2. marching cubes
def mesh_from_grid(bk, level=0.0, smooth_normals=True):
    """Closed indexed triangle mesh from the baked field, with smooth normals taken from the
    field gradient (not from the cube steps, so facets do not show)."""
    import iso1                      # numpy-only marching tetrahedra: no skimage, so this cannot stop running silently
    g = bk['grid'].astype(np.float32)
    res = bk['res']
    verts, faces = iso1.isosurface(g, lo=bk['origin'], h=res, level=level)
    verts = verts.astype(np.float32)
    faces = faces.astype(np.uint32)
    if smooth_normals:
        grad = np.gradient(g, res)                     # d/dx, d/dy, d/dz, axis order (x,y,z)
        idx = (verts - np.asarray(bk['origin'], np.float32)) / res
        n = np.stack([ndimage.map_coordinates(gr, idx.T, order=1, mode='nearest') for gr in grad], 1)
        ln = np.linalg.norm(n, axis=1)
        ln[ln < 1e-9] = 1.0
        n = (n / ln[:, None]).astype(np.float32)
    else:
        n = _n.astype(np.float32)
    # orientation: the field gradient points outward, so flip the winding if it disagrees
    a, b, c = verts[faces[:, 0]], verts[faces[:, 1]], verts[faces[:, 2]]
    fn = np.cross(b - a, c - a)
    agree = np.einsum('ij,ij->i', fn, n[faces[:, 0]]).sum()
    if agree < 0:
        faces = faces[:, [0, 2, 1]]
    return verts, faces, n


# ---------------------------------------------------------------- 3. export
def write_obj(path, verts, faces, normals=None):
    with open(path, 'w') as f:
        f.write('# studio mesh\n')
        for v in verts:
            f.write('v %.4f %.4f %.4f\n' % (v[0], v[1], v[2]))
        if normals is not None:
            for v in normals:
                f.write('vn %.4f %.4f %.4f\n' % (v[0], v[1], v[2]))
        for t in faces + 1:
            if normals is None:
                f.write('f %d %d %d\n' % (t[0], t[1], t[2]))
            else:
                f.write('f %d//%d %d//%d %d//%d\n' % (t[0], t[0], t[1], t[1], t[2], t[2]))
    return os.path.getsize(path)


def _b64(a):
    return base64.b64encode(np.ascontiguousarray(a).tobytes()).decode('ascii')


def write_viewer(path, verts, faces, normals, title='studio mesh', stats=None):
    """Self-contained HTML: uint16-quantised positions, int8 normals, uint32 indices,
    drawn as one smooth-shaded solid with orbit / wheel-zoom / right-drag pan."""
    lo = verts.min(0).astype(np.float64)
    hi = verts.max(0).astype(np.float64)
    span = np.maximum(hi - lo, 1e-6)
    q = np.clip(np.round((verts - lo) / span * 65535.0), 0, 65535).astype('<u2')
    nn = np.clip(np.round(normals * 127.0), -127, 127).astype('<i1')
    idx = faces.astype('<u4')
    pos_b64, nrm_b64, idx_b64 = _b64(q), _b64(nn), _b64(idx)
    meta = dict(lo=lo.tolist(), span=span.tolist(), nverts=int(len(verts)), ntris=int(len(faces)),
                title=title, stats=stats or {})
    html = _HTML.replace('__META__', json.dumps(meta)) \
                .replace('__POS__', pos_b64).replace('__NRM__', nrm_b64).replace('__IDX__', idx_b64)
    with open(path, 'w') as f:
        f.write(html)
    return os.path.getsize(path)


_HTML = r"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>__TITLE__</title>
<style>
 html,body{margin:0;height:100%;overflow:hidden;background:#0e1013;font:13px/1.4 -apple-system,Segoe UI,Roboto,sans-serif;color:#c9ced6}
 #c{display:block;width:100%;height:100%}
 #hud{position:fixed;left:14px;top:12px;pointer-events:none;text-shadow:0 1px 2px #000}
 #hud b{font-weight:600;color:#eef1f5}
 #hud span{opacity:.62}
 #err{position:fixed;inset:0;display:none;place-items:center;padding:40px;text-align:center;color:#f88}
</style></head><body>
<canvas id="c"></canvas>
<div id="hud"><b id="t"></b><br><span id="s"></span></div>
<div id="err"></div>
<script>
const META = __META__;
function b64u16(s){const b=atob(s),n=b.length,u=new Uint8Array(n);for(let i=0;i<n;i++)u[i]=b.charCodeAt(i);return new Uint16Array(u.buffer)}
function b64i8(s){const b=atob(s),n=b.length,u=new Uint8Array(n);for(let i=0;i<n;i++)u[i]=b.charCodeAt(i);return new Int8Array(u.buffer)}
function b64u32(s){const b=atob(s),n=b.length,u=new Uint8Array(n);for(let i=0;i<n;i++)u[i]=b.charCodeAt(i);return new Uint32Array(u.buffer)}
const P=b64u16("__POS__"), N=b64i8("__NRM__"), I=b64u32("__IDX__");
document.getElementById('t').textContent = META.title;
document.getElementById('s').textContent =
  META.ntris.toLocaleString()+' triangles  ·  '+META.nverts.toLocaleString()+' vertices'
  + (META.stats && META.stats.note ? '  ·  '+META.stats.note : '')
  + '  ·  drag to orbit, wheel to zoom, right-drag to pan';

const cv=document.getElementById('c');
const gl=cv.getContext('webgl2',{antialias:true,alpha:false})||cv.getContext('webgl',{antialias:true,alpha:false});
if(!gl){document.getElementById('err').style.display='grid';document.getElementById('err').textContent='WebGL is not available in this browser.';throw 0}
const vs=`attribute vec3 aPos;attribute vec3 aNrm;
uniform mat4 uMVP;uniform mat4 uModel;uniform vec3 uLo;uniform vec3 uSpan;
varying vec3 vN;varying vec3 vW;varying vec3 vP;
void main(){vec3 p=aPos/65535.0*uSpan+uLo;vP=p;vN=mat3(uModel)*normalize(aNrm);vec4 w=uModel*vec4(p,1.0);vW=w.xyz;gl_Position=uMVP*vec4(p,1.0);}`;
const fs=`precision highp float;varying vec3 vN;varying vec3 vW;varying vec3 vP;
uniform vec3 uEye;uniform vec3 uLo;uniform vec3 uSpan;
void main(){
  vec3 n=normalize(vN); vec3 v=normalize(uEye-vW);
  if(dot(n,v)<0.0) n=-n;
  vec3 l1=normalize(vec3(0.55,0.75,0.62)), l2=normalize(vec3(-0.62,0.35,-0.30));
  float d1=max(dot(n,l1),0.0), d2=max(dot(n,l2),0.0);
  vec3 base=vec3(0.62,0.645,0.665);
  vec3 col=base*(0.20+0.72*d1+0.26*d2);
  col+=vec3(0.10,0.115,0.13)*max(n.y*0.5+0.5,0.0);
  float f=pow(1.0-max(dot(n,v),0.0),3.0);
  col+=vec3(0.16,0.18,0.21)*f;
  gl_FragColor=vec4(pow(col,vec3(0.4545)),1.0);}`;
function sh(t,s){const o=gl.createShader(t);gl.shaderSource(o,s);gl.compileShader(o);
  if(!gl.getShaderParameter(o,gl.COMPILE_STATUS))throw new Error(gl.getShaderInfoLog(o));return o}
const pr=gl.createProgram();gl.attachShader(pr,sh(gl.VERTEX_SHADER,vs));gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,fs));
gl.linkProgram(pr);if(!gl.getProgramParameter(pr,gl.LINK_STATUS))throw new Error(gl.getProgramInfoLog(pr));
gl.useProgram(pr);
function buf(data,loc,n,type,div){const b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);
  gl.bufferData(gl.ARRAY_BUFFER,data,gl.STATIC_DRAW);const a=gl.getAttribLocation(pr,loc);
  gl.enableVertexAttribArray(a);gl.vertexAttribPointer(a,n,type,false,0,0);if(div)gl.vertexAttribDivisor(a,div);return b}
buf(P,'aPos',3,gl.UNSIGNED_SHORT,0);
buf(N,'aNrm',3,gl.BYTE,0);
const ib=gl.createBuffer();gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,ib);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,I,gl.STATIC_DRAW);
const U={};['uMVP','uModel','uEye','uLo','uSpan'].forEach(k=>U[k]=gl.getUniformLocation(pr,k));
gl.uniform3fv(U.uLo,META.lo);gl.uniform3fv(U.uSpan,META.span);
gl.enable(gl.DEPTH_TEST);gl.disable(gl.CULL_FACE);

// ---- camera state
const ctr=META.lo.map((v,i)=>v+META.span[i]*0.5);
let dist=Math.max(META.span[0],META.span[1],META.span[2])*1.9;
let yaw=-0.62, pitch=0.22, pan=[0,0,0];
function m4mul(a,b){const o=new Float32Array(16);for(let i=0;i<4;i++)for(let j=0;j<4;j++){let s=0;for(let k=0;k<4;k++)s+=a[k*4+j]*b[i*4+k];o[i*4+j]=s}return o}
function persp(fov,asp,n,f){const t=1/Math.tan(fov/2),o=new Float32Array(16);o[0]=t/asp;o[5]=t;o[10]=(f+n)/(n-f);o[11]=-1;o[14]=2*f*n/(n-f);return o}
function look(e,c,up){const z=norm(sub(e,c)),x=norm(cross(up,z)),y=cross(z,x);return new Float32Array([x[0],y[0],z[0],0,x[1],y[1],z[1],0,x[2],y[2],z[2],0,-dot(x,e),-dot(y,e),-dot(z,e),1])}
function sub(a,b){return [a[0]-b[0],a[1]-b[1],a[2]-b[2]]}
function dot(a,b){return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]}
function cross(a,b){return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]}
function norm(a){const l=Math.hypot(a[0],a[1],a[2])||1;return [a[0]/l,a[1]/l,a[2]/l]}
let eye=[0,0,0];
function draw(){
  const w=cv.clientWidth,h=cv.clientHeight,dpr=Math.min(devicePixelRatio||1,2);
  if(cv.width!==w*dpr||cv.height!==h*dpr){cv.width=w*dpr;cv.height=h*dpr}
  gl.viewport(0,0,cv.width,cv.height);
  const tgt=[ctr[0]+pan[0],ctr[1]+pan[1],ctr[2]+pan[2]];
  eye=[tgt[0]+dist*Math.cos(pitch)*Math.sin(yaw), tgt[1]+dist*Math.sin(pitch), tgt[2]+dist*Math.cos(pitch)*Math.cos(yaw)];
  const near=Math.max(dist*0.02,0.01), far=dist*8+10;
  const P4=persp(0.72,w/h,near,far), V=look(eye,tgt,[0,1,0]);
  gl.clearColor(0.055,0.063,0.075,1);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
  gl.uniformMatrix4fv(U.uMVP,false,m4mul(P4,V));
  gl.uniformMatrix4fv(U.uModel,false,new Float32Array([1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]));
  gl.uniform3fv(U.uEye,new Float32Array(eye));
  gl.drawElements(gl.TRIANGLES,I.length,gl.UNSIGNED_INT,0);
}
let drag=null;
cv.addEventListener('contextmenu',e=>e.preventDefault());
cv.addEventListener('pointerdown',e=>{drag={x:e.clientX,y:e.clientY,b:e.button};cv.setPointerCapture(e.pointerId)});
cv.addEventListener('pointerup',e=>{drag=null});
cv.addEventListener('pointermove',e=>{
  if(!drag)return;const dx=e.clientX-drag.x,dy=e.clientY-drag.y;drag.x=e.clientX;drag.y=e.clientY;
  if(drag.b===2||e.shiftKey){const s=dist*0.0016;const r=[Math.cos(yaw),0,-Math.sin(yaw)];
    pan[0]-=r[0]*dx*s;pan[2]-=r[2]*dx*s;pan[1]+=dy*s;}
  else{yaw-=dx*0.008;pitch=Math.max(-1.45,Math.min(1.45,pitch+dy*0.008))}
  draw();
});
cv.addEventListener('wheel',e=>{e.preventDefault();dist*=Math.exp(Math.sign(e.deltaY)*0.10);
  dist=Math.max(0.8,Math.min(60,dist));draw()},{passive:false});
window.addEventListener('resize',draw);
draw();
</script></body></html>"""


# ---------------------------------------------------------------- 4. runner
if __name__ == '__main__':
    import importlib
    scene = sys.argv[1] if len(sys.argv) > 1 else 'car_scene_gls'
    out = sys.argv[2] if len(sys.argv) > 2 else 'viewer/gls_mesh.html'
    res = float(sys.argv[3]) if len(sys.argv) > 3 and not sys.argv[3].startswith('--') else 0.025
    m = importlib.import_module(scene)
    objs, lo, hi = m.objs, m.LO3, m.HI3
    t0 = time.time(); bk = bake(objs, lo, hi, res); t1 = time.time()
    v, f, n = mesh_from_grid(bk); t2 = time.time()
    os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
    note = '%d mm grid' % round(res * 1000)
    size = write_viewer(out, v, f, n, title=scene.replace('car_scene_', '').upper() + '  ·  smooth mesh',
                        stats=dict(note=note))
    t3 = time.time()
    print('bake %.1fs  mesh %.1fs  verts %d  tris %d  grid %s  html %.2f MB'
          % (t1 - t0, t2 - t1, len(v), len(f), tuple(bk['n']), size / 1e6))
    if '--obj' in sys.argv:
        p = sys.argv[sys.argv.index('--obj') + 1]
        print('obj', p, round(write_obj(p, v, f, n) / 1e6, 2), 'MB')
    print('TOTAL %.1fs' % (t3 - t0))
