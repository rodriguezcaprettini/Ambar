"""
Calificaciones de riesgo de Feller Rate (República Dominicana) para la sección EMISORES.
Fuente: https://www.feller-rate.com/clasificacion-area/DO/16/ (listado público de entidades calificadas)
  y la página pública de cada entidad: /clasificacion-riesgo/<id>/<slug>.
De cada entidad se toma: nombre, comunicados de prensa de cada acción de calificación (PDF público
/comunicado-pdf/...), fecha, texto (calificación y perspectivas) y las fechas de los informes completos.
Los informes completos requieren registro en el sitio de Feller Rate: no se descargan; se enlaza la página
de la entidad. Si el sitio devuelve un desafío o un error, no se intenta saltar.
Sale feller.json.gz. Revisión semanal; solo se publica si cambió algo.
Uso: python scripts/feller.py [--no-subir] [--forzar]
"""
import datetime, gzip, hashlib, html, json, os, re, sys, time
import requests

B = "https://www.feller-rate.com"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}


def limpio(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s or "")).split())


def fecha(s):
    m = re.match(r"(\d\d)-(\d\d)-(\d{4})", s or "")
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else ""


def entidades(s):
    vistos, out = set(), []
    for p in range(1, 15):
        r = s.post(B + "/clasificacion-area/DO/16/", data={"paginaclas": str(p), "areas": "16"}, timeout=60)
        if r.status_code != 200 or "Just a moment" in r.text: raise RuntimeError(f"listado: respuesta {r.status_code}; no se intenta saltar")
        L = [(i, sl) for i, sl in re.findall(r'/clasificacion-riesgo/(\d+)/([^"\']+)', r.text) if i not in vistos]
        if not L: break
        for i, sl in L: vistos.add(i); out.append((i, sl))
        time.sleep(1)
    return out


def ficha(s, i, sl):
    u = f"{B}/clasificacion-riesgo/{i}/{sl}"
    t = s.get(u, timeout=60).text
    n = limpio((re.search(r'<meta property="og:title" content="([^"]*)"', t) or [None, sl])[1])
    com = []
    for cp, d, txt in re.findall(r'href="/clasificacion-cp/' + i + r'/(\d+)/[^"]*"><span class="title">([^<]+)</span><br><div class="descripcion">(.*?)</div>', t, re.S):
        com.append({"d": fecha(d), "t": limpio(txt), "u": f"{B}/comunicado-pdf/{i}/{cp}/{sl}"})
    inf = [{"d": fecha(d), "t": limpio(x).title()} for x, d in re.findall(r'href="/clasificacion-reporte/[^"]*"\s*>(.*?)<br><span class="descripcion">([^<]+)</span>', t, re.S)]
    cal = per = ""
    if com:
        tx = com[0]["t"].replace('"', "“")
        q = re.findall(r"“\s*((?:AAA|AA|A|BBB|BB|B|CCC|C|D|Categor[ií]a|M\d|E\d)[^“”]{0,22}?)\s*[”“]", tx)
        if q: cal = q[0].split("/")[0].strip()
        m = re.search(r"perspectivas?[^“]{0,25}“\s*([^”“]+)", tx, re.I)
        if m: per = m.group(1).strip()
    return {"id": i, "n": n, "u": u, "cal": cal, "per": per, "com": com, "inf": inf}


def main():
    subir = "--no-subir" not in sys.argv
    os.makedirs("data/out", exist_ok=True)
    if subir:
        import supa
        if "--forzar" not in sys.argv and supa.bajar_archivo("estado/feller_ult.txt", "data/feller_ult.txt"):
            try:
                u = datetime.datetime.fromisoformat(open("data/feller_ult.txt").read().strip())
                if datetime.datetime.now(datetime.timezone.utc) - u < datetime.timedelta(days=7):
                    print("Feller: revisado hace menos de 7 días"); return
            except Exception: pass
    s = requests.Session(); s.headers.update(UA)
    try: L = entidades(s)
    except Exception as e: print("Feller:", e); return
    print("Feller: entidades", len(L))
    ents = []
    for i, sl in L:
        try: ents.append(ficha(s, i, sl))
        except Exception as e: print("Feller:", sl, e)
        time.sleep(0.7)
    if not ents: return
    out = {"fuente": B + "/clasificacion-area/DO/16/", "actualizado": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-4))).strftime("%Y-%m-%d %H:%M"), "ents": ents}
    print("Feller: comunicados", sum(len(e["com"]) for e in ents), "· con calificación", sum(1 for e in ents if e["cal"]))
    open("data/out/feller.json.gz", "wb").write(gzip.compress(json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode(), 9))
    if not subir: return
    huella = hashlib.md5(json.dumps(ents, sort_keys=True).encode()).hexdigest()
    open("data/feller_ult.txt", "w").write(datetime.datetime.now(datetime.timezone.utc).isoformat())
    supa.subir_archivo("data/feller_ult.txt", "estado/feller_ult.txt")
    ant = open("data/feller_hash.txt").read().strip() if supa.bajar_archivo("estado/feller_hash.txt", "data/feller_hash.txt") else None
    if ant == huella and "--forzar" not in sys.argv: print("Feller: sin cambios"); return
    supa.subir_archivo("data/out/feller.json.gz", "feller.json.gz")
    open("data/feller_hash.txt", "w").write(huella); supa.subir_archivo("data/feller_hash.txt", "estado/feller_hash.txt")
    print("Subido feller.json.gz (datos nuevos)")


if __name__ == "__main__":
    main()
