import subprocess,sys,site,gzip,json
subprocess.run("sudo apt-get -qq update >/dev/null && sudo apt-get -qq install -y tesseract-ocr tesseract-ocr-spa poppler-utils >/dev/null",shell=True)
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","pdfplumber","pytesseract","pdf2image"]);sys.path.append(site.getusersitepackages())
sys.argv=["x","--no-subir","--forzar"]
sys.path.insert(0,"scripts"); sys.path.insert(0,"sonda")
import ratios_emisores as R
R.main()
o=json.loads(gzip.decompress(open("data/out/ratios_emisores.json.gz","rb").read()))
for c,e in o["ents"].items():
    print("=====",c,e["n"])
    for z in e["per"]:
        x=z["x"]; print(z["p"],z["via"],z["esc"],{k:round(v/1e6,1) for k,v in x.items()}); print("   ",z["r"]); print("   ",z["t"][:80])
