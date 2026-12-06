"use strict";
document.getElementById("nojs").style.display="none";
const D = DATA;
const SC = {user:[.42,.56,.72], rule:[.45,.66,.43], assumed:[.86,.64,.25], unresolved:[.70,.15,.12]};
const SCH = s=>'#'+SC[s].map(v=>Math.round(v*255).toString(16).padStart(2,'0')).join('');
const PAL=[[.89,.45,.35],[.35,.62,.89],[.45,.76,.42],[.85,.68,.25],[.62,.45,.80],[.30,.75,.74],[.85,.45,.65],[.60,.60,.60],[.55,.40,.25],[.35,.35,.70]];
const CLAY=[.80,.78,.74];
const cv=document.getElementById('c');
const SHOT=location.hash.indexOf('shot')>=0, NOAA=location.hash.indexOf('noaa')>=0;
if(SHOT) document.body.classList.add('shot');
const gl=cv.getContext('webgl',{antialias:!NOAA,alpha:false,preserveDrawingBuffer:true,stencil:true});
function fail(t){const m=document.getElementById('msg');m.style.display='flex';m.textContent=t;}
if(!gl)fail('This browser did not give the page WebGL.');
const ext=gl&&gl.getExtension('OES_standard_derivatives');
if(gl&&!ext)fail('This browser lacks the derivatives extension the shader needs.');
const VS='attribute vec3 aPos;uniform mat4 uMV,uP,uM;varying vec3 vP;varying vec3 vM;void main(){vec4 w=uM*vec4(aPos,1.);vM=w.xyz;vec4 p=uMV*w;vP=p.xyz;gl_Position=uP*p;}';
const FS='#extension GL_OES_standard_derivatives : enable\nprecision highp float;varying vec3 vP;varying vec3 vM;uniform vec3 uCol;uniform float uFlat;uniform vec4 uClip;uniform float uClipOn;'+
 'void main(){if(uClipOn>.5&&dot(vM,uClip.xyz)>uClip.w)discard;if(uFlat>.5){gl_FragColor=vec4(uCol,1.);return;}\n if(!gl_FrontFacing){gl_FragColor=vec4(uCol*.55+.16,1.);return;}'+
 'vec3 N=normalize(cross(dFdx(vP),dFdy(vP)));if(N.z<0.)N=-N;'+
 'vec3 L=normalize(vec3(-.45,.55,.7));float d=max(dot(N,L),0.);float h=.5+.5*N.y;'+
 'float k=.30+.50*d+.20*h;gl_FragColor=vec4(uCol*k,1.);}';
let prog,loc={};
if(gl&&ext){
 const sh=(t,s)=>{const o=gl.createShader(t);gl.shaderSource(o,s);gl.compileShader(o);if(!gl.getShaderParameter(o,gl.COMPILE_STATUS))throw new Error(gl.getShaderInfoLog(o));return o;};
 prog=gl.createProgram();gl.attachShader(prog,sh(gl.VERTEX_SHADER,VS));gl.attachShader(prog,sh(gl.FRAGMENT_SHADER,FS));gl.linkProgram(prog);gl.useProgram(prog);
 for(const n of['uMV','uP','uM','uCol','uFlat','uClip','uClipOn'])loc[n]=gl.getUniformLocation(prog,n);
 loc.aPos=gl.getAttribLocation(prog,'aPos');gl.enableVertexAttribArray(loc.aPos);
 gl.enable(gl.DEPTH_TEST);gl.clearColor(.925,.925,.918,1);
}
/* ---------- data ---------- */
const parts=[];   /* geometry parts: one per (region, component) */
function buildParts(){
 const c=D.centre,s=D.scale/32000;
 for(const P of D.parts){const chs=[];
  for(const C of (P.chs||P.chunks||[])){
   const q=unpack16(C.p,C.n,3),pos=new Float32Array(C.n*3);
   for(let i=0;i<pos.length;i++){const v=q[i];pos[i]=((v&0x8000?v-65536:v))*s;}
   const idx=unpack16(C.i,C.ni,1);
   const vb=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,vb);gl.bufferData(gl.ARRAY_BUFFER,pos,gl.STATIC_DRAW);
   const ib=gl.createBuffer();gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,ib);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,idx,gl.STATIC_DRAW);
   chs.push({vb,ib,ni:C.ni,idx,eb:null,ne:0,pts:pos});}
  let lo=[1e30,1e30,1e30],hi=[-1e30,-1e30,-1e30];
  for(const ch of chs){const pos=ch.pts;for(let i=0;i<pos.length;i+=3){for(let k=0;k<3;k++){if(pos[i+k]<lo[k])lo[k]=pos[i+k];if(pos[i+k]>hi[k])hi[k]=pos[i+k];}}}
  const bb=(lo[0]<=hi[0])?[lo[0],lo[1],lo[2],hi[0],hi[1],hi[2]]:null;
  parts.push({rid:P.rid,state:P.state,comp:P.comp,ri:P.ri,node:(P.node==null?-1:P.node),chs,bb});}
}
const ov={};
function buildOverlays(){
 const s=D.scale/32000;
 for(const k in D.overlays){const O=D.overlays[k];if(!O||!O.n)continue;
  const q=unpack16(O.p,O.n,3),pos=new Float32Array(O.n*3);
  for(let i=0;i<pos.length;i++){const v=q[i];pos[i]=((v&0x8000?v-65536:v))*s;}
  const vb=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,vb);gl.bufferData(gl.ARRAY_BUFFER,pos,gl.STATIC_DRAW);ov[k]={vb,n:O.n};}
}
const proxies=[];
function buildProxies(){
 const c=D.centre,diag=2*bsph();
 for(const r of D.regions){if(r.state!=='unresolved'||!r.location)continue;
  let lo,hi;const L=r.location;
  if(typeof L[0]==='number'){const h=diag*.03;lo=[L[0]-h,L[1]-h,L[2]-h];hi=[L[0]+h,L[1]+h,L[2]+h];}else{lo=L[0];hi=L[1];}
  lo=lo.map((v,i)=>v-c[i]);hi=hi.map((v,i)=>v-c[i]);
  const X=[lo[0],hi[0]],Y=[lo[1],hi[1]],Z=[lo[2],hi[2]],v=[];
  const P=(i,j,k)=>[X[i],Y[j],Z[k]];
  for(const [a,b] of [[[0,0,0],[1,0,0]],[[0,1,0],[1,1,0]],[[0,0,1],[1,0,1]],[[0,1,1],[1,1,1]],[[0,0,0],[0,1,0]],[[1,0,0],[1,1,0]],[[0,0,1],[0,1,1]],[[1,0,1],[1,1,1]],[[0,0,0],[0,0,1]],[[1,0,0],[1,0,1]],[[0,1,0],[0,1,1]],[[1,1,0],[1,1,1]]])
   v.push(...P(...a),...P(...b));
  const pos=new Float32Array(v),vb=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,vb);gl.bufferData(gl.ARRAY_BUFFER,pos,gl.STATIC_DRAW);
  const el=document.createElement('div');el.className='lbl';el.textContent='UNRESOLVED '+r.id+' (proxy outline, not geometry)';document.getElementById('labels').appendChild(el);
  proxies.push({id:r.id,vb,n:24,el,ctr:[(lo[0]+hi[0])/2,(lo[1]+hi[1])/2,hi[2]]});}
}
function edges(ch){
 if(ch.eb)return;const idx=ch.idx,nt=idx.length/3,keys=new Uint32Array(nt*3);
 for(let t=0;t<nt;t++){const a=idx[3*t],b=idx[3*t+1],c=idx[3*t+2];
  keys[3*t]=a<b?a*65536+b:b*65536+a;keys[3*t+1]=b<c?b*65536+c:c*65536+b;keys[3*t+2]=c<a?c*65536+a:a*65536+c;}
 keys.sort();let m=0;const e=new Uint16Array(keys.length*2);
 for(let i=0;i<keys.length;i++){if(i&&keys[i]===keys[i-1])continue;e[m++]=Math.floor(keys[i]/65536);e[m++]=keys[i]&65535;}
 ch.eb=gl.createBuffer();gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,ch.eb);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,e.subarray(0,m),gl.STATIC_DRAW);ch.ne=m;}
