'use strict';
/* The person's own photo inside the live engines. Everything here runs in the page on the person's phone: the photo is never sent anywhere.
   From one photo it makes what the engines read from the picture store: the person cut out (p_me), the place without them (s_own_*), the whole photo (s_whole_*),
   depth, the shape of the surface (n_me) and the photo lit from 14 sides (l_me). */
const MW=360,MH=480,SW=90,SH0=120;
const CutOut={
  /* the average colour of each small square */
  small(c){const q=CV(SW,SH0);q.x.drawImage(c,0,0,SW,SH0);const d=q.x.getImageData(0,0,SW,SH0).data,o=new Float32Array(SW*SH0*3);for(let i=0;i<SW*SH0;i++){const r=d[i*4]/255,g=d[i*4+1]/255,b=d[i*4+2]/255,l=.3*r+.59*g+.11*b;o[i*3]=l*.8;o[i*3+1]=(r-l)*1.5;o[i*3+2]=(b-l)*1.5;}return o;},
  /* where a person usually is in a portrait: a head, and shoulders under it. -1 … 1 */
  prior(x,y){const u=x/SW,v=y/SH0,hd=hypot((u-.5)/.21,(v-.36)/.24),bw=mix(.16,.44,clamp((v-.50)/.35)),bd=v>.5?abs(u-.5)/bw:9;const k=min(hd,bd);return clamp(1.25-k,-1,1);},
  /* six colours that stand for one side */
  centres(F,w,n){const r=rng(11),C0=[];const N=SW*SH0;let g=0;while(C0.length<n&&g++<9000){const i=floor(r()*N);if(w[i]>.6)C0.push([F[i*3],F[i*3+1],F[i*3+2]]);}if(!C0.length)return[];for(let it=0;it<6;it++){const S=C0.map(()=>[0,0,0,1e-6]);for(let i=0;i<N;i+=2){if(w[i]<.5)continue;let b=0,bd=9e9;for(let k=0;k<C0.length;k++){const c=C0[k],d=(F[i*3]-c[0])**2+(F[i*3+1]-c[1])**2+(F[i*3+2]-c[2])**2;if(d<bd){bd=d;b=k;}}const s=S[b],q=w[i];s[0]+=F[i*3]*q;s[1]+=F[i*3+1]*q;s[2]+=F[i*3+2]*q;s[3]+=q;}S.forEach((s,k)=>{if(s[3]>.01)C0[k]=[s[0]/s[3],s[1]/s[3],s[2]/s[3]];});}return C0;},
  near(F,i,C0){let bd=9e9;for(const c of C0){const d=(F[i*3]-c[0])**2+(F[i*3+1]-c[1])**2+(F[i*3+2]-c[2])**2;if(d<bd)bd=d;}return bd;},
  /* the mask, small. said: what the person painted themselves, 1 keep, -1 take away, 0 nothing */
  find(F,said){const N=SW*SH0,P=new Float32Array(N),m=new Float32Array(N),fix=(i,v)=>said[i]?(said[i]>0?1:0):v;
    for(let i=0;i<N;i++){P[i]=this.prior(i%SW,floor(i/SW));m[i]=fix(i,P[i]>.15?1:P[i]<-.35?0:.5);}
    for(let it=0;it<5;it++){const fg=this.centres(F,m,6),bg=this.centres(F,m.map(v=>1-v),6);if(!fg.length||!bg.length)break;
      const lk=new Float32Array(N);for(let i=0;i<N;i++){const a=this.near(F,i,bg),b=this.near(F,i,fg);lk[i]=clamp((a-b)*70,-3,3)+P[i]*2.4;}
      for(let i=0;i<N;i++)m[i]=fix(i,1/(1+exp(-lk[i])));
      for(let s=0;s<5;s++){const o=m.slice();for(let y=0;y<SH0;y++)for(let x=0;x<SW;x++){const i=y*SW+x;let a=o[i],w=1;for(const[dx,dy]of[[1,0],[-1,0],[0,1],[0,-1]]){const X=x+dx,Y=y+dy;if(X<0||Y<0||X>=SW||Y>=SH0)continue;const j=Y*SW+X,d=(F[i*3]-F[j*3])**2+(F[i*3+1]-F[j*3+1])**2+(F[i*3+2]-F[j*3+2])**2,q=exp(-d*160);a+=o[j]*q;w+=q;}m[i]=fix(i,a/w);}}}
    return this.whole(m,said);},
  /* the one big piece in the middle, without holes */
  whole(m,said){const N=SW*SH0,id=new Int32Array(N),sz=[0],mid=[0];let n=0;const flood=(st,ok,mark)=>{const q=[st];mark(st);while(q.length){const i=q.pop(),x=i%SW,y=floor(i/SW);for(const[dx,dy]of[[1,0],[-1,0],[0,1],[0,-1]]){const X=x+dx,Y=y+dy;if(X<0||Y<0||X>=SW||Y>=SH0)continue;const j=Y*SW+X;if(ok(j)){mark(j);q.push(j);}}}};
    for(let i=0;i<N;i++)if(m[i]>.5&&!id[i]){n++;sz[n]=0;mid[n]=0;flood(i,j=>m[j]>.5&&!id[j],j=>{id[j]=n;sz[n]++;if(this.prior(j%SW,floor(j/SW))>0)mid[n]++;});}
    let b=0;for(let k=1;k<=n;k++)if(!b||mid[k]>mid[b])b=k;for(let i=0;i<N;i++)if(id[i]!==b&&said[i]<=0&&!(id[i]&&sz[id[i]]>400&&mid[id[i]]>200))m[i]=min(m[i],.02);
    const out=new Uint8Array(N);for(let x=0;x<SW;x++)for(const i of[x])if(m[i]<=.5&&!out[i])flood(i,j=>m[j]<=.5&&!out[j],j=>{out[j]=1;});for(let y=0;y<SH0;y++)for(const i of[y*SW,y*SW+SW-1])if(m[i]<=.5&&!out[i])flood(i,j=>m[j]<=.5&&!out[j],j=>{out[j]=1;});
    for(let i=0;i<N;i++)if(!out[i]&&m[i]<=.5&&said[i]>=0)m[i]=1;return m;},
  /* the mask at 360 × 480, its edge led by the edges in the photo */
  large(m,c){const q=CV(MW,MH);q.x.drawImage(c,0,0,MW,MH);const D=q.x.getImageData(0,0,MW,MH).data,s=CV(SW,SH0);s.x.drawImage(c,0,0,SW,SH0);const S=s.x.getImageData(0,0,SW,SH0).data,o=new Float32Array(MW*MH);
    for(let y=0;y<MH;y++)for(let x=0;x<MW;x++){const i=y*MW+x,cx=floor(x/4),cy=floor(y/4);const v0=m[cy*SW+cx];let a=0,w=0;for(let j=-2;j<=2;j++)for(let k=-2;k<=2;k++){const X=cx+k,Y=cy+j;if(X<0||Y<0||X>=SW||Y>=SH0)continue;const t=Y*SW+X,d=((D[i*4]-S[t*4])**2+(D[i*4+1]-S[t*4+1])**2+(D[i*4+2]-S[t*4+2])**2)/65025,q2=exp(-d*60-((x/4-X-.5)**2+(y/4-Y-.5)**2)*.35)+1e-5;a+=m[t]*q2;w+=q2;}o[i]=sm(.36,.64,w?a/w:v0);}
    return blur1(o,MW,MH,1);}
};
/* a soft average, in two passes */
function blur1(s,w,h,r){const t=new Float32Array(w*h),o=new Float32Array(w*h),n=2*r+1;for(let y=0;y<h;y++){let a=0;for(let x=-r;x<=r;x++)a+=s[y*w+clamp(x,0,w-1)];for(let x=0;x<w;x++){t[y*w+x]=a/n;a+=s[y*w+min(w-1,x+r+1)]-s[y*w+max(0,x-r)];}}for(let x=0;x<w;x++){let a=0;for(let y=-r;y<=r;y++)a+=t[clamp(y,0,h-1)*w+x];for(let y=0;y<h;y++){o[y*w+x]=a/n;a+=t[min(h-1,y+r+1)*w+x]-t[max(0,y-r)*w+x];}}return o;}
const soft3=(s,r)=>blur1(blur1(blur1(s,MW,MH,r),MW,MH,r),MW,MH,r);
const toMask=(m,w,h)=>{const c=CV(w,h),d=c.x.createImageData(w,h);for(let i=0;i<w*h;i++){d.data[i*4]=d.data[i*4+1]=d.data[i*4+2]=255;d.data[i*4+3]=clamp(m[i])*255;}c.x.putImageData(d,0,0);return c;};

