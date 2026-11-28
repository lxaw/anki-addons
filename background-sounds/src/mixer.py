"""Background sound mixer: looping noise, lofi music and your own tracks."""

import os
import random

from aqt.qt import (
    QApplication,
    QFileDialog,
    QGridLayout,
    QLabel,
    QPushButton,
    QSlider,
    Qt,
    QTimer,
    QUrl,
    QWidget,
    qconnect,
)
from PyQt6.QtMultimedia import QAudio, QAudioOutput, QMediaPlayer, QSoundEffect

SOUNDS_DIR = os.path.join(os.path.dirname(__file__), "sounds")
# Every audio file in this folder is part of the lofi playlist.
MUSIC_DIR = os.path.join(SOUNDS_DIR, "lofi")
MUSIC_TYPES = (".m4a", ".mp3")
# How long a finished player is kept before it is deleted.
RETIRE_MS = 5000
BUILT_IN = (
    ("brown", "Brown noise"),
    ("pink", "Pink noise"),
    ("white", "White noise"),
    ("lofi", "Lofi music"),
)
CUSTOM = (("custom1", "My track 1"), ("custom2", "My track 2"))
FILE_FILTER = "Audio (*.mp3 *.m4a *.aac *.wav *.flac *.ogg);;All files (*)"


def loudness(percent):
    """Turn a slider position into a volume that sounds evenly spaced."""
    return QAudio.convertVolume(
        percent / 100,
        QAudio.VolumeScale.LogarithmicVolumeScale,
        QAudio.VolumeScale.LinearVolumeScale,
    )


def new_player(kind):
    """Players belong to the app, not the window. Deleting one that is still
    loading can crash Anki, so closing the window must not delete them."""
    return kind(QApplication.instance())


def retire(player):
    """Silence a player now, then stop and delete it a few seconds later.
    Stopping or deleting one straight away can freeze or crash Anki."""
    output = player if isinstance(player, QSoundEffect) else player.audioOutput()
    output.setMuted(True)
    QTimer.singleShot(RETIRE_MS, player.stop)
    QTimer.singleShot(RETIRE_MS + 1000, player.deleteLater)


class Channel:
    """One looping sound. The player only exists while it is audible."""

    def __init__(self, path, built_in, on_error):
        self.path = path
        self.built_in = built_in
        self.on_error = on_error
        self.player = None
        self.output = None

    @property
    def available(self):
        return os.path.isfile(self.path)

    def set_volume(self, volume):
        if volume <= 0 or not self.available:
            self.stop()
        elif self.player is not None:
            (self.output or self.player).setVolume(volume)
        elif self.built_in:
            # QSoundEffect loops uncompressed audio without a gap.
            self.player = new_player(QSoundEffect)
            self.player.setSource(QUrl.fromLocalFile(self.path))
            self.player.setLoopCount(QSoundEffect.Loop.Infinite.value)
            self.player.setVolume(volume)
            self.player.play()
        else:
            # QMediaPlayer also handles compressed files such as mp3.
            self.player = new_player(QMediaPlayer)
            self.output = QAudioOutput(self.player)
            self.output.setVolume(volume)
            self.player.setAudioOutput(self.output)
            self.player.setLoops(QMediaPlayer.Loops.Infinite.value)
            player = self.player
            qconnect(player.errorOccurred, lambda *a: self._failed(player, *a))
            self.player.setSource(QUrl.fromLocalFile(self.path))
            self.player.play()

    def _failed(self, player, error, message):
        if player is self.player:
            self.on_error(error, message)

    def stop(self):
        if self.player is not None:
            player, self.player, self.output = self.player, None, None
            retire(player)


