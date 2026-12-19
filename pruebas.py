"""Tests with invented pictures (nothing personal).  .venv\\Scripts\\python pruebas.py   ·   --medir CARPETA: how far real pictures move
when saved again (in memory, read only), to check the limits in analisis.py."""
import json, os, random, shutil, sys, tempfile, threading, unittest, urllib.error, urllib.request
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import ventana as vt, analisis as an, arbol as ar, repos as re_, comprobar as co, discos as di, documentos as do, extras as ex, informe as inf, sonido as so, memoria as me, modulos as mo, texto, pelicula as pe, repetidas as rp


def photo(seed, size=(1600, 1200)):
    r = np.random.default_rng(seed)
    im = Image.fromarray(r.integers(0, 256, (9, 12, 3), dtype=np.uint8)).resize(size, Image.Resampling.BICUBIC)
    d = ImageDraw.Draw(im)
    for _ in range(14):
        x, y, s = (int(v) for v in (r.integers(0, size[0]), r.integers(0, size[1]), r.integers(40, 300)))
        d.ellipse((x, y, x + s, y + s), fill=tuple(int(v) for v in r.integers(0, 256, 3)))
    return im


def chat(seed, size=(1080, 2400), clock="10:15"):
    r = random.Random(seed)
    im = Image.new("RGB", size, "#efe7dd"); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, size[0], 90), fill="#075e54"); d.text((40, 20), clock, fill="white", font_size=44)
    y = 160
    while y < size[1] - 200:
        mine, w, n = r.random() < .5, r.randint(350, 800), r.randint(1, 4)
        x = size[0] - w - 30 if mine else 30
        d.rounded_rectangle((x, y, x + w, y + 60 * n + 30), 24, fill="#d9fdd3" if mine else "white")
        for k in range(n):
            d.text((x + 24, y + 14 + 60 * k), "".join(r.choice("abcdefghij klmnop") for _ in range(w // 26)), fill="#222", font_size=42)
        y += 60 * n + 60
    return im


def mp4(secs, w, h, n):
    """The smallest MP4 header with a length and a picture size, then noise."""
    import struct
    box = lambda k, b: struct.pack(">I4s", len(b) + 8, k) + b
    mvhd = box(b"mvhd", bytes(12) + struct.pack(">II", 1000, int(secs * 1000)) + bytes(80)); tkhd = box(b"tkhd", bytes(76) + struct.pack(">II", w << 16, h << 16))
    return box(b"ftyp", b"isom") + box(b"mdat", os.urandom(n)) + box(b"moov", mvhd + box(b"trak", tkhd))


def pack(path, parts):
    import zipfile
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for n, b in parts.items(): z.writestr(n, b)


class Documents(unittest.TestCase):
    def setUp(self): self.t = Path(tempfile.mkdtemp(prefix="fotos-doc-")); self.addCleanup(shutil.rmtree, self.t)

    def test_text_and_tables(self):
        (self.t / "a.txt").write_bytes("Año nuevo".encode("cp1252")); self.assertEqual(do.read(str(self.t / "a.txt"))["texto"], "Año nuevo")
        (self.t / "b.csv").write_text("nombre;precio\nJamón;3,50\n", encoding="utf-8"); self.assertEqual(do.read(str(self.t / "b.csv"))["filas"], [["nombre", "precio"], ["Jamón", "3,50"]])

    def test_office(self):
        w = 'xmlns:w="w"'; pack(self.t / "c.docx", {"word/document.xml": f"<w:document {w}><w:p><w:t>Hola</w:t><w:tab/><w:t>Ana</w:t></w:p><w:p><w:t>Adiós</w:t></w:p></w:document>"})
        self.assertEqual(do.read(str(self.t / "c.docx"))["texto"], "Hola\tAna\nAdiós")
        pack(self.t / "d.xlsx", {"xl/sharedStrings.xml": "<sst><si><t>Total</t></si></sst>", "xl/worksheets/sheet1.xml": '<s><row><c r="A1" t="s"><v>0</v></c><c r="C1"><v>12</v></c></row></s>'})
        self.assertEqual(do.read(str(self.t / "d.xlsx"))["filas"], [["Total", "", "12"]])
        pack(self.t / "e.pptx", {"ppt/slides/slide1.xml": '<s xmlns:a="a"><a:p><a:t>Título</a:t></a:p></s>'}); self.assertIn("Título", do.read(str(self.t / "e.pptx"))["texto"])

    def test_bad_or_hostile_files_only_give_a_message(self):
        bomb = '<!DOCTYPE x [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;">]><w:document xmlns:w="w"><w:p><w:t>&b;</w:t></w:p></w:document>'
        pack(self.t / "f.docx", {"word/document.xml": bomb}); (self.t / "g.docx").write_bytes(b"no soy un zip"); (self.t / "h.xls").write_bytes(b"\xd0\xcf\x11\xe0" + bytes(900))
        for n in "fgh": self.assertEqual(do.read(str(next(self.t.glob(n + ".*"))))["tipo"], "no", n)


class Memory(unittest.TestCase):
    def setUp(self): self.t = Path(tempfile.mkdtemp(prefix="fotos-mem-")); self.addCleanup(shutil.rmtree, self.t)

    def test_marks_survive_and_rubbish_does_not(self):
        s = me.State(self.t); s.change({"marcas": ["C:/a.jpg"], "no": ["k1"], "tema": "dark", "previa": False, "otra": 1}); s.change({"marcas": [1, 2], "tema": "rosa"})
        self.assertEqual(me.State(self.t).now, {**me.EMPTY, "marcas": ["C:/a.jpg"], "no": ["k1"], "vistos": [], "tema": "dark", "previa": False})

    def texts(self, *lines):
        t = me.Texts(self.t, [(i, f"p{i}", f"k{i}", True) for i in range(len(lines))]); t.raw = {f"k{i}": x for i, x in enumerate(lines)}; t.flat = {k: me.plain(v) for k, v in t.raw.items()}; return t

    def test_search_without_accents_and_with_one_misread_letter(self):
        t = self.texts("Contrasega del wifi: casa", "Factura de luz 45,90 €", "Llama al 612 345 678", "Contraseña del banco", "")
        self.assertEqual([(x["i"], x["r"]) for x in t.search("contraseña")["res"]], [(3, 0), (0, 1)])                    # the sure one first
        self.assertEqual([x["i"] for x in t.search("LUZ factura")["res"]], [1]); self.assertEqual(t.search("luz wifi")["total"], 0)
        self.assertEqual([[x["i"] for x in t.search("", k)["res"]] for k in ("importes", "telefonos", "nada")], [[1], [2], [4]])
        self.assertEqual(t.search("")["total"], 0)

    def test_forget_leaves_nothing(self):
        t = self.texts("secreto"); t.forget(); self.assertEqual((t.search("secreto")["total"], (self.t / "textos.json").read_text()), (0, "{}"))

    @unittest.skipUnless(os.name == "nt", "lector de Windows")
    def test_windows_reads_a_screenshot(self):
        im = Image.new("RGB", (1080, 900), "white"); ImageDraw.Draw(im).text((60, 300), "Factura 4590 pagada", fill="black", font_size=70); f = self.t / "captura año.png"; im.save(f); t = me.Texts(self.t, [(0, str(f), "k", True)])
        t.start(False); [__import__("time").sleep(.2) for _ in range(100) if t.running]; self.assertEqual((t.error, t.search("factura 4590")["total"], t.status()["capturasLeidas"]), ("", 1, 1))


@unittest.skipUnless(pe.FFMPEG, "sin ffmpeg")
class Film(unittest.TestCase):
    def test_strip_conversion_and_info(self):
        import subprocess
        d = Path(tempfile.mkdtemp(prefix="fotos-vid-")); self.addCleanup(shutil.rmtree, d); v = str(d / "prueba.avi")
        subprocess.run([pe.FFMPEG, "-v", "error", "-f", "lavfi", "-i", "testsrc=s=640x360:d=4:r=10", "-c:v", "mpeg4", v], check=True)
        self.assertEqual(pe.info(v), (4.0, 640, 360)); im = Image.open(__import__("io").BytesIO(pe.strip(v, 4))); self.assertEqual(im.height, 120); self.assertAlmostEqual(im.width / pe.MOMENTS, 213, delta=2)
        a = np.asarray(im.convert("L"), dtype=int); w = im.width // pe.MOMENTS; self.assertGreater(np.abs(a[:, :w] - a[:, -w:]).mean(), 2)                     # they are different moments
        job = pe.playable(v, 1); head = job.stdout.read(4000); job.kill(); job.stdout.close(); job.wait(); self.assertIn(b"ftyp", head[:16])
        before = sorted(os.listdir(d)); self.assertEqual(before, ["prueba.avi"]); (d / "roto.mp4").write_bytes(b"x" * 500); self.assertIsNone(pe.strip(str(d / "roto.mp4"), 5))


class More(unittest.TestCase):
    def setUp(self):
        from concurrent.futures import ThreadPoolExecutor
        self.t = Path(tempfile.mkdtemp(prefix="fotos-mas-")).resolve(); self.ix = Path(tempfile.mkdtemp(prefix="fotos-mas-ix-")); self.pool = ThreadPoolExecutor(4)
        self.addCleanup(shutil.rmtree, self.t); self.addCleanup(shutil.rmtree, self.ix); self.addCleanup(self.pool.shutdown); self.old, rp.INDEX = rp.INDEX, self.ix; self.addCleanup(setattr, rp, "INDEX", self.old)

    def put(self, name, b): p = self.t / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b if isinstance(b, bytes) else b.encode("utf-8")); return p
    def files(self): return an.walk([self.t], set(), [])[0]
    def names(self, F, ids): return sorted(F[i]["n"] for i in ids)

    def test_zip_already_unpacked(self):
        self.put("suelto/a.txt", "hola"); self.put("suelto/otro nombre.bin", b"x" * 5000); self.put("suelto/c.txt", "holb")
        pack(self.t / "todo.zip", {"a.txt": b"hola", "dentro/b.bin": b"x" * 5000}); pack(self.t / "medio.zip", {"a.txt": b"hola", "b.bin": b"x" * 5000, "nuevo.txt": b"solo aqui"}); pack(self.t / "nada.zip", {"z.txt": b"zzzz"}); self.put("roto.zip", b"PK no")
        F = self.files(); z = ex.unpacked(F, self.pool); self.assertEqual([(F[x["i"]]["n"], x["fuera"], x["n"], x["faltan"]) for x in z], [("todo.zip", 2, 2, []), ("medio.zip", 2, 3, ["nuevo.txt"])])
        self.assertEqual(z[0]["donde"], str(self.t / "suelto"))

    def test_delicate_names(self):
        yes = ["cert.p12", "msgstore.db.crypt14", "DNI_Ana.jpg", "mis contraseñas.txt", "Nómina marzo.pdf", "tarjeta-sanitaria.pdf", "contactos.vcf"]; no = ["autoclave.pdf", "Dnipro.jpg", "dinero.txt", "companies.pdf", "IMG_20240101_101010.jpg"]
        F = [{"n": n, "x": os.path.splitext(n)[1].lower()} for n in yes + no]; self.assertEqual([F[i]["n"] for i, _ in ex.delicate(F)], yes)

    def test_versions_and_what_changes(self):
        base = [f"Cláusula {k}: el contrato inventado dice la cosa número {k} con algunas palabras más" for k in range(12)]
        self.put("contrato.txt", "\n".join(base)); self.put("contrato_v2 final.txt", "\n".join(base[:5] + ["Cláusula nueva"] + base[6:])); self.put("otro nombre.txt", "\n".join(base[:11])); self.put("factura enero.txt", "una cosa"); self.put("factura febrero.txt", "otra")
        self.put("IMG (1).txt", "x"); F = self.files(); v = ex.versions(F, {}, self.pool); self.assertEqual([self.names(F, g["f"]) for g in v], [["contrato.txt", "contrato_v2 final.txt", "otro nombre.txt"]]); self.assertEqual(v[0]["por"], "nombre")
        ch = [c for c in ex.changes(str(self.t / "contrato.txt"), str(self.t / "contrato_v2 final.txt")) if c[0] != " "]; self.assertEqual(ch, [["-", base[5]], ["+", "Cláusula nueva"]])

    def test_same_sound_in_other_format(self):
        if not pe.FFMPEG: self.skipTest("sin ffmpeg")
        import subprocess
        ff = lambda *a: subprocess.run([pe.FFMPEG, "-v", "error", "-y", *a], check=True)
        def song(seed, n):
            r = np.random.default_rng(seed); t = np.arange(22050 * 12) / 22050; w = sum(np.sin(2 * np.pi * f * t) * (np.sin(2 * np.pi * g * t) > 0) for f, g in zip(r.uniform(100, 2300, 8), r.uniform(.3, 3, 8)))
            import wave
            with wave.open(str(self.t / n), "wb") as o: o.setnchannels(1); o.setsampwidth(2); o.setframerate(22050); o.writeframes((w * 2500).astype(np.int16).tobytes())
        song(1, "uno.wav"); song(2, "otra.wav"); ff("-i", str(self.t / "uno.wav"), "-b:a", "48k", str(self.t / "uno.mp3")); ff("-i", str(self.t / "uno.wav"), "-b:a", "24k", str(self.t / "nota.ogg"))
        F = self.files(); g = so.same_sound(F, {}, self.pool, self.ix); self.assertEqual([self.names(F, x) for x in g], [["nota.ogg", "uno.mp3", "uno.wav"]])
        from unittest import mock
        with mock.patch.object(so, "listen", side_effect=AssertionError("no debería escucharlo otra vez")): self.assertEqual(len(so.same_sound(self.files(), {}, self.pool, self.ix)), 1)

    def test_disk_remembered_and_new_files(self):
        usb, new = self.t / "usb", self.t / "nueva"; usb.mkdir(); new.mkdir(); a = photo(1); a.save(usb / "a.jpg", quality=95); self.put("usb/doc.pdf", b"%PDF" + b"1" * 4000)
        shutil.copy2(usb / "doc.pdf", new / "otro.pdf"); a.resize((800, 600), Image.Resampling.LANCZOS).save(new / "peq.jpg", quality=70); photo(2).save(new / "solo aqui.jpg"); chat(1).save(usb / "Screenshot_1.jpg"); chat(1, clock="11:11").save(new / "Screenshot_2.jpg")
        self.assertEqual(rp.main([str(usb), "--recordar", "USB Azul", "--solo-texto"]), 0); os.rename(usb, self.t / "desenchufado")
        got = {}; self.assertEqual(rp.main([str(new), "--contra", "usb azul", "--solo-texto"], got.update), 0); name = lambda i: got["f"][i][1]
        self.assertEqual({name(i): (how, os.path.basename(p)) for i, how, p in got["discos"][0]["hay"]}, {"otro.pdf": (0, "doc.pdf"), "peq.jpg": (1, "a.jpg")}); self.assertEqual(sorted(map(name, got["nuevo"])), ["Screenshot_2.jpg", "solo aqui.jpg"])
        os.rename(self.t / "desenchufado", usb); both = {}; self.assertEqual(rp.main([str(new), "--contra", str(usb), "--solo-texto"], both.update), 0)
        self.assertEqual(sorted(both["f"][i][1] for i in both["nuevo"]), ["Screenshot_2.jpg", "solo aqui.jpg"]); self.assertEqual(both["discos"], [])                  # the disk itself is there: it would match itself
        inner = {}; shutil.copytree(usb, new / "copia"); rp.main([str(new), "--contra", str(new / "copia"), "--solo-texto"], inner.update); self.assertEqual(sorted(inner["f"][i][1] for i in inner["nuevo"]), ["Screenshot_2.jpg", "solo aqui.jpg"])
        self.assertIn("LO QUE NO ESTÁ EN", co.summary(both)); self.assertEqual(rp.main(["--olvidar", "USB azul"]), 0); self.assertEqual(di.known(self.ix), [])
        for bad in (["--contra", "x"], [str(new), "--contra", "no existe"], [str(new), "--contra", str(new)], [str(new), "--puerto", "x"], [str(new), "--recordar"], [str(new), "--borrar"]): self.assertEqual(rp.main(bad), 2, bad)

    def test_damaged_file_is_noticed(self):
        p, q = self.put("a.bin", b"a" * 9000), self.put("copia.bin", b"a" * 9000); self.put("b.bin", b"b" * 10)
        run = lambda: (h := di.Health(self.ix, [(i, f["p"], f["s"], int(f["m"])) for i, f in enumerate(self.files())]), h.work())[0]
        self.assertEqual(run().status()["nuevos"], 3); st = p.stat(); p.write_bytes(b"a" * 8999 + b"X"); os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
        h = run(); bad = h.status()["malos"]; self.assertEqual([(h.files[b[0]][1], b[2]) for b in bad], [(str(p), str(q))]); self.assertEqual(len(run().status()["malos"]), 1)      # said again until accepted
        h.accept(bad[0][0]); self.assertEqual(run().status()["malos"], []); p.write_bytes(b"editado"); self.assertEqual(run().status()["malos"], [])                            # a normal edit changes the date

    def test_report_is_safe_html(self):
        self.put("<b>x&.txt", "1") if os.name != "nt" else self.put("a&b 'c'.txt", "1"); d = rp.analyse([self.t]); d["carpetas"] = [c + "<script>" for c in d["carpetas"]]
        t = inf.page(d); self.assertNotIn("<script>", t); self.assertIn("&lt;script&gt;", t); self.assertIn("a&amp;b", t) if os.name == "nt" else None


class Fast(unittest.TestCase):
    """The shortcuts must never change the result."""
    def brute(self, n, A):
        order, out = np.argsort(-A["px"], kind="stable"), []
        for first in (True, False):
            free, groups = np.ones(n, bool), []
            if not first:
                for g in out[0]: free[g[1:]] = False
            for i in order:
                if not free[i]: continue
                free[i] = False; rest = np.flatnonzero(free)
                if not len(rest): break
                ham = np.bitwise_count(A["bits"][rest] ^ A["bits"][i]).sum(1); rest = rest[ham <= (an.SAME_BITS if first else np.where(A["cap"][rest] | A["cap"][i], 24, 80))]
                if not len(rest): continue
                hit = rest[an.compare(i, rest, A)[0 if first else 1]]
                if len(hit): free[hit] = False; groups.append([int(i), *map(int, hit)])
            out.append(groups)
        return out[0], out[1]

    def test_same_groups_as_comparing_everything(self):
        for seed in range(3):
            r, g, n = np.random.default_rng(seed), [], 700
            for k in range(n):
                if k % 4:
                    x = np.roll(g[k - 1].astype(np.float32), int(r.integers(0, 3)), 1) * r.uniform(.93, 1.05) + r.uniform(-6, 6); y = int(r.integers(0, 60)); x[y:y + 2, :int(r.integers(1, 40))] = r.integers(0, 255)
                else: x = np.asarray(Image.fromarray(r.integers(0, 256, (7, 7), dtype=np.uint8)).resize((64, 64), Image.Resampling.BICUBIC))
                g.append(np.clip(x, 0, 255).astype(np.uint8))
            G = np.stack(g); w = np.where(r.random(n) < .2, 2160, 1080); cap = np.repeat(r.random(n // 4 + 1) < .5, 4)[:n]; cap[::37] ^= True
            A = {"gray": G, "bits": np.stack([an.bits(x) for x in g]), "rgb": G[:, 8::16, 8::16, None].repeat(3, 3), "t": np.where(r.random(n) < .1, np.nan, np.arange(n) * 9.), "cap": cap, "w": w, "h": w * 2, "px": w * w * 2, "ratio": .5 * r.uniform(.985, 1.015, n)}
            a = self.brute(n, A); self.assertEqual(a, an.group_pictures(list(range(n)), A)); self.assertGreater(len(a[0]) + len(a[1]), 50)

    def test_index_follows_the_files(self):
        t, old = Path(tempfile.mkdtemp(prefix="fotos-ix-")).resolve(), rp.INDEX; self.addCleanup(shutil.rmtree, t); self.addCleanup(setattr, rp, "INDEX", old); rp.INDEX = t / "ix"; d = t / "x"; d.mkdir()
        run = lambda: rp.analyse([d]); cats = lambda r: sorted((g["c"], tuple(sorted(r["f"][i][1] for i in g["f"]))) for g in r["grupos"])
        photo(1).save(d / "a.jpg", quality=90); shutil.copy2(d / "a.jpg", d / "b.jpg"); photo(1).resize((800, 600)).save(d / "c.jpg"); (d / "x.bin").write_bytes(b"1" * 300_000); (d / "y.bin").write_bytes(b"1" * 300_000)
        one = cats(run()); self.assertEqual(one, [("identicas", ("a.jpg", "b.jpg")), ("identicas", ("x.bin", "y.bin")), ("misma", ("a.jpg", "c.jpg"))]); self.assertEqual(cats(run()), one)
        (d / "y.bin").write_bytes(b"1" * 150_000 + b"2" + b"1" * 149_999); os.utime(d / "y.bin", (1, 1)); photo(2).save(d / "b.jpg", quality=90); os.utime(d / "b.jpg", (1, 1))                    # same size, other content in the middle
        self.assertEqual(cats(run()), [("misma", ("a.jpg", "c.jpg"))]); shutil.copy2(d / "x.bin", d / "z.bin"); (d / "c.jpg").unlink(); size = (rp.INDEX / "grises.bin").stat().st_size; photo(3).save(d / "e.jpg")
        self.assertEqual(cats(run()), [("identicas", ("x.bin", "z.bin"))]); self.assertEqual((rp.INDEX / "grises.bin").stat().st_size, size)                                      # the place of the one that is gone is used again


class Cleaning(unittest.TestCase):
    def setUp(self): self.t = Path(tempfile.mkdtemp(prefix="fotos-lim-")).resolve(); self.addCleanup(shutil.rmtree, self.t); self.old, rp.INDEX = rp.INDEX, self.t / "ix"; self.addCleanup(setattr, rp, "INDEX", self.old); self.d = self.t / "x"; self.d.mkdir()
    def put(self, n, b=b"x"): p = self.d / n; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b); return p

    def test_damaged_files(self):
        pdf = b"%PDF-1.4" + b"1" * 9000 + b"%%EOF\n"; good = mp4(9, 640, 480, 9000); pack(self.d / "b.docx", {"word/document.xml": "<w/>" * 900, "o.bin": os.urandom(9000)}); z = (self.d / "b.docx").read_bytes()
        for n, b in {"bien.pdf": pdf, "medio.pdf": pdf[:5000], "bien.mp4": good, "medio.mp4": good[:6000], "sin indice.mp4": good[:good.index(b"moov") - 4], "ceros.xlsx": bytes(9000), "medio.docx": z[:5000], "con clave.docx": b"\xd0\xcf\x11\xe0" + b"1" * 5000}.items(): self.put(n, b)
        bad = {p.name: w for p in self.d.iterdir() if (w := ex.damage(str(p), p.suffix, p.stat().st_size))}; self.assertEqual(sorted(bad), ["ceros.xlsx", "medio.docx", "medio.mp4", "medio.pdf", "sin indice.mp4"]); self.assertIn("ceros", bad["ceros.xlsx"])

    def test_projects_are_told_from_photo_folders(self):
        for n in ("web/package.json", "web/src/a.js", "web/src/img/logo.png", "web/sub/package.json", "fotos/requirements.txt", "cosas/app/pom.xml", "cosas/app/A.java", "cosas/carta.txt", "git/leeme.txt"): self.put(n)
        for k in range(40): self.put(f"fotos/IMG_20240101_1010{k:02d}.jpg")
        (self.d / "git/.git").mkdir(); sk = []; F, D = an.walk([self.d], set(), [], skipped=sk); self.assertEqual(sorted(os.path.relpath(D[n], self.d) for n in ex.projects(F, D, sk)), [os.path.join("cosas", "app"), "git", "web"])

    def test_shortcut_to_nowhere(self):
        import subprocess
        if os.name != "nt": self.skipTest("solo Windows")
        a = self.put("año/destino.txt"); self.put("otro.txt")
        ps = "$w=New-Object -ComObject WScript.Shell; " + "".join(f"$l=$w.CreateShortcut('{self.d / n}'); $l.TargetPath='{t}'; $l.Save(); " for n, t in (("roto.lnk", a), ("vale.lnk", self.d / "otro.txt")))
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True, capture_output=True); a.unlink(); F = an.walk([self.d], set(), [])[0]; self.assertEqual([(F[i]["n"], t) for i, t in ex.broken_links(F)], [("roto.lnk", str(a))])

    def test_before_deleting_it_checks_the_other_copy(self):
        for n in ("a/1.bin", "b/1.bin", "a/2.bin", "b/2.bin"): self.put(n, b"1" * 9000 if "1." in n else b"2" * 9000)
        (self.d / "a/node_modules").mkdir(); self.put("c/y.txt"); data = rp.analyse([self.d]); self.assertEqual([os.path.basename(data["carpetas"][n]) for n in data["incompletas"]], ["a"]); self.assertFalse(data["parcial"])
        s, url = rp.serve(data); threading.Thread(target=s.serve_forever, daemon=True).start(); at = {os.path.relpath(os.path.join(data["carpetas"][f[0]], f[1]), self.d).replace(os.sep, "/"): i for i, f in enumerate(data["f"])}
        post = lambda w, b: json.loads(urllib.request.urlopen(urllib.request.Request(url + w, data=json.dumps(b).encode(), method="POST", headers={"X-Fotos": "1"})).read())
        pairs = [[at["a/1.bin"], at["b/1.bin"], True], [at["a/2.bin"], at["b/2.bin"], True]]; self.assertEqual(post("asegurar", {"pares": pairs}), [])
        (self.d / "b/1.bin").unlink(); (self.d / "b/2.bin").write_bytes(b"2" * 8999 + b"3"); self.assertEqual(post("asegurar", {"pares": [*pairs, [0, 0, True], [0, 99999, True]]}), [pairs[0][0], pairs[1][0], 0, 0])
        with self.assertRaises(urllib.error.HTTPError): post("seleccionar", {"i": [at["a/1.bin"], at["c/y.txt"]]})                                                    # two folders at once: no
        s.shutdown()


class Modules(unittest.TestCase):
    def test_finds_every_one_and_says_if_it_comes_back(self):
        t = Path(tempfile.mkdtemp(prefix="fotos-nm-")).resolve(); self.addCleanup(lambda: shutil.rmtree("\\\\?\\" + str(t) if os.name == "nt" else t))
        def put(n, b=b"x"): p = t / n; os.makedirs(mo._long(str(p.parent)), exist_ok=True); open(mo._long(str(p)), "wb").write(b); return p
        for n in ("web/package.json", "web/package-lock.json", "web/packages/ui/package.json", "viejo/package.json", "suelto/otro.txt", "windows/app/package.json", "windows/app/yarn.lock", "py/venv/Lib/site-packages/juego/package.json"): os.utime(put(n), (1.5e9, 1.5e9))
        put("web/node_modules/a/i.js", b"1" * 1000); put("web/node_modules/a/node_modules/b/i.js", b"1" * 500); put("web/packages/ui/node_modules/c.js", b"1" * 10); put("viejo/node_modules/x.js", b"1" * 300); put("suelto/node_modules/.pnpm/y.js", b"1" * 20); put("windows/app/node_modules/z.js"); put("py/venv/Lib/site-packages/juego/node_modules/z.js")
        put("web/node_modules/" + "/".join(["carpeta con nombre largo"] * 14) + "/fin.js", b"1" * 7)
        r, denied = mo.rows([t]); at = {os.path.relpath(x["ruta"], t).replace(os.sep, "/"): x for x in r}; self.assertEqual(denied, 0)
        self.assertEqual({k: (x["bytes"], x["n"], x["estado"], x["orden"]) for k, x in at.items()}, {"web/node_modules": (1507, 3, "igual", "npm ci"), "web/packages/ui/node_modules": (10, 1, "igual", "npm ci"), "viejo/node_modules": (300, 1, "versiones", "npm install"), "suelto/node_modules": (20, 1, "sin", ""),
            "windows/app/node_modules": (1, 1, "igual", "yarn install"), "py/venv/Lib/site-packages/juego/node_modules": (1, 1, "programa", "")})
        self.assertEqual(at["web/packages/ui/node_modules"]["donde"], str(t / "web")); self.assertEqual(at["web/node_modules"]["uso"], 1_500_000_000); self.assertTrue(at["suelto/node_modules"]["pnpm"]); self.assertEqual(r[0]["ruta"], str(t / "web" / "node_modules"))
        self.assertEqual(len(mo.csv(r).split("\r\n")), 7)


class Seven(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp(prefix="fotos-siete-")).resolve(); self.addCleanup(self.wipe)
    def wipe(self):
        for p in self.t.rglob("*"):
            if p.is_file(): p.chmod(0o666)                                  # git keeps its objects read only
        shutil.rmtree(self.t)
    def put(self, n, b=b"x"): p = self.t / n; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b); return p
    def disk(self): return {str(p): (p.stat().st_size, p.stat().st_mtime_ns, p.read_bytes() if p.is_file() else None) for p in self.t.rglob("*")}

    def test_tree_adds_everything_up(self):
        self.put("a/b/1", b"1" * 1000); self.put("a/2", b"1" * 500); self.put("c/node_modules/3", b"1" * 4000); self.put("4", b"1" * 10); t, denied = ar.weigh(self.t)
        self.assertEqual((t[str(self.t)][:2], t[str(self.t / "a")][:2], t[str(self.t / "c")][:2], denied), ([5510, 4], [1500, 2], [4000, 1], 0))
        L = ar.draw(t, str(self.t), rp.human, 2, 1); self.assertIn("c", L[1]); self.assertIn("node_modules", L[2]); self.assertIn("1 carpetas más", L[-1])

    def test_addresses_never_show_a_password(self):
        for u in ("https://ana:CLAVE@github.com/Ana/Web.git", "git@github.com:ana/web.git", "ssh://git@github.com/ana/web", "https://github.com/ana/web/"): self.assertEqual(re_.clean(u), "github.com/ana/web", u)
        self.assertTrue(re_.clean(r"D:\\copias\\web.git").startswith("carpeta "))

    def test_repositories_are_read_and_never_changed(self):
        if not re_.GIT: self.skipTest("sin git")
        import subprocess
        g = lambda d, *a: subprocess.run([re_.GIT, "-c", "user.name=x", "-c", "user.email=x@x.invalid", "-c", "init.defaultBranch=main", "-c", "protocol.file.allow=always", "-C", str(self.t / d), *a], check=True, capture_output=True)
        self.put("origen/a.txt", b"uno"); g("origen", "init"); g("origen", "add", "."); g("origen", "commit", "-m", "1")
        for n in ("limpio", "cambiado", "sinsubir"): g(".", "clone", str(self.t / "origen"), n); g(n, "remote", "set-url", "origin", "https://ana:CLAVE@example.invalid/ana/web.git")
        self.put("cambiado/a.txt", b"dos"); self.put("sinsubir/b.txt"); g("sinsubir", "add", "."); g("sinsubir", "commit", "-m", "2"); os.utime(self.t / "limpio/a.txt", (1e9, 1e9))
        (self.t / "limpio/.git/hooks").mkdir(exist_ok=True); trap = self.t / "trampa"; g("limpio", "config", "core.fsmonitor", f"echo x > '{trap.as_posix()}'")
        before = self.disk(); r = {os.path.basename(x["ruta"]): x for x in re_.rows([str(self.t / n) for n in ("origen", "limpio", "cambiado", "sinsubir")])}; self.assertEqual(self.disk(), before); self.assertFalse(trap.exists())
        self.assertEqual({k: (x["estado"], x["cambios"], x["sinSubir"]) for k, x in r.items()}, {"origen": ("solo", 0, 1), "limpio": ("subido", 0, 0), "cambiado": ("pendiente", 1, 0), "sinsubir": ("pendiente", 0, 1)})
        self.assertEqual(r["limpio"]["remoto"], "example.invalid/ana/web"); self.assertNotIn("CLAVE", json.dumps(r)); self.assertEqual(r["limpio"]["rama"], "main"); self.assertGreater(r["limpio"]["bytes"], 0)

    def test_the_viewer_searches_change_nothing(self):
        for n in ("web/package.json", "web/a.js", "web/node_modules/b/i.js", "web/.git/HEAD", "otro/package.json", "otro/a.js"): self.put(n, n.encode())
        old, rp.INDEX = rp.INDEX, Path(tempfile.mkdtemp(prefix="fotos-ix-")); self.addCleanup(shutil.rmtree, rp.INDEX); self.addCleanup(setattr, rp, "INDEX", old); before = self.disk(); d = rp.analyse([self.t]); self.assertEqual(len(d["_saltadas"]), 2)
        s, url = rp.serve(d); threading.Thread(target=s.serve_forever, daemon=True).start(); get = lambda w: json.loads(urllib.request.urlopen(url + w).read()); self.assertNotIn("_saltadas", get("datos.json"))
        for w in ("modulos", "repos", "resto"):
            urllib.request.urlopen(urllib.request.Request(url + w, data=b'{"orden":"buscar"}', method="POST", headers={"X-Fotos": "1"})).read()
            for _ in range(100):
                if (r := get(w))["listo"]: break
                __import__("time").sleep(.1)
            self.assertTrue(r["listo"], w); self.assertTrue(r["lista"] and all(x["esta"] for x in r["lista"]), w)
        s.shutdown(); self.assertEqual(self.disk(), before)


class Sixth(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp(prefix="fotos-seis-")).resolve(); self.addCleanup(shutil.rmtree, self.t); self.d = self.t / "x"; self.d.mkdir(); self.old, rp.INDEX = rp.INDEX, self.t / "ix"; self.addCleanup(setattr, rp, "INDEX", self.old)
    def put(self, n, b): p = self.d / n; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b); return p

    def test_diary_says_where_the_other_one_is(self):
        a, b, u, m = self.put("a/1.bin", b"1" * 20000), self.put("b/1.bin", b"1" * 20000), self.put("unico.bin", b"2" * 30000), self.put("mover.bin", b"3" * 20000); self.put("mover2.bin", b"4" * 20000); self.put("chico.txt", b"x"); rp.analyse([self.d]); self.assertEqual(me.Diary(rp.INDEX).rows, [])
        a.unlink(); u.unlink(); (self.d / "chico.txt").unlink(); (self.d / "c").mkdir(); os.rename(m, self.d / "c" / "mover.bin"); rp.analyse([self.d]); D = {os.path.basename(x["r"]): (x["c"], x["i"]) for x in me.Diary(rp.INDEX).rows}
        self.assertEqual(D, {"1.bin": (str(b), True), "unico.bin": ("", False), "mover.bin": (str(self.d / "c" / "mover.bin"), True)}); self.put("unico.bin", b"2" * 30000); rp.analyse([self.d]); R = me.Diary(rp.INDEX).rows; self.assertEqual((len(R), [os.path.basename(x["r"]) for x in R if x.get("v")]), (3, ["unico.bin"]))

    def test_diary_knows_the_remembered_disks(self):
        self.put("a.bin", b"1" * 20000); self.put("otro.bin", b"2" * 20000); usb = self.t / "usb"; usb.mkdir(); shutil.copy2(self.d / "a.bin", usb / "z.bin"); rp.analyse([usb], "USB azul"); d = rp.analyse([self.d]); (self.d / "a.bin").unlink(); (self.d / "otro.bin").unlink()
        s, url = rp.serve(d); threading.Thread(target=s.serve_forever, daemon=True).start(); at = {f[1]: i for i, f in enumerate(d["f"])}; send = lambda b: json.loads(urllib.request.urlopen(urllib.request.Request(url + "diario", data=json.dumps(b).encode(), method="POST", headers={"X-Fotos": "1"})).read())
        self.assertEqual(send({"filas": [[at["a.bin"], -1, False], [at["otro.bin"], -1, False], [99, -1, False]]}), 2); self.assertEqual({os.path.basename(x["r"]): x.get("u") for x in me.Diary(rp.INDEX).rows}, {"a.bin": ["USB azul"], "otro.bin": None}); s.shutdown()

    def test_looking_only_at_pictures_forgets_nothing(self):
        from unittest import mock
        self.put("a.bin", b"1" * 20000); self.put("b.bin", b"1" * 20000); photo(1).save(self.d / "f.jpg"); rp.analyse([self.d]); d = rp.analyse([self.d], only={"imagen"}); self.assertEqual(len(d["f"]), 1); self.assertEqual(me.Diary(rp.INDEX).rows, [])
        with mock.patch.object(an, "same_bytes", side_effect=AssertionError("ya estaba comparado")), mock.patch.object(an.hashlib, "sha256", side_effect=AssertionError("ya estaba leído")): self.assertEqual(len(rp.analyse([self.d])["grupos"]), 1)

    def test_old_screenshots_by_what_they_say(self):
        say = {"codigos": ["Tu código de verificación es 482913. No lo compartas", "BBVA: clave de un solo uso 9931 para"], "entradas": ["Tarjeta de embarque MAD-LPA asiento 14C", "Localizador: X7Y2"], "envios": ["Tu paquete está en reparto", "SEUR: entrega prevista"], "citas": ["Recordatorio de tu cita con el dentista", "Cita previa confirmada"]}
        for k, L in say.items():
            for t in L: self.assertEqual([x for x in say if me.KINDS[x].search(me.plain(t))], [k], t)
        for t in ("Hola, ¿quedamos mañana?", "el codigo de la puerta", "Feliz cumpleaños", "def entrada(x): return 1"): self.assertFalse([x for x in say if me.KINDS[x].search(me.plain(t))], t)

    def test_send_to_only_with_a_yes(self):
        if os.name != "nt": self.skipTest("solo Windows")
        to = self.t / "enviar a"; to.mkdir(); self.assertEqual(rp.send_to(str(to), lambda q: "n"), 1); self.assertEqual(list(to.iterdir()), []); self.assertEqual(rp.send_to(str(to), lambda q: "sí"), 0)
        self.assertEqual([p.name for p in to.iterdir()], ["Buscar repetidas.lnk"]); self.assertEqual(ex.target(str(to / "Buscar repetidas.lnk")), str(rp.HERE / "Buscar repetidas.bat")); self.assertEqual(rp.send_to(str(to), lambda q: self.fail("ya estaba")), 0)

    def test_recycle_bin_is_only_asked(self): self.assertTrue(all(type(x) is int and x >= 0 for x in vt.trash(str(self.t))))


