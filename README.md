# BigBlueButton (BBB) Downloader (`bbb-dl`)

**Language / زبان:** [English](#english) | [فارسی](#persian)

---

<a id="english"></a>

## English

**BigBlueButton Downloader (`bbb-dl`)** downloads recorded BigBlueButton (BBB 2.x & 3.x) sessions and renders them into a standalone `.mp4` video (or `.mp3` audio).

### What Is Included in the Output Video
- Shared audio and webcam overlay (with automatic freeze/empty-webcam detection)
- Presented slides with:
  - Whiteboard annotations and professor's pen drawings — **supports both BBB 2.x (`shapes.svg`) and BBB 3.x (`tldraw.json`)**
  - Cursor movements (both legacy normalized and BBB 3.x `tldraw` coordinates)
  - Pan & zoom transitions (`panzooms.xml`)
- Screen sharing (`deskshare`) seamlessly merged with slides

### Supported BBB Versions

| Feature | BBB 2.x | BBB 3.x (`tldraw`) |
| --- | :---: | :---: |
| Slides & Screen Sharing | ✅ | ✅ |
| Audio & Webcam Overlay | ✅ | ✅ |
| Zoom & Pan (`panzooms.xml`) | ✅ | ✅ (auto-scaled) |
| Cursor Tracking (`cursor.xml`) | ✅ | ✅ (auto-scaled) |
| Whiteboard Annotations | ✅ (`shapes.svg`) | ✅ (`tldraw.json`) |

**Supported BBB 3.x `tldraw.json` shapes:** freehand pen drawings (`draw`, including single-point dots), highlighter (`highlight`), text (`text` / `richText`), sticky notes (`note`), geometric shapes (`rectangle`, `ellipse`, `diamond`, `triangle`), lines (`line`), and arrows (`arrow`), with per-slide isolation, opacity, rotation, and undo support.

---

### Requirements & Installation (by Operating System)

You need **Python >= 3.7**, **FFmpeg**, **Git** (optional), and **Playwright Chromium**.

#### 1. Install Prerequisites (Python & FFmpeg)

<details>
<summary><b>Linux (Ubuntu / Debian / Fedora / Arch)</b></summary>

- **Ubuntu / Debian:**
  ```bash
  sudo apt update
  sudo apt install -y python3 python3-pip python3-venv ffmpeg git fonts-vazirmatn fonts-noto-core
  ```
  *(Installing `fonts-vazirmatn` and `fonts-noto-core` ensures crisp Persian/Arabic text in `tldraw` annotations and the chat panel.)*
- **Fedora:**
  ```bash
  sudo dnf install -y python3 python3-pip ffmpeg git
  ```
- **Arch Linux:**
  ```bash
  sudo pacman -S --needed python python-pip ffmpeg git
  ```

</details>

<details>
<summary><b>Windows (10 / 11)</b></summary>

1. Install **Python >= 3.7** from [python.org](https://www.python.org/downloads/) — **make sure to check "Add Python to PATH"** during installation.
2. Install **FFmpeg**:
   - Using `winget` in PowerShell:
     ```powershell
     winget install Gyan.FFmpeg
     ```
   - Or download a build from [gyan.dev/ffmpeg/builds](https://www.gyan.dev/ffmpeg/builds/) and add its `bin` folder to your System `PATH` (or pass `--ffmpeg-location "C:\path\to\ffmpeg\bin"` when running `bbb-dl`).
3. Install **Git** (optional, to clone the repository) from [git-scm.com](https://git-scm.com/downloads).

</details>

<details>
<summary><b>macOS</b></summary>

Using [Homebrew](https://brew.sh/):
```bash
brew install python ffmpeg git
```

</details>

#### 2. Download & Install `bbb-dl`

Clone this repository (or download & extract the ZIP) and install it inside a virtual environment (recommended):

**Linux / macOS:**
```bash
git clone https://github.com/mahdi-shahini/bbb-dl
cd bbb-dl
python3 -m venv venv
source venv/bin/activate
pip install .
python -m playwright install chromium
```

> **Linux note:** If Chromium fails to launch due to missing system libraries, run:
> ```bash
> python -m playwright install-deps chromium
> ```

**Windows (PowerShell / CMD):**
```powershell
git clone https://github.com/mahdi-shahini/bbb-dl
cd bbb-dl
python -m venv venv
venv\Scripts\activate
pip install .
python -m playwright install chromium
```

Verify the installation:
```bash
bbb-dl --help
```

---

### Usage & Examples

Everything is controlled through **one main command (`bbb-dl`)** or **`bbb-dl-batch`** — just add the flags you need:

- **Download a single session (slides + professor's pen/notes + zoom + cursor + audio/webcam):**
  ```bash
  bbb-dl "https://your.bbb.org/playback/presentation/2.3/<meeting-id>"
  ```

- **Include the timed Class Chat & Polls/Quizzes side panel (`--chat-panel` / `-cp`):**
  ```bash
  bbb-dl --chat-panel "https://your.bbb.org/playback/presentation/2.3/<meeting-id>"
  ```

- **All-in-one example (chat panel + Jalali date + Windows AAC audio + low CPU + keep raw files):**
  ```bash
  bbb-dl --chat-panel --jalali --audiocodec aac -mpc 3 -kt -wd ./raw_files -od ./output "https://your.bbb.org/playback/presentation/2.3/<meeting-id>"
  ```

- **Custom font for the chat panel (`--chat-panel-font` or `--chat-panel-font-file`):**
  ```bash
  bbb-dl --chat-panel --chat-panel-font "Vazirmatn" "https://your.bbb.org/playback/presentation/2.3/<meeting-id>"
  # Or pass a .ttf/.otf/.woff2 file directly without installing:
  bbb-dl --chat-panel --chat-panel-font-file <PATH_TO_FONT.ttf> "https://your.bbb.org/playback/presentation/2.3/<meeting-id>"
  ```

- **Only download raw server files without rendering (`--backup`):**
  ```bash
  bbb-dl --backup -wd ./raw_files "https://your.bbb.org/playback/presentation/2.3/<meeting-id>"
  ```

- **Faster rendering** (skip red cursor dot `-sc`, limit parallel browsers `-mpc 3`):
  ```bash
  bbb-dl -sc -mpc 3 "https://your.bbb.org/playback/presentation/2.3/<meeting-id>"
  ```

- **Audio-only mode (`.mp3`):**
  ```bash
  bbb-dl --audio-only "https://your.bbb.org/playback/presentation/2.3/<meeting-id>"
  ```

- **Batch download multiple sessions from a text file in one command (`bbb-dl-batch`):**
  ```bash
  bbb-dl-batch links.txt --chat-panel --jalali --audiocodec aac -mpc 3 -kt -wd ./raw_files -od ./output
  ```
  Completed URLs are logged to `successful.txt` and failed URLs to `failed.txt` inside the output directory.

> **What you need to replace in the commands above:**
> - `https://your.bbb.org/playback/presentation/2.3/<meeting-id>` → Your actual BigBlueButton recording link (copy it from your browser address bar).
> - `./raw_files` and `./output` → Any folder paths where you want raw files and finished `.mp4` videos saved.
> - `links.txt` → Path to a plain text file containing your BBB links (one link per line).

---

### Fonts & Extra Tools (`tools/`)

- **Persian / Arabic & Custom Fonts:**
  - By default, the chat panel uses `"Vazirmatn", "Noto Sans Arabic", "Noto Naskh Arabic", "Shabnam", "Tahoma", "Segoe UI", "Geeza Pro", "DejaVu Sans", system-ui, sans-serif`.
  - On **Linux (Ubuntu / Debian)**, install `sudo apt install -y fonts-vazirmatn fonts-noto-core` (check installed Persian fonts with `fc-list :lang=fa family`). On **Windows / macOS**, built-in `Tahoma` / `Segoe UI` / `Geeza Pro` work automatically.
  - You can override the font directly on `bbb-dl` / `bbb-dl-batch` using `--chat-panel-font "<FONT_NAME>"` or `--chat-panel-font-file <PATH_TO_FONT.ttf>`.

- **Optional scripts in `tools/`:**
  1. `tools/add_chat_poll_panel.py` — Attach the chat & poll side panel offline to an *already-downloaded* `.mp4` (without re-running `bbb-dl`):
     ```bash
     python tools/add_chat_poll_panel.py <INPUT.mp4> <OUTPUT.mp4> --working-dir ./raw_files --url "<URL>"
     ```
  2. `tools/batch_downloader.py` — Optional wrapper for custom `--course` / `--instructor` filename prefixes, duplicate date numbering (`_2`, `_3`), and `--dry-run` previews:
     ```bash
     python tools/batch_downloader.py --links links.txt --working-dir ./raw_files --output-dir ./output --course "<COURSE_NAME>" --instructor "<INSTRUCTOR_NAME>" --jalali --aac --with-chat-panel
     ```

#### Temporary Files Location
- Default working directory:
  - **Linux / macOS:** `~/.local/share/bbb-dl/`
  - **Windows:** `%localappdata%\bbb-dl`
- Use `-wd / --working-dir` to set a custom folder.
- If you re-run with different rendering flags (e.g., changing `--skip-annotations`, `--skip-cursor`, or `--skip-zoom`) while keeping temp files (`-kt`), delete the `frames/` subfolder inside that session's working directory because existing PNG frames are not overwritten.
- If `ffmpeg` fails mid-way, remove any incomplete `.mp4` inside that session's temporary directory before retrying.

---

### All CLI Options

<details>
<summary><b>Click to view full <code>bbb-dl --help</code> options</b></summary>

```text
usage: bbb-dl [-h] [-ao] [-sw] [-swfd] [-sa] [-sc] [-sz] [-bk] [-kt] [-v]
              [--ffmpeg-location FFMPEG_LOCATION] [-scv] [-ais] [-uac]
              [-ftv FORCE_TLS_VERSION] [--version] [--encoder ENCODER]
              [--audiocodec AUDIOCODEC] [--preset PRESET] [--crf CRF]
              [-f FILENAME] [-od OUTPUT_DIR] [-wd WORKING_DIR]
              [-mpc MAX_PARALLEL_CHROMES] [-fw FORCE_WIDTH] [-fh FORCE_HEIGHT]
              URL

options:
  -h, --help            show this help message and exit
  -ao, --audio-only     Extract only the audio from the presentation, do not generate video.
  -sw, --skip-webcam    Skip adding the webcam video as an overlay to the final video.
  -swfd, --skip-webcam-freeze-detection
                        Skip detecting if the webcam video is completely empty.
  -sa, --skip-annotations
                        Skip capturing the annotations of the professor.
  -sc, --skip-cursor    Skip capturing the cursor of the professor.
  -sz, --skip-zoom      Skip zooming into the presentation (renders full slides).
  -bk, --backup         Download all content from the server and stop.
  -kt, --keep-tmp-files Keep temporary files after finish (reuses generated files on retry).
  -v, --verbose         Print verbose debug information.
  --ffmpeg-location FFMPEG_LOCATION
                        Directory containing ffmpeg/ffprobe if not in system PATH.
  -scv, --skip-cert-verify
                        Suppress HTTPS certificate validation.
  -ais, --allow-insecure-ssl
                        Allow connections to servers using older SSL versions.
  -uac, --use-all-ciphers
                        Allow connections to servers using insecure ciphers.
  -ftv FORCE_TLS_VERSION, --force-tls-version FORCE_TLS_VERSION
                        Force a specific TLS version (e.g., TLSv1_3).
  --version             Print program version and exit.
  --encoder ENCODER     FFmpeg video encoder (default: libx264).
  --audiocodec AUDIOCODEC
                        FFmpeg audio codec (default: copy).
  --preset PRESET       FFmpeg preset (default: fast).
  --crf CRF             FFmpeg CRF quality (default: 23; lower = higher quality/larger size).
  -f FILENAME, --filename FILENAME
                        Optional output filename.
  -od OUTPUT_DIR, --output-dir OUTPUT_DIR
                        Optional output directory for final video.
  -wd WORKING_DIR, --working-dir WORKING_DIR
                        Optional directory for temporary/raw files.
  -mpc MAX_PARALLEL_CHROMES, --max-parallel-chromes MAX_PARALLEL_CHROMES
                        Maximum parallel Chromium instances for frame capture (default: 10).
  -fw FORCE_WIDTH, --force-width FORCE_WIDTH
                        Force output width (e.g., 1280).
  -fh FORCE_HEIGHT, --force-height FORCE_HEIGHT
                        Force output height (e.g., 720).
  -cp, --chat-panel     Attach a timed side panel showing class chats and polls/quizzes to the final video.
  --chat-panel-lang {auto,fa,en}
                        Chat panel UI language/direction (default: auto).
  --chat-panel-width CHAT_PANEL_WIDTH
                        Width of the chat side panel in pixels (default: 340).
  --chat-panel-font CHAT_PANEL_FONT
                        Preferred system font family name for the chat panel (e.g., Vazirmatn).
  --chat-panel-font-file CHAT_PANEL_FONT_FILE
                        Path to a .ttf/.otf/.woff2 font file for the chat panel.
  --chat-panel-encoder {auto,vaapi,libx264}
                        Video encoder used when rendering the chat panel (default: auto).
  --jalali              Use Jalali (Shamsi) date in the output filename instead of Gregorian.
```

</details>

---

### Quality Tuning & Hardware Acceleration
- **Better quality:** try `--preset medium --crf 20` or force resolution with `--force-width 1920 --force-height 1080`.
- **Lower CPU / heat on laptops:** use `-mpc 3` or `-mpc 4` (fewer parallel Chromium instances).
- **Hardware encoders** (requires compatible GPU drivers and FFmpeg support):
  - **NVIDIA:** `--encoder h264_nvenc` or `--encoder hevc_nvenc`
  - **Intel Quick Sync:** `--encoder h264_qsv`
  - **AMD:** `--encoder h264_amf`

### Other Downloaders
- [bbb-video-download](https://github.com/tilmanmoser/bbb-video-download) (Node.js; compatible with `--backup` files) & [bbb-video-converter](https://github.com/cli-ish/bbb-video-converter) (Go)
- [bbb-download](https://github.com/fossasia/bbb-download) (downloads session assets for offline playback in `bbb-player`)

---

<a id="persian"></a>

## فارسی (Persian Guide)

**دانلودر بیگ‌بلوباتن (`bbb-dl`)** ابزاری برای دانلود جلسات ضبط‌شده BigBlueButton (نسخه‌های **2.x** و **3.x**) و تبدیل آن‌ها به فایل ویدئویی **MP4** (یا فایل صوتی **MP3**) است.

### امکانات و محتوای ویدئوی خروجی
- صدای کلاس و تصویر وب‌کم (با تشخیص خودکار وب‌کم خالی/ثابت)
- اسلایدهای ارائه‌شده همراه با:
  - **نوشته‌ها، خطوط و نوت‌های قلم استاد** — پشتیبانی کامل از **BBB 2.x (`shapes.svg`)** و **BBB 3.x (`tldraw.json`)**
  - حرکت نشانگر/اشاره‌گر استاد (نقطه قرمز) در هر دو نسخه
  - زوم و جابه‌جایی روی اسلایدها (`panzooms.xml`)
- اشتراک‌گذاری صفحه نمایش (`deskshare`) با ترکیب خودکار در زمان‌های صحیح بین اسلایدها
- دانلود دسته‌ای از روی فایل متنی لینک‌ها (`bbb-dl-batch`) و قابلیت ادامه کار بدون دانلود مجدد (`-kt`)

### سازگاری با نسخه‌های BigBlueButton

| قابلیت | BBB 2.x | BBB 3.x (`tldraw`) |
| --- | :---: | :---: |
| اسلایدها و اشتراک صفحه | ✅ | ✅ |
| صدا و وب‌کم | ✅ | ✅ |
| زوم و پن (`panzooms.xml`) | ✅ | ✅ (تنظیم مقیاس خودکار) |
| نشانگر ماوس (`cursor.xml`) | ✅ | ✅ (تنظیم مقیاس خودکار) |
| قلم و نوت‌های استاد | ✅ (`shapes.svg`) | ✅ (`tldraw.json`) |

در نسخه‌های جدید BigBlueButton (نسخه ۳ به بعد)، نوشته‌های قلم استاد داخل `tldraw.json` ذخیره می‌شوند؛ این نسخه به‌صورت خودکار موارد زیر را با مقیاس دقیق اسلاید رندر می‌کند:
- قلم آزاد (`draw` حتی تک‌نقطه‌ای)، هایلایتر (`highlight`)، متن (`text` / `richText`)، استیکی‌نوت (`note`)، اشکال هندسی (`rectangle`, `ellipse`, `diamond`, `triangle`)، خط (`line`) و فلش (`arrow`) همراه با پشتیبانی از شفافیت، چرخش و پاک‌شدن (`undo`).

---

### پیش‌نیازها و آموزش نصب (بر اساس سیستم‌عامل)

برای اجرای برنامه به **Python >= 3.7**، **FFmpeg** و مرورگر **Chromium (از طریق Playwright)** نیاز دارید.

#### ۱. نصب پایتون و FFmpeg

<details>
<summary><b>لینوکس (Ubuntu / Debian / Fedora / Arch)</b></summary>

- **اوبونتو / دبیان:**
  ```bash
  sudo apt update
  sudo apt install -y python3 python3-pip python3-venv ffmpeg git fonts-vazirmatn fonts-noto-core
  ```
  *(پکیج‌های `fonts-vazirmatn` و `fonts-noto-core` باعث می‌شوند متن‌های فارسی هم روی تخته‌سفید اسلایدها و هم در پنل چت کاملاً خوانا و زیبا رندر شوند.)*
- **فدورا:**
  ```bash
  sudo dnf install -y python3 python3-pip ffmpeg git
  ```
- **آرچ لینوکس:**
  ```bash
  sudo pacman -S --needed python python-pip ffmpeg git
  ```

</details>

<details>
<summary><b>ویندوز (Windows 10 / 11)</b></summary>

1. **پایتون (نسخه ۳.۷ یا بالاتر)** را از [python.org](https://www.python.org/downloads/) دانلود و نصب کنید — هنگام نصب حتماً تیک **"Add Python to PATH"** را بزنید.
2. **FFmpeg** را نصب کنید:
   - روش سریع در PowerShell:
     ```powershell
     winget install Gyan.FFmpeg
     ```
   - یا از [gyan.dev/ffmpeg/builds](https://www.gyan.dev/ffmpeg/builds/) دانلود کرده و پوشه `bin` آن را به متغیر محیطی `PATH` اضافه کنید (یا موقع اجرا با `--ffmpeg-location "C:\path\to\ffmpeg\bin"` مسیرش را بدهید).
3. ابزار **Git** را (در صورت نیاز به کلون کردن) از [git-scm.com](https://git-scm.com/downloads) نصب کنید.

</details>

<details>
<summary><b>مک (macOS)</b></summary>

با استفاده از [Homebrew](https://brew.sh/):
```bash
brew install python ffmpeg git
```

</details>

#### ۲. دانلود و نصب پروژه

پروژه را کلون کنید (یا ZIP آن را دانلود و استخراج کنید) و در محیط مجازی (Virtualenv) نصب کنید:

**در لینوکس و مک:**
```bash
git clone https://github.com/mahdi-shahini/bbb-dl
cd bbb-dl
python3 -m venv venv
source venv/bin/activate
pip install .
python -m playwright install chromium
```

> **نکته برای لینوکس:** اگر کروم موقع اجرا به دلیل نبودن کتابخانه‌های سیستمی خطا داد، این دستور را بزنید:
> ```bash
> python -m playwright install-deps chromium
> ```

**در ویندوز (PowerShell یا CMD):**
```powershell
git clone https://github.com/mahdi-shahini/bbb-dl
cd bbb-dl
python -m venv venv
venv\Scripts\activate
pip install .
python -m playwright install chromium
```

برای اطمینان از نصب صحیح:
```bash
bbb-dl --help
```

---

### آموزش استفاده و مثال‌های کاربردی

همه‌چیز با **یک دستور اصلی (`bbb-dl`)** یا **`bbb-dl-batch`** انجام می‌شود؛ فقط کافی است گزینه‌های دلخواه‌تان را به همان دستور اضافه کنید:

- **دانلود یک جلسه تکی (اسلایدها + قلم و نوت استاد + زوم + نشانگر + صدا/وب‌کم):**
  ```bash
  bbb-dl "https://your.bbb.org/playback/presentation/2.3/<meeting-id>"
  ```

- **اضافه کردن پنل کناری چت‌ها و نظرسنجی‌ها/کوییزها (`--chat-panel` یا `-cp`) در همان یک دستور:**
  ```bash
  bbb-dl --chat-panel "https://your.bbb.org/playback/presentation/2.3/<meeting-id>"
  ```

- **دستور کامل پیشنهادی (پنل چت + تاریخ شمسی + صدای سازگار با ویندوز + فشار کم روی CPU + حفظ فایل‌های خام):**
  ```bash
  bbb-dl --chat-panel --jalali --audiocodec aac -mpc 3 -kt -wd ./raw_files -od ./output "https://your.bbb.org/playback/presentation/2.3/<meeting-id>"
  ```

- **تنظیم فونت دلخواه در همان دستور اصلی (`--chat-panel-font` یا `--chat-panel-font-file`):**
  ```bash
  bbb-dl --chat-panel --chat-panel-font "Vazirmatn" "https://your.bbb.org/playback/presentation/2.3/<meeting-id>"
  # یا معرفی مستقیم فایل فونت (.ttf / .otf / .woff2) بدون نیاز به نصب:
  bbb-dl --chat-panel --chat-panel-font-file <مسیر_فایل_فونت.ttf> "https://your.bbb.org/playback/presentation/2.3/<meeting-id>"
  ```

- **فقط دانلود فایل‌های خام بدون ساخت ویدئو (`--backup`):**
  ```bash
  bbb-dl --backup -wd ./raw_files "https://your.bbb.org/playback/presentation/2.3/<meeting-id>"
  ```

- **رندر سریع‌تر (حذف نقطه قرمز نشانگر ماوس با `-sc` و محدود کردن کروم با `-mpc 3`):**
  ```bash
  bbb-dl -sc -mpc 3 "https://your.bbb.org/playback/presentation/2.3/<meeting-id>"
  ```

- **فقط استخراج فایل صوتی (`MP3`):**
  ```bash
  bbb-dl --audio-only "https://your.bbb.org/playback/presentation/2.3/<meeting-id>"
  ```

- **دانلود دسته‌ای تمام لینک‌ها از روی فایل متنی با یک دستور (`bbb-dl-batch`):**
  لینک‌ها را خط به خط در فایلی مثل `links.txt` بگذارید و اجرا کنید:
  ```bash
  bbb-dl-batch links.txt --chat-panel --jalali --audiocodec aac -mpc 3 -kt -wd ./raw_files -od ./output
  ```
  لینک‌های موفق در `successful.txt` و لینک‌های ناموفق در `failed.txt` (داخل پوشه خروجی) ذخیره می‌شوند.

> **راهنمای مواردی که خودتان باید جایگزین کنید:**
> - `https://your.bbb.org/playback/presentation/2.3/<meeting-id>` ← لینک واقعی جلسه ضبط‌شده بیگ‌بلوباتن را از نوار آدرس مرورگر کپی کرده و اینجا بگذارید.
> - `./raw_files` و `./output` ← مسیر پوشه‌های دلخواه برای ذخیره فایل‌های خام و ویدئوهای نهایی (می‌توانید مسیر کامل یا نسبی بدهید).
> - `links.txt` ← مسیر فایل متنی شامل لینک جلسات (هر لینک در یک خط).

---

### تنظیم فونت و ابزارهای جانبی (`tools/`)

- **تنظیم فونت فارسی / عربی و فونت دلخواه:**
  - پنل چت به‌صورت پیش‌فرض از زنجیره فونت `Vazirmatn` ← `Noto Sans Arabic` ← `Noto Naskh Arabic` ← `Shabnam` ← `Tahoma` ← `Segoe UI` ← `Geeza Pro` ← `DejaVu Sans` استفاده می‌کند.
  - در **لینوکس (اوبونتو/دبیان)** با دستور `sudo apt install -y fonts-vazirmatn fonts-noto-core` فونت‌ها برای هم اسلایدها و هم پنل چت نصب می‌شوند (لیست فونت‌های فارسی سیستم با `fc-list :lang=fa family` دیده می‌شود). در **ویندوز و مک** فونت‌های پیش‌فرض (`Tahoma`، `Segoe UI`، `Geeza Pro`) خودکار کار می‌کنند.
  - با `--chat-panel-font "<نام_فونت>"` یا `--chat-panel-font-file <مسیر_فایل_فونت.ttf>` می‌توانید فونت را مستقیم در همان دستور `bbb-dl` تعیین کنید.

- **اسکریپت‌های اختیاری در پوشه `tools/`:**
  1. `tools/add_chat_poll_panel.py` — برای مواقعی که ویدئو را قبلاً با `-kt` دانلود کرده‌اید و می‌خواهید بدون اجرای مجدد `bbb-dl`، پنل چت را به همان `.mp4` اضافه کنید:
     ```bash
     python tools/add_chat_poll_panel.py <مسیر_ویدئو.mp4> <مسیر_خروجی.mp4> --working-dir ./raw_files --url "<لینک_جلسه>"
     ```
  2. `tools/batch_downloader.py` — اسکریپت کمکی پیشرفته برای نام‌گذاری سفارشی با `--course` و `--instructor`، شماره‌گذاری تاریخ‌های هم‌روز (`_2`, `_3`) و پیش‌نمایش با `--dry-run`:
     ```bash
     python tools/batch_downloader.py --links links.txt --working-dir ./raw_files --output-dir ./output --course "<نام_درس>" --instructor "<نام_استاد>" --jalali --aac --with-chat-panel
     ```

---

### راهنمای گزینه‌های مهم دستور `bbb-dl`

| گزینه | کاربرد |
| --- | --- |
| `-od`, `--output-dir` | مسیر ذخیره ویدئوی نهایی |
| `-wd`, `--working-dir` | مسیر ذخیره فایل‌های موقت و خام (پیش‌فرض در لینوکس/مک `~/.local/share/bbb-dl/` و در ویندوز `%localappdata%\bbb-dl`) |
| `-f`, `--filename` | تعیین نام دلخواه برای فایل خروجی |
| `-kt`, `--keep-tmp-files` | نگه داشتن فایل‌های خام و فریم‌ها بعد از اتمام |
| `-bk`, `--backup` | فقط دانلود فایل‌های خام جلسه از سرور و توقف |
| `-ao`, `--audio-only` | فقط خروجی صوتی MP3 بدون ویدئو |
| `-sa`, `--skip-annotations` | صرف‌نظر کردن از کشیدن نوشته‌ها و قلم استاد (سریع‌تر) |
| `-sc`, `--skip-cursor` | صرف‌نظر کردن از نقطه قرمز نشانگر ماوس (خیلی سریع‌تر) |
| `-sz`, `--skip-zoom` | نمایش تمام اسلاید در ابعاد کامل بدون زوم |
| `-sw`, `--skip-webcam` | حذف تصویر وب‌کم از گوشه ویدئو |
| `-mpc` | حداکثر تعداد مرورگر کروم هم‌زمان برای ساخت فریم‌ها (پیش‌فرض `10`؛ برای کاهش فشار روی CPU عدد `3` یا `4` پیشنهاد می‌شود) |
| `--encoder` | انتخاب کدک ویدئو در FFmpeg (پیش‌فرض `libx264`؛ برای شتاب‌دهی سخت‌افزاری مثل `h264_nvenc`، `h264_qsv`، `h264_amf`) |
| `--audiocodec` | انتخاب کدک صدا (پیش‌فرض `copy`؛ برای ویندوز `aac` پیشنهاد می‌شود) |
| `-cp`, `--chat-panel` | اضافه کردن پنل کناری چت‌ها و نظرسنجی‌ها/کوییزها سر زمان خودشان به ویدئوی نهایی |
| `--chat-panel-lang` | زبان و جهت پنل چت (`auto`، `fa`، `en` — پیش‌فرض `auto`) |
| `--chat-panel-font` / `--chat-panel-font-file` | انتخاب فونت نصب‌شده با نام یا معرفی مستقیم فایل فونت (`.ttf`/`.otf`/`.woff2`) |
| `--chat-panel-width` / `--chat-panel-encoder` | عرض پنل چت (پیش‌فرض `340`) و انکدر پنل (`auto`، `vaapi`، `libx264`) |
| `--jalali` | ثبت تاریخ شمسی در نام فایل خروجی به‌جای تاریخ میلادی |
| `--preset` / `--crf` | تنظیم سرعت و کیفیت خروجی FFmpeg (پیش‌فرض `fast` و `23`؛ عدد CRF کمتر = کیفیت بالاتر) |
| `-scv` / `-ais` / `-uac` | دور زدن خطاهای گواهی SSL یا سرورهای قدیمی در هنگام دانلود |
| `-v`, `--verbose` | نمایش جزئیات کامل و خطاهای دیباگ |

---

### نکات عیب‌یابی (Troubleshooting)
- **اگر بعد از اجرای `-kt` گزینه‌های رندر (مثل `-sc` یا `-sa`) را تغییر دادید:** پوشه `frames` داخل پوشه موقت آن جلسه را پاک کنید تا فریم‌ها دوباره ساخته شوند (فریم‌های قبلی بازنویسی نمی‌شوند).
- **اگر `ffmpeg` وسط کار متوقف شد:** فایل `.mp4` نیمه‌تمام داخل پوشه موقت آن جلسه (مثلاً `slideshow.mp4` یا `deskshare.mp4`) را حذف و دستور را دوباره اجرا کنید.
- **لینک‌هایی که نیاز به لاگین دارند:** می‌توانید کوکی‌های مرورگر را با نام `cookies.txt` (فرمت Netscape) داخل پوشه `--working-dir` قرار دهید.

---

### License
This project is licensed under the terms of the **MIT License**. See [LICENSE](LICENSE) and [AUTHORS](AUTHORS) for details.
