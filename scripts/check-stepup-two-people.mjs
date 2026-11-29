// Two people on one computer: real api.ts of portal and admin, types stripped by node, fetch and storage stubbed. No build, no network.
import fs from 'fs';import path from 'path';import {pathToFileURL} from 'url';
const W=process.argv[2],T=process.argv[3];let bad=0;const ok=(n,c)=>{if(!c)bad++;console.log(c?'ok  ':'FAIL',n)};
const st=new Map();globalThis.sessionStorage={getItem:k=>st.get(k)??null,setItem:(k,v)=>st.set(k,v),removeItem:k=>st.delete(k)};globalThis.localStorage=sessionStorage;
const ev=new EventTarget();globalThis.dispatchEvent=e=>ev.dispatchEvent(e);globalThis.addEventListener=(...a)=>ev.addEventListener(...a);
const J=(s,b)=>new Response(JSON.stringify(b),{status:s,headers:{'content-type':'application/json'}});const need={detail:{code:'step_up_required',scope:'payment',methods:['password']}};
for(const app of ['web','admin']){
 const f=path.join(T,app+'.ts');fs.writeFileSync(f,fs.readFileSync(`${W}/${app}/src/api.ts`,'utf8').replaceAll('import.meta.env','({})').replace(/import \{[^}]*\} from 'react';/,'const useState:any=0,useEffect:any=0,useCallback:any=0;').replace(/constructor\(message: string, public /g,'constructor(message: string, '));
 const m=await import(pathToFileURL(f));const key=app==='web'?'vibeloop.adworks.token':(fs.readFileSync(`${W}/admin/src/api.ts`,'utf8').match(/const KEY *= *'([^']+)'/)||[])[1];
 const run=async(answer)=>{st.clear();st.set(key,'A');let sent=[];globalThis.fetch=async(u,o)=>{sent.push([o.headers.Authorization,o.headers['X-Step-Up']]);return o.headers['X-Step-Up']?J(200,{done:1}):J(401,need)};
  m.setStepUpHandler(async()=>answer());let r;try{r=await m.api('/x',{method:'POST',body:{}})}catch(e){r=e}return{r,sent}};
 let x=await run(()=>'S');ok(app+' same person: sent once more',x.r.done===1&&x.sent.length===2&&x.sent[1][0]==='Bearer A');
 x=await run(()=>{st.set(key,'B');return'SB'});ok(app+' second person confirms: nothing is sent',x.r instanceof Error&&x.sent.length===1&&st.get(key)==='B');
 x=await run(()=>{st.delete(key);return'S'});ok(app+' signed out while asked: nothing is sent',x.r instanceof Error&&x.sent.length===1);
 x=await run(()=>null);ok(app+' cancelled: refused, still signed in',x.r instanceof Error&&x.sent.length===1&&st.get(key)==='A');
 st.set(key,'A');globalThis.fetch=async()=>J(401,{detail:{code:'step_up_wrong',message:'no'}});try{await m.api('/me/step-up',{method:'POST',body:{}})}catch(e){ok(app+' wrong password: own words, signed in',e.message==='no'&&st.get(key)==='A')}
 globalThis.fetch=async()=>{st.set(key,'B');return J(401,{detail:'Session expired'})};st.set(key,'A');try{await m.api('/me')}catch{}ok(app+' late 401 of A leaves B signed in',st.get(key)==='B');
 globalThis.fetch=async()=>J(401,{detail:'Session expired'});st.set(key,'A');try{await m.api('/me/step-up',{method:'POST',body:{}})}catch{}ok(app+' expired in the sheet: signed out',!st.get(key));
 if(app==='web'){st.set(key,'A');let n=0;globalThis.fetch=async()=>{n++;return J(401,need)};m.setStepUpHandler(async()=>{st.set(key,'B');return'S'});let e;try{await m.download('/d','f')}catch(x){e=x}ok('web download: second person gets nothing',e&&n===1)}
}
process.exit(bad?1:0);
