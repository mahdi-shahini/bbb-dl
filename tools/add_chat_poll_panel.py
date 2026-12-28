#!/usr/bin/env python3
"""
Create a copy of a downloaded BigBlueButton MP4 video with a side panel showing
timed class chats (from slides_new.xml) and polls/quizzes (from polls.json).

Works offline using files saved by `bbb-dl -kt` / `bbb-dl --backup`.
"""

import argparse
import asyncio
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

from playwright.async_api import async_playwright

PANEL_WIDTH = 340
PERSIAN_ARABIC_RE = re.compile(r"[\u0600-\u06FF]")
MEETING_ID_RE = re.compile(r"([0-9a-f]+-\d+)(?:$|[&#?/])")


def fmt_time(seconds: float) -> str:
    sec = max(0, int(round(seconds)))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h > 0 else f"{m:02d}:{s:02d}"


def resolve_raw_dir(raw_dir: Path | None, working_dir: Path | None, url: str | None) -> Path:
    if raw_dir is not None:
        return raw_dir.resolve()
    if working_dir is not None and url:
        m = MEETING_ID_RE.search(url.strip())
        meeting_id = m.group(1) if m else url.strip()
        short_id = hashlib.md5(meeting_id.encode("utf-8")).hexdigest()
        return (working_dir / short_id).resolve()
    raise ValueError("Provide either --raw-dir OR both --working-dir and --url.")


