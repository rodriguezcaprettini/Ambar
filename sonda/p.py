import sys,json,gzip,re,collections
sys.path.insert(0,"scripts");import supa
FILES="aduanas aduanas_det banca banca_det banca_ent banca_ind bancos_eeff bcpub catastro dgii emdocs externo feller fiscal fx hacienda macro micm monetario one pagos ratios_emisores simv sipen sreal trabajo turismo viviendas data".split()
EXT=re.compile(r"\.(xlsx?|xlsm|pdf|csv|zip|ods|rar)(\?|$|#)",re.I)
LAB=("t","n","titulo","nombre","tit","name","g","nom","d","desc","label","arch","fte","f","p","periodo","e","ed")
OUT={};log=[]
for f in FILES:
    try:
        r=supa.pedir("GET",f"object/authenticated/{supa.BUCKET}/{f}.json.gz")
        if r.status_code!=200: log.append(f"{f} {r.status_code}");continue
        b=r.content
        try: b=gzip.decompress(b)
        except Exception: pass
        J=json.loads(b)
    except Exception as e: log.append(f"{f} ERR {e!r}"[:200]);continue
    U={};tops=list(J.keys())[:40] if isinstance(J,dict) else []
    def walk(o,path,ctx):
        if isinstance(o,dict):
            lab=" · ".join(str(o[k])[:70] for k in LAB if isinstance(o.get(k),(str,int)) and not str(o.get(k)).startswith("http"))[:160]
            for k,v in o.items():
                if isinstance(v,str) and v.startswith("http"):
                    U.setdefault(v,(path[:90],lab or ctx,k))
                else: walk(v,path+"/"+str(k)[:30],lab or ctx)
        elif isinstance(o,list):
            strs=[x for x in o if isinstance(x,str)]
            lab=" · ".join(s[:60] for s in strs if not s.startswith("http"))[:160]
            for x in o:
                if isinstance(x,str) and x.startswith("http"): U.setdefault(x,(path[:90],lab or ctx,"[]"))
                elif isinstance(x,(dict,list)): walk(x,path,lab or ctx)
    walk(J,"","")
    arch=[(u,)+v for u,v in U.items() if EXT.search(u)];otros=[(u,)+v for u,v in U.items() if not EXT.search(u)]
    OUT[f]={"tops":tops,"n_arch":len(arch),"n_otros":len(otros),"arch":arch[:1500],"otros":otros[:150],"dom":collections.Counter(re.sub(r"^https?://([^/]+).*",r"\1",u) for u in U).most_common(8),"paths":collections.Counter(a[1] for a in arch).most_common(25)}
    log.append(f"{f}: archivos {len(arch)} otros {len(otros)} tops {tops[:12]}")
open("sonda/probe.txt","w").write("\n".join(log))
gzip.open("sonda/fuentes.json.gz","wt",encoding="utf-8").write(json.dumps(OUT,ensure_ascii=False))
