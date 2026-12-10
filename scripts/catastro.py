"""
Robot CATASTRO de Ámbar: índices de precios de terrenos de la Dirección General del Catastro Nacional (DGCN).
Fuentes (ambas oficiales y abiertas):
  · https://www.catastro.gob.do/index.php/indice-de-precios  -> PDF por provincia o municipio (vigentes, vencidos e históricos)
    y la tarifa de costo de construcción.
  · https://www.catastro.gob.do/transparencia/index.php/datos-abiertos/category/547-indice-de-precios -> CSV 2015-2020.
Cada índice fija el valor catastral (precio mínimo promedio) del m² de terreno por sector, subsector, vía principal y paraje.
Arma data/out/catastro.json: tabla por provincia, series por sector donde hay varias ediciones, resumen para el mapa y biblioteca.

Los PDF tienen varias maquetaciones; se leen línea por línea («nombre … RD$ valor» bajo municipio, zona, código y sector).
Lo que no se puede asociar con seguridad queda marcado como dudoso; los documentos escaneados (1988, 2003) solo van a la biblioteca.
Revisa la lista de documentos una vez por semana y solo vuelve a leer si cambió.
Uso: python scripts/catastro.py [--no-subir] [--forzar] [--cache archivo.json.gz]
"""
import collections, csv, datetime, gzip, hashlib, html, io, json, os, re, statistics, sys, time, unicodedata
import requests

OUT = "data/out/catastro.json"
B = "https://www.catastro.gob.do/index.php/indice-de-precios"
A = "https://www.catastro.gob.do/transparencia/index.php/datos-abiertos/category/547-indice-de-precios"
UA = {"User-Agent": "Mozilla/5.0 (Ambar; +https://rodriguezcaprettini.github.io/Ambar/)"}
FTE = "Dirección General del Catastro Nacional (DGCN) · Índices de precios de terrenos"
VER = 1
CATS = {"vig": "", "hist": "/category/16-indice-de-precios-anos-1988-2005-y-2009", "tarifa": "/category/19-tarifa-de-costo-de-construccion",
        "res": "/category/20-resoluciones", "venc": "/category/21-indices-de-precios-vencidos"}
# (palabras del título, provincia, municipio por defecto). El orden importa: lo más específico primero.
PROV = [("santo domingo este", "Santo Domingo", "Santo Domingo Este"), ("santo domingo norte", "Santo Domingo", "Santo Domingo Norte"), ("sd norte", "Santo Domingo", "Santo Domingo Norte"),
        ("boca chica", "Santo Domingo", "Boca Chica"), ("pedro brand", "Santo Domingo", "Pedro Brand"), ("alcarrizos", "Santo Domingo", "Los Alcarrizos"), ("alcarizos", "Santo Domingo", "Los Alcarrizos"),
        ("guerra", "Santo Domingo", "San Antonio de Guerra"), ("distrito nacional", "Distrito Nacional", "Distrito Nacional"), ("san cristobal", "San Cristóbal", ""), ("samana", "Samaná", ""),
        ("sanchez ramirez", "Sánchez Ramírez", ""), ("monsenor no", "Monseñor Nouel", ""), ("espaillat", "Espaillat", ""), ("la vega", "La Vega", ""), ("santiago rodriguez", "Santiago Rodríguez", ""),
        ("santiago", "Santiago", ""), ("valverde", "Valverde", ""), ("barahona", "Barahona", ""), ("azua", "Azua", ""), ("elias pina", "Elías Piña", ""), ("bahoruco", "Bahoruco", ""), ("baoruco", "Bahoruco", ""),
        ("peravia", "Peravia", ""), ("pedernales", "Pedernales", ""), ("san juan", "San Juan", ""), ("ocoa", "San José de Ocoa", ""), ("seibo", "El Seibo", ""), ("hato mayor", "Hato Mayor", ""),
        ("altagracia", "La Altagracia", ""), ("romana", "La Romana", ""), ("monte plata", "Monte Plata", ""), ("independencia", "Independencia", ""), ("san pedro", "San Pedro de Macorís", ""),
        ("monte cristi", "Monte Cristi", ""), ("dajabon", "Dajabón", ""), ("duarte", "Duarte", ""), ("maria trinidad", "María Trinidad Sánchez", ""), ("hermanas mirabal", "Hermanas Mirabal", ""),
        ("puerto plata", "Puerto Plata", ""), ("santo domingo", "Santo Domingo", "Santo Domingo Este")]
HIST = {"30": ("Distrito Nacional", "Distrito Nacional", 1998, "Decreto 329-98"), "28": ("Distrito Nacional", "Distrito Nacional", 2005, "Resolución 001-05"),
        "27": ("Distrito Nacional", "Distrito Nacional", 2009, "")}
ESCANEADOS = {"29": 1988, "31": 2003}   # solo biblioteca: el texto reconocido no permite asociar cada valor a su sector