/* ---------- camera ---------- */
const FOV=35*Math.PI/180,PI=Math.PI;
let az=PI-.78,el=.4,dist=1,tgt=[0,0,0],anim=null;
function bsph(){const lo=D.bbox[0],hi=D.bbox[1];return .5*Math.hypot(hi[0]-lo[0],hi[1]-lo[1],hi[2]-lo[2]);}
const R=bsph();
const VIEWS={front:[PI,.03],side:[PI/2,.03],rear:[0,.03],top:[PI,PI/2-.001],three4:[PI-PI/4,.4]};
function fitFor(a,e,asp){const lo=D.bbox[0],hi=D.bbox[1],h=[(hi[0]-lo[0])/2,(hi[1]-lo[1])/2,(hi[2]-lo[2])/2];
 const ce=Math.cos(e),se=Math.sin(e),sa=Math.sin(a),ca=Math.cos(a),rx=[-ca,sa,0],uy=[-se*sa,-se*ca,ce],tc=[ce*sa,ce*ca,se];
 const ty=Math.tan(FOV/2),tx=ty*asp;let d=0;
 for(const sx of[-1,1])for(const sy of[-1,1])for(const sz of[-1,1]){const c=[sx*h[0],sy*h[1],sz*h[2]];
  const x=Math.abs(c[0]*rx[0]+c[1]*rx[1]+c[2]*rx[2]),y=Math.abs(c[0]*uy[0]+c[1]*uy[1]+c[2]*uy[2]),z=c[0]*tc[0]+c[1]*tc[1]+c[2]*tc[2];
  d=Math.max(d,z+Math.max(x/tx,y/ty));}
 return d*1.3;}
function goTo(name,instant){const v=VIEWS[name==='reset'?'three4':name];let da=v[0]-az;da=Math.atan2(Math.sin(da),Math.cos(da));
 const to={az:az+da,el:v[1],dist:fitFor(az+da,v[1],innerWidth/innerHeight),t:[0,0,0]};
 if(instant){az=to.az;el=to.el;dist=to.dist;tgt=to.t;anim=null;return draw();}
 anim={t0:performance.now(),dur:380,from:{az,el,dist,t:tgt.slice()},to};requestAnimationFrame(tick);}
function tick(now){if(!anim)return;let k=Math.min(1,(now-anim.t0)/anim.dur);const e=k*k*(3-2*k),a=anim.from,b=anim.to;
 az=a.az+(b.az-a.az)*e;el=a.el+(b.el-a.el)*e;dist=a.dist+(b.dist-a.dist)*e;tgt=[0,1,2].map(i=>a.t[i]+(b.t[i]-a.t[i])*e);
 draw();if(k<1)requestAnimationFrame(tick);else anim=null;}
function lookAt(eye,c,up){let zx=eye[0]-c[0],zy=eye[1]-c[1],zz=eye[2]-c[2];let l=Math.hypot(zx,zy,zz);zx/=l;zy/=l;zz/=l;
 let xx=up[1]*zz-up[2]*zy,xy=up[2]*zx-up[0]*zz,xz=up[0]*zy-up[1]*zx;l=Math.hypot(xx,xy,xz);xx/=l;xy/=l;xz/=l;
 const yx=zy*xz-zz*xy,yy=zz*xx-zx*xz,yz=zx*xy-zy*xx;
 return new Float32Array([xx,yx,zx,0,xy,yy,zy,0,xz,yz,zz,0,-(xx*eye[0]+xy*eye[1]+xz*eye[2]),-(yx*eye[0]+yy*eye[1]+yz*eye[2]),-(zx*eye[0]+zy*eye[1]+zz*eye[2]),1]);}
