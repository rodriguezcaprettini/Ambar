#!/usr/bin/env python3
"""Feed diario auxiliar desde la API pública del dashboard BVRD.

No intenta resolver desafíos anti-bot ni acceder a endpoints privados.
No mezcla esta cobertura parcial con el boletín consolidado ni publica en producción.
"""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

BASE = "https://dashboard.bvrd.exchange/apis/dashboard_emisores"
TICKERS = ("AOCISA", "APPRO", "VF1RIC01")
TIMEOUT = 30
RD = ZoneInfo("America/Santo_Domingo")
S = requests.Session()
S.headers.update({
    "Accept": "application/json",
    "User-Agent": "Ambar-public-market-data-check/1.0"
})

def get_json(route, params=None):
    r = S.get(BASE + route, params=params, timeout=TIMEOUT)
    r.raise_for_status()
    ctype = r.headers.get("content-type", "").lower()
    if "json" not in ctype:
        raise RuntimeError(f"{route}: content-type inesperado: {ctype}")
    return r.json()

def rows_for(value):
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        for key in ("data", "rows", "result", "results"):
            if isinstance(value.get(key), list):
                return value[key]
    raise RuntimeError("La API devolvió una estructura no reconocida")

def main():
    now = datetime.now(RD)
    instruments = get_json("/dashboard_home")
    output = {
        "source": "BVRD public issuer dashboard API",
        "scope": "partial: AOCISA, APPRO, VF1RIC01 only; not the consolidated bulletin",
        "retrieved_at": now.isoformat(),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "instruments": instruments,
        "data": {}
    }
    failures = []
    for ticker in TICKERS:
        try:
            prices = rows_for(get_json("/precios_diarios_db", {
                "titulo_id": ticker, "desde": "2025-01-01"
            }))
            trades = rows_for(get_json("/operaciones_totales", {
                "titulo_id": ticker, "desde": "2025-01-01"
            }))
            output["data"][ticker] = {"daily_prices": prices, "trades": trades}
            price_dates = sorted({
                str(x.get("fecha_operacion", ""))[:10]
                for x in prices if x.get("fecha_operacion")
            })
            trade_dates = sorted({
                str(x.get("fecha_hora_operacion", ""))[:10]
                for x in trades if x.get("fecha_hora_operacion")
            })
            print(f"{ticker}: {len(prices)} sesiones; {len(trades)} operaciones; "
                  f"última sesión precios={price_dates[-1] if price_dates else 'N/D'}; "
                  f"última operación={trade_dates[-1] if trade_dates else 'N/D'}")
        except Exception as exc:
            failures.append(f"{ticker}: {type(exc).__name__}: {exc}")
            print(f"ERROR {ticker}: {failures[-1]}")
    Path("data/auxiliar").mkdir(parents=True, exist_ok=True)
    Path("data/auxiliar/bvrd-dashboard-daily.json").write_text(
        json.dumps(output, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8"
    )
    if failures:
        raise SystemExit("Feed auxiliar incompleto: " + " | ".join(failures))
    print("OK: feed auxiliar generado. No se ha mezclado ni publicado en producción.")

if __name__ == "__main__":
    main()