def sin(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def limpio(s): return re.sub(r"\s+", " ", str(s or "")).strip(" .:;-–\t")
RUIDO = re.compile(r"^(rep[uú]blica dominicana|ministerio de hacienda|direcci[oó]n (general|t[eé]cnica)|departamento de|secci[oó]n de estudio|divisi[oó]n de|levantamiento y estudios|resoluci[oó]n\s*(no|n[uú]m)?\b.*\d|decreto del poder|\W*-?\s*\d{1,3}\s*-?\W*$|p[aá]gina \d|[ií]ndice de precios?\b)", re.I)
NUM = r"(\d{1,3}(?:[.,]\d{3,4})*(?:[.,]\d{1,2})?|\d+(?:\.\d{1,2})?|\d{1,3},\d{2}\.\d{2})"
V_RD = re.compile(r"^(.*?)\s*R\s?D\s?\$\s*\.?\s*" + r"(?:" + NUM + r"|(N\s*/\s*A|S\s*/\s*P|n/d))?\s*(?:/?\s*m[²2t]s?\.?)?\s*\.?$", re.I)
V_FIN = re.compile(r"^(.*?\D)\s+" + r"(\d{1,3}(?:,\d{3})*\.\d{2})\s*$")
def valor(t):
    """(número, dudoso). Acepta 7,500.00 · 2,000,00 · 4000 · 1.200,00; marca como dudoso lo que no tiene forma de miles normal."""
    t = t.strip()
    if re.fullmatch(r"\d{1,3}(,\d{3})*(\.\d{1,2})?", t): return float(t.replace(",", "")), False
    if re.fullmatch(r"\d+(\.\d{1,2})?", t): return float(t), False
    if re.fullmatch(r"\d{1,3}(,\d{3})*,\d{2}", t): return float(t[:-3].replace(",", "")), False       # 2,000,00
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d{1,2})?", t): return float(t.split(",")[0].replace(".", "")), False  # 1.200,00
    d = re.sub(r"[.,]\d{2}$", "", t); d = re.sub(r"\D", "", d)
    return (float(d) if d else None), True
TIPO_VIA = re.compile(r"^(avenida|ave?|calle|c/|carretera|carr|autopista|aut|autovia|prolongacion|prol|boulevard|bulevar|blvd|paseo|camino|callejon|via|malecon|marginal|circunvalacion|expreso|peatonal)(\b|\.|/)")
DESDE = re.compile(r"^(desde|de la|del|entre|hasta)\b")
# encabezados de columna sueltos: no son lugares ni esperan valor
CABEZA = re.compile(r"^(r\s?d\s?\$\s*/\s*m\s?[²2t]s?\.?(\s+sector)?|nombre|categor[ií]a)\s*:?$", re.I)
SOLO_VALOR = re.compile(r"^(r\s?d\s?\$)?\s*\.?\s*(\d[\d.,]*)?\s*$", re.I)
VARIANTE = re.compile(r"^(?:(con frente|frente a|(con )?interior\w*|con playa|con vista|primera linea|segunda linea|resto|rural a borde|a borde de)\b|poblado$)")
NO_LUGAR = re.compile(r"^(promedio|valor( promedio)?|valor/m2|total|blocks?|cemento|granito|ceramica|mosaicos?|ladrillos?|hormigon|marmol|madera|concreto|zinc)\b")
# municipio cabecera: en los índices provinciales la zona urbana de la capital va antes de cualquier encabezado de municipio
CABECERA = {"Peravia": "Baní", "Valverde": "Mao", "Sánchez Ramírez": "Cotuí", "Duarte": "San Francisco De Macoris", "Espaillat": "Moca", "Hermanas Mirabal": "Salcedo",
            "María Trinidad Sánchez": "Nagua", "Monseñor Nouel": "Bonao", "Independencia": "Jimaní", "Bahoruco": "Neiba", "Elías Piña": "Comendador", "La Altagracia": "Higuey",
            "Santiago Rodríguez": "San Ignacio De Sabaneta", "Santiago": "Santiago De Los Caballeros", "San Juan": "San Juan De La Maguana", "Monte Cristi": "Monte Cristi"}


