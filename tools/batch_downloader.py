#!/usr/bin/env python3
"""
Resumable batch downloader & post-processor for BigBlueButton (BBB 2.x / 3.x) sessions.

Features:
- Reads URLs line-by-line from a links file
- Downloads & renders each session with bbb-dl (keeping raw files with -kt)
- Retries transient failures and logs permanent errors without stopping the batch
- Names output files cleanly with recording date (Gregorian or Jalali/Shamsi with --jalali)
- Automatically appends _2, _3, ... when multiple sessions share the same date
- Optionally converts audio to AAC +faststart (--aac) for Windows/mobile compatibility
- Optionally builds side-by-side chat & poll panel copies (--with-chat-panel)
- Tracks completed items in logs/ so re-runs safely resume where they left off
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree as ET

MEETING_ID_RE = re.compile(r"([0-9a-f]+-\d+)(?:$|[&#?/])")


def log(msg: str, log_fh=None):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    if log_fh is not None:
        log_fh.write(line + "\n")
        log_fh.flush()


def gregorian_to_jalali(gy: int, gm: int, gd: int) -> str:
    g_d_m = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = gy if gm > 2 else gy - 1
    days = (
        355666
        + (365 * gy)
        + ((gy2 + 3) // 4)
        - ((gy2 + 99) // 100)
        + ((gy2 + 399) // 400)
        + gd
        + g_d_m[gm - 1]
    )
    jy = -1595 + (33 * (days // 12053))
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461

    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365

    if days < 186:
        jm = 1 + (days // 31)
        jd = 1 + (days % 31)
    else:
        jm = 7 + ((days - 186) // 30)
        jd = 1 + ((days - 186) % 30)

    return f"{jy:04d}-{jm:02d}-{jd:02d}"


def extract_meeting_id(url: str) -> str:
    m = MEETING_ID_RE.search(url.strip())
    if m:
        return m.group(1)
    return hashlib.md5(url.strip().encode("utf-8")).hexdigest()


def get_session_date(url: str, meeting_id: str, raw_working_dir: Path, use_jalali: bool) -> str:
    short_id = hashlib.md5(meeting_id.encode("utf-8")).hexdigest()
    meta_path = raw_working_dir / short_id / "metadata.xml"
    ts_ms = None

    if meta_path.is_file():
        try:
            root = ET.parse(meta_path).getroot()
            start_el = root.find("start_time")
            if start_el is not None and start_el.text:
                ts_ms = int(start_el.text.strip())
        except Exception:
            ts_ms = None

    if ts_ms is None:
        m = re.search(r"-(\d{13})(?:$|[&#?/])", url)
        if m:
            ts_ms = int(m.group(1))

    if ts_ms is None:
        return "Unknown_Date"

    dt = datetime.fromtimestamp(ts_ms / 1000.0)
    if use_jalali:
        return gregorian_to_jalali(dt.year, dt.month, dt.day)
    return dt.strftime("%Y-%m-%d")


def sanitize_part(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", value.strip()).strip("_")


def build_unique_output_path(output_dir: Path, date_str: str, course: str, instructor: str, tag: str) -> Path:
    parts = [p for p in (sanitize_part(course), sanitize_part(instructor), date_str, sanitize_part(tag)) if p]
    base_stem = "_".join(parts)

    candidate = output_dir / f"{base_stem}.mp4"
    if not candidate.exists():
        return candidate

    suffix = 2
    while True:
        candidate = output_dir / f"{base_stem}_{suffix}.mp4"
        if not candidate.exists():
            return candidate
        suffix += 1


def verify_media(mp4_path: Path) -> bool:
    if not mp4_path.is_file() or mp4_path.stat().st_size == 0:
        return False
    try:
        res = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration:stream=codec_type",
                "-of",
                "json",
                str(mp4_path),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        info = json.loads(res.stdout)
        streams = {s.get("codec_type") for s in info.get("streams", [])}
        duration = float(info.get("format", {}).get("duration", 0) or 0)
        return "video" in streams and "audio" in streams and duration > 0
    except Exception:
        return False


def load_json(path: Path) -> dict:
    if path.is_file():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def save_json(path: Path, data: dict):
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def nice_prefix(enabled: bool) -> list[str]:
    if enabled and shutil.which("nice"):
        return ["nice", "-n", "10"]
    return []


def run_bbb_dl(
    bbb_dl_cmd: list[str],
    url: str,
    raw_mp4_name: str,
    raw_working_dir: Path,
    raw_mp4_dir: Path,
    max_parallel_chromes: int,
    skip_cursor: bool,
    retries: int,
    use_nice: bool,
    log_fh,
) -> bool:
    cmd = [
        *nice_prefix(use_nice),
        *bbb_dl_cmd,
        "-kt",
        "-wd",
        str(raw_working_dir),
        "-od",
        str(raw_mp4_dir),
        "-f",
        raw_mp4_name,
        "-mpc",
        str(max_parallel_chromes),
    ]
    if skip_cursor:
        cmd.append("-sc")
    cmd.append(url)

    delays = [15, 30, 60]
    for attempt in range(1, retries + 1):
        log(f"  Running bbb-dl (attempt {attempt}/{retries})...", log_fh)
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        for line in proc.stdout:
            clean = line.rstrip("\r\n").removeprefix("\x1b[K")
            if clean and not clean.startswith(("Done:", "Frame:")):
                log(f"    | {clean}", log_fh)
        ret = proc.wait()
        raw_mp4_path = raw_mp4_dir / raw_mp4_name
        if ret == 0 and verify_media(raw_mp4_path):
            return True

        log(f"  bbb-dl exited with code {ret} (valid_mp4={verify_media(raw_mp4_path)})", log_fh)
        if raw_mp4_path.exists() and not verify_media(raw_mp4_path):
            raw_mp4_path.unlink()

        if attempt < retries:
            delay = delays[min(attempt - 1, len(delays) - 1)]
            log(f"  Waiting {delay}s before retry...", log_fh)
            time.sleep(delay)

    return False


def finalize_output(
    raw_mp4_path: Path,
    final_path: Path,
    convert_aac: bool,
    ffmpeg_threads: int,
    use_nice: bool,
    log_fh,
) -> bool:
    if not convert_aac:
        shutil.copy2(raw_mp4_path, final_path)
        return verify_media(final_path)

    tmp_out = final_path.with_name(final_path.stem + ".tmp.mp4")
    if tmp_out.exists():
        tmp_out.unlink()

    cmd = [
        *nice_prefix(use_nice),
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(raw_mp4_path),
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "64k",
        "-threads",
        str(ffmpeg_threads),
        "-movflags",
        "+faststart",
        str(tmp_out),
    ]
    log(f"  Converting audio to AAC & writing: {final_path.name}", log_fh)
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 or not verify_media(tmp_out):
        log(f"  ffmpeg conversion failed (code={res.returncode}): {res.stderr.strip()}", log_fh)
        if tmp_out.exists():
            tmp_out.unlink()
        return False

    os.replace(tmp_out, final_path)
    return True


def main():
    repo_root = Path(__file__).resolve().parent.parent
    local_bbb_dl = repo_root / "bbb-dl"
    panel_script = Path(__file__).resolve().parent / "add_chat_poll_panel.py"

    parser = argparse.ArgumentParser(description="Resumable overnight BBB batch downloader & processor")
    parser.add_argument("--links", type=Path, default=Path("links.txt"), help="Text file with one BBB playback URL per line (default: ./links.txt)")
    parser.add_argument("--working-dir", type=Path, default=Path("raw_files"), help="Directory for raw BBB files & frames (default: ./raw_files)")
    parser.add_argument("--raw-mp4-dir", type=Path, default=Path("downloaded_raw_mp4"), help="Directory for intermediate MP4 files (default: ./downloaded_raw_mp4)")
    parser.add_argument("--output-dir", type=Path, default=Path("ready_to_share"), help="Directory for final MP4 files (default: ./ready_to_share)")
    parser.add_argument("--chat-output-dir", type=Path, default=Path("ready_to_share_with_chat"), help="Output dir when --with-chat-panel is set")
    parser.add_argument("--course", type=str, default="", help="Optional course name prefix in output filenames (e.g., Calculus_101)")
    parser.add_argument("--instructor", type=str, default="", help="Optional instructor name prefix in output filenames")
    parser.add_argument("--tag", type=str, default="", help="Optional suffix tag in output filenames")
    parser.add_argument("--jalali", action="store_true", help="Use Jalali (Shamsi) dates in filenames instead of Gregorian")
    parser.add_argument("--aac", action="store_true", help="Convert audio to AAC 64k +faststart for Windows/mobile compatibility")
    parser.add_argument("--with-chat-panel", action="store_true", help="Also generate side-panel chat & poll copy videos")
    parser.add_argument("--panel-up-to", type=int, default=None, help="Only render chat/poll panels up to session #N (1-based)")
    parser.add_argument("--panel-encoder", choices=["auto", "vaapi", "libx264"], default="auto", help="Encoder for chat panel (default: auto)")
    parser.add_argument("--panel-lang", choices=["auto", "fa", "en"], default="auto", help="Chat panel language/direction (default: auto)")
    parser.add_argument("--panel-font", type=str, default=None, help="Preferred font family for chat panel")
    parser.add_argument("--panel-font-file", type=Path, default=None, help="Path to a .ttf/.otf/.woff2 font file for chat panel")
    parser.add_argument("--max-parallel-chromes", type=int, default=3, help="Max parallel Chromium instances (default: 3)")
    parser.add_argument("--ffmpeg-threads", type=int, default=3, help="FFmpeg thread limit (default: 3)")
    parser.add_argument("--skip-cursor", action="store_true", help="Skip cursor tracking for faster rendering")
    parser.add_argument("--retries", type=int, default=3, help="Retry attempts per failed session (default: 3)")
    parser.add_argument("--no-nice", action="store_true", help="Disable low CPU priority (nice -n 10)")
    parser.add_argument("--dry-run", action="store_true", help="Preview planned filenames without downloading or rendering")
    args = parser.parse_args()

    if not args.links.is_file():
        print(f"Error: Links file not found: {args.links}", file=sys.stderr)
        sys.exit(1)

    urls = [
        line.strip()
        for line in args.links.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]

    logs_dir = Path("logs")
    logs_dir.mkdir(parents=True, exist_ok=True)
    state_file = logs_dir / "completed_urls.json"
    failed_file = logs_dir / "failed_urls.txt"
    panel_state_file = logs_dir / "completed_panels.json"

    if args.dry_run:
        state = load_json(state_file)
        seen = set()
        print(f"Links: {len(urls)} | Jalali: {args.jalali} | AAC: {args.aac} | Chat panel: {args.with_chat_panel}")
        for idx, url in enumerate(urls, 1):
            mid = extract_meeting_id(url)
            date_str = get_session_date(url, mid, args.working_dir, args.jalali)
            parts = [p for p in (sanitize_part(args.course), sanitize_part(args.instructor), date_str, sanitize_part(args.tag)) if p]
            base = "_".join(parts)
            cand = f"{base}.mp4"
            n = 2
            while cand in seen:
                cand = f"{base}_{n}.mp4"
                n += 1
            seen.add(cand)
            status = "SKIP (done)" if url in state else "DOWNLOAD"
            print(f"  #{idx:02d}: [{status}] -> {cand}")
        return

    for d in (args.working_dir, args.raw_mp4_dir, args.output_dir):
        d.mkdir(parents=True, exist_ok=True)
    if args.with_chat_panel:
        args.chat_output_dir.mkdir(parents=True, exist_ok=True)

    if local_bbb_dl.is_file():
        bbb_dl_cmd = [sys.executable, str(local_bbb_dl)]
    else:
        bbb_dl_cmd = ["bbb-dl"]

    use_nice = not args.no_nice
    run_log_path = logs_dir / f"batch_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    state = load_json(state_file)
    succeeded = 0
    skipped = 0
    failed_urls = []

    with open(run_log_path, "w", encoding="utf-8") as log_fh:
        log(f"Starting batch: {len(urls)} link(s) from {args.links}", log_fh)

        for idx, url in enumerate(urls, 1):
            log("=" * 60, log_fh)
            log(f"[{idx}/{len(urls)}] {url}", log_fh)
            prev = state.get(url)
            if prev and Path(prev.get("ready_path", "")).is_file():
                log(f"  Already completed -> {Path(prev['ready_path']).name} (skipping)", log_fh)
                skipped += 1
                continue

            meeting_id = extract_meeting_id(url)
            raw_mp4_name = f"{meeting_id}.mp4"
            raw_mp4_path = args.raw_mp4_dir / raw_mp4_name

            if verify_media(raw_mp4_path):
                log(f"  Found valid raw MP4: {raw_mp4_name}", log_fh)
            else:
                ok = run_bbb_dl(
                    bbb_dl_cmd,
                    url,
                    raw_mp4_name,
                    args.working_dir,
                    args.raw_mp4_dir,
                    args.max_parallel_chromes,
                    args.skip_cursor,
                    args.retries,
                    use_nice,
                    log_fh,
                )
                if not ok:
                    log(f"  FAILED downloading/rendering: {url}", log_fh)
                    failed_urls.append(url)
                    continue

            date_str = get_session_date(url, meeting_id, args.working_dir, args.jalali)
            final_path = build_unique_output_path(args.output_dir, date_str, args.course, args.instructor, args.tag)
            if not finalize_output(raw_mp4_path, final_path, args.aac, args.ffmpeg_threads, use_nice, log_fh):
                failed_urls.append(url)
                continue

            state[url] = {
                "meeting_id": meeting_id,
                "date": date_str,
                "raw_mp4": str(raw_mp4_path),
                "ready_path": str(final_path),
                "completed_at": datetime.now().isoformat(timespec="seconds"),
            }
            save_json(state_file, state)
            succeeded += 1
            log(f"  DONE -> {final_path.name}", log_fh)

        if failed_urls:
            failed_file.write_text("\n".join(failed_urls) + "\n", encoding="utf-8")
        elif failed_file.exists():
            failed_file.unlink()

        if args.with_chat_panel:
            panel_state = load_json(panel_state_file)
            limit = min(args.panel_up_to, len(urls)) if args.panel_up_to else len(urls)
            log(f"=== Adding chat/poll side panels for sessions 1..{limit} ===", log_fh)
            for idx, url in enumerate(urls[:limit], 1):
                info = state.get(url)
                if not info or not Path(info.get("ready_path", "")).is_file():
                    continue
                in_mp4 = Path(info["ready_path"])
                out_mp4 = args.chat_output_dir / in_mp4.name
                if (url in panel_state or out_mp4.is_file()) and verify_media(out_mp4):
                    log(f"  [{idx}/{limit}] Panel already exists -> {out_mp4.name}", log_fh)
                    continue
                cmd = [
                    sys.executable,
                    str(panel_script),
                    str(in_mp4),
                    str(out_mp4),
                    "--working-dir",
                    str(args.working_dir),
                    "--url",
                    url,
                    "--encoder",
                    args.panel_encoder,
                    "--lang",
                    args.panel_lang,
                    "--threads",
                    str(args.ffmpeg_threads),
                ]
                if args.panel_font:
                    cmd.extend(["--font", args.panel_font])
                if args.panel_font_file:
                    cmd.extend(["--font-file", str(args.panel_font_file)])
                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
                for line in proc.stdout:
                    clean = line.rstrip("\r\n")
                    if clean and not clean.startswith("frame="):
                        log(f"    | {clean}", log_fh)
                if proc.wait() == 0 and verify_media(out_mp4):
                    panel_state[url] = {"output_mp4": str(out_mp4), "completed_at": datetime.now().isoformat(timespec="seconds")}
                    save_json(panel_state_file, panel_state)

        log("=" * 60, log_fh)
        log(f"Finished. Newly completed: {succeeded}, Skipped: {skipped}, Failed: {len(failed_urls)}", log_fh)


if __name__ == "__main__":
    main()