class Find(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="fotos-")); c, w = cls.tmp / "DCIM" / "Camera", cls.tmp / "WhatsApp" / "Images"
        s, e = cls.tmp / "Pictures" / "Screenshots", cls.tmp / "Download" / "muy" / "dentro"
        for d in (c, w, s, e): d.mkdir(parents=True)
        a = photo(1); a.save(c / "IMG_20240801_101010.jpg", quality=95)
        shutil.copy2(c / "IMG_20240801_101010.jpg", e / "IMG (1).jpg")                              # identical, deep inside
        a.resize((800, 600), Image.Resampling.LANCZOS).save(w / "IMG-20240802-WA0001.jpg", quality=55)               # sent over WhatsApp
        a.save(w / "igual.png")
        ex = Image.Exif(); ex[0x0112] = 6; a.rotate(90, expand=True).save(w / "girada.jpg", quality=90, exif=ex)      # turned by its EXIF
        for k in range(8): photo(100 + k).save(c / f"otra{k}.jpg", quality=90)
        b = photo(50); b.save(c / "IMG_20240803_120000.jpg", quality=92)                             # a burst
        b.transform(b.size, Image.Transform.AFFINE, (1, 0, 14, 0, 1, 9)).save(c / "IMG_20240803_120002.jpg", quality=92)
        for k in range(12): chat(k).save(s / f"Screenshot_2024080{k % 9 + 1}_1010{k:02d}.jpg", quality=90)
        chat(3, clock="10:16").save(s / "Screenshot_20240809_222222.jpg", quality=90)                # same chat, another minute
        (e / "video.mp4").write_bytes(os.urandom(3_000_000)); shutil.copy2(e / "video.mp4", w / "video copia.mp4")
        (e / "mismo-tamano.bin").write_bytes(b"a" * 3_000_000); (e / "rota.jpg").write_bytes((c / "otra1.jpg").read_bytes()[:9000])
        (e / "factura.pdf").write_bytes(b"MZ" + b"x" * 900); (e / "peli.crdownload").write_bytes(b"x" * 50); (cls.tmp / "sin-nada").mkdir()
        (e / "VID_1.mp4").write_bytes(mp4(9.5, 1920, 1080, 9000)); (w / "VID_reenviado.mp4").write_bytes(mp4(9.5, 848, 480, 2000)); (w / "VID_2.mp4").write_bytes(mp4(12, 848, 480, 2100)); (w / "VID_3.mp4").write_bytes(mp4(9.5, 848, 480, 2200))
        cls.before = cls.photo_of_disk(cls)
        stills = {"VID_1.mp4": 1, "VID_reenviado.mp4": 1, "VID_2.mp4": 1, "VID_3.mp4": 2}                               # invented videos have no picture
        cls.real, rp.ventana.still = rp.ventana.still, lambda p, side=256: photo(stills[os.path.basename(p)], (256, 144)) if os.path.basename(p) in stills else None
        rp.INDEX = cls.tmp.parent / (cls.tmp.name + "-indice")
        cls.d = rp.analyse([cls.tmp]); print()

    @classmethod
    def tearDownClass(cls):
        rp.ventana.still = cls.real; shutil.rmtree(cls.tmp); shutil.rmtree(rp.INDEX, ignore_errors=True)

    def photo_of_disk(self):
        return {str(p): (p.stat().st_size, p.stat().st_mtime_ns) for p in self.tmp.rglob("*")}

    def groups(self, c):
        return [sorted(self.d["f"][i][1] for i in g["f"]) for g in self.d["grupos"] if g["c"] == c]

    def test_identical(self):
        self.assertEqual(sorted(self.groups("identicas")), [["IMG (1).jpg", "IMG_20240801_101010.jpg"], ["video copia.mp4", "video.mp4"]])

    def test_same_picture_other_file(self):
        g = self.groups("misma"); self.assertEqual(len(g), 1, g)
        self.assertEqual({x for x in g[0] if x != "IMG (1).jpg"} - {"IMG_20240801_101010.jpg"}, {"IMG-20240802-WA0001.jpg", "igual.png", "girada.jpg"})

    def test_day_in_whatsapp_names(self):
        from datetime import datetime
        f = next(f for f in self.d["f"] if f[1] == "IMG-20240802-WA0001.jpg"); self.assertEqual(datetime.fromtimestamp(f[7]).strftime("%Y-%m-%d"), "2024-08-02")

    def test_look_alikes(self):
        self.assertEqual(self.groups("parecidas"), [["IMG_20240803_120000.jpg", "IMG_20240803_120002.jpg"]])
        self.assertEqual(self.groups("capturas"), [["Screenshot_20240804_101003.jpg", "Screenshot_20240809_222222.jpg"]])     # never two different chats

    def test_keeps_the_best(self):
        g = next(g for g in self.d["grupos"] if g["c"] == "misma"); f = self.d["f"][g["f"][0]]
        self.assertEqual(tuple(f[5:7]), (1600, 1200)); self.assertNotIn("WA0001", f[1])
        g = next(g for g in self.d["grupos"] if g["c"] == "identicas" and self.d["f"][g["f"][0]][4] == "imagen")
        self.assertIn("Camera", self.d["carpetas"][self.d["f"][g["f"][0]][0]]); self.assertIn("carpeta original", g["why"])

    def test_only_chosen_folders(self):
        for r in (Path(self.tmp.anchor), Path.home(), Path(os.environ["SystemRoot"]) / "System32"): self.assertTrue(rp.too_big(r), r)
        self.assertIsNone(rp.too_big(self.tmp)); self.assertIsNone(rp.too_big(Path.home() / "Desktop" / "Fotos"))
        self.assertEqual(rp.main([self.tmp.anchor, "--sin-abrir"]), 2)

    def test_burst_keeps_the_sharpest(self):
        F = [{"n": "a", "d": "x", "p": "a", "s": 900, "m": 1, "w": 10, "h": 10, "sharp": 5, "light": 120}, {"n": "b", "d": "x", "p": "b", "s": 500, "m": 2, "w": 10, "h": 10, "sharp": 9, "light": 120},
             {"n": "c", "d": "x", "p": "c", "s": 500, "m": 2, "w": 10, "h": 10, "sharp": 30, "light": 252}]
        self.assertEqual(an.best([0, 1, 2], F, True), (1, "es la más nítida")); self.assertEqual(an.best([0, 1], F)[0], 0)          # c is burnt; outside bursts, as before

    def test_folders_and_oddities(self):
        d = self.d; name = lambda i: d["f"][i][1]
        self.assertEqual([name(i) for i, _ in d["rotas"]], ["rota.jpg"])
        self.assertEqual([(name(i), e) for i, e in d["extension"]], [("factura.pdf", ".exe")])                         # a program called .pdf
        self.assertEqual([os.path.basename(d["carpetas"][n]) for n in d["vacias"]], ["sin-nada"])
        self.assertEqual([name(i) for i in d["temporales"]], ["peli.crdownload"])
        x = next(x for x in d["iguales"] if {os.path.basename(x["a"]), os.path.basename(x["b"])} == {"dentro", "Images"}); self.assertGreaterEqual(x["n"], 1)
        self.assertEqual(d["padre"][d["carpetas"].index(str(self.tmp / "Download"))], d["carpetas"].index(str(self.tmp)))

    def test_same_video_other_file(self):
        self.assertEqual(self.groups("videos"), [["VID_1.mp4", "VID_reenviado.mp4"]])                                  # same length AND still; not the 12 s one, nor another 9.5 s one

    def test_nothing_changed_and_second_run_uses_index(self):
        from unittest import mock
        with mock.patch.object(an, "features", side_effect=ValueError("no debería mirarla otra vez")):
            again = rp.analyse([self.tmp])
        self.assertEqual(len(again["grupos"]), len(self.d["grupos"])); self.assertEqual(self.photo_of_disk(), self.before)

    def test_summary_in_words(self):
        t = co.summary(self.d, 2); self.assertIn(f"{len(self.d['f'])} ficheros en", t); self.assertIn("LO REPETIDO QUE MÁS OCUPA", t)
        n = sum(g["c"] == "identicas" for g in self.d["grupos"]); self.assertRegex(t, rf"Ficheros idénticos +{n} ")
        d = self.tmp.parent / (self.tmp.name + " con espacios"); d.mkdir(); self.addCleanup(d.rmdir)
        self.assertEqual(co.tidy([*str(d).split(" "), "--lista", "3", "--solo-texto"]), ([str(d), "--solo-texto"], 3))
        self.assertEqual(co.tidy([str(d), str(self.tmp)]), ([str(d), str(self.tmp)], 15))

    def test_server_is_private(self):
        s, url = rp.serve(self.d); threading.Thread(target=s.serve_forever, daemon=True).start()
        root = url.split("/", 3)[0] + "//" + url.split("/", 3)[2] + "/"
        get = lambda u, **k: urllib.request.urlopen(urllib.request.Request(u, **k)).status
        pic = next(i for i, f in enumerate(self.d["f"]) if f[9] & 1)
        self.assertEqual([get(url + x) for x in ("", "visor.js", "visor.css", "datos.json", f"mini/{pic}", "salud", "informe")], [200] * 7)
        for bad in ((root,), (root + "datos.json",), (url + "mini/99999",), (url + "mini/..%2f",)):
            with self.assertRaises(urllib.error.HTTPError): get(*bad)
        with self.assertRaises(urllib.error.HTTPError): get(url, headers={"Host": "malo.example"})
        with self.assertRaises(urllib.error.HTTPError): get(url + "abrir/0", data=b"", method="POST")              # without our header
        post = lambda w, b, **h: get(url + w, data=b, method="POST", headers=h)
        self.assertEqual([post(w, b, **{"X-Fotos": "1"}) for w, b in (("guardar", b'{"marcas":["x"]}'), ("buscar", b'{"q":"hola"}'), ("salud", b'{"orden":"nada"}'), ("faltan", b'{"i":[0,1,"x",999999]}'))], [200] * 4)
        for w, b, h in (("guardar", b"{}", {}), ("guardar", b"[1]", {"X-Fotos": "1"}), ("borrar", b"{}", {"X-Fotos": "1"}), ("olvidar-disco", b'{"nombre":"../x"}', {"X-Fotos": "1"})):
            with self.assertRaises(urllib.error.HTTPError): post(w, b, **h)
        src = (Path(rp.__file__).parent / "repetidas.py").read_text(encoding="utf-8") + "".join((Path(rp.__file__).parent / n).read_text(encoding="utf-8") for n in ("analisis.py", "ventana.py", "pelicula.py", "documentos.py", "memoria.py", "texto.py", "extras.py", "sonido.py", "discos.py", "informe.py", "indice.py", "modulos.py", "arbol.py", "repos.py", "comprobar.py"))
        for word in ("os.remove", "unlink", "rmtree", "rmdir", "send2trash", "shutil"): self.assertNotIn(word, src)     # the program cannot delete
        s.shutdown()


