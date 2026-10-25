"""Macro management for the Integer Loom window.

Owns the macro store UI: the insert combo, the macros menu rows, and the
store/remove/edit operations. Macros are named filters stored in
macros live in engine/data/macros/macros.json and are callable as name() in the rule field.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QGroupBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from app.ui.theme import UI_BUTTON_H


class MacroManager:
    """Manage the macro store UI and operations.

    One instance per window. Holds the macro rows layout and the insert
    combo; delegates status reporting and rule-field edits back to the
    window.
    """

    def __init__(self, window):
        self.window = window
        self._mac_layout = None
        self._mac_rows = {}
        self.macro_insert_combo = None

    @property
    def engine(self):
        """The window's engine, read live -- see SidebarManager.engine.        """
        return self.window.engine

    def on_store_macro(self):
        """Keep the rule in the field as a named filter, usable at once.

        Written to engine/data/macros/macros.json and registered in the same call, so
        `name()` works in the field the moment this returns -- no restart and no
        reload, which is the whole point of having a store rather than a
        constant.

        Every refusal is a message naming the reason, because define_macro
        refuses four different things (a reserved name, an engine macro, a body
        that is not an expression, a body calling something unknown) and a
        silent no would leave the user with a button that did nothing.
        """
        name = self.window.macro_name_edit.text().strip()
        body = self.window.rule_edit.text().strip()
        if not name:
            self.window._set_rule_status("give the filter a name first", False)
            return
        if not body:
            self.window._set_rule_status("there is no rule to store", False)
            return
        try:
            self.engine.define_macro(name, body)
        except ValueError as exc:
            self.window._set_rule_status(str(exc), False)
            return
        try:
            self.engine.save_macros()
        except OSError as exc:
            self.window._set_rule_status(
                "%s() works now, but macros.json was not written: %s"
                % (name, exc), True)
            return
        self.window.macro_name_edit.clear()
        self.window._set_rule_status("stored %s()" % name, True)
        self.populate_macro_insert()

    def on_insert_macro(self, index):
        """Write a macro call -- name() -- into the rule field.

        `insert`, not `setText`: it deletes any selection first, so picking a
        name with text highlighted replaces it, and otherwise lands at the
        cursor. The combo snaps back to its placeholder so the same name can be
        picked twice in a row; `activated` is used rather than
        currentIndexChanged, so that reset cannot re-enter here.
        """
        name = self.macro_insert_combo.itemData(index)
        if name is None:
            return
        self.window.rule_edit.insert("%s()" % name)
        self.window.rule_edit.setFocus()
        self.macro_insert_combo.setCurrentIndex(0)

    def populate_macro_insert(self):
        """Refill the insert combo from the live registry.

        Called at build time and again after every store and remove, so the
        list never offers a name that was just deleted or misses one just
        stored. The first entry is a placeholder that carries no name.
        """
        combo = self.macro_insert_combo
        combo.clear()
        combo.addItem("insert\u2026", None)
        for name in self.engine.macro_names():
            combo.addItem(name, name)
        combo.setCurrentIndex(0)

    def build_macros_box(self):
        """Build the Macros group box with its row layout."""
        box = QGroupBox("Macros")
        box.setToolTip(
            "Named filters. Store the rule in the field under the name beside "
            "it with +, and it is callable as name() at once.\n\n"
            "The engine's own are listed too and cannot be edited or removed.")
        lay = QVBoxLayout(box)
        hint = QLabel(
            "edit loads a custom one back into the field; remove drops it from "
            "the store. The engine's own are listed dimmed.")
        hint.setObjectName("macroHint")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        self._mac_layout = QVBoxLayout()
        lay.addLayout(self._mac_layout)
        self._mac_rows = {}
        return box

    def populate_macros(self):
        """Rebuild the rows from the engine's live registry. Never raises."""
        for row in list(self._mac_rows.values()):
            self.window._destroy_row(self._mac_layout, row["row"])
        self._mac_rows = {}
        fm = QFontMetrics(self.window.font())
        for name in self.engine.macro_names():
            body = self.engine.macro_body(name) or ""
            default = self.engine.macro_is_default(name)
            text = "%s() = %s" % (name, body)
            row = QHBoxLayout()
            label = QLabel(fm.elidedText(text, Qt.ElideRight, 300))
            label.setObjectName("macroRowLbl")
            label.setProperty("macMuted", bool(default))
            label.setToolTip(text)
            row.addWidget(label, 1)
            if not default:
                edit = QPushButton("edit")
                edit.setFixedHeight(UI_BUTTON_H)
                edit.setToolTip("load %s() into the rule field" % name)
                edit.clicked.connect(lambda _=False, n=name: self._edit_macro(n))
                rm = QPushButton("✕")
                rm.setFixedSize(UI_BUTTON_H, UI_BUTTON_H)
                rm.setToolTip("remove %s() from the store" % name)
                rm.clicked.connect(lambda _=False, n=name: self._remove_macro(n))
                row.addWidget(edit)
                row.addWidget(rm)
            else:
                edit = rm = None
            self._mac_layout.addLayout(row)
            self._mac_rows[name] = {
                "row": row, "label": label, "edit": edit, "rm": rm}

    def _edit_macro(self, name):
        """Load a custom macro's body back into the field, ready to change."""
        self.window._close_popover()
        self.window.macro_name_edit.setText(name)
        self.window.rule_edit.setText(self.engine.macro_body(name) or "")
        self.window.rule_edit.setFocus()
        self.window._set_rule_status("editing %s()" % name, True)

    def _remove_macro(self, name):
        """Drop a custom macro from the registry and from macros.json."""
        from PySide6.QtWidgets import QMessageBox
        ans = QMessageBox.question(self.window, "Remove macro",
            "Are you sure? Deletion is irreversible.\n\nRemove %s()?" % name,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ans != QMessageBox.Yes:
            return False
        try:
            self.engine.remove_macro(name)
            self.engine.save_macros()
        except (ValueError, OSError) as exc:
            self.window._set_rule_status(str(exc), False)
            return False
        self.populate_macros()
        self.window._refresh_focus()
        self.window._set_rule_status("removed %s()" % name, True)
        self.populate_macro_insert()
        return True