"""Convert the downloaded originals into src/sounds/lofi/. Needs ffmpeg; Anki never runs this.

    python3 tools/make_music.py FOLDER_WITH_ORIGINALS

The folder holds the files listed in src/CREDITS.md, named like "01 Sweet You.ogg".
Every track is brought to the same loudness, so the volume does not jump.
"""

import json
import pathlib
import subprocess
import sys

OUT = pathlib.Path(__file__).resolve().parent.parent / "src" / "sounds" / "lofi"
TARGET = "loudnorm=I=-20:TP=-1.5:LRA=11"


def convert(source):
    base = ["ffmpeg", "-hide_banner", "-nostats", "-y", "-i", str(source), "-vn"]
    # First pass measures the loudness, second pass applies one steady gain.
    report = subprocess.run(
        base + ["-af", TARGET + ":print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    ).stderr
    found = json.loads(report[report.rindex("{"):report.rindex("}") + 1])
    measured = (
        ":measured_I={input_i}:measured_TP={input_tp}:measured_LRA={input_lra}"
        ":measured_thresh={input_thresh}:offset={target_offset}:linear=true"
    ).format(**found)
    target = OUT / (source.stem + ".m4a")
    subprocess.run(
        base + ["-af", TARGET + measured, "-ar", "44100", "-map_metadata", "-1",
                "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart",
                "-loglevel", "error", str(target)],
        check=True,
    )
    print(target.name)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for path in sorted(pathlib.Path(sys.argv[1]).glob("*.ogg")):
        convert(path)
