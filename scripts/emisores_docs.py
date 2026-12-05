"""
Documentos publicados por cada emisor en su propio sitio web (sección de inversionistas, estados financieros,
hechos relevantes, gobierno corporativo), para la sección EMISORES.
Para cada emisor se parte de su página de inversionistas (o de la portada) y se siguen solo los enlaces del mismo
sitio cuyo texto o dirección habla de inversionistas, estados financieros, hechos relevantes, etc. (hasta 2 niveles,
máximo 30 páginas por emisor). Se guardan los enlaces a documentos (PDF, Excel, Word) con su texto y se clasifican
en categorías al estilo de CapitalIQ. No se descarga el contenido de los documentos: se enlaza el original.
Si un sitio devuelve un desafío (Cloudflare u otro) o un error, se salta; no se intenta evitar la protección.
Sale emdocs.json.gz. Revisión semanal; solo se publica si cambió algo.
Uso: python scripts/emisores_docs.py [--no-subir] [--forzar] [CODIGO ...]
"""
import datetime, gzip, hashlib, html, json, os, re, sys, time, unicodedata, urllib.parse as U
from concurrent.futures import ThreadPoolExecutor
import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
# código del emisor en Ámbar → páginas de inicio (inversionistas primero)
CFG = {
    "CEPM": ["https://cepm.com.do/inversionistas/"],
    "ITABO": ["https://itabo.com.do/estados-financieros/", "https://itabo.com.do/hechos-relevantes/", "https://itabo.com.do/recurso-para-el-inversionistas/", "https://itabo.com.do/resumen-de-informes-financieros/"],
    "HAINAINVES": ["https://www.egehaina.com/inversionistas"],
    "DPP": ["https://www.aesdominicana.com.do/", "https://aesdominicana.com.do/"],
    "ENADOM": ["https://enadom.com/", "https://www.enadom.com.do/"],
    "GULF": ["https://gulfstreampetroleum.com.do/", "https://www.gulfstream.com.do/"],
    "HIT": ["https://www.hit.com.do/"],
    "CMD": ["https://consorciominerodominicano.com/", "https://www.cmd.com.do/"],
    "ACEST": ["https://estrella.com.do/inversionistas/", "https://estrella.com.do/"],
    "INGEST": ["https://estrella.com.do/inversionistas/", "https://estrella.com.do/"],
    # Parval guarda sus estados en la biblioteca de medios de WordPress (consulta pública de su propio sitio)
    "PARVA": ["wpmedia:https://parval.com.do|estados financieros", "https://parval.com.do/"],
    # Alpha publica sus estados mensuales, trimestrales y auditados en la página «Nosotros»
    "ALPHA": ["https://www.alpha.com.do/nosotros/", "https://www.alpha.com.do/"],
    "AOCISA": ["https://cesariglesias.com/accionistas/"],
    "VF1RIC01": ["https://fideicomisorica.com/documentos/"],
    "CCI": ["https://cci.com.do/", "https://www.ccipuestodebolsa.com/"],
    "BCARIBE": ["https://www.bancocaribe.com.do/nosotros/estados-financieros", "https://www.bancocaribe.com.do/nosotros/hechosrelevantes", "https://www.bancocaribe.com.do/nosotros/gobierno-corporativo"],
    "BANESCO": ["https://www.banesco.com.do/nosotros/informes/", "https://www.banesco.com.do/normativo-regulatorio/", "https://www.banesco.com.do/nosotros/gobiernocorporativo/"],
    "BLAFISE": ["https://www.lafise.com/blrd/acerca-de-lafise/estados-financieros/"],
    "BFSA": ["https://banfondesa.com.do/nosotros/hechos-relevantes/", "https://banfondesa.com.do/"],
    "APAP": ["https://www.apap.com.do/estados-financieros/estados-financieros/", "https://www.apap.com.do/acerca-apap/marco-gobierno-corporativo/"],
    "BPROMER": ["https://www.promerica.com.do/quienes-somos/publicaciones-institucionales/estados-financieros/", "https://www.promerica.com.do/quienes-somos/gobierno-corporativo/", "https://www.promerica.com.do/"],
    "BSANTACR": ["https://bsc.com.do/"],
    "BRESERVA": ["https://www.banreservas.com/"],
    "BBHD": ["https://www.bhd.com.do/"],
    "BPOPULAR": ["https://popularenlinea.com/"],
    "ACIBAO": ["https://www.cibao.com.do/"],
    # administradoras de fondos (sus fondos y fideicomisos se asocian en la terminal por nombre)
    "SAFI:popular": ["https://www.afipopular.com.do/"],
    "SAFI:reservas": ["https://www.fondosreservas.com/", "https://www.afireservas.com/"],
    "SAFI:bhd": ["https://www.bhdfondos.com/", "https://fondos.bhd.com.do/"],
    "SAFI:excel": ["https://www.excel.com.do/"],
    "SAFI:pioneer": ["https://www.pioneerfunds.do/", "https://pioneer.com.do/"],
    "SAFI:jmmb": ["https://do.jmmb.com/fondos-de-inversion", "https://do.jmmb.com/"],
    "SAFI:altio": ["https://altiosafi.com/", "https://www.altio.com.do/"],
    "SAFI:advanced": ["https://www.advancedfunds.com.do/", "https://www.aam.com.do/"],
    "SAFI:universal": ["https://www.afiuniversal.com.do/"],
    "SAFI:interval": ["https://www.afiinterval.com/", "https://interval.com.do/"],
    "SAFI:gam": ["https://www.gamcapital.com/", "https://gam.com.do/"],
    "SAFI:latitude": ["https://latitude.com.do/"],
    "SAFI:amergent": ["https://amergent.com.do/"],
    "SAFI:fiduciaria_popular": ["https://www.fiduciariapopular.com.do/"],
    "SAFI:fiduciaria_reservas": ["https://www.fiduciariareservas.com/"],
    "SAFI:fiduciaria_universal": ["https://www.fiduciariauniversal.com.do/"],
    "ALNAP": ["https://alnap.com.do/", "https://www.lanacional.com.do/"],
}
# sitios de grupo: solo los documentos que nombran al emisor
FILTRO = {"ACEST": r"acero", "INGEST": r"ingenier"}
CLAVE = re.compile(r"inversionista|investor|relacion|financier|transparencia|hecho|gobierno.?corp|estados|informe|memoria|emision|bono|prospecto|calificaci|regulator|normativ|publicaci|document|reporte", re.I)
DOC = re.compile(r"\.(pdf|xlsx?|docx?)(\?|$)", re.I)
CAT = [("cal", r"calificaci|rating|feller|fitch|\bpcr\b|moody|clasificaci"),
       ("rep", r"representante|masa de|obligacionista|tenedores"),
       ("pro", r"prospecto|aviso de (oferta|colocaci)|suplemento|programa de emisi|colocaci[oó]n primaria|adenda"),
       ("anu", r"informe (gri|eh)|sostenibilidad|hoja de datos|memoria"),
       ("fin", r"\bef\b|\befs\b|ifrs|niif|\b[1-4]q ?20\d\d|\bq[1-4]\b|\bfy ?\d\d|informes? (trimestral|semestral)|informe .{0,40}sivem|estados? financier|\beeff\b|auditad|interin|financial statement|balance general|estado de (resultado|situaci)|trimestr|informe financiero|resumen de informes financ"),
       ("hr", r"hecho.? relevante|^hr\b|notificaci|comunicado|aviso|asamblea"),
       ("anu", r"memoria|informe anual|gobierno corporativo|annual report|sostenibilidad|informe de gesti")]
