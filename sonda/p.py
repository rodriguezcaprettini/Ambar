import subprocess,sys,site,importlib
subprocess.run([sys.executable,"-m","pip","install","-q","--user","pypdf","requests","beautifulsoup4"],check=False)
sys.path.append(site.getusersitepackages());importlib.invalidate_caches()
import sys,json,gzip
sys.path.insert(0,"sonda");import catastro as c
DOC=c.listado();log=[f"docs {len(DOC)}"]
for i,d in DOC.items():
    if d["cat"]=="res" or i in c.ESCANEADOS: continue
    try:
        b=c.pedir(c.B+"?download="+i).content
        d["pags"]=c.texto_pdf(b) if b[:4]==b"%PDF" else None
    except Exception as e: log.append(f"no {i} {e!r}"[:150])
try: CSV=c.abiertos()
except Exception as e: CSV=[];log.append("csv "+repr(e)[:150])
gzip.open("sonda/cat_cache.json.gz","wt",encoding="utf-8").write(json.dumps({"doc":DOC,"csv":CSV},ensure_ascii=False))
log.append("pdf con texto %d"%sum(1 for d in DOC.values() if d.get("pags")))
open("sonda/probe.txt","w").write("\n".join(log))
