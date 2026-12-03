#!/usr/bin/env python3
"""catalog.json'dan özgün klip setini üretir: clips/<ID>.mp4 + clips/<ID>.txt

Gereksinimler (yalnızca klipleri yeniden üretmek için; uygulamayı çalıştırmak için GEREKMEZ):
  - Windows + Türkçe konuşma sesi (tools/tts_tr.ps1)
  - ffmpeg (PATH üzerinde), Pillow

    python tools/make_clips.py            # tüm klipler
    python tools/make_clips.py RESET_HARD_01 LOOP_01
"""

import json
import math
import re
import struct
import subprocess
import sys
import tempfile
import textwrap
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
CLIPS = ROOT / "clips"
W, H, FPS = 854, 480, 12
FONTS = Path("C:/Windows/Fonts")

BG = (13, 17, 23)
PANEL = (22, 27, 34)
RED = (229, 57, 53)
GREEN = (63, 185, 80)
TEXT = (230, 237, 243)
MUTED = (139, 148, 158)
CATEGORY_COLORS = {
    "kurtarma": (56, 139, 253), "commit-duzeltme": (163, 113, 247),
    "paylasilan-gecmis": (219, 109, 40), "birlestirme": (210, 153, 34),
    "calisma-alani": (63, 185, 80), "guvenlik": (229, 57, 53), "depo": (121, 192, 255),
    "hata-ayiklama": (247, 120, 186), "netlestirme": (139, 148, 158), "fallback": (110, 118, 129),
    "loop": (229, 57, 53),
}


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


F_TITLE = font("segoeuib.ttf", 34)
F_BRAND = font("segoeuib.ttf", 20)
F_BADGE = font("seguisb.ttf", 16)
F_CODE = font("consola.ttf", 22)
F_SUB = font("segoeui.ttf", 21)
F_BIG = font("segoeuib.ttf", 46)


def tts(items: list[tuple[str, Path]]) -> None:
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump([{"text": t, "out": str(p)} for t, p in items], f, ensure_ascii=False)
        manifest = f.name
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                    str(ROOT / "tools" / "tts_tr.ps1"), "-Manifest", manifest], check=True)


def wav_seconds(path: Path) -> float:
    with wave.open(str(path)) as w:
        return w.getnframes() / w.getframerate()


def draw_header(d: ImageDraw.ImageDraw, category: str) -> None:
    d.rectangle([0, 0, W, 52], fill=PANEL)
    # kırmızı haç (nöbet logosu)
    d.rectangle([24, 14, 48, 38], fill=RED)
    d.rectangle([33, 18, 39, 34], fill=(255, 255, 255))
    d.rectangle([28, 23, 44, 29], fill=(255, 255, 255))
    d.text((60, 13), "REFLOG NÖBETÇİ", font=F_BRAND, fill=TEXT)
    color = CATEGORY_COLORS.get(category, MUTED)
    label = category.upper()
    tw = d.textlength(label, font=F_BADGE)
    d.rounded_rectangle([W - tw - 44, 13, W - 20, 39], radius=12, fill=color)
    d.text((W - tw - 32, 15), label, font=F_BADGE, fill=(255, 255, 255))


def sentence_timeline(transcript: str, duration: float) -> list[tuple[float, str]]:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", transcript) if s.strip()]
    total = sum(len(s) for s in sentences)
    t, out = 0.0, []
    for s in sentences:
        out.append((t, s))
        t += duration * len(s) / total
    return out


