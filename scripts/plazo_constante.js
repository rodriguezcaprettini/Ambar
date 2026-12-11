// Series de plazo constante (rendimiento a plazo fijo, diario). Se ejecuta con Node desde la raíz del repositorio, después de build_data.py:
//   node scripts/plazo_constante.js [anterior.json] [salida.json]
// Lee data/out/data.json (términos de cada título) y data/out/ops/AAAA-MM.json (operaciones con su rueda y la marca "fuera de mercado").
// Usa los mismos bloques de cálculo de index.html (CRV y CMT), sin duplicar código. No modifica ningún archivo de origen.
const fs=require("fs"),path=require("path"),raiz=path.join(__dirname,"..");
const src=fs.readFileSync(path.join(raiz,"index.html"),"utf8"),blk=n=>{const m=src.match(new RegExp("/\\*"+n+"-INICIO[\\s\\S]*?/\\*"+n+"-FIN\\*/"));if(!m)throw new Error("Falta el bloque "+n+" en index.html");return m[0]};
const X=new Function(blk("CRV")+";"+blk("CMT")+";return {CMTC,cmtGenera,cmtCfgId}")();
const ant=process.argv[2]||"data/plazo_constante_prev.json",sal=process.argv[3]||"data/plazo_constante.json";
const D=JSON.parse(fs.readFileSync(path.join(raiz,"data/out/data.json"),"utf8")).D,INS={};
for(const x of D.ins)if(x.mercado=="renta_fija")INS[x.titulo]=x;
const emis=new Set(X.CMTC.grupos.flatMap(g=>g.emi)),POR={};
for(const f of fs.readdirSync(path.join(raiz,"data/out/ops")).filter(f=>/^\d{4}-\d\d\.json$/.test(f)).sort()){
 const o=JSON.parse(fs.readFileSync(path.join(raiz,"data/out/ops",f),"utf8")),c=Object.fromEntries(o.cols.map((k,i)=>[k,i]));
 for(const r of o.rows){const t=String(r[c.titulo]).trim(),x=INS[t];if(!x||!emis.has(x.emisor))continue;
  (POR[r[c.fecha]]||(POR[r[c.fecha]]=[])).push({id:String(r[c.id]),isin:x.isin,titulo:t,emisor:x.emisor,moneda:x.moneda,cupon:x.cupon,venc:x.venc,frec:x.frec,y:r[c.rendimiento],monto:r[c.monto_dop],fuera:!!r[c.fuera],rueda:r[c.rueda]})}}
let prev=null;try{prev=JSON.parse(fs.readFileSync(path.join(raiz,ant),"utf8"))}catch(e){}
const t0=Date.now(),S=X.cmtGenera(D.fechas,f=>POR[f]||[],X.CMTC,prev,new Date().toISOString());
const firma=s=>JSON.stringify([s.cfgId,s.fechas.length,s.hd,s.aud.length,Object.keys(s.ant)]),cambio=!prev||firma(prev)!=firma(S);
const n=S.nuevos;delete S.nuevos;if(cambio)fs.writeFileSync(path.join(raiz,sal),JSON.stringify(S));
const pub=Object.values(S.series).filter(s=>s.m==X.CMTC.metodos[0]).reduce((a,s)=>a+Object.keys(s.o).length,0);
console.log(`Plazo constante: ${S.fechas.length} sesiones · ${n} recalculadas · ${pub} valores publicados del método principal · ${S.aud.length} en auditoría · versión ${S.cfgId} · ${((Date.now()-t0)/1000).toFixed(1)} s · ${cambio?"CAMBIO":"SIN CAMBIO"}`);
