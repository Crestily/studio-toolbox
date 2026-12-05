/* ---------- inflate (raw deflate), no dependencies ---------- */
const LBASE=[3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258];
const LEXT=[0,0,0,0,0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3,4,4,4,4,5,5,5,5,0];
const DBASE=[1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577];
const DEXT=[0,0,0,0,1,1,2,2,3,3,4,4,5,5,6,6,7,7,8,8,9,9,10,10,11,11,12,12,13,13];
const CLORD=[16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15];
function huff(len,n){const count=new Uint16Array(16),offs=new Uint16Array(16),sym=new Uint16Array(n);
 for(let i=0;i<n;i++)count[len[i]]++;count[0]=0;
 for(let i=1;i<16;i++)offs[i]=offs[i-1]+count[i-1];
 for(let i=0;i<n;i++)if(len[i])sym[offs[len[i]]++]=i;
 return {count,sym};}
let FIXL=null,FIXD=null;
function inflate(src,outLen){
 let pos=0,bb=0,bc=0;const out=new Uint8Array(outLen);let op=0;
 function bit(){if(bc===0){bb=src[pos++];bc=8;}const v=bb&1;bb>>=1;bc--;return v;}
 function bits(n){let v=0;for(let i=0;i<n;i++)v|=bit()<<i;return v;}
 function dec(h){let code=0,first=0,idx=0;
  for(let l=1;l<16;l++){code|=bit();const c=h.count[l];if(code-c<first)return h.sym[idx+(code-first)];idx+=c;first+=c;first<<=1;code<<=1;}
  throw new Error('bad code');}
 let fin;
 do{fin=bit();const t=bits(2);
  if(t===0){bc=0;const len=src[pos]|(src[pos+1]<<8);pos+=4;out.set(src.subarray(pos,pos+len),op);op+=len;pos+=len;continue;}
  let hl,hd;
  if(t===1){
   if(!FIXL){const l=new Uint8Array(288);for(let i=0;i<144;i++)l[i]=8;for(let i=144;i<256;i++)l[i]=9;for(let i=256;i<280;i++)l[i]=7;for(let i=280;i<288;i++)l[i]=8;
    FIXL=huff(l,288);const d=new Uint8Array(30).fill(5);FIXD=huff(d,30);}
   hl=FIXL;hd=FIXD;
  }else if(t===2){
   const nl=bits(5)+257,nd=bits(5)+1,nc=bits(4)+4;const cl=new Uint8Array(19);
   for(let i=0;i<nc;i++)cl[CLORD[i]]=bits(3);
   const hc=huff(cl,19);const lens=new Uint8Array(nl+nd);let i=0;
   while(i<nl+nd){const s=dec(hc);
    if(s<16)lens[i++]=s;
    else{let prev=0,rep;
     if(s===16){prev=lens[i-1];rep=3+bits(2);}else if(s===17)rep=3+bits(3);else rep=11+bits(7);
     while(rep--)lens[i++]=prev;}}
   hl=huff(lens.subarray(0,nl),nl);hd=huff(lens.subarray(nl),nd);
  }else throw new Error('bad block');
  for(;;){const s=dec(hl);
   if(s<256)out[op++]=s;
   else if(s===256)break;
   else{const k=s-257;const len=LBASE[k]+bits(LEXT[k]);const ds=dec(hd);const dist=DBASE[ds]+bits(DEXT[ds]);
    for(let j=0;j<len;j++){out[op]=out[op-dist];op++;}}}
 }while(!fin);
 return out;}
function b64bytes(s){const bin=atob(s),n=bin.length,a=new Uint8Array(n);for(let i=0;i<n;i++)a[i]=bin.charCodeAt(i);return a;}
/* undo: raw deflate -> [lo plane][hi plane], component-major -> running sum mod 65536 */
function unpack16(s,n,nc){const raw=inflate(b64bytes(s),n*nc*2);const out=new Uint16Array(n*nc);const tot=n*nc;
 for(let c=0;c<nc;c++){let acc=0;for(let i=0;i<n;i++){const k=c*n+i;acc=(acc+(raw[k]|(raw[tot+k]<<8)))&0xffff;out[i*nc+c]=acc;}}
 return out;}

