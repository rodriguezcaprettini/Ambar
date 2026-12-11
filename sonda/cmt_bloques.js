/*CRV-INICIO — Curva de rendimientos: normalización, elegibilidad, ajuste y evaluación (funciones puras con configuración explícita; no leen la pantalla).
   Las pruebas de tests/curva.test.js cargan este bloque. crvAjusta() queda expuesta para reutilizarla (p. ej. vencimiento constante).
   Los ajustes describen rendimientos al vencimiento observados: NO son curvas par, cero ni de descuento. */
const CRVC={fitMin:1,maxEdad:5,splMin:5,nssMin:7,tauMin:.05,tauMax:30,betaMax:100,cobMin:3,hueco:5,rmseMax:50,estabMax:75,condMax:1e8,nssIter:300,nssTol:1e-4};
const crvFechaOk=s=>typeof s=="string"&&/^\d{4}-\d\d-\d\d$/.test(s)&&(d=>!isNaN(d)&&d.toISOString().slice(0,10)==s)(new Date(s+"T00:00:00Z"));
const crvDias=(a,b)=>Math.round((Date.UTC(+b.slice(0,4),+b.slice(5,7)-1,+b.slice(8,10))-Date.UTC(+a.slice(0,4),+a.slice(5,7)-1,+a.slice(8,10)))/864e5);
// 1) NORMALIZACIÓN. El rendimiento de la BVRD se trata como nominal capitalizable a la frecuencia del cupón (así reproduce los precios);
//    se lleva a tasa efectiva anual para comparar. Frecuencia desconocida: se supone semestral y se marca (no entra a ajustes).
function crvNorm(y,frec){const fr={2:2,3:12,4:4,7:0}[frec],sup=fr==null,m=sup?2:fr;return {yn:m==0?y:(Math.pow(1+y/100/m,m)-1)*100,m,sup}}
// 2) ELEGIBILIDAD DE DATOS. ins: [{isin,titulo,emisor,moneda,venc,frec,hist:[{f,y,m}]}]. cfg: {fecha, modo:"dia"|"ult", fechas:[sesiones], cat:{isin:venc}}
function crvObs(ins,cfg){const pts=[],excl=[],sinObs=[],F=cfg.fechas||[],cat=cfg.cat||{};
 for(const x of ins){let o=null;for(const h of x.hist||[]){if(h.f>cfg.fecha)break;if(cfg.modo=="dia"?h.f==cfg.fecha:true)o=h}
  if(!o){sinObs.push(x.isin);continue}if(typeof o.y!="number"||!isFinite(o.y)){excl.push({isin:x.isin,titulo:x.titulo,motivo:"sin rendimiento válido en la observación"});continue}
  const a=crvFechaOk(x.venc),c=cat[x.isin],b=crvFechaOk(c);if(a&&b&&x.venc!=c){excl.push({isin:x.isin,titulo:x.titulo,motivo:"vencimientos en conflicto: BVRD "+x.venc+" y catálogo "+c});continue}
  const v=a?x.venc:b?c:null;if(!v){excl.push({isin:x.isin,titulo:x.titulo,motivo:"sin fecha de vencimiento válida"});continue}if(v<=cfg.fecha){excl.push({isin:x.isin,titulo:x.titulo,motivo:"vencido en la fecha de referencia"});continue}
  const n=crvNorm(o.y,x.frec);pts.push({isin:x.isin,titulo:x.titulo,emisor:x.emisor,moneda:x.moneda,venc:v,respaldo:!a&&b,x:crvDias(cfg.fecha,v)/365,yo:o.y,y:n.yn,m:n.m,sup:n.sup,f:o.f,edad:F.filter(d=>d>o.f&&d<=cfg.fecha).length,monto:o.m==null?null:o.m})}
 return {pts,excl,sinObs}}