class Playlist:
    """The lofi tracks, one after another in shuffled order.

    Muting pauses, so the music later carries on from the same place.
    """

    def __init__(self, folder, on_change):
        names = os.listdir(folder) if os.path.isdir(folder) else []
        self.paths = sorted(
            os.path.join(folder, n) for n in names if n.lower().endswith(MUSIC_TYPES)
        )
        self.on_change = on_change
        self.current = None
        self.queue = []
        self.failed = set()
        self.player = None
        self.output = None
        self.volume = 0
        self.paused = False
        self._advancing = False

    @property
    def available(self):
        return len(self.failed) < len(self.paths)

    @property
    def title(self):
        """The file name without its track number: "01 Sweet You" -> "Sweet You"."""
        if self.current is None:
            return ""
        name = os.path.splitext(os.path.basename(self.current))[0]
        number, _, rest = name.partition(" ")
        return rest if number.isdigit() and rest else name

    def set_volume(self, volume):
        if volume <= 0 or not self.available:
            if self.player is not None and not self.paused:
                self.paused = True
                self.player.pause()
            return
        self.volume = volume
        if self.player is None:
            self._start_next()
        else:
            self.output.setVolume(volume)
            if self.paused:
                self.paused = False
                self.player.play()

    def next(self):
        """Skip to the next track, if the music has been started."""
        if self.player is not None:
            self._start_next()

    def _start_next(self):
        """Each track plays once before any of them repeats."""
        playable = [p for p in self.paths if p not in self.failed]
        if not playable:
            self.stop()
            self.on_change()
            return
        self.queue = [p for p in self.queue if p not in self.failed]
        if not self.queue:
            self.queue = random.sample(playable, len(playable))
            # Do not play the same track twice in a row across two rounds.
            if len(self.queue) > 1 and self.queue[0] == self.current:
                self.queue.append(self.queue.pop(0))
        self.current = self.queue.pop(0)

        # A new player for every track: changing the source of a player that
        # is still playing can freeze Anki.
        self._release()
        player = new_player(QMediaPlayer)
        self.player = player
        self.output = QAudioOutput(player)
        self.output.setVolume(self.volume)
        player.setAudioOutput(self.output)
        qconnect(player.mediaStatusChanged, lambda s: self._status_changed(player, s))
        qconnect(player.errorOccurred, lambda *_: self._failed(player))
        player.setSource(QUrl.fromLocalFile(self.current))
        if not self.paused:
            player.play()
        self.on_change()

    def _status_changed(self, player, status):
        if player is self.player and status == QMediaPlayer.MediaStatus.EndOfMedia:
            self._advance_soon()

    def _failed(self, player):
        if player is self.player:
            self.failed.add(self.current)
            self._advance_soon()

    def _advance_soon(self):
        # Replacing the player inside its own signal is unreliable.
        if not self._advancing:
            self._advancing = True
            QTimer.singleShot(0, self._advance)

    def _advance(self):
        self._advancing = False
        self.next()

    def _release(self):
        if self.player is not None:
            player, self.player, self.output = self.player, None, None
            retire(player)

    def stop(self):
        self._release()
        self.paused = False


