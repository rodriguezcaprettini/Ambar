import subprocess,sys,site
subprocess.run("sudo apt-get -qq update >/dev/null && sudo apt-get -qq install -y tesseract-ocr tesseract-ocr-spa poppler-utils >/dev/null",shell=True)
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","pdfplumber","pytesseract","pdf2image"]);sys.path.append(site.getusersitepackages())
sys.argv=["x","--forzar"]
sys.path.insert(0,"scripts"); sys.path.insert(0,"sonda")
import ratios_emisores as R
R.main()
