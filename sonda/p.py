import urllib.request, urllib.parse, io, sys, subprocess
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl"],check=False)
import site; sys.path.append(site.getusersitepackages()); import openpyxl
def get(u):
    p=urllib.parse.urlsplit(u); u=urllib.parse.urlunsplit((p.scheme,p.netloc,urllib.parse.quote(p.path),p.query,p.fragment))
    r=urllib.request.Request(u, headers={"User-Agent":"Mozilla/5.0 (Ambar terminal; datos abiertos)"})
    with urllib.request.urlopen(r, timeout=60) as f: return f.status, f.headers.get("content-type"), f.read()
D="https://descargas.one.gob.do/download/OGTIC/"
for n in ["Llegada_de_Pasajeros_Vía_Aérea_por_Año_y_Sexo_1999-2025.xlsx","Generación_de_Energía_en_República_Dominicana_2001-2025.xlsx","Poblacion_Afiliada_al_Sistema_Dominicano_de_Seguridad_Social_SDSS_2003_2025.xlsx"]:
    try:
        s,ct,b=get(D+n);print("\n==",n,s,ct,len(b))
        wb=openpyxl.load_workbook(io.BytesIO(b),read_only=True,data_only=True)
        for ws in wb.worksheets:
            R=[r for r in ws.iter_rows(values_only=True) if any(c is not None for c in r)];print(" hoja",ws.title,len(R))
            for r in R[:6]+[("...",)]+R[-4:]: print("   ",r[:8])
    except Exception as e: print("ERR",n,e)
# ¿el servidor de descargas de la ONE responde a otros archivos (no solo OGTIC)? Solo un HEAD/GET a la raíz y a un enlace de ICDV ya conocido
for u in ["https://descargas.one.gob.do/","https://www.one.gob.do/media/vcdbceg2/icdv-junio-2026.pdf"]:
    try: s,ct,b=get(u);print("\nPRUEBA",u,s,ct,len(b),b[:120])
    except Exception as e: print("\nPRUEBA",u,"ERR",e)
