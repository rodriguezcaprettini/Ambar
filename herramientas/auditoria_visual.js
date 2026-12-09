// Auditoría visual del mapa catastral (VIV · Suelo y oferta): arma una página con el bloque del mapa, sus estilos y los datos
// locales para abrirla en un navegador real (Chrome sin ventana). No es parte de la terminal ni de sus pruebas automáticas.
// Uso (desde la raíz del repo, con data/out/catastro.json generado):
//   node herramientas/auditoria_visual.js /tmp/vis/page.html && python3 herramientas/auditoria_visual.py /tmp/vis
// Reutiliza los sustitutos de herramientas/auditoria_mapa.js. Los fondos (teselas) no se cargan: se revisa el dibujo propio.
const fs=require("fs"),path=require("path"),out=process.argv[2]||"/tmp/vis/page.html";fs.mkdirSync(path.dirname(out),{recursive:true});
const A=fs.readFileSync("herramientas/auditoria_mapa.js","utf8");
const i0=A.indexOf("const pre=`")+11,i1=A.indexOf("`;\nconst post=`");
const pre=eval("`"+A.slice(i0,i1)+"`"),l17=eval("`"+A.slice(i1+15).split("\n")[1]+"`");
const H=fs.readFileSync("index.html","utf8");
const s=(H.match(/id="appcode" type="text\/plain">([\s\S]*?)<\/script>/)||[])[1];const a=s.indexOf("let CTD=null"),b=s.indexOf("function catCat()");const code=s.slice(a,b);
const css=[...H.matchAll(/<style[^>]*>([\s\S]*?)<\/style>/g)].map(m=>m[1]).join("\n");
const lee=f=>fs.readFileSync(f,"utf8");
// en el navegador se usan las funciones reales de ventana, no los sustitutos de jsdom
const pre2=pre.replace(/requestAnimationFrame=f=>f\(\)/,"__raf=0").replace(/,innerWidth=1400,innerHeight=800,devicePixelRatio=1/,"").replace(/const location=\{hash:"#viv"\};/,"").replace(/var scrollY=0,scrollX=0/,"var __sy=0").replace(/,scrollTo=\(\)=>\{\}/,"").replace(/const addEventListener=\(\)=>\{\};/,"");
const js=`(function(__M,__G,__Q){${pre2}\n${code}\n${l17}\nGEOV=__Q.__gv;document.getElementById("mcb").innerHTML="<div id=ctb></div>";ctVista();
window.T={get CTV(){return CTV},set(o){Object.assign(CTV,{sec:null,secm:null,sel:null,niv:"S",cat:"S",hl:null,hlz:null,mun:"",q:"",rg:null,doc:null,foco:null,ord:null,ask:"",res:null},o);ctVista()},ctVista,ctMapa,ctAsk,roe(v){CTR=v;ctVista()},get CTD(){return CTD}};
})(__M,__G,__Q);`;
fs.writeFileSync(out,`<!doctype html><html><head><meta charset=utf-8><style>.cttl img,.cttlo img{visibility:hidden}${css}</style></head><body><div class=app><main id=main><div id=mcb></div></main></div>
<script>const __M=${lee("data/out/catastro.json")},__G=${lee("geo_rd.json")},__Q=${lee("geo_sectores.json")};__Q.__gv=${lee("geo_vias.json")};</script><script>${js.replace(/<\/script>/g,"<\\/script>")}</script></body></html>`);
console.log("página",out,fs.statSync(out).size);
