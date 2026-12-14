# Anki add-ons

Small add-ons for [Anki](https://apps.ankiweb.net/). Each one is independent and lives in its own folder.

| Add-on | What it does | Install code | AnkiWeb |
|---|---|---|---|
| [Timebox Timer](timebox-timer/) | Work and break rounds with alerts | `1690639570` | [page](https://ankiweb.net/shared/info/1690639570) |
| [Background Sounds](background-sounds/) | Noise, a lofi playlist and your own audio | `1822167509` | [page](https://ankiweb.net/shared/info/1822167509) |
| [Calm Background](calm-background/) | Looping nature videos behind your cards | `1131307441` | [page](https://ankiweb.net/shared/info/1131307441) |
| [Cards from Other Profiles](profile-library/) | Search another profile and copy its notes in, in study order | not on AnkiWeb | |

To install one, open **Tools > Add-ons > Get Add-ons** in Anki, enter its code and restart Anki.

Tested on macOS with Anki 24.11 and 26.9.4. Not yet tested on Windows or Linux.

## Layout

```
<add-on>/
  README.md        description
  screenshots/
  src/             exactly what ships: the add-on folder Anki loads
  tools/           scripts that generate its media (optional)
build.py           packages add-ons into dist/
```

## Developing

Link an add-on's `src` folder into Anki's add-ons folder, then restart Anki after each change.
On macOS:

```sh
ln -s "$PWD/timebox-timer/src" "$HOME/Library/Application Support/Anki2/addons21/timebox_timer"
```

Do not also install the AnkiWeb copy, or the add-on loads twice.

Package for upload with `python3 build.py` or `python3 build.py <folder>`.

## Adding a new add-on

Create a folder with `README.md`, `screenshots/` and `src/` (containing `__init__.py` and a
`manifest.json` with `package` and `name`), then add a row to the table above.
