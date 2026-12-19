"""The text in a picture, read by the OCR that Windows 10 and 11 already carry (Windows.Media.Ocr). Nothing to install, nothing leaves
the PC: several quiet PowerShell processes get paths and give back one line of text each."""
from __future__ import annotations

import base64
import json
import os
import subprocess
from queue import Empty, Queue
from threading import Thread

SCRIPT = r"""
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=New-Object Text.UTF8Encoding $false
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null=[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]
$null=[Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics,ContentType=WindowsRuntime]
$wait=([WindowsRuntimeSystemExtensions].GetMethods()|Where-Object{$_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'})[0]
function Get-Done($op,$type){$t=$wait.MakeGenericMethod($type).Invoke($null,@($op));$null=$t.Wait(30000);$t.Result}
$eng=[Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if($null -eq $eng){[Console]::Out.WriteLine('NO');exit}
[Console]::Out.WriteLine('SI '+$eng.RecognizerLanguage.LanguageTag);[Console]::Out.Flush()
while($null -ne ($l=[Console]::In.ReadLine())){
 $out='-'
 try{
  $p=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($l))
  $f=Get-Done ([Windows.Storage.StorageFile]::GetFileFromPathAsync($p)) ([Windows.Storage.StorageFile])
  $s=Get-Done ($f.OpenReadAsync()) ([Windows.Storage.Streams.IRandomAccessStreamWithContentType])
  try{
   $d=Get-Done ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($s)) ([Windows.Graphics.Imaging.BitmapDecoder])
   $b=Get-Done ($d.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
   try{$r=Get-Done ($eng.RecognizeAsync($b)) ([Windows.Media.Ocr.OcrResult]);$out=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes((($r.Lines|ForEach-Object{$_.Text}) -join "`n")))}finally{$b.Dispose()}
  }finally{$s.Dispose()}
 }catch{$out='!'}
 [Console]::Out.WriteLine($out);[Console]::Out.Flush()
}
"""
QUIET = {"creationflags": 0x08000000 | 0x00004000} if os.name == "nt" else {}


class Reader:
    """One PowerShell that stays open: starting it takes a second, each picture about a tenth."""
    def __init__(self):
        self.p = subprocess.Popen(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", SCRIPT], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, **QUIET)
        self.lang = self.p.stdout.readline().decode("utf-8", "replace").strip()
        self.ok = self.lang.startswith("SI")

    def read(self, path: str) -> str | None:
        self.p.stdin.write(base64.b64encode(os.path.abspath(path).encode("utf-8")) + b"\n")
        self.p.stdin.flush()
        line = self.p.stdout.readline().strip()
        if not line:
            raise OSError("el lector se ha cerrado")
        return None if line == b"!" else "" if line == b"-" else base64.b64decode(line).decode("utf-8", "replace")

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(5)
        except (OSError, subprocess.TimeoutExpired):
            self.p.kill()
        self.p.stdout.close()


def read_all(paths: list[str], got, stop=lambda: False, workers: int | None = None) -> str:
    """Calls got(path, text or None) for every picture. Returns "" or why it could not be done."""
    if os.name != "nt":
        return "El lector de texto es el de Windows."
    q: Queue = Queue()
    for p in paths:
        q.put(p)
    bad: list[str] = []

    def work():
        try:
            r = Reader()
        except OSError as e:
            bad.append(str(e))
            return
        if not r.ok:
            bad.append("Windows no tiene instalado el lector de texto de tu idioma.")
            return r.close()
        try:
            while not stop():
                p = q.get_nowait()
                got(p, r.read(p))
        except Empty:
            pass
        except OSError as e:
            bad.append(str(e))
        finally:
            r.close()
    ts = [Thread(target=work, daemon=True) for _ in range(min(workers or max(1, min(4, (os.cpu_count() or 4) // 2)), max(1, len(paths))))]
    [t.start() for t in ts]
    [t.join() for t in ts]
    return bad[0] if bad and len(bad) == len(ts) else ""


if __name__ == "__main__":
    print(json.dumps(SCRIPT)[:60])
