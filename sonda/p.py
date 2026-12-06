import json, urllib.request, io, csv, sys, ssl
B="https://datos.gob.do/api/3/action/"
def get(u, raw=False):
    r=urllib.request.Request(u, headers={"User-Agent":"Mozilla/5.0 (Ambar terminal; datos abiertos)"})
    with urllib.request.urlopen(r, timeout=60) as f:
        b=f.read(); return b if raw else json.loads(b)
try:
    o=get(B+"organization_show?id=oficina-nacional-de-estadistica&include_datasets=false")["result"]
    print("ORG", o.get("package_count"), o.get("title"))
except Exception as e: print("ORG ERR", e)
try:
    r=get(B+"package_search?fq=organization:oficina-nacional-de-estadistica&rows=200")["result"]
    print("N", r["count"])
    for p in r["results"]:
        print("\n=== ", p["name"]); print("  titulo:", p["title"]); print("  modificado:", p.get("metadata_modified"), "| creado:", p.get("metadata_created"), "| licencia:", p.get("license_title"), "| frecuencia:", [x.get("value") for x in p.get("extras",[]) if "frec" in x.get("key","").lower() or "freq" in x.get("key","").lower()])
        print("  notas:", (p.get("notes") or "")[:300].replace("\n"," "))
        for res in p["resources"]:
            print("  RES", res.get("format"), res.get("last_modified") or res.get("created"), res.get("url"))
        c=[x for x in p["resources"] if (x.get("format") or "").upper()=="CSV"]
        if c:
            try:
                b=get(c[0]["url"], raw=True)
                for enc in ("utf-8-sig","latin-1"):
                    try: t=b.decode(enc); break
                    except: pass
                L=t.splitlines(); print("  CSV bytes", len(b), "filas", len(L))
                for l in L[:8]: print("    |", l[:220])
                if len(L)>8: print("    ..."); [print("    |", l[:220]) for l in L[-3:]]
            except Exception as e: print("  CSV ERR", e)
except Exception as e: print("SEARCH ERR", e)
# otras organizaciones con datos económicos/financieros
try:
    r=get(B+"organization_list?all_fields=true&limit=300")["result"]
    print("\n\nORGANIZACIONES", len(r))
    for x in sorted(r, key=lambda x:-x.get("package_count",0))[:60]: print(" ", x.get("package_count"), x["name"], "|", x.get("title"))
except Exception as e: print("ORGLIST ERR", e)
