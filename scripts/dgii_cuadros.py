"""
Lector genérico de los cuadros de los boletines en Excel de la DGII (todo lo que publican, no solo las series recurrentes):
  · Boletín de parque vehicular (un libro por año): por clase, provincia, tipo de persona, género, edad, año de
    fabricación, origen y MARCA, color, traspasos…
  · Boletín estadístico anual: recaudación por impuesto, actividad, región, administración local, histórico mensual…
  · Boletín MIPYMES (recaudo por provincia y tamaño) y anexos del informe del RST.
Cada hoja puede tener uno o varios «Cuadro X.Y», a veces lado a lado. Se reconoce:
  · columnas = años   → serie anual por fila
  · columnas = meses  → serie mensual por fila (el año sale del título o de la edición)
  · columnas = categorías (provincia × clase, marca × año de fabricación…) → una serie por fila × columna con un
    valor por edición (año del boletín); al juntar todas las ediciones queda la historia.
Los cuadros que son solo porcentajes de otro cuadro se omiten (se pueden calcular).
"""
import hashlib, re, unicodedata

MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
         "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
FUERA = re.compile(r"^(variaci|absoluta|relativa|particip|part\.|%|proporci|tasa de crec|crecimiento|var\.?)", re.I)


def sin(s):
    return " ".join(unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower().split())


def limpio(s):
    t = " ".join(str(s).replace("\xa0", " ").split()).strip(" :")
    t = re.sub(r"[\u00b9\u00b2\u00b3\u2070-\u209f\u1d43-\u1dbf\u2044]+", "", t)
    t = re.sub(r"(\s*[a-z\d]\s*/|\*+)$", "", t).strip()
    return t


def num(v):
    if isinstance(v, bool): return None
    if isinstance(v, (int, float)): return float(v)
    if isinstance(v, str):
        t = v.strip().replace(",", "")
        if re.fullmatch(r"-?\d+(\.\d+)?", t): return float(t)
    return None


def anio(c):
    if isinstance(c, (int, float)) and not isinstance(c, bool) and 1950 <= c <= 2100 and float(c).is_integer(): return int(c)
    if isinstance(c, str):
        m = re.fullmatch(r"\s*((?:19|20)\d\d)\s*[*\d/]*\s*", c)
        if m: return int(m.group(1))
    return None


def mes(c):
    return MESES.get(sin(c).rstrip(".*")) if isinstance(c, str) else None


# nombres que la DGII cambió entre ediciones (clave ya sin tildes ni plural)
ALIAS = {"americano (subtotal)": "estadounidense (subtotal)", "totale": "total"}
# origen de las marcas que ya no salen en el boletín más reciente (para colgarlas de su grupo actual)
ORIGEN = {"mitsubishi": "Japoneses", "daihatsu": "Japoneses", "subaru": "Japoneses", "acura": "Japoneses", "lexus": "Japoneses",
          "isuzu": "Japoneses", "infiniti": "Japoneses", "hino": "Japoneses", "dodge": "Estadounidenses", "chrysler": "Estadounidenses",
          "jeep": "Estadounidenses", "gmc": "Estadounidenses", "cadillac": "Estadounidenses", "lincoln": "Estadounidenses",
          "international": "Estadounidenses", "freightliner": "Estadounidenses", "mack": "Estadounidenses", "skoda": "Alemanes",
          "seat": "Alemanes", "jaguar": "Ingleses", "land rover": "Ingleses", "rover": "Ingleses", "daewoo": "Coreanos",
          "ssangyong": "Coreanos", "scania": "Suecos", "iveco": "Italianos", "man": "Alemanes", "jac": "Chinos", "chery": "Chinos",
          "great wall": "Chinos", "foton": "Chinos", "geely": "Chinos", "jmc": "Chinos", "changan": "Chinos", "dongfeng": "Chinos",
          "porsche": "Alemanes", "volkswagen": "Alemanes", "mercedes benz": "Alemanes", "peugeot": "Franceses", "renault": "Franceses", "fiat": "Italianos", "bmw": "Alemanes", "audi": "Alemanes", "opel": "Alemanes", "smart": "Alemanes", "mini": "Ingleses",
          "bentley": "Ingleses", "rolls royce": "Ingleses", "volvo": "Suecos", "saab": "Suecos", "alfa romeo": "Italianos",
          "ferrari": "Italianos", "maserati": "Italianos", "lamborghini": "Italianos", "citroen": "Franceses"}
# los grupos europeos de ediciones viejas (alemanes, ingleses…) hoy van dentro de «Europeos»
EUROPA = {"alemanes", "ingleses", "suecos", "italianos", "franceses"}


