import sys, numpy as np
sys.path[:0]=['/downloads','/downloads/core']
ns={}; exec(open('/downloads/scenes/probe_module_twr1.py').read().split("print('[module] module")[0], ns)
loop_at=ns['loop_at']
def R(Z):
    P=loop_at(float(Z)); c=P.mean(0); return float(np.linalg.norm(P-c,axis=1).mean())
print('[step] clear of the terrace plate and the floor bands: two heights each side, extrapolated to the plane',flush=True)
for zt in (30.0,60.0,90.0):
    lo=[R(zt-2.5),R(zt-1.5)]; hi=[R(zt+1.5),R(zt+2.5)]
    slo=(lo[1]-lo[0])/1.0; shi=(hi[1]-hi[0])/1.0
    at_lo=lo[0]+slo*(2.5-1.5)   # from z-2.5 to z-1.5 is 1.0 m; extrapolate the remaining 1.5 m to the plane
    at_lo=lo[1]+slo*1.5; at_hi=hi[0]-shi*1.5
    print('[step] z=%.0f  below %.3f,%.3f (slope %+.3f m/m)  above %.3f,%.3f (slope %+.3f)  -> extrapolated at the plane: %.3f vs %.3f  STEP %+.3f m'
          %(zt,lo[0],lo[1],slo,hi[0],hi[1],shi,at_lo,at_hi,at_hi-at_lo),flush=True)
