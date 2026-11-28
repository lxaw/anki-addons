"""Calm Background: a looping video behind Anki's main screens. Tools > Calm Background."""

import json
import os
import shutil
from urllib.parse import quote

from aqt import gui_hooks, mw
from aqt.deckbrowser import DeckBrowser
from aqt.overview import Overview
from aqt.qt import (
    QAction,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    Qt,
    QVBoxLayout,
    qconnect,
)
from aqt.reviewer import Reviewer
from aqt.utils import showWarning

TITLE = "Calm Background"
DEFAULTS = {"video": "videos/ocean.webm", "background_opacity": 65}
BUILT_IN = (
    ("videos/ocean.webm", "Ocean waves"),
    ("videos/plains.webm", "Plains at sunset"),
    ("videos/meadow.webm", "Meadow"),
    ("videos/stars.webm", "Starry night"),
)
ADDON_DIR = os.path.dirname(__file__)
# Anki keeps user_files/ when an add-on is updated.
USER_DIR = os.path.join(ADDON_DIR, "user_files")

with open(os.path.join(ADDON_DIR, "background.js"), encoding="utf-8") as _file:
    SCRIPT = _file.read()


def load_settings():
    return dict(DEFAULTS, **(mw.addonManager.getConfig(__name__) or {}))


def video_url(video):
    """The address Anki serves a video at, or "" if it is off or missing."""
    if not video or not os.path.isfile(os.path.join(ADDON_DIR, video)):
        return ""
    folder = mw.addonManager.addonFromModule(__name__)
    return "/_addons/{}/{}".format(folder, quote(video))


def page_script():
    settings = load_settings()
    values = {
        "src": video_url(settings["video"]),
        "opacity": settings["background_opacity"] / 100,
    }
    return "{}\nwindow.calmBackground.apply({});".format(SCRIPT, json.dumps(values))


def on_will_set_content(web_content, context):
    # Deck list, deck overview and the reviewer. Toolbars and editors are skipped.
    if isinstance(context, (DeckBrowser, Overview, Reviewer)):
        web_content.body += "<script>{}</script>".format(page_script())


def on_page_styled(webview):
    # The "Congratulations" screen is built differently and needs its own hook.
    if webview is mw.web and mw.state == "overview":
        webview.eval(page_script())


def update_current_page():
    if mw.state in ("deckBrowser", "overview", "review"):
        mw.web.eval(page_script())


def user_videos():
    if not os.path.isdir(USER_DIR):
        return []
    return [
        ("user_files/" + name, os.path.splitext(name)[0])
        for name in sorted(os.listdir(USER_DIR))
        if name.endswith(".webm")
    ]


def import_video(path):
    """Copy a video into user_files/ without overwriting. Returns its setting."""
    os.makedirs(USER_DIR, exist_ok=True)
    stem = os.path.splitext(os.path.basename(path))[0]
    name, number = stem + ".webm", 1
    while os.path.exists(os.path.join(USER_DIR, name)):
        number += 1
        name = "{} {}.webm".format(stem, number)
    shutil.copyfile(path, os.path.join(USER_DIR, name))
    return "user_files/" + name


class BackgroundDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        self.setMinimumWidth(380)
        settings = load_settings()

        self.videos = QComboBox()
        self._fill_videos(settings["video"])

        self.opacity = QSlider(Qt.Orientation.Horizontal)
        self.opacity.setRange(0, 100)
        self.opacity.setValue(int(settings["background_opacity"]))
        percent = QLabel("{}%".format(self.opacity.value()))
        percent.setMinimumWidth(40)
        qconnect(self.opacity.valueChanged, lambda v: percent.setText("{}%".format(v)))
        slider_row = QHBoxLayout()
        slider_row.addWidget(self.opacity)
        slider_row.addWidget(percent)

        form = QFormLayout()
        form.addRow("Video", self.videos)
        form.addRow("Background opacity", slider_row)

        hint = QLabel("Lower the opacity to see more of the video.")
        add_button = QPushButton("Add your own video (WebM)...")
        add_button.setAutoDefault(False)
        qconnect(add_button.clicked, self.choose_video)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(hint)
        layout.addWidget(add_button)

        qconnect(self.videos.currentIndexChanged, self.save)
        qconnect(self.opacity.valueChanged, self.save)

    def _fill_videos(self, selected):
        self.videos.clear()
        self.videos.addItem("Off", "")
        for video, label in list(BUILT_IN) + user_videos():
            self.videos.addItem(label, video)
        self.videos.setCurrentIndex(max(0, self.videos.findData(selected)))

    def save(self, *_):
        """Store the choice and show it straight away."""
        mw.addonManager.writeConfig(
            __name__,
            {
                "video": self.videos.currentData(),
                "background_opacity": self.opacity.value(),
            },
        )
        update_current_page()

    def choose_video(self):
        path, _filter = QFileDialog.getOpenFileName(
            self, "Choose a video", os.path.expanduser("~"), "WebM video (*.webm)"
        )
        if path:
            self.add_video(path)

    def add_video(self, path):
        try:
            video = import_video(path)
        except OSError as error:
            showWarning("Couldn't copy the video:\n{}".format(error), title=TITLE)
            return
        self.videos.blockSignals(True)
        self._fill_videos(video)
        self.videos.blockSignals(False)
        self.save()


_dialog = None


def show_dialog():
    global _dialog
    if _dialog is None:
        _dialog = BackgroundDialog(mw)
    _dialog.show()
    _dialog.raise_()
    _dialog.activateWindow()


def shut_down():
    global _dialog
    if _dialog is not None:
        _dialog.close()
        _dialog.deleteLater()
        _dialog = None


mw.addonManager.setWebExports(__name__, r"(videos|user_files)/[^/]+\.webm")
gui_hooks.webview_will_set_content.append(on_will_set_content)
gui_hooks.webview_did_inject_style_into_page.append(on_page_styled)
gui_hooks.profile_will_close.append(shut_down)

action = QAction("Calm Background...", mw)
qconnect(action.triggered, show_dialog)
mw.form.menuTools.addAction(action)
