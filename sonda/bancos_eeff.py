"""
Robot de ESTADOS FINANCIEROS de las entidades financieras (para la ficha por entidad de BCO).

La Superintendencia de Bancos no publica los estados de cada entidad como archivos: cada banco los publica en su
propio sitio (estados auditados anuales y estados trimestrales, por norma de la SB). Este robot visita el sitio de
cada entidad, busca la página de información financiera (enlaces con «estados financieros», «información
financiera», «transparencia», «inversionistas»…) y recoge los PDF/Excel de estados financieros.

Reglas: un solo intento por sitio, sin saltar verificaciones de Cloudflare ni de otros sistemas anti‑robots (si
un sitio las tiene, se anota y se deja). User-Agent honesto. Corre como mucho una vez al día.

Salida: data/out/bancos_eeff.json  →  {"archivos": [...], "sitios": {entidad: {"web":..., "estado":..., "n":...}}}
Uso: python scripts/bancos_eeff.py [--no-subir] [--forzar] [--solo ENTIDAD]
"""
import datetime, gzip, hashlib, html, json, os, re, sys, unicodedata, urllib.parse
import requests

UA = {"User-Agent": "Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
MM = ["ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC"]
MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
         "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
# Entidad (como la nombra la API de la SB) → sitio web oficial. Si un sitio no responde o cambia, se anota en «sitios».
SITIOS = {
    "BANRESERVAS": "https://www.banreservas.com", "POPULAR": "https://popularenlinea.com", "BHD": "https://www.bhd.com.do",
    "APAP": "https://www.apap.com.do", "SANTA CRUZ": "https://www.bsc.com.do", "SCOTIABANK": "https://www.scotiabank.com.do",
    "CIBAO": "https://www.cibao.com.do", "PROMERICA": "https://www.promerica.com.do/quienes-somos/publicaciones-institucionales/estados-financieros/", "CARIBE": "https://www.bancocaribe.com.do",
    "BANESCO": "https://www.banesco.com.do", "LA NACIONAL": "https://www.alnap.com.do", "BDI": "https://www.bdi.com.do",
    "BLH": "https://www.blh.com.do", "LAFISE": "https://www.lafise.com/blrd", "VIMENCA": "https://www.bancovimenca.com",
    "ADEMI": "https://www.bancoademi.com.do", "CITIBANK": "https://www.citibank.com/icg/sa/latam/dominicanrepublic",
    "BANFONDESA": "https://www.banfondesa.com.do", "MOTOR CREDITO": "https://www.motorcredito.com.do", "QIK BANCO DIGITAL": "https://www.qik.do",
    "ALAVER": "https://www.alaver.com.do", "ADOPEM": "https://www.bancoadopem.com.do", "DUARTE": "https://www.asociacionduarte.com.do",
    "JMMB": "https://www.jmmb.com.do", "MOCANA": "https://www.asociacionmocana.com.do", "BONAO": "https://www.abonap.com.do",
    "UNION": "https://www.bancounion.com.do", "ROMANA": "https://www.aromana.com.do", "PERAVIA": "https://www.asociacionperavia.com.do",
    "CONFISA": "https://www.confisa.com.do", "BANCO BACC": "https://www.bacc.do", "MAGUANA": "https://www.amaguana.com.do",
    "ATLANTICO": "https://www.bancoatlantico.com.do", "FIHOGAR": "https://www.fihogar.com.do", "BANCOTUI": "https://www.bancotui.com.do",
    "LEASCONFISA": "https://www.leasconfisa.com.do", "GRUFICORP": "https://www.gruficorp.com.do", "OPTIMA": "https://www.bancooptima.com.do",
    "BONANZA": "https://bonanzabanco.com.do/estados-auditados/", "COFACI": "https://www.cofaci.com.do", "NORPRESA": "https://www.norpresa.com.do",
}
CLAVE_PAG = re.compile(r"estados?[\s_-]*financier|informaci[oó]n[\s_-]*financier|transparencia|inversionista|gobierno[\s_-]*corporativo|"
                       r"informes?[\s_-]*(anual|financier)|memoria|publicaciones|reportes?[\s_-]*financier|financial", re.I)
CLAVE_DOC = re.compile(r"estado|financier|auditad|balance|situaci[oó]n|resultado|trimestr|financial|memoria|informe[\s_-]*anual", re.I)


def sin(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def periodo(t):
    t = sin(urllib.parse.unquote(t))
    ys = [y for y in re.findall(r"(?<!\d)((?:19|20)\d\d)(?!\d)", t) if "2000" <= y <= str(datetime.date.today().year + 1)]
    if not ys: return "", ""
    y = ys[-1]
    m = [MESES[w] for w in re.findall("|".join(sorted(MESES, key=len, reverse=True)), t)]
    q = re.search(r"\b(?:t|q|trimestre\s*)([1-4])\b|([1-4])(?:er|do|ro|to)?\s*trimestre", t)
    if m: return f"{MM[m[-1] - 1]}-{y}", f"{y}-{m[-1]:02d}"
    if q:
        n = int(q.group(1) or q.group(2)); return f"T{n}-{y}", f"{y}-{n * 3:02d}"
    return y, y


def tipo(t, yk=""):
    """Tipo de documento, para que cada uno vaya a su estante: auditados, trimestrales, mensuales, memorias u otros."""
    t = sin(urllib.parse.unquote(t))
    con = " consolidados" if re.search(r"(?<!no )consolidad|consolidated", t) else ""
    if re.search(r"memoria|informe anual|annual report", t): return "Memoria anual"
    if re.search(r"monitor|boletin|presentaci|calificaci|rating|prospecto|hecho relevante|indicadores", t): return "Otros informes financieros"
    if "auditad" in t or "audited" in t: return "Estados financieros auditados" + con
    if re.search(r"trimestr|quarter|\bq[1-4]\b|\bt[1-4]\b", t): return "Estados financieros trimestrales" + con
    m = yk[5:7] if len(yk) == 7 else ""
    if m in ("03", "06", "09"): return "Estados financieros trimestrales" + con
    if m == "12" or (not m and yk): return "Estados financieros anuales" + con
    if m: return "Estados financieros mensuales" + con
    return "Estados financieros" + con


def enlaces(base, txt):
    out = []
    for a in re.finditer(r'<a\b[^>]*href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', txt, re.I | re.S):
        h = urllib.parse.urljoin(base, html.unescape(a.group(1).strip()))
        t = html.unescape(re.sub(r"<[^>]+>|\s+", " ", a.group(2))).strip()
        out.append((h, t))
    return out


def bloqueado(r):
    t = r.text[:3000] if "text" in r.headers.get("content-type", "") else ""
    return r.headers.get("cf-mitigated") == "challenge" or "Just a moment" in t or "captcha" in sin(t)[:2000] and r.status_code in (403, 429, 503)


def visitar(S, ent, web, max_pag=12):
    host = urllib.parse.urlparse(web).netloc.replace("www.", "")
    try: r = S.get(web, timeout=30)
    except Exception as e: return [], f"sin respuesta ({type(e).__name__})"
    if bloqueado(r): return [], "protegido contra robots (no se intenta saltar)"
    if r.status_code >= 400: return [], f"error {r.status_code}"
    cola = [(h, t) for h, t in enlaces(r.url, r.text) if host in urllib.parse.urlparse(h).netloc and CLAVE_PAG.search(h + " " + t)]
    vistas, docs = {r.url}, {}
    def junta(base, txt):
        for h, t in enlaces(base, txt):
            if re.search(r"\.(pdf|xlsx?)(\?|$)", h, re.I) and CLAVE_DOC.search(urllib.parse.unquote(h) + " " + t):
                docs.setdefault(h, t)
    junta(r.url, r.text)
    n = 0
    while cola and n < max_pag:
        h, t = cola.pop(0)
        if h in vistas or re.search(r"\.(pdf|xlsx?|jpg|png|zip)(\?|$)", h, re.I): continue
        vistas.add(h); n += 1
        try: x = S.get(h, timeout=30)
        except Exception: continue
        if x.status_code >= 400 or bloqueado(x): continue
        junta(x.url, x.text)
        for h2, t2 in enlaces(x.url, x.text):
            if host in urllib.parse.urlparse(h2).netloc and CLAVE_PAG.search(h2 + " " + t2) and h2 not in vistas: cola.append((h2, t2))
    A = []
    for h, t in docs.items():
        nombre = urllib.parse.unquote(h.rsplit("/", 1)[-1].split("?")[0])
        ref = f"{t} {nombre}"
        yy, yk = periodo(ref)
        A.append({"g": ent, "t": tipo(ref, yk) + " — sitio de la entidad", "p": yy, "y": yy, "yk": yk, "u": h, "x": nombre.rsplit(".", 1)[-1].lower()[:4] if "." in nombre else "pdf",
                  "d": (t if len(t) > 4 else nombre)[:120]})
    return A, f"{len(A)} archivos" if A else "no se encontraron estados financieros en el sitio"


SB = "https://sb.gob.do/supervisados/entidades-de-intermediacion-financiera/"
SB_ENT = {"alaver": "ALAVER", "asociacion-cibao": "CIBAO", "asociacion-la-nacional": "LA NACIONAL", "asociacion-popular": "APAP",
          "banco-ademi": "ADEMI", "banco-adopem": "ADOPEM", "banco-agricola": "AGRICOLA", "banco-bdi": "BDI", "banco-bhd": "BHD",
          "banco-caribe": "CARIBE", "banco-lafise": "LAFISE", "banco-lopez-de-haro": "BLH", "banco-popular": "POPULAR",
          "banco-promerica": "PROMERICA", "banco-santa-cruz": "SANTA CRUZ", "banco-vimenca": "VIMENCA", "bandex": "BANDEX",
          "banesco": "BANESCO", "banfondesa": "BANFONDESA", "banreservas": "BANRESERVAS", "citibank": "CITIBANK",
          "motor-credito": "MOTOR CREDITO", "qik-banco-digital": "QIK BANCO DIGITAL", "scotiabank": "SCOTIABANK"}


def superintendencia(S):
    """Estados financieros auditados y memorias anuales que la SB publica en la ficha de cada entidad."""
    try: r = S.get(SB, timeout=60)
    except Exception as e: return [], {}
    slugs = sorted(set(re.findall(r"entidades-de-intermediacion-financiera/([a-z0-9-]+)/", r.text)))
    A, est = [], {}
    for sl in slugs:
        ent = SB_ENT.get(sl, sl.replace("-", " ").upper())
        try: x = S.get(SB + sl + "/", timeout=60)
        except Exception: est[ent] = "SB: sin respuesta"; continue
        if x.status_code >= 400 or bloqueado(x): est[ent] = f"SB: error {x.status_code}"; continue
        cont = [(m.start(), m.group(1)) for m in re.finditer(r'id=["\'](\w+?)_tile_cards_container', x.text)]
        n, vistos = 0, set()
        for m in re.finditer(r'<a\b[^>]*href=["\']([^"\']*/media/[^"\']+\.(pdf|xlsx?))["\'][^>]*>(.*?)</a>', x.text, re.I | re.S):
            c = [k for p0, k in cont if p0 < m.start()]
            txt = html.unescape(re.sub(r"<[^>]+>|\s+", " ", m.group(3))).strip()
            yy, yk = periodo(txt + " " + m.group(1))
            # La ficha muestra primero la pestaña de estados financieros y luego la de memorias anuales, con los mismos cortes
            t = "Memoria anual" if (c and c[-1].startswith("annual")) or (not c and yk in vistos) else "Estados financieros auditados"
            vistos.add(yk)
            A.append({"g": ent, "t": t + " — Superintendencia de Bancos", "p": yy, "y": yy, "yk": yk, "u": urllib.parse.urljoin(SB, m.group(1)), "x": m.group(2).lower(),
                      "d": f"{t} · {txt.replace('.pdf', '')} · publicado por la Superintendencia de Bancos"[:120]})
            n += 1
        est[ent] = f"SB: {n} archivos"
    return A, est


def main():
    subir = "--no-subir" not in sys.argv
    solo = sys.argv[sys.argv.index("--solo") + 1] if "--solo" in sys.argv else None
    if subir:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import supa
        if "--forzar" not in sys.argv and supa.bajar_archivo("estado/bancos_eeff_ult.txt", "data/beeff_ult.txt"):
            u = open("data/beeff_ult.txt").read().strip()
            if (datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(u)).total_seconds() < 20 * 3600:
                print("Estados financieros de los bancos revisados hace menos de 20 horas."); return
    S = requests.Session(); S.headers.update(UA)
    A, sit = [], {}
    if not solo:
        A, sbe = superintendencia(S)
        for ent, e in sbe.items(): print(f"{ent:18} {e}")
    for ent, web in SITIOS.items():
        if solo and ent != solo: continue
        docs, est = visitar(S, ent, web)
        A += docs; sit[ent] = {"web": web, "estado": est, "n": len(docs)}
        print(f"{ent:18} {est}")
    for ent, e in (sbe.items() if not solo else []):
        k = int(re.sub(r"\D", "", e) or 0)
        d = sit.setdefault(ent, {"web": SB, "estado": "", "n": 0})
        d["estado"] = (d["estado"] + " · " if d["estado"] else "") + e; d["n"] += k
    A.sort(key=lambda a: (a["g"], a["yk"]), reverse=True)
    M = {"grupos": [], "archivos": A, "sitios": sit, "actualizado": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-4))).strftime("%Y-%m-%d %H:%M")}
    os.makedirs("data/out", exist_ok=True)
    crudo = json.dumps(M, ensure_ascii=False, separators=(",", ":")).encode()
    open("data/out/bancos_eeff.json.gz", "wb").write(gzip.compress(crudo, 9))
    print("Total:", len(A), "archivos de", sum(1 for v in sit.values() if v["n"]), "entidades ·", len(gzip.compress(crudo, 9)) // 1024, "KB comprimido")
    if subir and not solo:
        supa.subir_archivo("data/out/bancos_eeff.json.gz", "bancos_eeff.json.gz")
        open("data/beeff_ult.txt", "w").write(datetime.datetime.now(datetime.timezone.utc).isoformat())
        supa.subir_archivo("data/beeff_ult.txt", "estado/bancos_eeff_ult.txt")


if __name__ == "__main__":
    main()