MES = {m: i + 1 for i, m in enumerate("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split())}
MES.update({"setiembre": 9, "ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6, "jul": 7, "ago": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dic": 12})


def sin(s):
    return " ".join(unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower().split())


def limpio(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s or "")).split())


def dom(u):
    h = U.urlparse(u).netloc.lower()
    return h[4:] if h.startswith("www.") else h


def fecha(t, u):
    x = sin(t + " " + U.unquote(u).replace("-", " ").replace("_", " "))
    m = re.search(r"\b(20[0-3]\d)[-/_ ]?(0[1-9]|1[0-2])[-/_ ]?([0-3]\d)\b", x)
    if m: return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m = re.search(r"\b(" + "|".join(sorted(MES, key=len, reverse=True)) + r")\b[^0-9]{0,12}(20[0-3]\d)\b", x)
    if m: return f"{m.group(2)}-{MES[m.group(1)]:02d}"
    m = re.search(r"/uploads/(20[0-3]\d)/(0[1-9]|1[0-2])/", u)
    if m: return f"{m.group(1)}-{m.group(2)}"
    m = re.search(r"\b(20[0-3]\d)\b", x)
    return m.group(1) if m else ""


def categoria(t, u):
    x = sin(t + " " + U.unquote(u).rsplit("/", 1)[-1].replace("-", " ").replace("_", " "))
    for c, rx in CAT:
        if re.search(rx, x): return c
    return "otr"


