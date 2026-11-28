"""
Descarga autorizada del boletín BVRD mediante navegación Chromium (Playwright).

No intenta resolver, ocultar ni eludir desafíos de Cloudflare. Si el servidor presenta
un bloqueo o una página de verificación, falla de forma explícita y no procesa/sube
ese contenido.

Uso desde la raíz:
  python scripts/boletin_cf.py 2026-11-26
  python scripts/boletin_cf.py 2026-11-26 2026-11-27
  python scripts/boletin_cf.py                 # día local RD
"""
import argparse
import asyncio
import datetime as dt
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from boletin import hoy_rd, urls, un_dia  # noqa: E402

TIMEOUT_MS = 60000
MAX_BYTES = 40 * 1024 * 1024


def validar_xlsx(path: Path) -> None:
    if not path.is_file() or path.stat().st_size < 4096:
        raise RuntimeError("La descarga está vacía o es demasiado pequeña.")
    if path.stat().st_size > MAX_BYTES:
        raise RuntimeError("El archivo supera el límite de tamaño configurado.")
    if not zipfile.is_zipfile(path):
        sample = path.read_bytes()[:1000].decode("utf-8", errors="replace").lower()
        if "cloudflare" in sample or "just a moment" in sample or "checking your browser" in sample:
            raise RuntimeError("El servidor devolvió una página de desafío/bloqueo, no un Excel.")
        raise RuntimeError("La respuesta no es un archivo XLSX válido.")
    with zipfile.ZipFile(path) as zf:
        bad = zf.testzip()
        if bad:
            raise RuntimeError(f"El XLSX está corrupto (entrada dañada: {bad}).")
        if "[Content_Types].xml" not in zf.namelist() or "xl/workbook.xml" not in zf.namelist():
            raise RuntimeError("El ZIP descargado no tiene la estructura de un libro XLSX.")


async def descargar(url: str, destino: Path) -> None:
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(accept_downloads=True)
        page = await context.new_page()
        try:
            print(f"Abriendo recurso público: {url}")
            try:
                async with page.expect_download(timeout=TIMEOUT_MS) as pending:
                    response = await page.goto(url, wait_until="domcontentloaded", timeout=TIMEOUT_MS)
                download = await pending.value
                failure = await download.failure()
                if failure:
                    raise RuntimeError(f"Chromium no pudo completar la descarga: {failure}")
                await download.save_as(str(destino))
            except PlaywrightTimeoutError:
                # Una navegación a un archivo puede no emitir evento de descarga en todos los
                # servidores; solo aceptamos un archivo si el navegador lo guardó como download.
                title = (await page.title()).lower()
                body = (await page.locator("body").inner_text(timeout=5000)).lower()
                if "cloudflare" in title or "just a moment" in title or "checking your browser" in body:
                    raise RuntimeError("Cloudflare presentó un desafío. No se intentará eludirlo.")
                raise RuntimeError("No se recibió una descarga de archivo dentro del tiempo límite.")
            if response is not None and response.status >= 400:
                raise RuntimeError(f"El servidor respondió HTTP {response.status}.")
        finally:
            await context.close()
            await browser.close()
    validar_xlsx(destino)


async def procesar_fecha(fecha: dt.date) -> bool:
    ultimo_error = None
    with tempfile.TemporaryDirectory(prefix="ambar-bvrd-") as tmp:
        destino = Path(tmp) / f"{fecha:%Y-%m-%d}-boletin.xlsx"
        for url in urls(fecha):
            try:
                await descargar(url, destino)
                print(f"XLSX validado: {destino.stat().st_size:,} bytes")
                un_dia(fecha, str(destino))
                return True
            except Exception as exc:
                ultimo_error = exc
                print(f"{url}\n  No disponible: {exc}")
        print(f"{fecha}: no se pudo recuperar el boletín. Último error: {ultimo_error}")
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Descarga y procesa boletines BVRD con Chromium.")
    parser.add_argument("desde", nargs="?", help="Fecha inicial YYYY-MM-DD (por defecto, hoy en RD).")
    parser.add_argument("hasta", nargs="?", help="Fecha final YYYY-MM-DD inclusive.")
    parser.add_argument("--no-subir", action="store_true", help="Procesa localmente sin subir los resultados a Supabase.")
    args = parser.parse_args()

    desde = dt.date.fromisoformat(args.desde) if args.desde else hoy_rd()
    hasta = dt.date.fromisoformat(args.hasta) if args.hasta else desde
    if hasta < desde:
        parser.error("La fecha final no puede ser anterior a la inicial.")

    ok = 0
    for offset in range((hasta - desde).days + 1):
        fecha = desde + dt.timedelta(days=offset)
        if fecha.weekday() >= 5:
            print(f"{fecha}: fin de semana, se omite.")
            continue
        if asyncio.run(procesar_fecha(fecha)):
            ok += 1

    total = sum(1 for i in range((hasta - desde).days + 1) if (desde + dt.timedelta(days=i)).weekday() < 5)
    print(f"Resultado: {ok}/{total} boletines descargados y procesados.")
    if ok and not args.no_subir:
        subprocess.run([sys.executable, str(ROOT / "scripts" / "supa.py"), "subir"], cwd=ROOT, check=True)
    return 0 if ok == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
