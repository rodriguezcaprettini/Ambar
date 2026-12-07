"""Prueba del lector del ROE (scripts/roe.py) con dos bases sintéticas: formato de códigos (2022) y de textos (2026).
Uso: python tests/roe_test.py"""
import io, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import pandas as pd, roe

def xlsx(df):
    b = io.BytesIO(); df.to_excel(b, index=False, sheet_name="Base"); return b.getvalue()

ok = 0
def igual(a, b, que):
    global ok
    assert a == b, f"{que}: esperaba {b!r}, salió {a!r}"
    ok += 1

# formato 2022: códigos numéricos, columnas de oferta y precio
A = pd.DataFrame({"ESTUDIO": [221, 221, 211, 212], "NOM_MUNI": [101, 3201, 3201, 3207], "P201": [2, 3, 6, 1], "P603": ["A", "B", "AD", "X"],
                  "P608": [1000, 200, 500, 80], "P609": [900, 180, 450, 70], "P701": [10, None, 5, None], "P801": [None, 1, None, None],
                  "Ofer_inm": [300, None, None, None], "Ofer_fut": [100, None, None, None], "Edif_sep": [500, None, None, None],
                  "Edif_no_com": [None, 180, None, None], "Sin_inf": [None, None, None, None],
                  "Oferta_inm_unid": [3, None, None, None], "Oferta_fut_unid": [1, None, None, None], "Edif_sep_unid": [6, None, None, None],
                  "Preciom2_APTO": [90000, None, 80000, None]})
ed, L, d = roe.leer_base("base-final-anonimizada-roe-2022-1-abc.xlsx", xlsx(A))
igual(ed, "2022-1", "edición por nombre de archivo")
igual([o["mun"] for o in L], ["Santo Domingo de Guzmán", "Santo Domingo Este", "Santo Domingo Este", "Pedro Brand"], "municipio por código")
igual([o["est"] for o in L], ["En ejecución", "Paralizada", "Culminada", "En plano"], "estado por código")
igual([o["dest"] for o in L], ["Apartamentos", "Casas", "Mixto", "Otros"], "destino")
igual([o["nueva"] for o in L], [True, True, False, False], "obra nueva por ESTUDIO")
R = roe.resumen(ed, L)
igual(R["mun"]["tot"]["reg"], 4, "obras registradas")
igual(R["mun"]["tot"]["curso"], 3, "obras en curso (sin la culminada)")
igual(R["mun"]["tot"]["m2t"], 1280, "m² solo de obras en curso")
igual(R["mun"]["tot"]["uapto"], 10, "apartamentos en curso")
igual(R["mun"]["Santo Domingo Este"]["est"], {"Paralizada": 1, "Culminada": 1}, "estados por municipio")
igual(R["mun"]["tot"]["pm2"], None, "precio: menos de 5 obras no se publica")
igual(R["tiene"]["ven"], True, "la base trae ventas")
igual(roe.periodo("2022-1"), "2022-04", "período edición 1"); igual(roe.periodo("2021-2"), "2021-10", "período edición 2")

# formato 2026: textos, provincia + municipio, sin columnas de oferta
B = pd.DataFrame({"estudio": [261, 251, 181], "pobra": [1, 2, 2], "pprovi": [1, 32, 32], "pmunic": [1, 3, 6], "nom_muni": [None, None, "Los Alcarrizos"],
                  "p201": ["En ejecución", "Abandonada", "En plano"], "p603": ["A", "D", "B"], "p608": [2000, 300, 150], "p609": [1800, 250, 150],
                  "p701": [20, None, None], "p801": [None, None, 1]})
ed, L, d = roe.leer_base("base-de-datos-del-roe-2026-1-xyz.xlsx", xlsx(B))
igual(ed, "2026-1", "edición 2026-1")
igual([o["mun"] for o in L], ["Santo Domingo de Guzmán", "Santo Domingo Norte", "Los Alcarrizos"], "municipio por provincia+código o nombre")
igual([o["est"] for o in L], ["En ejecución", "Abandonada", "En plano"], "estado por texto")
igual([o["nueva"] for o in L], [True, False, False], "obra nueva por la marca de la base")
R = roe.resumen(ed, L)
igual(R["mun"]["tot"]["curso"], 2, "en curso sin la abandonada")
igual(R["tiene"]["ven"], False, "la base no trae ventas")
igual(R["cubre"], ["Los Alcarrizos", "Santo Domingo Norte", "Santo Domingo de Guzmán"], "municipios cubiertos")

# precios transcritos: estructura y coherencia
P = roe.precios()
for e, E in P["ediciones"].items():
    assert set(E["mun"]["v"]) == set(roe.MUNS), e
    assert all(v is None or 20000 < v < 400000 for v in list(E["mun"]["v"].values()) + list(E["bar"]["v"].values())), e
    assert E["bar"]["fuente"] and E["mun"]["fuente"] and E["url"].startswith("https://www.one.gob.do/"), e
    ok += 1
igual(P["ediciones"]["2026-1"]["bar"]["v"]["Ensanche Naco"], 164134, "Naco 2026-1 (gráfico 45, pág. 70)")
print(f"{ok} pruebas correctas, 0 con fallo")
