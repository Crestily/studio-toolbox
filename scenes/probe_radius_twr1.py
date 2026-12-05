import sys, numpy as np
sys.path[:0]=['/downloads','/downloads/core']
src=open('/downloads/scenes/probe_module_twr1.py').read()
ns={}
exec(src.split("print('[module] module")[0], ns)
loop_at=ns['loop_at']
print('[radius] mean radius of the outer loop, per height, from the CUT export',flush=True)
for Z in (5,15,25,35,45,55,65,75,85,95,105,115,119):
    P=loop_at(float(Z)); c=P.mean(0); r=np.linalg.norm(P-c,axis=1)
    print('[radius] z=%5.1f  loop %4d pts  mean radius %6.3f m  min %6.3f  max %6.3f  perimeter %7.3f'%(Z,len(P),r.mean(),r.min(),r.max(),np.linalg.norm(np.diff(np.vstack([P,P[:1]]),axis=0),axis=1).sum()),flush=True)
