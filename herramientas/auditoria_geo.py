"""
Auditoría de la geografía del mapa catastral (geo_sectores.json contra geo_rd.json y data/out/catastro.json).
Comprueba que cada polígono y cada punto caen en el municipio que Catastro indica, que los subsectores con
polígono propio tocan a su sector, y cuenta lo que queda por premisa. Con --corregir quita lo que está a más
de 2 km de su municipio (pasa a ubicarse por premisa dentro del municipio correcto).

Uso: python herramientas/auditoria_geo.py [--corregir]
"""
import json, re, sys, unicodedata, collections, os
from shapely.geometry import Polygon, Point
from shapely.ops import unary_union
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = json.load(open(R + "/geo_sectores.json")); RD = json.load(open(R + "/geo_rd.json")); C = json.load(open(R + "/data/out/catastro.json"))
FIX = "--corregir" in sys.argv; KM = 111; LIM = 2.0
def sin(s): return unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
def pol(rs):
    ps = [Polygon(r) for r in rs if len(r) >= 4]; ps = [q if q.is_valid else q.buffer(0) for q in ps]
    return unary_union(ps) if ps else None
def tk(n): return [w for w in re.sub(r"[^a-z0-9]+", " ", sin(n)).split() if len(w) > 2 and w not in ("del", "las", "los", "de", "la", "el")]
MU = [(tk(m["n"] + " " + m.get("a", "")), m["p"], pol(m["r"]), m.get("dm", 0)) for m in RD["mun"]]
MC = {}
def munde(n, p):
    if (n, p) not in MC:
        A = tk(n); c = [(d, abs(len(B) - len(A)), g) for B, pp, g, d in MU if pp == p and A and B and (all(w in B for w in A) or all(w in A for w in B))]
        MC[(n, p)] = min(c, key=lambda x: x[:2])[2] if c else None
    return MC[(n, p)]
st = collections.Counter(); malos = collections.defaultdict(list)
D = C["docs"]; dic = C["dic"]
# municipios de Catastro que no resuelven
for r in C["filas"]:
    p = D[r[0]]["prov"]; m = dic[r[1]]
    if munde(m, p) is None: st["filas con municipio sin polígono"] += 1; malos["municipio sin resolver"].append((p, m))
malos["municipio sin resolver"] = sorted(set(malos["municipio sin resolver"]))
# sectores
SG = {}
for p, L in G["prov"].items():
    keep = []
    for o in L:
        g = pol(o["r"]); st["sectores con polígono"] += 1; ok = True
        if g is None or g.is_empty: st["sector vacío"] += 1; ok = False
        elif o.get("m") and not o.get("roe"):
            mg = munde(o["m"], p)
            if mg is None: st["sector: municipio sin resolver"] += 1
            else:
                d = mg.distance(g) * KM
                if d > LIM: st["sector fuera de su municipio (>2 km)"] += 1; malos["sector fuera"].append((round(d, 1), p, o["m"], o["n"], o.get("e") or "publicado")); ok = False
        if ok or not FIX:
            keep.append(o)
            if g is not None: SG[(p, o.get("m") or "", o["n"])] = g
    if FIX: G["prov"][p] = keep
# subsectores y parajes con polígono propio
for p, L in G.get("par", {}).items():
    keep = []
    for o in L:
        g = pol(o["r"]); st["subsectores y parajes con polígono"] += 1; ok = True
        mg = munde(o.get("m"), p)
        if g is None: ok = False
        elif mg is not None and mg.distance(g) * KM > LIM: st["subsector fuera de su municipio (>2 km)"] += 1; malos["subsector fuera"].append((round(mg.distance(g) * KM, 1), p, o.get("m"), o.get("s"), o["n"])); ok = False
        else:
            sg = SG.get((p, o.get("m") or "", o.get("s")))
            if sg is not None and sg.distance(g) * KM > 3: st["subsector a más de 3 km de su sector"] += 1; malos["subsector lejos de su sector"].append((round(sg.distance(g) * KM, 1), p, o.get("m"), o.get("s"), o["n"])); ok = False
        if ok or not FIX: keep.append(o)
    if FIX: G["par"][p] = keep
# puntos aproximados de sectores (clave S|nombre|municipio)
for p, A in G.get("aprox", {}).items():
    for k in list(A):
        st["puntos aproximados"] += 1
        if not k.startswith("S|"): continue
        _, nom, mun = k.split("|", 2); mg = munde(mun, p)
        if mg is None: continue
        d = mg.distance(Point(A[k][0], A[k][1])) * KM
        if d > LIM:
            st["punto de sector fuera de su municipio (>2 km)"] += 1; malos["punto fuera"].append((round(d, 1), p, mun, nom, A[k][4]))
            if FIX: del A[k]
for k, v in st.items(): print(f"{v:6d}  {k}")
for k, v in malos.items():
    print("\n##", k, len(v))
    for x in sorted(v, reverse=True)[:12]: print("   ", x)
if FIX:
    json.dump(G, open(R + "/geo_sectores.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); print("\ncorregido")