const Mine={
  photo:null,said:new Int8Array(SW*SH0),F:null,mask:null,
  /* a 3:4 piece of the photo, a little above the middle, where faces are */
  crop(im,size=1080){const w=im.width,h=im.height,q=min(w/3,h/4),cw=q*3,ch=q*4,k=min(1,size/cw),c=CV(max(360,cw*k),max(480,ch*k));c.x.drawImage(im,(w-cw)/2,(h-ch)*.35,cw,ch,0,0,c.w,c.h);return c;},
  clear:null,
  /* a picture that brings its own see-through background (my own avatar) is cut along it, and gets a calm colour behind */
  edge(P){const c=CV(MW,MH);c.x.drawImage(P.c,0,0,MW,MH);const d=c.x.getImageData(0,0,MW,MH).data,m=new Float32Array(MW*MH);let n=0;for(let i=0;i<MW*MH;i++){m[i]=d[i*4+3]/255;if(m[i]<.5)n++;}if(n<MW*MH*.05||n>MW*MH*.95)return null;P.x.globalCompositeOperation='destination-over';P.x.fillStyle='#e9edf6';P.x.fillRect(0,0,P.w,P.h);P.x.globalCompositeOperation='source-over';return m;},
  set(im){this.photo=this.crop(im);this.clear=this.edge(this.photo);this.said.fill(0);this.F=CutOut.small(this.photo.c);this.again();},
  /* the person paints on the cut: X, Y in the picture's own 360 × 480 */
  dab(X,Y,keep,r=16){const cx=X/4,cy=Y/4,R0=r/4;for(let y=floor(cy-R0);y<=cy+R0;y++)for(let x=floor(cx-R0);x<=cx+R0;x++)if(x>=0&&y>=0&&x<SW&&y<SH0&&hypot(x-cx,y-cy)<=R0)this.said[y*SW+x]=keep?1:-1;},
  again(){if(!this.photo)return;this.mask=this.clear&&!this.said.some(Boolean)?this.clear:CutOut.large(CutOut.find(this.F,this.said),this.photo.c);this.make();},
  put(n,c){const o=IMG[n];if(o&&o.t&&GLX.g)GLX.g.deleteTexture(o.t);IMG[n]={u:1e9,b:c,w:c.width,h:c.height,t:null,p:Promise.resolve()};},
  make(){const P=this.photo,m=this.mask,mc0=toMask(m,MW,MH);
    const me=CV(P.w,P.h);me.x.drawImage(P.c,0,0);me.x.globalCompositeOperation='destination-in';me.x.drawImage(mc0.c,0,0,P.w,P.h);this.put('p_me',me.c);
    const bg=this.behind(P,m);this.lights('own',bg.c);this.lights('whole',P.c);
    const D=n=>{const c=CV(MW,MH),d=c.x.createImageData(MW,MH);for(let i=0;i<MW*MH;i++){const v=floor(i/MW)/MH,g=.05+.5*v*v,z=n?max(g,.72*m[i]):g;d.data[i*4]=d.data[i*4+1]=d.data[i*4+2]=z*255;d.data[i*4+3]=255;}c.x.putImageData(d,0,0);return c.c;};
    this.put('s_own_depth',D(0));this.put('s_whole_depth',D(1));this.shape(P,m);
    const A=CV(1,1);A.x.drawImage(P.c,0,0,1,1);const a=A.x.getImageData(0,0,1,1).data,hex='#'+[0,1,2].map(i=>a[i].toString(16).padStart(2,'0')).join('');PP.me[1]=mc(hex,'#0a0a18',.72);PP.me[2]=mc(hex,'#ffffff',.18);STL.clear();LV.own=true;},
  /* the place without the person: what is around them flows in */
  behind(P,m){const w0=MW/2,h0=MH/2,q=CV(w0,h0);q.x.drawImage(P.c,0,0,w0,h0);const d=q.x.getImageData(0,0,w0,h0).data,wide=blur1(m,MW,MH,7);let w=w0,h=h0,L0=[];let lv={w,h,a:new Float32Array(w*h*4)};
    for(let y=0;y<h;y++)for(let x=0;x<w;x++){const i=y*w+x,k=wide[y*2*MW+x*2]>.03?0:1;lv.a[i*4]=d[i*4]*k;lv.a[i*4+1]=d[i*4+1]*k;lv.a[i*4+2]=d[i*4+2]*k;lv.a[i*4+3]=k;}
    L0.push(lv);while(lv.w>2&&lv.h>2){const W1=ceil(lv.w/2),H1=ceil(lv.h/2),n={w:W1,h:H1,a:new Float32Array(W1*H1*4)};for(let y=0;y<lv.h;y++)for(let x=0;x<lv.w;x++){const i=(y*lv.w+x)*4,j=(floor(y/2)*W1+floor(x/2))*4;for(let k=0;k<4;k++)n.a[j+k]+=lv.a[i+k];}for(let i=0;i<W1*H1;i++){const s=n.a[i*4+3];if(s>1)for(let k=0;k<4;k++)n.a[i*4+k]/=s;}L0.push(n);lv=n;}
    const top=L0[L0.length-1];for(let i=0;i<top.w*top.h;i++)if(top.a[i*4+3]<.001){top.a.set([60,60,70,1],i*4);}
    for(let l=L0.length-2;l>=0;l--){const a=L0[l],b=L0[l+1],at=(x,y,k)=>{const i=(clamp(y,0,b.h-1)*b.w+clamp(x,0,b.w-1))*4,s=max(.001,b.a[i+3]);return b.a[i+k]/s;};for(let y=0;y<a.h;y++)for(let x=0;x<a.w;x++){const i=(y*a.w+x)*4,s=a.a[i+3];if(s>=1)continue;const X=(x-.5)/2,Y=(y-.5)/2,x0=floor(X),y0=floor(Y),fx=X-x0,fy=Y-y0;for(let k=0;k<3;k++){const v=mix(mix(at(x0,y0,k),at(x0+1,y0,k),fx),mix(at(x0,y0+1,k),at(x0+1,y0+1,k),fx),fy);a.a[i+k]+=v*(1-s);}a.a[i+3]=1;}}
    const f=CV(w0,h0),o=f.x.createImageData(w0,h0);for(let i=0;i<w0*h0;i++){for(let k=0;k<3;k++)o.data[i*4+k]=L0[0].a[i*4+k];o.data[i*4+3]=255;}f.x.putImageData(o,0,0);
    const hole=toMask(blur1(m.map((v,i)=>wide[i]>.03?1:0),MW,MH,3),MW,MH),g=CV(P.w,P.h);g.x.drawImage(f.c,0,0,P.w,P.h);g.x.globalCompositeOperation='destination-in';g.x.drawImage(hole.c,0,0,P.w,P.h);const c=CV(P.w,P.h);c.x.drawImage(P.c,0,0);c.x.drawImage(g.c,0,0);return c;},
  /* a photo as four lights: bright colours, bright warm spots, the sky's soft light, and the photo as it was taken */
  lights(n,c){this.put(`s_${n}_sun`,c);const q=CV(MW,MH);q.x.drawImage(c,0,0,MW,MH);const d=q.x.getImageData(0,0,MW,MH).data,mk=f=>{const o=CV(MW,MH),e=o.x.createImageData(MW,MH);for(let i=0;i<MW*MH;i++){const r=d[i*4]/255,g=d[i*4+1]/255,b=d[i*4+2]/255,v=f(r,g,b,.3*r+.59*g+.11*b);for(let k=0;k<3;k++)e.data[i*4+k]=clamp(v[k])*255;e.data[i*4+3]=255;}o.x.putImageData(e,0,0);return o.c;};
    this.put(`s_${n}_neon`,mk((r,g,b)=>{const hi=max(r,g,b),s=hi?(hi-min(r,g,b))/hi:0,k=sm(.25,.7,s)*sm(.25,.8,hi)*1.25;return[r*k,g*k,b*k];}));
    this.put(`s_${n}_lamps`,mk((r,g,b,l)=>{const k=sm(.45,.92,l);return[r*k*1.15,g*k*.95,b*k*.7];}));
    this.put(`s_${n}_sky`,mk((r,g,b,l)=>[mix(r,l,.6)*.62,mix(g,l,.6)*.72,mix(b,l,.5)*.95]));},
  /* the shape of the person: round at the edge, with the folds and features the light in the photo shows. From it come the metal looks, the hologram and the lamp */
  shape(P,m){const q=CV(MW,MH);q.x.drawImage(P.c,0,0,MW,MH);const d=q.x.getImageData(0,0,MW,MH).data,N=MW*MH,l=new Float32Array(N);for(let i=0;i<N;i++)l[i]=(.3*d[i*4]+.59*d[i*4+1]+.11*d[i*4+2])/255;
    const dome=soft3(m,13),fine=blur1(blur1(l,MW,MH,2),MW,MH,2),wide=soft3(l,9),H0=new Float32Array(N);for(let i=0;i<N;i++)H0[i]=sqrt(clamp((dome[i]-.30)/.70))*30+(fine[i]-wide[i])*26*m[i];
    const h=blur1(H0,MW,MH,1),nx=new Float32Array(N),ny=new Float32Array(N),nz=new Float32Array(N);for(let y=0;y<MH;y++)for(let x=0;x<MW;x++){const i=y*MW+x,a=(h[y*MW+max(0,x-1)]-h[y*MW+min(MW-1,x+1)])*.75,b=-(h[max(0,y-1)*MW+x]-h[min(MH-1,y+1)*MW+x])*.75,k=1/sqrt(a*a+b*b+1);nx[i]=a*k;ny[i]=b*k;nz[i]=k;}
    const n=CV(MW,MH),e=n.x.createImageData(MW,MH),z=CV(MW,MH),f=z.x.createImageData(MW,MH);for(let i=0;i<N;i++){e.data[i*4]=(nx[i]*.5+.5)*255;e.data[i*4+1]=(ny[i]*.5+.5)*255;e.data[i*4+2]=(nz[i]*.5+.5)*255;e.data[i*4+3]=m[i]*255;const v=clamp(.35+h[i]/30*.45)*255;f.data[i*4]=f.data[i*4+1]=f.data[i*4+2]=v;f.data[i*4+3]=255;}n.x.putImageData(e,0,0);z.x.putImageData(f,0,0);this.put('n_me',n.c);this.put('d_me',z.c);
    const at=CV(MW*5,MH*3),t=at.x.createImageData(MW,MH);for(let j=0;j<14;j++){const a=j*PI/6,v=j===12?[0,.96,.28]:j===13?[0,-.96,.28]:[sin(a)*.985,.12,cos(a)*.985];for(let i=0;i<N;i++){const s=max(0,nx[i]*v[0]+ny[i]*v[1]+nz[i]*v[2])*1.05;for(let k=0;k<3;k++)t.data[i*4+k]=min(255,d[i*4+k]*pow(s,.5));t.data[i*4+3]=m[i]*255;}at.x.putImageData(t,(j%5)*MW,floor(j/5)*MH);}this.put('l_me',at.c);}
};
