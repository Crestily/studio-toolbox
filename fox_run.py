import sys, os, time, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fox_build as fb, isosample1 as iso
sp = float(sys.argv[1]); prefix = sys.argv[2]
S = fb.build(spacing=sp)
print(iso.coverage_report(S))
C, ctx = fb.colour(S)
np.savez('/tmp/tb/out/fox_%s.npz' % prefix, P=S.P, N=S.N, C=C, sp=sp)
