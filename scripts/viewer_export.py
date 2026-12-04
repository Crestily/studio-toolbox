# Export the baked surface voxels as one self-contained HTML file: orbit with the mouse, no libs,
# no server. The bake happens once; every camera angle is a fast view of the same point set.
# usage: python3 viewer_export.py <scene_module> <out.html> [res] [max_points]
import sys, os, base64
import numpy as np
import importlib
_g = importlib.import_module(sys.argv[1] if len(sys.argv) > 1 else 'car_scene_gls')
globals().update({k: v for k, v in vars(_g).items() if not k.startswith('_')})
import fastpreview as fp

out = sys.argv[2] if len(sys.argv) > 2 else 'viewer/scene.html'
res = float(sys.argv[3]) if len(sys.argv) > 3 else 0.030
maxpts = int(sys.argv[4]) if len(sys.argv) > 4 else 140000

bk = fp.bake(objs, LO3, HI3, res)
p, n = fp.surface(bk)
if len(p) > maxpts:
    idx = np.linspace(0, len(p) - 1, maxpts).astype(int)
    p, n = p[idx], n[idx]
lo = p.min(0); hi = p.max(0); span = np.maximum(hi - lo, 1e-6)
q = np.clip((p - lo) / span * 65535, 0, 65535).astype('<u2')
nn = np.clip((n * 127 + 127), 0, 255).astype('u1')
blob = base64.b64encode(q.tobytes() + nn.tobytes()).decode()
center = ((lo + hi) / 2).tolist(); size = span.tolist()

html = """<!doctype html><html><head><meta charset="utf-8"><title>%(title)s - voxel viewer</title>
<style>html,body{margin:0;height:100%%;background:#141416;overflow:hidden;font:13px system-ui,sans-serif;color:#bbb}
#c{display:block;width:100%%;height:100%%}#h{position:fixed;left:12px;top:10px;line-height:1.5}
</style></head><body><canvas id="c"></canvas>
<div id="h"><b style="color:#eee">%(title)s</b><br>drag to orbit &middot; wheel to zoom &middot; right-drag to pan<br>
<span id="s"></span></div>
<script>
const B64="%(blob)s";
const CENTER=%(center)s, SPAN=%(size)s;
const raw=Uint8Array.from(atob(B64),c=>c.charCodeAt(0));
const N=raw.length/8;
const P16=new Uint16Array(raw.buffer,0,N*6);
const NR=new Uint8Array(raw.buffer,N*6,N*2);
const px=new Float32Array(N),py=new Float32Array(N),pz=new Float32Array(N);
const nx=new Float32Array(N),ny=new Float32Array(N),nz=new Float32Array(N);
for(let i=0;i<N;i++){
  px[i]=CENTER[0]+(P16[i*3]/65535-0.5)*SPAN[0];
  py[i]=CENTER[1]+(P16[i*3+1]/65535-0.5)*SPAN[1];
  pz[i]=CENTER[2]+(P16[i*3+2]/65535-0.5)*SPAN[2];
  nx[i]=NR[i*3]/127.5-1; ny[i]=NR[i*3+1]/127.5-1; nz[i]=NR[i*3+2]/127.5-1;
}
const cv=document.getElementById('c'),ctx=cv.getContext('2d');
let W=0,H=0,img=null,zbuf=null;
function resize(){W=cv.width=Math.floor(innerWidth*devicePixelRatio);H=cv.height=Math.floor(innerHeight*devicePixelRatio);
  img=ctx.createImageData(W,H);zbuf=new Float32Array(W*H);}
addEventListener('resize',resize);resize();
let yaw=0.9,pitch=0.22,dist=9.0,panx=0,pany=0,drag=0,lx=0,ly=0;
cv.addEventListener('mousedown',e=>{drag=e.button===2?2:1;lx=e.clientX;ly=e.clientY;e.preventDefault();});
addEventListener('mouseup',()=>drag=0);
addEventListener('mousemove',e=>{const dx=e.clientX-lx,dy=e.clientY-ly;lx=e.clientX;ly=e.clientY;
  if(drag===1){yaw-=dx*0.008;pitch=Math.max(-1.45,Math.min(1.45,pitch+dy*0.008));}
  else if(drag===2){panx-=dx*dist*0.0016;pany+=dy*dist*0.0016;}});
cv.addEventListener('contextmenu',e=>e.preventDefault());
cv.addEventListener('wheel',e=>{dist*=Math.exp(e.deltaY*0.0012);e.preventDefault();},{passive:false});
function draw(){
  const cy=Math.cos(yaw),sy=Math.sin(yaw),cp=Math.cos(pitch),sp=Math.sin(pitch);
  const cx=CENTER[0]+panx,cyy=CENTER[1]+pany,cz=CENTER[2];
  const f=(H*0.5)/Math.tan(0.42);
  zbuf.fill(1e9); const d=img.data; d.fill(0);
  const L1x=-0.45,L1y=0.5,L1z=0.74,L2x=0.6,L2y=0.35,L2z=0.4;
  for(let i=0;i<N;i++){
    const x=px[i]-cx,y=py[i]-cyy,z=pz[i]-cz;
    const X=cy*x - sy*y, Y=sy*x + cy*y;
    const Z=cp*Y + sp*z, Y2=-sp*Y + cp*z;
    const zc=Z+dist; if(zc<0.05) continue;
    const u=Math.floor(f*X/zc + W*0.5), v=Math.floor(H*0.5 - f*Y2/zc);
    if(u<0||u>=W||v<0||v>=H) continue;
    const k=v*W+u; if(zc>=zbuf[k]) continue; zbuf[k]=zc;
    const NX=cy*nx[i]-sy*ny[i], NY=sy*nx[i]+cy*ny[i];
    const NZ=cp*NY+sp*nz[i], NY2=-sp*NY+cp*nz[i];
    let sh=0.12+0.55*Math.max(0,NX*L1x+NY2*L1y+NZ*L1z)+0.30*Math.max(0,NX*L2x+NY2*L2y+NZ*L2z);
    sh=Math.min(1.0,sh);
    const g=Math.round(255*Math.pow(sh,0.85));
    d[k*4]=g*0.99; d[k*4+1]=g*0.99; d[k*4+2]=g; d[k*4+3]=255;
  }
  ctx.putImageData(img,0,0);
  document.getElementById('s').textContent=N.toLocaleString()+' points, '+(dist).toFixed(1)+' m';
  requestAnimationFrame(draw);
}
draw();
</script></body></html>""" % dict(title=sys.argv[1], blob=blob, center=center, size=size)
os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
open(out, 'w').write(html)
print('wrote', out, round(os.path.getsize(out) / 1e6, 2), 'MB', len(p), 'points')
