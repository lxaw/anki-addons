# Background Sounds

A small sound mixer for studying: noise, a lofi playlist and your own audio.

[AnkiWeb page](https://ankiweb.net/shared/info/1822167509) · install code `1822167509`

![The sound mixer window with the lofi playlist playing](screenshots/mixer.png)

## Use

- Open **Tools > Background Sounds...**
- Brown, pink and white noise, generated for this add-on.
- **Lofi music** plays its tracks in shuffled order, with a **Next** button.
- Two slots for your own audio files, such as MP3, M4A or WAV.
- A volume slider for each sound plus a master volume. Play several at once.
- Nothing plays on its own when Anki starts. Your levels are remembered.

To change the playlist, add or remove `.m4a` or `.mp3` files in `sounds/lofi/` inside the
installed add-on, then restart Anki. An add-on update replaces that folder.

## Two builds

This repository holds the full album: 14 tracks, about 43 minutes. The AnkiWeb download is
smaller and carries 5 of them (about 12 minutes) at a lower bitrate. `ankiweb.json` lists which.

```sh
python3 build.py background-sounds              # full album
python3 build.py background-sounds --ankiweb    # AnkiWeb build, needs ffmpeg
```

## Music and credits

[*Melodies with a Beat*](https://freemusicarchive.org/music/Loyalty_Freak_Music/MELODIES_WITH_A_BEAT/)
by Loyalty Freak Music, released under CC0 1.0. Per-file sources are in
[`src/CREDITS.md`](src/CREDITS.md).
