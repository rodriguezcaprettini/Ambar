"""
Sectores de Catastro sin límite publicado ni estimado: su área se estima a partir de sus vías principales
(las que ya tienen trazado en geo_vias.json). Envolvente de los puntos de esas vías, con un margen de unos 90 m.
Se guarda en geo_sectores.json con e="l" (límite estimado por sus vías).

Uso: python herramientas/geo_sectores_vias.py
"""
import json, re, unicodedata, statistics, os, collections
from shapely.geometry import MultiPoint, Polygon, Point
from shapely.ops import unary_union
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def sin(s): return unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
RX = re.compile(r"\b(avenida|ave|av|calle|c/|carretera|carr|autopista|aut|autovia|prolongacion|prol|boulevard|bulevar|blvd|paseo|camino|callejon|via|expreso|marginal|de la|de los|de las|del|de|la|el|los|las|dr|doctor|gral|general|pte|presidente|ing|ingeniero|lic|prof|profesor|padre|monsenor|mons|san|santa|sto|santo)\b\.?")
def via(n): return re.sub(r"[^a-z0-9]+", " ", RX.sub(" ", re.sub(r"\(.*?\)", " ", sin(n)))).strip()
def viak(n):
    """misma clave que usa el mapa (ctViaK): tipo de vía + nombre"""
    x = sin(n).strip(); b = via(n)
    t = "A" if re.match(r"(avenida|ave|av|autopista|aut|autovia|carretera|carr|boulevard|bulevar|blvd|expreso|marginal|prolongacion|prol)\b", x) else "C" if re.match(r"(calle|callejon|paseo|camino)\b|c/", x) else ""
    return (t + ":" + b) if t else b
def clave(n):
    s = sin(n); s = re.sub(r"\bvalor promedio\b.*$", "", s); s = re.sub(r"^(sector|ensanche|ens\.?|urbanizacion|urb\.?|residencial|res\.?|barrio|bo\.?)\s+", "", s); s = re.sub(r"^(de|del)\s+", "", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()
C = json.load(open(R + "/data/out/catastro.json")); G = json.load(open(R + "/geo_sectores.json")); V = json.load(open(R + "/geo_vias.json")); RD = json.load(open(R + "/geo_rd.json"))
def pol(rs):
    ps = [Polygon(r) for r in rs if len(r) >= 4]; return unary_union([q if q.is_valid else q.buffer(0) for q in ps])
def tk(n): return {t for t in re.sub(r"[^a-z0-9]+", " ", sin(n)).split() if len(t) > 2 and t not in ("del", "las", "los")}
MU = [(m["n"] + " " + m.get("a", ""), m["p"], pol(m["r"])) for m in RD["mun"]]
def munde(nombre, prov):
    A = tk(nombre); c = [(len(tk(n) ^ A), g) for n, p, g in MU if p == prov and A and tk(n) and (A <= tk(n) or tk(n) <= A)]
    return min(c, key=lambda x: x[0])[1] if c else None
D = C["docs"]; dic = C["dic"]; vig = {i for i, d in enumerate(D) if d["cat"] == "vig"}
S = set(); VV = collections.defaultdict(set)
for d, mun, zona, cod, sector, cat, nom, tramo, v, dud in C["filas"]:
    if d not in vig: continue
    p = D[d]["prov"]; m = dic[mun]
    if cat == "S": S.add((p, m, nom))
    elif cat == "V" and sector is not None: VV[(p, m, dic[sector])].add(viak(nom))
for p in G["prov"]: G["prov"][p] = [o for o in G["prov"][p] if o.get("e") != "l"]
n = 0; log = []
for (p, m, s) in sorted(S):
    ks = VV.get((p, m, s))
    if not ks or len(ks) < 2 or not s.strip() or p == "Distrito Nacional": continue  # el DN usa los polígonos de Catastro por código
    k = clave(s)
    if any(clave(o["n"]) == k and (not o.get("m") or o["m"] == m) for o in G["prov"].get(p, [])): continue
    g = munde(m, p); PK = []
    for kv in ks:
        for seg in V.get(p, {}).get(kv, []):
            if g is None or g.contains(Point(seg[len(seg) // 2])): PK += [(q[0], q[1], kv) for q in seg]
    if len(PK) < 4 or len({q[2] for q in PK}) < 2: continue
    # centro: el punto con más vías distintas a menos de ~800 m (donde las vías del sector coinciden)
    best = None
    for q in PK[::max(1, len(PK) // 150)]:
        near = [r for r in PK if abs(r[0] - q[0]) < 0.0075 and abs(r[1] - q[1]) < 0.0075]
        sc = (len({r[2] for r in near}), len(near))
        if best is None or sc > best[0]: best = (sc, q)
    if best[0][0] < 2: continue
    mx, my = best[1][0], best[1][1]
    P = [(q[0], q[1]) for q in PK if abs(q[0] - mx) < 0.009 and abs(q[1] - my) < 0.009]
    if len(P) < 4: continue
    h = MultiPoint(P).convex_hull.buffer(0.0008).simplify(0.00015)
    if g is not None: h = h.intersection(g.buffer(0.0005))
    if h.is_empty or h.geom_type != "Polygon": continue
    ring = [[round(x, 5), round(y, 5)] for x, y in h.exterior.coords]
    G["prov"].setdefault(p, []).append({"n": s, "m": m, "r": [ring], "one": "", "bp": "", "lim": [], "e": "l", "k": len(ks)}); n += 1; log.append(f"{p} | {m} | {s} ({len(ks)} vías, {len(P)} puntos)")
G.setdefault("fuentes", {})["vias"] = "Área estimada con el trazado de sus vías principales (OpenStreetMap), margen de 90 m"
json.dump(G, open(R + "/geo_sectores.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(n, "sectores estimados por sus vías"); print("\n".join(log))
