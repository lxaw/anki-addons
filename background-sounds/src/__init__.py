"""Background Sounds: looping noise, lofi music and your own tracks. Tools > Background Sounds."""

from aqt import gui_hooks, mw
from aqt.qt import QAction, QDialog, QVBoxLayout, qconnect
from aqt.utils import showWarning

try:
    from .mixer import Mixer
except ImportError:  # this Anki build has no Qt audio
    Mixer = None

TITLE = "Background Sounds"


def save_config(settings):
    mw.addonManager.writeConfig(__name__, settings)


class SoundDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        self.setMinimumWidth(400)
        config = mw.addonManager.getConfig(__name__) or {}
        self.mixer = Mixer(config, save_config, self)
        QVBoxLayout(self).addWidget(self.mixer)


# Kept at module level so the sound keeps playing after the window is closed.
_dialog = None


def show_mixer():
    global _dialog
    if Mixer is None:
        showWarning("This version of Anki can't play audio through Qt.", title=TITLE)
        return
    if _dialog is None:
        _dialog = SoundDialog(mw)
    _dialog.show()
    _dialog.raise_()
    _dialog.activateWindow()


def shut_down():
    global _dialog
    if _dialog is not None:
        _dialog.mixer.shut_down()
        _dialog.close()
        _dialog.deleteLater()
        _dialog = None


action = QAction("Background Sounds...", mw)
qconnect(action.triggered, show_mixer)
mw.form.menuTools.addAction(action)
gui_hooks.profile_will_close.append(shut_down)
