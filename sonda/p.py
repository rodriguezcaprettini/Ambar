import json, urllib.request, urllib.parse, io, sys, subprocess, collections
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl"],check=False)
import site; sys.path.append(site.getusersitepackages()); import openpyxl
def get(u):
    p=urllib.parse.urlsplit(u); u=urllib.parse.urlunsplit((p.scheme,p.netloc,urllib.parse.quote(p.path),p.query,p.fragment))
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent":"Mozilla/5.0 (Ambar)"}), timeout=60) as f: return f.read()
D="https://descargas.one.gob.do/download/OGTIC/"
def rows(n):
    wb=openpyxl.load_workbook(io.BytesIO(get(D+n)),read_only=True,data_only=True);ws=wb.worksheets[0]
    return [r for r in ws.iter_rows(values_only=True) if any(c not in (None,"") for c in r)]
R=rows("Cantidad_de_Estudiantes_Matriculados_a_Inicio_del_Ano_Escolar_por_Sexo_segun_Nivel_y_Grado_2009_2025.xlsx")
print("MATRICULA 2009-2010 y 2024-2025");[print("  ",i,r[:4]) for i,r in enumerate(R) if r[2] in ("2009-2010","2024-2025")]
R=rows("Areas_Protegidas_en_Republica_Dominicana_2007-2024.xlsx")
print("AREAS");[print("  ",repr(r[0]),r[1:5]) for r in R if r[4] in (2007,2024)]
R=rows("Distribuccion_Absoluta_y_Porcencutal_de_los_Choques_Registrados_que_Causaron_Muertes_por_Ano_segun_Vehiculos_Involucrados_2007_2025.xlsx")
s=collections.defaultdict(lambda:[0,0]);
for r in R[1:]: s[r[3]][0]+=r[1] or 0; s[r[3]][1]+=r[2] or 0
print("CHOQUES suma por año (total, %)",dict(s));print("  2025:",[(r[0],r[1],r[2]) for r in R if r[3]==2025])
R=rows("Llegada_de_Pasajeros_Vía_Aérea_por_Año_y_Sexo_1999-2025.xlsx")
print("PASAJEROS 2024 F:");[print("  ",r[0],round(r[2])) for r in R if r[3]==2024 and r[1]=="Femenino"]
R=rows("Estimaciones_y_Proyecciones_de_la_Poblacion_Total_segun_Sexo_y_Grupos_Quinquenales_de_Edad_1950_2100.xlsx")
t=collections.defaultdict(float)
for r in R[1:]: t[(r[1].strip(),r[3])]+=r[2]
print("POBLACION",{k:v for k,v in t.items() if k[1] in (1950,2020,2025,2026,2050,2100)})
R=rows("Generación_de_Energía_en_República_Dominicana_2001-2025.xlsx")
print("ENERGIA 2023-2025",[(r[0],r[1],r[2],r[3]) for r in R if r[3] in (2023,2024,2025)])
R=rows("Tasa_de_Pobreza_Monetaria_General_y_Extrema_por_Regiones_de_Desarrollo_2000-2024.xlsx")
print("POBREZA 2024",[(r[0],r[1],r[2]) for r in R if r[3]==2024], "años",sorted({r[3] for r in R[1:]}))
R=rows("Numero_de_Votos_Validos_Obtenidos_en_las_Elecciones_Presidenciales_por_Partido_Politico_y_Alianza_segun_Provincia_y_Exterior_ONE_2016_2020_y_2024.xlsx")
t=collections.defaultdict(int)
for r in R[1:]: t[(r[3],r[0])]+=r[2] or 0
print("ELECCIONES totales",sorted(t.items()))
