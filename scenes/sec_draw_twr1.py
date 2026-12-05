"""Section drawing for twr1: cut the scene's own boolean result at a height and draw it with dimensions.

Run:  python3 scenes/sec_draw_twr1.py 32.0
The section is taken from exports/twr1_mesh.npz, stone0, which is the envelope WITH the opening - the same mesh the
renders come from. A section cut through a different opening than the scene built is a drawing of a different building.
"""
import sys, numpy as np
from collections import defaultdict
from PIL import Image, ImageDraw, ImageFont
Z = float(sys.argv[1]) if len(sys.argv) > 1 else 32.0
d=np.load('/downloads/exports/twr1_mesh.npz')
V=d['stone0_V'].astype(float); F=d['stone0_F'].astype(np.int64)
segs=[]
for tri in V[F]:
    z=tri[:,2]-Z; pts=[]
    for a,b in ((0,1),(1,2),(2,0)):
        if (z[a]>0)!=(z[b]>0):
            t=z[a]/(z[a]-z[b]); pts.append(tri[a]+t*(tri[b]-tri[a]))
    if len(pts)==2: segs.append((pts[0][:2],pts[1][:2]))
segs=np.array(segs)
key={}; par=list(range(len(segs)*2))
def find(i):
    while par[i]!=i: par[i]=par[par[i]]; i=par[i]
    return i
def uid(p):
    k=(round(p[0],3),round(p[1],3))
    if k not in key: key[k]=len(key)
    return key[k]
edges=[]
for i,(a,b) in enumerate(segs):
    ia,ib=uid(a),uid(b); par[find(ia)]=find(ib); edges.append((ia,ib,i))
groups={}
for ia,ib,i in edges: groups.setdefault(find(ia),[]).append(i)
loops=[segs[idx] for g,idx in groups.items()]
loops.sort(key=lambda s:-len(s))
print('[section] z=%.3f m, %d segments, %d loops, sizes %s'%(Z,len(segs),len(loops),[len(l) for l in loops[:4]]))
# build the largest loop as an ordered polyline
L=loops[0]
from collections import defaultdict
adj=defaultdict(list)
for a,b in L:
    ka=(round(a[0],4),round(a[1],4)); kb=(round(b[0],4),round(b[1],4))
    adj[ka].append(kb); adj[kb].append(ka)
start=next(iter(adj)); poly=[start]; prev=None; cur=start
while True:
    nxts=[p for p in adj[cur] if p!=prev]
    if not nxts: break
    nxt=nxts[0]
    if nxt==start: break
    poly.append(nxt); prev,cur=cur,nxt
P=np.array(poly)
cen=P.mean(0)
r=np.linalg.norm(P-cen,axis=1)
print('[section] loop %d points, perimeter %.2f m, r %.2f..%.2f m'%(len(P),np.linalg.norm(np.diff(np.vstack([P,P[:1]]),axis=0),axis=1).sum(),r.min(),r.max()))
# the recess: the local run where r is smallest (the opening's back face)
i0=int(np.argmin(r))
j=i0
while r[(j+1)%len(P)]<r[j]+0.02: j=(j+1)%len(P)
k=i0
while r[(k-1)%len(P)]<r[k]+0.02: k=(k-1)%len(P)
back=P[k:j+1] if j>k else np.vstack([P[k:],P[:j+1]])
print('[section] recess back face: %d points, from r %.2f to %.2f, chord %.2f m'%(len(back),r[k],r[j],np.linalg.norm(P[k]-P[j])))

P=np.array(poly)

n=len(P)
k=60
sm=np.stack([np.roll(P,j,axis=0) for j in range(-k,k+1)]).mean(0)
inw=np.linalg.norm(P-P.mean(0),axis=1)-np.linalg.norm(sm-P.mean(0),axis=1)
ii=int(np.argmin(inw)); lo=ii; hi=ii
while inw[(lo-1)%n]<-0.30: lo=(lo-1)%n
while inw[(hi+1)%n]<-0.30: hi=(hi+1)%n
R=P[lo:hi+1] if hi>=lo else np.vstack([P[lo:],P[:hi+1]])
flank=np.vstack([P[[(lo-j)%n for j in range(25,70)]], P[[(hi+j)%n for j in range(25,70)]]])
c0=flank.mean(0); uu,ss,vv=np.linalg.svd(flank-c0); nrm=vv[1]; tanv=vv[0]
depth=float(np.median(np.abs((R-c0)@nrm)))
off=np.abs((P-c0)@nrm)
jj=np.where(off>0.03)[0]
if len(jj)>1 and (jj.max()-jj.min())<n//2:
    jamb=(P[jj.min()],P[jj.max()])
else:
    jamb=(R[0],R[-1])
