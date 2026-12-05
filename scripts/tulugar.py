"""
Robot INMOBILIARIO de Ámbar: mercado de vivienda de la República Dominicana según TuLugar (https://tulugar.com).

TuLugar publica, para el país, cada ciudad y cada barrio, el precio mediano de oferta por m² de los apartamentos
en venta («Índice TuLugar»), el precio mediano de venta, el alquiler mediano y el inventario de anuncios activos,
más el alquiler de corto plazo (tipo Airbnb). Son precios de OFERTA de anuncios activos, no de cierre.
Metodología: https://tulugar.com/en/market/republica-dominicana/methodology — TuLugar permite citar sus datos con
crédito y enlace a la página de origen; Ámbar los muestra siempre con ese enlace.

Lee solo rutas que el robots.txt de TuLugar permite (/api/market-data y las páginas /en/market/…), una vez al día y
con pausas entre consultas. Arma:
  · series mensuales (cierres de mes publicados por TuLugar) por lugar, tipo de propiedad y alquiler corto plazo;
  · la foto del día (ciudades, barrios, tipos) y un historial propio de fotos diarias.
Sale data/out/inmob.json.gz; el robot de viviendas lo une a la sección VIV.
Uso: python scripts/tulugar.py [--no-subir] [--forzar]
"""
import csv, datetime, gzip, io, json, os, re, sys, time
import requests
from bs4 import BeautifulSoup

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
B = "https://tulugar.com"
PAIS = "republica-dominicana"
MKT = f"{B}/en/market/{PAIS}"
API = f"{B}/api/market-data?country={PAIS}"
MIN_BARRIO = 50          # barrios con menos anuncios no se publican como serie (mediana poco representativa)
RD = datetime.timezone(datetime.timedelta(hours=-4))

S = requests.Session(); S.headers.update(UA)

def pedir(u):
    time.sleep(1.2)
    r = S.get(u, timeout=60); r.raise_for_status(); return r.text

def num(t):
    t = (t or "").strip().replace(",", "").replace("$", "")
    if not t or t in ("—", "-", "no data"): return None
    m = re.match(r"^(-?[\d.]+)\s*([KkMm]?)", t)
    if not m: return None
    v = float(m.group(1)) * {"": 1, "k": 1e3, "m": 1e6}[m.group(2).lower()]
    return v

def tabla(soup, cab):
    """Filas de la tabla cuyo encabezado empieza con `cab` (texto) → lista de (celdas, href del primer enlace)."""
    for t in soup.find_all("table"):
        h = [" ".join(c.get_text().split()) for c in t.find_all("th")]
        if h and " ".join(h).lower().startswith(cab.lower()):
            out = []
            for tr in t.find_all("tr"):
                td = tr.find_all("td")
                if not td: continue
                a = tr.find("a", href=True)
                out.append(([" ".join(c.get_text(" ").split()) for c in td], a["href"] if a else None))
            return h, out
    return None, []

def lugares(html, base):
    """Tabla «# | City / Neighborhood | Listings | Apt. sale | $/m² | MoM | YoY | Apt. rent»."""
    h, F = tabla(BeautifulSoup(html, "html.parser"), "#")
    L = []
    for c, href in F:
        if len(c) < 8: continue
        n = re.sub(r"\s*View\s*→$", "", c[1]).strip()
        slug = href.rstrip("/").rsplit("/", 1)[-1] if href and href.startswith(base) else None
        L.append({"n": n, "slug": slug, "anun": num(c[2]), "venta": num(c[3]), "m2": num(c[4]), "alq": num(c[7])})
    return L

def tipos(html):
    soup = BeautifulSoup(html, "html.parser")
    T = []
    _, F = tabla(soup, "Type")
    for c, _h in F:
        T.append({"n": re.sub(r"\s*View\s*→$", "", c[0]).strip(), "anun": num(re.sub(r"\s*\d+%$", "", c[1])), "venta": num(c[2]), "m2": num(c[3])})
    D = {}
    for k in ("Apartments", "Houses"):
        _, F = tabla(soup, k)
        D[k] = [{"n": c[0], "anun": num(c[1]), "venta": num(c[2]), "m2": num(c[3])} for c, _h in F]
    return T, D

def csvq(q):
    try: t = pedir(f"{API}&{q}")
    except Exception as e: print("  CSV falló", q, type(e).__name__); return []
    return [r for r in csv.DictReader(io.StringIO(t))]

