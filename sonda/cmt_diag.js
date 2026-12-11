const fs=require("fs"),src=fs.readFileSync(process.argv[2],"utf8"),R=process.argv[3];
const blk=n=>src.match(new RegExp("/\\*"+n+"-INICIO[\\s\\S]*?/\\*"+n+"-FIN\\*/"))[0];
const X=new Function(blk("CRV")+";"+blk("CMT")+";return {CMTC,CRVC,crvNorm,crvNss,crvDias}")();
const D=JSON.parse(fs.readFileSync(R+"/data.json","utf8")).D,INS={};for(const x of D.ins)if(x.mercado=="renta_fija")INS[x.titulo]=x;
const POR={};for(const f of fs.readdirSync(R+"/ops").filter(f=>/^\d{4}-\d\d\.json$/.test(f)).sort()){const o=JSON.parse(fs.readFileSync(R+"/ops/"+f,"utf8")),c=Object.fromEntries(o.cols.map((k,i)=>[k,i]));
 for(const r of o.rows){const t=String(r[c.titulo]).trim(),x=INS[t];if(!x||!["SEH","BCRD"].includes(x.emisor)||x.moneda!="DOP")continue;(POR[r[c.fecha]]||(POR[r[c.fecha]]=[])).push({titulo:t,venc:x.venc,frec:x.frec,y:r[c.rendimiento],monto:r[c.monto_dop],fuera:!!r[c.fuera]})}}
const F=D.fechas;
for(const f0 of process.argv.slice(4)){const i=F.indexOf(f0);console.log("\n== operaciones de las 10 sesiones hasta "+f0+" (título · años al vencimiento · rendimiento efectivo · monto MM · marca fuera) ==");
 const L=[];for(let j=i-9;j<=i;j++)for(const o of POR[F[j]]||[])if(typeof o.y=="number"&&o.venc>f0)L.push([o.titulo,+(X.crvDias(f0,o.venc)/365).toFixed(2),+X.crvNorm(o.y,o.frec).yn.toFixed(2),+(o.monto/1e6).toFixed(1),o.fuera?"F":"",F[j].slice(5)]);
 L.sort((a,b)=>a[1]-b[1]);const by={};for(const l of L)(by[l[0]]||(by[l[0]]=[])).push(l);
 for(const t in by){const a=by[t];console.log(t.padEnd(10),String(a[0][1]).padStart(5)+"a  n="+String(a.length).padStart(2)+"  "+a.map(l=>l[2]+(l[4]?"*":"")+"("+l[3]+")").join(" ").slice(0,230))}}
// dispersión dentro del mismo título y día
let d=[];for(const f of F){const by={};for(const o of POR[f]||[])if(typeof o.y=="number")(by[o.titulo]||(by[o.titulo]=[])).push(X.crvNorm(o.y,o.frec).yn);for(const t in by)if(by[t].length>1)d.push((Math.max(...by[t])-Math.min(...by[t]))*100)}
d.sort((a,b)=>a-b);console.log("\nrango de rendimientos de un mismo título en un mismo día (cuando hay 2+ operaciones): n="+d.length+" mediana "+d[Math.floor(d.length/2)].toFixed(0)+" pb · p75 "+d[Math.floor(d.length*.75)].toFixed(0)+" · p90 "+d[Math.floor(d.length*.9)].toFixed(0));
// relación monto-desvío: operaciones pequeñas
const all=[];for(const f of F){const by={};for(const o of POR[f]||[])if(typeof o.y=="number")(by[o.titulo]||(by[o.titulo]=[])).push(o);for(const t in by){const a=by[t];if(a.length<3)continue;const ys=a.map(o=>X.crvNorm(o.y,o.frec).yn).sort((p,q)=>p-q),m=ys[Math.floor(ys.length/2)];for(const o of a)all.push([o.monto,Math.abs(X.crvNorm(o.y,o.frec).yn-m)*100])}}
for(const [a,b] of [[0,1e6],[1e6,1e7],[1e7,1e8],[1e8,1e12]]){const v=all.filter(x=>x[0]>=a&&x[0]<b).map(x=>x[1]).sort((p,q)=>p-q);console.log("monto DOP "+a.toExponential(0)+"–"+b.toExponential(0)+": n="+v.length+" · desvío mediano frente a la mediana del título ese día "+(v.length?v[Math.floor(v.length/2)].toFixed(0):"-")+" pb · p90 "+(v.length?v[Math.floor(v.length*.9)].toFixed(0):"-"))}
const tot=Object.values(POR).flat();console.log("distribución de montos (DOP): <1MM "+tot.filter(o=>o.monto<1e6).length+" · 1–10MM "+tot.filter(o=>o.monto>=1e6&&o.monto<1e7).length+" · 10–100MM "+tot.filter(o=>o.monto>=1e7&&o.monto<1e8).length+" · ≥100MM "+tot.filter(o=>o.monto>=1e8).length);
