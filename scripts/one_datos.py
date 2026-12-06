"""
Robot ONE de Ámbar: conjuntos de datos abiertos de la Oficina Nacional de Estadística (ONE) publicados en
datos.gob.do (portal CKAN del Estado). Los archivos se bajan del servidor de descargas de la ONE
(descargas.one.gob.do), que es el enlace oficial de cada conjunto en el portal.

· Como script arma data/out/one.json (MACRO · Estadísticas ONE): población, pobreza, servicios básicos,
  analfabetismo, matrícula, nacimientos, homicidios, choques mortales, áreas protegidas, incendios forestales
  y elecciones presidenciales.
· Como módulo entrega grupos para otros robots: generación eléctrica (Sector real), llegada de pasajeros
  (Turismo) y afiliados a la seguridad social (Pensiones).

Como máximo cada 12 horas pregunta al portal la fecha de modificación de cada conjunto y solo vuelve a bajar los que cambiaron.
Las tablas leídas se guardan en estado/one_cache.json para que los demás robots del mismo trabajo no repitan descargas.
Uso: python scripts/one_datos.py [--no-subir] [--forzar]
"""
import datetime, gzip, hashlib, io, json, os, re, sys, time, unicodedata, urllib.parse
import requests, openpyxl

OUT = "data/out/one.json"
CACHE = "data/one_cache.json"
API = "https://datos.gob.do/api/3/action/"
PORTAL = "https://datos.gob.do/dataset/"
UA = {"User-Agent": "Mozilla/5.0 (Ambar; +https://rodriguezcaprettini.github.io/Ambar/)"}
FTE = "Oficina Nacional de Estadística (ONE) · datos abiertos (datos.gob.do)"
VER = 1
# clave interna -> nombre del conjunto en datos.gob.do
CONJ = {
    "serv": "indicadores-de-acceso-a-servicios-basicos-como-electricidad-y-saneamiento-2024",
    "choq": "distribucion-absoluta-y-porcentual-de-choques-mortales-por-ano-segun-vehiculos-2007-202",
    "sdss": "poblacion-afiliada-al-sistema-dominicano-de-seguridad-social-sdss-2003-2025",
    "analf": "tasa-de-analfabetismo-de-la-poblacion-de-15-anos-y-mas-2000-2025",
    "homi": "numero-de-homicidios-ocurridos-y-registrados-por-ano-y-sexo-2007-2025",
    "pob": "estimaciones-y-proyecciones-de-la-poblacion-total-segun-sexo-y-grupos-quinquenales-de-edad-1950-2050",
    "nac": "nacimientos-registrados-por-ano-de-registro-segun-provincia-de-registro",
    "matr": "cantidad-de-estudiantes-matriculados-a-inicio-del-ano-escolar-por-sexo-segun-nivel-y-grado",
    "elec": "numero-de-votos-validos-obtenidos-en-las-elecciones-presidenciales-por-partido-politico-y-alianza",
    "pas": "llegada-de-pasajeros-via-aerea",
    "ener": "generacion-de-energi-a-en-republica-dominicana",
    "areas": "areas-protegidas-en-republica-dominicana",
    "inc": "superficie-afectada-por-incendios-forestales",
    "pobr": "tasa-de-pobreza-monetaria-general-y-extrema-por-regiones-de-desarrollo",
}
# enlace directo al Excel de cada conjunto (el último conocido), por si el portal no responde y no hay copia guardada
RESPALDO = {
    "serv": "https://descargas.one.gob.do/download/OGTIC/Indicadores_de_Acceso_a_Servicios_Basicos_como_Electricidad_y_Saneamiento_2025.xlsx",
    "choq": "https://descargas.one.gob.do/download/OGTIC/Distribuccion_Absoluta_y_Porcencutal_de_los_Choques_Registrados_que_Causaron_Muertes_por_Ano_segun_Vehiculos_Involucrados_2007_2025.xlsx",
    "sdss": "https://descargas.one.gob.do/download/OGTIC/Poblacion_Afiliada_al_Sistema_Dominicano_de_Seguridad_Social_SDSS_2003_2025.xlsx",
    "analf": "https://descargas.one.gob.do/download/OGTIC/Tasa_de_Analfabetismo_de_la_Poblacion_de_15_anos_y_mas_2000_2025.xlsx",
    "homi": "https://descargas.one.gob.do/download/OGTIC/Numero_de_Homicidios_Ocurridos_y_Registrados_por_Ano_y_Sexo_2009_2025.xlsx",
    "pob": "https://descargas.one.gob.do/download/OGTIC/Estimaciones_y_Proyecciones_de_la_Poblacion_Total_segun_Sexo_y_Grupos_Quinquenales_de_Edad_1950_2100.xlsx",
    "nac": "https://descargas.one.gob.do/download/OGTIC/Nacimiento_Registrados_por_Ano_de_Registro_segun_Provincia_de_Registro_2001_2025.xlsx",
    "matr": "https://descargas.one.gob.do/download/OGTIC/Cantidad_de_Estudiantes_Matriculados_a_Inicio_del_Ano_Escolar_por_Sexo_segun_Nivel_y_Grado_2009_2025.xlsx",
    "elec": "https://descargas.one.gob.do/download/OGTIC/Numero_de_Votos_Validos_Obtenidos_en_las_Elecciones_Presidenciales_por_Partido_Politico_y_Alianza_segun_Provincia_y_Exterior_ONE_2016_2020_y_2024.xlsx",
    "pas": "https://descargas.one.gob.do/download/OGTIC/Llegada_de_Pasajeros_Vía_Aérea_por_Año_y_Sexo_1999-2025.xlsx",
    "ener": "https://descargas.one.gob.do/download/OGTIC/Generación_de_Energía_en_República_Dominicana_2001-2025.xlsx",
    "areas": "https://descargas.one.gob.do/download/OGTIC/Areas_Protegidas_en_Republica_Dominicana_2007-2024.xlsx",
    "inc": "https://descargas.one.gob.do/download/OGTIC/Superficie_Afectada_por_Incendios_Forestales_1972-2024.xlsx",
    "pobr": "https://descargas.one.gob.do/download/OGTIC/Tasa_de_Pobreza_Monetaria_General_y_Extrema_por_Regiones_de_Desarrollo_2000-2024.xlsx",
}
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
_T = None


