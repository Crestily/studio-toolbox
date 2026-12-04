import numpy as np, time
from core8 import *
rng = np.random.default_rng(0)
P = rng.uniform([-2.6,-1.0,0.0],[2.6,1.0,1.5],(40000,3))
sph = lambda Q: vlen(Q - np.array([0.0,0,0.7])) - 0.5
d0 = sph(P)
def gradnorm(f, Q, e=0.001):
    g = np.zeros(len(Q))
    for i in range(3):
        o = np.zeros(3); o[i] = e
        g = np.maximum(g, np.abs((f(Q+o)-f(Q-o))/(2*e)))
    return g.max()
tests = {
 'crease_join': lambda: crease_join(d0, P[:,2]-0.8, 0.0),
 'chamfer_edge': lambda: chamfer_edge(d0, P, (1,0,0), 0.0, 0.02, 0.004),
 'character_line': lambda: character_line(d0, P, [(-1.5,0.6,0.7),(0,0.62,0.75),(1.5,0.55,0.72)], 0.03, 0.006),
 'dome': lambda: dome(d0, P, (0,0,1.15), (0.3,0.2), 0.02),
 'recess_frame': lambda: recess_frame(d0, P, (0,0,1.15), (0.3,0.2), 0.02),
 'blade_cut': lambda: blade_cut(d0, P, (0.0,0.4,0.9), (1,0,0.2), (0,1,0), 0.2, 0.03, 0.02),
 'plan_clamp': lambda: plan_clamp(d0, P, lambda x: 0.85+0.05*np.cos(x), -1, 4, 0.05),
 'spoked_wheel': lambda: spoked_wheel(P, (0,0.8,0.35), 0.235, 0.1, 5, 2),
 'canopy_shell': lambda: canopy_shell(P, 1.0, -1.2, 1.0, 1.4, 0.8, 0.55),
 'lip_blade': lambda: lip_blade(P, (0,0,0.15), (1.0,0.9,0.01), 0.0),
}
for k,f in tests.items():
    t0=time.time(); d=f(); dt=time.time()-t0
    gn = gradnorm(f, P[:3000])
    print(f'{k:16s} finite={np.isfinite(d).all()} range=({d.min():.3f},{d.max():.3f}) gradmax={gn:.2f} {dt*1000:.0f}ms')
print('TOOLS', tool_report())