/* ---------- state ---------- */
const S={wire:false,edg:false,bnd:false,clay:false,mode:null,ortho:null,clip:{axis:-1,val:0,flip:false}};
const vis={};for(const r of D.regions)vis[r.id]=true;
let dpr=1;
function resize(){dpr=SHOT?1:Math.min(window.devicePixelRatio||1,2);const w=Math.round(innerWidth*dpr),h=Math.round(innerHeight*dpr);if(cv.width!==w||cv.height!==h){cv.width=w;cv.height=h;}}
function partColor(p){
 const m=S.mode;
 if(m==='ids'){const k=p.ri+1;return[(k&255)/255,((k>>8)&255)/255,0];}
 if(m==='regions')return PAL[p.ri%PAL.length];
 if(m==='comps')return PAL[p.comp%PAL.length];
 if(m==='clay'||m==='edges'||m==='wire'||S.clay)return CLAY;
 return SC[p.state]||CLAY;}
const LC={sharp:[.08,.08,.08],open:[.85,.1,.1],nonman:[.8,.1,.8],region:[.05,.35,.45],part:[.9,.45,.05]};
function lines(vb,n,col){gl.uniform1f(loc.uFlat,1);gl.uniform3fv(loc.uCol,col);gl.bindBuffer(gl.ARRAY_BUFFER,vb);gl.vertexAttribPointer(loc.aPos,3,gl.FLOAT,false,0,0);gl.drawArrays(gl.LINES,0,n);}
function matrices(){
 const ce=Math.cos(el),eyeDir=[ce*Math.sin(az),ce*Math.cos(az),Math.sin(el)];
 const up=Math.abs(Math.sin(el))>.9995?[-Math.sin(az),-Math.cos(az),0]:[0,0,1];
 if(S.ortho){const o=S.ortho,d=R*4,eye=[eyeDir[0]*d,eyeDir[1]*d,eyeDir[2]*d],V=lookAt(eye,[0,0,0],up),n=d-R*2.2,f=d+R*2.2;
  return{V,P:new Float32Array([2*o.ppm/cv.width,0,0,0,0,2*o.ppm/cv.height,0,0,0,0,-2/(f-n),0,0,0,-(f+n)/(f-n),1])};}
 const eye=[tgt[0]+dist*eyeDir[0],tgt[1]+dist*eyeDir[1],tgt[2]+dist*eyeDir[2]],V=lookAt(eye,tgt,up);
 const near=Math.max(dist-R*1.8,dist*.01),far=dist+R*2.2,f=1/Math.tan(FOV/2),asp=cv.width/cv.height,nf=1/(near-far);
 return{V,P:new Float32Array([f/asp,0,0,0,0,f,0,0,0,0,(far+near)*nf,-1,0,0,2*far*near*nf,0])};}
function drawTris(flat){
 for(const p of parts){if(!vis[p.rid])continue;gl.uniformMatrix4fv(loc.uM,false,partM(p));gl.uniform3fv(loc.uCol,partColor(p));gl.uniform1f(loc.uFlat,flat?1:0);
  for(const ch of p.chs){gl.bindBuffer(gl.ARRAY_BUFFER,ch.vb);gl.vertexAttribPointer(loc.aPos,3,gl.FLOAT,false,0,0);gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,ch.ib);gl.drawElements(gl.TRIANGLES,ch.ni,gl.UNSIGNED_SHORT,0);}}}
const capBuf=gl&&gl.createBuffer();
function capQuad(ax,val){const n=[0,0,0];n[ax]=1;const u=[0,0,0],v=[0,0,0];u[(ax+1)%3]=1;v[(ax+2)%3]=1;const S=R*3.2;
 const P=(su,sv)=>[n[0]*val+u[0]*su*S+v[0]*sv*S,n[1]*val+u[1]*su*S+v[1]*sv*S,n[2]*val+u[2]*su*S+v[2]*sv*S];
 const q=[P(-1,-1),P(1,-1),P(1,1),P(-1,-1),P(1,1),P(-1,1)];
 gl.bindBuffer(gl.ARRAY_BUFFER,capBuf);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(q.flat()),gl.DYNAMIC_DRAW);gl.vertexAttribPointer(loc.aPos,3,gl.FLOAT,false,0,0);gl.drawArrays(gl.TRIANGLES,0,6);}
