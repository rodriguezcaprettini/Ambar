"""
Vigilante del ROE (Registro de Oferta de Edificaciones, ONE). No visita one.gob.do: solo lee lo que Ámbar ya tiene.

1. Noticias: busca en la tabla public.noticias (la llena el robot de noticias) titulares de los últimos 14 días
   que hablen de resultados del ROE (oferta de edificaciones, metro cuadrado, obras paralizadas…). Si hay alguno
   nuevo, falla → GitHub envía un correo con los titulares. Cada titular se avisa una sola vez.
2. Recordatorio: en abril-mayo y octubre-noviembre (cuando suelen salir los resultados), si la bandeja
   incoming/one/roe/ no recibió un archivo en los últimos 120 días, recuerda revisar (una vez al mes, desde el día 15).

Estado: estado/roe_avisos.json → {"avisados": [enlaces], "recordatorio": "AAAA-MM"}
Uso: python scripts/vigilante_roe.py
"""
import datetime as dt, json, os, re, sys
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import supa

RD = ZoneInfo("America/Santo_Domingo")
SI = re.compile(r"oferta de edificaciones|\bROE\b|metro cuadrado|oferta de viviendas|viviendas en oferta|obras\b.*\bparalizadas", re.I)
NO = re.compile(r"levantar|levantamiento|inicia|arranca|realiza|desarrolla|capacitaci", re.I)
MESES_RESULTADOS = (4, 5, 10, 11)
ESTADO_R, ESTADO_L = "estado/roe_avisos.json", "data/roe_avisos.json"


def es_roe(titulo):
    return bool(SI.search(titulo or "")) and not NO.search(titulo or "")


def main():
    if not supa.URL or not supa.KEY:
        raise SystemExit("Faltan SUPABASE_URL / SUPABASE_SERVICE_KEY")
    hoy = dt.datetime.now(RD).date()
    estado = {"avisados": [], "recordatorio": ""}
    if supa.bajar_archivo(ESTADO_R, ESTADO_L):
        estado.update(json.load(open(ESTADO_L, encoding="utf-8")))
    alertas = []

    desde = (hoy - dt.timedelta(days=14)).isoformat()
    r = supa.rest("GET", f"noticias?select=u,s,t,d&d=gte.{desde}&order=d.desc&limit=3000")
    if r.status_code >= 300:
        raise SystemExit(f"No pude leer noticias: {r.status_code} {r.text[:200]}")
    nuevas = [n for n in r.json() if es_roe(n["t"]) and n["u"] not in estado["avisados"]]
    if nuevas:
        lista = " · ".join(f"{n['d']} {n['s']}: {n['t']} ({n['u']})" for n in nuevas[:8])
        alertas.append(("Posible nuevo ROE de la ONE",
                        f"Titulares recientes sobre el Registro de Oferta de Edificaciones: {lista}. "
                        "Si son resultados nuevos, escribe a Claude «salió el ROE» para buscar el enlace de la base."))
        estado["avisados"] = (estado["avisados"] + [n["u"] for n in nuevas])[-500:]

    mes = hoy.strftime("%Y-%m")
    if hoy.month in MESES_RESULTADOS and hoy.day >= 15 and estado.get("recordatorio") != mes:
        r = supa.pedir("POST", f"object/list/{supa.BUCKET}", json={"prefix": "incoming/one/roe", "limit": 1000},
                       extra={"content-type": "application/json"})
        fechas = [o.get("updated_at") or o.get("created_at") for o in (r.json() if r.status_code < 300 else [])]
        ultima = max((f for f in fechas if f), default="")
        if not ultima or dt.date.fromisoformat(ultima[:10]) < hoy - dt.timedelta(days=120):
            alertas.append(("Recordatorio ROE",
                            f"Es temporada de resultados del ROE y la bandeja no recibe una base nueva desde "
                            f"{ultima[:10] or 'nunca'}. Revisa si la ONE ya publicó la edición nueva."))
            estado["recordatorio"] = mes

    os.makedirs("data", exist_ok=True)
    json.dump(estado, open(ESTADO_L, "w", encoding="utf-8"), ensure_ascii=False)
    supa.subir_archivo(ESTADO_L, ESTADO_R)  # se guarda antes de fallar: cada aviso sale una sola vez

    if not alertas:
        print(f"ROE: sin novedades ({hoy})"); return
    resumen = os.environ.get("GITHUB_STEP_SUMMARY")
    for titulo, detalle in alertas:
        print(f"::error title={titulo}::{detalle}")
        if resumen: open(resumen, "a", encoding="utf-8").write(f"## {titulo}\n\n{detalle}\n\n")
    sys.exit(1)


if __name__ == "__main__":
    main()