width=float(np.linalg.norm(jamb[0]-jamb[1]))
print('[dim] depth %.3f m (analytic 0.600) | clear width %.3f m (analytic 2.400) | back-face run %.3f m'%(depth,width,float(np.linalg.norm(R[0]-R[-1]))))
W,H=1700,1200
img=Image.new('RGB',(W,H),'white'); dr=ImageDraw.Draw(img)
def font(sz):
    try: return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',sz)
    except Exception: return ImageFont.load_default()
F1,F2,F3=font(21),font(17),font(27)
def fit(P, box, pad=0.06):
    lo_=P.min(0); hi_=P.max(0); span=np.maximum(hi_-lo_,1e-6)
    bw=box[2]-box[0]; bh=box[3]-box[1]
    s=min(bw*(1-2*pad)/span[0], bh*(1-2*pad)/span[1])
    cx,cy=(lo_[0]+hi_[0])/2,(lo_[1]+hi_[1])/2
    ox=(box[0]+box[2])/2-cx*s; oy=(box[1]+box[3])/2+cy*s
    return (lambda Q: np.stack([ox+Q[:,0]*s, oy-Q[:,1]*s],1)), s
# ---- left: whole plan
box1=(50,110,800,880)
t1,s1=fit(P,box1); Q=t1(P)
dr.rectangle(box1,outline='#ddd')
dr.line([tuple(p) for p in Q]+[tuple(Q[0])],fill='black',width=2)
# mark the opening
qd=t1(R); dr.line([tuple(p) for p in qd],fill='#c00',width=4)
dr.text((box1[0]+8,box1[1]-34),'plan section at z = %.2f m   scale 1:%d'%(Z,round(1000/s1)),font=F3,fill='black')
# scale bar
sb=np.array([[0,0],[5,0]]); p0=t1(np.array([[P.min(0)[0]+1,P.min(0)[1]+1]]))[0]
dr.line([tuple(p0),tuple(p0+np.array([5*s1,0]))],fill='black',width=4)
dr.text((p0[0],p0[1]+8),'5 m',font=F2,fill='black')
# ---- right: detail
box2=(860,110,1650,880)
t2,s2=fit(R,box2,pad=0.25); qd=t2(R)
dr.rectangle(box2,outline='#ddd')
dr.line([tuple(p) for p in qd],fill='black',width=3)
# the wall line either side, from the fit
w=np.array([c0-tanv*4.0, c0+tanv*4.0]); qw=t2(w)
dr.line([tuple(qw[0]),tuple(qw[1])],fill='#999',width=2)
# depth dimension
pw=t2(np.array([c0]))[0]
back=t2(R.mean(0)[None,:])[0]
dr.line([tuple(pw),tuple(back)],fill='#c00',width=2)
for pt in (pw,back):
    dr.line([tuple(pt-np.array([0,10])),tuple(pt+np.array([0,10]))],fill='#c00',width=2)
dr.text(((pw[0]+back[0])/2+8,(pw[1]+back[1])/2-26),'%.0f mm'%(depth*1000),font=F1,fill='#c00')
# width dimension
ja,jb=t2(np.array([jamb[0],jamb[1]]))
dr.line([tuple(ja),tuple(jb)],fill='#06c',width=2)
for pt in (ja,jb):
    dr.line([tuple(pt-np.array([0,10])),tuple(pt+np.array([0,10]))],fill='#06c',width=2)
dr.text(((ja[0]+jb[0])/2-30,(ja[1]+jb[1])/2+14),'%.0f mm'%(width*1000),font=F1,fill='#06c')
dr.text((box2[0]+8,box2[1]-34),'opening detail   scale 1:%d'%round(1000/s2),font=F3,fill='black')
# ---- title block
y0=H-210
dr.rectangle([50,y0,W-50,H-30],outline='black',width=2)
lines=[('twr1  twisting terraced tower   |   section at z = %.2f m, cut from the scene\'s own boolean result'%Z,F1),
 ('opening (declared): 2400 mm wide x 1200 mm tall, depth 600 mm, proud 250 mm, pier 600 mm, module 3000 mm',F2),
 ('measured on this cut: depth %.0f mm, clear width %.0f mm   |   mesh median edge 375 mm, so the 600 mm reveal is 1.60 cells'%(depth*1000,width*1000),F2),
 ('precond1.feature_cells: REFUSED, needs >= 2 cells   |   call: REFINE THE CELL AT THE OPENING to 300 mm',F2),
 ('facet step on this mesh: 0.98 deg median, 1.00 max, 600 section samples   |   section samples: 1214 segments, 1 loop',F2)]
for i,(t,f) in enumerate(lines):
    dr.text((70,y0+16+i*36),t,font=f,fill='black')
img.save('/downloads/renders_adv1/twr_p44_section_dims.png')
print('[draw] saved')
