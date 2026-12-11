// Simulación «dentro del mercado»: cada operación se compara con una curva de referencia robusta del mercado (no con operaciones vecinas del mismo título).
// Curva: Nelson-Siegel (nivel, pendiente, curvatura) ajustada con pesos robustos (Tukey) sobre los «votos» de las últimas W sesiones.
// Voto = un rendimiento distinto de un título en un día (los tickets repetidos al mismo rendimiento cuentan una vez). Solo imprime agregados.
const fs=require("fs"),src=fs.readFileSync(process.argv[2],"utf8"),R=process.argv[3];
const blk=n=>src.match(new RegExp("/\\*"+n+"-INICIO[\\s\\S]*?/\\*"+n+"-FIN\\*/"))[0];
const X=new Function(blk("CRV")+";"+blk("CMT")+";return {CMTC,cmtGenera,crvNorm,crvDias,cmtObjetivo}")();
const D=JSON.parse(fs.readFileSync(R+"/data.json","utf8")).D,INS={};for(const x of D.ins)if(x.mercado=="renta_fija")INS[x.titulo]=x;
const POR={};for(const f of fs.readdirSync(R+"/ops").filter(f=>/^\d{4}-\d\d\.json$/.test(f)).sort()){const o=JSON.parse(fs.readFileSync(R+"/ops/"+f,"utf8")),c=Object.fromEntries(o.cols.map((k,i)=>[k,i]));
 for(const r of o.rows){const t=String(r[c.titulo]).trim(),x=INS[t];if(!x||!["SEH","BCRD"].includes(x.emisor))continue;(POR[r[c.fecha]]||(POR[r[c.fecha]]=[])).push({id:String(r[c.id]),isin:x.isin,titulo:t,emisor:x.emisor,moneda:x.moneda,cupon:x.cupon,venc:x.venc,frec:x.frec,y:r[c.rendimiento],monto:r[c.monto_dop],fuera:!!r[c.fuera],rueda:r[c.rueda]})}}
const F=D.fechas,IX=Object.fromEntries(F.map((f,i)=>[f,i])),PL=[1,2,3,5,7,10],med=a=>{const s=a.slice().sort((p,q)=>p-q),k=s.length;return k?k%2?s[(k-1)/2]:(s[k/2-1]+s[k/2])/2:null};
const pre=t=>(t.match(/^[A-Z]+/)||[""])[0];
const GR={SOB_DOP:o=>o.moneda=="DOP",GLOB_USD:o=>o.moneda=="USD"&&/^BS(RD|DR)$/.test(pre(o.titulo))};
// votos por día y grupo
function votos(g){const V={};for(const f of F){const m={};for(const o of POR[f]||[]){if(!GR[g](o)||typeof o.y!="number"||!isFinite(o.y)||o.venc<=f)continue;const yn=X.crvNorm(o.y,o.frec).yn,k=o.titulo+"|"+yn.toFixed(2)+"|"+o.rueda;(m[k]||(m[k]={t:o.titulo,venc:o.venc,y:yn,n:0,monto:0,fuera:0,rueda:o.rueda})).n++;m[k].monto+=o.monto||0;if(o.fuera)m[k].fuera++}V[f]=Object.values(m)}return V}
const TAU=[.5,.8,1.2,1.8,2.7,4,6,9];
function base(x,tau){const u=x/tau,e=Math.exp(-u),a=u<1e-6?1:(1-e)/u;return [1,a,a-e]}
function wls(P,w,tau){const A=[[0,0,0],[0,0,0],[0,0,0]],b=[0,0,0];for(let k=0;k<P.length;k++){const r=base(P[k].x,tau),ww=w[k];if(!ww)continue;for(let i=0;i<3;i++){b[i]+=ww*r[i]*P[k].y;for(let j=0;j<3;j++)A[i][j]+=ww*r[i]*r[j]}}
 for(let i=0;i<3;i++)A[i][i]+=1e-6;// regularización mínima
 // Gauss
 const M=A.map((r,i)=>[...r,b[i]]);for(let i=0;i<3;i++){let p=i;for(let r=i+1;r<3;r++)if(Math.abs(M[r][i])>Math.abs(M[p][i]))p=r;[M[i],M[p]]=[M[p],M[i]];if(Math.abs(M[i][i])<1e-12)return null;for(let r=0;r<3;r++)if(r!=i){const q=M[r][i]/M[i][i];for(let c=i;c<4;c++)M[r][c]-=q*M[i][c]}}
 return [M[0][3]/M[0][0],M[1][3]/M[1][1],M[2][3]/M[2][2]]}
