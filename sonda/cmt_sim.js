// Simulación de cobertura del plazo constante: configuración actual frente a variantes. Uso: node sim.js <index.html> <dir datos>
const fs=require("fs"),src=fs.readFileSync(process.argv[2],"utf8"),R=process.argv[3];
const blk=n=>src.match(new RegExp("/\\*"+n+"-INICIO[\\s\\S]*?/\\*"+n+"-FIN\\*/"))[0];
const X=new Function(blk("CRV")+";"+blk("CMT")+";return {CMTC,cmtGenera,cmtDia,cmtDiario,cmtAnclas,crvNorm}")();
const D=JSON.parse(fs.readFileSync(R+"/data.json","utf8")).D,INS={};for(const x of D.ins)if(x.mercado=="renta_fija")INS[x.titulo]=x;
const POR={};for(const f of fs.readdirSync(R+"/ops").filter(f=>/^\d{4}-\d\d\.json$/.test(f)).sort()){const o=JSON.parse(fs.readFileSync(R+"/ops/"+f,"utf8")),c=Object.fromEntries(o.cols.map((k,i)=>[k,i]));
 for(const r of o.rows){const t=String(r[c.titulo]).trim(),x=INS[t];if(!x||!["SEH","BCRD"].includes(x.emisor))continue;(POR[r[c.fecha]]||(POR[r[c.fecha]]=[])).push({id:String(r[c.id]),isin:x.isin,titulo:t,emisor:x.emisor,moneda:x.moneda,cupon:x.cupon,venc:x.venc,frec:x.frec,y:r[c.rendimiento],monto:r[c.monto_dop],fuera:!!r[c.fuera]})}}
const F=D.fechas,C0=X.CMTC,GL=["BSRD","BSDR","LE","INF","COV","CI"];
const C1={...C0,incl:[...C0.incl,...GL],excl:{}};
const C1b={...C0,incl:[...C0.incl,"BSRD","BSDR","INF","COV","CI"],excl:{LE:"cupon_cero"}};
const V=[["ACTUAL (MH, NO, MHUS)",C0],["PROPUESTA (+BSRD, BSDR, LE, INF, COV, CI)",C1],["PROPUESTA sin LE",C1b]];
const PER=[["1M",21],["3M",63],["6M",126],["12M",252],["todo",0]];
const out={};
for(const [nom,cfg] of V){const S=X.cmtGenera(F,f=>POR[f]||[],cfg,null,"x");out[nom]=S;
 console.log("\n=== "+nom+" ===  sesiones con valor publicado (método lineal) de N sesiones");
 console.log("grupo".padEnd(10)+"plazo  "+PER.map(p=>p[0].padStart(12)).join(""));
 for(const g of cfg.grupos)for(const t of cfg.plazos){const s=S.series[g.id+"|"+t+"|lin"];console.log(g.id.padEnd(10)+String(t).padStart(3)+"A  "+PER.map(([n,k])=>{const fs_=k?F.slice(-k):F,c=fs_.filter(f=>s.o[f]!=null).length;return (c+"/"+fs_.length+" "+(100*c/fs_.length).toFixed(0)+"%").padStart(12)}).join(""))}
 // insumo por sesión: operaciones elegibles válidas, títulos y vencimientos (anclas) por grupo
 console.log("insumo medio por sesión (12M): "+cfg.grupos.map(g=>{const fs_=F.slice(-252);let ops=0,an=0,d3=0;for(const f of fs_){const A=S.dias[f][g.id].a.filter(a=>!(a[5]&1));an+=A.length;ops+=A.reduce((q,a)=>q+a[3],0);if(A.length>=3)d3++}return g.id+": "+(ops/252).toFixed(1)+" ops válidas, "+(an/252).toFixed(1)+" vencimientos, ≥3 venc. en "+(100*d3/252).toFixed(0)+"% de sesiones"}).join(" | "));
 // motivos de no publicación (lineal) 12M
 const M={};for(const g of cfg.grupos)for(const t of cfg.plazos){const z=S.series[g.id+"|"+t+"|lin"].z.slice(-252);for(const ch of z)if(ch!=".")M[g.id+"|"+ch]=(M[g.id+"|"+ch]||0)+1}
 console.log("motivos sin valor (12M, suma de los 6 plazos): "+cfg.grupos.map(g=>g.id+" {"+"abcdef".split("").filter(c=>M[g.id+"|"+c]).map(c=>c+":"+M[g.id+"|"+c]).join(" ")+"}").join("  ")+"   a=sin operaciones b=<3 vencimientos c=sin ancla inferior d=sin ancla superior e=anclas separadas f=conflicto")}
// diferencia de rendimiento entre globales en DOP y MH de vencimiento cercano, mismo día
const dif=[];for(const f of F){const ops=(POR[f]||[]).filter(o=>!o.fuera&&o.moneda=="DOP"&&o.emisor=="SEH"&&typeof o.y=="number");const g=ops.filter(o=>/^BSDR/.test(o.titulo)),m=ops.filter(o=>/^MH/.test(o.titulo));
 for(const a of g){let best=null;for(const b of m){const d=Math.abs((new Date(a.venc)-new Date(b.venc))/864e5/365);if(d<=1&&(!best||d<best.d))best={d,b}}if(best)dif.push(X.crvNorm(a.y,a.frec).yn-X.crvNorm(best.b.y,best.b.frec).yn)}}
