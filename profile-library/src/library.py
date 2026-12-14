"""Finding notes in another profile's collection and copying them into this one, without Qt,
so it can be tested on its own."""

import html
import os
import re
import tempfile
from dataclasses import dataclass

from anki.collection import (Collection, ExportAnkiPackageOptions, ImportAnkiPackageOptions,
                             ImportAnkiPackageRequest, NoteIdsLimit)
from anki.import_export_pb2 import ImportAnkiPackageUpdateCondition

NOT_NEW = 1 << 40   # sorts notes that are no longer new after every new one


@dataclass
class Row:
    note_id: int
    guid: str
    text: str        # the note's first field, as plain text
    other: str       # its sort field (or second field, if that is the first), as plain text
    deck: str
    position: int    # the note's new-card position in its profile; NOT_NEW once studied
    present: bool    # a note with the same id (guid) is already in this collection


def plain(field):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", "", field)).split())


def collection_path(base, profile):
    return os.path.join(base, profile, "collection.anki2")


def find(source: Collection, query: str, present_guids) -> list:
    """The notes `query` finds in `source`, in new-card order: the order they would be studied in."""
    note_ids = source.find_notes(query)
    rows = []
    for start in range(0, len(note_ids), 500):
        ids = ",".join(str(i) for i in note_ids[start:start + 500])
        for nid, guid, fields, sort, position, did in source.db.all(
                f"select n.id, n.guid, n.flds, n.sfld, min(case when c.type = 0 then c.due else {NOT_NEW} end), "
                f"min(c.did) from notes n join cards c on c.nid = n.id where n.id in ({ids}) group by n.id"):
            parts = fields.split("\x1f") + [""]
            first, other = plain(parts[0]), plain(str(sort))
            if other == first:
                other = plain(parts[1])
            rows.append(Row(nid, guid, first, other,
                            source.decks.name(did), position, guid in present_guids))
    rows.sort(key=lambda r: (r.position, r.note_id))
    return rows


def present_guids(col: Collection) -> set:
    return set(col.db.list("select guid from notes"))


def copy(source: Collection, target: Collection, rows) -> int:
    """Copies the notes of `rows` (in that order) from `source` into `target` as new cards, with their
    media and note type, into decks of the same name. They go after the target's other new cards, in
    the order given. Notes already in `target` are left alone. Returns how many notes were added."""
    rows = [r for r in rows if r.guid not in present_guids(target)]
    if not rows:
        return 0
    handle, package = tempfile.mkstemp(suffix=".apkg")
    os.close(handle)
    try:
        source.export_anki_package(
            out_path=package, limit=NoteIdsLimit([r.note_id for r in rows]),
            options=ExportAnkiPackageOptions(with_scheduling=False, with_deck_configs=False,
                                             with_media=True, legacy=False))
        never = ImportAnkiPackageUpdateCondition.IMPORT_ANKI_PACKAGE_UPDATE_CONDITION_NEVER
        target.import_anki_package(ImportAnkiPackageRequest(
            package_path=package,
            options=ImportAnkiPackageOptions(merge_notetypes=True, update_notes=never,
                                             update_notetypes=never, with_scheduling=False,
                                             with_deck_configs=False)))
    finally:
        os.remove(package)
    # Put them after every other new card, in the order given (all cards of a note share a place).
    rank = {r.guid: i for i, r in enumerate(rows)}
    guids = ",".join("'" + g.replace("'", "''") + "'" for g in rank)
    cards = target.db.all(f"select c.id, n.guid, c.ord from cards c join notes n on c.nid = n.id "
                          f"where n.guid in ({guids}) and c.type = 0")
    cards.sort(key=lambda c: (rank[c[1]], c[2]))
    others = target.db.scalar(f"select max(c.due) from cards c join notes n on c.nid = n.id "
                              f"where c.type = 0 and n.guid not in ({guids})") or 0
    if cards:
        target.sched.reposition_new_cards([c[0] for c in cards], starting_from=others + 1,
                                          step_size=1, randomize=False, shift_existing=False)
    return len({c[1] for c in cards})


def fill_empty(source: Collection, target: Collection) -> int:
    """For notes in both collections (same guid and note type name), fills the target's empty fields
    from the source, e.g. a translation added after the note was copied. Never overwrites text.
    Returns how many notes changed."""
    theirs = {}
    for guid, fields, mid in source.db.all("select guid, flds, mid from notes"):
        theirs[guid] = (fields.split("\x1f"), source.models.get(mid)["name"])
    changed = []
    for nid, guid in target.db.all("select id, guid from notes"):
        if guid not in theirs:
            continue
        values, notetype = theirs[guid]
        note = target.get_note(nid)
        if note.note_type()["name"] != notetype or len(values) != len(note.fields):
            continue
        filled = False
        for i, value in enumerate(values):
            if value.strip() and not note.fields[i].strip():
                note.fields[i] = value
                filled = True
        if filled:
            changed.append(note)
    if changed:
        target.update_notes(changed)
    return len(changed)
