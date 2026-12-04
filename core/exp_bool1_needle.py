import sys
H=float(sys.argv[1]); nu,nv=int(sys.argv[2]),int(sys.argv[3]); sys.argv=['x',str(nu),str(nv)]
t=open('/tmp/probe_nudge.py').read().split("for i in range(1,len(ms)):")[0]; exec(t)
B.NEEDLE_H=H; acc=ms[0]; row=[]
for i in range(1,len(ms)):
    r=B._bool_once(acc,ms[i],'union'); d=B._defects(r); row.append(d)
    acc=r if d==0 else B.union(acc,ms[i])
print('H',H,'%dx%d raw defects per step'%(nu,nv),row,'volume final %.6e'%B.volume(acc),flush=True)
