# Media Quality Check (v0.1)

A local technical preflight for small creative projects. Inspect visual media before export or sharing. It complements the release checklist; it does not upload, re-encode or intentionally modify the input media.

## Requirements

- Python 3.10 or later.
- FFmpeg installed with `ffprobe` available on PATH; FFmpeg is also needed to generate integration test fixtures. No Python third-party packages.
- Use trusted local media files. No cloud service or API key required.

## Usage

From the repository root:

```sh
python3 media_quality.py path/to/clip.mp4
python3 media_quality.py path/to/clip.mp4 --portrait --min-fps 24 --max-duration 90 --require-audio --json
python3 media_quality.py path/to/image.png --width 1080 --height 1920 --max-mb 10
```

The portrait shortcut sets a 1080 x 1920 pixel target. Explicit width and height override the shortcut. Other checks are opt-in. These are configurable project targets, not a claim about social platform upload requirements.

The report provides the detected format, codec, displayed dimensions, aspect ratio, byte size and (for videos) duration, average frame rate and audio stream presence. Size limits use decimal MB. Video-only checks are not applied to images. A JSON result is available for automation.

Exit codes: `0` passes configured checks, `1` has findings, `2` cannot complete the inspection or invalid arguments.

Example checks: for a synthetic 1080x1920, 25fps clip with an audio stream, the portrait dimensions, minimum 24fps and audio checks pass. A synthetic 640x360, 15fps silent clip fails those same checks.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

Standard-library metadata tests cover rotation, missing values and configurable checks. Integration tests generate solid-color images and short videos (one with a silent audio stream), then read them with FFprobe. If FFmpeg is absent, integration tests are skipped. Integration tests require libx264 and AAC encoders.

## Scope and limitations

- Intended for common MP4, MOV, MKV, WebM, AVI, M4V, PNG, JPEG, WebP, BMP and TIFF files for which the local FFprobe build supports inspection. Initial end-to-end tests cover MP4 and PNG only.
- Animated images, unusual rotation and non-square pixels are not supported. Multiple visual streams are flagged.
- Metadata inspection does not decode every frame, certify every file as playable, assess artistic quality, detect clipping or measure loudness, guarantee platform acceptance, or assess copyrights. Audio presence alone does not establish audible sound quality.
- No collection of usage statistics. The tool does not request internet access. Use trusted media, not untrusted playlists or arbitrary inputs.
- Initial prototype; no external usage claims.

License on publication: MIT, as part of the AIGERA Open Toolkit repository. See the repository LICENSE.
