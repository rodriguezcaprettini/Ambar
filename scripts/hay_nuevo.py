"""
¿Hay algo nuevo para el robot diario? Revisa sin descargar los archivos pesados:
- un boletín en la bandeja (incoming/bvrd) que el registro todavía no tiene;
- el boletín de hoy disponible en la BVRD y aún no procesado;
- días preliminares que ya pueden confirmarse (después de las 4:00 pm);
- corridas fijas de control (8 am, 1 pm, 4 pm, 6 pm y 9 pm RD), por si algo se escapa.
Escribe nuevo=true/false en GITHUB_OUTPUT. Si algo falla, responde true (mejor correr de más que perder un boletín).
"""
import datetime as dt, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def decidir():
    if os.environ.get("GITHUB_EVENT_NAME") == "schedule" or os.environ.get("FORZAR") == "true": return True, "corrida de respaldo o forzada"
    import supa, requests, boletin as b
    ahora = dt.datetime.now(b.RD)
    if ahora.hour in (8, 13, 16, 18, 21) and ahora.minute < 15: return True, "corrida de control"
    supa.bajar_archivo("estado/descargas.json", "data/descargas.json")
    reg = b.leer_registro(); hoy = ahora.date()
    for k, v in reg.items():
        if not v.get("final", True) and (dt.date.fromisoformat(k) < hoy or ahora.hour >= b.HORA_FINAL):
            return True, f"{k} preliminar por confirmar"
    for f, o in b.bandeja().items():
        if f.isoformat() in b.NO_REPROCESAR: continue
        v = reg.get(f.isoformat(), {}); huella = o["name"].rsplit("-", 1)[-1].split(".")[0]
        if v.get("sha") == huella: continue
        if v.get("final") and v.get("ultima", "") >= b.momento_rd(o["_t"]).strftime("%Y-%m-%d %H:%M"): continue
        return True, f"bandeja: {o['name']}"
    if hoy.weekday() < 5 and hoy.isoformat() not in reg:
        for u in b.urls(hoy):
            try:
                r = requests.head(u, timeout=20, headers={"User-Agent": "Mozilla/5.0 (Ambar)"}, allow_redirects=True)
                if r.status_code == 200: return True, "boletín de hoy disponible en la BVRD"
            except Exception: pass
    return False, "nada nuevo"


if __name__ == "__main__":
    try: nuevo, por = decidir()
    except Exception as e: nuevo, por = True, f"no se pudo revisar ({e})"
    print(("Hay algo nuevo: " if nuevo else "Sin cambios: ") + por)
    if os.environ.get("GITHUB_OUTPUT"):
        open(os.environ["GITHUB_OUTPUT"], "a").write(f"nuevo={'true' if nuevo else 'false'}\n")