const evalNS=(be,tau,x)=>{const r=base(x,tau);return be[0]*r[0]+be[1]*r[1]+be[2]*r[2]};
// ajuste robusto: parte de una curva inicial (la de ayer o la mediana), pesos Tukey con escala fija S pb
function robusto(P,ini,S){if(P.length<6)return null;let best=null;for(const tau of TAU){let pred=ini||(()=>med(P.map(p=>p.y))),be=null;for(let it=0;it<25;it++){const w=P.map(p=>{const u=(p.y-pred(p.x))*100/(3*S);return Math.abs(u)>=1?0:p.w*Math.pow(1-u*u,2)});if(w.filter(v=>v>0).length<5){be=null;break}const b2=wls(P,w,tau);if(!b2){be=null;break}be=b2;const t=tau;pred=x=>evalNS(b2,t,x)}
  if(!be)continue;const res=P.map(p=>(p.y-evalNS(be,tau,p.x))*100),obj=P.reduce((s,p,k)=>{const u=res[k]/(3*S);return s+p.w*(Math.abs(u)>=1?1:1-Math.pow(1-u*u,3))},0);if(!best||obj<best.obj)best={be,tau,obj}}
 if(!best)return null;const {be,tau}=best;return {pred:x=>evalNS(be,tau,x),tau}}
function corre(g,W,B,V,REF){const S={},st={ops:0,ok:0,fueraAntes:0,coincide:0,dias:0,nin:[],disp:[],r:{}},dent={},buc={};const S2={};for(const t of PL){S[t]={};buc[t]={};S2[t]={}}let ayer=null;const ej=[];
 F.forEach((f,i)=>{const P=[];for(let j=Math.max(0,i-W+1);j<=i;j++)for(const v of V[F[j]]){if(v.venc<=f)continue;P.push({x:X.crvDias(f,v.venc)/365,y:v.y,w:Math.pow(.5,(i-j)/(W/2)),v,hoy:j==i})}
  const PR=REF?P.filter(p=>p.v.rueda==REF):P;let c=robusto(PR,ayer,B/2)||robusto(PR,null,B/2);if(!c){ayer=null;return}ayer=c.pred;
  if(REF){const I2=P.filter(p=>Math.abs(p.y-c.pred(p.x))*100<=B);const c2=robusto(I2,c.pred,B/2);if(c2)c=c2}
  const IN=P.filter(p=>Math.abs(p.y-c.pred(p.x))*100<=B);if(IN.length<6)return;const xs=IN.map(p=>p.x),a=Math.min(...xs),b=Math.max(...xs);st.dias++;st.nin.push(IN.length);
  for(const p of P)if(p.hoy){const ok=Math.abs(p.y-c.pred(p.x))*100<=B;st.ops+=p.v.n;if(ok)st.ok+=p.v.n;const q=st.r[p.v.rueda]||(st.r[p.v.rueda]={n:0,ok:0,m:0,mok:0});q.n+=p.v.n;q.m+=p.v.monto;if(ok){q.ok+=p.v.n;q.mok+=p.v.monto}st.fueraAntes+=p.v.fuera;st.coincide+=ok?p.v.n-p.v.fuera:p.v.fuera;if(!ok&&p.v.monto>3e8&&ej.length<400)ej.push([f,p.v.t,p.v.y.toFixed(2),c.pred(p.x).toFixed(2),(p.v.monto/1e6).toFixed(0),p.v.n])}
  for(const t of PL){const xt=X.crvDias(f,X.cmtObjetivo(f,t))/365;if(xt>=a-.25&&xt<=b+.25)S[t][f]=c.pred(xt);if(S[t][f]!=null&&new Set(IN.filter(p=>Math.abs(p.x-xt)<=(t<=3?1:2)).map(p=>p.v.t)).size>=2)S2[t][f]=S[t][f];const tol=t<=3?.5:t<=7?1:1.5,q=P.filter(p=>p.hoy&&Math.abs(p.x-t)<=tol&&Math.abs(p.y-c.pred(p.x))*100<=B).map(p=>p.y);if(q.length)buc[t][f]=med(q)}});
 return {S,S2,st,buc,ej}}
