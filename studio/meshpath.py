"""Fast mesh path: bake distance fields to voxel grids, one marching-cubes mesh per part at its
own resolution, and one self-contained HTML viewer that draws them as smooth shaded solids
(orbit, wheel zoom, pan, per-part colour). General: any scene module that exposes PARTS works.

usage: python3 meshpath.py <scene_module> <out.html> [--obj out.obj]
"""
import sys, os, time, json, base64
import numpy as np
from scipy import ndimage


def bake(sdf, lo, hi, res=0.006, pad=0.01, chunk=250000):
    """Sample one distance field on a regular grid."""
    lo = np.asarray(lo, float) - pad
    hi = np.asarray(hi, float) + pad
    n = np.maximum(np.ceil((hi - lo) / res).astype(int), 2)
    ax = [lo[i] + np.arange(n[i]) * res for i in range(3)]
    X, Y, Z = np.meshgrid(ax[0], ax[1], ax[2], indexing='ij')
    P = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
    d = np.empty(len(P))
    for i in range(0, len(P), chunk):
        d[i:i + chunk] = sdf(P[i:i + chunk])
    return dict(grid=d.reshape(n).astype('float32'), origin=lo, res=res, n=n)


def mesh(bk, level=0.0):
    """Closed indexed triangle mesh with smooth normals from the field gradient."""
    from skimage import measure
    g = bk['grid']
    res = bk['res']
    v, f, _n, _val = measure.marching_cubes(g, level=level, spacing=(res, res, res))
    v = v.astype(np.float32) + np.asarray(bk['origin'], np.float32)
    f = f.astype(np.uint32)
    grad = np.gradient(g, res)
    idx = (v - np.asarray(bk['origin'], np.float32)) / res
    nrm = np.stack([ndimage.map_coordinates(gr, idx.T, order=1, mode='nearest') for gr in grad], 1)
    ln = np.linalg.norm(nrm, axis=1)
    ln[ln < 1e-9] = 1.0
    nrm = (nrm / ln[:, None]).astype(np.float32)
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    if np.einsum('ij,ij->i', np.cross(b - a, c - a), nrm[f[:, 0]]).sum() < 0:
        f = f[:, [0, 2, 1]]
    return v, f, nrm


def _b64(a):
    return base64.b64encode(np.ascontiguousarray(a).tobytes()).decode('ascii')


def write_obj(path, v, f):
    with open(path, 'w') as fh:
        for p in v:
            fh.write('v %.5f %.5f %.5f\n' % tuple(p))
        for t in f + 1:
            fh.write('f %d %d %d\n' % tuple(t))
    return os.path.getsize(path)


