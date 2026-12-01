"""
Lista de archivos de una página de estadísticas del Banco Central (p. ej. 2534-precios, 2533-sector-real, 2535-sector-fiscal).
Lee enlaces directos y también las opciones de los menús desplegables (el BCRD pone ahí los Excel vigentes).
Cada archivo sale con: g (sección), t (título de la fila), p (periodo), u (enlace), x (tipo: xlsx, xls, pdf…).
"""
import re
import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0"}
EXT = re.compile(r"\.(xlsx?|pdf|csv|zip)(\?|$)", re.I)
PER = re.compile(r"^\s*(\d{4}(\s*[-–]\s*\d{4})?|[A-Za-zÁÉÍÓÚáéíóú]{3,}\.?\s+\d{4})\s*$")


def _txt(el):
    return " ".join(el.get_text(" ").split()) if el is not None else ""


def lista(slug):
    from bs4 import BeautifulSoup
    from urllib.parse import urljoin
    base = "https://www.bancentral.gov.do/"
    r = requests.get(base + "a/CustomView/" + slug, headers=UA, timeout=60)
    r.raise_for_status()
    s = BeautifulSoup(r.text, "html.parser")
    out, vistos = [], set()

    def seccion(el):
        h = el.find_previous(lambda t: t.name in ("h1", "h2", "h3", "h4", "h5") or (t.name == "a" and t.get("data-toggle") == "collapse"))
        return _txt(h)

    def titulo(el, texto):
        tr = el.find_parent("tr")
        if tr is not None:
            td = tr.find("td")
            t = _txt(td)
            if t and not PER.match(t): return t
        return texto

    for a in s.find_all("a", href=True):
        u = urljoin(base, a["href"].strip())
        if not EXT.search(u) or u in vistos: continue
        vistos.add(u)
        tx = _txt(a)
        per = tx if PER.match(tx) else ""
        out.append({"g": seccion(a), "t": titulo(a, tx if not per else ""), "p": per, "u": u})
    for o in s.find_all("option"):
        u = (o.get("value") or "").strip()
        if not EXT.search(u): continue
        u = urljoin(base, u)
        if u in vistos: continue
        vistos.add(u)
        tx = _txt(o)
        out.append({"g": seccion(o), "t": titulo(o, ""), "p": tx if PER.match(tx) else "", "u": u})
    for x in out:
        nombre = re.sub(r"%5C|\\", "/", x["u"].split("?")[0]).split("/")[-1]
        if not x["t"] or x["t"].lower() in ("descargar", "aquí", "aqui"):
            x["t"] = re.sub(r"[_-]+", " ", re.sub(r"\.\w+$", "", nombre)).strip()
        x["x"] = (re.search(r"\.(\w+)$", nombre) or [None, ""])[1].lower()
        if x["g"].lower().startswith(x["t"].lower()[:30]) and x["p"]: x["t"] = x["g"]
    return out
