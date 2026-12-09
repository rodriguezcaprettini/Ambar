"""
Auditoría visual del mapa catastral en un navegador real (Chrome sin ventana, con Playwright).
Recorre las 31 provincias en sus tres niveles (sectores, subsectores, vías) y mide, con el texto ya dibujado:
rótulos que se solapan, rótulos que se salen del marco, rótulos que no caben en su polígono y vías fuera del marco.
Guarda una captura de cada mapa para revisarlas a ojo.

No es parte de la terminal ni de sus pruebas automáticas (Playwright y Chrome no son dependencias del proyecto).
Uso:  node herramientas/auditoria_visual.js /tmp/vis/page.html && python3 herramientas/auditoria_visual.py /tmp/vis
"""
import json, os, sys
from playwright.sync_api import sync_playwright
D = sys.argv[1] if len(sys.argv) > 1 else "/tmp/vis"; os.makedirs(D + "/m", exist_ok=True)
CHROME = next((p for p in ("/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser") if os.path.exists(p)), None)
CHK = """(()=>{const sv=document.querySelector('#ctm svg');if(!sv)return null;const R=sv.getBoundingClientRect();
const vis=e=>{const c=getComputedStyle(e);return c.display!='none'&&c.visibility!='hidden'&&+c.opacity>0.05};
const T=[...sv.querySelectorAll('text.ctlb')],V=T.filter(vis),B=V.map(t=>t.getBoundingClientRect());let ov=0,out=0,ej=[];
for(let i=0;i<B.length;i++){const a=B[i];if(a.left<R.left-1||a.right>R.right+1||a.top<R.top-1||a.bottom>R.bottom+1){out++;if(ej.length<4)ej.push('FUERA '+V[i].textContent)}
 for(let j=i+1;j<B.length;j++){const b=B[j],w=Math.min(a.right,b.right)-Math.max(a.left,b.left),h=Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top);if(w>3&&h>3){ov++;if(ej.length<4)ej.push('SOLAPA '+V[i].textContent+' / '+V[j].textContent)}}}
let des=0;V.forEach(t=>{if(!t.classList.contains('ctlbg'))return;const w=+t.dataset.w,h=+t.dataset.h,b=t.getBBox();if(b.width>w*1.15||b.height>h*1.15){des++;if(ej.length<6)ej.push('DESBORDA '+t.textContent)}});
const L=[...sv.querySelectorAll('path.ctvl')];let lf=0;L.forEach(p=>{const b=p.getBoundingClientRect();if(b.right<R.left||b.left>R.right||b.bottom<R.top||b.top>R.bottom)lf++});
return {pol:sv.querySelectorAll('.ctpg').length,lin:L.length,linFuera:lf,rot:T.length,vis:V.length,solapan:ov,fuera:out,desbordan:des,ej}})()"""
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"]) if CHROME else p.chromium.launch()
    pg = b.new_page(viewport={"width": 1500, "height": 950}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
    pg.goto("file://" + os.path.abspath(D + "/page.html")); pg.wait_for_timeout(1500)
    out = {}
    for pr in pg.evaluate("Object.keys(T.CTD.prov)"):
        for nv in ("S", "SS", "V"):
            pg.evaluate("([p,n])=>T.set({prov:p,niv:n,cat:n})", [pr, nv]); pg.wait_for_timeout(450)
            out[pr + "|" + nv] = pg.evaluate(CHK)
            el = pg.query_selector(".ctmap")
            if el: el.screenshot(path=f"{D}/m/{pr}_{nv}.png")
    b.close()
json.dump(out, open(D + "/auditoria_visual.json", "w"), ensure_ascii=False, indent=0)
tot = {}
for k, r in out.items():
    if not r: print("SIN MAPA", k); continue
    nv = k.split("|")[1]
    for f in ("pol", "lin", "linFuera", "rot", "vis", "solapan", "fuera", "desbordan"): tot[nv + "." + f] = tot.get(nv + "." + f, 0) + r[f]
    if r["solapan"] or r["fuera"] or r["desbordan"] or r["linFuera"]: print("REVISAR", k, {f: r[f] for f in ("vis", "solapan", "fuera", "desbordan", "linFuera")}, r["ej"][:3])
print("errores de página:", errs[:5]); print("TOTAL", tot)