def canon_tit(t):
    t = sin(t)
    t = re.sub(r"(19|20)\d\d\s*(-|vs\.?|y|al)\s*(19|20)\d\d", " ", t)
    t = re.sub(r"\bal \d+ de \w+ de (19|20)\d\d|\b(enero|ene)\s*-\s*\w+\s+(19|20)\d\d|\b(19|20)\d\d\b|\*|\d/", " ", t)
    t = re.sub(r"\bcantidad de\b|\bsegun origen y marca\b|\bde la republica dominicana\b|\bboletin\b", " ", t)
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def unidad(tit, vals):
    t = sin(tit)
    mx = max((abs(v) for v in vals), default=0)
    if "porcentaje" in t or "proporcion" in t or "participacion" in t: return "%", (100 if mx <= 1.5 else 1)
    if "millones" in t or "rd$" in t or "recaud" in t or "ingresos" in t or "monto" in t:
        return "MM DOP", (1e-6 if mx > 5e6 or ("millones" not in t) else 1)
    if "us$" in t or "dolares" in t: return "MM USD", (1e-6 if mx > 5e6 else 1)
    return "unidades", 1


def cuadros(ws):
    """Devuelve [{tit, sub, cols:[(j, tipo, clave)], filas:[(label, lv, {j: v})]}] de una hoja."""
    R = [list(r) for r in ws.iter_rows(values_only=True)]
    if not R: return []
    W = max(len(r) for r in R)
    R = [r + [None] * (W - len(r)) for r in R]
    txt = lambda c: isinstance(c, str) and c.strip()
    out = []
    i = 0
    while i < len(R):
        r = R[i]
        # cabecera: fila con ≥2 años o ≥3 meses, o fila «Etiqueta | categoría | categoría…» seguida de números
        ys = [j for j, c in enumerate(r) if anio(c)]
        ms = [j for j, c in enumerate(r) if mes(c)]
        cab = None
        otros = sum(1 for c in r if num(c) is not None and not anio(c))
        if (len(ys) >= 2 or len(ms) >= 3) and otros == 0: cab = "t"
        elif sum(1 for c in r if txt(c)) >= 2 and i + 1 < len(R):
            nxt = [R[k] for k in range(i + 1, min(i + 4, len(R)))]
            if any(txt(x[j0]) and sum(1 for c in x if num(c) is not None) >= 2 for x in nxt for j0 in range(min(3, W))):
                cab = "c"
        if not cab:
            i += 1; continue
        # bloques lado a lado: cada uno empieza en una celda de texto (la etiqueta de filas) seguida de columnas de datos
        inicios = [j for j, c in enumerate(r) if txt(c) and j + 1 < W and (anio(r[j + 1]) or mes(r[j + 1]) or (cab == "c" and txt(r[j + 1])))]
        if cab == "t":
            inicios = [j for j in inicios if anio(r[j + 1]) or mes(r[j + 1])] or [max(0, (ys or ms)[0] - 1)]
        else:
            inicios = inicios[:1] or [0]
        # segunda fila de encabezado (p. ej. «Variación» → «Absoluta | Relativa»; o «Tipo de vehículo» → «Automóviles | Jeep…»)
        h2 = R[i + 1] if i + 1 < len(R) else [None] * W
        dos = sum(1 for c in h2 if txt(c)) >= 2 and sum(1 for c in h2 if num(c) is not None and not anio(c)) == 0
        fin_datos = i + (2 if dos else 1)
        bloques = []
        for b, j0 in enumerate(inicios):
            j1 = inicios[b + 1] if b + 1 < len(inicios) else W
            cols = []
            for j in range(j0 + 1, j1):
                a, mm = anio(r[j]), mes(r[j])
                h = limpio(h2[j]) if dos and txt(h2[j]) else (limpio(r[j]) if txt(r[j]) else "")
                if dos and txt(h2[j]) and anio(h2[j]): a = anio(h2[j])
                if a and not (dos and txt(h2[j]) and FUERA.match(sin(h2[j]))): cols.append((j, "a", a))
                elif mm: cols.append((j, "m", mm))
                elif h and not FUERA.match(sin(h)) and not anio(h): cols.append((j, "c", h))
            # título: las filas de texto entre «Cuadro X.Y» y el encabezado (sin los párrafos de análisis)
            tits = []
            for k in range(i - 1, max(-1, i - 8), -1):
                c = next((R[k][x] for x in range(j0, min(j1, j0 + 3)) if txt(R[k][x])), None)
                if c is None:
                    if tits: break
                    continue
                if re.match(r"(?i)^cuadro\b|^gr[aá]fica\b|^mapa\b", c.strip()):
                    break
                if sum(1 for x in R[k] if num(x) is not None) > 1: break
                if len(c) > 110 or re.search(r"\d+(\.\d+)?%", c): break
                tits.insert(0, limpio(c))
            filas, vacias = [], 0
            for k in range(fin_datos, len(R)):
                x = R[k]
                lab = next((x[q] for q in range(j0, min(j0 + 2, W)) if txt(x[q])), None)
                vals = {j: num(x[j]) for j, *_ in cols if num(x[j]) is not None}
                if lab and re.match(r"(?i)^(fuente|nota|\*|\d/|elaborad|cifras|datos)", lab.strip()): break
                if lab and re.match(r"(?i)^cuadro\b", lab.strip()): break
                if not lab and not vals:
                    vacias += 1
                    if vacias >= 2 and filas: break
                    continue
                vacias = 0
                if not lab or not vals: continue
                if anio(lab) and cab == "c": lab = str(anio(lab))
                ind = len(str(lab)) - len(str(lab).lstrip(" \t"))
                lb = limpio(lab)
                lb = re.sub(r"(?<=[a-záéíóúñ])\d$|(?<=CO2)\d$", "", lb)  # llamadas de nota pegadas al nombre
                lv = 0 if (lb.isupper() or sin(lb).startswith("total")) else (2 if ind >= 4 else 1)
                filas.append((lb, lv, vals))
            # niveles: si casi todas las filas vienen en mayúsculas (marcas como SAAB, BMW…), las mayúsculas no indican jerarquía;
            # entonces solo «Total»/«Subtotal» son nivel 0 y lo demás cuelga de ellos
            if filas and (sum(1 for f in filas if f[0].isupper() or f[1] == 0) > len(filas) / 3 or any(re.match(r"(?i)^subtotal", f[0]) for f in filas)):
                filas = [(l, 0 if re.match(r"(?i)^(sub)?total", l) else 1, v) for l, _, v in filas]
            filas = [(re.sub(r"(?i)^subtotal\s+(.*)$", r"\1 (subtotal)", l), 0 if re.match(r"(?i)^(sub)?total", l) else lv, v) for l, lv, v in filas]
            if cols and filas:
                bloques.append({"tits": tits, "cols": cols, "filas": filas})
        out += bloques
        i = fin_datos + 1
        # saltar los datos ya leídos
        while i < len(R) and any(num(c) is not None for c in R[i]) and not (len([j for j, c in enumerate(R[i]) if anio(c)]) >= 2): i += 1
    return out


