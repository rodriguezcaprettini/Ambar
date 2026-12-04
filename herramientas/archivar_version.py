"""
Copia navegable de una versión guardada de Ámbar: versiones/<nombre>/index.html (GitHub Pages la sirve en
https://rodriguezcaprettini.github.io/Ambar/versiones/<nombre>/). Abre la página de login de esa versión y se
puede usar cada función con los datos actuales.

La copia es de solo consulta: no escribe en Supabase (preferencias, tableros, chat, portafolio) y guarda su estado
del navegador con un prefijo propio, para que una versión vieja no pise lo de la terminal actual.

Uso: python herramientas/archivar_version.py <rama o commit> <nombre, p. ej. v2026.12.03-6> [etiqueta]
     python herramientas/archivar_version.py --indice     (solo rehace versiones/index.html)
"""
import html, json, os, re, subprocess, sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(RAIZ, "versiones")

BLINDAJE = r"""<script>/* Ámbar · versión archivada: solo consulta */
(function(){var P="ambar_arch_%(nom)s_",S=Storage.prototype,g=S.getItem,s=S.setItem,r=S.removeItem;
S.getItem=function(k){return g.call(this,P+k)};S.setItem=function(k,v){return s.call(this,P+k,v)};S.removeItem=function(k){return r.call(this,P+k)};
var nop=function(){var p=new Proxy(function(){},{get:function(t,k){return k==="then"?function(res){res({data:null,error:null})}:function(){return p}},apply:function(){return p}});return p};
var sb=window.supabase;if(!sb||!sb.createClient)return;var c=sb.createClient;
sb.createClient=function(){var cl=c.apply(this,arguments),f=cl.from.bind(cl);
 cl.from=function(t){var q=f(t);["insert","update","upsert","delete"].forEach(function(m){q[m]=nop});return q};
 var st=cl.storage.from.bind(cl.storage);cl.storage.from=function(b){var o=st(b);["upload","update","remove","move"].forEach(function(m){o[m]=function(){return Promise.resolve({data:null,error:null})}});return o};
 return cl}})();
</script>"""

CINTA = """<div id="archcinta" style="position:fixed;left:50%%;top:0;transform:translateX(-50%%);z-index:99999;background:#c7861f;color:#fff;font:600 11px/1 ui-monospace,monospace;padding:4px 12px;border-radius:0 0 6px 6px;letter-spacing:.5px">VERSIÓN ARCHIVADA %(nom)s · SOLO CONSULTA · <a href="../" style="color:#fff">todas las versiones</a> · <a href="../../" style="color:#fff">ir a la actual</a></div>"""


def archivar(ref, nom, etiqueta=""):
    s = subprocess.run(["git", "show", f"{ref}:index.html"], cwd=RAIZ, capture_output=True, text=True, check=True).stdout
    for a in ("logo.svg", "logo-b.svg", "favicon.png", "favicon.svg", "olas.png", "docs/marca/"):
        s = re.sub(r'((?:src|href)=")' + re.escape(a), r"\1../../" + a, s)
    s = s.replace('<script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2"></script>',
                  '<script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2"></script>' + BLINDAJE % {"nom": re.sub(r"\W", "_", nom)}, 1)
    s = re.sub(r"<body([^>]*)>", lambda m: m.group(0) + CINTA % {"nom": html.escape(nom)}, s, count=1)
    d = os.path.join(DIR, nom); os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(s)
    M = os.path.join(DIR, "versiones.json")
    L = json.load(open(M, encoding="utf-8")) if os.path.exists(M) else []
    L = [x for x in L if x["nom"] != nom] + [{"nom": nom, "ref": ref, "etq": etiqueta}]
    json.dump(L, open(M, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def indice():
    M = os.path.join(DIR, "versiones.json")
    L = json.load(open(M, encoding="utf-8")) if os.path.exists(M) else []
    clave = lambda x: [int(t) if t.isdigit() else t for t in re.split(r"[.\-]", x["nom"].lstrip("v"))]
    filas = "".join(
        f'<tr><td><a href="{html.escape(x["nom"])}/">{html.escape(x["nom"])}</a></td><td>{html.escape(x.get("etq",""))}</td>'
        + (f'<td><a href="../docs/guias/Guia_Ambar_{html.escape(x["nom"])}.html">Guía</a></td>' if os.path.exists(os.path.join(RAIZ, "docs", "guias", f'Guia_Ambar_{x["nom"]}.html')) else "<td>—</td>")
        + "</tr>" for x in sorted(L, key=clave, reverse=True))
    open(os.path.join(DIR, "index.html"), "w", encoding="utf-8").write(f"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><title>Ámbar · versiones archivadas</title>
<style>body{{font:15px Inter,system-ui,sans-serif;color:#0a1628;background:#f3f5f9;margin:0}}header{{background:#14233b;color:#fff;padding:20px 40px}}header b{{font-size:26px}}header div{{color:#c7861f;font:700 12px ui-monospace,monospace;letter-spacing:1.5px}}
main{{max-width:900px;margin:24px auto;background:#fff;border:1px solid #dde3ec;border-radius:8px;padding:20px 28px}}table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #dde3ec;padding:8px;text-align:left}}th{{background:#eef2f8;font:700 12px ui-monospace,monospace}}a{{color:#c7861f;font-weight:600}}</style></head>
<body><header><b>ÁMBAR</b><div>TERMINAL FINANCIERA PARA LA REPÚBLICA DOMINICANA</div></header><main>
<p>Cada versión guardada abre su propia página de login y se puede recorrer función por función, con los datos actuales. Son copias de <b>solo consulta</b>: no guardan cambios en tu cuenta. <a href="../">Ir a la versión actual</a>.</p>
<table><tr><th>Versión</th><th>Rama de respaldo</th><th>Guía</th></tr>{filas}</table></main></body></html>""")


if __name__ == "__main__":
    if sys.argv[1:] and sys.argv[1] != "--indice":
        archivar(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else sys.argv[1])
    indice()
