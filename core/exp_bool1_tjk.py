import sys,itertools
sys.argv=['x','64','18']
t=open('/tmp/probe_nudge.py').read().split("for i in range(1,len(ms)):")[0]; exec(t)
acc=ms[0]; accs=[acc]
for i in range(1,4): acc=B.union(acc,ms[i]); accs.append(acc)
for K in (0,3,5,10):
    B.TJ_ENDPOINT_K=K; row=[]
    for st in (1,2,3):
        r=B._bool_once(accs[st-1],ms[st],'union'); c=B.check(r); row.append('%d/%d/%d'%(c['nonmanifold_edges'],c['flipped_edges'],c['boundary_edges']))
    print('K',K,'64x18 raw steps 1-3 (nm/flip/open):',row,flush=True)