def sin(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def limpio(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()


def num(v):
    if v is None: return None
    if isinstance(v, (int, float)): return float(v)
    t = str(v).strip().replace(",", "")
    if t in ("", "-"): return None
    try: return float(t)
    except ValueError: return None


def url_ok(u):
    p = urllib.parse.urlsplit(u)
    return urllib.parse.urlunsplit((p.scheme, p.netloc, urllib.parse.quote(urllib.parse.unquote(p.path)), p.query, p.fragment))


def pedir(u, **kw):
    """GET con tres intentos: el portal responde a veces con 502 o se demora."""
    for i in range(3):
        try:
            r = requests.get(u, headers=UA, timeout=90, **kw)
            if r.status_code < 500: r.raise_for_status(); return r
            err = f"HTTP {r.status_code}"
        except requests.RequestException as e:
            err = e
            if getattr(e, "response", None) is not None and e.response.status_code < 500: raise
        if i < 2: time.sleep(4 * (i + 1))
    raise RuntimeError(err)


def leer_excel(u):
    b = pedir(url_ok(u))
    wb = openpyxl.load_workbook(io.BytesIO(b.content), read_only=True, data_only=True)
    return [[c if isinstance(c, (int, float)) or c is None else str(c) for c in row] for row in wb.worksheets[0].iter_rows(values_only=True)
            if any(c not in (None, "") for c in row)]


def _supa():
    if "--no-subir" in sys.argv or not os.environ.get("SUPABASE_URL"): return None
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import supa
    return supa


def tablas():
    """{clave: {"mod", "titulo", "url", "archivos", "filas"}} con caché en el trabajo y en estado/one_cache.json."""
    global _T
    if _T is not None: return _T
    if os.path.exists(CACHE) and time.time() - os.path.getmtime(CACHE) < 3 * 3600 and "--forzar" not in sys.argv:
        _T = json.load(open(CACHE, encoding="utf-8"))
        if _T.get("_v") == VER: return _T
    supa, prev = _supa(), {}
    if supa and supa.bajar_archivo("estado/one_cache.json", CACHE):
        try: prev = json.load(open(CACHE, encoding="utf-8"))
        except Exception: prev = {}
    if prev.get("_v") != VER: prev = {}
    # el portal se consulta como máximo cada 12 horas (los conjuntos de la ONE cambian pocas veces al año)
    if prev and time.time() - prev.get("_chk", 0) < 12 * 3600 and all(k in prev for k in CONJ) and "--forzar" not in sys.argv:
        print("ONE: revisado hace menos de 12 horas; se usa la copia guardada")
        _T = prev
        return _T
    T = {"_v": VER, "_chk": time.time()}
    for k, nom in CONJ.items():
        try:
            P = pedir(API + "package_show", params={"id": nom}).json()["result"]
        except Exception as e:
            if k in prev:
                print(f"{k}: el portal no respondió ({e}); se usa la copia guardada"); T[k] = prev[k]; continue
            print(f"{k}: el portal no respondió ({e}); se baja el Excel por el enlace conocido")
            try:
                T[k] = {"mod": None, "titulo": nom.replace("-", " ").capitalize(), "url": RESPALDO[k], "pagina": PORTAL + nom,
                        "archivos": [{"f": "XLSX", "u": RESPALDO[k]}], "filas": leer_excel(RESPALDO[k])}
            except Exception as e2: print(f"{k}: tampoco se pudo bajar el Excel ({e2})")
            continue
        res = P.get("resources", [])
        x = next((q for q in res if (q.get("format") or "").upper() == "XLSX"), None)
        A = [{"f": (q.get("format") or "").upper(), "u": q.get("url")} for q in res if q.get("url")]
        if not x:
            print(f"{k}: el conjunto no tiene Excel")
            if k in prev: T[k] = prev[k]
            continue
        if k in prev and prev[k].get("mod") == P.get("metadata_modified") and prev[k].get("url") == x["url"] and "--forzar" not in sys.argv:
            T[k] = prev[k]; continue
        try:
            F = leer_excel(x["url"])
            T[k] = {"mod": P.get("metadata_modified"), "titulo": limpio(P.get("title")), "url": x["url"], "pagina": PORTAL + nom, "archivos": A, "filas": F}
            print(f"{k}: bajado ({len(F)} filas, modificado {P.get('metadata_modified', '')[:10]})")
        except Exception as e:
            print(f"{k}: no se pudo bajar el Excel ({e})")
            if k in prev: T[k] = prev[k]
    os.makedirs("data", exist_ok=True)
    json.dump(T, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    if supa:
        try: supa.subir_archivo(CACHE, "estado/one_cache.json")
        except SystemExit as e: print("No se pudo guardar la caché de la ONE:", e)
    _T = T
    return T


def huella(claves):
    """Firma de los conjuntos usados por otro robot: cambia cuando la ONE modifica alguno."""
    T = tablas()
    return hashlib.sha1(json.dumps([VER] + [[k, T.get(k, {}).get("mod"), T.get(k, {}).get("url")] for k in claves]).encode()).hexdigest()[:16]


# ---------------------------------------------------------------- utilidades de series
def serie(sid, n, u, lv, pts, dec=0):
    p = sorted(k for k, v in pts.items() if v is not None)
    if not p: return None
    return {"id": sid, "n": n, "u": u, "lv": lv, "p": p, "v": [round(pts[k], dec) if dec else round(pts[k]) for k in p]}


def grupo(gid, n, f, S, meds, k, nota="", dm="niv", defs=None):
    S, vistos = [s for s in S if s], set()
    if not S: return None
    for s in S:  # ids únicos dentro del grupo
        b, i = s["id"], 2
        while s["id"] in vistos: s["id"] = f"{b}_{i}"; i += 1
        vistos.add(s["id"])
    if defs: defs = [d for d in defs if d in vistos] or None
    T = tablas()
    return {"id": gid, "n": n, "f": f, "series": S, "meds": meds, "dm": dm, "def": defs or [S[0]["id"]],
            "fte": FTE + " · " + T[k]["titulo"], "url": T[k]["pagina"], **({"nota": nota} if nota else {})}


def filas(k):
    T = tablas()
    if k not in T: raise RuntimeError(f"{k}: sin datos")
    F = T[k]["filas"]
    return F[1:]


def anio(v):
    try:
        y = int(float(v))
        return y if 1900 <= y <= 2200 else None
    except (TypeError, ValueError):
        return None


def P(y): return f"{y:04d}-01"


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", sin(s)).strip("_")[:40]


# ---------------------------------------------------------------- población
def g_poblacion():
    tot, edad = {}, {}
    for r in filas("pob"):
        g, sx, v, y = limpio(r[0]), limpio(r[1]), num(r[2]), anio(r[3])
        if not (y and v is not None and sx): continue
        tot.setdefault(sx, {})[P(y)] = tot.get(sx, {}).get(P(y), 0) + v
        if sx == "Ambos sexos": edad.setdefault(re.sub(r"\s*-\s*", "-", g), {})[P(y)] = v
    hoy = datetime.date.today().year
    ult = max((int(p[:4]) for v in tot.values() for p in v if int(p[:4]) <= hoy), default=hoy)
    nota = f"Estimaciones y proyecciones de la ONE, cada cinco años; los años posteriores a {ult} son proyecciones. El total es la suma de los grupos de edad."
    G = [grupo("pob", "Población estimada y proyectada por sexo (anual)", "a",
               [serie("pob_t", "Población total", "personas", 0, tot.get("Ambos sexos", {})),
                serie("pob_h", "Hombres", "personas", 1, tot.get("Hombres", {})),
                serie("pob_m", "Mujeres", "personas", 1, tot.get("Mujeres", {}))], ["niv", "yoy"], "pob", nota)]
    G.append(grupo("pobedad", "Población por grupos de edad, ambos sexos (anual)", "a",
                   [serie("pobe_" + slug(g), g + (" años" if re.match(r"^\d", g) and "año" not in g else ""), "personas", 0, v) for g, v in edad.items()],
                   ["niv", "yoy"], "pob", nota))
    return [g for g in G if g]


def g_pobreza():
    R = {}
    for r in filas("pobr"):
        t, rg, v, y = limpio(r[0]), limpio(r[1]), num(r[2]), anio(r[3])
        if t and rg and v is not None and y: R.setdefault(t, {}).setdefault(rg, {})[P(y)] = v
    G = []
    for t, gid in (("Pobreza General", "pobg"), ("Pobreza Extrema", "pobx")):
        if t not in R: continue
        G.append(grupo(gid, f"Tasa de pobreza monetaria {'general' if gid == 'pobg' else 'extrema'} por región de desarrollo (%, anual)", "a",
                       [serie(f"{gid}_{slug(rg)}", rg, "%", 0, v, 1) for rg, v in R[t].items()], ["niv", "dif"], "pobr",
                       "La ONE publica la tasa por región de desarrollo; el archivo no trae el total nacional."))
    return [g for g in G if g]


def g_servicios():
    R = {}
    for r in filas("serv"):
        t, rg, v, y = limpio(r[0]), limpio(r[1]), num(r[2]), anio(r[4])
        if t and rg and v is not None and y: R.setdefault(t, {}).setdefault(rg, {})[P(y)] = v
    S = []
    for t, rr in R.items():
        for rg, v in rr.items(): S.append(serie(f"serv_{slug(t)}_{slug(rg)}", f"{t} · {rg}", "%", 0, v, 1))
    return [grupo("serv", "Hogares con acceso a electricidad y agua potable por región (%)", "a", S, ["niv"], "serv",
                  "Porcentaje de cobertura publicado por la ONE. El conjunto trae un solo año; la columna «cantidad de hogares» del archivo no se publica porque no indica si es población o muestra.")]


def g_analf():
    pts = {P(anio(r[1])): num(r[0]) for r in filas("analf") if anio(r[1])}
    return [grupo("analf", "Tasa de analfabetismo de la población de 15 años y más (%, anual)", "a",
                  [serie("analf_t", "Tasa de analfabetismo", "%", 0, pts, 1)], ["niv", "dif"], "analf")]


def g_matricula():
    """El archivo trae cuatro bloques de siete niveles por año escolar, sin decir a qué sector pertenece cada bloque.
    El primero es la suma de los otros tres (se verifica), así que solo se publica ese: el total del país."""
    por = {}
    for r in filas("matr"):
        n, v, a = limpio(r[0]), num(r[1]), limpio(r[2])
        m = re.match(r"^(\d{4})-(\d{4})$", a)
        if not (n and v is not None and m): continue
        por.setdefault(int(m.group(1)), []).append((n, v))
    R, malos, sin_tot = {}, [], set()
    for y, L in sorted(por.items()):
        if len(L) % 7 or len(L) < 14: malos.append((y, "estructura")); continue
        b = [L[i:i + 7] for i in range(0, len(L), 7)]
        for j in range(7):
            n, v = b[0][j]
            suma = sum(x[j][1] for x in b[1:])
            if abs(v - suma) > 0.5: malos.append((y, n, v, suma)); sin_tot.add(P(y)); continue
            R.setdefault("Inicial" if n.lower().startswith("inicial") else n, {})[P(y)] = v
    if malos: print("Matrícula: valores que no cuadran con la suma de los sectores:", malos)
    tot = {}
    for v in R.values():
        for p, x in v.items(): tot[p] = tot.get(p, 0) + x
    for p in sin_tot: tot.pop(p, None)
    nota = ("Cada punto es el año escolar que empieza ese año (2024 = año escolar 2024-2025). El archivo trae además tres desgloses por sector sin rotular; "
            "se usan solo para verificar el total del país, que debe ser su suma.")
    if malos: nota += " Se omiten los valores que no cuadran con esa suma: " + "; ".join(f"{m[1]} {m[0]}-{m[0] + 1}" for m in malos if len(m) == 4) + " (ese año no tiene total)."
    S = [serie("matr_t", "Total de estudiantes matriculados", "estudiantes", 0, tot)] + [serie(f"matr_{slug(n)}", n, "estudiantes", 1, v) for n, v in R.items()]
    return [grupo("matr", "Estudiantes matriculados al inicio del año escolar por nivel (total del país)", "a", S, ["niv", "yoy"], "matr", nota)]


def g_nacimientos():
    R = {}
    for r in filas("nac"):
        pr, v, y = limpio(r[0]), num(r[1]), anio(r[2])
        if pr and v is not None and y: R.setdefault(pr, {})[P(y)] = v
    tot = {}
    for v in R.values():
        for p, x in v.items(): tot[p] = tot.get(p, 0) + x
    S = [serie("nac_t", "Total del país", "nacimientos", 0, tot)] + [serie(f"nac_{slug(pr)}", pr, "nacimientos", 1, v) for pr, v in sorted(R.items())]
    nota = "Nacimientos inscritos en el registro civil en cada año, que pueden incluir declaraciones tardías. El total del país es la suma de las provincias."
    k = sorted(tot)
    if len(k) > 1 and tot[k[-1]] < tot[k[-2]] * 0.8:
        nota += (f" El total de {k[-1][:4]} es {(1 - tot[k[-1]] / tot[k[-2]]) * 100:.0f}% menor que el de {k[-2][:4]}; "
                 "la ONE no indica si ese año está completo, así que conviene tomarlo con cautela.")
    return [grupo("nac", "Nacimientos registrados por provincia de registro (anual)", "a", S, ["niv", "yoy"], "nac", nota)]


def g_homicidios():
    R = {}
    for r in filas("homi"):
        sx, v, m, y = limpio(r[0]).capitalize(), num(r[1]), sin(r[2]), anio(r[3])
        if not (sx and v is not None and y and m in MESES): continue
        R.setdefault(sx, {})[f"{y:04d}-{MESES.index(m) + 1:02d}"] = v
    tot = {}
    for v in R.values():
        for p, x in v.items(): tot[p] = tot.get(p, 0) + x
    return [grupo("homi", "Homicidios registrados por sexo de la víctima (mensual)", "m",
                  [serie("homi_t", "Total de homicidios", "homicidios", 0, tot), serie("homi_h", "Hombres", "homicidios", 1, R.get("Hombres", {})),
                   serie("homi_m", "Mujeres", "homicidios", 1, R.get("Mujeres", {}))], ["niv", "yoy"], "homi",
                  "Homicidios ocurridos y registrados. El total es la suma de hombres y mujeres.")]


def g_choques():
    R = {}
    for r in filas("choq"):
        c, v, y = limpio(r[0]), num(r[1]), anio(r[3])
        if c and v is not None and y: R.setdefault(c, {})[P(y)] = v
    def primero(c):
        c = re.sub(r"\s*/\s*ciclomotor y otros$", "", c)
        c = re.split(r"/|-otros$| y otros$", c)[0].strip()
        if c.lower().startswith("motocicleta"): return "Motocicleta, ciclomotor (passola)"
        return {"Automóvil": "Automóvil (carro)"}.get(c, c)
    tot, prim, orden = {}, {}, []
    for c, v in R.items():
        f = primero(c)
        if f not in prim: prim[f] = {}; orden.append(f)
        for p, x in v.items():
            tot[p] = tot.get(p, 0) + x; prim[f][p] = prim[f].get(p, 0) + x
    S = [serie("choq_t", "Total de choques mortales", "choques", 0, tot)]
    for f in orden:
        S.append(serie(f"choq_{slug(f)}", f, "choques", 1, prim[f]))
        for c, v in R.items():
            if primero(c) == f: S.append(serie(f"choq_{slug(c)}", c, "choques", 2, v))
    return [grupo("choq", "Choques que causaron muertes, por vehículos involucrados (anual)", "a", S, ["niv", "yoy"], "choq",
                  "Choques registrados que causaron al menos una muerte. El total y los subtotales por primer vehículo son sumas de las combinaciones publicadas.")]


# categorías y subcategorías de las áreas protegidas, en el orden en que la ONE las publica cada año
AREAS = [("Áreas de protección estricta", 0), ("Reservas científicas", 1), ("Santuarios de mamíferos marinos", 1), ("Reserva biológica", 1),
         ("Parques nacionales", 0), ("Parques nacionales (terrestres)", 1), ("Parques nacionales submarinos", 1),
         ("Monumentos naturales", 0), ("Monumentos naturales (subcategoría)", 1), ("Refugios de vida silvestre (bajo Monumentos naturales, según la ONE)", 1),
         ("Áreas de manejo de hábitat/especies", 0), ("Refugios de vida silvestre", 1), ("Santuario marino", 1),
         ("Reservas naturales", 0), ("Reservas forestales", 1),
         ("Paisajes protegidos", 0), ("Vía panorámica", 1), ("Áreas nacionales de recreo", 1), ("Corredor ecológico", 1)]


def g_areas():
    por = {}
    for r in filas("areas"):
        y = anio(r[4])
        if y and limpio(r[0]): por.setdefault(y, []).append(r)
    M = {0: {}, 1: {}, 2: {}}
    for y, L in sorted(por.items()):
        if len(L) != len(AREAS):
            print("Áreas protegidas: año", y, "con", len(L), "filas; se omite"); continue
        for (n, _), r in zip(AREAS, L):
            for j in range(3):
                v = num(r[1 + j])
                if v is not None: M[j].setdefault(n, {})[P(y)] = v
    nota = ("La ONE publica categorías y subcategorías en filas consecutivas; aquí se ordenan por su posición. "
            "Se corrigieron erratas de los nombres. El archivo no indica la unidad de superficie.")
    G = []
    for j, (gid, n, u, d) in enumerate([("areas_n", "Áreas protegidas: cantidad por categoría", "áreas", 0),
                                         ("areas_t", "Áreas protegidas: superficie terrestre por categoría", "superficie", 2),
                                         ("areas_m", "Áreas protegidas: superficie marina por categoría", "superficie", 2)]):
        G.append(grupo(gid, n + " (anual)", "a", [serie(f"{gid}_{i}", nm, u, lv, M[j].get(nm, {}), d) for i, (nm, lv) in enumerate(AREAS)],
                       ["niv", "yoy"], "areas", nota, defs=[f"{gid}_{i}" for i, (_, lv) in enumerate(AREAS) if lv == 0]))
    return [g for g in G if g]


def g_incendios():
    pts = {P(anio(r[2])): num(r[0]) for r in filas("inc") if anio(r[2])}
    return [grupo("inc", "Superficie afectada por incendios forestales (hectáreas, anual)", "a",
                  [serie("inc_t", "Superficie afectada", "hectáreas", 0, pts, 1)], ["niv", "yoy"], "inc")]


def partido(n):
    n = limpio(n)
    n = re.sub(r"\bliberación\b", "Liberación", n)
    return re.sub(r"\by Aliados$", "y aliados", n)


def g_elecciones():
    R, lug = {}, {}
    for r in filas("elec"):
        pa, pr, v, y = partido(r[0]), limpio(r[1]), num(r[2]), anio(r[3])
        if not (pa and pr and v is not None and y): continue
        R.setdefault(pa, {})[P(y)] = R.get(pa, {}).get(P(y), 0) + v
        lug.setdefault(pr, {}).setdefault(pa, {})[P(y)] = v
    nota = ("Votos válidos por partido o alianza, como los publica la ONE (los nombres de las alianzas cambian de una elección a otra). "
            "El total de cada partido es la suma de provincias, recintos penitenciarios y exterior. Ámbar no calcula porcentajes: el archivo puede no incluir todas las candidaturas.")
    G = [grupo("elec", "Elecciones presidenciales: votos válidos por partido (total)", "a",
               [serie(f"elec_{slug(pa)}", pa, "votos", 0, v) for pa, v in sorted(R.items(), key=lambda x: -max(x[1].values()))], ["niv"], "elec", nota,
               defs=[f"elec_{slug(pa)}" for pa, v in sorted(R.items(), key=lambda x: -max(x[1].values()))[:4]])]
    S = []
    for pr, D in lug.items():
        tot = {}
        for v in D.values():
            for p, x in v.items(): tot[p] = tot.get(p, 0) + x
        S.append(serie(f"elp_{slug(pr)}", f"{pr} · votos válidos de los partidos publicados", "votos", 0, tot))
        for pa, v in sorted(D.items(), key=lambda x: -max(x[1].values())): S.append(serie(f"elp_{slug(pr)}_{slug(pa)}", f"{pr} · {pa}", "votos", 1, v))
    G.append(grupo("elecp", "Elecciones presidenciales: votos válidos por provincia y exterior", "a", S, ["niv"], "elec", nota))
    return [g for g in G if g]


# ---------------------------------------------------------------- grupos para otros robots
def g_energia():
    """Sector real. Cada tecnología se contrasta con el porcentaje que publica la ONE: si su participación sobre el total
    de referencia se aleja más de 3 puntos del porcentaje publicado, el dato se omite y ese año no tiene total."""
    por = {}
    for r in filas("ener"):
        t, v, pc, y = limpio(r[0]), num(r[1]), num(r[2]), anio(r[3])
        if t and v is not None and y: por.setdefault(y, []).append((re.sub(r"\s*GWh$", "", t).replace("Éolica", "Eólica"), v, pc))
    R, PCT, tot, malos = {}, {}, {}, []
    for y, L in sorted(por.items()):
        # total de referencia: mediana de los totales implícitos (valor ÷ porcentaje) de las tecnologías con 3% o más
        imp = sorted(v / (pc / 100) for _, v, pc in L if pc and pc >= 3 and v > 0)
        ref = imp[len(imp) // 2] if imp else None
        omit = [t for t, v, pc in L if ref and pc is not None and abs(v / ref * 100 - pc) > 3]
        if omit: malos.append((y, omit))
        for t, v, pc in L:
            if t not in omit: R.setdefault(t, {})[P(y)] = v
            if pc is not None: PCT.setdefault(t, {})[P(y)] = pc
        s = sum(v for _, v, _ in L)
        if not omit and s > 0: tot[P(y)] = s
    nota = "Generación por tecnología según la ONE. El total es la suma de las tecnologías."
    for y, omit in malos:
        nota += f" {y}: se omite {', '.join(omit)} porque el valor publicado no cuadra con su porcentaje; ese año no tiene total."
    if malos: print("Energía: datos omitidos por no cuadrar con su porcentaje:", malos)
    G = [grupo("one_energia", "Generación de energía eléctrica por tecnología (GWh, anual · ONE)", "a",
               [serie("one_ener_t", "Generación total", "GWh", 0, tot)] + [serie(f"one_ener_{slug(t)}", t, "GWh", 1, v) for t, v in R.items()],
               ["niv", "yoy"], "ener", nota),
         grupo("one_energia_pct", "Participación de cada tecnología en la generación eléctrica (%, anual · ONE)", "a",
               [serie(f"one_enep_{slug(t)}", t, "%", 0, v, 1) for t, v in PCT.items()], ["niv", "dif"], "ener",
               "Porcentajes tal como los publica la ONE (redondeados a enteros).")]
    return [g for g in G if g]


REGIONES = ["América del norte", "América central y Caribe", "América del sur", "Europa", "Asia", "Resto del mundo"]
RESID = ["Dominicanos residentes", "Extranjeros residentes", "Dominicanos no residentes", "Extranjeros no residentes"]


def g_pasajeros():
    R, SX, orden, dec = {}, {}, [], set()
    for r in filas("pas"):
        n, sx, v, y = limpio(r[0]), limpio(r[1]), num(r[2]), anio(r[3])
        if not (n and v is not None and y): continue
        if n not in R: R[n] = {}; orden.append(n)
        R[n][P(y)] = R[n].get(P(y), 0) + v
        if v != int(v): dec.add(y)
        if n in RESID: SX.setdefault(sx, {})[P(y)] = SX.get(sx, {}).get(P(y), 0) + v
    tot = {}
    for n in RESID:
        for p, x in R.get(n, {}).items(): tot[p] = tot.get(p, 0) + x
    S = [serie("one_pas_t", "Total de pasajeros llegados por vía aérea", "pasajeros", 0, tot)]
    for n in RESID: S.append(serie(f"one_pas_{slug(n)}", n, "pasajeros", 1, R.get(n, {})))
    reg = None
    for n in orden:
        if n in RESID: continue
        if n in REGIONES: reg = n; S.append(serie(f"one_pas_{slug(n)}", f"Extranjeros no residentes · {n}", "pasajeros", 2, R[n])); continue
        S.append(serie(f"one_pas_{slug(n)}", f"{n} ({reg})" if reg else n, "pasajeros", 3, R[n]))
    nota = ("Llegadas por vía aérea según la ONE. El desglose por nacionalidad corresponde a los extranjeros no residentes. "
            "Para las llegadas mensuales, ver Llegada de visitantes (Banco Central).")
    if dec: nota += f" Los valores de {', '.join(map(str, sorted(dec)))} vienen con decimales en el archivo (son estimaciones); se redondean."
    G = [grupo("one_pas", "Llegada de pasajeros por vía aérea según residencia y nacionalidad (anual · ONE)", "a", S, ["niv", "yoy"], "pas", nota,
               defs=["one_pas_t"] + [f"one_pas_{slug(n)}" for n in RESID]),
         grupo("one_pas_sexo", "Llegada de pasajeros por vía aérea según sexo (anual · ONE)", "a",
               [serie("one_pass_t", "Total", "pasajeros", 0, tot)] + [serie(f"one_pass_{slug(s)}", s, "pasajeros", 1, v) for s, v in SX.items()],
               ["niv", "yoy"], "pas", nota)]
    return [g for g in G if g]


def g_sdss():
    R = {}
    for r in filas("sdss"):
        t, v, y = limpio(r[0]), num(r[1]), anio(r[3])
        if t and v is not None and y: R.setdefault(t, {})[P(y)] = v
    tot = {}
    for v in R.values():
        for p, x in v.items(): tot[p] = tot.get(p, 0) + x
    return [grupo("afiliados_sdss_one", "Afiliados al Seguro Familiar de Salud del SDSS por régimen (anual · ONE)", "a",
                  [serie("sdss_t", "Total de afiliados", "personas", 0, tot)] + [serie(f"sdss_{slug(t)}", t, "personas", 1, v) for t, v in R.items()],
                  ["niv", "yoy"], "sdss",
                  "Población afiliada al Sistema Dominicano de Seguridad Social por régimen de financiamiento, según la ONE. No es lo mismo que los afiliados a las AFP de la SIPEN. "
                  "El total es la suma de los regímenes.")]


SECCIONES = [("Población y sociedad", [g_poblacion, g_pobreza, g_servicios, g_analf, g_matricula, g_nacimientos]),
             ("Seguridad y vialidad", [g_homicidios, g_choques]),
             ("Medio ambiente", [g_areas, g_incendios]),
             ("Elecciones", [g_elecciones])]


def archivos():
    T, A = tablas(), []
    SEC = {"pob": "Población y sociedad", "pobr": "Población y sociedad", "serv": "Población y sociedad", "analf": "Población y sociedad",
           "matr": "Población y sociedad", "nac": "Población y sociedad", "sdss": "Población y sociedad", "homi": "Seguridad y vialidad",
           "choq": "Seguridad y vialidad", "areas": "Medio ambiente", "inc": "Medio ambiente", "elec": "Elecciones",
           "ener": "Energía", "pas": "Turismo"}
    for k in CONJ:
        if k not in T: continue
        t, mod = T[k]["titulo"], (T[k].get("mod") or "")[:10]
        A.append({"g": "ONE · " + SEC[k], "t": t + " · ficha en datos.gob.do", "p": mod, "u": T[k]["pagina"], "x": "web"})
        for a in T[k]["archivos"]:
            if a["f"] in ("XLSX", "CSV"): A.append({"g": "ONE · " + SEC[k], "t": f"{t} · {a['f']}", "p": mod, "u": url_ok(a["u"]), "x": a["f"].lower()})
    return A


def main():
    tablas()
    G = []
    for sec, fns in SECCIONES:
        for fn in fns:
            try:
                for g in fn(): g["sec"] = sec; G.append(g)
            except Exception as e:
                import traceback; traceback.print_exc(); print("Falló", fn.__name__, e)
    for fn in (g_energia, g_pasajeros, g_sdss):  # se prueban aquí aunque se publican en otros robots
        try: [print("  (otro robot)", g["id"], len(g["series"]), "series", g["series"][0]["p"][0], "→", g["series"][0]["p"][-1]) for g in fn()]
        except Exception as e: import traceback; traceback.print_exc(); print("Falló", fn.__name__, e)
    if not G: raise SystemExit("No se pudo leer ningún conjunto de la ONE.")
    for g in G:
        s0 = g["series"][0]
        print(g["id"], g["f"], len(g["series"]), "series", s0["p"][0], "→", s0["p"][-1], "|", s0["n"][:40], s0["v"][-1])
    A = archivos()
    M = {"fuente": FTE, "titulo": "Estadísticas ONE", "grupos": G, "archivos": A}
    M["hash"] = hashlib.sha1(json.dumps({"g": G, "a": A}, sort_keys=True).encode()).hexdigest()
    M["actualizado"] = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-4))).strftime("%Y-%m-%d %H:%M")
    os.makedirs("data/out", exist_ok=True)
    crudo = json.dumps(M, ensure_ascii=False, separators=(",", ":")).encode()
    open(OUT, "wb").write(crudo)
    open(OUT + ".gz", "wb").write(gzip.compress(crudo, 9))
    print("one.json", len(crudo) // 1024, "KB · comprimido", os.path.getsize(OUT + ".gz") // 1024, "KB")
    supa = _supa()
    if not supa: return
    ant = open("data/one_hash.txt").read().strip() if supa.bajar_archivo("estado/one_hash.txt", "data/one_hash.txt") else None
    if ant == M["hash"] and "--forzar" not in sys.argv:
        print("Sin cambios en Estadísticas ONE."); return
    supa.subir_archivo(OUT + ".gz", "one.json.gz")
    open("data/one_hash.txt", "w").write(M["hash"]); supa.subir_archivo("data/one_hash.txt", "estado/one_hash.txt")
    print("Subido one.json (datos nuevos).")


if __name__ == "__main__":
    main()
