#!/usr/bin/env python3
"""Inspecciona recursos JS públicos del portal de índices BVRD; solo GET ordinarios."""
import re
import requests
from urllib.parse import urljoin

S = requests.Session()
S.headers.update({"User-Agent": "AmbarPublicSourceInspection/1.0"})
BASES = ["https://indices.bvrd.com.do/", "https://arm.bvrd.com.do/herramientas/analisis-indices/"]
for BASE in BASES:
    r = S.get(BASE, timeout=25)
    print("INDEX_PAGE", r.status_code, r.url, r.headers.get("content-type"), len(r.content))
    html = r.text
    scripts = re.findall("<script[^>]+src=['\\\"]([^'\\\"]+)['\\\"]", html, re.I)
    print("SCRIPT_COUNT", len(scripts))
    for src in scripts:
        url = urljoin(r.url, src)
        a = S.get(url, timeout=30)
        print("SCRIPT", a.status_code, url, a.headers.get("content-type"), len(a.content))
        if a.status_code != 200:
            continue
        js = a.text
        patterns = [
            r"""https?://[^"'\\s<>]+""",
            r"""['"](/[^'"]{1,240})['"]""",
            r"""['"][^'"]+\\.(?:json|csv|xlsx)(?:\\?[^'"]*)?['"]""",
        ]
        seen = set()
        for pat in patterns:
            for hit in re.findall(pat, js, re.I):
                if re.search(r"api|json|csv|indice|renta|precio|data|histor|\\.xlsx|report", hit, re.I):
                    if hit not in seen:
                        seen.add(hit)
                        print("ASSET_REFERENCE", hit[:500])
        for keyword in ("fetch(", "axios.create", "baseURL", "XMLHttpRequest", "renta-fija", "historico_indice", "prod-data", "graphql"):
            positions = [m.start() for m in re.finditer(re.escape(keyword), js, re.I)]
            for pos in positions[:10]:
                print("CONTEXT", keyword, js[max(0,pos-240):pos+620].replace("\\n"," ")[:900])
