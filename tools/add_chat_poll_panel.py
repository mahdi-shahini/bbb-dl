#!/usr/bin/env python3
"""
Standalone CLI wrapper for attaching a timed chat & poll/quiz side panel
to an already-downloaded BBB MP4 video (offline, using saved raw files).

Note: For new downloads, you can simply run `bbb-dl --chat-panel <URL>` directly.
"""

import argparse
import sys
from pathlib import Path

try:
    from bbb_dl.chat_panel import DEFAULT_PANEL_WIDTH, attach_chat_panel, resolve_raw_dir
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from bbb_dl.chat_panel import DEFAULT_PANEL_WIDTH, attach_chat_panel, resolve_raw_dir


def main():
    parser = argparse.ArgumentParser(description="Create a copy MP4 with a timed chat & poll side panel")
    parser.add_argument("input_mp4", type=Path, help="Path to the rendered session MP4")
    parser.add_argument("output_mp4", type=Path, help="Path for the new copy MP4 with side panel")
    parser.add_argument("--raw-dir", type=Path, default=None, help="Path to the session raw directory")
    parser.add_argument("--working-dir", type=Path, default=None, help="Working directory used with --url")
    parser.add_argument("--url", type=str, default=None, help="BBB session URL (used with --working-dir)")
    parser.add_argument("--panel-width", type=int, default=DEFAULT_PANEL_WIDTH, help="Side panel width in pixels")
    parser.add_argument("--lang", choices=["auto", "fa", "en"], default="auto", help="Panel UI language/direction")
    parser.add_argument("--font", type=str, default=None, help="Preferred system font family name (e.g., Vazirmatn)")
    parser.add_argument("--font-file", type=Path, default=None, help="Path to a .ttf/.otf/.woff2 font file")
    parser.add_argument("--threads", type=int, default=3, help="FFmpeg threads for libx264 (default: 3)")
    parser.add_argument("--encoder", choices=["auto", "vaapi", "libx264"], default="auto", help="Video encoder")
    parser.add_argument("--reuse-panel", action="store_true", help="Reuse existing chat_panel_frames")
    parser.add_argument("--test-seconds", type=float, default=None, help="Only encode first N seconds for testing")
    args = parser.parse_args()

    raw_dir = resolve_raw_dir(args.raw_dir, args.working_dir, args.url)
    if not raw_dir.is_dir():
        print(f"Error: Raw directory not found: {raw_dir}", file=sys.stderr)
        sys.exit(1)

    attach_chat_panel(
        args.input_mp4,
        raw_dir,
        args.output_mp4,
        panel_width=args.panel_width,
        lang=args.lang,
        font_family=args.font,
        font_file=args.font_file,
        encoder=args.encoder,
        threads=args.threads,
        reuse_panel=args.reuse_panel,
        test_seconds=args.test_seconds,
    )
    print(f"Created copy video: {args.output_mp4}")


if __name__ == "__main__":
    main()
