"""An invented folder (photos, bursts, screenshots with text, videos, documents) to try the viewer without anybody's pictures.
Usage:  .venv\\Scripts\\python demo.py "C:\\una\\carpeta\\nueva"     then:  .venv\\Scripts\\python repetidas.py "C:\\una\\carpeta\\nueva"
Only writes in a folder that does not exist yet. The videos and the AVI need ffmpeg."""
import os, random, shutil, subprocess, sys
from pathlib import Path

from PIL import Image, ImageDraw

import pelicula as pe
import pruebas as p

if len(sys.argv) != 2 or Path(sys.argv[1]).exists():
    raise SystemExit(__doc__)
R, r = Path(sys.argv[1]), random.Random(4)
C,W,S,D,V=R/"DCIM/Camera",R/"WhatsApp/Images",R/"Pictures/Screenshots",R/"Download",R/"Copia 2023/Camera"
for d in (C,W,S,D,V,R/"vacia"): d.mkdir(parents=True,exist_ok=True)
for k in range(90):
    y=2021+k%5; n=f"IMG_{y}{1+k%12:02d}{1+k%27:02d}_{10+k%12}{k%60:02d}{k%60:02d}.jpg"; im=p.photo(300+k,(1200,900) if k%4 else (900,1200)); im.save(C/n,quality=r.randint(70,95))
    if k%5==0: shutil.copy2(C/n,V/n)
    if k%9==0: im.resize((im.width//2,im.height//2)).save(W/f"IMG-{y}{1+k%12:02d}{1+k%27:02d}-WA{k:04d}.jpg",quality=50)
    if k%15==0: im.transform(im.size,Image.Transform.AFFINE,(1,0,9,0,1,6)).save(C/n.replace(f"{k%60:02d}.jpg",f"{min(59,k%60+2):02d}.jpg"),quality=90)
for k in range(30): p.chat(k).save(S/f"Screenshot_2024{1+k%12:02d}{1+k%27:02d}_1010{k:02d}.jpg",quality=88)
p.chat(5,clock="10:16").save(S/"Screenshot_20241111_111111.jpg",quality=88)
(D/"vacaciones.mp4").write_bytes(p.mp4(95,1920,1080,42_000_000)); shutil.copy2(D/"vacaciones.mp4",R/"Copia 2023/vacaciones (1).mp4"); (W/"VID-WA01.mp4").write_bytes(p.mp4(95,848,480,6_000_000))
(D/"manual.pdf").write_bytes(b"%PDF"+os.urandom(15_000_000)); shutil.copy2(D/"manual.pdf",D/"manual (1).pdf"); shutil.copy2(D/"manual.pdf",R/"Copia 2023/manual.pdf")
(D/"factura.pdf").write_bytes(b"MZ"+b"0"*999); (D/"juego.zip").write_bytes(b"PK\x03\x04"+os.urandom(9_000_000)); (D/"rota.jpg").write_bytes((C/sorted(os.listdir(C))[0]).read_bytes()[:20000]); (D/"nada.txt").write_bytes(b"")

if not pe.FFMPEG:
    raise SystemExit('Sin ffmpeg: hechas las fotos, sin vídeos ni documentos.')
old = R / "Copia 2023"
ff=lambda *a: subprocess.run([pe.FFMPEG,"-v","error","-y",*a],check=True)
ff("-f","lavfi","-i","mandelbrot=s=1280x720:r=24","-f","lavfi","-i","sine=f=330","-t","14","-c:v","libx264","-preset","veryfast","-pix_fmt","yuv420p","-c:a","aac",str(C/"VID_20240715_183000.mp4"))
ff("-i",str(C/"VID_20240715_183000.mp4"),"-vf","scale=640:-2","-crf","32",str(W/"VID-20240716-WA0003.mp4"))
ff("-f","lavfi","-i","testsrc2=s=960x540:r=24","-t","12","-c:v","mpeg4","-q:v","4",str(D/"boda antigua.avi")); shutil.copy2(D/"boda antigua.avi",old/"boda antigua.avi")
a=[p.photo(900+k,(1240,1754)) for k in range(3)]; a[0].save(D/"revista.pdf",save_all=True,append_images=a[1:]); shutil.copy2(D/"revista.pdf",old/"revista.pdf")
w='xmlns:w="w"'; par="".join(f"<w:p><w:t>{t}</w:t></w:p>" for t in ["Contrato de ejemplo","","Primera. Este documento es inventado para probar la vista previa.","Segunda. Solo se enseña el texto, sin el diseño original.","En Madrid, a 1 de enero."])
p.pack(D/"contrato.docx",{"word/document.xml":f"<w:document {w}>{par}</w:document>"}); shutil.copy2(D/"contrato.docx",old/"contrato.docx")
(D/"gastos.csv").write_text("fecha;concepto;importe\n"+"\n".join(f"{1+k%28:02d}/03/2024;Compra {k};{k*3.17:.2f}".replace(".",",") for k in range(60)),encoding="utf-8")
p.pack(D/"copia.zip",{f"fotos/img{k}.jpg":b"x"*999*k for k in range(1,20)})

for k,t in enumerate(["Factura de la luz 45,90 €","Contraseña del wifi: casa-azul","Cita con el médico mañana","Llama al 612 345 678","Entradas en www.ejemplo.com"]):
    im=p.chat(40+k).copy(); g=ImageDraw.Draw(im); g.rectangle((40,700,1040,830),fill="white"); g.text((60,725),t,fill="black",font_size=54); im.save(S/f"Screenshot_20250{k+1}11_1200{k:02d}.jpg",quality=90)
A=R/"Movil viejo"; A.mkdir(exist_ok=True)                                  # everything in it is elsewhere, one of them better there
for f in sorted((R/"DCIM/Camera").glob("*.jpg"))[:12]: shutil.copy2(f,A/f.name)
print('Hecha:', R)
p.pack(D/"fotos boda.zip",{f"boda/{n}":(C/n).read_bytes() for n in sorted(os.listdir(C))[:6]})
txt=[f"Punto {k}. Esto es un presupuesto inventado para ver que cambia entre una version y otra." for k in range(14)]
docx=lambda t: {"word/document.xml":f"<w:document {w}>"+"".join(f"<w:p><w:t>{x}</w:t></w:p>" for x in t)+"</w:document>"}
p.pack(D/"presupuesto.docx",docx(txt)); p.pack(D/"presupuesto_v2 final.docx",docx(txt[:6]+["Punto nuevo. Se incluye el transporte."]+txt[7:]))
A=R/"WhatsApp/Audio"; A.mkdir(); ff("-f","lavfi","-i","sine=f=300:d=14,tremolo=f=3:d=0.9,vibrato=f=2:d=0.9","-f","lavfi","-i","anoisesrc=d=14:c=pink:a=0.1:seed=3","-filter_complex","amix=2",str(D/"cancion.wav")); ff("-i",str(D/"cancion.wav"),"-b:a","32k",str(A/"PTT-20240301-WA0001.ogg"))
for k in range(4): p.photo(700+k,(900,900)).save(W/f"IMG-2024030{k+1}-WA010{k}.jpg",quality=70)
p.photo(720,(512,512)).save(W/"STK-20240301-WA0200.webp"); (D/"certificado.p12").write_bytes(os.urandom(2500)); (D/"DNI escaneado.txt").write_text("inventado",encoding="utf-8")
# to try the cleaning: a project (its copies are not proposed), a whole folder that is also elsewhere, and damaged files
J=R/"tienda web"; (J/"img").mkdir(parents=True); (J/"package.json").write_text("{}"); [(J/f"app{k}.js").write_text(str(k)) for k in range(20)]
for n in sorted(os.listdir(C))[:5]: shutil.copy2(C/n,J/"img"/n)
B=R/"Copia vieja del movil"; shutil.copytree(S,B/"Screenshots"); shutil.copytree(W,B/"WhatsApp")
v=(C/"VID_20240715_183000.mp4").read_bytes(); (R/"Pendrive roto").mkdir(); (R/"Pendrive roto/VID_20240715_183000.mp4").write_bytes(v[:len(v)//2]); (R/"Pendrive roto/recibo.pdf").write_bytes(bytes(40000)); (D/"foto.jpg.exe").write_bytes(b"MZ"+b"0"*2000)
