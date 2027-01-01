import contextlib
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from media_quality import check, inspect_file, main, metadata_from_probe, rate

def raw(width=1920, height=1080, rotation=None):
    visual = {"codec_type": "video", "width": width, "height": height,
              "avg_frame_rate": "30000/1001", "codec_name": "h264", "sample_aspect_ratio": "1:1"}
    if rotation is not None:
        visual["side_data_list"] = [{"rotation": rotation}]
    return {"streams": [visual], "format": {"format_name": "mov,mp4", "duration": "2.5"}}


class MetadataTests(unittest.TestCase):
    def test_fraction(self):
        self.assertAlmostEqual(rate("30000/1001"), 29.97002997)
        self.assertIsNone(rate("0/0"))

    def test_rotation(self):
        m = metadata_from_probe(raw(rotation=-90), 10, ".mp4")
        self.assertEqual((m["width"], m["height"], m["aspect_ratio"]), (1080, 1920, "9:16"))

    def test_non_square_pixels(self):
        r = raw()
        r["streams"][0]["sample_aspect_ratio"] = "4:3"
        with self.assertRaises(ValueError):
            metadata_from_probe(r, 10, ".mp4")

    def test_missing_audio(self):
        m = metadata_from_probe(raw(), 10, ".mp4")
        self.assertEqual(check(m, require_audio=True)[0]["code"], "has_audio")

    def test_unknown_fps(self):
        r = raw()
        r["streams"][0]["avg_frame_rate"] = "0/0"
        m = metadata_from_probe(r, 10, ".mp4")
        self.assertEqual(check(m, min_fps=24)[0]["code"], "average_fps")

    def test_mismatch(self):
        m = metadata_from_probe(raw(), 10, ".mp4")
        self.assertEqual({i["code"] for i in check(m, width=1080, height=1920, max_bytes=5)}, {"width", "height", "max_bytes"})


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg tools required")
class RealMediaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name)
        def ff(*args):
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args],
                           check=True, capture_output=True, timeout=60)
        ff("-f", "lavfi", "-i", "color=c=purple:s=1080x1920:r=25:d=1",
           "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-shortest",
           "-c:v", "libx264", "-preset", "ultrafast", "-threads", "2",
           "-c:a", "aac", str(cls.root / "portrait.mp4"))
        ff("-f", "lavfi", "-i", "color=c=blue:s=640x360:r=15:d=1",
           "-c:v", "libx264", "-preset", "ultrafast", "-threads", "2",
           "-an", str(cls.root / "landscape.mp4"))
        ff("-f", "lavfi", "-i", "color=c=white:s=1080x1920",
           "-frames:v", "1", "-threads", "1", str(cls.root / "image.png"))

    def test_real_video(self):
        m = inspect_file(self.root / "portrait.mp4")
        self.assertEqual((m["kind"], m["width"], m["height"], m["has_audio"]), ("video", 1080, 1920, True))
        self.assertFalse(check(m, width=1080, height=1920, min_fps=24, max_duration=2, require_audio=True))

    def test_real_mismatch(self):
        m = inspect_file(self.root / "landscape.mp4")
        self.assertEqual({i["code"] for i in check(m, width=1080, height=1920, min_fps=24, require_audio=True)},
                         {"width", "height", "average_fps", "has_audio"})

    def test_real_image(self):
        m = inspect_file(self.root / "image.png")
        self.assertEqual((m["kind"], m["aspect_ratio"], m["duration_seconds"]), ("image", "9:16", None))
        self.assertFalse(check(m, width=1080, height=1920, require_audio=True))

    def test_cli_json(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            result = main([str(self.root / "portrait.mp4"), "--portrait", "--require-audio", "--json"])
        self.assertEqual(result, 0)
        self.assertTrue(json.loads(buf.getvalue())["passes_configured_checks"])

    def test_invalid_file(self):
        file = self.root / "bad.mp4"
        file.write_text("not a media file")
        with self.assertRaises(ValueError):
            inspect_file(file)


if __name__ == "__main__":
    unittest.main()