dif.sort((a,b)=>a-b);const q=p=>dif[Math.floor(p*(dif.length-1))];
console.log("\nBSDR (global en DOP) menos MH de vencimiento a ≤1 año, mismo día, sin fuera de mercado: n="+dif.length+(dif.length?" · mediana "+(q(.5)*100).toFixed(0)+" pb · p25 "+(q(.25)*100).toFixed(0)+" · p75 "+(q(.75)*100).toFixed(0)+" · |dif|>50 pb en "+(100*dif.filter(x=>Math.abs(x)>.5).length/dif.length).toFixed(0)+"%":""));
const dif2=[];for(const f of F){const ops=(POR[f]||[]).filter(o=>!o.fuera&&o.moneda=="USD"&&o.emisor=="SEH"&&typeof o.y=="number");const g=ops.filter(o=>/^BS[RD]{2}/.test(o.titulo)),m=ops.filter(o=>/^MHUS/.test(o.titulo));
 for(const a of g){let best=null;for(const b of m){const d=Math.abs((new Date(a.venc)-new Date(b.venc))/864e5/365);if(d<=1&&(!best||d<best.d))best={d,b}}if(best)dif2.push(X.crvNorm(a.y,a.frec).yn-X.crvNorm(best.b.y,best.b.frec).yn)}}
dif2.sort((a,b)=>a-b);const q2=p=>dif2[Math.floor(p*(dif2.length-1))];
console.log("BSRD/BSDR (global en USD) menos MHUS a ≤1 año, mismo día: n="+dif2.length+(dif2.length?" · mediana "+(q2(.5)*100).toFixed(0)+" pb · p25 "+(q2(.25)*100).toFixed(0)+" · p75 "+(q2(.75)*100).toFixed(0):""));
// letras: rendimiento de LE frente a NO de vencimiento a ≤6 meses
const dl=[];for(const f of F){const ops=(POR[f]||[]).filter(o=>!o.fuera&&o.emisor=="BCRD"&&typeof o.y=="number");const g=ops.filter(o=>/^LE/.test(o.titulo)),m=ops.filter(o=>/^NO/.test(o.titulo));
 for(const a of g){let best=null;for(const b of m){const d=Math.abs((new Date(a.venc)-new Date(b.venc))/864e5/365);if(d<=.5&&(!best||d<best.d))best={d,b}}if(best)dl.push(a.y-X.crvNorm(best.b.y,best.b.frec).yn)}}
dl.sort((a,b)=>a-b);console.log("LE (tal como la publica la BVRD) menos NO a ≤6 meses, mismo día: n="+dl.length+(dl.length?" · mediana "+(dl[Math.floor(dl.length/2)]*100).toFixed(0)+" pb · min "+(dl[0]*100).toFixed(0)+" · max "+(dl[dl.length-1]*100).toFixed(0):""));
// ---- ventana móvil: cada título aporta sus operaciones válidas del día más reciente dentro de las últimas W sesiones
const idx=Object.fromEntries(F.map((f,i)=>[f,i]));
function opsWin(W){const cache={};return f=>{const i=idx[f],vis={},out=[];for(let j=i;j>Math.max(-1,i-W);j--){const dia=(POR[F[j]]||[]).filter(o=>!o.fuera&&typeof o.y=="number"&&isFinite(o.y)&&o.venc>f);const nuevos={};for(const o of dia){if(vis[o.titulo])continue;nuevos[o.titulo]=1;out.push(o)}Object.assign(vis,nuevos)}return out}}
console.log("\n=== VENTANA MÓVIL: % de sesiones con valor (lineal), últimos 12 meses (252 sesiones) ===");
for(const [nom,cfg] of [["elegibles de hoy",C0],["con los globales",C1]]){console.log("-- "+nom);
 for(const W of [1,3,5,10,20]){const S=X.cmtGenera(F,opsWin(W),cfg,null,"x");
  console.log(("   ventana "+W+" ses.").padEnd(20)+cfg.grupos.map(g=>g.id+" "+cfg.plazos.map(t=>{const s=S.series[g.id+"|"+t+"|lin"],fs_=F.slice(-252);return (100*fs_.filter(f=>s.o[f]!=null).length/252).toFixed(0).padStart(3)}).join(" ")).join("  |  ")+"   (plazos 1 2 3 5 7 10)")}}
// cuánto se mueve el rendimiento de un mismo título entre dos días con operación separados por hasta W sesiones
const serie={};for(const f of F){const by={};for(const o of (POR[f]||[]))if(!o.fuera&&typeof o.y=="number")(by[o.titulo]||(by[o.titulo]=[])).push(X.crvNorm(o.y,o.frec).yn);for(const t in by){const a=by[t].sort((p,q)=>p-q);(serie[t]||(serie[t]=[])).push([idx[f],a[Math.floor((a.length-1)/2)]])}}
for(const W of [1,5,10,20]){const d=[];for(const t in serie){const s=serie[t];for(let k=1;k<s.length;k++){const gap=s[k][0]-s[k-1][0];if(gap<=W)d.push(Math.abs(s[k][1]-s[k-1][1])*100)}}d.sort((a,b)=>a-b);console.log("cambio absoluto del rendimiento de un título entre operaciones separadas ≤"+W+" sesiones: n="+d.length+" · mediana "+d[Math.floor(d.length*.5)].toFixed(0)+" pb · p75 "+d[Math.floor(d.length*.75)].toFixed(0)+" · p90 "+d[Math.floor(d.length*.9)].toFixed(0))}
