import io
import json
import os
import subprocess
import tempfile
import textwrap
import time
import urllib.request
import arabic_reshaper
from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFont, features

STREAM_KEY = os.environ["YOUTUBE_STREAM_KEY"].strip()
if not STREAM_KEY:
    raise RuntimeError("YOUTUBE_STREAM_KEY is missing or empty")
RTMP_URL = f"rtmp://a.rtmp.youtube.com/live2/{STREAM_KEY}"
API_HOST = "api.alquran.cloud"
API_BASE = f"https://{API_HOST}/v1/surah"
FONT_PATH = "/usr/share/fonts/truetype/amiri/Amiri-Regular.ttf"

HAS_RAQM = features.check("raqm")
print(f"RAQM enabled: {HAS_RAQM}", flush=True)

GOLD_TEXT = (241, 205, 129)
GOLD_SOFT = (205, 169, 96)
GOLD_BRIGHT = (238, 198, 104)
SHADOW_COLOR = (2, 8, 7)
BG_COLOR = (7, 20, 17)

FALLBACK_ROTATION = [
    {"audio_edition": "ar.alafasy", "text_edition": "quran-uthmani", "label": "مشاري العفاسي - حفص عن عاصم"},
    {"audio_edition": "ar.husary", "text_edition": "quran-uthmani", "label": "محمود خليل الحصري - حفص عن عاصم"},
    {"audio_edition": "ar.minshawi", "text_edition": "quran-uthmani", "label": "محمد صديق المنشاوي - حفص عن عاصم"},
    {"audio_edition": "ar.abdulbasitmurattal", "text_edition": "quran-uthmani", "label": "عبد الباسط عبد الصمد - حفص عن عاصم"},
]

def load_rotations():
    try:
        req = urllib.request.Request("https://api.alquran.cloud/v1/edition/format/audio", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            res = json.loads(resp.read().decode("utf-8"))
            editions = res.get("data", [])
            rot = []
            for ed in editions:
                if ed.get("language") == "ar" and ed.get("format") == "audio":
                    identifier = ed.get("identifier")
                    name = ed.get("name") or ed.get("englishName") or identifier
                    rot.append({
                        "audio_edition": identifier,
                        "text_edition": "quran-uthmani",
                        "label": f"{name} - حفص عن عاصم"
                    })
            if rot:
                return rot
    except Exception as e:
        print(f"Failed to load dynamic rotations: {e}, using fallback.", flush=True)
    return FALLBACK_ROTATION

ROTATION = load_rotations()

def shape(txt):
    return get_display(arabic_reshaper.reshape(txt), base_dir="R")

def draw_rtl_at(draw, text, x_right, y, font, fill, shadow=False):
    if shadow:
        if HAS_RAQM:
            draw.text((x_right, y + 2), text, font=font, fill=SHADOW_COLOR,
                      anchor="rt", direction="rtl", language="ar")
        else:
            visual = shape(text)
            bbox = draw.textbbox((0, 0), visual, font=font)
            draw.text((x_right - (bbox[2] - bbox[0]), y + 2), visual,
                      font=font, fill=SHADOW_COLOR)

    if HAS_RAQM:
        draw.text((x_right, y), text, font=font, fill=fill,
                  anchor="rt", direction="rtl", language="ar")
    else:
        visual = shape(text)
        bbox = draw.textbbox((0, 0), visual, font=font)
        draw.text((x_right - (bbox[2] - bbox[0]), y), visual,
                  font=font, fill=fill)

def draw_diamond(draw, cx, cy, size, color, width=2):
    points = [(cx, cy - size), (cx + size, cy), (cx, cy + size), (cx - size, cy)]
    draw.polygon(points, outline=color)
    inner = size // 2
    draw.polygon([(cx, cy - inner), (cx + inner, cy), (cx, cy + inner), (cx - inner, cy)],
                 outline=color)

def draw_gold_frame(draw):
    draw.rectangle((18, 18, 1262, 702), outline=(92, 70, 32), width=2)
    draw.rectangle((28, 28, 1252, 692), outline=GOLD_BRIGHT, width=4)
    draw.rectangle((38, 38, 1242, 682), outline=(137, 105, 50), width=2)

    draw.line((28, 72, 28, 648), fill=GOLD_BRIGHT, width=3)
    draw.line((1252, 72, 1252, 648), fill=GOLD_BRIGHT, width=3)
    draw.line((72, 28, 560, 28), fill=GOLD_BRIGHT, width=3)
    draw.line((720, 28, 1208, 28), fill=GOLD_BRIGHT, width=3)
    draw.line((72, 692, 560, 692), fill=GOLD_BRIGHT, width=3)
    draw.line((720, 692, 1208, 692), fill=GOLD_BRIGHT, width=3)

    for cx, cy in [(28, 28), (1252, 28), (28, 692), (1252, 692)]:
        draw_diamond(draw, cx, cy, 15, GOLD_BRIGHT, width=2)
        draw.line((cx - 14, cy, cx + 14, cy), fill=GOLD_SOFT, width=2)
        draw.line((cx, cy - 14, cx, cy + 14), fill=GOLD_SOFT, width=2)

    for cx in range(95, 1185, 90):
        draw_diamond(draw, cx, 28, 7, GOLD_SOFT, width=1)
        draw_diamond(draw, cx, 692, 7, GOLD_SOFT, width=1)
    for cy in range(100, 620, 80):
        draw_diamond(draw, 28, cy, 7, GOLD_SOFT, width=1)
        draw_diamond(draw, 1252, cy, 7, GOLD_SOFT, width=1)

    draw_diamond(draw, 640, 28, 19, GOLD_BRIGHT, width=3)
    draw_diamond(draw, 640, 692, 19, GOLD_BRIGHT, width=3)
    draw_diamond(draw, 28, 360, 19, GOLD_BRIGHT, width=3)
    draw_diamond(draw, 1252, 360, 19, GOLD_BRIGHT, width=3)

def draw_background(draw):
    for y in range(720):
        shade = y / 719
        color = (7 + int(3 * shade), 20 + int(8 * shade), 17 + int(5 * shade))
        draw.line((0, y, 1279, y), fill=color)

    pattern_color = (24, 44, 36)
    for cx in range(80, 1280, 145):
        for cy in range(80, 720, 145):
            draw_diamond(draw, cx, cy, 25, pattern_color, width=1)

    draw_gold_frame(draw)

FRAME_URL = "https://d26e3f10zvrezp.cloudfront.net/Gallery/5c0545b8-e510-4788-84c1-61ec7d430743-576x1024.webp"

try:
    req = urllib.request.Request(FRAME_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        img_data = resp.read()
    frame_img = Image.open(io.BytesIO(img_data)).convert("RGB").resize((1280, 720))
    pixels = frame_img.load()
    for x in range(frame_img.width):
        for y in range(frame_img.height):
            r, g, b = pixels[x, y]
            if r > 225 and g > 225 and b > 225:
                pixels[x, y] = BG_COLOR
    BASE_BG = frame_img
except Exception as e:
    print(f"Failed to load frame: {e}, falling back to draw_background.", flush=True)
    BASE_BG = Image.new("RGB", (1280, 720), color=BG_COLOR)
    _base_draw = ImageDraw.Draw(BASE_BG)
    draw_background(_base_draw)

def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))["data"]