def parsea(pags, mun0=""):
    """Lee las páginas de un índice de precios. Devuelve (filas, diag). fila = dict(mun, zona, cod, sector, cat S/SS/V, nom, tramo, v, dud)."""
    F, diag = [], {"rd": 0, "leidas": 0, "sin_nombre": 0, "dudosas": 0}
    mun, zona, cod, sector, modo, pend, via = mun0, "", "", "", "", [], ""
    ult_par = ""
    espera = []  # filas que esperan su número (RD$ y valor en líneas separadas, a veces en tanda)
    mun_cont = False
    def emite(cat, nom, v, dud, tramo=""):
        nom = limpio(re.sub(r"\s+valor(\s+promedio)?(\s+en(\s+r\s?d\s?\$.*)?)?$", "", limpio(nom), flags=re.I))
        nom = re.sub(r"^\d{1,2},?(?=[A-ZÁÉÍÓÚÑ][a-záéíóúñ]{3})", "", nom)          # «6Residencial Amapola», «2,Urbanización Mirador»
        nom = re.sub(r"^no\.\s+(?=[A-ZÁÉÍÓÚÑ])", "", nom, flags=re.I)             # «No. Las Malvinas»
        nom = limpio(re.sub(r"(?<=\w)\(", " (", nom))
        if nom.count(")") > nom.count("("): nom = limpio(nom.replace(")", "")); dud = True   # resto de un nombre partido en dos líneas
        if cat == "V" and not limpio(tramo) and TIPO_VIA.match(sin(nom)):                # «Av. X hasta la Carretera Y» en una sola línea
            mh = re.match(r"^(.*?\S)\s+((?:desde\s.+\s)?hasta\s+.+)$", nom, re.I)
            if mh: nom = limpio(mh.group(1)); tramo = mh.group(2)[0].upper() + mh.group(2)[1:]
        # filas que no son un lugar: un número suelto, la palabra «promedio» o los materiales de la tarifa de construcción
        if cat != "S" or nom:
            sn = sin(nom)
            if (nom and not re.search(r"[a-z]{3}", sn)) or NO_LUGAR.match(sn):
                diag["descartadas"] = diag.get("descartadas", 0) + 1
                return {"mun": mun, "cat": cat, "nom": nom, "v": v, "dud": True, "_fuera": True, "sector": sector}
        f = {"mun": mun, "zona": zona, "cod": cod, "sector": sector, "cat": cat, "nom": nom, "tramo": limpio(tramo), "v": v, "dud": bool(dud)}
        if not nom and cat != "S": diag["sin_nombre"] += 1; f["dud"] = True
        if f["dud"]: diag["dudosas"] += 1
        F.append(f); diag["leidas"] += 1
        return f
    LS = [re.sub(r"\s+", " ", raw.replace("\xa0", " ")).strip() for pg in pags or [] for raw in pg.split("\n")]
    def sig(i):
        for j in range(i + 1, min(i + 12, len(LS))):
            if LS[j] and not RUIDO.match(LS[j]): return LS[j]
        return ""
    pre_v = None; via_fresca = False; ult_tramo = False; v_tit = 0; cod_pend = False
    if True:
        for i, l in enumerate(LS):
            if not l or RUIDO.match(l): continue
            l = re.sub(r"(\d{1,3}),\s+(\d{3}\.\d{2})\b", r"\1,\2", l)                     # «RD$ 1, 350.00»
            l2 = re.sub(r"\s*valor(?:\s+promedio)?\s+en\s+r\s?d\s?\$\s*/\s*m\s?[²2]?\.?\s*$", "", l, flags=re.I)   # «SECCION: X  VALOR EN RD$/M²»
            if l2 != l:
                l = l2.strip()
                if not l: continue
            if CABEZA.match(l): continue
            s = sin(l)
            if re.search(r"r\s?d\s?\$", s): diag["rd"] += 1
            # valor suelto esperado
            if mun_cont:
                mun_cont = False
                if len(l) < 40 and "rd$" not in s and not re.match(r"^(zona|c[oó]digo|sector|secci[oó]n)\b", s): mun = limpio(mun + " " + l).title(); continue
            if espera:
                m = re.fullmatch(NUM, l)
                if m:
                    e = espera.pop(0); v, d = valor(m.group(1)); e["v"] = v; e["dud"] = e["dud"] or d; e.pop("_esp", None); continue
            # contexto
            # «Municipio de X», «Municipio: X», «Município de X, Provincia» o «MUNICIPIO» con el nombre en la línea siguiente
            m = re.match(r"^(?:munic[ií]pio|mun\.)(?:\s*:\s*|\s+|$)(?:de\s+)?(.*?)(?:\s*[-–]\s*(zona .+))?$", l, re.I)
            if m and len(l) < 80 and not re.search(r"\d{3}", l):
                nm = limpio(re.sub(r",.*$", "", m.group(1)))
                if sin(nm) == "de": nm = ""
                mun = nm.title(); zona = limpio(m.group(2) or "").capitalize(); cod = sector = ""; modo = ""; pend = []
                mun_cont = not nm or bool(re.search(r"\b(de|del|los|las|la|san|santa|hato|villa)$", sin(mun))); continue
            m = re.match(r"^(distrito municipal|d\.\s?m\.)\s+(?:de\s+)?(.+)$", l, re.I)
            if m and len(l) < 80 and "rd$" not in s:
                zona = "D. M. " + limpio(m.group(2)).title(); cod = sector = ""; modo = "S"; pend = []; continue
            m = re.match(r"^secci[oó]n\s*:?\s*(.*)$", l, re.I)
            if m and len(l) < 80 and "rd$" not in s and not re.search(r"\d{2,}", l):
                sector = limpio(m.group(1)).title(); cod = ""; modo = "P"; pend = []; ult_par = sector; continue
            if re.match(r"^parajes?\s*:?", s) and len(l) < 60: modo = "P"; pend = []; continue
            m = re.match(r"^(.{3,40}?)\s+parajes\s*:$", l, re.I)
            if m and "rd$" not in s: sector = limpio(m.group(1)).title(); cod = ""; modo = "P"; pend = []; ult_par = sector; continue
            m = re.match(r"^zona\s+(urban[ao]|rural|sub-?urbana|tur[ií]stica|costera)\b", l, re.I)
            if m and len(l) < 60:
                zona = ("Zona " + re.sub(r"(?i)urbano", "urbana", m.group(1))).capitalize(); modo = "S"; pend = []; continue
            m = re.match(r"^c[oó]digo\s*(?:(?:no\.?|n[uú]m\.?)\s*)*:?\s*([\d-]+)\s*(.*)$", l, re.I)
            if m:
                cod = m.group(1); sector = ""; modo = "S"; pend = []; l = m.group(2).strip(); s = sin(l); pre_v = None
                if not l: continue
            if re.match(r"^sector(es)?\s*:?$", s): modo = "S"; pend = []; continue      # encabezado de columna, no un sector
            m = re.match(r"^sector\s*:?\s*(?:sector\s*:?\s*)*(.+?)\s*(?:valor\s+promedio\s*(?:r\s?d\s?\$)?\s*" + NUM + r"?|r\s?d\s?\$\s*" + NUM + r"|(\d{1,3}(?:,\d{3})*\.\d{2}))?$", l, re.I)
            mc = m and re.match(r"^no\.?\s*([\d-]{3,})$", limpio(re.sub(r"\s*valor\s+promedio.*$", "", m.group(1), flags=re.I)), re.I)
            if mc:
                # «SECTOR: NO. 32-05-001 Valor promedio RD$ 2000.00» es el código; el nombre del sector viene en la línea siguiente
                cod = mc.group(1); sector = ""; modo = "S"; pend = []; cod_pend = True
                num = m.group(2) or m.group(3) or m.group(4); pre_v = valor(num) if num else None
                continue
            if m and not re.match(r"^sectores?\s+(de|que)\b", l, re.I):
                sector = limpio(re.sub(r"\s*valor\s+promedio.*$", "", m.group(1), flags=re.I)).title(); modo = "S"; pend = []
                f = emite("S", sector, None, False)
                num = m.group(2) or m.group(3) or m.group(4)
                if num: f["v"], d = valor(num); f["dud"] = f["dud"] or d
                elif pre_v: f["v"], d = pre_v; f["dud"] = f["dud"] or d      # «CÓDIGO … Valor promedio RD$ 1,500.00» y el sector en la línea siguiente
                else: f["_esp"] = True
                pre_v = None
                continue
            m = re.match(r"^valor\s+promedio\s*(?:r\s?d\s?\$)?\s*(?:/\s*m\s?[²2]\.?)?\s*" + NUM + r"?\s*$", l, re.I)
            if m:
                tgt = next((f for f in reversed(F) if f["cat"] == "S" and f["sector"] == sector and f.get("_esp")), None)
                if tgt is not None:
                    if m.group(1): tgt["v"], d = valor(m.group(1)); tgt["dud"] = tgt["dud"] or d; tgt.pop("_esp", None)
                    else: espera.append(tgt)
                elif m.group(1): pre_v = valor(m.group(1))
                continue
            if re.match(r"^comprende\b.*sub-?\s?sector(es)?\b", s) or re.match(r"^sub-?sectores", s):
                modo = "SS"; pend = []
                r = re.sub(r"^.*?sub-?\s?sector(?:es)?\s*(de)?\s*:?", "", l, flags=re.I).strip()
                if not r: continue
                l = r; s = sin(l)
            elif re.match(r"^comprende\b.*sectores", s): modo = "S"; pend = []; continue
            elif re.match(r"^comprende\b", s) and not re.search(r"\d", s): pend = []; continue
            elif re.match(r"^v[ií]as?\s+principal(es)?\b", s): modo = "V"; pend = []; via = ""; via_fresca = False; ult_tramo = False; v_tit = 0; continue
            elif re.match(r"^l[ií]mites?\b", s): modo = "L"; pend = []; continue
            if modo == "L":
                if re.match(r"^(al\s+)?(norte|sur|este|oeste)\b", s) or "rd$" not in s: continue
            # línea con valor
            m = V_RD.match(l)
            if not m and modo in ("SS", "V", "S", "P"):
                m2 = V_FIN.match(l)
                if m2: m = m2
            if m:
                nom = m.group(1); num = m.group(2); na = m.group(3) if m.re is V_RD else None
                pre_v = None; extra = []
                v, d = (valor(num) if num else (None, False))
                cat = {"SS": "SS", "V": "V", "P": "P"}.get(modo, "S")
                # «Valor Promedio» en una línea y «RD$ 4,000.00» en la siguiente
                if not limpio(nom) and cat == "S":
                    tgt = next((f for f in reversed(F[-3:]) if f["cat"] == "S" and f.get("_esp")), None)
                    if tgt is not None:
                        if num: tgt["v"], tgt["dud"] = v, d; tgt.pop("_esp", None)
                        elif not na and tgt not in espera: espera.append(tgt)
                        pend = []; continue
                # variantes de un paraje o sector: con frente a la carretera, interior, con playa…
                if VARIANTE.match(sin(limpio(nom))):
                    if pend: ult_par = limpio(pend[-1])
                    f = emite("T", ult_par, v, d, nom); pend = []
                    if num is None and not (m.re is V_RD and m.group(3)): espera.append(f)
                    continue
                sn = sin(limpio(nom))
                # tras unas vías «Calle X / Desde…», una lista en MAYÚSCULAS sin tipo de vía ni tramo es una lista de barrios, no de vías
                # tras las vías, una fila con valor que empieza por «Bo.», «Urb.», «Res.», «Centro»… y sin tramo abre la lista de barrios
                if cat == "V" and not pend and not via_fresca and " hasta " not in sn and re.match(r"^(bo\.?|barrio|urb\.?|urbanizacion|res\.?|residencial|ens\.?|ensanche|centro|reparto|proyecto|habitacional|batey|villa)\b", sn):
                    modo = cat = "S"; sector = ""
                if cat == "V" and re.match(r"^seccion\b", sn): modo = cat = "P"       # una sección rural con su valor cierra la lista de vías
                if cat == "V" and sn and v_tit >= 2 and not pend and not via_fresca and nom == nom.upper() and not TIPO_VIA.match(sn) and not DESDE.match(sn) and " hasta " not in sn:
                    modo = cat = "S"; sector = ""
                if cat == "V":
                    trs = [p for p in pend if re.match(r"^(desde|de la|hasta)", sin(p))]
                    m3 = re.match(r"^(.*?\S)\s+(desde\s+.+\bhasta\b.+)$", limpio(nom), re.I)
                    if DESDE.match(sn): f = emite("V", via or " ".join(pend), v, d, nom)
                    elif m3: via = limpio(m3.group(1)); f = emite("V", via, v, d, m3.group(2))            # «Autopista Duarte desde Laguna Salada hasta Jaibón»
                    elif " hasta " in sn and via and (via_fresca or ult_tramo): f = emite("V", via, v, d, nom)   # tramo sin «Desde»
                    elif " hasta " in sn and TIPO_VIA.match(sn):
                        a, b = re.split(r"\s+hasta\s+", limpio(nom), 1, flags=re.I); via = limpio(a); f = emite("V", via, v, d, "Hasta " + b)
                    elif not sn and len(trs) > 1:
                        # varios tramos en tanda y sus valores después: una fila por tramo, que se emparejan en orden
                        filas_t = [emite("V", via, v if k == 0 else None, d if k == 0 else False, t) for k, t in enumerate(trs)]
                        f = filas_t[0]; extra = filas_t[1:]
                    else:
                        if nom: via = limpio(" ".join(pend + [nom])) if pend and not re.match(r"^(desde|de la)", sin(pend[-1])) else limpio(nom)
                        f = emite("V", via if not nom else limpio(nom) if not pend else via, v, d, " ".join(trs))
                    ult_tramo = bool(f.get("tramo")); via_fresca = False
                    if via and via != via.upper() and TIPO_VIA.match(sin(via)): v_tit += 1
                else:
                    if not limpio(nom) and pend: nom = pend.pop(0)      # nombres en una tanda y valores en otra: se emparejan en orden
                    else: pend = []
                    f = emite(cat, nom, v, d); ult_par = f["nom"]
                    if cod_pend and cat == "S" and f["nom"]: sector = f["nom"]; f["sector"] = sector
                    cod_pend = False
                    ms = re.match(r"^secci[oó]n\s*:?\s+(.+?)(\s*\(?poblado\)?)?$", limpio(nom), re.I)
                    if ms and cat in ("S", "P"): sector = limpio(ms.group(1)).title(); modo = "P"
                if num is None and not na: espera.append(f)
                espera.extend(extra)
                if na: f["na"] = True
                if cat == "V": pend = []
                continue
            # línea sin valor: nombre pendiente (vía o nombre partido)
            if modo == "V":
                if re.match(r"^(desde|de la|del|hasta|entre)\b", s) and not (pend and re.match(r"^(de la|del)\b", s) and len(l.split()) <= 4): pend.append(l)
                elif pend and DESDE.match(sin(pend[-1])) and not TIPO_VIA.match(s) and len(l.split()) <= 5 and (re.match(r"^[a-záéíóúñ]", l) or SOLO_VALOR.match(sig(i))):
                    pend[-1] = pend[-1] + " " + l                                  # el tramo sigue en la línea siguiente («… hasta la Avenida Juan» / «XXIII»)
                elif via_fresca and via and not pend and (via.count("(") > via.count(")") or re.match(r"^[a-záéíóúñ]", l)):
                    via = limpio(via + ("" if re.match(r"^[a-záéíóúñ]", l) and not re.match(r"^(de|del|la|las|los|el|y|e|a)\b", s) else " ") + l)   # el nombre sigue en la línea siguiente
                else: via = limpio(l); pend = []; via_fresca = True
            elif cod_pend and modo == "S" and len(l) < 70:
                sector = limpio(l).title(); f = emite("S", sector, None, False); cod_pend = False
                if pre_v: f["v"], d = pre_v; f["dud"] = f["dud"] or d
                else: f["_esp"] = True
                pre_v = None
            elif modo in ("SS", "S", "P"):
                if len(l) < 70 and not re.match(r"^(al\s+)?(norte|sur|este|oeste)\b", s): pend = (pend + [l])[-12:]
    F = [f for f in F if not f.get("_fuera")]
    for f in F: f.pop("_esp", None)
    return F, diag


