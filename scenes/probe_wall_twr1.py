import sys, numpy as np
sys.path[:0]=['/downloads','/downloads/core']
z=np.load('/downloads/exports/twr1_mesh_cut.npz')
V=np.asarray(z['stone_V'],float); F=np.asarray(z['stone_F'],np.int64)
src=open('/downloads/scenes/probe_reveal_twr1.py').read().split("print('[reveal] mouth foot")[0]
exec(src)
foot=mid-wn*float((mid-wc)@wn); W3=np.array([wn[0],wn[1],0.0]); T3=np.array([ex[0],ex[1],0.0])
tri=V[F]; v0=tri[:,0]; e1=tri[:,1]-tri[:,0]; e2=tri[:,2]-tri[:,0]
def hits(origin,d,n=4):
    """Exact ray-triangle intersections (Moller-Trumbore), sorted by distance. No tolerance, no inside test."""
    h=np.cross(d,e2); a=(e1*h).sum(1); ok=np.abs(a)>1e-12
    f=np.zeros_like(a); f[ok]=1.0/a[ok]
    s=origin-v0; u=f*(s*h).sum(1); q=np.cross(s,e1); v=f*(q@np.asarray(d,float)); t=f*(q*e2).sum(1)
    m=ok&(u>=0)&(u<=1)&(v>=0)&(v+u<=1)&(t>1e-6)
    return np.sort(t[m])[:n]
print('[thick] instrument: exact ray-triangle intersection from 0.800 m outside the z=33 chord plane, along the chord normal, first two hits (outer surface, inner surface); no inside test, so no tolerance to argue about',flush=True)
res={}
for zz,nm in ((32.30,"just below the opening"),(33.70,"just above the opening")):
    es=[];ts=[]
    for x in (-1.10,-0.55,0.0,0.55,1.10):
        o=np.array([foot[0]+ex[0]*x,foot[1]+ex[1]*x,zz])+W3*0.8
        h=hits(o,-W3)
        es.append(h[0]-0.8 if len(h)>0 else np.nan)
        ts.append(h[1]-h[0] if len(h)>1 else np.nan)
    es=np.array(es); ts=np.array(ts); res[nm]=es
    print('[thick] z=%.2f %-13s outer surface, distance from the chord plane: mean %+.4f  min %+.4f  max %+.4f  spread %.4f m'%(zz,nm,np.nanmean(es),np.nanmin(es),np.nanmax(es),np.nanmax(es)-np.nanmin(es)),flush=True)
    print('[thick]       wall thickness (outer to inner surface): mean %.4f  min %.4f  max %.4f m'%(np.nanmean(ts),np.nanmin(ts),np.nanmax(ts)),flush=True)
k=list(res); d=np.nanmean(res[k[1]])-np.nanmean(res[k[0]])
print('[thick] PREDICTION was 0.109 m (sill depth 0.654 minus soffit depth 0.545). Measured outer-surface difference, above minus below: %+.4f m'%d,flush=True)
print('[thick] verdict: %s'%('the split measures the wall' if abs(d-0.109)<0.03 else 'NOT the predicted 0.109 - the split is not explained by the wall between these two heights'),flush=True)
