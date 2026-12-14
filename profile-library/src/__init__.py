"""Cards from Other Profiles: search another profile's collection and copy notes from it into this
one, with their media, as new cards in the order they are studied there.

Keep a large deck in a profile that never syncs, and bring it into your synced profile a little
at a time: Tools > Cards from Other Profiles…"""

import os

from aqt import mw
from aqt.operations import CollectionOp, QueryOp
from aqt.qt import (QAbstractItemView, QComboBox, QDialog, QHBoxLayout, QHeaderView, QLabel,
                    QLineEdit, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout,
                    qconnect)
from aqt.utils import showWarning, tooltip

from . import library

MODULE = __name__


def config():
    return mw.addonManager.getConfig(MODULE) or {}


def save(**changes):
    conf = config()
    conf.update(changes)
    mw.addonManager.writeConfig(MODULE, conf)


class LibraryDialog(QDialog):
    def __init__(self):
        super().__init__(mw)
        self.setWindowTitle("Cards from Other Profiles")
        self.resize(820, 560)
        self.source = None          # the other profile's collection, open while this window is
        self.source_name = None
        self.rows = []

        self.profiles = QComboBox()
        others = [p for p in mw.pm.profiles() if p != mw.pm.name]
        self.profiles.addItems(others)
        if config().get("last_profile") in others:
            self.profiles.setCurrentText(config()["last_profile"])
        self.search = QLineEdit(config().get("last_search", ""))
        self.search.setPlaceholderText("Anki search, e.g. deck:名侦探柯南 or 侦探 (empty: every note)")
        go = QPushButton("Search")
        top = QHBoxLayout()
        top.addWidget(QLabel("Profile:"))
        top.addWidget(self.profiles)
        top.addWidget(self.search, 1)
        top.addWidget(go)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["#", "Note", "Meaning", "Deck"])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.verticalHeader().hide()
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)

        self.status = QLabel("")
        self.count = QSpinBox()
        self.count.setRange(1, 100000)
        self.count.setValue(int(config().get("next_count", 50)))
        add_next = QPushButton("Add next")
        add_selected = QPushButton("Add selected")
        bottom = QHBoxLayout()
        bottom.addWidget(self.status, 1)
        bottom.addWidget(add_selected)
        bottom.addWidget(add_next)
        bottom.addWidget(self.count)
        bottom.addWidget(QLabel("not yet here"))

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.table)
        layout.addLayout(bottom)

        qconnect(go.clicked, self.run_search)
        qconnect(self.search.returnPressed, self.run_search)
        qconnect(add_selected.clicked, self.add_selected)
        qconnect(add_next.clicked, self.add_next)
        if not others:
            self.status.setText("There is no other profile. Add one in File > Switch Profile.")
            for w in (go, add_selected, add_next):
                w.setEnabled(False)

    # The other collection is opened only while this window is open, and only if that profile is
    # not the one open in Anki (only one profile is open at a time).
    def open_source(self):
        name = self.profiles.currentText()
        if self.source is not None and self.source_name == name:
            return self.source
        self.close_source()
        path = library.collection_path(mw.pm.base, name)
        if not os.path.exists(path):
            raise RuntimeError(f"No collection found for profile “{name}”.")
        from anki.collection import Collection
        self.source, self.source_name = Collection(path), name
        return self.source

    def close_source(self):
        if self.source is not None:
            self.source.close(downgrade=False)
            self.source = None

    def run_search(self):
        query = self.search.text().strip()
        save(last_profile=self.profiles.currentText(), last_search=query)
        self.status.setText("Searching…")

        def find(col):
            return library.find(self.open_source(), query, library.present_guids(col))

        def show(rows):
            self.rows = rows
            self.fill()

        def failed(error):
            self.status.setText("")
            showWarning(str(error), parent=self)

        QueryOp(parent=self, op=find, success=show).failure(failed).run_in_background()

    def fill(self):
        self.table.setRowCount(len(self.rows))
        for i, row in enumerate(self.rows):
            values = [str(i + 1), ("✓ " if row.present else "") + row.text, row.other, row.deck]
            for column, value in enumerate(values):
                self.table.setItem(i, column, QTableWidgetItem(value))
        self.table.resizeColumnToContents(0)
        here = sum(r.present for r in self.rows)
        self.status.setText(f"{len(self.rows)} notes, {here} already in this profile (✓), "
                            "in the order they are studied there")

    def add_selected(self):
        chosen = sorted({index.row() for index in self.table.selectionModel().selectedRows()})
        self.add([self.rows[i] for i in chosen])

    def add_next(self):
        save(next_count=self.count.value())
        self.add([r for r in self.rows if not r.present][:self.count.value()])

    def add(self, rows):
        rows = [r for r in rows if not r.present]
        if not rows:
            tooltip("Nothing to add: those notes are already in this profile.", parent=self)
            return
        source = self.open_source()
        result = {}

        def copy(col):
            result["added"] = library.copy(source, col, rows)
            result["filled"] = library.fill_empty(source, col)
            from anki.collection import OpChanges
            return OpChanges(card=True, note=True, deck=True, notetype=True, study_queues=True,
                             browser_table=True)

        def done(_):
            filled = f"; filled in {result['filled']} earlier ones" if result.get("filled") else ""
            tooltip(f"Added {result.get('added', 0)} notes from {self.source_name}{filled}.", parent=self)
            self.run_search()

        CollectionOp(parent=self, op=copy).success(done).failure(
            lambda e: showWarning(str(e), parent=self)).run_in_background()

    def reject(self):
        self.close_source()
        super().reject()


def show_dialog():
    LibraryDialog().exec()


action = mw.form.menuTools.addAction("Cards from Other Profiles…")
qconnect(action.triggered, show_dialog)