function draw(){
 if(!gl||!ext)return;resize();gl.viewport(0,0,cv.width,cv.height);
 gl.stencilMask(0xff);gl.clearStencil(0);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT|gl.STENCIL_BUFFER_BIT);
 const M=matrices();const cl=S.clip,cut=cl.axis>=0;
 if(cut){const n=[0,0,0];n[cl.axis]=cl.flip?-1:1;gl.uniform4f(loc.uClip,n[0],n[1],n[2],cl.flip?-cl.val:cl.val);gl.uniform1f(loc.uClipOn,1);}else gl.uniform1f(loc.uClipOn,0);
 gl.uniformMatrix4fv(loc.uMV,false,M.V);gl.uniformMatrix4fv(loc.uP,false,M.P);
 const m=S.mode,wire=m==='wire'||(!m&&S.wire),ids=m==='ids';
 if(cut&&!ids){
  gl.enable(gl.STENCIL_TEST);gl.colorMask(false,false,false,false);gl.depthMask(false);gl.disable(gl.DEPTH_TEST);gl.enable(gl.CULL_FACE);
  gl.stencilFunc(gl.ALWAYS,0,0xff);gl.stencilOp(gl.KEEP,gl.KEEP,gl.INCR);gl.cullFace(gl.FRONT);drawTris(true);
  gl.stencilOp(gl.KEEP,gl.KEEP,gl.DECR);gl.cullFace(gl.BACK);drawTris(true);
  gl.disable(gl.CULL_FACE);gl.colorMask(true,true,true,true);gl.depthMask(true);gl.enable(gl.DEPTH_TEST);
  gl.stencilFunc(gl.NOTEQUAL,0,0xff);gl.stencilOp(gl.KEEP,gl.KEEP,gl.KEEP);
  gl.uniform1f(loc.uClipOn,0);gl.uniform1f(loc.uFlat,1);gl.uniform3f(loc.uCol,.55,.54,.51);capQuad(cl.axis,cl.flip?-cl.val:cl.val);
  gl.disable(gl.STENCIL_TEST);gl.uniform1f(loc.uClipOn,1);}
 if(!wire){gl.enable(gl.POLYGON_OFFSET_FILL);gl.polygonOffset(1,1);drawTris(ids);gl.disable(gl.POLYGON_OFFSET_FILL);}
 if(wire){gl.uniform1f(loc.uFlat,1);gl.uniform3fv(loc.uCol,[.12,.12,.12]);
  for(const p of parts){if(!vis[p.rid])continue;for(const ch of p.chs){gl.bindBuffer(gl.ARRAY_BUFFER,ch.vb);gl.vertexAttribPointer(loc.aPos,3,gl.FLOAT,false,0,0);edges(ch);gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,ch.eb);gl.drawElements(gl.LINES,ch.ne,gl.UNSIGNED_SHORT,0);}}}
 if(!ids){
  const want=[];
  if(m==='edges'||(!m&&S.edg)){want.push('sharp','open','nonman');}
  if(m==='regions'||(!m&&S.bnd)){want.push('region','part','open');}
  for(const p of parts){if(!vis[p.rid])continue;const set=ovr[p.rid];if(!set)continue;
   gl.uniformMatrix4fv(loc.uM,false,partM(p));
   for(const k of want)if(set[k])lines(set[k].vb,set[k].n,LC[k]);}
  if(!m||m==='clay'||m==='regions'){for(const p of proxies)lines(p.vb,p.n,[.75,.12,.1]);}
 }
/* proxy labels */
 if(!SHOT){const w=innerWidth,h=innerHeight;
  for(const p of proxies){const c=p.ctr,V=M.V,P=M.P;
   const x=V[0]*c[0]+V[4]*c[1]+V[8]*c[2]+V[12],y=V[1]*c[0]+V[5]*c[1]+V[9]*c[2]+V[13],z=V[2]*c[0]+V[6]*c[1]+V[10]*c[2]+V[14];
   const cx=P[0]*x+P[4]*y+P[8]*z+P[12],cy=P[1]*x+P[5]*y+P[9]*z+P[13],cw=P[3]*x+P[7]*y+P[11]*z+P[15];
   p.el.style.left=((cx/cw)*.5+.5)*w+'px';p.el.style.top=(1-((cy/cw)*.5+.5))*h+'px';p.el.style.display=(S.clay&&false)?'none':'block';}}
}
/* ---------- articulation: node tree, per-part model matrix, joint sliders ---------- */
const IDENT=new Float32Array([1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]);
/* world z-up: (x,y,z) -> (x,-z,y) */
const RZ=new Float32Array([1,0,0,0, 0,0,1,0, 0,-1,0,0, 0,0,0,1]);
function mul4(a,b){const o=new Float32Array(16);
 for(let c=0;c<4;c++)for(let r=0;r<4;r++){let s=0;for(let k=0;k<4;k++)s+=a[k*4+r]*b[c*4+k];o[c*4+r]=s;}return o;}
function rotAxis(ax,deg){const t=deg*Math.PI/180,c=Math.cos(t),s=Math.sin(t),m=IDENT.slice();
 if(ax===0){m[5]=c;m[6]=s;m[9]=-s;m[10]=c;}else if(ax===1){m[0]=c;m[2]=-s;m[8]=s;m[10]=c;}else{m[0]=c;m[1]=s;m[4]=-s;m[5]=c;}
 return m;}
/* rotation by deg about an arbitrary unit direction. For x, y and z it agrees with rotAxis to the last bit
   (checked in test_contract.py group 8); it exists because a caster roll's axis is a horizontal tangent 72
   degrees off x, which no letter can name. */
function rotAxisV(v,deg){const t=deg*Math.PI/180,c=Math.cos(t),s=Math.sin(t);
 const x=v[0],y=v[1],z=v[2],k=1-c,m=IDENT.slice();
 const r00=c+x*x*k, r01=x*y*k-z*s, r02=x*z*k+y*s;
 const r10=y*x*k+z*s, r11=c+y*y*k, r12=y*z*k-x*s;
 const r20=z*x*k-y*s, r21=z*y*k+x*s, r22=c+z*z*k;
 m[0]=r00;m[1]=r10;m[2]=r20; m[4]=r01;m[5]=r11;m[6]=r21; m[8]=r02;m[9]=r12;m[10]=r22;
 return m;}