# ---------------------------------------------------------------- descarga
def pedir(u):
    for i in range(3):
        try:
            r = requests.get(u, headers=UA, timeout=150)
            if r.status_code == 200: return r
            err = f"HTTP {r.status_code}"
        except requests.RequestException as e: err = e
        time.sleep(5 * (i + 1))
    raise RuntimeError(f"{u}: {err}")


def listado():
    """{id: {cat, tit}} de los PDF de la página de índices y sus secciones."""
    D = {}
    for c, p in CATS.items():
        for q in ("", "?start=20", "?start=40"):
            try: t = pedir(B + p + q).text
            except Exception as e:
                print("No se pudo leer la lista", c, q, e); continue
            n = 0
            for m in re.finditer(r'href="[^"]*download=(\d+)[^"]*"', t):
                ctx = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "\x01", t[max(0, m.start() - 1500):t.rfind("<", 0, m.start())])))
                tit = [x.strip() for x in ctx.split("\x01") if x.strip() and x.strip().lower() != "descargar"]
                tit = limpio(re.sub(r"\.pdf$", "", tit[-1]).replace("índices de precios vencidos", "")) if tit else ""
                n += 1
                if m.group(1) not in D: D[m.group(1)] = {"cat": c, "tit": tit}
            if n < 20: break
    return D


