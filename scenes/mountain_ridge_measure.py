import numpy as np, sys
sys.path.insert(0,'/tmp/tb/core'); import terrain1 as T, ridgenet1 as RN
d=np.load('/tmp/tb/out/n1.npz'); h=d['h']; segs=d['segs']; cell=float(d['cell'])
X,Y,_=T.grid(h.shape[1],h.shape[0],tuple(d['XR']),tuple(d['YR']))
cs=RN.crest_samples(segs,h,X,Y)
cam=np.array([-1200,-8800,1900.])
main=[b for b in cs if segs[segs[:,7]==b][0][0]**2+segs[segs[:,7]==b][0][1]**2<1]   # not used
rows=[]; vis_count=0; tot=0
for b,(s,hh,zz) in cs.items():
    if len(s)<4: continue
    S=segs[segs[:,7]==b]; gen=int(S[0,6])
    drop=hh.max()-hh[-1]; length=s[-1]
    pts=[(float(S[0,0]+0),0,0)]
    # visibility on samples
    xs=[];ys=[]
    k=0
    for ax,ay,az,bx,by,bz,g,_ in S:
        for t in np.linspace(0,1,6,endpoint=False): xs.append(ax+t*(bx-ax)); ys.append(ay+t*(by-ay))
    xs=np.array(xs)[:len(hh)]; ys=np.array(ys)[:len(hh)]
    P=np.stack([xs,ys,hh],1); v=RN.visible_fraction(cam,P,h,X,Y)
    # in frame: horizontal angle within fov (40 deg vertical, 16:9)
    fw=np.array([0.3+1200,8800,1800-1900.]); fw/=np.linalg.norm(fw)
    rel=P-cam; ang=np.degrees(np.arctan2(rel[:,0],rel[:,1])); fa=np.degrees(np.arctan2(fw[0],fw[1]))
    inframe=np.abs(ang-fa)<35
    ok=(v&inframe).mean()
    rows.append((b,gen,length,drop,ok))
rows=np.array(rows)
print('branches',len(rows),'by gen',[int((rows[:,1]==g).sum()) for g in range(3)])
big=rows[rows[:,2]>2500]   # ridges longer than 2.5 km
print('ridges longer than 2.5 km:',len(big))
print('summit-to-end drop (m): all pct 10/50/90 %s ; long ridges pct 10/50/90 %s'%(np.percentile(rows[:,3],[10,50,90]).round(), np.percentile(big[:,3],[10,50,90]).round()))
print('long ridges with >=50%% of crest visible and in frame from camera: %d of %d'%(((big[:,4]>=0.5)).sum(),len(big)))
print('top-8 long ridges (id, gen, length m, drop m, visible-in-frame fraction):')
for r in big[np.argsort(-big[:,3])][:8]: print('  %d g%d %.0f %.0f %.2f'%tuple(r))