def get_video_info(mp4_path: Path):
    res = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,r_frame_rate:format=duration",
            "-of",
            "json",
            str(mp4_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    info = json.loads(res.stdout)
    stream = info["streams"][0]
    width = int(stream["width"])
    height = int(stream["height"])
    duration = float(info["format"]["duration"])
    fps = stream.get("r_frame_rate", "24/1")
    return width, height, duration, fps


def load_events(raw_dir: Path, duration: float):
    events = []

    slides_xml = raw_dir / "slides_new.xml"
    if slides_xml.is_file():
        root = ET.parse(slides_xml).getroot()
        for el in root.findall(".//chattimeline"):
            ts = float(el.get("in", 0))
            if ts > duration:
                continue
            events.append(
                {
                    "ts": ts,
                    "kind": "chat",
                    "name": el.get("name", "User"),
                    "role": el.get("senderRole", "VIEWER"),
                    "message": el.get("message", ""),
                }
            )

    polls_json = raw_dir / "polls.json"
    if polls_json.is_file() and polls_json.stat().st_size > 2:
        polls = json.loads(polls_json.read_text(encoding="utf-8"))
        for idx, p in enumerate(polls, 1):
            ts = float(p.get("timestamp", 0))
            if ts > duration:
                continue
            events.append(
                {
                    "ts": ts,
                    "kind": "poll",
                    "poll_num": idx,
                    "is_quiz": bool(p.get("isQuiz", False)),
                    "question": p.get("question", "") or "",
                    "answers": p.get("answers", []),
                    "responders": int(p.get("responders", 0)),
                    "respondents": int(p.get("respondents", 0)),
                }
            )

    events.sort(key=lambda e: e["ts"])
    return events


def detect_lang(events, lang_opt: str) -> str:
    if lang_opt in ("fa", "en"):
        return lang_opt
    for ev in events:
        sample = ev.get("message", "") + ev.get("question", "") + ev.get("name", "")
        if PERSIAN_ARABIC_RE.search(sample):
            return "fa"
    return "en"


def labels_for(lang: str) -> dict:
    if lang == "fa":
        return {
            "html_lang": "fa",
            "dir": "rtl",
            "border_side": "border-right",
            "title": "چت و نظرسنجی کلاس",
            "empty": "هنوز پیام یا نظرسنجی‌ای در این لحظه ثبت نشده است",
            "init_counter": "۰ پیام",
            "mod_tag": " (استاد/ادمین)",
            "quiz": "کوییز",
            "poll": "نظرسنجی",
            "votes": "رأی",
            "people": "نفر",
            "msg_word": "پیام",
            "poll_word": "نظرسنجی",
        }
    return {
        "html_lang": "en",
        "dir": "ltr",
        "border_side": "border-left",
        "title": "Class Chat & Polls",
        "empty": "No messages or polls yet at this timestamp",
        "init_counter": "0 messages",
        "mod_tag": " (Moderator)",
        "quiz": "Quiz",
        "poll": "Poll",
        "votes": "votes",
        "people": "participants",
        "msg_word": "msgs",
        "poll_word": "polls",
    }


def build_panel_html(
    panel_w: int,
    panel_h: int,
    lbl: dict,
    font_family: str | None = None,
    font_file: Path | None = None,
) -> str:
    font_face_css = ""
    stack_parts = [
        '"Vazirmatn"',
        '"Noto Sans Arabic"',
        '"Noto Naskh Arabic"',
        '"Shabnam"',
        '"Tahoma"',
        '"Segoe UI"',
        '"Geeza Pro"',
        '"DejaVu Sans"',
        "system-ui",
        "sans-serif",
    ]
    if font_file is not None:
        resolved_font = font_file.resolve()
        font_face_css = (
            "@font-face {\n"
            '  font-family: "CustomPanelFont";\n'
            f'  src: url("{resolved_font.as_uri()}");\n'
            "}\n"
        )
        stack_parts.insert(0, '"CustomPanelFont"')
    if font_family:
        escaped_name = font_family.replace('"', "")
        stack_parts.insert(0, f'"{escaped_name}"')
    font_stack = ", ".join(stack_parts)

    return f"""<!DOCTYPE html>
<html lang="{lbl['html_lang']}" dir="{lbl['dir']}">
<head>
<meta charset="utf-8">
<style>
  {font_face_css}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: {panel_w}px;
    height: {panel_h}px;
    overflow: hidden;
    background: #0f172a;
    color: #e2e8f0;
    font-family: {font_stack};
    display: flex;
    flex-direction: column;
    {lbl['border_side']}: 2px solid #334155;
  }}
  .header {{
    padding: 10px 12px;
    background: #1e293b;
    border-bottom: 1px solid #334155;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-shrink: 0;
  }}
  .header-title {{ font-size: 13px; font-weight: 700; color: #f8fafc; }}
  .header-badge {{
    font-size: 11px;
    background: #334155;
    color: #93c5fd;
    padding: 2px 8px;
    border-radius: 999px;
    font-variant-numeric: tabular-nums;
  }}
  .pinned-poll {{
    margin: 8px 10px 4px 10px;
    padding: 10px;
    background: linear-gradient(135deg, #1e293b 0%, #172554 100%);
    border: 1px solid #3b82f6;
    border-radius: 10px;
    flex-shrink: 0;
    display: none;
  }}
  .pinned-poll.active {{ display: block; }}
  .poll-title {{
    font-size: 11.5px;
    font-weight: 700;
    color: #93c5fd;
    margin-bottom: 5px;
    display: flex;
    justify-content: space-between;
  }}
  .poll-question {{
    font-size: 12px;
    font-weight: 600;
    color: #f8fafc;
    margin-bottom: 7px;
    line-height: 1.45;
  }}
  .poll-opt {{ margin-bottom: 5px; }}
  .poll-opt-row {{
    display: flex;
    justify-content: space-between;
    font-size: 11px;
    margin-bottom: 2px;
    color: #e2e8f0;
  }}
  .poll-bar-bg {{
    height: 6px;
    background: #0f172a;
    border-radius: 4px;
    overflow: hidden;
  }}
  .poll-bar-fill {{ height: 100%; background: #3b82f6; border-radius: 4px; }}
  .poll-bar-fill.correct {{ background: #22c55e; }}
  .feed {{
    flex: 1;
    padding: 8px 10px 10px 10px;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 7px;
  }}
  .empty {{
    margin: auto;
    text-align: center;
    color: #64748b;
    font-size: 12px;
    line-height: 1.7;
  }}
  .msg {{
    background: #1e293b;
    border: 1px solid #283548;
    border-radius: 9px;
    padding: 7px 9px;
  }}
  .msg.mod {{ border-color: #f59e0b; background: #272016; }}
  .msg.poll-card {{ border-color: #3b82f6; background: #172554; }}
  .msg-head {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 3px;
    gap: 6px;
  }}
  .msg-name {{ font-size: 11px; font-weight: 700; color: #7dd3fc; }}
  .msg.mod .msg-name {{ color: #fbbf24; }}
  .msg-time {{
    font-size: 10px;
    color: #94a3b8;
    font-variant-numeric: tabular-nums;
    flex-shrink: 0;
  }}
  .msg-body {{
    font-size: 12px;
    line-height: 1.5;
    color: #f1f5f9;
    word-wrap: break-word;
  }}
</style>
</head>
<body>
  <div class="header">
    <span class="header-title">{lbl['title']}</span>
    <span class="header-badge" id="counter">{lbl['init_counter']}</span>
  </div>
  <div class="pinned-poll" id="pinned-poll"></div>
  <div class="feed" id="feed">
    <div class="empty">{lbl['empty']}</div>
  </div>
</body>
</html>"""


def render_poll_inner_html(ev: dict, lbl: dict) -> str:
    label = lbl["quiz"] if ev["is_quiz"] else lbl["poll"]
    total_votes = sum(int(a.get("numVotes", 0)) for a in ev["answers"])
    q_html = f'<div class="poll-question" dir="auto">{html.escape(ev["question"])}</div>' if ev["question"] else ""
    opts_html = []
    for a in ev["answers"]:
        votes = int(a.get("numVotes", 0))
        pct = round((votes / total_votes) * 100) if total_votes > 0 else 0
        key = html.escape(str(a.get("key", "")))
        correct_cls = " correct" if a.get("isCorrectAnswer") else ""
        check = " ✓" if a.get("isCorrectAnswer") else ""
        opts_html.append(
            f'<div class="poll-opt">'
            f'<div class="poll-opt-row"><span dir="auto">{key}{check}</span>'
            f'<span>{votes} {lbl["votes"]} ({pct}%)</span></div>'
            f'<div class="poll-bar-bg"><div class="poll-bar-fill{correct_cls}" style="width:{pct}%"></div></div>'
            f'</div>'
        )
    return (
        f'<div class="poll-title"><span>{label} #{ev["poll_num"]} ({fmt_time(ev["ts"])})</span>'
        f'<span>{ev["responders"]}/{ev["respondents"]} {lbl["people"]}</span></div>'
        f'{q_html}{"".join(opts_html)}'
    )


async def take_screenshot_with_retry(page, path: Path):
    for attempt in range(3):
        try:
            await page.screenshot(path=str(path))
            return
        except Exception:
            if attempt == 2:
                raise
            await asyncio.sleep(0.5)


async def render_panel_frames(
    events,
    panel_dir: Path,
    panel_w: int,
    panel_h: int,
    duration: float,
    lbl: dict,
    font_family: str | None = None,
    font_file: Path | None = None,
):
    panel_dir.mkdir(parents=True, exist_ok=True)
    html_path = (panel_dir / "panel.html").resolve()
    html_path.write_text(build_panel_html(panel_w, panel_h, lbl, font_family, font_file), encoding="utf-8")

    grouped = []
    for ev in events:
        ts = round(ev["ts"], 1)
        if grouped and abs(grouped[-1][0] - ts) < 0.05:
            grouped[-1][1].append(ev)
        else:
            grouped.append((ts, [ev]))

    timeline = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(args=["--disable-dev-shm-usage"])
        page = await browser.new_page(viewport={"width": panel_w, "height": panel_h})
        await page.goto(html_path.as_uri())

        first_ts = grouped[0][0] if grouped else duration
        if first_ts > 0.05 or not grouped:
            p0 = panel_dir / "frame_0000.png"
            await take_screenshot_with_retry(page, p0)
            timeline.append((0.0, p0))

        chat_count = 0
        poll_count = 0
        for idx, (ts, evs) in enumerate(grouped, 1):
            for ev in evs:
                if ev["kind"] == "chat":
                    chat_count += 1
                    is_mod = ev["role"] == "MODERATOR"
                    cls = "msg mod" if is_mod else "msg"
                    role_tag = lbl["mod_tag"] if is_mod else ""
                    card_html = (
                        f'<div class="{cls}">'
                        f'<div class="msg-head">'
                        f'<span class="msg-name" dir="auto">{html.escape(ev["name"])}{role_tag}</span>'
                        f'<span class="msg-time">{fmt_time(ev["ts"])}</span>'
                        f'</div>'
                        f'<div class="msg-body" dir="auto">{html.escape(ev["message"])}</div>'
                        f'</div>'
                    )
                    await page.evaluate(
                        """([cardHtml, counterText]) => {
                            const feed = document.getElementById('feed');
                            const empty = feed.querySelector('.empty');
                            if (empty) empty.remove();
                            feed.insertAdjacentHTML('beforeend', cardHtml);
                            feed.scrollTop = feed.scrollHeight;
                            document.getElementById('counter').textContent = counterText;
                        }""",
                        [card_html, f"{chat_count} {lbl['msg_word']} | {poll_count} {lbl['poll_word']}"],
                    )
                elif ev["kind"] == "poll":
                    poll_count += 1
                    poll_inner = render_poll_inner_html(ev, lbl)
                    card_html = f'<div class="msg poll-card">{poll_inner}</div>'
                    await page.evaluate(
                        """([pollInner, cardHtml, counterText]) => {
                            const pinned = document.getElementById('pinned-poll');
                            pinned.innerHTML = pollInner;
                            pinned.classList.add('active');
                            const feed = document.getElementById('feed');
                            const empty = feed.querySelector('.empty');
                            if (empty) empty.remove();
                            feed.insertAdjacentHTML('beforeend', cardHtml);
                            feed.scrollTop = feed.scrollHeight;
                            document.getElementById('counter').textContent = counterText;
                        }""",
                        [poll_inner, card_html, f"{chat_count} {lbl['msg_word']} | {poll_count} {lbl['poll_word']}"],
                    )

            png_path = panel_dir / f"frame_{idx:04d}.png"
            await take_screenshot_with_retry(page, png_path)
            timeline.append((ts, png_path))

        await browser.close()

    return timeline


def write_concat_file(timeline, duration: float, concat_path: Path):
    lines = []
    for i, (ts, png_path) in enumerate(timeline):
        next_ts = timeline[i + 1][0] if i + 1 < len(timeline) else duration
        dur = max(0.05, next_ts - ts)
        lines.append(f"file '{png_path.name}'")
        lines.append(f"duration {dur:.3f}")
    if timeline:
        lines.append(f"file '{timeline[-1][1].name}'")
    concat_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def mux_side_panel(
    input_mp4: Path,
    concat_path: Path,
    output_mp4: Path,
    fps: str,
    threads: int,
    encoder: str,
    test_seconds: float | None = None,
    use_nice: bool = True,
):
    tmp_out = output_mp4.with_name(output_mp4.stem + ".tmp.mp4")
    if tmp_out.exists():
        tmp_out.unlink()

    vaapi_dev = Path("/dev/dri/renderD128")
    use_vaapi = encoder == "vaapi" or (encoder == "auto" and vaapi_dev.exists())
    limit_args = ["-t", str(test_seconds)] if test_seconds else []
    prefix = ["nice", "-n", "10"] if (use_nice and shutil.which("nice")) else []

    def build_cmd(vaapi: bool):
        if vaapi:
            return [
                *prefix,
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "warning",
                "-stats",
                "-vaapi_device",
                str(vaapi_dev),
                *limit_args,
                "-i",
                str(input_mp4),
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_path),
                *limit_args,
                "-filter_complex",
                f"[0:v]setpts=PTS-STARTPTS[vid];[1:v]format=yuv420p,fps={fps},setpts=PTS-STARTPTS[panel];[vid][panel]hstack=inputs=2:shortest=1,format=nv12,hwupload",
                "-c:v",
                "h264_vaapi",
                "-qp",
                "24",
                "-c:a",
                "copy",
                "-movflags",
                "+faststart",
                str(tmp_out),
            ]
        return [
            *prefix,
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "warning",
            "-stats",
            *limit_args,
            "-i",
            str(input_mp4),
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_path),
            *limit_args,
            "-filter_complex",
            f"[0:v]setpts=PTS-STARTPTS[vid];[1:v]format=yuv420p,fps={fps},setpts=PTS-STARTPTS[panel];[vid][panel]hstack=inputs=2:shortest=1",
            "-c:v",
            "libx264",
            "-preset",
            "superfast",
            "-crf",
            "24",
            "-threads",
            str(threads),
            "-c:a",
            "copy",
            "-movflags",
            "+faststart",
            str(tmp_out),
        ]

    try:
        subprocess.run(build_cmd(use_vaapi), check=True)
    except subprocess.CalledProcessError:
        if encoder == "auto" and use_vaapi:
            print("VAAPI failed at runtime, falling back to libx264...", file=sys.stderr)
            if tmp_out.exists():
                tmp_out.unlink()
            subprocess.run(build_cmd(False), check=True)
        else:
            raise
    os.replace(tmp_out, output_mp4)


