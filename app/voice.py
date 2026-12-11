"""Non-blocking voice alerts using the speech engines built into Windows.

No Python package is needed and the video loop never waits for the speech.

* English: the classic Windows speech engine (System.Speech), speaking directly.
* Other languages (Arabic): the modern Windows voices (Settings > Time & language > Speech >
  Add voices), which System.Speech cannot see. Each sentence is recorded ONCE into a WAV
  file (runs/voice_cache) and then played from the file. Speaking straight from the speech
  stream was slow to start and stuttered; a ready-made file plays at once and smoothly, even
  when the CPU is busy or throttled (Raspberry Pi simulation).

A PowerShell process receives sentences as base64 UTF-8 on its standard input, so Arabic
text survives the console code page. Without a suitable voice, alerts are only printed.
"""
import base64
import hashlib
import queue
import re
import subprocess
import sys
import threading
from pathlib import Path

CACHE = Path(__file__).resolve().parents[1] / "runs" / "voice_cache"

_CLASSIC = (
    "$ErrorActionPreference='Stop';"
    "Add-Type -AssemblyName System.Speech;"
    "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
    "$s.Rate=1;MUTE"
    "[Console]::Out.WriteLine('ready');"
    "while(($l=[Console]::In.ReadLine()) -ne $null)"
    "{$s.Speak([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($l)));"
    "[Console]::Out.WriteLine('ok')}"
)

# Reads "base64(path TAB text)" lines and writes each sentence to a WAV file.
_RECORDER = (
    "$ErrorActionPreference='Stop';"
    "Add-Type -AssemblyName System.Runtime.WindowsRuntime;"
    "$null=[Windows.Media.SpeechSynthesis.SpeechSynthesizer,Windows.Media.SpeechSynthesis,ContentType=WindowsRuntime];"
    "$v=[Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices|"
    "Where-Object{$_.Language -like 'LANG*'}|Select-Object -First 1;"
    "if(-not $v){[Console]::Out.WriteLine('novoice');exit};"
    "$s=New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer;$s.Voice=$v;"
    "try{$s.Options.SpeakingRate=RATE}catch{};"
    "$m=[System.WindowsRuntimeSystemExtensions].GetMethods()|Where-Object{$_.Name -eq 'AsTask' -and "
    "$_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'}|"
    "Select-Object -First 1;"
    "$m=$m.MakeGenericMethod([Windows.Media.SpeechSynthesis.SpeechSynthesisStream]);"
    "[Console]::Out.WriteLine('ready '+$v.DisplayName);"
    "while(($l=[Console]::In.ReadLine()) -ne $null){"
    "$p,$t=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($l)).Split([char]9,2);"
    "$task=$m.Invoke($null,@($s.SynthesizeTextToStreamAsync($t)));$null=$task.Wait(-1);"
    "$in=[System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($task.Result);"
    "$f=[IO.File]::Create($p+'.tmp');$in.CopyTo($f);$f.Close();$in.Close();"
    "Move-Item -Force -LiteralPath ($p+'.tmp') -Destination $p;"
    "[Console]::Out.WriteLine('ok')}"
)


def trim_silence(path, threshold=500, margin=0.08):
    """Cut the silence the voice adds before and after a sentence (about 0.7 s in all),
    so that alerts follow each other quickly. 16-bit mono WAV files only."""
    import array
    import wave
    with wave.open(str(path)) as w:
        params = w.getparams()
        if params.sampwidth != 2 or params.nchannels != 1:
            return
        samples = array.array("h", w.readframes(params.nframes))
    loud = [i for i, s in enumerate(samples) if abs(s) > threshold]
    if not loud:
        return
    pad = int(margin * params.framerate)
    kept = samples[max(0, loud[0] - pad): loud[-1] + pad]
    with wave.open(str(path), "wb") as w:
        w.setparams(params)
        w.writeframes(kept.tobytes())


class Voice:
    def __init__(self, enabled=True, mute=False, lang="en", rate=1.3, record=False):
        """record=True uses recorded files for English too (needed to build a sound track)."""
        self.available = False
        self.name = ""
        self.lang = lang
        self.mute = mute
        self._proc = None
        self._lock = threading.Lock()          # one request at a time to the PowerShell process
        # Small queue: a late alert is useless to a driver, so drop the excess.
        self._queue = queue.Queue(maxsize=3)
        if not enabled or sys.platform != "win32":
            return
        self.classic = lang == "en" and not record
        if self.classic:
            script = _CLASSIC.replace("MUTE", "$s.SetOutputToNull();" if mute else "")
        else:
            script = _RECORDER.replace("LANG", lang).replace("RATE", str(rate))
        try:
            self._proc = subprocess.Popen(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, text=True,
            )
            first = self._proc.stdout.readline().strip()
        except OSError:
            first = ""
        self.available = first.startswith("ready")
        if not self.available:
            if first == "novoice":
                print(f"No Windows voice for language '{lang}' is installed "
                      "(Settings > Time & language > Speech > Add voices): alerts will only be printed.")
            else:
                print("Voice engine not available: alerts will only be printed.")
            return
        self.name = first[6:]
        if not self.classic:
            tag = re.sub(r"\W+", "_", f"{lang}_{self.name}_{rate}")
            self._cache = CACHE / tag
            self._cache.mkdir(parents=True, exist_ok=True)
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    # ------------------------------------------------------------ recorded voices
    def _wav(self, text):
        return self._cache / (hashlib.sha1(text.encode("utf-8")).hexdigest()[:16] + ".wav")

    def _send(self, line):
        with self._lock:
            self._proc.stdin.write(base64.b64encode(line.encode("utf-8")).decode("ascii") + "\n")
            self._proc.stdin.flush()
            if self._proc.stdout.readline().strip() != "ok":
                raise OSError("speech process stopped")

    def _record(self, text):
        path = self._wav(text)
        if not path.exists():
            self._send(f"{path}\t{text}")
            trim_silence(path)
        return path

    def prepare(self, texts):
        """Record every sentence that may be spoken, so that alerts play without delay.
        Only missing files are recorded: the first run takes a few seconds, later runs none."""
        if not self.available or self.classic:
            return
        missing = [t for t in dict.fromkeys(texts) if not self._wav(t).exists()]
        if missing:
            print(f"Recording {len(missing)} voice alerts (first time only)...")
            for text in missing:
                self._record(text)

    # ------------------------------------------------------------ speaking
    def say(self, text):
        if self.available:
            try:
                self._queue.put_nowait(text)
            except queue.Full:
                pass

    def _run(self):
        import winsound
        while True:
            text = self._queue.get()
            if text is None:
                return
            try:
                if self.classic:
                    self._send(text)
                else:
                    path = self._record(text)
                    if not self.mute:
                        winsound.PlaySound(str(path), winsound.SND_FILENAME)
            except (OSError, RuntimeError):
                self.available = False
                return

    def close(self):
        if self.available:
            self._queue.put(None)
            self._thread.join(timeout=15)
        if self._proc:
            try:
                self._proc.stdin.close()
                self._proc.wait(timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                self._proc.kill()