def write_viewer(path, meshes, title='studio mesh', note=''):
    """meshes: list of dicts with verts, faces, normals, color (rgb 0..1), name."""
    allv = np.concatenate([m['verts'] for m in meshes])
    alln = np.concatenate([m['normals'] for m in meshes])
    lo = allv.min(0).astype(np.float64)
    span = np.maximum(allv.max(0) - lo, 1e-6)
    parts = []
    off_v, off_i = 0, 0
    idx_all = []
    for m in meshes:
        parts.append(dict(name=m.get('name', 'part'),
                          color=[float(c) for c in m.get('color', (0.75, 0.76, 0.78))],
                          start=int(off_i), count=int(m['faces'].size), tris=int(len(m['faces']))))
        idx_all.append(m['faces'] + off_v)
        off_v += len(m['verts'])
        off_i += m['faces'].size
    idx = np.concatenate(idx_all).astype('<u4')
    q = np.clip(np.round((allv - lo) / span * 65535.0), 0, 65535).astype('<u2')
    nn = np.clip(np.round(alln * 127.0), -127, 127).astype('<i1')
    meta = dict(lo=lo.tolist(), span=span.tolist(), parts=parts,
                ntris=int(len(idx) // 3), nverts=int(len(allv)), title=title, note=note)
    html = (_HTML.replace('__META__', json.dumps(meta)).replace('__TITLE__', title)
            .replace('__POS__', _b64(q)).replace('__NRM__', _b64(nn)).replace('__IDX__', _b64(idx)))
    with open(path, 'w') as fh:
        fh.write(html)
    return os.path.getsize(path)


_HTML = r"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>__TITLE__</title>
<style>
 html,body{margin:0;height:100%;overflow:hidden;background:#0e1013;font:13px/1.45 -apple-system,Segoe UI,Roboto,sans-serif;color:#c9ced6}
 #c{display:block;width:100%;height:100%}
 #hud{position:fixed;left:14px;top:12px;pointer-events:none;text-shadow:0 1px 2px #000}
 #hud b{font-weight:600;color:#eef1f5}
 #hud span{opacity:.62}
</style></head><body>
<canvas id="c"></canvas>
<div id="hud"><b id="t"></b><br><span id="s"></span></div>
<script>
const META = __META__;
function dec(s){const b=atob(s),n=b.length,u=new Uint8Array(n);for(let i=0;i<n;i++)u[i]=b.charCodeAt(i);return u.buffer}
const P=new Uint16Array(dec("__POS__")), N=new Int8Array(dec("__NRM__")), I=new Uint32Array(dec("__IDX__"));
document.getElementById('t').textContent = META.title;
document.getElementById('s').textContent = META.ntris.toLocaleString()+' triangles - '+META.nverts.toLocaleString()
  +' vertices - '+(META.note?META.note+' - ':'')+'drag to orbit, wheel to zoom, right-drag to pan';
const cv=document.getElementById('c');
const gl=cv.getContext('webgl2',{antialias:true,alpha:false})||cv.getContext('webgl',{antialias:true,alpha:false});
const vs=`attribute vec3 aPos;attribute vec3 aNrm;uniform mat4 uMVP;uniform vec3 uLo;uniform vec3 uSpan;
varying vec3 vN;varying vec3 vW;
void main(){vec3 p=aPos/65535.0*uSpan+uLo;vN=normalize(aNrm);vW=p;gl_Position=uMVP*vec4(p,1.0);}`;
const fs=`precision highp float;varying vec3 vN;varying vec3 vW;uniform vec3 uEye;uniform vec3 uColor;
void main(){vec3 n=normalize(vN);vec3 v=normalize(uEye-vW);if(dot(n,v)<0.0)n=-n;
 vec3 l1=normalize(vec3(0.55,0.75,0.62)),l2=normalize(vec3(-0.62,0.35,-0.30)),l3=normalize(vec3(0.05,-0.9,0.35));
 float d1=max(dot(n,l1),0.0),d2=max(dot(n,l2),0.0),d3=max(dot(n,l3),0.0);
 vec3 col=uColor*(0.17+0.70*d1+0.24*d2+0.12*d3);
 col+=vec3(0.05,0.055,0.065)*max(n.z*0.5+0.5,0.0);
 col+=vec3(0.13,0.145,0.17)*pow(1.0-max(dot(n,v),0.0),3.0);
 gl_FragColor=vec4(pow(col,vec3(0.4545)),1.0);}`;
function sh(t,s){const o=gl.createShader(t);gl.shaderSource(o,s);gl.compileShader(o);
 if(!gl.getShaderParameter(o,gl.COMPILE_STATUS))throw new Error(gl.getShaderInfoLog(o));return o}
const pr=gl.createProgram();gl.attachShader(pr,sh(gl.VERTEX_SHADER,vs));gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,fs));
gl.linkProgram(pr);gl.useProgram(pr);
function attr(data,loc,n,type){const b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);
 gl.bufferData(gl.ARRAY_BUFFER,data,gl.STATIC_DRAW);const a=gl.getAttribLocation(pr,loc);
 gl.enableVertexAttribArray(a);gl.vertexAttribPointer(a,n,type,false,0,0);}
attr(P,'aPos',3,gl.UNSIGNED_SHORT); attr(N,'aNrm',3,gl.BYTE);
const ib=gl.createBuffer();gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,ib);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,I,gl.STATIC_DRAW);
const U={};['uMVP','uEye','uLo','uSpan','uColor'].forEach(k=>U[k]=gl.getUniformLocation(pr,k));
gl.uniform3fv(U.uLo,META.lo);gl.uniform3fv(U.uSpan,META.span);
gl.enable(gl.DEPTH_TEST);gl.disable(gl.CULL_FACE);
const ctr=META.lo.map((v,i)=>v+META.span[i]*0.5);
let dist=Math.max(META.span[0],META.span[1],META.span[2])*1.35;
let yaw=0.85, pitch=0.16, pan=[0,0,0];
{const q=new URLSearchParams(location.search);
 if(q.has('yaw'))yaw=parseFloat(q.get('yaw'));
 if(q.has('pitch'))pitch=parseFloat(q.get('pitch'));
 if(q.has('dist'))dist*=parseFloat(q.get('dist'));
 if(q.has('tx'))pan[0]=parseFloat(q.get('tx'));
 if(q.has('ty'))pan[1]=parseFloat(q.get('ty'));
 if(q.has('tz'))pan[2]=parseFloat(q.get('tz'));}