def f(r, k):
    try: return float(r[k]) if r.get(k) not in (None, "") else None
    except ValueError: return None

def main():
    subir = "--no-subir" not in sys.argv
    hoy = datetime.datetime.now(RD).strftime("%Y-%m-%d")
    os.makedirs("data/out", exist_ok=True)
    prev = {}
    if subir:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import supa
        if supa.bajar_archivo("inmob.json.gz", "data/inmob_prev.json.gz"):
            try: prev = json.loads(gzip.decompress(open("data/inmob_prev.json.gz", "rb").read()))
            except Exception: prev = {}
        if prev.get("foto", {}).get("fecha") == hoy and "--forzar" not in sys.argv:
            print("TuLugar: la foto de hoy ya está tomada"); return

    # 1) foto del día: país, ciudades y barrios
    hp = pedir(MKT)
    ciudades = lugares(hp, f"/en/market/{PAIS}/")
    T, DORM = tipos(hp)
    barrios = []
    for c in ciudades:
        if not c["slug"]: continue
        try: hc = pedir(f"{MKT}/{c['slug']}")
        except Exception as e: print("  ciudad falló", c["slug"], type(e).__name__); continue
        for b in lugares(hc, f"/en/market/{PAIS}/{c['slug']}/"):
            b["ciudad"] = c["n"]; b["cslug"] = c["slug"]; barrios.append(b)
    soup = BeautifulSoup(hp, "html.parser")
    pais = {}
    for sc in soup.find_all("script", type="application/ld+json"):
        try: j = json.loads(sc.string or "")
        except Exception: continue
        if j.get("@type") == "Dataset":
            for v in j.get("variableMeasured", []):
                pais[v.get("name")] = v.get("value")
            pais["cobertura"] = j.get("temporalCoverage"); pais["modificado"] = j.get("dateModified")
    print(f"Foto {hoy}: {len(ciudades)} ciudades, {len(barrios)} barrios ·", {k: pais.get(k) for k in ('activeListings', 'medianSalePriceUSD', 'medianMonthlyRentUSD')})

    # 2) series mensuales publicadas (cierres de mes)
    sitios = [("pais", "República Dominicana", "", 0, MKT)]
    sitios += [(c["slug"], c["n"], f"city={c['slug']}", 1, f"{MKT}/{c['slug']}") for c in ciudades if c["slug"]]
    sitios += [(f"{b['cslug']}~{b['slug']}", f"{b['n']} ({b['ciudad']})", f"city={b['cslug']}&neighborhood={b['slug']}", 2, f"{MKT}/{b['cslug']}/{b['slug']}")
               for b in barrios if b["slug"] and (b["anun"] or 0) >= MIN_BARRIO and b["m2"]]
    VENTA, STR = {}, {}
    for sid, n, q, lv, url in sitios:
        VENTA[sid] = (n, lv, url, csvq((q + "&" if q else "") + "dataset=sale"))
        if lv < 2: STR[sid] = (n, lv, url, csvq((q + "&" if q else "") + "dataset=str"))
    TIPOS = csvq("dataset=types")

    def grupo(gid, nom, u, col, fuente_dic, meds=("niv", "pop"), nota=None, defs=("pais",)):
        P = sorted({r["month"][:7] for _, _, _, R in fuente_dic.values() for r in R if f(r, col) is not None})
        if not P: return None
        Ss = []
        for sid, (n, lv, url, R) in fuente_dic.items():
            d = {r["month"][:7]: f(r, col) for r in R}
            v = [d.get(p) for p in P]
            if any(x is not None for x in v):
                Ss.append({"id": f"inm_{gid}_{re.sub(r'[^a-z0-9]+', '_', sid)}", "n": n, "u": u, "lv": lv, "p": P, "v": v, "url": url})
        if not Ss: return None
        g = {"id": f"inm_{gid}", "n": nom, "f": "m", "series": Ss, "meds": list(meds), "dm": "niv",
             "def": [s["id"] for s in Ss if s["lv"] == 0][:1] or [Ss[0]["id"]],
             "fte": "TuLugar · precios de oferta de anuncios activos", "url": f"{MKT}/methodology"}
        if nota: g["nota"] = nota
        return g
    NOTA = "Precios de oferta (anuncios activos), no de cierre. Cada mes es la mediana del cierre mensual publicado por TuLugar; un mes necesita al menos 15 días de datos."
    G = [grupo("m2", "Índice TuLugar: precio de oferta por m² de apartamentos (USD)", "USD/m²", "median_apartment_ppsqm_usd", VENTA, nota=NOTA),
         grupo("venta", "Precio mediano de oferta en venta, todas las propiedades (USD)", "USD", "median_sale_price_usd", VENTA, nota=NOTA),
         grupo("alq", "Alquiler mediano mensual de oferta (USD)", "USD", "median_rent_price_usd", VENTA, nota=NOTA),
         grupo("anun", "Anuncios activos al cierre del mes", "anuncios", "active_listings_eom", VENTA, meds=("niv", "pop")),
         grupo("adr", "Alquiler corto plazo: tarifa diaria mediana (USD)", "USD", "median_daily_rate_usd", STR, nota="Propiedades completas en plataformas de alquiler corto plazo (tipo Airbnb), según TuLugar."),
         grupo("ocu", "Alquiler corto plazo: ocupación mediana (%)", "%", "median_occupancy_pct", STR, meds=("niv",)),
         grupo("ing", "Alquiler corto plazo: ingreso mensual mediano (USD)", "USD", "median_monthly_revenue_usd", STR)]
    # por tipo de propiedad y habitaciones (país)
    TN = {"apartment": "Apartamentos", "house": "Casas", "land": "Solares", "commercial": "Comercial", "residential": "Residencial (aptos. y casas)"}
    BN = {"": "todos", "studio": "estudio", "1br": "1 hab.", "2br": "2 hab.", "3br": "3 hab.", "4br": "4 hab.", "5plus": "5+ hab."}
    def gtipo(gid, nom, u, lt, col):
        D = {}
        for r in TIPOS:
            if r["listing_type"] != lt: continue
            k = r["property_type"] + "_" + (r["bedroom_bucket"] or "todos")
            n = TN.get(r["property_type"], r["property_type"]) + " · " + BN.get(r["bedroom_bucket"], r["bedroom_bucket"])
            D.setdefault(k, (n, 0 if not r["bedroom_bucket"] else 1, f"{MKT}#by-type", []))[3].append(r)
        D = dict(sorted(D.items(), key=lambda kv: (kv[0].split("_")[0] != "apartment", kv[1][1], kv[0])))
        g = grupo(gid, nom, u, col, D, nota=NOTA)
        if g: g["def"] = [s["id"] for s in g["series"] if s["lv"] == 0][:3]
        return g
    G += [gtipo("tm2", "Precio de oferta por m² por tipo y habitaciones (USD)", "USD/m²", "sale", "median_ppsqm_usd"),
          gtipo("tventa", "Precio mediano de oferta por tipo y habitaciones (USD)", "USD", "sale", "median_price_usd"),
          gtipo("talq", "Alquiler mediano por tipo y habitaciones (USD/mes)", "USD", "rent", "median_price_usd")]
    G = [g for g in G if g]
    for g in G: print(" ", g["id"], len(g["series"]), "series ·", g["series"][0]["p"][0], "→", g["series"][0]["p"][-1])

    # 3) historial propio de fotos diarias (para ir armando una serie diaria)
    H = prev.get("hist", {})
    H[hoy] = {"pais": [pais.get("TuLugar Price Index"), pais.get("medianSalePriceUSD"), pais.get("medianMonthlyRentUSD"), pais.get("activeListings")]}
    for c in ciudades:
        if c["slug"]: H[hoy][c["slug"]] = [c["m2"], c["venta"], c["alq"], c["anun"]]
    for b in barrios:
        if b["slug"] and b["m2"]: H[hoy][b["cslug"] + "~" + b["slug"]] = [b["m2"], b["venta"], b["alq"], b["anun"]]
    out = {"fuente": "TuLugar · mercado inmobiliario de la República Dominicana (precios de oferta)",
           "url": MKT, "metodologia": f"{MKT}/methodology",
           "actualizado": datetime.datetime.now(RD).strftime("%Y-%m-%d %H:%M"), "grupos": G,
           "foto": {"fecha": hoy, "pais": pais, "ciudades": ciudades, "barrios": barrios, "tipos": T, "dorm": DORM},
           "hist": dict(sorted(H.items())[-800:])}
    raw = json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode()
    open("data/out/inmob.json.gz", "wb").write(gzip.compress(raw, 9))
    print("inmob.json", len(raw) // 1024, "KB")
    if subir:
        supa.subir_archivo("data/out/inmob.json.gz", "inmob.json.gz")
        print("Subido inmob.json.gz")

if __name__ == "__main__":
    main()
