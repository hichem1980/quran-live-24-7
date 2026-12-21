import json
import os
import subprocess
import tempfile
import textwrap
import time
import urllib.request
import arabic_reshaper
from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFont

STREAM_KEY = os.environ["YOUTUBE_STREAM_KEY"].strip()
if not STREAM_KEY:
    raise RuntimeError("YOUTUBE_STREAM_KEY is missing or empty")
RTMP_URL = f"rtmp://a.rtmp.youtube.com/live2/{STREAM_KEY}"
API_HOST = "api.alquran.cloud"
API_BASE = f"https://{API_HOST}/v1/surah"
FONT_PATH = "/usr/share/fonts/truetype/amiri/Amiri-Regular.ttf"

GOLD_TEXT = (218, 178, 86)
GOLD_SOFT = (182, 148, 78)
SHADOW_COLOR = (4, 8, 7)
BG_COLOR = (10, 18, 16)

ROTATION = [
    {"audio_edition": "ar.alafasy", "text_edition": "quran-uthmani", "label": "مشاري العفاسي - حفص عن عاصم"},
    {"audio_edition": "ar.husary", "text_edition": "quran-uthmani", "label": "محمود خليل الحصري - حفص عن عاصم"},
    {"audio_edition": "ar.minshawi", "text_edition": "quran-uthmani", "label": "محمد صديق المنشاوي - حفص عن عاصم"},
    {"audio_edition": "ar.abdulbasitmurattal", "text_edition": "quran-uthmani", "label": "عبد الباسط عبد الصمد - حفص عن عاصم"},
]

def shape(txt):
    return get_display(arabic_reshaper.reshape(txt))

def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))["data"]

def download_file(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp, open(dest, "wb") as f:
        f.write(resp.read())

def render_ayah(text, surah_name, ayah_num, label, out_path):
    img = Image.new("RGB", (1280, 720), color=BG_COLOR)
    draw = ImageDraw.Draw(img)
    font_main = ImageFont.truetype(FONT_PATH, 46)
    font_meta = ImageFont.truetype(FONT_PATH, 26)

    lines = textwrap.wrap(text, width=40)
    y = 335 - (len(lines) * 34)
    for line in lines:
        shaped = shape(line)
        bbox = draw.textbbox((0, 0), shaped, font=font_main)
        x = (1280 - (bbox[2] - bbox[0])) // 2
        draw.text((x + 2, y + 2), shaped, font=font_main, fill=SHADOW_COLOR)
        draw.text((x, y), shaped, font=font_main, fill=GOLD_TEXT)
        y += 70

    footer = shape(f"{surah_name} - آية {ayah_num} | {label}")
    fb = draw.textbbox((0, 0), footer, font=font_meta)
    draw.text(((1280 - (fb[2] - fb[0])) // 2, 625), footer, font=font_meta, fill=GOLD_SOFT)
    img.save(out_path)

turn = 0
while True:
    for surah in range(1, 115):
        item = ROTATION[turn % len(ROTATION)]
        turn += 1
        try:
            audio_data = fetch_json(f"{API_BASE}/{surah}/{item['audio_edition']}")
            text_data = fetch_json(f"{API_BASE}/{surah}/{item['text_edition']}")
        except Exception as e:
            print(f"API error on surah {surah}: {e}", flush=True)
            time.sleep(5)
            continue

        surah_name = text_data["name"]
        print(f"Streaming surah {surah} ({item['audio_edition']})", flush=True)

        for a_ayah, t_ayah in zip(audio_data["ayahs"], text_data["ayahs"]):
            with tempfile.TemporaryDirectory() as tmp:
                img_file = os.path.join(tmp, "frame.png")
                audio_file = os.path.join(tmp, "ayah.mp3")
                render_ayah(t_ayah["text"], surah_name, t_ayah["numberInSurah"], item["label"], img_file)
                try:
                    download_file(a_ayah["audio"], audio_file)
                except Exception as e:
                    print(f"Audio download error: {e}", flush=True)
                    continue

                res = subprocess.run([
                    "ffmpeg", "-loglevel", "error",
                    "-re", "-loop", "1", "-framerate", "2", "-i", img_file,
                    "-i", audio_file,
                    "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                    "-b:v", "1200k", "-maxrate", "1200k", "-bufsize", "2400k",
                    "-r", "30", "-g", "60",
                    "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
                    "-shortest", "-f", "flv", RTMP_URL
                ], check=False)
                if res.returncode != 0:
                    print(f"ffmpeg exited with code {res.returncode}", flush=True)
                    time.sleep(3)