def texto_pdf(b):
    import pypdf, logging, warnings
    logging.disable(logging.CRITICAL); warnings.filterwarnings("ignore")
    T = []
    for p in pypdf.PdfReader(io.BytesIO(b)).pages:
        try: T.append(p.extract_text() or "")
        except Exception: T.append("")
    return T


def abiertos():
    """CSV de datos abiertos: {id: {slug, ctx, txt}}"""
    C = {}
    for q in ("", "?start=20"):
        try: t = pedir(A + q).text
        except Exception as e:
            print("Datos abiertos no disponibles:", e); break
        for m in re.finditer(r'href="[^"]*download=(\d+):([^"&]*)', t):
            if m.group(1) in C: continue
            ctx = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t[max(0, m.start() - 2500):m.start()])))[-300:]
            try: b = pedir(A + "?download=" + m.group(1) + ":x").content
            except Exception: continue
            if b[:2] == b"PK" or b[:4] == b"%PDF": continue
            for enc in ("utf-8-sig", "latin-1"):
                try: tx = b.decode(enc); break
                except UnicodeDecodeError: pass
            C[m.group(1)] = {"slug": m.group(2), "ctx": ctx, "txt": tx}
    return C


def provincia(t):
    s = sin(t)
    for k, p, m in PROV:
        if k in s: return p, m
    return None, ""


# ---------------------------------------------------------------- lectura
def resolucion(pags):
    """Resolución más repetida en los encabezados -> (texto, año)"""
    import collections
    c = collections.Counter(re.sub(r"\s+", "", x) for x in re.findall(r"[Rr]esoluci[oó]n\s*(?:[Nn]o\.?|N[úu]m\.?)?\s*(\d{3}\s*-\s*\d{2,4})\b", "\n".join(pags or [])))
    if not c: return "", None
    r, n = c.most_common(1)[0]
    if n < 3: return "", None
    y = int(r.split("-")[1]); y = y + 2000 if y < 100 else y
    return ("Resolución " + r, y) if 2000 <= y <= datetime.date.today().year else ("", None)


