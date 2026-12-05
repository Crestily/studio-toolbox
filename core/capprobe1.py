import sys, os, numpy as np
sys.path[:0]=['core','scenes']
os.environ.setdefault('HH','0.010')
import skin_horse as HH, skin1 as S
net = S.Network(HH.bones(), h=float(os.environ['HH']), fillet=HH.FILLET, muscle=HH.MUSCLE,
                cap=HH.HORSE_CAP, joint_k=HH.JOINT_K, cap_follow=True)
pose, soles = HH.plant(net); net.pose(pose); M = net.transforms()
b = [x for x in net.bones if x.name=='foreHoofR'][0]; T = M['foreHoofR']
c = np.array(b.ctrl, float); pw = (T @ np.c_[c, np.ones(len(c))].T).T[:, :3]
t = pw[-1]-pw[-2]; t/=np.linalg.norm(t)
ang = np.degrees(np.arccos(abs(t[2])))
print('posed hoof axis %s  %.1f deg from vertical, %.1f from horizontal' % (np.round(t,3), ang, 90-ang))
w,h,_ = b.section(np.array([1.0]))
up=np.array([0.,1.,0.]); B=up-(up@t)*t; B/=np.linalg.norm(B); N=np.cross(t,B)
print('  B across w=%.1f mm %s ; N h=%.1f mm %s' % (w[0]*1000, np.round(B,3), h[0]*1000, np.round(N,3)))
zc = np.array([pw[-1][2] + w[0]*B[2]*np.cos(a) + h[0]*N[2]*np.sin(a) for a in np.linspace(0,2*np.pi,721)])
print('  sole cap disc centre z %.4f, z range %.4f..%.4f = %.1f mm spread, plane tilt %.1f deg' % (pw[-1][2], zc.min(), zc.max(), 1000*(zc.max()-zc.min()), 90-ang))
f = net.fields[[x.name for x in net.bones].index('foreHoofR')]
xs = np.arange(0.36, 0.72, 0.001)
for z in (0.010, 0.030, 0.060, 0.090):
    P = np.c_[xs, np.full_like(xs,0.14), np.full_like(xs,z)]
    v = np.asarray(f(P), float).ravel(); ins = v<0
    if ins.any():
        i=np.nonzero(ins)[0]
        print('  hoof field alone at z=%3.0f mm: x %.3f..%.3f = %.1f mm fore-aft' % (1000*z, xs[i[0]], xs[i[-1]], 1000*(xs[i[-1]]-xs[i[0]])))
    else:
        print('  hoof field alone at z=%3.0f mm: no material' % (1000*z))
