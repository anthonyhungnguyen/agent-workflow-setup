#!/usr/bin/env python3
"""Annotate, blur, redact, crop, and frame product screenshots via ImageMagick 7.

Operation pipeline order (coordinates always refer to the original --in image):
  1. --blur and --redact (hide PII / secrets first)
  2. --box (rounded highlight boxes with optional circular step badges)
  3. --crop (optional crop to relevant UI region)
  4. --frame (optional 1px border + 12px outer padding)
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List, Optional, Tuple


HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")

CANDIDATE_BOLD_FONTS = [
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "/Library/Fonts/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]


def parse_rect(spec: str, flag_name: str) -> Tuple[int, int, int, int]:
    """Parse an X,Y,W,H coordinate tuple and validate positive dimensions."""
    parts = spec.split(",")
    if len(parts) != 4:
        raise ValueError(f"{flag_name} expects X,Y,W,H (got {spec!r})")
    try:
        x, y, w, h = (int(p.strip()) for p in parts)
    except ValueError as exc:
        raise ValueError(f"{flag_name} values must be integers (got {spec!r})") from exc
    if w <= 0 or h <= 0:
        raise ValueError(f"{flag_name} requires W > 0 and H > 0 (got {spec!r})")
    if x < 0 or y < 0:
        raise ValueError(f"{flag_name} requires X >= 0 and Y >= 0 (got {spec!r})")
    return x, y, w, h


def parse_box(spec: str) -> Tuple[int, int, int, int, Optional[str]]:
    """Parse X,Y,W,H[:LABEL] for highlight boxes with optional step badges."""
    if ":" in spec:
        coords_part, label = spec.split(":", 1)
        label = label.strip() or None
    else:
        coords_part, label = spec, None
    x, y, w, h = parse_rect(coords_part, "--box")
    return x, y, w, h, label


def resolve_bold_font(magick_bin: str) -> Optional[str]:
    """Return an available bold font path or ImageMagick font name, if found."""
    for path in CANDIDATE_BOLD_FONTS:
        if os.path.isfile(path):
            return path
    try:
        res = subprocess.run(
            [magick_bin, "-list", "font"],
            capture_output=True,
            text=True,
            check=False,
        )
        for name in ("Helvetica-Bold", "Arial-Bold", "DejaVu-Sans-Bold"):
            if name in res.stdout:
                return name
    except OSError:
        pass
    return None


def get_image_size(magick_bin: str, image_path: Path) -> Tuple[int, int]:
    """Inspect input PNG width and height using ImageMagick identify."""
    res = subprocess.run(
        [magick_bin, "identify", "-format", "%w %h", str(image_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(
            f"Failed to read input image {image_path}: {res.stderr.strip()}"
        )
    parts = res.stdout.strip().split()
    if len(parts) != 2:
        raise RuntimeError(f"Unexpected identify output: {res.stdout!r}")
    return int(parts[0]), int(parts[1])


def build_magick_command(
    magick_bin: str,
    in_path: Path,
    out_path: Path,
    blurs: List[Tuple[int, int, int, int]],
    redacts: List[Tuple[int, int, int, int]],
    boxes: List[Tuple[int, int, int, int, Optional[str]]],
    crop: Optional[Tuple[int, int, int, int]],
    frame: bool,
    color: str,
    img_w: int,
    img_h: int,
    font: Optional[str],
) -> List[str]:
    """Construct the ImageMagick 7 CLI argument list in pipeline order."""
    cmd: List[str] = [magick_bin, str(in_path)]

    # 1. Blur & redact sensitive regions first (original input coordinates)
    for x, y, w, h in blurs:
        cmd.extend(["-region", f"{w}x{h}+{x}+{y}", "-blur", "0x10", "+region"])

    if redacts:
        draw_cmds = [
            f"rectangle {x},{y} {x + w},{y + h}" for x, y, w, h in redacts
        ]
        cmd.extend(["-fill", "#1F2937", "-stroke", "none", "-draw", " ".join(draw_cmds)])

    # 2. Draw rounded highlight boxes (with white outer contrast stroke) + badges
    for x, y, w, h, _label in boxes:
        x2 = x + w
        y2 = y + h
        # Outer white halo for contrast on dark or busy UIs
        cmd.extend([
            "-fill", "none",
            "-stroke", "rgba(255,255,255,0.9)",
            "-strokewidth", "6",
            "-draw", f"roundrectangle {x},{y} {x2},{y2} 6,6",
        ])
        # Primary colored stroke
        cmd.extend([
            "-fill", "none",
            "-stroke", color,
            "-strokewidth", "3",
            "-draw", f"roundrectangle {x},{y} {x2},{y2} 6,6",
        ])

    badge_size = 32
    badge_half = badge_size // 2
    for x, y, _w, _h, label in boxes:
        if not label:
            continue
        bx = max(2, min(x - badge_half, max(2, img_w - badge_size - 2)))
        by = max(2, min(y - badge_half, max(2, img_h - badge_size - 2)))
        badge_ops = [
            "(",
            "-size", f"{badge_size}x{badge_size}",
            "xc:none",
            "-stroke", "none",
            "-fill", "#FFFFFF",
            "-draw", "circle 16,16 16,1",
            "-fill", color,
            "-draw", "circle 16,16 16,3",
        ]
        if font:
            badge_ops.extend(["-font", font])
        badge_ops.extend([
            "-pointsize", "15" if len(label) <= 2 else "12",
            "-fill", "#FFFFFF",
            "-gravity", "Center",
            "-annotate", "+0+0", label,
            ")",
            "-gravity", "NorthWest",
            "-geometry", f"+{bx}+{by}",
            "-compose", "over",
            "-composite",
        ])
        cmd.extend(badge_ops)

    # 3. Optional crop
    if crop is not None:
        cx, cy, cw, ch = crop
        cmd.extend(["-crop", f"{cw}x{ch}+{cx}+{cy}", "+repage"])

    # 4. Optional crisp border + outer frame
    if frame:
        cmd.extend([
            "-bordercolor", "#D1D5DB", "-border", "1",
            "-bordercolor", "#F9FAFB", "-border", "12",
        ])

    cmd.append(str(out_path))
    return cmd


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Blur/redact PII, draw numbered highlight boxes, crop, and frame "
            "Web UI screenshots using ImageMagick 7."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Pipeline order:\n"
            "  1. --blur and --redact (original coordinates)\n"
            "  2. --box highlight boxes and step badges (original coordinates)\n"
            "  3. --crop (optional)\n"
            "  4. --frame (optional 1px #D1D5DB border + 12px #F9FAFB padding)\n\n"
            "Example:\n"
            "  annotate_screenshot.py --in raw.png --out step1.png \\\n"
            "    --blur 40,120,220,28 --redact 40,160,260,28 \\\n"
            "    --box 640,420,160,44:1 --frame"
        ),
    )
    parser.add_argument("--in", dest="in_path", required=True, help="Input PNG path")
    parser.add_argument("--out", dest="out_path", required=True, help="Output PNG path")
    parser.add_argument(
        "--blur",
        action="append",
        default=[],
        metavar="X,Y,W,H",
        help="Gaussian blur region (repeatable)",
    )
    parser.add_argument(
        "--redact",
        action="append",
        default=[],
        metavar="X,Y,W,H",
        help="Solid #1F2937 redaction rectangle (repeatable)",
    )
    parser.add_argument(
        "--box",
        action="append",
        default=[],
        metavar="X,Y,W,H[:LABEL]",
        help="Highlight box with optional circular step badge (repeatable)",
    )
    parser.add_argument(
        "--crop",
        default=None,
        metavar="X,Y,W,H",
        help="Optional crop rectangle applied after annotations",
    )
    parser.add_argument(
        "--frame",
        action="store_true",
        help="Add 1px #D1D5DB border and 12px #F9FAFB outer padding",
    )
    parser.add_argument(
        "--color",
        default="#E11D48",
        help="Highlight box and badge hex color (default: #E11D48)",
    )

    args = parser.parse_args(argv)

    magick_bin = shutil.which("magick")
    if not magick_bin:
        print(
            "Error: ImageMagick 7 ('magick') not found in PATH.\n"
            "Install ImageMagick 7: brew install imagemagick",
            file=sys.stderr,
        )
        return 1

    if not HEX_COLOR_RE.match(args.color):
        print(
            f"Error: --color must be a 6-digit hex color like #E11D48 (got {args.color!r})",
            file=sys.stderr,
        )
        return 2

    in_path = Path(args.in_path)
    out_path = Path(args.out_path)
    if not in_path.is_file():
        print(f"Error: input file not found: {in_path}", file=sys.stderr)
        return 2

    try:
        blurs = [parse_rect(spec, "--blur") for spec in args.blur]
        redacts = [parse_rect(spec, "--redact") for spec in args.redact]
        boxes = [parse_box(spec) for spec in args.box]
        crop = parse_rect(args.crop, "--crop") if args.crop else None
        img_w, img_h = get_image_size(magick_bin, in_path)
    except (ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    out_path.parent.mkdir(parents=True, exist_ok=True)
    font = resolve_bold_font(magick_bin)

    cmd = build_magick_command(
        magick_bin=magick_bin,
        in_path=in_path,
        out_path=out_path,
        blurs=blurs,
        redacts=redacts,
        boxes=boxes,
        crop=crop,
        frame=args.frame,
        color=args.color,
        img_w=img_w,
        img_h=img_h,
        font=font,
    )

    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        print(
            f"Error: magick failed ({res.returncode}): {res.stderr.strip()}",
            file=sys.stderr,
        )
        return res.returncode

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