def lee_csv(txt, prov0, mun0):
    """Filas de un CSV de datos abiertos (mismas columnas que parsea)."""
    sep = ";" if txt.splitlines()[0].count(";") > txt.splitlines()[0].count(",") else ","
    R = list(csv.reader(io.StringIO(txt), delimiter=sep))
    h = [sin(x) for x in R[0]]
    ip = h.index("provincia") if "provincia" in h else None
    ic = next(i for i, x in enumerate(h) if x.startswith("codigo")); ik = h.index("categoria"); inom = h.index("nombre")
    iv = next(i for i, x in enumerate(h) if x.startswith("valor"))
    F, sector, cod = [], "", ""
    for r in R[1:]:
        if len(r) <= iv or not limpio(r[inom]): continue
        k, nom = sin(r[ik]), limpio(r[inom])
        cat = "S" if k.startswith("sector") else "SS" if k.startswith("sub") else "V" if k.startswith("v") else "S"
        if cat == "S": sector, cod = nom.title(), limpio(r[ic]) if sin(r[ic]) != "no definido" else ""
        t = limpio(r[iv]); v, d = (None, False) if not re.search(r"\d", t) else valor(t.replace(" ", ""))
        tramo = ""
        if cat == "V":
            m = re.match(r"^(.*?)\s+((?:desde|de la|del)\b.*)$", nom, re.I)
            if m: nom, tramo = m.group(1), m.group(2)
        p, mm = (provincia(r[ip]) if ip is not None else (prov0, mun0))
        F.append({"prov": p or prov0, "mun": mm or mun0, "zona": "", "cod": cod, "sector": sector, "cat": cat, "nom": nom.title() if cat == "S" else nom, "tramo": tramo, "v": v, "dud": bool(d)})
    return F


def tarifa(pags):
    """Tarifa de costo de construcción: [{cat, car, filas: [[descripción, valor]]}]"""
    T, cur = [], None
    for l in "\n".join(pags or []).split("\n"):
        l = limpio(l)
        if not l: continue
        m = re.match(r"^CATEGOR[IÍ]A\s*:?\s*(.+)$", l, re.I)
        if m: cur = {"cat": m.group(1).title(), "car": "", "filas": [], "nota": ""}; T.append(cur); continue
        if cur is None: continue
        if re.match(r"^caracter[ií]sticas", l, re.I): cur["car"] = limpio(re.sub(r"^caracter[ií]sticas\s*:?", "", l, flags=re.I)); cur["_c"] = 1; continue
        if re.match(r"^nota", l, re.I): cur["nota"] = l; continue
        if re.match(r"^(valor|paredes)\b", l, re.I): cur.pop("_c", None); continue
        m = re.match(r"^(.*?\D)\s+(\d{1,3}(?:,\d{3})*\.\d{2})$", l)
        if m: cur.pop("_c", None); cur["filas"].append([limpio(m.group(1)), float(m.group(2).replace(",", ""))])
        elif cur.get("_c"): cur["car"] += " " + l
    for c in T: c.pop("_c", None)
    return [c for c in T if c["filas"]]


