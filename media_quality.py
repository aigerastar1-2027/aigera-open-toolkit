"""Local, read-only technical checks for common image and video files."""
import argparse
import json
import math
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path

IMAGE_FORMATS = {"png_pipe", "jpeg_pipe", "webp_pipe", "bmp_pipe", "tiff_pipe", "image2"}
SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff",
                        ".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}


def number(value):
    try:
        result = float(value)
        return result if math.isfinite(result) and result >= 0 else None
    except (ValueError, TypeError):
        return None


def rate(value):
    try:
        return number(Fraction(value))
    except (ValueError, TypeError, ZeroDivisionError):
        return None


def metadata_from_probe(raw, size, extension):
    fmt = raw.get("format") or {}
    streams = raw.get("streams") or []
    videos = [s for s in streams if s.get("codec_type") == "video"
              and not (s.get("disposition") or {}).get("attached_pic")]
    if not videos:
        raise ValueError("no visual stream found")
    v = videos[0]
    formats = set(fmt.get("format_name", "").split(","))
    kind = "image" if formats & IMAGE_FORMATS else "video"
    if extension.lower() in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"} and kind != "image":
        raise ValueError("unsupported or mismatched image format; animated images are not supported")
    width, height = v.get("width"), v.get("height")
    if not isinstance(width, int) or not isinstance(height, int) or width <= 0 or height <= 0:
        raise ValueError("visual dimensions unavailable")
    rotation = number(0)
    for side in v.get("side_data_list") or []:
        if "rotation" in side:
            try:
                rotation = float(side["rotation"])
            except (TypeError, ValueError):
                raise ValueError("invalid rotation metadata")
            break
    else:
        try:
            rotation = float((v.get("tags") or {}).get("rotate", 0))
        except (TypeError, ValueError):
            raise ValueError("invalid rotation metadata")
    if not math.isfinite(rotation) or not math.isclose(rotation % 90, 0, abs_tol=0.001):
        raise ValueError("non-right-angle rotation is not supported")
    if round(rotation / 90) % 2:
        width, height = height, width
    sar = v.get("sample_aspect_ratio")
    if sar not in (None, "N/A", "0:1", "1:1"):
        raise ValueError("non-square pixels are not supported")
    duration = number(fmt.get("duration"))
    if duration is None:
        duration = number(v.get("duration"))
    return {
        "kind": kind, "format": fmt.get("format_name"), "codec": v.get("codec_name"),
        "width": width, "height": height, "aspect_ratio": f"{width // math.gcd(width, height)}:{height // math.gcd(width, height)}",
        "size_bytes": size, "rotation_degrees": rotation,
        "duration_seconds": duration if kind == "video" else None,
        "average_fps": rate(v.get("avg_frame_rate")) if kind == "video" else None,
        "has_audio": any(s.get("codec_type") == "audio" for s in streams),
        "visual_streams": len(videos),
    }


def inspect_file(path):
    path = Path(path).resolve(strict=True)
    if not path.is_file() or path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ValueError("use a supported local image or video file")
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe is required (install FFmpeg from a trusted source)")
    result = subprocess.run(
        [ffprobe, "-v", "error", "-protocol_whitelist", "file,pipe",
         "-show_streams", "-show_format", "-of", "json", str(path)],
        capture_output=True, text=True, timeout=30, check=False,
    )
    if result.returncode:
        raise ValueError("ffprobe could not read the media file")
    return metadata_from_probe(json.loads(result.stdout), path.stat().st_size, path.suffix)


def check(meta, *, width=None, height=None, max_bytes=None, max_duration=None,
          min_fps=None, require_audio=False):
    findings = []
    def fail(code, expected, actual):
        findings.append({"code": code, "expected": expected, "actual": actual})
    for key, value in (("width", width), ("height", height)):
        if value is not None and meta[key] != value:
            fail(key, value, meta[key])
    if max_bytes is not None and meta["size_bytes"] > max_bytes:
        fail("max_bytes", max_bytes, meta["size_bytes"])
    if meta["visual_streams"] != 1:
        fail("visual_streams", 1, meta["visual_streams"])
    if meta["kind"] == "video":
        for key, target, predicate in (
            ("duration_seconds", max_duration, lambda x, y: x <= y),
            ("average_fps", min_fps, lambda x, y: x >= y),
        ):
            if target is not None and (meta[key] is None or not predicate(meta[key], target)):
                fail(key, target, meta[key])
        if require_audio and not meta["has_audio"]:
            fail("has_audio", True, False)
    return findings


def positive_int(value):
    v = int(value)
    if v <= 0:
        raise argparse.ArgumentTypeError("must be positive")
    return v


def positive_float(value):
    v = number(value)
    if v is None or v <= 0:
        raise argparse.ArgumentTypeError("must be a finite positive number")
    return v


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--portrait", action="store_true", help="target 1080x1920; not a platform guarantee")
    parser.add_argument("--width", type=positive_int)
    parser.add_argument("--height", type=positive_int)
    parser.add_argument("--max-mb", type=positive_float, help="decimal MB")
    parser.add_argument("--max-duration", type=positive_float, help="seconds, video only")
    parser.add_argument("--min-fps", type=positive_float, help="average frames/second, video only")
    parser.add_argument("--require-audio", action="store_true", help="video only; does not measure loudness")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        meta = inspect_file(args.file)
        findings = check(meta, width=args.width or (1080 if args.portrait else None),
                         height=args.height or (1920 if args.portrait else None),
                         max_bytes=int(args.max_mb * 1_000_000) if args.max_mb else None,
                         max_duration=args.max_duration, min_fps=args.min_fps,
                         require_audio=args.require_audio)
    except (ValueError, OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        parser.error(str(exc))
    report = {"metadata": meta, "findings": findings, "passes_configured_checks": not findings}
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for k, v in meta.items():
            print(f"{k}: {v}")
        for item in findings:
            print(f"FAIL {item['code']}: expected {item['expected']}, actual {item['actual']}")
        print("PASS configured checks" if not findings else "FAIL configured checks")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