const ult=F.slice(-252),pc=(s,fs_)=>(100*fs_.filter(f=>s[f]!=null).length/fs_.length).toFixed(0).padStart(3)+"%";
function ruido(s){const fs_=F.filter(f=>s[f]!=null),d=[];for(let k=1;k<fs_.length;k++)if(IX[fs_[k]]-IX[fs_[k-1]]==1)d.push(Math.abs(s[fs_[k]]-s[fs_[k-1]])*100);d.sort((a,b)=>a-b);return d.length?d[Math.floor(d.length*.5)].toFixed(0)+"/"+d[Math.floor(d.length*.9)].toFixed(0):"—"}
console.log("Datos: "+F.length+" sesiones, "+F[0]+" a "+F[F.length-1]);
const OUT={};
for(const g of ["SOB_DOP","GLOB_USD"]){const V=votos(g);console.log("\n##### "+g+(g=="SOB_DOP"?" · Hacienda + Banco Central en DOP (MH, NO, BSDR, COV, INF, LE, CI)":" · globales de Hacienda en USD (BSRD, BSDR)"));
 const tv=Object.values(V).flat();console.log("votos (rendimientos distintos por título y día): "+tv.length+" de "+tv.reduce((s,v)=>s+v.n,0)+" operaciones");
 for(const [W,B,REF] of [[10,100,"MSRF"],[10,75,"MSRF"],[20,100,"MSRF"],[5,100,"MSRF"],[10,150,"MSRF"],[10,100,null]]){const r=corre(g,W,B,V,REF),st=r.st;console.log("   [referencia del mercado: "+(REF?"solo rueda "+REF:"todas las ruedas")+"] por rueda: "+Object.entries(st.r).map(([k,q])=>k+" "+q.ok+"/"+q.n+" ops dentro ("+(100*q.ok/q.n).toFixed(0)+"%), monto dentro "+(100*q.mok/q.m).toFixed(0)+"%").join(" · "));
  console.log(`-- ventana ${W} sesiones · banda ±${B} pb: operaciones ${st.ops} · dentro del mercado ${st.ok} (${(100*st.ok/st.ops).toFixed(1)}%) · el filtro actual admite ${(100*(st.ops-st.fueraAntes)/st.ops).toFixed(1)}% · ambos coinciden en ${(100*st.coincide/st.ops).toFixed(0)}% · días con curva ${st.dias}/${F.length} · votos dentro por curva (mediana) ${med(st.nin)}`);
  console.log("   cobertura 12M: "+PL.map(t=>t+"A "+pc(r.S[t],ult)).join("  ")+"   | todo: "+PL.map(t=>pc(r.S[t],F)).join(" ")+"   | cambio diario |Δ| mediana/p90 pb: "+PL.map(t=>ruido(r.S[t])).join(" "));
  console.log("   con apoyo cercano (2+ títulos dentro del mercado a ≤1 año del plazo hasta 3A, ≤2 años desde 5A): cobertura 12M "+PL.map(t=>t+"A "+pc(r.S2[t],ult)).join("  ")+" | cambio diario mediana/p90: "+PL.map(t=>ruido(r.S2[t])).join(" "));
  if(W==10&&B==100&&REF=="MSRF"){OUT[g]=r;console.log("   serie mensual CON APOYO CERCANO: "+[...new Set(F.map(f=>f.slice(0,7)))].map(m=>{const fs_=F.filter(f=>f.startsWith(m));return m+"="+PL.map(t=>{let v=null;for(let k=fs_.length-1;k>=0&&v==null;k--)v=r.S2[t][fs_[k]];return v!=null?v.toFixed(2):"-"}).join(",")}).join(" ; "));
   console.log("   frente a las operaciones admitidas del día cerca del plazo (cubeta), |dif| mediana pb: "+PL.map(t=>{const d=F.filter(f=>r.buc[t][f]!=null&&r.S[t][f]!=null).map(f=>Math.abs(r.buc[t][f]-r.S[t][f])*100);return t+"A "+(d.length?med(d).toFixed(0)+" (n="+d.length+")":"—")}).join("  "));
   console.log("   serie mensual (último día del mes con valor) "+PL.map(t=>t+"A").join(",")+": "+[...new Set(F.map(f=>f.slice(0,7)))].map(m=>{const fs_=F.filter(f=>f.startsWith(m));return m+"="+PL.map(t=>{let v=null;for(let k=fs_.length-1;k>=0&&v==null;k--)v=r.S[t][fs_[k]];return v!=null?v.toFixed(2):"-"}).join(",")}).join(" ; "));
   console.log("   últimas 5 sesiones: "+F.slice(-5).map(f=>f+": "+PL.map(t=>r.S[t][f]!=null?r.S[t][f].toFixed(2):"—").join(" / ")).join("  ·  "));
   const big=r.ej.sort((a,b)=>b[4]-a[4]);console.log("   operaciones grandes (>DOP 300 MM) que quedan FUERA: "+r.ej.length+" votos · ejemplos [fecha, título, rendimiento, curva, monto MM, tickets]: "+big.slice(0,8).map(e=>e.join(" ")).join(" | "));
   // cuántas de las que quedan fuera están a tasas «redondas» (nominal semestral múltiplo de 0.25)
  }}}
// comparación con el método actual
const S0=X.cmtGenera(F,f=>POR[f]||[],X.CMTC,null,"x"),r=OUT.SOB_DOP;
console.log("\nfrente al método actual (días en que ambos publican, Soberano DOP), |dif| mediana pb: "+PL.map(t=>{const s0=S0.series["SOB_DOP|"+t+"|lin"].o,d=F.filter(f=>s0[f]!=null&&r.S[t][f]!=null).map(f=>Math.abs(s0[f]-r.S[t][f])*100);return t+"A "+(d.length?med(d).toFixed(0)+" (n="+d.length+")":"—")}).join("  "));
// cuántos valores publicados HOY por el método actual se apoyan en anclas que la nueva regla consideraría fuera de mercado
let tot=0,mal=0;for(const t of PL){const s0=S0.series["SOB_DOP|"+t+"|lin"].o;for(const f in s0){if(r.S[t][f]==null)continue;tot++;if(Math.abs(s0[f]-r.S[t][f])*100>100)mal++}}console.log("valores del método actual a más de 100 pb de la curva robusta: "+mal+" de "+tot);
fs.writeFileSync("/tmp/cmt_series.json",JSON.stringify({F,S:OUT.SOB_DOP.S,U:OUT.GLOB_USD.S}));