// 3) ELEGIBILIDAD PARA EL AJUSTE (independiente de la vista): devuelve el motivo de exclusión o null
function crvNoFit(p,cfg){return p.sup?"frecuencia de cupón desconocida: convención no comparable":p.x<cfg.fitMin?"plazo menor de "+cfg.fitMin+" año":p.edad>cfg.maxEdad?"observación de más de "+cfg.maxEdad+" sesiones":null}
// anclas: una por fecha de vencimiento idéntica, con la mediana de los rendimientos (un voto por título; no se fusionan fechas cercanas)
function crvAnclas(pts){const M={},V={};for(const p of pts){if((V[p.venc]||(V[p.venc]={}))[p.isin])continue;V[p.venc][p.isin]=1;(M[p.venc]||(M[p.venc]={x:p.x,ys:[]})).ys.push(p.y)}
 return Object.keys(M).sort().map(v=>{const s=M[v].ys.slice().sort((a,b)=>a-b),k=s.length;return {venc:v,x:M[v].x,y:k%2?s[(k-1)/2]:(s[k/2-1]+s[k/2])/2,n:k}})}
// --- álgebra ---
function crvSolve(A,B){const n=A.length,M=A.map((r,i)=>r.concat(Array.isArray(B[0])?B[i]:[B[i]])),w=M[0].length;for(let c=0;c<n;c++){let p=c;for(let r=c+1;r<n;r++)if(Math.abs(M[r][c])>Math.abs(M[p][c]))p=r;if(!(Math.abs(M[p][c])>1e-14))return null;[M[c],M[p]]=[M[p],M[c]];
  for(let r=0;r<n;r++)if(r!=c){const k=M[r][c]/M[c][c];if(k)for(let j=c;j<w;j++)M[r][j]-=k*M[c][j]}}return M.map((r,i)=>Array.isArray(B[0])?r.slice(n).map(v=>v/r[i]):r[n]/r[i])}
function crvEig(S){const n=S.length,A=S.map(r=>r.slice());for(let it=0;it<100;it++){let off=0;for(let i=0;i<n;i++)for(let j=i+1;j<n;j++)off+=A[i][j]*A[i][j];if(off<1e-22)break;
  for(let p=0;p<n;p++)for(let q=p+1;q<n;q++){if(Math.abs(A[p][q])<1e-300)continue;const th=(A[q][q]-A[p][p])/(2*A[p][q]),t=Math.sign(th||1)/(Math.abs(th)+Math.sqrt(th*th+1)),c=1/Math.sqrt(t*t+1),s=t*c;
   for(let k=0;k<n;k++){const a=A[k][p],b=A[k][q];A[k][p]=c*a-s*b;A[k][q]=s*a+c*b}for(let k=0;k<n;k++){const a=A[p][k],b=A[q][k];A[p][k]=c*a-s*b;A[q][k]=s*a+c*b}}}return A.map((r,i)=>r[i])}
// 4a) SPLINE cúbico natural suavizante (Reinsch); el suavizado λ se elige por validación cruzada generalizada (GCV) en una rejilla fija
function crvSpline(A,cfg){const n=A.length,x=A.map(a=>a.x),y=A.map(a=>a.y),h=[];for(let i=0;i<n-1;i++)h.push(x[i+1]-x[i]);const m=n-2,Q=x.map(()=>Array(m).fill(0)),R=Array.from({length:m},()=>Array(m).fill(0));
 for(let j=0;j<m;j++){Q[j][j]=1/h[j];Q[j+1][j]=-(1/h[j]+1/h[j+1]);Q[j+2][j]=1/h[j+1];R[j][j]=(h[j]+h[j+1])/3;if(j+1<m)R[j][j+1]=R[j+1][j]=h[j+1]/6}
 const QtQ=R.map((_,a)=>R.map((_,b)=>{let s=0;for(let i=0;i<n;i++)s+=Q[i][a]*Q[i][b];return s})),Qt=R.map((_,a)=>x.map((_,i)=>Q[i][a])),Qty=Qt.map(r=>r.reduce((s,v,i)=>s+v*y[i],0)),esc=Math.pow(x[n-1]-x[0],3)/n;
 const con=lam=>{const M=R.map((r,a)=>r.map((v,b)=>v+lam*QtQ[a][b])),Z=crvSolve(M,Qt.map(r=>r.slice()));if(!Z)return null;const g=Z.map(r=>r.reduce((s,v,i)=>s+v*y[i],0)),fit=y.map((v,i)=>v-lam*Q[i].reduce((s,q,j)=>s+q*g[j],0));
  let tr=0;for(let i=0;i<n;i++)for(let j=0;j<m;j++)tr+=Q[i][j]*Z[j][i];const gl=n-(n-lam*tr),rss=fit.reduce((s,v,i)=>s+(v-y[i])**2,0);return {lam,g,fit,gl,rss,gcv:gl>1e-6?n*rss/(gl*gl):Infinity}};
 let best=null;if(cfg&&cfg.lambda!=null)best=con(cfg.lambda);else for(let k=6;k>=-8;k-=.25){const c=con(Math.pow(10,k)*esc);if(c&&isFinite(c.gcv)&&(!best||c.gcv<best.gcv*(1-1e-9)))best=c}
 if(!best)return null;const G=[0,...best.g,0],F=best.fit;return {params:{lambda:best.lam,gl:n-best.gl},pred:t=>{let i=0;while(i<n-2&&t>x[i+1])i++;const a=t-x[i],b=x[i+1]-t,hh=h[i];return (a*F[i+1]+b*F[i])/hh-a*b/6*((1+a/hh)*G[i+1]+(1+b/hh)*G[i])}}}
