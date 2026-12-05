import sys, numpy as np
sys.path[:0]=['/downloads','/downloads/core']
ns={}; exec(open('/downloads/scenes/probe_module_twr1.py').read().split("print('[module] module")[0], ns)
loop_at=ns['loop_at']; MODULE, OPEN_W = 3.00, 2.40
for Z,nm in ((15,'drum 1'),(45,'drum 2'),(75,'drum 3'),(105,'drum 4')):
    P=loop_at(float(Z)); sg=np.linalg.norm(np.diff(np.vstack([P,P[:1]]),axis=0),axis=1); arc=np.r_[0,np.cumsum(sg)]
    per=arc[-1]; n=int(np.floor(per/MODULE)); pier=per-(n-1)*MODULE-OPEN_W
    s=(n-1)*MODULE; i=np.searchsorted(arc,s,side='right')-1; t=(s-arc[i])/max(sg[i],1e-12)
    pt=P[i]+t*(P[(i+1)%len(P)]-P[i]); c=P.mean(0)
    az=np.degrees(np.arctan2(pt[1]-c[1],pt[0]-c[0])); az0=np.degrees(np.arctan2(P[0][1]-c[1],P[0][0]-c[0]))
    print('[seam] %-7s perimeter %8.3f  n %3d  gap %6.3f  PIER %6.3f m  seam at azimuth %+7.2f deg  datum %+7.2f deg'%(nm,per,n,per-(n-1)*MODULE,pier,az,az0),flush=True)