def leer_libro(wb, edicion, pub, D, meta):
    """Acumula en D[(gid, serie)] = {periodo: valor}; meta[gid] = datos del grupo."""
    for ws in wb.worksheets:
        try: Q = cuadros(ws)
        except Exception as e:
            print("  cuadro ilegible", ws.title, e); continue
        for q in Q:
            tits = [t for t in q["tits"] if len(t) > 3]
            if not tits: tits = [ws.title.strip()]
            tit = next((t for t in tits if not re.match(r"(?i)^(años?|al \d|en |según|segun|\(|enero)", t) and len(t) > 12), tits[0])
            sub = " · ".join(t for t in tits if t != tit)[:140]
            # títulos genéricos («Parque vehicular de la República Dominicana», «2.2.1»): el subtítulo dice qué es
            if re.match(r"^[\d.]+$", tit) or canon_tit(tit) in ("parque vehicular", ""):
                otros_t = [t for t in tits if t != tit and not re.match(r"(?i)^(años?|al \d|en |\(|enero)", t)]
                if otros_t: tit = "Parque vehicular " + otros_t[0][:1].lower() + otros_t[0][1:] if pub == "veh" else otros_t[0]
                sub = " · ".join(t for t in tits if t != tit and t not in otros_t[:1])[:140]
            todo = " ".join(tits)
            if re.search(r"(?i)porcentaje|proporci[oó]n|participaci[oó]n porcentual", todo) and not re.search(r"(?i)tasa", todo): continue
            tv = [v for l, _, vv in q["filas"] if re.match(r"(?i)^totale?s?$", l.strip()) for v in vv.values()]
            if tv and all(99 <= v <= 101 for v in tv): continue
            kinds = {c[1] for c in q["cols"]}
            # parque por año de fabricación (filas = años modelo): cada edición cambia los cortes, no forma series
            if kinds == {"c"} and sum(1 for l, *_ in q["filas"] if anio(l)) >= len(q["filas"]) / 2: continue
            vals = [v for _, _, vv in q["filas"] for v in vv.values()]
            u, mult = unidad(todo, vals)
            ytit = max([int(y) for y in re.findall(r"(?:19|20)\d\d", todo)] or [edicion])
            if re.search(r"(?i)a[nñ]o de fabricaci", todo) and re.search(r"(?i)marca", todo) and "c" in kinds:  # marcas: solo la columna Total
                tot = [c for c in q["cols"] if c[1] == "c" and sin(c[2]).startswith("total")]
                if tot:
                    q["cols"] = tot
                    tit = re.sub(r"(?i)\s*por año de fabricaci[oó]n,?\s*(seg[uú]n origen y marca)?", " por origen y marca", tit).strip()
            ct = canon_tit(tit)
            gid = "dc_" + hashlib.md5((pub + "|" + ct).encode()).hexdigest()[:8]
            f = "m" if ("m" in kinds and "a" not in kinds) or ("a" in kinds and sum(1 for l, *_ in q["filas"] if mes(l)) >= 6) else "a"
            m = meta.setdefault(gid, {"n": tit, "u": u, "f": f, "pub": pub, "sub": sub, "ed": 0, "orden": [], "lv": {}})
            if edicion >= m["ed"]: m.update(n=tit, sub=sub, ed=edicion, u=u)
            vistos = []
            for lab, lv, vv in q["filas"]:
                for j, tipo, clave in q["cols"]:
                    if j not in vv: continue
                    x = vv[j] * mult
                    if tipo == "a" and mes(lab): p, nom = f"{clave}-{mes(lab):02d}", tit  # filas = meses, columnas = años
                    elif tipo == "a": p, nom = f"{clave}-12", lab
                    elif tipo == "m": p, nom = f"{ytit}-{clave:02d}", lab
                    else:
                        cols_c = [c for c in q["cols"] if c[1] == "c"]
                        if anio(lab): nom = f"{clave} · modelo {anio(lab)}"  # filas = año de fabricación
                        else: nom = lab if len(cols_c) == 1 else f"{lab} · {clave}"
                        p = f"{edicion}-12"
                    # «Jeep»/«Jeeps», mayúsculas o tildes distintas entre ediciones: una sola serie
                    cn = re.sub(r"(?<=[a-z])s\b", "", sin(nom))
                    cn = ALIAS.get(cn, cn)
                    nom = m.setdefault("alias", {}).setdefault(cn, nom)
                    k = (gid, nom)
                    vistos.append(nom)
                    if k not in D:
                        D[k] = {}; m["orden"].append(nom); m["lv"][nom] = lv if tipo != "c" or len([c for c in q["cols"] if c[1] == "c"]) == 1 else (lv if lv else 1)
                    if tipo == "a" and p in D[k] and edicion < m.get("eda", {}).get(nom, 0): continue
                    D[k][p] = x
                    if tipo == "a": m.setdefault("eda", {})[nom] = max(edicion, m.get("eda", {}).get(nom, 0))
            if vistos and edicion >= m.get("ed_ord", 0): m["ord_ult"], m["ed_ord"] = vistos, edicion