// 4b) NELSON–SIEGEL–SVENSSON: 6 parámetros. Decaimientos τ1<τ2 acotados en [tauMin,tauMax]; para cada par las betas salen por mínimos cuadrados
//     (|β| ≤ betaMax). Rejilla fija de τ + búsqueda por patrón determinista: mismas entradas, mismo resultado.
const crvNssFila=(t,a,b)=>{const u=t/a,v=t/b,L=u<1e-9?1:(1-Math.exp(-u))/u,K=v<1e-9?1:(1-Math.exp(-v))/v;return [1,L,L-Math.exp(-u),K-Math.exp(-v)]};
function crvNss(A,cfg){const n=A.length,y=A.map(a=>a.y),X=(a,b)=>A.map(p=>crvNssFila(p.x,a,b)),lsq=(a,b)=>{if(!(a>=cfg.tauMin&&b<=cfg.tauMax&&b>=a*1.25))return null;const M=X(a,b),XtX=[0,1,2,3].map(i=>[0,1,2,3].map(j=>M.reduce((s,r)=>s+r[i]*r[j],0))),Xty=[0,1,2,3].map(i=>M.reduce((s,r,k)=>s+r[i]*y[k],0)),be=crvSolve(XtX,Xty);
   if(!be||be.some(v=>!isFinite(v)||Math.abs(v)>cfg.betaMax))return null;const sse=M.reduce((s,r,k)=>s+(r.reduce((q,v,i)=>q+v*be[i],0)-y[k])**2,0);return {a,b,be,sse,M}};
 let best=null;const T=[];for(let k=0;k<14;k++)T.push(cfg.tauMin*Math.pow(cfg.tauMax/cfg.tauMin,k/13));for(const a of T)for(const b of T){const r=lsq(a,b);if(r&&(!best||r.sse<best.sse))best=r}if(!best)return null;
 let s=.5,it=0,conv=false;for(;it<cfg.nssIter;it++){let mej=null;for(const [da,db] of [[s,0],[-s,0],[0,s],[0,-s]]){const r=lsq(best.a*Math.exp(da),best.b*Math.exp(db));if(r&&r.sse<best.sse*(1-1e-7)&&(!mej||r.sse<mej.sse))mej=r}if(best.sse<1e-14*n){conv=true;break}if(mej)best=mej;else{s/=2;if(s<cfg.nssTol){conv=true;break}}}
 const nor=[0,1,2,3].map(i=>Math.sqrt(best.M.reduce((q,r)=>q+r[i]*r[i],0))||1),C=[0,1,2,3].map(i=>[0,1,2,3].map(j=>best.M.reduce((q,r)=>q+r[i]*r[j],0)/nor[i]/nor[j])),ev=crvEig(C),mn=Math.min(...ev),cond=mn>0?Math.sqrt(Math.max(...ev)/mn):Infinity,{a,b,be}=best;
 return {params:{b0:be[0],b1:be[1],b2:be[2],b3:be[3],tau1:a,tau2:b},conv,iter:it,cond,pred:t=>crvNssFila(t,a,b).reduce((q,v,i)=>q+v*be[i],0)}}
