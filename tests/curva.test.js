// Pruebas de la curva de rendimientos. Sin dependencias: node tests/curva.test.js
const fs=require("fs"),path=require("path"),assert=require("assert");
const src=fs.readFileSync(process.argv[2]||path.join(__dirname,"..","index.html"),"utf8"),b=src.match(/\/\*CRV-INICIO[\s\S]*?\/\*CRV-FIN\*\//);
if(!b){console.error("No se encontró el bloque CRV en index.html");process.exit(1)}
const X=new Function(b[0]+";return {CRVC,crvNorm,crvObs,crvNoFit,crvAnclas,crvSpline,crvNss,crvAjusta}")();
let ok=0,mal=0;const t=(n,fn)=>{try{fn();ok++;console.log("  ✔",n)}catch(e){mal++;console.log("  ✘",n,"\n     ",e.message)}},cerca=(x,y,tol=1e-6)=>assert.ok(Math.abs(x-y)<=tol,`esperado ${y}, obtenido ${x}`);
const F=["2026-05-27","2026-05-28","2026-05-29","2026-06-01","2026-06-02","2026-06-03","2026-06-04","2026-06-05"],hoy="2026-06-05";
const B=(isin,venc,y,o={})=>({isin,titulo:isin,emisor:"SEH",moneda:"DOP",venc,frec:2,hist:[{f:o.f||hoy,y,m:1e6}],...o});
const cfg=(o={})=>({fecha:hoy,modo:"dia",fechas:F,cat:{},...o});
const nss=(t,p=[9,-2,1.5,-1,1.5,8])=>{const u=t/p[4],v=t/p[5],L=(1-Math.exp(-u))/u,K=(1-Math.exp(-v))/v;return p[0]+p[1]*L+p[2]*(L-Math.exp(-u))+p[3]*(K-Math.exp(-v))};
const anc=(xs,fy)=>xs.map((x,i)=>({venc:"v"+i,x,y:fy(x),n:1}));
const densas=[1,1.5,2,2.5,3,4,5,6,7,8,10,12,15,20];

console.log("Normalización y elegibilidad");
t("normaliza a efectiva anual según la frecuencia y conserva el original",()=>{cerca(X.crvNorm(10,2).yn,10.25,1e-9);cerca(X.crvNorm(12,3).yn,(Math.pow(1.01,12)-1)*100,1e-9);cerca(X.crvNorm(8,7).yn,8);const p=X.crvObs([B("A","2030-06-05",10)],cfg()).pts[0];cerca(p.yo,10);cerca(p.y,10.25,1e-9);cerca(p.x,1461/365,1e-12)});
t("frecuencia desconocida: el punto se ve pero no entra al ajuste",()=>{const p=X.crvObs([B("A","2030-06-05",10,{frec:null})],cfg()).pts[0];assert.equal(p.sup,true);assert.ok(X.crvNoFit(p,X.CRVC).includes("frecuencia"))});
t("vencimiento faltante, mal escrito o vencido (incluido el día de referencia): excluido, nunca un punto de 0 años",()=>{const r=X.crvObs([B("A",null,9),B("B","2030-13-45",9),B("C","junio 2030",9),B("D",hoy,9),B("E","2026-01-01",9),B("OK","2031-06-05",9)],cfg());assert.deepEqual(r.pts.map(p=>p.isin),["OK"]);assert.equal(r.excl.length,5);assert.ok(r.pts.every(p=>p.x>0));assert.equal(r.excl.filter(e=>e.motivo.includes("vencido")).length,2)});
t("respaldo por ISIN exacto del catálogo, registrado; conflicto entre fechas válidas: excluido",()=>{const r=X.crvObs([B("A",null,9),B("B","2030-06-05",9),B("C","2030-06-05",9)],cfg({cat:{A:"2032-01-15",B:"2031-06-05",C:"2030-06-05",Z:"2040-01-01"}}));const a=r.pts.find(p=>p.isin=="A");assert.equal(a.respaldo,true);assert.equal(a.venc,"2032-01-15");assert.equal(r.pts.find(p=>p.isin=="C").respaldo,false);assert.ok(r.excl.find(e=>e.isin=="B").motivo.includes("conflicto"))});
t("rendimiento inválido: excluido; negativo: válido",()=>{const r=X.crvObs([B("A","2030-06-05",null),B("B","2030-06-05",NaN),B("C","2030-06-05",-0.5)],cfg());assert.deepEqual(r.pts.map(p=>p.isin),["C"]);assert.ok(r.pts[0].y<0);assert.equal(r.excl.length,2)});
t("por defecto solo datos del mismo día; «último disponible» es explícito y muestra la antigüedad",()=>{const L=[B("A","2030-06-05",9),B("B","2031-06-05",9.5,{f:"2026-06-01"}),B("C","2032-06-05",9.7,{f:"2026-05-27"})];const d=X.crvObs(L,cfg());assert.deepEqual(d.pts.map(p=>p.isin),["A"]);assert.deepEqual(d.sinObs,["B","C"]);
 const u=X.crvObs(L,cfg({modo:"ult"}));assert.deepEqual(u.pts.map(p=>p.edad),[0,4,7]);assert.equal(X.crvNoFit(u.pts[1],X.CRVC),null);assert.ok(X.crvNoFit(u.pts[2],X.CRVC).includes("5 sesiones"))});
t("no usa observaciones posteriores a la fecha elegida",()=>{const x=B("A","2030-06-05",9,{hist:[{f:"2026-06-01",y:8,m:1},{f:"2026-06-05",y:9,m:1}]});cerca(X.crvObs([x],cfg({fecha:"2026-06-03",modo:"ult"})).pts[0].yo,8);assert.equal(X.crvObs([x],cfg({fecha:"2026-06-03"})).pts.length,0)});
t("menos de un año: el punto es válido y visible, pero no elegible para el ajuste",()=>{const p=X.crvObs([B("A","2026-12-05",40)],cfg()).pts[0];assert.ok(p.x>0&&p.x<1);assert.ok(X.crvNoFit(p,X.CRVC).includes("menor de 1"))});
t("los registros de origen no cambian",()=>{const L=[B("A","2030-06-05",9),B("B",null,9)],antes=JSON.stringify(L);X.crvObs(L,cfg({cat:{B:"2031-01-01"}}));assert.equal(JSON.stringify(L),antes)});

console.log("Anclas");
t("misma fecha de vencimiento: una sola ancla con la mediana, un voto por título",()=>{const P=[{isin:"A",venc:"2030-06-05",x:4,y:9},{isin:"B",venc:"2030-06-05",x:4,y:10},{isin:"C",venc:"2030-06-05",x:4,y:20},{isin:"A",venc:"2030-06-05",x:4,y:9}];const a=X.crvAnclas(P);assert.equal(a.length,1);cerca(a[0].y,10);assert.equal(a[0].n,3)});
t("fechas cercanas pero distintas no se fusionan",()=>{const a=X.crvAnclas([{isin:"A",venc:"2030-06-05",x:4,y:9},{isin:"B",venc:"2030-06-06",x:4.003,y:9.1}]);assert.equal(a.length,2)});

console.log("Ajustes");
t("NSS recupera una curva NSS exacta (denso) y es reproducible",()=>{const A=anc(densas,nss),r=X.crvAjusta(A,"nss");assert.equal(r.ok,true,r.razones.join("; "));assert.ok(r.rmse<1,"rmse "+r.rmse);for(const x of [1.2,3.3,9,17])cerca(r.eval(x),nss(x),0.02);const s=X.crvAjusta(A,"nss");assert.equal(JSON.stringify(r.params),JSON.stringify(s.params));cerca(r.rmse,s.rmse,0)});
t("spline suavizante sobre datos con ruido: ajusta sin interpolar el ruido",()=>{const ru=[.06,-.05,.04,-.07,.05,-.03,.06,-.04,.03,-.05,.04,-.06,.05,-.04],A=densas.map((x,i)=>({venc:"v"+i,x,y:nss(x)+ru[i],n:1})),r=X.crvAjusta(A,"spline");assert.equal(r.ok,true,r.razones.join("; "));assert.ok(r.rmse>1&&r.rmse<12,"rmse "+r.rmse);assert.ok(r.params.gl<A.length-1)});
t("curva invertida y rendimientos negativos: se ajustan",()=>{const inv=x=>2-0.25*x+0.004*x*x,A=anc(densas,inv);for(const m of ["spline","nss"]){const r=X.crvAjusta(A,m);assert.equal(r.ok,true,m+": "+r.razones.join("; "));assert.ok(r.eval(15)<0);assert.ok(r.eval(2)>r.eval(10))}});
t("no se evalúa fuera del rango de anclas",()=>{const r=X.crvAjusta(anc(densas,nss),"spline");assert.equal(r.eval(0.5),null);assert.equal(r.eval(20.01),null);assert.ok(r.eval(1)!=null&&r.eval(20)!=null)});
t("anclas insuficientes: NSS necesita 7, spline 5; los puntos siguen disponibles",()=>{const A=anc([1,2,3,5,7,10],nss),r=X.crvAjusta(A,"nss");assert.equal(r.ok,false);assert.ok(r.razones[0].includes("6 de 7"));assert.equal(r.eval(3),null);assert.equal(X.crvAjusta(A,"spline").ok,true);assert.ok(X.crvAjusta(anc([1,2,3,5],nss),"spline").razones[0].includes("4 de 5"));assert.equal(A.length,6)});
t("sin observaciones elegibles: razón propia",()=>{assert.ok(X.crvAjusta([],"spline").razones[0].includes("no hay observaciones"))});
t("fechas dispersas con hueco interior: aviso; cobertura corta: falla",()=>{const r=X.crvAjusta(anc([1,2,3,4,5,13,14,15],x=>8+0.1*x),"spline");assert.ok(r.avisos.some(a=>a.includes("hueco de 8.0")));const c=X.crvAjusta(anc([1,1.3,1.6,2,2.4,2.8,3.2],x=>8+0.1*x),"spline");assert.equal(c.ok,false);assert.ok(c.razones.some(z=>z.includes("cobertura")))});
t("vencimientos muy agrupados con rendimientos dispares: error alto, sin curva",()=>{const A=[1,2,3,5,7,7.01,7.02,7.03,10,15].map((x,i)=>({venc:"v"+i,x,y:9+(i==5?3:i==6?-3:i==7?2.5:0),n:1}));for(const m of ["spline","nss"]){const r=X.crvAjusta(A,m);assert.equal(r.ok,false,m);assert.ok(r.razones.length)}});
t("NSS que no converge: se reporta, no se dibuja",()=>{const r=X.crvAjusta(anc(densas,nss),"nss",{nssIter:1});assert.equal(r.ok,false);assert.ok(r.razones.some(z=>z.includes("no convergió")))});
t("NSS mal condicionado: se reporta aunque converja",()=>{const r=X.crvAjusta(anc(densas,nss),"nss",{condMax:1.5});assert.equal(r.ok,false);assert.ok(r.razones.some(z=>z.includes("mal condicionado")))});
t("inestabilidad al quitar un ancla: se reporta",()=>{const r=X.crvAjusta(anc(densas,nss),"spline",{estabMax:1e-9});assert.equal(r.ok,false);assert.ok(r.razones.some(z=>z.includes("inestable")))});
t("un rendimiento extremo de menos de un año no entra al ajuste ni lo altera",()=>{const L=densas.map((x,i)=>({isin:"S"+i,venc:"v"+i,x,y:nss(x),edad:0,sup:false})),ext={isin:"X",venc:"vx",x:0.3,y:60,edad:0,sup:false},el=P=>X.crvAnclas(P.filter(p=>!X.crvNoFit(p,X.CRVC)));const a=X.crvAjusta(el(L),"nss"),b=X.crvAjusta(el([...L,ext]),"nss");assert.equal(JSON.stringify(a.params),JSON.stringify(b.params));assert.equal(el([...L,ext]).length,densas.length)});
t("ajustar no modifica las anclas",()=>{const A=anc(densas,nss),antes=JSON.stringify(A);X.crvAjusta(A,"nss");X.crvAjusta(A,"spline");assert.equal(JSON.stringify(A),antes)});
console.log(`\n${ok} pruebas correctas, ${mal} con fallo`);process.exit(mal?1:0);
