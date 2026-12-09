"""
Suma a geo_sectores.json (aprox) las coincidencias limpias de Overture Maps para sectores, subsectores y parajes
de Catastro que no tenían ubicación. Entrada: overture_hits.json (cruce hecho aparte contra las capas «places» y
«divisions» de Overture). Solo entra una coincidencia si: el nombre es el mismo tras quitar el tipo (Res., Urb., Bo.…),
no es un nombre genérico de una palabra, y el punto cae dentro del municipio que dice Catastro.

Uso: python herramientas/geo_sectores_overture.py overture_hits.json
"""
import json, re, sys, unicodedata, collections, os
from shapely.geometry import Polygon, Point
from shapely.ops import unary_union
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H = json.load(open(sys.argv[1])); G = json.load(open(R + "/geo_sectores.json")); RD = json.load(open(R + "/geo_rd.json"))
def sin(s): return unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
def cl(n):
    s = re.sub(r"[^a-z0-9]+", " ", re.sub(r"\(.*?\)", " ", sin(n)))
    s = re.sub(r"\b(sector|ensanche|ens|urbanizacion|urb|residencial|res|barrio|bo|reparto|rpto|los|las|el|la|de|del)\b", " ", s)
    return " ".join(s.split())
GEN = {"centro", "norte", "sur", "este", "oeste", "progreso", "nuevo", "pueblo", "invi", "esperanza", "libertad", "union", "paraiso"}
def pol(rs):
    ps = [Polygon(r) for r in rs if len(r) >= 4]; return unary_union([q if q.is_valid else q.buffer(0) for q in ps])
MU = [(m["n"], m["p"], pol(m["r"])) for m in RD["mun"]]
def tk(n): return {t for t in re.sub(r"[^a-z0-9]+", " ", sin(n)).split() if len(t) > 2 and t not in ("del", "las", "los")}
def munde(n, p):
    A = tk(n)
    for nn, pp, g in MU:
        if pp == p and A and tk(nn) and (A <= tk(nn) or tk(nn) <= A): return g
AP = G["aprox"]
for p in AP: AP[p] = {k: v for k, v in AP[p].items() if not str(v[4]).startswith("Overture")}
st = collections.Counter(); add = []
for p, D in H.items():
    for key, v in D.items():
        cat, nom, mun, sec = key.split("|", 3); lon, lat, gr, name, src, sub, typ = v
        k2 = "S|" + nom + "|" + mun if cat == "S" else sec + "|" + nom
        if k2 in AP.get(p, {}): st["ya ubicado"] += 1; continue
        a, b = cl(nom), cl(name); g = munde(mun, p)
        if gr != 1 or sub == "county" or not a or a != b: st["nombre distinto"] += 1; continue
        if a in GEN or (len(a.split()) == 1 and len(a) < 6): st["nombre genérico"] += 1; continue
        if g is None or not g.buffer(0.003).contains(Point(lon, lat)): st["fuera del municipio"] += 1; continue
        AP.setdefault(p, {})[k2] = [lon, lat, "barrio o lugar", name, "Overture Maps" + (" (OpenStreetMap)" if "OpenStreetMap" in src else " (Meta)"), 1]
        st["incorporado"] += 1; add.append(f"{p} | {mun} | {nom} -> {name}")
G.setdefault("fuentes", {})["overture"] = "Overture Maps Foundation, capas de lugares y divisiones (licencias CDLA-Permissive 2.0 y ODbL)"
json.dump(G, open(R + "/geo_sectores.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(dict(st)); print("\n".join(add))