def main():
    parser = argparse.ArgumentParser(description="Create a copy MP4 with a timed chat & poll side panel")
    parser.add_argument("input_mp4", type=Path, help="Path to the rendered session MP4")
    parser.add_argument("output_mp4", type=Path, help="Path for the new copy MP4 with side panel")
    parser.add_argument("--raw-dir", type=Path, default=None, help="Path to the session raw directory (contains slides_new.xml / polls.json)")
    parser.add_argument("--working-dir", type=Path, default=None, help="Parent working directory used with --url to locate raw session files")
    parser.add_argument("--url", type=str, default=None, help="BBB session URL (used with --working-dir to auto-locate raw directory)")
    parser.add_argument("--panel-width", type=int, default=PANEL_WIDTH, help="Width of the side panel in pixels (default: 340)")
    parser.add_argument("--lang", choices=["auto", "fa", "en"], default="auto", help="Panel UI language/direction (default: auto)")
    parser.add_argument("--font", type=str, default=None, help="Preferred system font family name (e.g., Vazirmatn)")
    parser.add_argument("--font-file", type=Path, default=None, help="Path to a .ttf/.otf/.woff2 font file for the panel")
    parser.add_argument("--threads", type=int, default=3, help="FFmpeg threads for libx264 (default: 3)")
    parser.add_argument("--encoder", choices=["auto", "vaapi", "libx264"], default="auto", help="Video encoder (default: auto)")
    parser.add_argument("--reuse-panel", action="store_true", help="Reuse existing chat_panel_frames if already rendered")
    parser.add_argument("--test-seconds", type=float, default=None, help="Only encode first N seconds for quick verification")
    args = parser.parse_args()

    raw_dir = resolve_raw_dir(args.raw_dir, args.working_dir, args.url)
    if not raw_dir.is_dir():
        print(f"Error: Raw directory not found: {raw_dir}", file=sys.stderr)
        sys.exit(1)

    if args.font_file is not None and not args.font_file.is_file():
        print(f"Error: Font file not found: {args.font_file}", file=sys.stderr)
        sys.exit(1)

    width, height, duration, fps = get_video_info(args.input_mp4)
    panel_dir = raw_dir / "chat_panel_frames"
    concat_path = panel_dir / "panel.txt"

    if not (args.reuse_panel and concat_path.is_file()):
        events = load_events(raw_dir, duration)
        lang = detect_lang(events, args.lang)
        lbl = labels_for(lang)
        print(f"Video: {width}x{height}, duration={duration:.1f}s, fps={fps}, events={len(events)}, lang={lang}")
        timeline = asyncio.run(
            render_panel_frames(events, panel_dir, args.panel_width, height, duration, lbl, args.font, args.font_file)
        )
        print(f"Rendered {len(timeline)} panel state frames in {panel_dir}")
        write_concat_file(timeline, duration, concat_path)
    else:
        print(f"Reusing existing panel frames from {panel_dir}")

    args.output_mp4.parent.mkdir(parents=True, exist_ok=True)
    mux_side_panel(args.input_mp4, concat_path, args.output_mp4, fps, args.threads, args.encoder, args.test_seconds)
    print(f"Created copy video: {args.output_mp4}")


if __name__ == "__main__":
    main()
