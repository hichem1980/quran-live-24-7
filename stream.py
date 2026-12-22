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

RTMP_URL = "rtmp://a.rtmp.youtube.com/live2/" + STREAM_KEY
API_HOST = "api.alquran.cloud"
API_BASE = "https://" + API_HOST + "/v1/surah"
FONT_PATH = os.environ.get("FONT_PATH", "/usr/share/fonts/truetype/amiri/Amiri-Regular.ttf")
FPS = 25

HAS_RAQM = features.check("raqm")
print(f"RAQM enabled: {HAS_RAQM}", flush=True)

GOLD_TEXT = (241, 205, 129)
GOLD_SOFT = (205, 169, 96)
GOLD_BRIGHT = (238, 198, 104)
SHADOW_COLOR = (2, 8, 7)
BG_COLOR = (7, 20, 17)

ROTATION = [
    {"audio_edition": "ar.husary", "text_edition": "quran-uthmani", "label": "محمود خليل الحصري - حفص عن عاصم"},
    {"audio_edition": "ar.minshawi", "text_edition": "quran-uthmani", "label": "محمد صديق المنشاوي - حفص عن عاصم"},
    {"audio_edition": "ar.abdulbasitmurattal", "text_edition": "quran-uthmani", "label": "عبد الباسط عبد الصمد - حفص عن عاصم"},
    {"audio_edition": "ar.hudhaify", "text_edition": "quran-uthmani", "label": "علي الحذيفي - حفص عن عاصم"},
    {"audio_edition": "ar.saoodshuraym", "text_edition": "quran-uthmani", "label": "سعود الشريم - حفص عن عاصم"},
    {"audio_edition": "ar.muhammadayyoub", "text_edition": "quran-uthmani", "label": "محمد أيوب - حفص عن عاصم"},
    {"audio_edition": "ar.shaatree", "text_edition": "quran-uthmani", "label": "أبو بكر الشاطري - حفص عن عاصم"},
]

# keep harakat: the library deletes them by default
RESHAPER = arabic_reshaper.ArabicReshaper(configuration={"delete_harakat": False})

def shape(txt):
    return get_display(RESHAPER.reshape(txt), base_dir="R")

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

def make_background():
    # deep blue-green radial glow with a faint eight-point star lattice
    glow = Image.radial_gradient("L").resize((1280, 720))
    base = Image.composite(Image.new("RGB", (1280, 720), (4, 10, 22)),
                           Image.new("RGB", (1280, 720), (14, 52, 58)), glow)
    draw = ImageDraw.Draw(base)
    line = (30, 66, 72)
    for cx in range(40, 1281, 100):
        for cy in range(60, 721, 100):
            r, d = 30, 42
            draw.polygon([(cx - r, cy - r), (cx + r, cy - r), (cx + r, cy + r), (cx - r, cy + r)], outline=line)
            draw.polygon([(cx, cy - d), (cx + d, cy), (cx, cy + d), (cx - d, cy)], outline=line)
    draw_gold_frame(draw)
    return base

BASE_BG = make_background()

def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))["data"]

def download_file(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp, open(dest, "wb") as f:
        f.write(resp.read())

def get_audio_duration(audio_path):
    try:
        out = subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=nw=1:nk=1", audio_path
        ], timeout=10).decode().strip()
        return max(1.0, float(out))
    except Exception:
        return 5.0

def text_width(draw, text, font):
    if HAS_RAQM:
        return draw.textlength(text, font=font, direction="rtl", language="ar")
    return draw.textlength(shape(text), font=font)

def fit_ayah(draw, text, max_width=600, max_height=520):
    for size in range(40, 13, -2):
        font = ImageFont.truetype(FONT_PATH, size)
        lines = []
        for word in text.split():
            trial = f"{lines[-1]} {word}" if lines else word
            if lines and text_width(draw, trial, font) <= max_width:
                lines[-1] = trial
            else:
                lines.append(word)
        step = int(size * 1.7)
        if len(lines) * step <= max_height:
            break
    return font, lines, step

def wrap_px(draw, text, font, max_width):
    lines = []
    for word in text.split():
        trial = f"{lines[-1]} {word}" if lines else word
        if lines and text_width(draw, trial, font) <= max_width:
            lines[-1] = trial
        else:
            lines.append(word)
    return lines

def tafsir_pages(draw, text, max_width=235, top=190, bottom=650):
    for size in range(22, 16, -1):
        font = ImageFont.truetype(FONT_PATH, size)
        lines = wrap_px(draw, text, font, max_width)
        step = int(size * 1.7)
        per_page = (bottom - top) // step
        if len(lines) <= per_page:
            break
    pages = [lines[i:i + per_page] for i in range(0, len(lines), per_page)]
    return font, step, pages or [[]]

