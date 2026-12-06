// Pruebas del módulo de Portafolio (libro de operaciones y valoración). Sin dependencias: node tests/portafolio.test.js
// Carga el bloque de funciones puras marcado PFX-INICIO … PFX-FIN dentro de index.html.
const fs=require("fs"),path=require("path"),assert=require("assert");
const src=fs.readFileSync(process.argv[2]||path.join(__dirname,"..","index.html"),"utf8"),m=src.match(/\/\*PFX-INICIO[\s\S]*?\/\*PFX-FIN\*\//);
if(!m){console.error("No se encontró el bloque PFX en index.html");process.exit(1)}
const X=new Function(m[0]+";return {PFX,pfInstr,pfCupones,pfCorrido,pfOp,pfLibro,pfValida,pfValidaBorrar,pfPrecio,pfValora,pfSerie,pfBusca,pfMeses}")();
let ok=0,mal=0;const t=(n,fn)=>{try{fn();ok++;console.log("  ✔",n)}catch(e){mal++;console.log("  ✘",n,"\n     ",e.message)}},cerca=(a,b,tol=1e-6,msg="")=>assert.ok(Math.abs(a-b)<=tol,`${msg} esperado ${b}, obtenido ${a}`);
// maestro de prueba: dos bonos casi idénticos, uno vencido, una cuota en USD y una acción
const H=(...a)=>a.map(([f,p])=>({f,p}));
const I={};[
 {isin:"DO1", titulo:"MH1-2030",emisor:"SEH",mercado:"renta_fija",moneda:"DOP",cupon:10,frec:2,venc:"2030-06-15",hist:H(["2026-01-05",100],["2026-03-02",102],["2026-06-01",101])},
 {isin:"DO2", titulo:"MH1-2030",emisor:"SEH",mercado:"renta_fija",moneda:"USD",cupon:10,frec:2,venc:"2030-06-15",hist:H(["2026-01-05",99])},
 {isin:"DO3", titulo:"BC-2025", emisor:"BCRD",mercado:"renta_fija",moneda:"DOP",cupon:8,frec:4,venc:"2025-12-01",hist:H(["2025-06-02",100.5])},
 {isin:"DO4", titulo:"CP1XX",   emisor:"CP1XX",nombre:"Fondo Cerrado XX",mercado:"renta_variable",tipo:"Cuotas de Participacion",moneda:"USD",hist:H(["2026-02-02",110],["2026-05-04",120])},
 {isin:"DO5", titulo:"ACC1",    emisor:"ACC1",nombre:"Empresa SA",mercado:"renta_variable",tipo:"Acciones",moneda:"DOP",hist:[]},
 {isin:"DO6", titulo:"CERO-27", emisor:"BCRD",mercado:"renta_fija",moneda:"DOP",cupon:0,frec:7,venc:"2027-01-15",hist:[]},
].forEach(x=>I[x.isin]=X.pfInstr(x,x.isin=="DO3"?{emision:"2020-12-01",pago:"T",tipo_tasa:"F"}:null));
const L=Object.values(I),op=(o)=>({id:o.id||Math.random(),n:o.n||0,lado:"C",base:"L",...o});
const fx=(f,m)=>m=="USD"?(f>="2026-01-01"?{v:60,f}:null):null;

console.log("Operaciones");
t("el buscador distingue dos títulos casi idénticos por moneda e ISIN",()=>{assert.equal(X.pfBusca(L,"mh1 2030").length,2);assert.equal(X.pfBusca(L,"mh1",null,"USD")[0].isin,"DO2");assert.equal(X.pfBusca(L,"do1")[0].isin,"DO1")});
t("busca por nombre del vehículo y filtra por clase",()=>{assert.equal(X.pfBusca(L,"fondo cerrado")[0].isin,"DO4");assert.equal(X.pfBusca(L,"","accion").length,1)});
t("un instrumento vencido se puede buscar y admite operaciones anteriores a su vencimiento",()=>{assert.equal(X.pfBusca(L,"bc-2025").length,1);assert.deepEqual(X.pfValida(op({isin:"DO3",f:"2025-06-02",q:1e6,px:100.5}),[],I),[])});
t("rechaza una operación en o después del vencimiento, o antes de la emisión",()=>{assert.ok(X.pfValida(op({isin:"DO3",f:"2025-12-01",q:1e6,px:100}),[],I)[0].includes("vencido"));assert.ok(X.pfValida(op({isin:"DO3",f:"2020-01-01",q:1e6,px:100}),[],I)[0].includes("emitido"))});
t("bono con base de precio desconocida: exige elegir limpio o sucio",()=>{assert.ok(X.pfValida(op({isin:"DO1",f:"2026-03-02",q:1e6,px:102,base:null}),[],I).some(e=>e.includes("limpio o sucio")))});
t("sin cotización de mercado, una operación con precio manual es válida",()=>{assert.deepEqual(X.pfValida(op({isin:"DO5",f:"2026-03-02",q:100,px:250,base:null}),[],I),[]);assert.deepEqual(X.pfValida(op({isin:"DO6",f:"2026-03-02",q:1e6,px:93}),[],I),[])});
t("interés corrido real/365 desde el último cupón",()=>{cerca(X.pfCorrido(I.DO1,"2026-03-02"),10*77/365,1e-9);cerca(X.pfCorrido(I.DO1,"2026-06-15"),0);assert.equal(X.pfCorrido(I.DO6,"2026-03-02"),0)});
t("precio sucio → limpio; monto a liquidar = limpio + corrido",()=>{const c=10*77/365,a=X.pfOp(op({isin:"DO1",f:"2026-03-02",q:1e6,px:102}),I.DO1),b=X.pfOp(op({isin:"DO1",f:"2026-03-02",q:1e6,px:102+c,base:"S"}),I.DO1);cerca(a.cons,1020000);cerca(a.corrM,1e4*c,1e-6);cerca(a.liq,1020000+1e4*c,1e-6);cerca(b.limpio,102,1e-9);cerca(b.liq,a.liq,1e-6)});
const T=[op({id:1,n:1,isin:"DO1",f:"2026-01-05",q:1e6,px:100}),op({id:2,n:2,isin:"DO1",f:"2026-03-02",q:1e6,px:102}),op({id:3,n:3,isin:"DO1",f:"2026-04-01",lado:"V",q:1.5e6,px:103})];
t("venta parcial FIFO sobre dos lotes",()=>{const {P,errs}=X.pfLibro(T,I);assert.equal(errs.length,0);cerca(P.DO1.q,5e5);assert.equal(P.DO1.lotes.length,1);cerca(P.DO1.lotes[0].px,102);cerca(P.DO1.real,1e6*3/100+5e5*1/100)});
t("rechaza la sobreventa (no hay ventas en corto)",()=>{assert.ok(X.pfValida(op({isin:"DO1",f:"2026-04-02",lado:"V",q:6e5,px:103}),T,I)[0].includes("supera la tenencia"));assert.deepEqual(X.pfValida(op({isin:"DO1",f:"2026-04-02",lado:"V",q:5e5,px:103}),T,I),[])});
t("rechaza una venta fechada antes de la compra",()=>{assert.ok(X.pfValida(op({isin:"DO4",f:"2026-01-02",lado:"V",q:10,px:110,base:null}),[op({isin:"DO4",f:"2026-02-02",q:10,px:110,base:null})],I).length)});
t("no deja borrar ni cambiar una compra si una venta posterior queda descubierta",()=>{assert.ok(X.pfValidaBorrar(1,T,I).length);assert.deepEqual(X.pfValidaBorrar(3,T,I),[]);assert.ok(X.pfValida({...T[0],q:1e5},T.filter(x=>x.id!=1),I)[0].includes("posterior"))});
t("las funciones de valoración no modifican el libro",()=>{const antes=JSON.stringify(T);X.pfLibro(T,I);X.pfValora(T,I,"2026-06-01",fx);X.pfSerie(T,I,["2026-01-05","2026-03-02","2026-04-01","2026-06-01"],"2026-06-01",fx);assert.equal(JSON.stringify(T),antes)});

console.log("Valoración");
t("tenencias antes y después de una venta",()=>{cerca(X.pfValora(T,I,"2026-03-31",fx).R[0].q,2e6);const V=X.pfValora(T,I,"2026-04-01",fx).R[0];cerca(V.q,5e5);cerca(V.costo,5e5*1.02);cerca(V.real,35000)});
t("usa el precio más reciente con fecha ≤ valoración y nunca uno posterior",()=>{const a=X.pfValora(T.slice(0,1),I,"2026-02-27",fx).R[0];assert.equal(a.m.f,"2026-01-05");cerca(a.vl,1e6);const b=X.pfValora(T.slice(0,1),I,"2026-03-02",fx).R[0];assert.equal(b.m.f,"2026-03-02");cerca(b.noReal,20000)});
t("marca vieja señalada después de 30 días",()=>{assert.equal(X.pfValora(T.slice(0,1),I,"2026-02-27",fx).R[0].m.viejo,true);assert.equal(X.pfValora(T.slice(0,1),I,"2026-01-20",fx).R[0].m.viejo,false)});
t("corrido aparte del valor limpio; cupones cobrados no se duplican con el corrido",()=>{const V=X.pfValora(T.slice(0,1),I,"2026-06-20",fx).R[0];cerca(V.vl,1e6*1.01);cerca(V.corr,1e4*10*5/365,1e-6);cerca(V.cup,50000);cerca(V.corrPag,1e4*10*21/365,1e-6);cerca(V.total,V.vl+V.corr,1e-9)});
t("posición sin precio: no se valora en cero, se cuenta aparte",()=>{const V=X.pfValora([op({isin:"DO6",f:"2026-03-02",q:1e6,px:93})].map(x=>({...x})),{...I,DO6:{...I.DO6}},"2026-03-01",fx);assert.equal(V.R.length,0);const W=X.pfValora([op({isin:"DO5",f:"2026-03-02",q:100,px:250,base:null})],I,"2026-03-10",fx);assert.equal(W.R[0].m.src,"op");cerca(W.R[0].vl,25000)});
t("sin precio alguno: total parcial y aviso",()=>{const J={...I,DO5:{...I.DO5}},T5=[op({isin:"DO5",f:"2026-03-02",q:100,px:250,base:null})];const real=X.pfPrecio;const V=X.pfValora(T5,J,"2026-03-10",fx);assert.ok(V.R[0].m);const K={...I,DO7:{...I.DO5,isin:"DO7",venc:"2026-03-05"}};const U=X.pfValora([op({isin:"DO7",f:"2026-03-02",q:100,px:250,base:null})],K,"2026-03-10",fx);assert.equal(U.M.DOP.retenido,1);cerca(U.M.DOP.total,0)});
t("subtotales por moneda y consolidado en DOP con tipo de cambio guardado",()=>{const T2=[...T.slice(0,1),op({isin:"DO4",f:"2026-02-02",q:100,px:110,base:null})],V=X.pfValora(T2,I,"2026-05-04",fx);cerca(V.M.USD.vl,12000);cerca(V.M.USD.noReal,1000);cerca(V.dop.vl,1e6*1.02+12000*60);assert.deepEqual(V.excl,[])});
t("sin tipo de cambio: la moneda queda excluida del consolidado, no en cero",()=>{const T2=[op({isin:"DO4",f:"2026-02-02",q:100,px:110,base:null})],V=X.pfValora(T2,I,"2026-05-04",()=>null);assert.deepEqual(V.excl,["USD"]);cerca(V.M.USD.vl,12000);cerca(V.dop.vl,0)});
t("bono vencido: redención contractual al 100 y sale de la tenencia",()=>{const V=X.pfValora([op({isin:"DO3",f:"2025-06-02",q:1e6,px:100.5})],I,"2026-01-10",fx).R[0];cerca(V.q,0);cerca(V.red,1e6);cerca(V.real,-5000);cerca(V.cup,2*1e6*8/4/100)});
t("rendimiento ponderado por tiempo: una compra posterior no cuenta como rendimiento",()=>{const F=["2026-01-05","2026-03-02","2026-06-01"],S=X.pfSerie(T.slice(0,2),I,F,"2026-06-01",fx);assert.equal(S.ok,true);const c=d=>1e4*X.pfCorrido(I.DO1,d);cerca(S.S[0].v,1e6+c(F[0]),1e-6);
 const r1=(2*1.02e6+2*c(F[1])-(1.02e6+c(F[1])))/(1e6+c(F[0]))-1;cerca(S.S[1].r,r1,1e-12);cerca(S.S[2].ac,(1+r1)*(2*1.01e6+2*c(F[2]))/(2*1.02e6+2*c(F[1]))-1,1e-12)});
t("el cupón cobrado cuenta como rendimiento, no como caída de valor",()=>{const F=["2026-06-01","2026-06-20"],S=X.pfSerie(T.slice(0,1),I,["2026-01-05",...F],"2026-06-20",fx);const a=S.S[1],b=S.S[2];cerca(b.F,-50000);cerca(b.r,(b.v+50000)/a.v-1,1e-12);assert.ok(b.r>0)});
t("rendimiento retenido si falta un insumo (tipo de cambio)",()=>{const S=X.pfSerie([op({isin:"DO4",f:"2026-02-02",q:100,px:110,base:null})],I,["2026-02-02","2026-05-04"],"2026-05-04",()=>null);assert.equal(S.ok,false)});
console.log(`\n${ok} pruebas correctas, ${mal} con fallo`);process.exit(mal?1:0);
