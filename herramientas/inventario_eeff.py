"""Inventario (solo lectura): estados financieros que Ámbar ya tiene por emisor de EMISORES."""
import gzip, json, os, sys, unicodedata
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import supa
from emisores_docs import CFG


def bajar(ruta):
    r = supa.pedir("GET", f"object/authenticated/{supa.BUCKET}/{ruta}")
    if r.status_code != 200:
        print(f"no pude leer {ruta}: {r.status_code}"); return None
    return json.loads(gzip.decompress(r.content))


E = bajar("emdocs.json.gz") or {"ents": {}}
B = bajar("bancos_eeff.json.gz") or {"archivos": [], "sitios": {}}
print("emdocs actualizado:", E.get("actualizado"), "· emisores en CFG:", len(CFG))
print("FILA|codigo|web|paginas|docs_total|eeff|eeff_mas_reciente|errores")
for c in CFG:
    z = E["ents"].get(c)
    if not z:
        print(f"FILA|{c}|{CFG[c][0]}|-|-|SIN DATOS|-|no está en emdocs"); continue
    f = [d for d in z["docs"] if d["c"] == "fin"]
    ult = max((d.get("d") or "" for d in f), default="")
    print(f"FILA|{c}|{z['web']}|{z['pags']}|{len(z['docs'])}|{len(f)}|{ult or '-'}|{'; '.join(z['err'][:2])}")
print("BANCOS|entidad|n|estado")
for k, v in sorted(B.get("sitios", {}).items()):
    print(f"BANCOS|{k}|{v.get('n')}|{v.get('estado')}")
