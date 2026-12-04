"""
Ámbar · Lista de estados financieros publicados por la SIMV para los emisores de EMISORES.

Por qué con navegador: mercadodevalores.simv.gob.do responde 403 a cualquier cliente que no sea un navegador
(comprobado desde la PC del propietario y desde la nube). Este script abre Chrome VISIBLE, con un perfil propio,
y lee la pestaña "Estados Financieros" de la ficha de cada emisor, igual que una persona.

Reglas (regla de acceso de Ámbar):
  - Chrome se identifica como automatizado (no se oculta navigator.webdriver ni se cambia el User-Agent).
  - No se resuelven desafíos de Cloudflare: si aparece uno, el script se detiene y lo anota.
  - Una página por emisor, con pausa de 8 s entre emisores. Pensado para correr una vez al día como máximo.
  - No descarga los PDF: guarda solo título, tipo, fecha y el enlace oficial de la SIMV.

Uso (desde la raíz del repo):
  .\\.venv\\Scripts\\python.exe herramientas\\simv_eeff.py --prueba      3 emisores, no sube nada
Instalación (una vez):
  .\\.venv\\Scripts\\python.exe -m pip install playwright
"""
import datetime as dt, json, os, re, sys, time, unicodedata
from zoneinfo import ZoneInfo

RD = ZoneInfo("America/Santo_Domingo")
BASE = "https://mercadodevalores.simv.gob.do"
LISTA_EMISORES = f"{BASE}/ParticipantEntity?participantTypeCode=EV&participantTypeName=Emisor%20De%20Valores&typeGroup=2"
CARPETA = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "AmbarTasker")
PERFIL = os.path.join(CARPETA, "chrome_simv")          # perfil propio (Chrome no permite automatizar el perfil personal)
SALIDA = os.path.join(CARPETA, "simv_eeff.json")
LOG = os.path.join(CARPETA, "simv_eeff.log")
PAUSA_SEG = 8
PRUEBA = ["SIVEV-072", "SIVEV-062", "SIVEV-032"]       # ENADOM, Acero Estrella, APAP


def log(m):
    linea = f"{dt.datetime.now(RD):%Y-%m-%d %H:%M:%S} RD  {m}"
    print(linea)
    os.makedirs(CARPETA, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(linea + "\n")


def sin(s):
    return " ".join(unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().upper().split())


class Bloqueado(Exception):
    pass


def revisar_bloqueo(page, resp):
    titulo = (page.title() or "").lower()
    if (resp is not None and resp.status in (403, 429, 503)) or "just a moment" in titulo or "attention required" in titulo:
        raise Bloqueado(f"{page.url.split('?')[0]} respondió {resp.status if resp else '-'} / título '{page.title()}'")


def lista_emisores(page):
    """{código SIVEV: nombre} desde la lista oficial de emisores de valores."""
    resp = page.goto(LISTA_EMISORES, wait_until="domcontentloaded")
    revisar_bloqueo(page, resp)
    page.wait_for_timeout(2000)
    pares = page.evaluate(r"""() => {
      const out = {};
      for (const e of document.querySelectorAll('body *')) {
        const t = (e.textContent || '').trim();
        if (e.children.length === 0 && /^SIVEV-\d{3}$/.test(t) && !out[t]) {
          let c = e;
          for (let i = 0; i < 6 && c.parentElement; i++) {
            c = c.parentElement;
            const txt = c.innerText.replace(/\s+/g, ' ');
            if (txt.length > 60) { out[t] = txt.replace(/Ver Ficha|No\. Registro:|Registro|SIVEV-\d{3}/g, '').split('RNC:')[0].trim(); break; }
          }
        }
      }
      return out;
    }""")
    return pares


def estados_financieros(page, codigo):
    resp = page.goto(f"{BASE}/RegistrationCard?code={codigo}", wait_until="domcontentloaded")
    revisar_bloqueo(page, resp)
    with page.expect_response(lambda r: "LoadTabContent" in r.url and "EstadoFinanciero" in r.url, timeout=20000) as info:
        page.get_by_role("tab", name="Estados Financieros").click()
    if info.value.status != 200:
        raise Bloqueado(f"{codigo}: la pestaña respondió {info.value.status}")
    page.wait_for_timeout(1500)
    docs = page.evaluate(r"""() => {
      const panel = [...document.querySelectorAll('[role=tabpanel]')].find(p => /ESTADOS FINANCIEROS/i.test(p.innerText));
      if (!panel) return [];
      return [...panel.querySelectorAll('a[onclick]')].map(a => {
        const fila = a.parentElement;
        const textos = [...fila.children].map(x => x.innerText.trim());
        const url = ((a.getAttribute('onclick') || '').match(/'(https?:\/\/[^']+)'/) || [])[1] || null;
        return { tipo: textos[0] || '', titulo: a.innerText.trim(), fecha: textos[textos.length - 1] || '', url };
      });
    }""")
    for d in docs:  # fecha dd/mm/aaaa -> aaaa-mm-dd
        m = re.match(r"(\d{2})/(\d{2})/(\d{4})", d["fecha"])
        d["fecha"] = f"{m[3]}-{m[2]}-{m[1]}" if m else d["fecha"]
    return docs


def main():
    from playwright.sync_api import sync_playwright
    prueba = "--prueba" in sys.argv
    codigos = PRUEBA if prueba else [a for a in sys.argv[1:] if a.startswith("SIV")]
    if not codigos:
        raise SystemExit("Indica --prueba o códigos SIVEV-xxx")
    resultado = {"actualizado": f"{dt.datetime.now(RD):%Y-%m-%d %H:%M}", "emisores": {}, "lista_simv": {}}
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(PERFIL, channel="chrome", headless=False, accept_downloads=False)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            resultado["lista_simv"] = lista_emisores(page)
            log(f"Lista de emisores de la SIMV: {len(resultado['lista_simv'])} registros")
            for i, cod in enumerate(codigos):
                time.sleep(PAUSA_SEG if i else 2)
                docs = estados_financieros(page, cod)
                nombre = resultado["lista_simv"].get(cod, "?")
                resultado["emisores"][cod] = {"nombre": nombre, "docs": docs}
                origen = {"seri": sum("seri.simv" in (d["url"] or "") for d in docs),
                          "visor": sum("DocViewer" in (d["url"] or "") for d in docs)}
                log(f"{cod} {nombre}: {len(docs)} estados financieros ({origen['seri']} PDF directos, {origen['visor']} en el visor)")
        except Bloqueado as e:
            log(f"DETENIDO: la SIMV mostró un bloqueo o desafío. No se intenta saltar. {e}")
        finally:
            ctx.close()
    with open(SALIDA, "w", encoding="utf-8") as fh:
        json.dump(resultado, fh, ensure_ascii=False, indent=1)
    log(f"Guardado en {SALIDA}")


if __name__ == "__main__":
    main()
