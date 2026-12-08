import json,urllib.request,gzip,sys,time
out=[];log=[]
def get(u):
    r=urllib.request.Request(u,headers={"User-Agent":"Ambar-terminal/1.0 (inventario de datos abiertos)"})
    return json.loads(urllib.request.urlopen(r,timeout=90).read())
try:
    st=0
    while True:
        j=get(f"https://datos.gob.do/api/3/action/package_search?rows=500&start={st}")
        R=j["result"];log.append(f"start {st} count {R['count']} got {len(R['results'])}")
        for d in R["results"]:
            out.append({"t":d.get("title"),"n":d.get("name"),"o":(d.get("organization") or {}).get("title"),"g":[g.get("title") for g in d.get("groups",[])],"tg":[t.get("name") for t in d.get("tags",[])][:8],"m":(d.get("metadata_modified") or "")[:10],"c":(d.get("metadata_created") or "")[:10],"lic":d.get("license_title"),"fr":d.get("frequency") or d.get("update_frequency") or "","r":[[ (x.get("format") or "").upper(),(x.get("name") or "")[:60],(x.get("last_modified") or x.get("created") or "")[:10]] for x in d.get("resources",[])][:40],"nr":len(d.get("resources",[])),"d":(d.get("notes") or "")[:160]})
        st+=500
        if st>=R["count"] or not R["results"]:break
        time.sleep(1)
except Exception as e:
    log.append("ERR "+repr(e))
open("sonda/probe.txt","w").write("\n".join(log))
gzip.open("sonda/datosgob.json.gz","wt",encoding="utf-8").write(json.dumps(out,ensure_ascii=False))