def render_content_clip(clip: dict, duration: float):
    """Kare üreticisi: başlık, daktilo efektli komut kutusu, altyazı, ilerleme çubuğu."""
    base = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(base)
    draw_header(d, clip["category"])
    title_lines = textwrap.wrap(clip["title"], 40)
    y = 78
    for line in title_lines[:2]:
        d.text((32, y), line, font=F_TITLE, fill=TEXT)
        y += 44
    box_top = y + 14
    cmd_lines = clip["command"].splitlines() or ["# Git kurtarma"]
    box_bottom = box_top + 26 + 30 * len(cmd_lines)
    d.rounded_rectangle([32, box_top, W - 32, box_bottom], radius=10, fill=PANEL, outline=(48, 54, 61))

    timeline = sentence_timeline(clip["transcript"], duration)
    full_cmd = "\n".join(cmd_lines)
    typing_s = min(2.5, duration * 0.3)
    frames = max(1, int(duration * FPS))
    for i in range(frames):
        t = i / FPS
        img = base.copy()
        dd = ImageDraw.Draw(img)
        shown = full_cmd[: int(len(full_cmd) * min(1.0, t / typing_s))]
        for j, line in enumerate(shown.split("\n")):
            color = MUTED if line.lstrip().startswith("#") else GREEN
            prefix = "" if line.lstrip().startswith("#") else "$ "
            dd.text((52, box_top + 13 + 30 * j), prefix + line, font=F_CODE, fill=color)
        if (i // 6) % 2 == 0:  # yanıp sönen imleç
            last = shown.split("\n")
            cx = 52 + dd.textlength(("$ " if not last[-1].lstrip().startswith("#") else "") + last[-1], font=F_CODE)
            cy = box_top + 13 + 30 * (len(last) - 1)
            dd.rectangle([cx + 2, cy + 3, cx + 13, cy + 24], fill=GREEN)

        current = [s for start, s in timeline if start <= t][-1]
        sub_lines = textwrap.wrap(current, 62)[:3]
        sy = H - 30 - 28 * len(sub_lines)
        dd.rectangle([0, sy - 12, W, H - 14], fill=(0, 0, 0))
        for k, line in enumerate(sub_lines):
            lw = dd.textlength(line, font=F_SUB)
            dd.text(((W - lw) / 2, sy + 28 * k), line, font=F_SUB, fill=TEXT)
        dd.rectangle([0, H - 6, int(W * t / duration), H], fill=CATEGORY_COLORS.get(clip["category"], RED))
        yield img.tobytes()


def ecg(x: float) -> float:
    """Tek kalp atışı dalga biçimi (0..1 periyot)."""
    p = x % 1.0
    if 0.40 < p < 0.44:
        return -0.25
    if 0.44 <= p < 0.48:
        return 1.0 - (p - 0.44) * 25
    if 0.48 <= p < 0.52:
        return -0.35 + (p - 0.48) * 8.75
    if 0.62 < p < 0.75:
        return 0.18 * math.sin((p - 0.62) / 0.13 * math.pi)
    return 0.0


def render_loop_clip(duration: float):
    """Bekleme döngüsü: kayan EKG çizgisi + 'nöbetçi hekim geliyor' + kayan reflog satırları."""
    reflog = [
        "a1b2c3d HEAD@{0}: reset: moving to HEAD~3",
        "9f8e7d6 HEAD@{1}: commit: login formu bitti",
        "5c4b3a2 HEAD@{2}: commit: testler yeşil",
        "e5d4c3b HEAD@{3}: checkout: moving from main to ozellik",
        "7a6b5c4 HEAD@{4}: commit: ilk sürüm",
    ]
    frames = int(duration * FPS)
    for i in range(frames):
        t = i / FPS
        img = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(img)
        draw_header(d, "loop")
        mid, amp = 210, 70
        pts = [(x, mid - amp * ecg((x / W) * 2.5 - t)) for x in range(0, W, 2)]
        d.line(pts, fill=GREEN, width=3)
        head_x = int((t * W / 2.5) % W)
        d.ellipse([head_x - 6, mid - 6 - amp * ecg(head_x / W * 2.5 - t),
                   head_x + 6, mid + 6 - amp * ecg(head_x / W * 2.5 - t)], fill=(255, 255, 255))
        dots = "." * (1 + int(t * 2) % 3)
        msg = "Nöbetçi hekim geliyor" + dots
        d.text((32, 300), msg, font=F_BIG, fill=RED if int(t * 2) % 2 == 0 else TEXT)
        offset = int(t * 0.8) % len(reflog)
        for k in range(3):
            line = reflog[(offset + k) % len(reflog)]
            d.text((32, 375 + 28 * k), "$ " + line, font=F_CODE, fill=MUTED)
        yield img.tobytes()


def make_beeps(path: Path, duration: float, bpm: int = 60) -> None:
    rate = 22050
    beat = 60 / bpm
    samples = []
    for n in range(int(duration * rate)):
        t = n / rate
        phase = (t % beat)
        v = 0.25 * math.sin(2 * math.pi * 880 * t) if phase < 0.09 else 0.0
        samples.append(int(v * 32767))
    with wave.open(str(path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(struct.pack(f"<{len(samples)}h", *samples))


def encode(frames, audio: Path, out: Path, duration: float, extra_audio: Path | None = None) -> None:
    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", str(audio)]
    if extra_audio:
        cmd += ["-i", str(extra_audio), "-filter_complex",
                "[1:a]adelay=600|600,apad[v];[2:a]volume=0.6[b];[v][b]amix=inputs=2:duration=longest[a]",
                "-map", "0:v", "-map", "[a]"]
    else:
        cmd += ["-filter_complex", "[1:a]adelay=400|400,apad[a]", "-map", "0:v", "-map", "[a]"]
    cmd += ["-t", f"{duration:.2f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "30",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "64k", "-ac", "1",
            "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for frame in frames:
        proc.stdin.write(frame)
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg başarısız: {out.name}")


def main() -> None:
    catalog = json.loads((ROOT / "catalog.json").read_text(encoding="utf-8"))
    wanted = set(sys.argv[1:])
    clips = [c for c in catalog["clips"] if not wanted or c["id"] in wanted]
    CLIPS.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        tts([(c["transcript"], tmp / f"{c['id']}.wav") for c in clips])
        for c in clips:
            wav = tmp / f"{c['id']}.wav"
            (CLIPS / f"{c['id']}.txt").write_text(c["transcript"] + "\n", encoding="utf-8")
            out = CLIPS / f"{c['id']}.mp4"
            if c["id"] == catalog["loop_clip"]:
                duration = round(wav_seconds(wav) + 2.4, 2)
                beeps = tmp / "beeps.wav"
                make_beeps(beeps, duration)
                encode(render_loop_clip(duration), wav, out, duration, extra_audio=beeps)
            else:
                duration = round(wav_seconds(wav) + 1.2, 2)
                encode(render_content_clip(c, duration), wav, out, duration)
            print(f"klip: {out.name} ({duration:.1f} sn, {out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