function colMajor(a){const m=new Float32Array(16);for(let r=0;r<4;r++)for(let c=0;c<4;c++)m[c*4+r]=a[r*4+c];return m;}
let WORLD=null, JOINT={};   /* JOINT[nodeIndex] = {val,min,max,axis,pose} */
function jointState(){
 const J=D.joints||[];JOINT={};const idx={};for(const n of (D.nodes||[]))idx[n.name]=n;
 for(const j of J){const n=idx[j.node];if(!n)continue;const v=JOINT[j.node]?JOINT[j.node].val:j.pose;
  const axv=(j.axis_vec&&j.axis_vec.length===3)?j.axis_vec:(j.axis_index===0?[1,0,0]:(j.axis_index===2?[0,0,1]:[0,1,0]));
  JOINT[j.node]={val:(v===undefined?j.pose:v),min:j.min,max:j.max,axis:(j.axis_index==null?1:j.axis_index),sign:(j.axis_sign==null?1:j.axis_sign),pose:j.pose,
   kind:(j.kind||'revolute'),axv:axv,waxis:!!j.axis_world_letter,unit:(j.unit||'deg'),spec:j};}
}
function T(v){const m=IDENT.slice();m[12]=v[0];m[13]=v[1];m[14]=v[2];return m;}
function computeWorld(){
 const N=D.nodes||[];if(!N.length){WORLD=null;return;}
 WORLD=new Array(N.length);
 for(let it=0;it<=N.length;it++){let open=0;
  for(let i=0;i<N.length;i++){if(WORLD[i])continue;const n=N[i],par=n.parent;
   if(par>=0&&!WORLD[par]){open++;continue;}
   const base=(par>=0?WORLD[par]:IDENT),p=n.pivot||[0,0,0],j=JOINT[n.name];
   let A=IDENT;
   if(j&&Math.abs(j.val-j.pose)>1e-9){
    const dv=j.sign*(j.val-j.pose);
    if(j.kind==='prismatic'){A=T([j.axv[0]*dv,j.axv[1]*dv,j.axv[2]*dv]);}
    else if(j.waxis){A=mul4(mul4(T(p),rotAxis(j.axis,dv)),T([-p[0],-p[1],-p[2]]));}
    else{A=mul4(mul4(T(p),rotAxisV(j.axv,dv)),T([-p[0],-p[1],-p[2]]));}}
   WORLD[i]=mul4(base,A);}
  if(!open)break;}
}
function fitPosed(){
 if(!WORLD||S.ortho)return;
 let lo=[1e30,1e30,1e30],hi=[-1e30,-1e30,-1e30];
 for(const p of parts){if(!vis[p.rid]||!p.bb)continue;const M=partM(p),b=p.bb;
  for(let k=0;k<8;k++){const x=(k&1)?b[3]:b[0],y=(k&2)?b[4]:b[1],z=(k&4)?b[5]:b[2];
   const wx=M[0]*x+M[4]*y+M[8]*z+M[12],wy=M[1]*x+M[5]*y+M[9]*z+M[13],wz=M[2]*x+M[6]*y+M[10]*z+M[14];
   if(wx<lo[0])lo[0]=wx;if(wy<lo[1])lo[1]=wy;if(wz<lo[2])lo[2]=wz;
   if(wx>hi[0])hi[0]=wx;if(wy>hi[1])hi[1]=wy;if(wz>hi[2])hi[2]=wz;}}
 if(lo[0]>hi[0])return;
 tgt=[(lo[0]+hi[0])/2,(lo[1]+hi[1])/2,(lo[2]+hi[2])/2];
 const rad=.5*Math.hypot(hi[0]-lo[0],hi[1]-lo[1],hi[2]-lo[2]);
 const asp=cv.width/cv.height;
 const vf=FOV, hf=2*Math.atan(Math.tan(vf/2)*asp);          /* a portrait viewport is limited by the horizontal field */
 const f=Math.min(vf,hf);
 dist=Math.max(rad/Math.sin(f/2)*1.45,rad*1.05);
}
function partM(p){
 if(p.node==null||p.node<0||!WORLD||!WORLD[p.node])return IDENT;
 /* The node matrices are in WORLD coordinates and the vertex data is centred (V - centre).
    A matrix for centred data is T(-c) W T(+c): the rotation stays, and the translation becomes
    W.c - c. Getting this wrong keeps the built pose looking right (W is the identity there) and
    tears the body apart the moment a joint moves, because each part is shifted by its own amount. */
 const W=WORLD[p.node],c=D.centre,m=W.slice();
 m[12]=W[0]*c[0]+W[4]*c[1]+W[8]*c[2]+W[12]-c[0];
 m[13]=W[1]*c[0]+W[5]*c[1]+W[9]*c[2]+W[13]-c[1];
 m[14]=W[2]*c[0]+W[6]*c[1]+W[10]*c[2]+W[14]-c[2];
 return m;}