class Mixer(QWidget):
    def __init__(self, settings, save, parent=None):
        super().__init__(parent)
        self._save = save
        self.playing = False
        self.sliders = {}
        self.channels = {}
        self.names = {}

        volumes = settings.get("volumes") or {}
        tracks = settings.get("tracks") or {}

        grid = QGridLayout(self)
        grid.setColumnStretch(1, 1)
        self.master = self._add_row(
            grid, 0, QLabel("Master"), settings.get("master_volume", 100)
        )

        self.playlist = Playlist(MUSIC_DIR, self._music_changed)
        self.next_button = QPushButton("Next")
        self.next_button.setAutoDefault(False)
        qconnect(self.next_button.clicked, self.playlist.next)
        self.now_playing = QLabel()
        self.now_playing.setStyleSheet("font-size: 11px;")

        row = 1
        for key, name in BUILT_IN + CUSTOM:
            built_in = (key, name) in BUILT_IN
            if key == "lofi":
                self.channels[key] = self.playlist
            else:
                if built_in:
                    path = os.path.join(SOUNDS_DIR, key + ".wav")
                else:
                    path = tracks.get(key, "")
                self.channels[key] = Channel(path, built_in, self._error_handler(key))
            label = QLabel(name)
            self.names[key] = (label, name)
            self.sliders[key] = self._add_row(grid, row, label, volumes.get(key, 0))
            if key == "lofi":
                grid.addWidget(self.next_button, row, 3)
                row += 1
                grid.addWidget(self.now_playing, row, 1, 1, 3)
            elif not built_in:
                button = QPushButton("Choose...")
                button.setAutoDefault(False)
                qconnect(button.clicked, self._chooser(key))
                grid.addWidget(button, row, 3)
                self._show_track(key)
            row += 1

        self.play_button = QPushButton("Play sounds")
        self.play_button.setAutoDefault(False)
        qconnect(self.play_button.clicked, self.toggle)
        grid.addWidget(self.play_button, row, 0, 1, 4)

        # Save shortly after the last change, not on every step of a drag.
        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.setInterval(500)
        qconnect(self.save_timer.timeout, self.save)

        # Connected after the saved values are set, so nothing plays by itself.
        qconnect(self.master.valueChanged, self._master_moved)
        for slider in self.sliders.values():
            qconnect(slider.valueChanged, self._channel_moved)
        self.apply()

    def _add_row(self, grid, row, label, value):
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, 100)
        slider.setValue(int(value))
        slider.setMinimumWidth(140)
        percent = QLabel("{}%".format(slider.value()))
        percent.setMinimumWidth(40)
        qconnect(slider.valueChanged, lambda v: percent.setText("{}%".format(v)))
        grid.addWidget(label, row, 0)
        grid.addWidget(slider, row, 1)
        grid.addWidget(percent, row, 2)
        return slider

    def _master_moved(self, _value):
        self.apply()
        self.save_timer.start()

    def _channel_moved(self, value):
        # Raising a sound means the user wants to hear it.
        if value > 0:
            self.playing = True
        self.apply()
        self.save_timer.start()

    def toggle(self):
        self.playing = not self.playing
        self.apply()

    def apply(self):
        """Bring every player in line with the sliders."""
        wanted = any(
            self.sliders[key].value() > 0 and channel.available
            for key, channel in self.channels.items()
        )
        self.playing = self.playing and wanted
        master = loudness(self.master.value())
        for key, channel in self.channels.items():
            volume = loudness(self.sliders[key].value()) * master
            channel.set_volume(volume if self.playing else 0)
        self.play_button.setEnabled(wanted)
        self.play_button.setText("Stop sounds" if self.playing else "Play sounds")
        self._show_music()

    def _music_changed(self):
        if self.playlist.available:
            self._show_music()
        else:  # every track failed, so the buttons need updating too
            self.apply()

    def _show_music(self):
        """Update the line under the lofi slider and the Next button."""
        music = self.playlist
        audible = music.player is not None and not music.paused
        if not music.available:
            text = "No music files can be played"
        elif audible:
            text = "Now playing: " + music.title
        elif music.player is not None:
            text = "Paused: " + music.title
        else:
            text = "{} tracks, shuffled".format(len(music.paths))
        self.now_playing.setText(text)
        self.next_button.setEnabled(audible)
        self.sliders["lofi"].setEnabled(music.available)

    def _show_track(self, key):
        label, default_name = self.names[key]
        channel = self.channels[key]
        if not channel.path:
            text = default_name
        else:
            text = os.path.basename(channel.path)
            if len(text) > 22:
                text = text[:19] + "..."
            if not channel.available:
                text += " (missing)"
        label.setText(text)
        label.setToolTip(channel.path)
        self.sliders[key].setEnabled(channel.available)

    def _chooser(self, key):
        def choose(*_):
            start_dir = os.path.dirname(self.channels[key].path)
            path, _filter = QFileDialog.getOpenFileName(
                self,
                "Choose a track",
                start_dir or os.path.expanduser("~"),
                FILE_FILTER,
            )
            if path:
                self.set_track(key, path)

        return choose

    def set_track(self, key, path):
        channel = self.channels[key]
        channel.stop()
        channel.path = path
        self._show_track(key)
        if self.sliders[key].value() == 0:
            self.sliders[key].setValue(50)
        self.playing = True
        self.apply()
        self.save()

    def _error_handler(self, key):
        def failed(_error, message):
            label, _name = self.names[key]
            label.setText("Can't play this file")
            label.setToolTip("{}\n{}".format(self.channels[key].path, message))

        return failed

    def save(self):
        self.save_timer.stop()
        self._save(
            {
                "master_volume": self.master.value(),
                "volumes": {k: s.value() for k, s in self.sliders.items()},
                "tracks": {k: self.channels[k].path for k, _name in CUSTOM},
            }
        )

    def shut_down(self):
        self.save()
        self.playing = False
        self.apply()
        for channel in self.channels.values():
            channel.stop()