// 5) AJUSTE + CALIDAD. Devuelve siempre un objeto; si ok=false trae las razones y eval() da null. eval(t) solo existe dentro del rango de anclas.
function crvAjusta(A,modelo,cfg,_loo){cfg={...CRVC,...(cfg||{})};const n=A.length,min=(modelo=="nss"?cfg.nssMin:cfg.splMin)-(_loo?1:0),R={ok:false,modelo,n,titulos:A.reduce((s,a)=>s+(a.n||1),0),rango:n?[A[0].x,A[n-1].x]:null,razones:[],avisos:[],rmse:null,max:null,eval:()=>null};
 if(!n){R.razones.push("no hay observaciones elegibles para el ajuste");return R}if(n<min){R.razones.push("anclas insuficientes: "+n+" de "+min+" necesarias");return R}
 const m=modelo=="nss"?crvNss(A,cfg):crvSpline(A,cfg);if(!m){R.razones.push(modelo=="nss"?"ninguna combinación de parámetros dentro de los límites resolvió el ajuste":"el spline no se pudo resolver");return R}
 const res=A.map(a=>(a.y-m.pred(a.x))*100);R.rmse=Math.sqrt(res.reduce((s,v)=>s+v*v,0)/n);R.max=Math.max(...res.map(Math.abs));R.params=m.params;if(modelo=="nss"){R.conv=m.conv;R.cond=m.cond}
 if(_loo){R.pred=m.pred;return R}
 if(R.rango[1]-R.rango[0]<cfg.cobMin)R.razones.push("cobertura insuficiente: las anclas abarcan "+(R.rango[1]-R.rango[0]).toFixed(1)+" años, menos de "+cfg.cobMin);
 if(R.rmse>cfg.rmseMax)R.razones.push("error de ajuste alto: RMSE "+R.rmse.toFixed(1)+" pb, límite "+cfg.rmseMax);
 if(modelo=="nss"&&!m.conv)R.razones.push("la búsqueda de parámetros no convergió");if(modelo=="nss"&&!(m.cond<=cfg.condMax))R.razones.push("ajuste mal condicionado: número de condición "+(isFinite(m.cond)?m.cond.toExponential(1):"infinito")+", límite "+cfg.condMax.toExponential(0));
 for(let i=1;i<n;i++)if(A[i].x-A[i-1].x>cfg.hueco)R.avisos.push("hueco de "+(A[i].x-A[i-1].x).toFixed(1)+" años sin anclas entre "+A[i-1].x.toFixed(1)+" y "+A[i].x.toFixed(1));
 // estabilidad: se reajusta quitando un ancla a la vez y se compara dentro del rango común
 let est=0,falla=0;for(let i=0;i<n&&!R.razones.length;i++){const B=A.filter((_,k)=>k!=i),r=crvAjusta(B,modelo,modelo=="spline"?{...cfg,lambda:m.params.lambda}:cfg,true);if(!r.pred){falla++;continue}const a=B[0].x,b=B[B.length-1].x;for(let k=0;k<=24;k++){const t=a+(b-a)*k/24;est=Math.max(est,Math.abs(r.pred(t)-m.pred(t))*100)}}
 if(!R.razones.length){R.estab=est;if(falla)R.razones.push("predicción inestable: el ajuste falla al quitar "+falla+" ancla(s)");else if(est>cfg.estabMax)R.razones.push("predicción inestable: al quitar un ancla la curva se mueve "+est.toFixed(0)+" pb, límite "+cfg.estabMax)}
 if(!R.razones.length){R.ok=true;const [a,b]=R.rango;R.eval=t=>t<a-1e-12||t>b+1e-12?null:m.pred(Math.min(b,Math.max(a,t)))}return R}
/*CRV-FIN*/
/*CMT-INICIO · Series de plazo constante: funciones puras (sin DOM ni estado de pantalla). Usan del bloque CRV solo crvNorm, crvDias, crvFechaOk y crvAjusta, siempre con configuración explícita. */
const CMTC={ver:"1",
 grupos:[{id:"SEH_DOP",n:"Hacienda · DOP",emi:["SEH"],mon:"DOP"},{id:"BCRD_DOP",n:"Banco Central · DOP",emi:["BCRD"],mon:"DOP"},{id:"SOB_DOP",n:"Soberano DOP · Hacienda + Banco Central",emi:["SEH","BCRD"],mon:"DOP"},{id:"SEH_USD",n:"Hacienda · USD",emi:["SEH"],mon:"USD"}],
 incl:["MH","NO","MHUS"],excl:{BSRD:"estructura_no_verificada",BSDR:"estructura_no_verificada",LE:"cupon_cero",INF:"tipo_de_tasa_distinto",COV:"tipo_de_tasa_distinto",CI:"tipo_de_tasa_distinto"},
 plazos:[1,2,3,5,7,10],metodos:["lin","spline","nss"],minMonto:0,dispMax:50,cluster:30,ancho:[[3,1],[7,2],[1e9,4]],minVenc:3,extMax:.5,extFrac:.25,
 crv:{splMin:5,nssMin:7,tauMin:.05,tauMax:30,betaMax:100,cobMin:3,hueco:5,rmseMax:50,estabMax:75,condMax:1e8,nssIter:300,nssTol:1e-4},
 precio:{DOP:{cupon:10,frec:2},USD:{cupon:6,frec:2}}};