def grupos(D, meta, serie, grupo, anual, sec_de):
    G = []
    ed_max = max([m.get("ed", 0) for m in meta.values()] or [0])
    for gid, m in meta.items():
        # el orden (y por tanto qué marca cuelga de qué subtotal) es el de la edición más reciente del cuadro
        uo = {n: i for i, n in enumerate(dict.fromkeys(m.get("ord_ult", [])))}
        m["orden"] = sorted(m["orden"], key=lambda n: (uo.get(n, 10 ** 6), m["orden"].index(n)))
        if uo:
            # lo que ya no sale en la última edición: las marcas van dentro de su grupo de origen actual;
            # los subtotales viejos que ya no existen («Europeos») se quitan
            falta = [n for n in m["orden"] if n not in uo]
            nuevo, grupo_act = [], None
            def vaciar(g):
                for n in list(falta):
                    o = sin(ORIGEN.get(sin(n), "")); gg = sin(g or "").replace("americanos", "estadounidenses")
                    if g and o and (o in gg or (o in EUROPA and "europe" in gg)):
                        nuevo.append(n); m["lv"][n] = 1; falta.remove(n)
            for n in [x for x in m["orden"] if x in uo]:
                if m["lv"].get(n) == 0 and grupo_act: vaciar(grupo_act)
                if m["lv"].get(n) == 0: grupo_act = n
                nuevo.append(n)
            vaciar(grupo_act)
            for n in falta:
                if "(subtotal)" in n: continue
                nuevo.append(n); m["lv"][n] = 0
            tot = [n for n in nuevo if re.match(r"(?i)^totale?s?$", n.strip())]
            m["orden"] = tot + [n for n in nuevo if n not in tot]
        # Europa: hasta 2023 la DGII publicaba un solo «Europeos (subtotal)»; desde 2024 lo parte por país
        # (Alemanes, Franceses…). Se mantiene «Europeos» como serie continua (antes: el publicado; después: la suma
        # de los países) y los países y sus marcas cuelgan de él.
        EU = ("aleman", "frances", "italiano", "ingles", "sueco")
        subs = [n for n in m["orden"] if "(subtotal)" in n and sin(n).startswith(EU)]
        n0 = next((n for (g, n) in D if g == gid and sin(n).startswith("europeo") and "subtotal" in sin(n)), None)
        if subs and n0:
            otros = [n for n in m["orden"] if sin(n).startswith("otros europeo")]
            per = {p for x in subs + otros for p in D.get((gid, x), {})}
            comb = dict(D[(gid, n0)])
            for p in per:
                if p not in comb: comb[p] = sum(D.get((gid, x), {}).get(p) or 0 for x in subs + otros)
            D[(gid, n0)] = comb
            orden = [n for n in m["orden"] if n != n0]
            i0 = orden.index(subs[0]); orden.insert(i0, n0); m["lv"][n0] = 0
            dentro = False
            for n in orden[i0 + 1:]:
                if n in subs or n in otros: dentro = True; m["lv"][n] = 1; continue
                if m["lv"].get(n) == 0: break
                if dentro: m["lv"][n] = 2
            m["orden"] = orden
        # nombre actual de lo que la DGII renombró
        REN = {"Americanos (subtotal)": "Estadounidenses (subtotal)", "Totales": "Total"}
        S = []
        for i, nom in enumerate(m["orden"]):
            Dk = {p: v for p, v in D.get((gid, nom), {}).items() if v is not None}
            if not Dk: continue
            nom_v = REN.get(nom, nom) if uo else nom
            if m["f"] == "a":  # un valor por año: periodos explícitos (diciembre de cada año)
                P = sorted(Dk)
                S.append({"id": f"{gid}_{i}"[:64], "n": nom_v, "u": m["u"], "lv": m["lv"].get(nom, 1), "p": P, "v": [round(Dk[p], 2) for p in P]})
            else:
                s = serie(f"{gid}_{i}", nom, m["u"], m["lv"].get(nom, 1), Dk, 1, 2)
                if s: S.append(s)
        hoy = __import__("datetime").date.today().year
        S = [x for x in S if all(1990 <= int((pp or "0")[:4]) <= hoy + 1 for pp in (x.get("p") or [x.get("p0")]))]
        if not S or re.match(r"^[\d.]+\s*$", m["n"]): continue  # cuadros sin título legible o con años imposibles: fuera
        g = grupo(gid, m["n"] + (f" ({m['u']})" if m["u"] != "unidades" else " (unidades)"), S, f=m["f"])
        if not g["series"]: continue
        g["sec"], g["d"] = sec_de(m), m["sub"]
        # aviso de datos faltantes (años sin boletín, o cuadro que la DGII dejó de publicar)
        if m["f"] == "a":
            ys = sorted({int(p[:4]) for x in S for p in (x.get("p") or [])})
            if ys:
                hueco = [y for y in range(ys[0], ys[-1] + 1) if y not in ys]
                nota = []
                if hueco: nota.append("Sin datos para " + ", ".join(map(str, hueco)) + ": la DGII no publicó el boletín de ese año.")
                if ys[-1] < ed_max: nota.append(f"La DGII no publica este cuadro desde la edición {ys[-1] + 1}; el último dato es de {ys[-1]}.")
                # marcas que la DGII dejó de publicar por separado (pasan a «Otros»): se avisa para no leerlo como caída
                fin = {}
                for x in S:
                    if x.get("p") and "(subtotal)" not in x["n"] and not re.match(r"(?i)^(total|otro)", x["n"]) and int(x["p"][-1][:4]) < ys[-1]:
                        fin.setdefault(int(x["p"][-1][:4]) + 1, []).append(x["n"])
                for y0, ns in sorted(fin.items()):
                    nota.append(f"Desde la edición {y0} la DGII no publica por separado: {', '.join(ns)}. El pie del cuadro no dice dónde quedaron; «Otros» sube ese año, así que lo más probable es que estén ahí.")
                if nota: g["nota"] = " ".join(nota)
        G.append(g)
    return G
