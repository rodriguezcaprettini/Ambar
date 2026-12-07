"""
Licencias de construcción emitidas por el Ministerio de Vivienda y Edificaciones (MIVHED), datos abiertos:
https://datos.gob.do/dataset/licencias-emitidas  (una fila por licencia: fecha, provincia, municipio,
barrio o sector, tipología, metros cuadrados e «inversión total»).

Devuelve grupos de series mensuales para la sección VIV (lo llama viviendas.py) y un resumen por barrio
para cruzarlo con los sectores de Catastro.

No se publica la columna «inversión total»: en todo el archivo es metros cuadrados × una tarifa fija
(61,600 o 57,200 pesos por m²), no una inversión declarada distinta en cada obra.

Prueba: python scripts/licencias.py [archivo.csv]
"""
import collections, csv, io, json, re, sys, unicodedata
import requests

UA = {"User-Agent": "Mozilla/5.0 (Ambar; +https://rodriguezcaprettini.github.io/Ambar/)"}
FICHA = "https://datos.gob.do/dataset/licencias-emitidas"
API = "https://datos.gob.do/api/3/action/package_show?id=licencias-emitidas"
FTE = "Ministerio de Vivienda y Edificaciones (MIVHED) · datos abiertos (datos.gob.do) · Licencias emitidas"
PROV = ["Azua", "Bahoruco", "Barahona", "Dajabón", "Distrito Nacional", "Duarte", "El Seibo", "Elías Piña", "Espaillat",
        "Hato Mayor", "Hermanas Mirabal", "Independencia", "La Altagracia", "La Romana", "La Vega",
        "María Trinidad Sánchez", "Monseñor Nouel", "Monte Cristi", "Monte Plata", "Pedernales", "Peravia",
        "Puerto Plata", "Samaná", "San Cristóbal", "San José de Ocoa", "San Juan", "San Pedro de Macorís",
        "Santiago", "Santiago Rodríguez", "Santo Domingo", "Sánchez Ramírez", "Valverde"]
# tipologías escritas de varias formas en el archivo → un solo nombre
TIPO = {"estaciones de combustible": "Estación de combustible", "centro de salud": "Centros de salud", "depositos": "Depósitos",
        "albergue": "Albergues", "almacen": "Almacenes", "combinados (comercial y vivienda)": "Combinados",
        "(en blanco)": "Sin tipología"}