function selfCheck(){
 /* at the built pose every part matrix must be the identity: this is the check that would have
    caught a matrix applied in the wrong space, and it costs one frame at load */
 computeWorld();let worst=0;
 for(const p of parts){const m=partM(p);for(let i=0;i<16;i++){const want=(i%5===0)?1:0;worst=Math.max(worst,Math.abs(m[i]-want));}}
 const fails=[];
 if(worst>1e-6) fails.push('at the built pose a part matrix is not the identity (worst element off by '+worst.toFixed(4)+')');
 /* second assertion: move ONE joint and require that exactly the parts downstream of it change.
    This catches a wrong parent, a wrong child and a matrix applied to the wrong subtree, all of
    which pass the identity check at the built pose. */
 const N=D.nodes||[];
 if(N.length){
  const sub=ni=>{const out=new Set([ni]);let ch=true;while(ch){ch=false;for(let i=0;i<N.length;i++){if(out.has(i))continue;if(out.has(N[i].parent)){out.add(i);ch=true;}}}return out;};
  const key=()=>parts.map(p=>{const m=partM(p);return p.rid+':'+p.comp+':'+Array.from(m).map(v=>v.toFixed(6)).join(',');});
  const base=key();
  for(const j of (D.joints||[])){
   const ni=N.findIndex(n=>n.name===j.node); if(ni<0) continue;
   const save=JOINT[j.node].val;
   const mmj=(j.kind==='prismatic');const d30=mmj?0.02:30;
   let probe=j.pose+d30; if(probe>j.max) probe=j.pose-d30; if(probe<j.min) probe=j.max;
   JOINT[j.node].val=probe; computeWorld();
   const now=key(), down=sub(ni);
   parts.forEach((p,i)=>{const moved=now[i]!==base[i], should=down.has(p.node);
    if(moved&&!should) fails.push(j.node+' moved '+p.rid+' which is not downstream of it');
    if(!moved&&should) fails.push(j.node+' did not move '+p.rid+' which is downstream of it');});
   /* second check, different source: a coincident pair of vertices sitting ON this joint's axis
      cannot separate when the joint turns. If it does, a part is detached from the joint that
      claims it - which the declaration check cannot see, because the declaration is right. */
   for(const c of (D.contacts||[])){
    if(c.joint!==j.node)continue;
    const pa=parts.find(p=>p.rid===c.a),pb=parts.find(p=>p.rid===c.b);
    if(!pa||!pb)continue;
    const Ma=partM(pa),Mb=partM(pb),cc=D.centre;
    const x=c.p[0]-cc[0],y=c.p[1]-cc[1],z=c.p[2]-cc[2];
    const ax=Ma[0]*x+Ma[4]*y+Ma[8]*z+Ma[12],ay=Ma[1]*x+Ma[5]*y+Ma[9]*z+Ma[13],az=Ma[2]*x+Ma[6]*y+Ma[10]*z+Ma[14];
    const bx=Mb[0]*x+Mb[4]*y+Mb[8]*z+Mb[12],by=Mb[1]*x+Mb[5]*y+Mb[9]*z+Mb[13],bz=Mb[2]*x+Mb[6]*y+Mb[10]*z+Mb[14];
    const gap=Math.hypot(ax-bx,ay-by,az-bz);
    if(mmj){
     /* a slide legitimately separates a pair ON its axis, by exactly the distance it travelled and along the axis.
        Anything else - no separation, or separation off the axis - is the failure. */
     const want=Math.abs(JOINT[j.node].val-j.pose),ux=(ax-bx),uy=(ay-by),uz=(az-bz);
     const al=gap>1e-12?Math.abs(ux*j.axv[0]+uy*j.axv[1]+uz*j.axv[2])/gap:0;
     if(Math.abs(gap-want)>1.5e-3||al<0.999) fails.push('at '+j.node+' the pair '+c.a+' / '+c.b+' on the slide axis moved '+(gap*1000).toFixed(1)+' mm when the slide travelled '+(want*1000).toFixed(1)+' mm, and '+((1-al)*100).toFixed(2)+' per cent of it is off the axis - the part is not riding the slide');
    } else if(gap>1.5e-3) fails.push('at '+j.node+' the pair '+c.a+' / '+c.b+' sitting on the joint axis came apart by '+(gap*1000).toFixed(1)+' mm - a part is detached from the joint that claims it');}
   JOINT[j.node].val=save; computeWorld();
  }
 }
 if(fails.length){const e=document.getElementById('msg');if(e){e.textContent='VIEWER SELF-CHECK FAILED: '+fails.slice(0,4).join('; ')+'. The pose on this page cannot be trusted, so do not read geometry off it.';e.style.display='flex';}}
 return fails.length;
}
/* overlays live in each region's own frame: D.overlays_by_region[rid][kind] */
const ovr={};
function buildOverlaysByRegion(){
 const s=D.scale/32000;
 for(const rid in (D.overlays_by_region||{})){
  const set={};for(const k in D.overlays_by_region[rid]){const O=D.overlays_by_region[rid][k];if(!O||!O.n)continue;
   const q=unpack16(O.p,O.n,3),pos=new Float32Array(O.n*3);
   for(let i=0;i<pos.length;i++){const v=q[i];pos[i]=((v&0x8000?v-65536:v))*s;}
   const vb=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,vb);gl.bufferData(gl.ARRAY_BUFFER,pos,gl.STATIC_DRAW);set[k]={vb,n:O.n};}
  ovr[rid]=set;}
}
function jointBar(){
 const J=D.joints||[];const bar=document.getElementById('jbar');if(!bar)return;
 if(!J.length){bar.style.display='none';return;}
 let h='<b>joints</b> <span class="m">limits from the spec table</span>';
 J.forEach((j,i)=>{const st=JOINT[j.node]||{val:j.pose};const mm=(j.kind==='prismatic');const u=mm?' mm':'&deg;';const s=mm?1000:1;
  h+='<div class="jr"><label>'+esc(j.node)+' <span class="m">'+esc(j.axis)+(mm?' &middot; slide':'')+'</span></label>'+
     '<input type="range" data-j="'+i+'" min="'+(j.min*s)+'" max="'+(j.max*s)+'" step="0.5" value="'+(st.val*s)+'">'+
     '<span class="jv" id="jv'+i+'">'+(st.val*s).toFixed(1)+u+'</span>'+
     '<div class="jm">'+(j.min*s).toFixed(1)+u+' to '+(j.max*s).toFixed(1)+u+' &middot; '+esc(j.kind||'revolute')+' &middot; cell <span class="m">'+esc(j.range_cell)+'</span> ('+esc(j.range_state||'')+') &middot; axis cell '+esc(j.axis_cell)+' ('+esc(j.axis_state||'')+'): &ldquo;'+esc(j.axis)+'&rdquo; in the body frame (z up), checked against the sweep</div></div>';});
 bar.innerHTML=h;bar.style.display='block';
 bar.querySelectorAll('input[type=range]').forEach(inp=>{
  inp.addEventListener('input',()=>{const i=+inp.dataset.j,j=J[i];const mm=(j.kind==='prismatic');const s=mm?1000:1;
   JOINT[j.node].val=(+inp.value)/s;
   document.getElementById('jv'+i).textContent=(+inp.value).toFixed(1)+(mm?' mm':'\u00b0');
   computeWorld();poseReadout();draw();});});
 poseReadout();
}
function poseReadout(){
 const J=D.joints||[];const e=document.getElementById('pose');if(!e)return;
 if(!J.length){e.textContent='';return;}
 const moved=J.filter(j=>Math.abs((JOINT[j.node]||{val:j.pose}).val-j.pose)>1e-6);
 const uu=j=>((j.kind==='prismatic')?' mm':'&deg;');const ss=j=>((j.kind==='prismatic')?1000:1);
 e.innerHTML='pose: '+(moved.length?moved.map(j=>esc(j.node)+' '+(JOINT[j.node].val*ss(j)).toFixed(1)+uu(j)+' <span class="m">(built '+(j.pose*ss(j)).toFixed(1)+uu(j)+')</span>').join(' &middot; '):'<span class="m">built pose, all joints at their built values</span>');
}
/* per-region state table: every spec-table cell each region reads, worst first */
function cellTable(){
 const R=D.regions||[];if(!R.length||!R[0].cells)return '';
 let h='<table class="ct"><tr><th>region</th><th>cells it reads</th><th>worst</th></tr>';
 for(const r of R){
  const cells=r.cells||[];const w=r.worst;
  h+='<tr><td class="m">'+esc(r.id)+'</td><td>'+(cells.length?cells.map(c=>'<span class="cs '+c.state+'">'+esc(c.id)+'</span>').join(' '):'<span class="m">no cell of its own &middot; reads its part&rsquo;s cells</span>')+'</td><td>'+
   (w?'<b class="cs '+w.state+'">'+w.state+'</b> '+esc(w.id)+(w.settle?' <span class="m">&rarr; '+esc(w.settle)+'</span>':''):'<span class="m">&mdash;</span>')+'</td></tr>';}
 h+='</table><div class="m" style="font-size:11px;margin-top:3px">a cell belongs to a region when its id is the region id or begins with the region id + &ldquo;.&rdquo; &middot; state order worst first: unresolved &gt; assumed &gt; rule &gt; user</div>';
 return h;
}