const CMTM={a:"sin operaciones elegibles ese día",b:"menos de tres vencimientos elegibles",c:"sin ancla inferior",d:"sin ancla superior",e:"anclas demasiado separadas",f:"vencimiento en conflicto en la fecha objetivo",g:"el modelo no pasa los controles",h:"plazo fuera del rango del modelo"};
function cmtHash(s){let h=2166136261;for(let i=0;i<s.length;i++){h^=s.charCodeAt(i);h=Math.imul(h,16777619)}return (h>>>0).toString(16).padStart(8,"0")}
// identidad de la versión de la serie de rendimientos: todo menos la especificación del precio (cambiar el cupón no cambia ni duplica la historia de rendimientos)
function cmtCfgId(cfg){const {precio,...r}=cfg;return "c"+cmtHash(JSON.stringify(r))}
const cmtPrefijo=t=>(String(t||"").match(/^[A-Z]+/)||[""])[0];
// elegibilidad del instrumento: devuelve el código del motivo o null. Lo no clasificado no se mezcla con lo clasificado.
function cmtNoElegible(x,cfg){const p=cmtPrefijo(x.titulo);if(cfg.excl[p])return cfg.excl[p];if(!cfg.incl.includes(p))return "clasificacion_desconocida";if(!crvFechaOk(x.venc))return "sin_vencimiento";if(typeof x.cupon!="number"||!isFinite(x.cupon))return "sin_cupon";if(crvNorm(0,x.frec).sup)return "frecuencia_desconocida";return null}
// título subyacente: dos listados con el mismo emisor, moneda, cupón y vencimiento cuentan como uno
const cmtSec=x=>[x.emisor,x.moneda,x.cupon,x.venc].join("|");
const cmtMed=a=>{const s=a.slice().sort((p,q)=>p-q),k=s.length;return k%2?s[(k-1)/2]:(s[k/2-1]+s[k/2])/2};
// 1) OBSERVACIÓN DIARIA: una por título subyacente = mediana de los rendimientos normalizados (efectivo anual) de sus operaciones válidas del día
function cmtDiario(ops,fecha,cfg){const R={dup:0,fuera:0,sin_rend:0,vencido:0,monto_min:0,monto_desc:0,no_eleg:{}},ids={},M={};
 for(const o of ops){if(o.id!=null){if(ids[o.id]){R.dup++;continue}ids[o.id]=1}
  const ne=cmtNoElegible(o,cfg);if(ne){R.no_eleg[ne]=(R.no_eleg[ne]||0)+1;continue}
  if(o.venc<=fecha){R.vencido++;continue}if(o.fuera){R.fuera++;continue}if(typeof o.y!="number"||!isFinite(o.y)){R.sin_rend++;continue}
  if(cfg.minMonto>0){if(o.monto==null||!isFinite(o.monto)){R.monto_desc++;continue}if(o.monto<cfg.minMonto){R.monto_min++;continue}}
  const k=cmtSec(o),s=M[k]||(M[k]={sec:k,emisor:o.emisor,moneda:o.moneda,venc:o.venc,isins:[],ys:[]});if(!s.isins.includes(o.isin))s.isins.push(o.isin);s.ys.push(crvNorm(o.y,o.frec).yn)}
 return {secs:Object.keys(M).sort().map(k=>({sec:k,emisor:M[k].emisor,moneda:M[k].moneda,venc:M[k].venc,isins:M[k].isins.sort(),y:cmtMed(M[k].ys),n:M[k].ys.length})),rem:R}}
