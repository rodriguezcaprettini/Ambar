"""
Municipios del mapa (geo_rd.json → "mun") a partir de la División Político Administrativa 2022 de la ONE:
se unen los barrios y parajes de cada municipio (capa pública, la misma que usa geo_sectores_one.py).
Sustituye los límites municipales anteriores (Caribbean GeoPortal, 155 municipios, sin Oviedo ni Baitoa y con
Sabana Iglesia en otra provincia). Añade además, como entradas con "dm":1, los distritos municipales que los
índices de Catastro tratan como municipio (por ejemplo Santa Lucía, en El Seibo).

Entrada: copia local de la capa de la ONE (herramientas/datos/one_bp.json.gz; la baja geo_sectores_one.py).
Uso: python herramientas/geo_municipios_one.py
"""
import json, gzip, re, unicodedata, collections, os
from shapely.geometry import Polygon
from shapely.ops import unary_union
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BP = json.load(gzip.open(R + "/herramientas/datos/one_bp.json.gz", "rt"))
RD = json.load(open(R + "/geo_rd.json")); C = json.load(open(R + "/data/out/catastro.json"))
PA = {"Baoruco": "Bahoruco", "Sanchez Ramírez": "Sánchez Ramírez"}
def sin(s): return unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
def tk(n): return [w for w in re.sub(r"[^a-z0-9]+", " ", sin(n)).split() if len(w) > 2 and w not in ("del", "las", "los", "de", "la", "el")]
def casa(a, b):
    A, B = [re.sub(r"s$", "", w) for w in tk(a)], [re.sub(r"s$", "", w) for w in tk(b)]
    return bool(A) and bool(B) and (all(w in B for w in A) or all(w in A for w in B))
def pol(rs):
    ps = [Polygon(r) for r in rs if len(r) >= 4]
    return [q if q.is_valid else q.buffer(0) for q in ps]
def anillos(g, tol=0.0006):
    g = g.buffer(0.0003).buffer(-0.0003).simplify(tol)
    gs = [g] if g.geom_type == "Polygon" else list(g.geoms)
    gs = [q for q in gs if q.area > 2e-6]
    return [[[round(x, 4), round(y, 4)] for x, y in q.exterior.coords] for q in sorted(gs, key=lambda q: -q.area)]
MUN = collections.defaultdict(list); DM = collections.defaultdict(list)
for cod, nom, tipo, sec, dm, mun, prov, rings in BP:
    p = PA.get(prov, prov); P = pol(rings)
    MUN[(p, mun)] += P
    if dm and "(DM)" in dm: DM[(p, re.sub(r"\s*\(DM\)\s*", "", dm).strip())] += P
out = []
for (p, m), P in sorted(MUN.items()):
    out.append({"n": "Distrito Nacional" if p == "Distrito Nacional" else m, "p": p, "r": anillos(unary_union(P), 0.001)})
# municipios según Catastro que la ONE tiene como distrito municipal
D = C["docs"]; dic = C["dic"]; cm = collections.defaultdict(set)
for r in C["filas"]: cm[D[r[0]]["prov"]].add(dic[r[1]])
sinres = []
for p, S in sorted(cm.items()):
    for m in sorted(S):
        hit = [o for o in out if o["p"] == p and casa(m, o["n"])]
        if hit:
            # el cliente casa por palabras exactas: si solo difiere el plural, la forma de Catastro queda como alias
            A, B = tk(m), tk(hit[0]["n"])
            if not (all(w in B for w in A) or all(w in A for w in B)): hit[0]["a"] = (hit[0].get("a", "") + " " + m).strip()
            continue
        c = [(k, P) for k, P in DM.items() if k[0] == p and casa(m, k[1])]
        if len(c) == 1: out.append({"n": c[0][0][1], "p": p, "r": anillos(unary_union(c[0][1])), "dm": 1})
        else: sinres.append((p, m))
RD["mun"] = out
RD["fuente"] = "Límites: provincias, Natural Earth vía geoBoundaries (dominio público); municipios y distritos municipales, Oficina Nacional de Estadística (ONE), División Político Administrativa 2022 (unión de sus barrios y parajes). Puntos de barrios y poblados: © colaboradores de OpenStreetMap (ODbL)."
s = json.dumps(RD, ensure_ascii=False, separators=(",", ":")); open(R + "/geo_rd.json", "w", encoding="utf-8").write(s)
print("municipios", sum(1 for o in out if not o.get("dm")), "distritos municipales añadidos", [o["n"] + " (" + o["p"] + ")" for o in out if o.get("dm")], "geo_rd KB", len(s) // 1024)
print("municipios de Catastro sin resolver:", sinres)
