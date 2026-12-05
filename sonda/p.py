import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","openpyxl","xlrd","pdfplumber"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"sonda");import indice_series,contextlib,io,json
b=io.StringIO()
with contextlib.redirect_stdout(b):
    indice_series.main()
    try:
        import bc_omab;H=bc_omab.notas_hist();raros={k:v for k,v in H.items() if any((x.get("rp") is not None and x["rp"]<3) or (x.get("rc") is not None and x["rc"]<3) for x in v["x"])}
    except Exception as e: raros={"error":str(e)}
print(json.dumps({"raros":raros},ensure_ascii=False,default=str))
print(open("indice_series.json",encoding="utf-8").read())