def clave(n):
    """Nombre de sector normalizado para casar ediciones (Ens. Naco = Ensanche Naco = Naco)."""
    s = sin(n)
    s = re.sub(r"\bvalor promedio\b.*$", "", s)
    s = re.sub(r"^(sector|de|del|el sector|ensanche|ens\.?|urbanizacion|urb\.?|residencial|res\.?|barrio|bo\.?)\s+", "", s)
    s = re.sub(r"^(de|del)\s+", "", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def construye(DOC, CSV):
    docs, filas = [], []
    def agrega(d, F):
        d["n"] = sum(1 for f in F if f["v"] is not None); d["dud"] = sum(1 for f in F if f["dud"]); k = len(docs); docs.append(d)
        for f in F: f["d"] = k; filas.append(f)
    for i, d in sorted(DOC.items(), key=lambda x: int(x[0])):
        url = B + "?download=" + i
        if d["cat"] == "res" or i in ESCANEADOS or not d.get("pags"):
            if d["cat"] == "tarifa": continue
            docs.append({"id": i, "tit": d["tit"], "cat": "res" if d["cat"] == "res" else "esc" if i in ESCANEADOS else d["cat"], "prov": provincia(d["tit"])[0],
                         "anio": ESCANEADOS.get(i), "url": url, "n": 0, "dud": 0}); continue
        if d["cat"] == "tarifa": continue
        if i in HIST: prov, mun, anio, res = HIST[i]
        else:
            prov, mun = provincia(d["tit"]); res, anio = resolucion(d["pags"])
            if d["cat"] == "venc": anio = None
        if not prov:
            print("Sin provincia:", i, d["tit"]); continue
        F, g = parsea(d["pags"], mun)
        for f in F:
            f["prov"] = prov
            if len(f["mun"]) <= 3 or (prov.startswith(f["mun"] + " ") and f["mun"] != prov): f["mun"] = ""   # nombre de municipio partido en dos líneas
            f["mun"] = re.sub(r"\s+(valor\b.*|zona\s+(rural|urbana))$", "", re.sub(r"\s*\(.*?\)\s*$", "", re.sub(r"^De\s+", "", f["mun"])), flags=re.I).strip()
            if f["mun"] == prov and prov in CABECERA: f["mun"] = ""
            f["mun"] = f["mun"] or mun or CABECERA.get(prov, prov)
        agrega({"id": i, "tit": d["tit"], "cat": d["cat"], "prov": prov, "anio": anio, "res": res, "url": url, "pags": len(d["pags"])}, F)
    # datos abiertos: se usa el consolidado (trae provincia y periodo) si existe; si no, los archivos sueltos
    cons = next((c for c in CSV.values() if sin(c["txt"].splitlines()[0]).startswith("provincia")), None)
    for k, c in (CSV.items() if cons is None else [("da", cons)]):
        prov, mun = provincia(c["ctx"][-60:] + " " + c["slug"]) if cons is None else (None, "")
        try: F = lee_csv(c["txt"], prov, mun)
        except Exception as e:
            print("CSV ilegible", k, e); continue
        por = {}
        for f in F: por.setdefault(f["prov"], []).append(f)
        for p, L in por.items():
            if not p: continue
            for f in L: f["mun"] = f["mun"] if f["mun"] and not (f["mun"] == p and p in CABECERA) else CABECERA.get(p, p)
            agrega({"id": "csv-" + sin(p).replace(" ", "-"), "tit": f"Índice de precios {p} · datos abiertos 2015-2020", "cat": "csv", "prov": p, "anio": 2017, "res": "Periodo 2015-2020",
                    "url": A}, L)
    # un mismo municipio escrito con y sin tilde («Yamasa» y «Yamasá») queda con una sola forma: la que lleva tilde, o la más frecuente
    var = {}
    for f in filas:
        if f.get("mun"): var.setdefault((docs[f["d"]]["prov"], sin(f["mun"])), collections.Counter())[f["mun"]] += 1
    mejor = {k: max(c, key=lambda n: (sum(1 for ch in n if ord(ch) > 127), c[n])) for k, c in var.items()}
    # nombre de municipio partido en dos líneas («Sabana» + «Grande de Palenque»): si es el comienzo de un solo municipio de la provincia, es ese
    porp = {}
    for (p, k), n in mejor.items(): porp.setdefault(p, []).append((k, n))
    for p, L in porp.items():
        for k, n in L:
            c = [n2 for k2, n2 in L if k2 != k and k2.startswith(k + " ")]
            if len(k.split()) == 1 and len(c) == 1 and sin(p) != k: mejor[(p, k)] = c[0]
        # el nombre largo y el corto de un mismo municipio («Santa Cruz de Barahona» y «Barahona»): queda el corto
        for k, n in L:
            c = [n2 for k2, n2 in L if k2 != k and k.endswith(" de " + k2)]
            if len(c) == 1: mejor[(p, k)] = c[0]
    for f in filas:
        if f.get("mun"): f["mun"] = mejor[(docs[f["d"]]["prov"], sin(f["mun"]))]
    return docs, filas


def resumen(docs, filas):
    """Por provincia: estado, año, mediana de los sectores urbanos del primer municipio del índice, máximo y series."""
    P, S = {}, []
    for k, d in enumerate(docs):
        if d["cat"] not in ("vig", "venc") or not d.get("prov"): continue
        L = [f for f in filas if f["d"] == k and f["cat"] == "S" and f["v"] and not f["dud"] and "rural" not in sin(f["zona"]) and not f["zona"].startswith("D. M.")]
        if not L: continue
        e = P.setdefault(d["prov"], {"estado": "vigente" if d["cat"] == "vig" else "vencido", "anios": [], "docs": [], "urb": [], "max": None})
        if d["cat"] == "vig" and e["estado"] == "vencido": e.update({"estado": "vigente", "anios": [], "docs": [], "urb": [], "max": None})
        if d["cat"] == "venc" and e["estado"] == "vigente": continue
        m0 = L[0]["mun"]
        e["docs"].append(k); e["anios"].append(d.get("anio")); e["urb"] += [f["v"] for f in L if f["mun"] == m0]
        mx = max(L, key=lambda f: f["v"])
        if e["max"] is None or mx["v"] > e["max"][0]: e["max"] = [mx["v"], mx["nom"], mx["mun"]]
    for p, e in P.items():
        e["med"] = statistics.median(e["urb"]) if e["urb"] else None; e["n"] = len(e.pop("urb"))
        a = [x for x in e["anios"] if x]; e["anio"] = max(a) if a else None; del e["anios"]
    # series por sector: ediciones con año de la misma provincia y municipio, casadas por nombre normalizado
    # Los CSV de datos abiertos no traen municipio: un nombre solo se casa si es único en la provincia en todas las ediciones.
    ed, rep = {}, {}
    for f in filas:
        d = docs[f["d"]]
        if f["cat"] != "S" or not f["v"] or f["dud"] or not d.get("anio") or d["cat"] == "venc": continue
        k = (d["prov"], clave(f["nom"]))
        if not k[1]: continue
        ms = rep.setdefault(k, {}).setdefault(d["anio"], set()); ms.add(sin(f["mun"]) if d["cat"] != "csv" else "?" + f["cod"])
        ed.setdefault(k, {}).setdefault(d["anio"], (f["v"], f["nom"], f["mun"], d["cat"]))
    for (prov, k), E in ed.items():
        if len(E) < 2 or any(len(m) > 1 for m in rep[(prov, k)].values()): continue
        ys = sorted(E); ult = next((E[y] for y in reversed(ys) if E[y][3] != "csv"), E[ys[-1]])
        S.append({"prov": prov, "mun": ult[2], "n": ult[1], "p": ys, "v": [E[y][0] for y in ys]})
    S.sort(key=lambda s: (s["prov"], s["mun"], s["n"]))
    return P, S


# Correcciones puntuales a un valor publicado con un error evidente. Cada una dice qué publica Catastro y con qué se sustituye.
# Solo se aplica al índice vigente y mientras siga publicando ese mismo valor (si Catastro lo corrige, la corrección deja de actuar),
# y queda anotada en «ajustes» para que la terminal muestre el valor publicado junto al usado.
AJUSTES = [
    {"prov": "Distrito Nacional", "sector": "Piantini", "cat": "V", "nom": "Avenida Abraham Lincoln", "publicado": 5000.0, "regla": "media_ss",
     "motivo": "Las demás vías de Piantini van de RD$40,000 a RD$60,000 por m² y la edición de 2017 daba RD$35,000 a esta avenida."},
]

def ajusta(docs, filas):
    """Aplica AJUSTES. «media_ss»: promedio simple de los subsectores del mismo sector en el mismo documento."""
    A = []
    for a in AJUSTES:
        for f in filas:
            d = docs[f["d"]]
            if d.get("cat") != "vig" or d.get("prov") != a["prov"] or f["cat"] != a["cat"] or f["sector"] != a["sector"] or f["nom"] != a["nom"] or f["v"] != a["publicado"]: continue
            base = [g["v"] for g in filas if g["d"] == f["d"] and g["cat"] == "SS" and g["sector"] == a["sector"] and g["v"] and not g["dud"]]
            if len(base) < 3: continue
            v = float(round(sum(base) / len(base)))
            A.append({"d": f["d"], "sector": f["sector"], "nom": f["nom"], "tramo": f["tramo"], "publicado": a["publicado"], "v": v, "n": len(base), "regla": a["regla"], "motivo": a["motivo"]})
            f["v"] = v
    return A

def main():
    subir = "--no-subir" not in sys.argv
    cache = sys.argv[sys.argv.index("--cache") + 1] if "--cache" in sys.argv else None
    if subir:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import supa
    if cache:
        J = json.load(gzip.open(cache)); DOC, CSV = J["doc"], J["csv"]
        for d in DOC.values(): d["tit"] = limpio(re.sub(r"<a .*$", "", d["tit"]).replace("índices de precios vencidos", ""))
        for i in ("89", "38"): DOC[i]["cat"] = "vig"   # el caché de prueba los traía mal clasificados
    else:
        DOC = listado()
        if not DOC: raise SystemExit("Catastro: no se pudo leer la lista de índices.")
        firma = hashlib.sha1(json.dumps([VER, sorted((i, d["cat"], d["tit"]) for i, d in DOC.items())]).encode()).hexdigest()
        if subir and "--forzar" not in sys.argv and supa.bajar_archivo("estado/catastro_lista.txt", "data/catastro_lista.txt"):
            ant, _, cuando = open("data/catastro_lista.txt").read().strip().partition("|")
            if ant == firma:
                print("Catastro: la lista de índices no cambió."); return
        for i, d in DOC.items():
            if d["cat"] == "res" or i in ESCANEADOS: continue
            try:
                b = pedir(B + "?download=" + i).content
                d["pags"] = texto_pdf(b) if b[:4] == b"%PDF" else None
            except Exception as e: print("No se pudo leer", i, d["tit"], e)
        CSV = abiertos()
    docs, filas = construye(DOC, CSV)
    AJ = ajusta(docs, filas)
    for a in AJ: print("ajuste:", a["sector"], "·", a["nom"], "·", a["tramo"], "· publicado", a["publicado"], "→", a["v"], f"(promedio de {a['n']} subsectores)")
    P, S = resumen(docs, filas)
    tar = next((tarifa(d["pags"]) for d in DOC.values() if d["cat"] == "tarifa" and d.get("pags")), [])
    tar_u = next((B + "?download=" + i for i, d in DOC.items() if d["cat"] == "tarifa"), None)
    for d in docs: print(f"{d['id']:>18} {d['cat']:5} {str(d.get('anio') or ''):5} {d.get('res', '')[:22]:22} filas {d['n']:5} dudosas {d['dud']:4} | {d.get('prov')} · {d['tit'][:50]}")
    print("provincias:", len(P), {p: (e["estado"], e["anio"], e["med"], e["max"][0]) for p, e in P.items()})
    print("series:", len(S), "· con 4 o más cortes:", sum(1 for s in S if len(s["p"]) >= 4), "· tarifa:", [(c["cat"], len(c["filas"])) for c in tar])
    if len(P) < 20: raise SystemExit("Catastro: se leyeron muy pocas provincias; no se publica.")
    # tabla compacta: cadenas repetidas (municipio, zona, sector) van a un diccionario
    dic, ix = [], {}
    def k(s):
        if s not in ix: ix[s] = len(dic); dic.append(s)
        return ix[s]
    R = [[f["d"], k(f["mun"]), k(f["zona"]), f["cod"], k(f["sector"]), f["cat"], f["nom"], f["tramo"], f["v"], 1 if f["dud"] else 0] for f in filas if f["v"] is not None or f.get("na")]
    M = {"fuente": FTE, "titulo": "Valor del suelo (Catastro)", "url": B, "docs": docs, "dic": dic, "cols": ["d", "mun", "zona", "cod", "sector", "cat", "nom", "tramo", "v", "dud"],
         "filas": R, "prov": P, "series": S, "tarifa": tar, "tarifa_url": tar_u, "ajustes": AJ}
    M["hash"] = hashlib.sha1(json.dumps(M, sort_keys=True).encode()).hexdigest()
    M["actualizado"] = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-4))).strftime("%Y-%m-%d %H:%M")
    os.makedirs("data/out", exist_ok=True)
    crudo = json.dumps(M, ensure_ascii=False, separators=(",", ":")).encode()
    open(OUT, "wb").write(crudo); open(OUT + ".gz", "wb").write(gzip.compress(crudo, 9))
    print("catastro.json", len(crudo) // 1024, "KB · comprimido", os.path.getsize(OUT + ".gz") // 1024, "KB ·", len(R), "filas")
    if not subir or cache: return
    supa.subir_archivo(OUT + ".gz", "catastro.json.gz")
    open("data/catastro_lista.txt", "w").write(firma + "|" + datetime.date.today().isoformat()); supa.subir_archivo("data/catastro_lista.txt", "estado/catastro_lista.txt")
    print("Subido catastro.json.")


if __name__ == "__main__":
    main()