/* ---------- UI ---------- */
const fmt=x=>x.toLocaleString('en-US');
function el_(t,c,h){const e=document.createElement(t);if(c)e.className=c;if(h!=null)e.innerHTML=h;return e;}
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
function tcShort(t){/* a commit hash plus its dirty flag: truncating the hash must never truncate the flag */
 const v=String(t||'');if(!v||v==='UNVERSIONED-COPY')return v||'UNVERSIONED-COPY';
 const dirty=/-dirty$/.test(v);return v.replace(/-dirty$/,'').slice(0,12)+(dirty?'-dirty':'');}
function header(){const B=D.build,g=B.gate==='closed';
 let h='<b class="gate '+(g?'closed':'open')+'">GATE '+B.gate.toUpperCase()+(g?' &middot; PROVISIONAL':'')+'</b><b>'+esc(D.name)+'</b>'+
  '<br>commit <span class="m">'+esc(String(B.commit).slice(0,12))+'</span>'+(B.tree_clean?'':' <b style="color:#b3261e">(tree dirty)</b>')+
  ' &nbsp; sha256 <span class="m">'+esc(String(B.mesh_sha256).slice(0,16))+'&hellip;</span> &nbsp; spec <span class="m">'+esc(B.spec_table)+'</span>'+
  '<br>tool studio_inspect <span class="m">'+esc(tcShort(D.tool))+'</span>'+
  (String(D.tool||'').indexOf('UNVERSIONED')===0?' <b style="color:#b3261e">this copy of the tool is not in a git checkout, so it cannot name itself</b>':'');
 if(g&&D.refusals&&D.refusals.length)h+='<br><span style="color:#b3261e">'+D.refusals.map(r=>esc(r.text)).join(' &middot; ')+'</span>';
 if(D.notes&&D.notes.length)h+='<br><span style="color:#8a5a00">'+D.notes.map(esc).join(' &middot; ')+'</span>';
 if(D.warnings&&D.warnings.length)h+='<br><b style="color:#b3261e">GLB vs SPEC TABLE: </b><span style="color:#b3261e">'+D.warnings.map(esc).join(' &middot; ')+'</span>';
 const hd=document.getElementById('hdr');hd.innerHTML=h;
 document.getElementById('bar').style.top=(hd.offsetHeight+2)+'px';}
function legend(){const L=document.getElementById('lg');
 L.innerHTML=['user','rule','assumed','unresolved'].map(s=>'<span class="sw" style="background:'+SCH(s)+'"></span>'+s+' ('+D.regions.filter(r=>r.state===s).length+')').join(' &nbsp; ')+' &nbsp; <span style="color:#b3261e">unresolved = outline only, never geometry</span>';}
function panel(){const P=document.getElementById('panel');let h='<div style="display:flex;justify-content:space-between;align-items:center"><b>Parts and regions</b><button id="pc">Close</button></div>';
 if(D.notes&&D.notes.length){h+='<h4>Manifest notes</h4>';for(const n of D.notes)h+='<div class="note" style="color:#8a5a00;margin:4px 0">'+esc(n)+'</div>';}
 if(D.refusals&&D.refusals.length){h+='<h4>Gate closed because</h4>';for(const r of D.refusals){h+='<div class="row" style="display:block"><b>'+esc(r.cell||'')+'</b>'+
  (r.state?' &middot; '+esc(r.state):'')+(r.pending?' &middot; pending':'')+'<div class="note">assumed '+esc(r.value==null?'':JSON.stringify(r.value))+'</div>'+
  (r.would_change?'<div class="note">would change: '+esc(r.would_change)+'</div>':'')+(r.settle?'<div class="note">settles it: '+esc(r.settle)+'</div>':'')+'</div>';}}
 if(cellTable()){h+='<h4>Cells each region reads</h4>'+cellTable();}
 h+='<div style="margin:6px 0"><button id="pa">All</button> <button id="pn">None</button></div>';
 const byPart={};for(const r of D.regions)(byPart[r.part]=byPart[r.part]||[]).push(r);
 for(const pn in byPart){h+='<h4>'+esc(pn)+'</h4>';
  for(const r of byPart[pn]){const geo=r.state!=='unresolved';
   h+='<div class="row">'+(geo?'<input type="checkbox" data-r="'+esc(r.id)+'" checked>':'<span style="width:18px"></span>')+
    '<div><span class="sw" style="background:'+SCH(r.state)+'"></span><b>'+esc(r.id)+'</b> &middot; '+r.state+(r.rule?' &middot; '+esc(r.rule):'')+(r.confidence!=null?' &middot; conf '+r.confidence:'')+
    '<div class="note">'+esc(r.note||'')+'</div><div class="note">'+(geo?fmt(r.tris)+' triangles':(r.location?'no geometry. proxy outline at the marked location':'UNLOCATABLE: listed only, no location, not drawn'))+'</div></div></div>';}}
 P.innerHTML=h;
 P.querySelectorAll('input[data-r]').forEach(i=>i.onchange=()=>{vis[i.dataset.r]=i.checked;draw();});
 document.getElementById('pc').onclick=()=>P.style.display='none';
 document.getElementById('pa').onclick=()=>{P.querySelectorAll('input[data-r]').forEach(i=>{i.checked=true;vis[i.dataset.r]=true});draw();};
 document.getElementById('pn').onclick=()=>{P.querySelectorAll('input[data-r]').forEach(i=>{i.checked=false;vis[i.dataset.r]=false});draw();};}