// 2) ANCLAS: una por fecha de vencimiento idéntica (mediana, un voto por título). conf = rango entre títulos mayor que el umbral; cl = otra ancla a pocos días
function cmtAnclas(secs,fecha,cfg){const M={};for(const s of secs)(M[s.venc]||(M[s.venc]=[])).push(s);
 const A=Object.keys(M).sort().map(v=>{const L=M[v],ys=L.map(s=>s.y),rango=(Math.max(...ys)-Math.min(...ys))*100;return {venc:v,x:crvDias(fecha,v)/365,y:cmtMed(ys),n:L.length,ops:L.reduce((a,s)=>a+s.n,0),rango,conf:rango>cfg.dispMax,cl:false,isins:L.flatMap(s=>s.isins),ys}});
 for(let i=1;i<A.length;i++)if(crvDias(A[i-1].venc,A[i].venc)<=cfg.cluster)A[i-1].cl=A[i].cl=true;return A}
// 3) FECHA OBJETIVO: mismo día del mes, tantos meses después; si ese día no existe (29-feb, fin de mes) se usa el último día del mes. No se ajusta por días hábiles.
function cmtObjetivo(fecha,años){const y=+fecha.slice(0,4),m=+fecha.slice(5,7),d=+fecha.slice(8,10),t=y*12+(m-1)+Math.round(años*12),ty=Math.floor(t/12),tm=t%12+1,ult=new Date(Date.UTC(ty,tm,0)).getUTCDate(),p=n=>String(n).padStart(2,"0");return ty+"-"+p(tm)+"-"+p(Math.min(d,ult))}
const cmtAncho=(t,cfg)=>cfg.ancho.find(a=>t<=a[0])[1];
const cmtInterp=(xl,yl,xh,yh,xt)=>{const w=(xt-xl)/(xh-xl);return {w,y:yl+w*(yh-yl)}};
function cmtCerca(A,obj,xt){let lo=null,hi=null;for(const a of A){if(a.conf||a.venc==obj)continue;if(a.x<xt)lo=a;else if(a.x>xt&&!hi)hi=a}return {lo,hi}}
// reglas comunes de cobertura para un plazo: devuelve {m} (motivo) o {lo,hi,xt}
function cmtCobertura(A,fecha,t,cfg,exime){const obj=cmtObjetivo(fecha,t),xt=crvDias(fecha,obj)/365,el=A.filter(a=>!a.conf),ex=A.find(a=>a.venc==obj);
 if(ex&&ex.conf)return {obj,xt,m:"f"};if(ex)return {obj,xt,ex,el};if(!el.length)return {obj,xt,m:"a"};
 const {lo,hi}=cmtCerca(A,obj,xt);if(!lo&&!exime)return {obj,xt,m:el.length<cfg.minVenc?"b":"c",el};if(!hi&&!exime)return {obj,xt,m:el.length<cfg.minVenc?"b":"d",el};
 const an=lo&&hi?hi.x-lo.x:null,pasa=an!=null&&an<=cmtAncho(t,cfg)+1e-9;
 if(el.length<cfg.minVenc)return {obj,xt,m:"b",el,lo,hi,an,dos:el.length==2&&pasa};if(!pasa)return {obj,xt,m:lo?hi?"e":"d":"c",el,lo,hi,an};return {obj,xt,el,lo,hi,an}}
// LINEAL (método por defecto). Un ancla exacta elegible se publica aunque el día sea delgado; con dos anclas solo sale un diagnóstico.
function cmtLineal(A,fecha,t,cfg){const c=cmtCobertura(A,fecha,t,cfg);
 if(c.ex)return {y:c.ex.y,e:"x",obj:c.obj,inf:c.ex.venc,sup:c.ex.venc,w:0,delgado:c.el.length<cfg.minVenc};
 if(c.m){const r={y:null,m:c.m,obj:c.obj};if(c.dos){const q=cmtInterp(c.lo.x,c.lo.y,c.hi.x,c.hi.y,c.xt);r.diag={tipo:"delgado",y:q.y,inf:c.lo.venc,sup:c.hi.venc,w:q.w}}else if(c.lo&&c.hi){r.inf=c.lo.venc;r.sup=c.hi.venc;r.an=c.an}return r}
 const q=cmtInterp(c.lo.x,c.lo.y,c.hi.x,c.hi.y,c.xt);return {y:q.y,e:"i",obj:c.obj,inf:c.lo.venc,sup:c.hi.venc,w:q.w,an:c.an}}