def emisor(c):
    S = requests.Session(); S.headers.update(UA)
    ini = CFG[c]; vistos, cola, docs, est = set(), [(u, 0) for u in ini], {}, []
    base = None
    while cola and len(vistos) < 30:
        u, n = cola.pop(0)
        if u in vistos: continue
        vistos.add(u)
        if u.startswith("wpmedia:"):
            b, q = u[8:].split("|", 1)
            for pg in range(1, 6):
                try: r = S.get(f"{b}/wp-json/wp/v2/media", params={"search": q, "per_page": 100, "page": pg, "_fields": "source_url,title,date"}, timeout=30)
                except Exception as e: est.append(f"{b} media: {type(e).__name__}"); break
                if r.status_code != 200: break
                try: J = r.json()
                except Exception: break
                for m in J:
                    h = m.get("source_url") or ""
                    if DOC.search(h) and h not in docs:
                        docs[h] = {"t": html.unescape((m.get("title") or {}).get("rendered") or "") or U.unquote(h.rsplit("/", 1)[-1]), "u": h}
                if len(J) < 100: break
            base = base or dom(b)
            continue
        try: r = S.get(u, timeout=30)
        except Exception as e: est.append(f"{u}: {type(e).__name__}"); continue
        t = r.text if "html" in (r.headers.get("content-type") or "") else ""
        if r.status_code != 200 or "Just a moment" in t or "cf-chl" in t or "Attention Required" in t:
            est.append(f"{u}: {r.status_code}{' desafío' if 'Just a moment' in t or 'cf-chl' in t else ''}"); continue
        base = base or dom(r.url)
        for h, x in re.findall(r'<a[^>]+href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', t, re.S | re.I):
            h = U.urljoin(r.url, html.unescape(h.strip())); tx = limpio(x)
            if not h.startswith("http"): continue
            if DOC.search(h):
                if h not in docs: docs[h] = {"t": tx or U.unquote(h.rsplit("/", 1)[-1]), "u": h}
                elif len(tx) > len(docs[h]["t"]): docs[h]["t"] = tx
            elif n < 2 and dom(h) == base and CLAVE.search(sin(h + " " + tx)) and h not in vistos:
                cola.append((h, n + 1))
        time.sleep(0.4)
    L = []
    for d in docs.values():
        t = re.sub(r"\.(pdf|xlsx?|docx?)$", "", d["t"], flags=re.I).strip()
        if len(t) < 4 or re.fullmatch(r"(descargar|ver( aqui)?|leer( mas)?|aqui|click|pdf|download|descargar pdf)", sin(t)): t = U.unquote(d["u"].rsplit("/", 1)[-1]).rsplit(".", 1)[0].replace("-", " ").replace("_", " ")
        k = categoria(t, d["u"])
        if c in FILTRO and not re.search(FILTRO[c], sin(t + " " + U.unquote(d["u"]))): continue
        if k == "otr" and not CLAVE.search(sin(t + " " + U.unquote(d["u"]))): continue
        L.append({"c": k, "t": t[:160], "u": d["u"], "d": fecha(t, d["u"])})
    L.sort(key=lambda z: z["d"], reverse=True)
    return c, {"web": ini[0], "pags": len(vistos), "docs": L, "err": est[:6]}


def main():
    subir = "--no-subir" not in sys.argv
    pedidos = [a for a in sys.argv[1:] if not a.startswith("--")]
    os.makedirs("data/out", exist_ok=True)
    if subir:
        import supa
        if "--forzar" not in sys.argv and supa.bajar_archivo("estado/emdocs_ult.txt", "data/emdocs_ult.txt"):
            try:
                u = datetime.datetime.fromisoformat(open("data/emdocs_ult.txt").read().strip())
                if datetime.datetime.now(datetime.timezone.utc) - u < datetime.timedelta(days=7):
                    print("Emisores docs: revisado hace menos de 7 días"); return
            except Exception: pass
    cods = pedidos or list(CFG)
    with ThreadPoolExecutor(6) as ex: R = dict(ex.map(emisor, cods))
    for c, z in R.items():
        print(f"{c:10} págs {z['pags']:2} · docs {len(z['docs']):3} ·", {k: sum(1 for d in z['docs'] if d['c'] == k) for k in ('fin', 'cal', 'hr', 'rep', 'pro', 'anu', 'otr')}, "·", "; ".join(z["err"][:2]))
    out = {"actualizado": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-4))).strftime("%Y-%m-%d %H:%M"), "ents": R}
    open("data/out/emdocs.json.gz", "wb").write(gzip.compress(json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode(), 9))
    if not subir or pedidos: return
    huella = hashlib.md5(json.dumps(R, sort_keys=True).encode()).hexdigest()
    open("data/emdocs_ult.txt", "w").write(datetime.datetime.now(datetime.timezone.utc).isoformat())
    supa.subir_archivo("data/emdocs_ult.txt", "estado/emdocs_ult.txt")
    ant = open("data/emdocs_hash.txt").read().strip() if supa.bajar_archivo("estado/emdocs_hash.txt", "data/emdocs_hash.txt") else None
    if ant == huella and "--forzar" not in sys.argv: print("Emisores docs: sin cambios"); return
    supa.subir_archivo("data/out/emdocs.json.gz", "emdocs.json.gz")
    open("data/emdocs_hash.txt", "w").write(huella); supa.subir_archivo("data/emdocs_hash.txt", "estado/emdocs_hash.txt")
    print("Subido emdocs.json.gz (datos nuevos)")


if __name__ == "__main__":
    main()