function info(){const lo=D.bbox[0],hi=D.bbox[1];
 document.getElementById('ro').textContent=fmt(D.tris)+' triangles   '+fmt(D.verts)+' vertices   full resolution';
 document.getElementById('nt').textContent='bbox  x '+(hi[0]-lo[0]).toFixed(4)+'   y '+(hi[1]-lo[1]).toFixed(4)+'   z '+(hi[2]-lo[2]).toFixed(4)+' m';
 const C=D.counts;
 if(C) document.getElementById('nt').textContent+='   sharp '+fmt(C.sharp||0)+'  open '+fmt(C.open||0)+'  non-manifold '+fmt(C.nonman||0)+'  AT THE BUILT POSE (an edge count without its pose means nothing: the same body reads 128 built and 2 at base -15 / elbow 90 / head 30)';}
const tg=(id,k)=>{const b=document.getElementById(id);b.onclick=()=>{S[k]=!S[k];b.classList.toggle('on',S[k]);draw();};};
if(!SHOT||true){
 document.querySelectorAll('[data-v]').forEach(b=>b.onclick=()=>goTo(b.dataset.v,false));
 tg('bw','wire');tg('be','edg');tg('bb','bnd');tg('bc','clay');
 document.getElementById('bp').onclick=()=>{const p=document.getElementById('panel');p.style.display=p.style.display==='block'?'none':'block';};
}
/* cutaway: the way to see an inner surface. One plane, axis x/y/z, slider, flip. */
(function(){const b=document.getElementById('bcut'),s=document.getElementById('cutr'),f=document.getElementById('cutf');
 const names=['Cut: off','Cut x','Cut y','Cut z'];let k=0;
 function sync(){const cl=S.clip;cl.axis=k-1;b.textContent=names[k];b.classList.toggle('on',k>0);s.style.display=f.style.display=k>0?'':'none';
  if(k>0){const lo=D.bbox[0][k-1]-D.centre[k-1],hi=D.bbox[1][k-1]-D.centre[k-1];s.min=lo;s.max=hi;s.step=(hi-lo)/400;if(!(+s.value>=lo&&+s.value<=hi))s.value=0;cl.val=+s.value;}draw();}
 b.onclick=()=>{k=(k+1)%4;if(k>0)s.value=0;sync();};s.oninput=()=>{S.clip.val=+s.value;draw();};
 f.onclick=()=>{S.clip.flip=!S.clip.flip;f.classList.toggle('on',S.clip.flip);draw();};})();
const ptr=new Map();let last=null;
function snap(){const a=[...ptr.values()];if(a.length===1)return{n:1,x:a[0].x,y:a[0].y};
 if(a.length>=2){const dx=a[0].x-a[1].x,dy=a[0].y-a[1].y;return{n:2,x:(a[0].x+a[1].x)/2,y:(a[0].y+a[1].y)/2,d:Math.hypot(dx,dy)||1};}return null;}
cv.addEventListener('pointerdown',e=>{cv.setPointerCapture(e.pointerId);ptr.set(e.pointerId,{x:e.clientX,y:e.clientY});last=snap();anim=null;});
cv.addEventListener('pointermove',e=>{if(!ptr.has(e.pointerId))return;ptr.set(e.pointerId,{x:e.clientX,y:e.clientY});const s=snap();
 if(last&&s&&s.n===last.n){
  if(s.n===1){az+=(s.x-last.x)*.0085;el+=(s.y-last.y)*.0085;el=Math.max(-1.5,Math.min(1.5,el));}
  else{dist=Math.max(R*.05,Math.min(R*12,dist*last.d/s.d));
   const h=2*dist*Math.tan(FOV/2),k=h/innerHeight,dx=(s.x-last.x)*k,dy=(s.y-last.y)*k;
   const rx=[-Math.cos(az),Math.sin(az),0],uy=[-Math.sin(el)*Math.sin(az),-Math.sin(el)*Math.cos(az),Math.cos(el)];
   for(let i=0;i<3;i++)tgt[i]-=rx[i]*dx-uy[i]*dy;}}
 last=s;draw();});
function end(e){ptr.delete(e.pointerId);last=snap();}
cv.addEventListener('pointerup',end);cv.addEventListener('pointercancel',end);
cv.addEventListener('wheel',e=>{e.preventDefault();anim=null;dist=Math.max(R*.05,Math.min(R*12,dist*Math.exp(e.deltaY*.0015)));draw();},{passive:false});
cv.addEventListener('contextmenu',e=>e.preventDefault());
addEventListener('resize',()=>{header();draw();});
/* harness for the sheet renderer: fixed orthographic camera, one scale for every view */
window.__render=function(o){S.clip=o.clip||{axis:-1,val:0,flip:false};S.mode=o.mode||null;S.ortho=o.ortho?{ppm:o.ppm}:null;az=o.az;el=o.el;draw();};
window.__viewer={get az(){return az},get el(){return el},get dist(){return dist},get tgt(){return tgt},S,vis,parts,draw,goTo,D};
if(gl&&ext){try{jointState();computeWorld();buildParts();buildOverlays();if(D.overlays_by_region)buildOverlaysByRegion();else buildOverlays();buildProxies();}catch(e){fail('Could not decode the mesh: '+e.message);}
 header();legend();panel();info();jointBar();selfCheck();goTo('three4',true);fitPosed();draw();}