// SPLINE / NSS (opcionales): ajuste del día con el motor compartido y configuración propia; sin exclusión del tramo corto
function cmtAjuste(A,modelo,cfg){return crvAjusta(A.filter(a=>!a.conf).map(a=>({venc:a.venc,x:a.x,y:a.y,n:a.n})),modelo,{fitMin:0,maxEdad:0,...cfg.crv})}
function cmtModelo(A,fecha,t,fit,cfg){const c=cmtCobertura(A,fecha,t,cfg,false);if(c.m=="f"||c.m=="a")return {y:null,m:c.m,obj:c.obj};
 if(!fit.ok)return {y:null,m:"g",obj:c.obj,raz:fit.razones.slice(0,2)};if(c.m&&!c.ex)return {y:null,m:c.m,obj:c.obj};
 const y=fit.eval(c.xt);if(y==null||!isFinite(y))return {y:null,m:"h",obj:c.obj};
 return c.ex?{y,e:"m",obj:c.obj,ancla:c.ex.y,rmse:fit.rmse,na:fit.n}:{y,e:"m",obj:c.obj,inf:c.lo.venc,sup:c.hi.venc,an:c.an,rmse:fit.rmse,na:fit.n}}
// 4) EXTRAPOLACIÓN DIAGNÓSTICA (nunca producción): lineal desde las dos anclas del borde, con extensión máxima min(extMax, extFrac × separación)
function cmtExtrap(A,fecha,t,cfg){const el=A.filter(a=>!a.conf),obj=cmtObjetivo(fecha,t),xt=crvDias(fecha,obj)/365;if(el.length<cfg.minVenc)return null;
 const x0=el[0].x,x1=el[el.length-1].x;if(xt>=x0&&xt<=x1)return null;const corto=xt<x0,a=corto?el[0]:el[el.length-2],b=corto?el[1]:el[el.length-1],sep=b.x-a.x;if(sep>cmtAncho(t,cfg)+1e-9)return null;
 const ext=corto?x0-xt:xt-x1,lim=Math.min(cfg.extMax,cfg.extFrac*sep);if(ext>lim+1e-9)return null;
 return {tipo:"extrapolado",y:cmtInterp(a.x,a.y,b.x,b.y,xt).y,extremo:corto?"corto":"largo",inf:a.venc,sup:b.venc,rango:[x0,x1],ext,lim,obj}}
// 5) PRECIO SINTÉTICO: bono hipotético nuevo cada día, que vence exactamente al plazo, cupón fijo, redención 100. Como nace en la fecha de referencia no tiene cupón irregular ni interés corrido.
function cmtPrecio(y,spec,t){if(y==null||!isFinite(y)||!spec||![1,2,4,12].includes(spec.frec)||typeof spec.cupon!="number"||!(spec.cupon>=0))return null;const n=t*spec.frec;if(Math.abs(n-Math.round(n))>1e-9||n<1)return null;
 const i=Math.pow(1+y/100,1/spec.frec)-1,c=spec.cupon/spec.frec;let p=0;for(let k=1;k<=Math.round(n);k++)p+=c/Math.pow(1+i,k);p+=100/Math.pow(1+i,Math.round(n));return {limpio:p,sucio:p,corrido:0,cuotas:Math.round(n)}}
// 6) GENERACIÓN: un día y un grupo → anclas, producción por plazo y método, y diagnósticos aparte
function cmtDia(ops,fecha,g,cfg){const D0=cmtDiario(ops.filter(o=>g.emi.includes(o.emisor)&&o.moneda==g.mon),fecha,cfg),A=cmtAnclas(D0.secs,fecha,cfg),R={a:A,rem:D0.rem,p:{},d:{}},fits={};
 for(const m of cfg.metodos)if(m!="lin")fits[m]=A.some(a=>!a.conf)?cmtAjuste(A,m,cfg):null;
 for(const t of cfg.plazos){for(const m of cfg.metodos){const r=m=="lin"?cmtLineal(A,fecha,t,cfg):fits[m]?cmtModelo(A,fecha,t,fits[m],cfg):{y:null,m:"a",obj:cmtObjetivo(fecha,t)};R.p[t+"|"+m]=r;if(r.diag){R.d[t+"|"+m]=r.diag;delete r.diag}}
  const x=cmtExtrap(A,fecha,t,cfg);if(x)R.d[t+"|ext"]=x}
 return R}