function m4(a,b){const o=new Float32Array(16);for(let i=0;i<4;i++)for(let j=0;j<4;j++){let s=0;for(let k=0;k<4;k++)s+=a[k*4+j]*b[i*4+k];o[i*4+j]=s}return o}
function persp(fov,asp,n,f){const t=1/Math.tan(fov/2),o=new Float32Array(16);o[0]=t/asp;o[5]=t;o[10]=(f+n)/(n-f);o[11]=-1;o[14]=2*f*n/(n-f);return o}
function sub(a,b){return [a[0]-b[0],a[1]-b[1],a[2]-b[2]]}
function dot(a,b){return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]}
function cross(a,b){return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]}
function nrm(a){const l=Math.hypot(a[0],a[1],a[2])||1;return [a[0]/l,a[1]/l,a[2]/l]}
function look(e,c,up){const z=nrm(sub(e,c)),x=nrm(cross(up,z)),y=cross(z,x);
 return new Float32Array([x[0],y[0],z[0],0,x[1],y[1],z[1],0,x[2],y[2],z[2],0,-dot(x,e),-dot(y,e),-dot(z,e),1])}
let eye=[0,0,0];
function draw(){
 const w=cv.clientWidth,h=cv.clientHeight,dpr=Math.min(devicePixelRatio||1,2);
 if(cv.width!==w*dpr||cv.height!==h*dpr){cv.width=w*dpr;cv.height=h*dpr}
 gl.viewport(0,0,cv.width,cv.height);
 const t=[ctr[0]+pan[0],ctr[1]+pan[1],ctr[2]+pan[2]];
 eye=[t[0]+dist*Math.cos(pitch)*Math.cos(yaw),t[1]+dist*Math.cos(pitch)*Math.sin(yaw),t[2]+dist*Math.sin(pitch)];
 const near=Math.max(dist*0.02,0.01),far=dist*8+10;
 gl.clearColor(0.055,0.063,0.075,1);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
 gl.uniformMatrix4fv(U.uMVP,false,m4(persp(0.70,w/h,near,far),look(eye,t,[0,0,1])));
 gl.uniform3fv(U.uEye,new Float32Array(eye));
 for(const p of META.parts){gl.uniform3fv(U.uColor,p.color);gl.drawElements(gl.TRIANGLES,p.count,gl.UNSIGNED_INT,p.start*4);}
}
let drag=null;
cv.addEventListener('contextmenu',e=>e.preventDefault());
cv.addEventListener('pointerdown',e=>{drag={x:e.clientX,y:e.clientY,b:e.button};cv.setPointerCapture(e.pointerId)});
cv.addEventListener('pointerup',()=>{drag=null});
cv.addEventListener('pointermove',e=>{if(!drag)return;const dx=e.clientX-drag.x,dy=e.clientY-drag.y;drag.x=e.clientX;drag.y=e.clientY;
 if(drag.b===2||e.shiftKey){const s=dist*0.0016,r=[-Math.sin(yaw),Math.cos(yaw),0];pan[0]-=r[0]*dx*s;pan[1]-=r[1]*dx*s;pan[2]+=dy*s;}
 else{yaw-=dx*0.008;pitch=Math.max(-1.4,Math.min(1.4,pitch+dy*0.008))}draw();});
cv.addEventListener('wheel',e=>{e.preventDefault();dist=Math.max(0.5,Math.min(40,dist*Math.exp(Math.sign(e.deltaY)*0.10)));draw()},{passive:false});
window.addEventListener('resize',draw);draw();
</script></body></html>"""


if __name__ == '__main__':
    import importlib
    scene = sys.argv[1] if len(sys.argv) > 1 else 'figure_naruto'
    out = sys.argv[2] if len(sys.argv) > 2 else 'viewer/figure.html'
    m = importlib.import_module(scene)
    meshes = []
    t0 = time.time()
    for part in m.PARTS:
        ta = time.time()
        bk = bake(part['sdf'], part['lo'], part['hi'], part['res'])
        v, f, n = mesh(bk)
        meshes.append(dict(name=part['name'], verts=v, faces=f, normals=n,
                           color=part.get('color', (0.75, 0.76, 0.78))))
        print('%-10s grid %-18s bake+mesh %5.1fs  tris %7d'
              % (part['name'], str(tuple(int(x) for x in bk['n'])), time.time() - ta, len(f)), flush=True)
    os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
    size = write_viewer(out, meshes, title=m.TITLE, note='mesh')
    print('TOTAL %.1fs  verts %d  tris %d  html %.2f MB'
          % (time.time() - t0, sum(len(x['verts']) for x in meshes),
             sum(len(x['faces']) for x in meshes), size / 1e6))
    if '--obj' in sys.argv:
        p = sys.argv[sys.argv.index('--obj') + 1]
        vv = np.concatenate([x['verts'] for x in meshes])
        ff = np.concatenate([x['faces'] + sum(len(y['verts']) for y in meshes[:i]) for i, x in enumerate(meshes)])
        print('obj', p, round(write_obj(p, vv, ff) / 1e6, 2), 'MB')
