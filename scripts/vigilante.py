"""
Vigilante del boletín BVRD: revisa si el boletín del día llegó y quedó DEFINITIVO.
Si algo falla, termina con error para que GitHub envíe un correo al dueño del repositorio.

Qué día revisa (hora RD):
  - Día hábil después de las 21:00  -> ese mismo día.
  - Cualquier otro momento          -> el último día hábil anterior.
  - Con argumento AAAA-MM-DD        -> esa fecha (para pruebas).
Diagnóstico:
  OK              el día está en descargas.json y es definitivo.
  PRELIMINAR      el robot lo procesó pero no llegó la descarga de las 4 pm o posterior.
  SIN PROCESAR    el Excel está en la bandeja pero el robot no lo procesó.
  NO LLEGÓ        no hay Excel en la bandeja: revisar la PC (descarga_navegador.log), Chrome o internet.
Ojo: en feriados de la BVRD dará "NO LLEGÓ" (falsa alarma esperada).
Uso: python scripts/vigilante.py [AAAA-MM-DD]
"""
import datetime as dt, json, os, sys
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import supa

RD = ZoneInfo("America/Santo_Domingo")

def dia_a_revisar(ahora):
    d = ahora.date()
    if d.weekday() < 5 and ahora.hour >= 21:
        return d
    d -= dt.timedelta(days=1)
    while d.weekday() >= 5:
        d -= dt.timedelta(days=1)
    return d

def alerta(titulo, detalle):
    print(f"::error title={titulo}::{detalle}")
    resumen = os.environ.get("GITHUB_STEP_SUMMARY")
    if resumen:
        open(resumen, "a", encoding="utf-8").write(f"## ⚠️ {titulo}\n\n{detalle}\n")
    sys.exit(1)

def main():
    if not supa.URL or not supa.KEY:
        raise SystemExit("Faltan SUPABASE_URL / SUPABASE_SERVICE_KEY")
    fecha = dt.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1] else dia_a_revisar(dt.datetime.now(RD))
    k = fecha.isoformat()
    print(f"Revisando el boletín del {k}")

    # el estado se guarda comprimido (estado/descargas.json.gz); bajar_archivo lo descomprime
    if not supa.bajar_archivo("estado/descargas.json", "data/descargas.json"):
        alerta("Vigilante: no pude leer descargas.json", "Supabase no devolvió el archivo de estado.")
    reg = json.load(open("data/descargas.json", encoding="utf-8")).get(k)

    if reg and reg.get("final"):
        print(f"OK: {k} definitivo (última descarga {reg.get('ultima')}, versión {reg.get('versiones')})")
        return
    if reg:
        alerta(f"Boletín {k} solo PRELIMINAR",
               f"El robot lo procesó ({reg.get('ultima')}) pero no llegó una descarga desde las 4:00 pm RD. "
               f"Revisa descarga_navegador.log en la PC.")

    r = supa.pedir("POST", f"object/list/{supa.BUCKET}", json={"prefix": "incoming/bvrd", "limit": 1000,
                   "search": f"{fecha:%d-%m-%Y}"}, extra={"content-type": "application/json"})
    en_bandeja = [o["name"] for o in (r.json() if r.status_code < 300 else []) if o["name"].startswith(f"{fecha:%d-%m-%Y}-")]
    if en_bandeja:
        alerta(f"Boletín {k} SIN PROCESAR",
               f"El Excel está en la bandeja ({en_bandeja[0]}) pero el robot no lo procesó. "
               f"Revisa la última corrida de 'Actualización diaria' en GitHub Actions.")
    alerta(f"Boletín {k} NO LLEGÓ",
           "No hay Excel en la bandeja. Revisa que la PC esté encendida con la sesión abierta, "
           "el archivo %LOCALAPPDATA%\\AmbarTasker\\descarga_navegador.log y si Chrome muestra un bloqueo. "
           "Si hoy fue feriado de la BVRD, ignora este aviso.")

if __name__ == "__main__":
    main()