const cmtR=(v,d)=>v==null?null:+v.toFixed(d);
// archivo completo. Reutiliza los días cuyo insumo no cambió (misma huella, misma configuración); lo que cambia de valor o deja de calificar queda en la auditoría.
function cmtGenera(fechas,opsDe,cfg,prev,ahora){const id=cmtCfgId(cfg),mismo=prev&&prev.cfgId==id,S={v:1,cfgId:id,cfg,generado:ahora,fechas,hd:{},dias:{},series:{},diag:{},aud:(prev&&prev.aud||[]).slice(),ant:{...(prev&&prev.ant||{})}};let nuevos=0;
 if(prev&&!mismo&&prev.series)S.ant[prev.cfgId]={cfg:prev.cfg,hasta:ahora,fechas:prev.fechas,series:prev.series};
 const sid=(g,t,m)=>g+"|"+t+"|"+m;for(const g of cfg.grupos)for(const t of cfg.plazos)for(const m of cfg.metodos)S.series[sid(g.id,t,m)]={g:g.id,t,m,o:{},z:""};
 for(const f of fechas){const ops=opsDe(f)||[],h=cmtHash(JSON.stringify(ops.map(o=>[o.id,o.isin,o.titulo,o.emisor,o.moneda,o.cupon,o.venc,o.frec,o.y,o.monto,o.fuera?1:0]).sort()));S.hd[f]=h;
  let dia=mismo&&prev.hd&&prev.hd[f]==h&&prev.dias&&prev.dias[f]?prev.dias[f]:null,reuso=!!dia;
  if(!dia){nuevos++;dia={};for(const g of cfg.grupos){const r=cmtDia(ops,f,g,cfg),P={},Dg={};
    for(const k in r.p){const q=r.p[k];P[k]=q.y==null?{m:q.m,...(q.raz?{raz:q.raz}:{})}:{y:cmtR(q.y,4),e:q.e,...(q.inf?{inf:q.inf,sup:q.sup}:{}),...(q.w!=null?{w:cmtR(q.w,6)}:{}),...(q.delgado?{delgado:1}:{}),...(q.ancla!=null?{ancla:cmtR(q.ancla,4)}:{}),...(q.rmse!=null?{rmse:cmtR(q.rmse,1),na:q.na}:{})}}
    for(const k in r.d){const q=r.d[k];Dg[k]={tipo:q.tipo,y:cmtR(q.y,4),inf:q.inf,sup:q.sup,...(q.w!=null?{w:cmtR(q.w,6)}:{}),...(q.ext!=null?{extremo:q.extremo,ext:cmtR(q.ext,4),lim:cmtR(q.lim,4),rango:q.rango.map(v=>cmtR(v,4))}:{})}}
    dia[g.id]={a:r.a.map(a=>[a.venc,cmtR(a.y,4),a.n,a.ops,cmtR(a.rango,1),(a.conf?1:0)+(a.cl?2:0),a.isins.join("+")]),rem:r.rem,p:P,d:Dg}}}
  S.dias[f]=dia;
  for(const g of cfg.grupos)for(const t of cfg.plazos)for(const m of cfg.metodos){const k=sid(g.id,t,m),q=dia[g.id].p[t+"|"+m],s=S.series[k];if(q.y!=null)s.o[f]=q.y;s.z+=q.y!=null?".":q.m;
   if(!reuso&&mismo&&prev.series[k]){const a=prev.series[k].o[f];if(a!=null&&(q.y==null||Math.abs(a-q.y)>1e-9))S.aud.push({s:k,f,antes:a,ahora:q.y==null?null:q.y,motivo:q.y==null?"dejó de calificar tras una corrección de la fuente":"recalculada tras una corrección de la fuente",en:ahora})}
   const dg=dia[g.id].d[t+"|"+m];if(dg)(S.diag[k]||(S.diag[k]={}))[f]=dg.y}
  for(const g of cfg.grupos)for(const t of cfg.plazos){const dg=dia[g.id].d[t+"|ext"];if(dg)(S.diag[sid(g.id,t,"ext")]||(S.diag[sid(g.id,t,"ext")]={}))[f]=dg.y}}
 S.nuevos=nuevos;return S}
/*CMT-FIN*/