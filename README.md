# AIGERA Open Toolkit

A small collection of local tools for AI-assisted and creative project workflows. The first tool is an experimental, dependency-free release checklist.

## Release Preflight (prototype)

Review a project directory before sharing it. The tool checks required files, flags some sensitive filenames and credential-like text, and produces a human-readable or JSON report. It never intentionally modifies project files, sends data to a server, or prints matching credential values.

Requires Python 3.10+; no third-party packages.

```sh
python3 preflight.py /path/to/project --require README.md --require LICENSE
python3 preflight.py /path/to/project --json
```

Exit status: 0 means no findings from configured checks; 1 means findings; 2 means invalid arguments or an inaccessible project root.

## Media Quality Check (prototype)

Inspect local images and videos for dimensions, format, size, duration, average frame rate and audio presence. Configurable export checks; requires FFprobe (part of FFmpeg). See [the Media Quality Check guide](docs/media-quality.md).

## Tests

```sh
python3 -m unittest discover -s tests -v
```

## Limitations

This is a small heuristic checklist, not a comprehensive security or privacy audit. It does not inspect binary files, large text files (over 512 KiB), Git history, symlink targets, or excluded dependency folders. False positives and false negatives are possible. Review all material manually before publishing; filenames themselves may contain sensitive information, so keep reports private as needed.

## Status

Initial prototype (v0.1). Contributions and usage have not yet been established. Feedback and reproducible bug reports are welcome via repository issues.

## License

MIT, applicable to the software and documentation in this repository. See [LICENSE](LICENSE). This repository does not include proprietary AIGERA materials or personal information.
