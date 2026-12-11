import sys,json,gzip,math,statistics as st,datetime as dt,collections
sys.path.insert(0,"scripts");import supa
out=[]
r=supa.pedir("GET",f"object/authenticated/{supa.BUCKET}/plazo_constante.json.gz")
try:d=json.loads(gzip.decompress(r.content))
except Exception:d=json.loads(r.content)
F=d["fechas"];D=d["dias"]
def an(f,v):return (dt.date.fromisoformat(v)-dt.date.fromisoformat(f)).days/365
def ns(c,x):
    u=x/c[3];e=math.exp(-u);a=(1-e)/u if u>1e-6 else 1
    return c[0]+c[1]*a+c[2]*(a-e)
def mk(f):return ((D.get(f) or {}).get("SOB_DOP") or {}).get("mk")
f0="2026-08-05";i0=F.index(f0);m=mk(f0)
for W in ("5","10"):
    c=m["c"].get(W);rf=m["r"].get(W)
    if c:out.append(f"{f0} curva W{W}: b0 {c[0]:.2f} b1 {c[1]:.2f} b2 {c[2]:.2f} tau {c[3]} rango {c[4]:.2f}-{c[5]:.2f} dentro {c[6]} ref {c[7]} total {c[8]} · "+" ".join(f"y({x})={ns(c,x):.2f}" for x in (0.35,0.75,1.2,2,3,3.5,4.5,5,5.6,7)))
    if rf:out.append(f"{f0} referencia W{W}: b0 {rf[0]:.2f} b1 {rf[1]:.2f} b2 {rf[2]:.2f} tau {rf[3]} · "+" ".join(f"y({x})={ns(rf,x):.2f}" for x in (0.35,0.75,1.2,2,3,3.5,4.5,5,5.6,7,10)))
B=[(0,.6),(.6,1),(1,2),(2,3),(3,4.25),(4.25,5.75),(5.75,8),(8,20)]
for k in range(4,-1,-1):
    f=F[i0-k];mm=mk(f);fila=[]
    for a,b in B:
        vv=[v for v in (mm or {}).get("v",[]) if a<=an(f0,v[1])<b]
        den=[v[2] for v in vv if (v[6] if len(v)>6 else 0)&1];fue=[v[2] for v in vv if not ((v[6] if len(v)>6 else 0)&1)]
        if vv:fila.append(f"[{a}-{b}a] dentro {len(den)}"+(f" ({min(den):.2f}..{max(den):.2f})" if den else "")+f" fuera {len(fue)}"+(f" ({min(fue):.2f}..{max(fue):.2f})" if fue else ""))
    out.append(f"sesion -{k} peso {0.5**(k/2.5):.2f}: "+" ".join(fila))
# sesgo general: valor publicado menos la mediana de los votos admitidos del mismo dia cerca del plazo
for t,W,bit,h in ((1,"5",1,.5),(2,"5",1,.75),(3,"5",1,.75),(5,"5",1,.75),(7,"10",2,1.5),(10,"10",2,1.5)):
    o=d["series"][f"SOB_DOP|{t}|mer"]["o"];R=[];R12=[]
    for f,y in o.items():
        mm=mk(f)
        if not mm:continue
        vv=[v[2] for v in mm["v"] if ((v[6] if len(v)>6 else 0)&bit) and abs(an(f,v[1])-t)<=h]
        if len(vv)<2:continue
        x=(y-st.median(vv))*100;R.append(x)
        if f>=F[-250]:R12.append(x)
    if R:
        A=sorted(abs(x) for x in R)
        out.append(f"{t}A valor - mediana de votos admitidos del dia a ±{h} a: dias {len(R)} · mediana {st.median(R):.0f} pb · |dif| mediana {st.median(A):.0f} p90 {A[int(.9*(len(A)-1))]:.0f} max {A[-1]:.0f} · |dif|>25 pb {sum(a>25 for a in A)}/{len(A)}={100*sum(a>25 for a in A)/len(A):.0f}% · ult 12M dias {len(R12)} mediana {st.median(R12) if R12 else 0:.0f} |dif|>25: {sum(abs(x)>25 for x in R12)}")
open("sonda/probe.txt","w").write("\n".join(out))