def measure(folder):
    import io
    ps = [f for f in an.walk([Path(folder)], set(), [])[0] if f["x"] in (".jpg", ".jpeg")]; random.Random(7).shuffle(ps)
    out = {}
    for f in ps[:int(sys.argv[-1]) if sys.argv[-1].isdigit() else 150]:
        try: im = Image.open(f["p"]); im.load(); im = im.convert("RGB")
        except OSError: continue
        base = None; cap = bool(an.CAPTURE.search(f["p"])); orig = tempfile.gettempdir() + f"/medir-{os.getpid()}-a.jpg"; im.save(orig, "JPEG", quality=95)
        for name, scale, q in (("original", 1, 95), ("calidad 60", 1, 60), ("mitad", .5, 80), ("WhatsApp 1600", 1600 / max(im.size), 70), ("pequeña 640", 640 / max(im.size), 60)):
            b = io.BytesIO(); (im if scale >= 1 else im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.Resampling.LANCZOS)).save(b, "JPEG", quality=q); b.seek(0)
            r = an.features(b)
            if base is None: base = r; continue
            d = np.abs(r["gray"].astype(int) - base["gray"].astype(int)).ravel()
            other = tempfile.gettempdir() + f"/medir-{os.getpid()}-b.jpg"; Path(other).write_bytes(b.getvalue())
            out.setdefault(("captura " if cap else "foto ") + name, []).append((an.detail(orig, other), np.partition(d, int(4096 * .99))[int(4096 * .99)], d.mean(), np.abs(r["rgb"].astype(int) - base["rgb"].astype(int)).max(), np.bitwise_count(r["bits"] ^ base["bits"]).sum()))
    for n in "ab": Path(tempfile.gettempdir(), f"medir-{os.getpid()}-{n}.jpg").unlink(missing_ok=True)
    for k, v in out.items(): a = np.array(v); print(f"{k:24} n={len(a)}  detalle max={a[:,0].max():.0f}  p99 max={a[:,1].max():.0f}  media max={a[:,2].max():.1f}  color max={a[:,3].max():.0f}  bits max={a[:,4].max():.0f}   (99 %: {np.percentile(a,99,axis=0).round(1)})")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--medir" in sys.argv: measure(sys.argv[sys.argv.index("--medir") + 1])
    else: unittest.main(warnings="ignore")
