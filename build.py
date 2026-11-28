"""Package add-ons into dist/<package>.ankiaddon, ready to upload to AnkiWeb.

    python3 build.py                              every add-on
    python3 build.py background-sounds            one add-on
    python3 build.py background-sounds --ankiweb  smaller build (needs ffmpeg)

Each add-on lives in its own folder, and only its src/ folder ships.
"""

import argparse
import json
import pathlib
import shutil
import subprocess
import tempfile
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent
SKIP_FOLDERS = {"__pycache__", "user_files"}
SKIP_FILES = {"meta.json", ".DS_Store"}


def shipped_files(src):
    for path in sorted(src.rglob("*")):
        parts = path.relative_to(src).parts
        if (path.is_file() and path.suffix != ".pyc" and path.name not in SKIP_FILES
                and not SKIP_FOLDERS.intersection(parts)):
            yield path


def shrink(folder, rules):
    """Apply ankiweb.json: keep only some audio files, at a lower bitrate."""
    music = folder / rules["folder"]
    keep = set(rules["keep"])
    missing = keep - {p.name for p in music.iterdir()}
    assert not missing, "missing: {}".format(missing)
    encoders = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"],
                              capture_output=True, text=True, check=True).stdout
    codec = "aac_at" if " aac_at " in encoders else "aac"
    for path in sorted(music.iterdir()):
        if path.name not in keep:
            path.unlink()
            continue
        small = path.with_name("small-" + path.name)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-vn", "-c:a", codec,
                        "-b:a", rules["bitrate"], "-movflags", "+faststart", str(small)],
                       check=True, stdin=subprocess.DEVNULL)
        small.replace(path)
    # Credit only the tracks that are included.
    credits = folder / "CREDITS.md"
    suffix = pathlib.Path(next(iter(keep))).suffix
    lines = [line for line in credits.read_text(encoding="utf-8").splitlines()
             if not (line.startswith("| ") and suffix + " |" in line)
             or line.split("|")[1].strip() in keep]
    credits.write_text("\n".join(lines) + "\n", encoding="utf-8")


def build(addon, ankiweb=False):
    src = addon / "src"
    package = json.loads((src / "manifest.json").read_text(encoding="utf-8"))["package"]
    with tempfile.TemporaryDirectory() as temp:
        staged = pathlib.Path(temp)
        for path in shipped_files(src):
            target = staged / path.relative_to(src)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
        name = package
        if ankiweb and (addon / "ankiweb.json").exists():
            shrink(staged, json.loads((addon / "ankiweb.json").read_text(encoding="utf-8")))
            name += "-ankiweb"
        out = ROOT / "dist" / (name + ".ankiaddon")
        out.parent.mkdir(exist_ok=True)
        # The files sit at the top of the zip, as AnkiWeb requires.
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in shipped_files(staged):
                archive.write(path, path.relative_to(staged))
    print("{}  {:.1f} MB".format(out.relative_to(ROOT), out.stat().st_size / 1e6))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("addons", nargs="*", help="folder names; default: all")
    parser.add_argument("--ankiweb", action="store_true")
    args = parser.parse_args()
    chosen = [ROOT / a for a in args.addons] or sorted(
        p.parent.parent for p in ROOT.glob("*/src/manifest.json"))
    for addon in chosen:
        build(addon, args.ankiweb)
