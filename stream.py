import json
import math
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

GOLD_TEXT = (228, 198, 126)
GOLD_SOFT = (180, 151, 91)
SHADOW_COLOR = (4, 8, 7)
BG_COLOR = (7, 20, 17)

ROTATION = [
    {"audio_edition": "ar.alafasy", "text_edition": "quran-uthmani", "label": "مشاري العفاسي - حفص عن عاصم"},
    {"audio_edition": "ar.husary", "text_edition": "quran-uthmani", "label": "محمود خليل الحصري - حفص عن عاصم"},
    {"audio_edition": "ar.minshawi", "text_edition": "quran-uthmani", "label": "محمد صديق المنشاوي - حفص عن عاصم"},
    {"audio_edition": "ar.abdulbasitmurattal", "text_edition": "quran-uthmani", "label": "عبد الباسط عبد الصمد - حفص عن عاصم"},
]

def shape(txt):
    return get_display(arabic_reshaper.reshape(txt), base_dir="R")

def draw_star(draw, cx, cy, outer_radius, inner_radius, color):
    points = []
    for i in range(16):
        angle = -math.pi / 2 + i * math.pi / 8
        radius = outer_radius if i % 2 == 0 else inner_radius
        points.append((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
    draw.polygon(points, outline=color)
    draw.ellipse((cx - 2, cy - 2, cx + 2, cy + 2), fill=color)

def draw_centered(draw, text, y, font, fill, shadow=False):
    visual_text = shape(text)
    bbox = draw.textbbox((0, 0), visual_text, font=font)
    x = (1280 - (bbox[2] - bbox[0])) // 2 - bbox[0]
    if shadow:
        draw.text((x + 2, y + 2), visual_text, font=font, fill=SHADOW_COLOR)
    draw.text((x, y), visual_text, font=font, fill=fill)

def draw_background(img, draw):
    for y in range(720):
        shade = y / 719
        color = (7 + int(3 * shade), 20 + int(8 * shade), 17 + int(5 * shade))
        draw.line((0, y, 1279, y), fill=color)

    pattern_color = (25, 45, 37)
    for cx in range(24, 1280, 128):
        for cy in range(24, 720, 128):
            draw_star(draw, cx, cy, 18, 8, pattern_color)
            draw.polygon(
                [(cx, cy - 35), (cx + 35, cy), (cx, cy + 35), (cx - 35, cy)],
                outline=(19, 37, 31),
            )

    outer_arch = [
        (96, 650), (96, 335), (145, 260), (270, 183), (425, 123),
        (640, 72), (855, 123), (1010, 183), (1135, 260), (1184, 335), (1184, 650),
    ]
    inner_arch = [
        (125, 622), (125, 342), (170, 278), (288, 208), (438, 151),
        (640, 106), (842, 151), (992, 208), (1110, 278), (1155, 342), (1155, 622),
    ]
    draw.polygon(outer_arch, fill=(11, 31, 25), outline=(119, 96, 55), width=3)
    draw.polygon(inner_arch, fill=(12, 34, 27), outline=(67, 83, 58), width=2)
    draw.line((155, 594, 155, 350), fill=(53, 70, 50), width=2)
    draw.line((1125, 594, 1125, 350), fill=(53, 70, 50), width=2)
    draw_star(draw, 168, 460, 16, 7, (117, 96, 58))
    draw_star(draw, 1112, 460, 16, 7, (117, 96, 58))
    draw.line((440, 184, 840, 184), fill=(83, 76, 48), width=2)
    draw_star(draw, 640, 184, 10, 4, (160, 130, 76))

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
    draw_background(img, draw)
    font_main = ImageFont.truetype(FONT_PATH, 46)
    font_meta = ImageFont.truetype(FONT_PATH, 26)
    font_title = ImageFont.truetype(FONT_PATH, 30)

    draw_centered(draw, "القرآن الكريم", 126, font_title, GOLD_SOFT)
    lines = textwrap.wrap(text, width=42)
    y = 348 - (len(lines) * 35)
    for line in lines:
        draw_centered(draw, line, y, font_main, GOLD_TEXT, shadow=True)
        y += 70

    arabic_number = str(ayah_num).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
    draw_centered(draw, f"سورة {surah_name}  |  الآية {arabic_number}", 548, font_meta, GOLD_TEXT)
    draw_centered(draw, f"تلاوة {label}", 587, font_meta, GOLD_SOFT)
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