def render_ayah(text, surah_name, ayah_num, label, tafsir_text, out_path):
    img = BASE_BG.copy()
    draw = ImageDraw.Draw(img)

    font_left = ImageFont.truetype(FONT_PATH, 20)
    font_right = ImageFont.truetype(FONT_PATH, 21)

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

    mid_x = 940
    font_ayah, ayah_lines, step = fit_ayah(draw, text)
    my = 360 - (len(ayah_lines) * step) // 2
    for line in ayah_lines:
        draw_rtl_at(draw, line, mid_x, my, font_ayah, GOLD_TEXT, shadow=True)
        my += step

    font_tafsir, step, pages = tafsir_pages(draw, tafsir_text or "")
    paths = []
    for n, page in enumerate(pages):
        frame = img.copy()
        page_draw = ImageDraw.Draw(frame)
        title = "التفسير الميسّر"
        if len(pages) > 1:
            title += f" ({n + 1}/{len(pages)})".translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
        draw_rtl_at(page_draw, title, 300, 150, font_left, GOLD_BRIGHT)
        ly = 190
        for tline in page:
            draw_rtl_at(page_draw, tline, 300, ly, font_tafsir, GOLD_SOFT)
            ly += step
        paths.append(f"{out_path}.{n}.png")
        frame.save(paths[-1])
    return paths

def download_first(urls, dest):
    for url in urls:
        try:
            download_file(url, dest)
            return True
        except Exception as e:
            print(f"Audio download failed: {e}", flush=True)
    return False

class Publisher:
    """One long-lived RTMP connection, fed with one MPEG-TS segment per ayah."""

    def __init__(self):
        self.proc = None
        self.restart()

    def restart(self):
        self.close()
        self.offset = 0.0
        self.proc = subprocess.Popen([
            "ffmpeg", "-hide_banner", "-loglevel", "error",
            "-re", "-f", "mpegts", "-i", "pipe:0",
            "-c", "copy", "-bsf:a", "aac_adtstoasc", "-f", "flv", RTMP_URL,
        ], stdin=subprocess.PIPE)

    def close(self):
        if self.proc:
            self.proc.kill()
            self.proc.wait()

    def send(self, img_files, audio_file):
        if self.proc.poll() is not None:
            raise RuntimeError("publisher stopped")
        # each tafsir page stays at least 10 s; silence pads short audio
        pages = len(img_files)
        duration = get_audio_duration(audio_file)
        if pages > 1:
            duration = max(duration, pages * 10.0)
        frames = int(duration * FPS / pages) + 1
        inputs, chains = [], []
        for n, img_file in enumerate(img_files):
            inputs += ["-i", img_file]
            # upscale before zoompan to avoid jitter
            chains.append(
                f"[{n}:v]scale=1920:1080,zoompan=z='1+0.025*on/{frames}':"
                "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                f"d={frames}:s=1280x720:fps={FPS},format=yuv420p,setsar=1[v{n}]")
        joined = "".join(f"[v{n}]" for n in range(pages))
        graph = ";".join(chains) + f";{joined}concat=n={pages}:v=1[v];[{pages}:a]apad[a]"
        subprocess.run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", *inputs, "-i", audio_file,
            "-filter_complex", graph, "-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-preset", "superfast", "-g", str(FPS * 2),
            "-b:v", "2500k", "-maxrate", "2500k", "-bufsize", "5000k",
            "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
            "-t", f"{duration:.3f}", "-output_ts_offset", f"{self.offset:.3f}",
            "-f", "mpegts", "pipe:1",
        ], stdout=self.proc.stdin, check=True)
        self.offset += duration

def main():
    run_num = int(os.environ.get("GITHUB_RUN_NUMBER", "1"))
    start_offset = ((run_num - 1) * 7) % 114
    surah_order = [((start_offset + i) % 114) + 1 for i in range(114)]
    turn = run_num - 1
    publisher = Publisher()

    print(f"Run #{run_num}: Starting from Surah #{surah_order[0]}", flush=True)

    while True:
        for surah in surah_order:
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
            print(f"Streaming surah {surah} ({item['audio_edition']}) | ayahs={len(audio_data.get('ayahs', []))}", flush=True)

            for idx, (a_ayah, t_ayah) in enumerate(zip(audio_data["ayahs"], text_data["ayahs"])):
                tafsir_text = tafsir_ayahs[idx].get("text", "") if idx < len(tafsir_ayahs) else ""

                with tempfile.TemporaryDirectory() as tmp:
                    img_file = os.path.join(tmp, "frame.png")
                    audio_file = os.path.join(tmp, "ayah.mp3")
                    frames = render_ayah(t_ayah["text"], surah_name, t_ayah["numberInSurah"], item["label"], tafsir_text, img_file)

                    audio_urls = [u for u in [a_ayah.get("audio")] + (a_ayah.get("audioSecondary") or []) if u]
                    if not download_first(audio_urls, audio_file):
                        print(f"No audio for {surah}:{t_ayah['numberInSurah']}, skipping", flush=True)
                        continue
                    try:
                        publisher.send(frames, audio_file)
                    except Exception as e:
                        print(f"Stream error: {e}; reconnecting", flush=True)
                        publisher.restart()
                        time.sleep(5)


if __name__ == "__main__":
    main()
