"""Timebox Timer: work blocks and short breaks, repeated. Tools > Timebox Timer."""

import subprocess
import sys

from aqt import gui_hooks, mw
from aqt.qt import (
    QAction,
    QApplication,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    Qt,
    QTimer,
    QVBoxLayout,
    qconnect,
)
from aqt.utils import tooltip

from .session import BREAK, DONE, WORK, Session

TITLE = "Timebox Timer"
DEFAULTS = {"work_minutes": 20, "break_seconds": 20, "rounds": 4}


def load_config():
    """The timer's settings only; anything else in the saved config is dropped."""
    saved = mw.addonManager.getConfig(__name__) or {}
    return {key: saved.get(key, value) for key, value in DEFAULTS.items()}


def alert(message, mac_sound):
    """Non-blocking alert, so reviewing and the countdown carry on."""
    tooltip(message, period=5000)
    if sys.platform != "darwin":
        QApplication.beep()
        return
    # The notification shows up even when Anki is not the front app.
    script = 'display notification "{}" with title "{}"'.format(message, TITLE)
    for command in (
        ["afplay", "/System/Library/Sounds/{}.aiff".format(mac_sound)],
        ["osascript", "-e", script],
    ):
        try:
            subprocess.Popen(
                command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
        except OSError:
            QApplication.beep()


class TimerDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        self.setMinimumWidth(280)
        self.session = None

        config = load_config()

        form = QFormLayout()
        self.work_box = self._spin_box(1, 240, config["work_minutes"], " min")
        self.break_box = self._spin_box(1, 3600, config["break_seconds"], " sec")
        self.rounds_box = self._spin_box(1, 99, config["rounds"], "")
        form.addRow("Work", self.work_box)
        form.addRow("Break", self.break_box)
        form.addRow("Rounds", self.rounds_box)

        self.status = QLabel()
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.clock = QLabel()
        self.clock.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.clock.setStyleSheet("font-size: 48px; font-weight: bold;")

        self.start_button = QPushButton("Start")
        self.pause_button = QPushButton("Pause")
        self.stop_button = QPushButton("Stop")
        qconnect(self.start_button.clicked, self.start)
        qconnect(self.pause_button.clicked, self.toggle_pause)
        qconnect(self.stop_button.clicked, self.stop)
        buttons = QHBoxLayout()
        for button in (self.start_button, self.pause_button, self.stop_button):
            # Stops Enter from pressing a button by accident.
            button.setAutoDefault(False)
            buttons.addWidget(button)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.status)
        layout.addWidget(self.clock)
        layout.addLayout(buttons)

        # The timer only refreshes the screen; Session keeps the actual time.
        self.timer = QTimer(self)
        self.timer.setInterval(200)
        qconnect(self.timer.timeout, self.on_tick)

        qconnect(self.work_box.valueChanged, self.refresh)
        self.refresh()

    def _spin_box(self, low, high, value, suffix):
        box = QSpinBox()
        box.setRange(low, high)
        box.setValue(int(value))
        box.setSuffix(suffix)
        return box

    def start(self):
        config = {
            "work_minutes": self.work_box.value(),
            "break_seconds": self.break_box.value(),
            "rounds": self.rounds_box.value(),
        }
        mw.addonManager.writeConfig(__name__, config)
        self.session = Session(
            config["work_minutes"] * 60, config["break_seconds"], config["rounds"]
        )
        self.timer.start()
        self.refresh()
        # Hand the keyboard back to Anki so review keys keep working.
        mw.activateWindow()

    def toggle_pause(self):
        if self.session is None:
            return
        if self.session.paused:
            self.session.resume()
            mw.activateWindow()
        else:
            self.session.pause()
        self.refresh()

    def stop(self):
        self.timer.stop()
        self.session = None
        self.refresh()

    def on_tick(self):
        if self.session is None:
            return
        if self.session.tick():
            self.announce()
            if self.session.phase == DONE:
                self.timer.stop()
        self.refresh()

    def announce(self):
        s = self.session
        if s.phase == BREAK:
            alert(
                "Break time: {} seconds".format(s.durations[BREAK]),
                "Glass",
            )
        elif s.phase == WORK:
            alert("Back to work: round {} of {}".format(s.round, s.rounds), "Ping")
        else:
            alert("All {} rounds done".format(s.rounds), "Hero")

    def refresh(self, *_):
        s = self.session
        running = s is not None and s.phase != DONE

        if s is None:
            status, seconds = "Ready", self.work_box.value() * 60
        elif s.phase == DONE:
            status, seconds = "All rounds done", 0
        else:
            name = "Work" if s.phase == WORK else "Break"
            status = "{} {}/{}".format(name, s.round, s.rounds)
            if s.paused:
                status += " (paused)"
            seconds = s.seconds_left()

        self.status.setText(status)
        self.clock.setText("{:02d}:{:02d}".format(*divmod(seconds, 60)))
        # Show the countdown in the title bar too.
        self.setWindowTitle("{} - {}".format(status, TITLE) if running else TITLE)

        for box in (self.work_box, self.break_box, self.rounds_box):
            box.setEnabled(not running)
        self.start_button.setEnabled(not running)
        self.pause_button.setEnabled(running)
        self.pause_button.setText("Resume" if running and s.paused else "Pause")
        self.stop_button.setEnabled(s is not None)


# Kept at module level so the timer keeps running after the window is closed.
_dialog = None


def show_timer():
    global _dialog
    if _dialog is None:
        _dialog = TimerDialog(mw)
    _dialog.show()
    _dialog.raise_()
    _dialog.activateWindow()


def shut_down():
    global _dialog
    if _dialog is not None:
        _dialog.stop()
        _dialog.close()
        _dialog.deleteLater()
        _dialog = None


action = QAction("Timebox Timer...", mw)
qconnect(action.triggered, show_timer)
mw.form.menuTools.addAction(action)
gui_hooks.profile_will_close.append(shut_down)
