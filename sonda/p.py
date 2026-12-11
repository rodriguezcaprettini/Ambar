import sys,json,gzip,statistics as st
sys.path.insert(0,"scripts");import supa
out=[]
r=supa.pedir("GET",f"object/authenticated/{supa.BUCKET}/plazo_constante.json.gz")
raw=r.content
try:d=json.loads(gzip.decompress(raw))
except Exception:d=json.loads(raw)
F=d["fechas"];P=d["cfg"]["plazos"]
out.append(f"http {r.status_code} bytes_gz {len(raw)} cfgId {d['cfgId']} ver {d['cfg'].get('ver')} grupos_mer {d['cfg']['mer']['grupos']} refVent {d['cfg']['mer'].get('refVent')} interp {d['cfg']['mer'].get('interp')} sesiones {len(F)} {F[0]}..{F[-1]} ant {list((d.get('ant') or {}).keys())}")
u=F[-250:]
for g in ("SEH_DOP","BCRD_DOP","GLOB_USD"):
    tot=[0,0]
    for t in P:
        o=d["series"][f"{g}|{t}|mer"]["o"];v=[o.get(f) for f in u];c=sum(x is not None for x in v)
        if not c:out.append(f"[{g}] {t}A cob 0/250");continue
        ch=[abs(v[i]-v[i-1])*100 for i in range(1,len(v)) if v[i] is not None and v[i-1] is not None]
        q=sorted(ch);ult=[(f,o[f]) for f in F if f in o][-1];n1=sum(o.get(f) is not None for f in F[-21:])
        est={"i":0,"c":0}
        for f in u:
            e=((d["dias"][f].get(g) or {}).get("p") or {}).get(f"{t}|mer") or {}
            if e.get("y") is not None:est[e.get("e","c")]=est.get(e.get("e","c"),0)+1
        vals=[x for x in v if x is not None];tot[0]+=sum(x>100 for x in ch);tot[1]+=len(ch)
        out.append(f"[{g}] {t}A cob {c}/250={100*c/250:.0f}% 1M {n1}/21 · cambio med {st.median(ch) if ch else 0:.0f} p90 {q[int(.9*(len(q)-1))] if q else 0:.0f} max {max(ch) if ch else 0:.0f} · saltos>100 {sum(x>100 for x in ch)}/{len(ch)} · interpolado {est['i']} curva {est['c']} · min {min(vals):.2f} mediana {st.median(vals):.2f} max {max(vals):.2f} · <8%: {sum(x<8 for x in vals)} · ult {ult[0]} {ult[1]:.3f}")
    out.append(f"[{g}] saltos>100 total {tot[0]}/{tot[1]}")
f0="2026-08-05"
for g in ("SEH_DOP","BCRD_DOP"):
    p=d["dias"][f0][g]["p"];out.append(f"{f0} {g}: "+" ".join(f"{t}A "+(f"{p[str(t)+'|mer'].get('y'):.3f}({p[str(t)+'|mer'].get('e')})" if p[str(t)+'|mer'].get('y') is not None else p[str(t)+'|mer'].get('m','?')) for t in P))
# meses con valores bajos en Hacienda (conteo de valores < 7.5% por mes y plazo)
low={}
for t in P:
    for f,x in d["series"][f"SEH_DOP|{t}|mer"]["o"].items():
        if x<7.5:low[f[:7]]=low.get(f[:7],0)+1
out.append("SEH_DOP valores <7.5% por mes: "+str(dict(sorted(low.items()))))
open("sonda/probe.txt","w").write("\n".join(out))