def download_file(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp, open(dest, "wb") as f:
        f.write(resp.read())

def render_ayah(text, surah_name, ayah_num, label, tafsir_text, out_path):
    img = BASE_BG.copy()
    draw = ImageDraw.Draw(img)

    font_ayah = ImageFont.truetype(FONT_PATH, 40)
    font_left = ImageFont.truetype(FONT_PATH, 20)
    font_right = ImageFont.truetype(FONT_PATH, 21)

    # Right panel: x from 980 to 1165 (right edge = 1165), font 21px
    right_x = 1165
    draw_rtl_at(draw, "القرآن الكريم", right_x, 150, font_right, GOLD_SOFT, shadow=True)
    draw_rtl_at(draw, surah_name, right_x, 220, font_right, GOLD_BRIGHT, shadow=True)
    arabic_number = str(ayah_num).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
    draw_rtl_at(draw, f"الآية {arabic_number}", right_x, 260, font_right, GOLD_TEXT, shadow=True)

    reciter_lines = textwrap.wrap(f"تلاوة {label}", width=16, break_long_words=False, break_on_hyphens=False)
    ry = 340
    for rline in reciter_lines[:5]:
        draw_rtl_at(draw, rline, right_x, ry, font_right, GOLD_SOFT, shadow=True)
        ry += 30

    # Middle panel: x from 330 to 950, font 40px
    mid_x = 940
    ayah_lines = textwrap.wrap(text, width=28, break_long_words=False, break_on_hyphens=False)
    my = 360 - (len(ayah_lines) * 32)
    for line in ayah_lines:
        draw_rtl_at(draw, line, mid_x, my, font_ayah, GOLD_TEXT, shadow=True)
        my += 64

    # Left panel: x from 115 to 300, font 20px, max 8 lines with "..."
    left_x = 300
    tafsir_lines = ["التفسير الميسّر"]
    if tafsir_text:
        wrapped_tafsir = textwrap.wrap(tafsir_text, width=16, break_long_words=False, break_on_hyphens=False)
        tafsir_lines.extend(wrapped_tafsir)

    if len(tafsir_lines) > 8:
        tafsir_lines = tafsir_lines[:8]
        if not tafsir_lines[-1].endswith("..."):
            tafsir_lines[-1] = tafsir_lines[-1] + "..."

    ly = 150
    for tline in tafsir_lines:
        draw_rtl_at(draw, tline, left_x, ly, font_left, GOLD_SOFT, shadow=False)
        ly += 26

    img.save(out_path)

turn = 0
while True:
    for surah in range(1, 115):
        item = ROTATION[turn % len(ROTATION)]
        turn += 1
        try:
            audio_data = fetch_json(f"{API_BASE}/{surah}/{item['audio_edition']}")
            text_data = fetch_json(f"{API_BASE}/{surah}/{item['text_edition']}")
            try:
                tafsir_data = fetch_json(f"{API_BASE}/{surah}/ar.muyassar")
                tafsir_ayahs = tafsir_data.get("ayahs", [])
            except Exception:
                tafsir_ayahs = []
        except Exception as e:
            print(f"API error on surah {surah}: {e}", flush=True)
            time.sleep(5)
            continue

        surah_name = text_data["name"]
        print(f"Streaming surah {surah} ({item['audio_edition']})", flush=True)

        for idx, (a_ayah, t_ayah) in enumerate(zip(audio_data["ayahs"], text_data["ayahs"])):
            tafsir_text = ""
            if idx < len(tafsir_ayahs):
                tafsir_text = tafsir_ayahs[idx].get("text", "")

            with tempfile.TemporaryDirectory() as tmp:
                img_file = os.path.join(tmp, "frame.png")
                audio_file = os.path.join(tmp, "ayah.mp3")
                render_ayah(t_ayah["text"], surah_name, t_ayah["numberInSurah"], item["label"], tafsir_text, img_file)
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