def sin(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


PK = {sin(p): p for p in PROV}


def titulo(s):
    """«SANTO DOMINGO DE GUZMÁN» → «Santo Domingo de Guzmán»."""
    P = re.sub(r"\s+", " ", str(s or "").strip()).lower().split(" ")
    return " ".join(w if i and w in ("de", "del", "la", "las", "los", "el", "y", "en") else w[:1].upper() + w[1:] for i, w in enumerate(P))


def num(v):
    try: return float(str(v).replace(",", "").strip() or 0)
    except ValueError: return 0.0


def descargar():
    S = requests.Session(); S.headers.update(UA)
    R = S.get(API, timeout=90).json()["result"]["resources"]
    u = next((r["url"] for r in R if (r.get("format") or "").upper() == "CSV"), None)
    if not u: raise RuntimeError("Licencias: el conjunto no trae un CSV")
    return S.get(u, timeout=120).content, u, R


def leer(b):
    t = None
    for enc in ("utf-8-sig", "latin-1"):
        try: t = b.decode(enc); break
        except UnicodeDecodeError: pass
    F = list(csv.reader(io.StringIO(t)))
    H = [sin(c) for c in F[0]]
    col = lambda *n: next(i for i, c in enumerate(H) if any(x in c for x in n))
    cf, cp, cm, cb, ct, ca = col("fecha"), col("provincia"), col("municipio"), col("barrio", "sector"), col("tipolog"), col("metros")
    L = []
    for r in F[1:]:
        if len(r) <= max(cf, cp, cm, cb, ct, ca): continue
        f = r[cf].strip()
        if not re.fullmatch(r"20\d\d-\d\d-\d\d", f): continue
        p = PK.get(sin(r[cp]))
        if not p: continue
        tp = sin(r[ct]); tp = TIPO.get(tp) or titulo(r[ct])
        L.append({"f": f, "p": p, "m": titulo(r[cm]), "b": titulo(r[cb]), "t": tp, "a": num(r[ca])})
    if len(L) < 1000: raise RuntimeError(f"Licencias: solo {len(L)} filas válidas")
    return L


def meses(a, z):
    y, m = int(a[:4]), int(a[5:7]); P = []
    while f"{y}-{m:02d}" <= z:
        P.append(f"{y}-{m:02d}"); m += 1
        if m > 12: y, m = y + 1, 1
    return P


def clave(s): return re.sub(r"[^a-z0-9]+", "_", sin(s)).strip("_")


def grupos(b=None):
    u = rec = None
    if b is None: b, u, rec = descargar()
    L = leer(b)
    P = meses(min(x["f"] for x in L)[:7], max(x["f"] for x in L)[:7])
    ix = {p: i for i, p in enumerate(P)}
    sin_area = sum(1 for x in L if not x["a"] > 0)
    nota = (f"Una licencia por fila del archivo del MIVHED, contada en el mes de su fecha de emisión ({P[0]} a {P[-1]}). "
            f"{sin_area:,} licencias vienen con cero metros cuadrados: cuentan como licencia y no suman área. "
            "No se publica la «inversión total» del archivo porque es el área multiplicada por una tarifa fija "
            "(61,600 o 57,200 pesos por m²), no un monto distinto de cada obra.")

    def serie(clv, filas, que):
        v = [0.0] * len(P)
        for x in filas: v[ix[x["f"][:7]]] += 1 if que == "n" else x["a"]
        return [round(a) if que == "n" else round(a, 1) for a in v]

    G = []
    for dim, dn, campo in (("", "provincia", "p"), ("t", "tipología", "t")):
        cnt = collections.Counter(x[campo] for x in L)
        orden = [k for k, _ in cnt.most_common()]
        for que, qn, un in (("n", "Licencias de construcción emitidas", "licencias"), ("m2", "Metros cuadrados licenciados", "m²")):
            gid = f"lic_{dim}{que}"
            S = [{"id": gid + "_tot", "n": "Total nacional", "u": un, "lv": 0, "p": P, "v": serie("tot", L, que)}]
            for k in orden:
                S.append({"id": gid + "_" + clave(k), "n": k, "u": un, "lv": 1, "p": P, "v": serie(k, [x for x in L if x[campo] == k], que)})
            G.append({"id": gid, "n": f"{qn}, por {dn} (mensual)", "f": "m", "series": S, "meds": ["niv", "s12", "yoy", "ytd"],
                      "dm": "s12", "def": [gid + "_tot"], "fte": FTE, "url": FICHA, "nota": nota})
    # resumen por barrio o sector (para cruzarlo con los sectores de Catastro)
    B = collections.defaultdict(lambda: {"n": 0, "a": 0.0, "u": "", "y": collections.defaultdict(lambda: [0, 0.0]), "t": collections.Counter()})
    for x in L:
        if not x["b"]: continue
        o = B[(x["p"], x["m"], x["b"])]
        o["n"] += 1; o["a"] += x["a"]; o["u"] = max(o["u"], x["f"]); o["t"][x["t"]] += 1
        y = o["y"][x["f"][:4]]; y[0] += 1; y[1] += x["a"]
    SEC = [[p, m, b, o["n"], round(o["a"]), o["u"], {y: [v[0], round(v[1])] for y, v in sorted(o["y"].items())}, o["t"].most_common(1)[0][0]]
           for (p, m, b), o in sorted(B.items())]
    A = [{"g": "Licencias de construcción · MIVHED (datos abiertos)", "t": "Ficha del conjunto «Licencias emitidas» en datos.gob.do", "p": "", "u": FICHA, "x": "web"}]
    for r in rec or []:
        A.append({"g": "Licencias de construcción · MIVHED (datos abiertos)", "t": r.get("name") or "Licencias emitidas", "p": "", "u": r["url"],
                  "x": (r.get("format") or "").lower().strip(". ") or "archivo"})
    return G, SEC, A, {"desde": P[0], "hasta": P[-1], "licencias": len(L), "ultima": max(x["f"] for x in L), "url": u}


if __name__ == "__main__":
    G, SEC, A, I = grupos(open(sys.argv[1], "rb").read() if len(sys.argv) > 1 else None)
    print(I, len(SEC), "barrios")
    for g in G: print(g["id"], g["n"], len(g["series"]), [(s["n"], s["v"][-3:]) for s in g["series"][:3]])
    print(SEC[:2]); print(len(json.dumps([G, SEC])) // 1024, "KB")
