"""Sidebar data management for the Integer Loom window.

Owns the catalog (series files), datasets, carriers, and series sections of
the sidebar. Each section has its own folder scan, row list, and status
line. Loading a carrier swaps the engine and carries the filter state
across via `window.rebind`.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from app.ui.theme import UI_BUTTON_H, qcolor


class SidebarManager:
    """Manage the three sidebar data sections: series, datasets, carriers.

    One instance per window. Holds the row dictionaries, status labels, and
    folder references for each section. The window provides the engine,
    canvas, and rebind callback.
    """

    def __init__(self, window):
        self.window = window

        # Series section
        self.catalog_rows = {}
        self.catalog_dyn = None
        self.catalog_status = None
        self.series_rows = {}
        self.series_dyn = None
        self.series_status = None
        self.series_text = None
        self.series_name = None
        self.base_label = None

        # Computed fields
        self.field_rows = {}
        self.field_dyn = None

        # Datasets section
        self.dat_rows = {}
        self._dat_layout = None
        self.dat_status = None
        self.dat_dir = None

        # Carrier section
        self.car_status = None
        self.car_current = None
        self._loading = False
        self._busy_label = None

    @property
    def engine(self):
        """The window's engine, read live.

        The engine is replaced on a carrier switch (rebind), so caching it
        would write to an orphan while the bar showed a stale row and count.
        """
        return self.window.engine

    # ---- catalog (series files on disk) ------------------------------------

    def _rebuild_rows(self, rows_attr, layout):
        """Empty a list section's rows, ready to be filled again.

        Four sections did this by hand -- catalog, datasets, carriers, computed
        fields -- differing only in the names of three things, which is four
        chances to forget a step. `_destroy_row` is still what actually frees a
        widget; this only tears the section down as one.

        Returns the fresh, empty map, so a caller can both clear and re-bind in
        one line.
        """
        rows = getattr(self, rows_attr)
        for entry in rows.values():
            self.window._destroy_row(layout, entry["row"])
        rows = {}
        setattr(self, rows_attr, rows)
        return rows

    def read_catalog(self):
        """Rescan engine/data/series/ and rebuild the catalog list."""
        from app.data.series_store import catalog, SERIES_DIR
        self._rebuild_rows("catalog_rows", self.catalog_dyn)
        try:
            rows = catalog()
        except Exception as exc:
            self.catalog_status.setText("Could not read the folder: %s" % exc)
            return 0
        loaded = 0
        for r in rows:
            self._add_catalog_row(r)
            if r["name"] in self.engine.series:
                loaded += 1
        try:
            shown = SERIES_DIR
        except Exception:
            shown = "engine/data/series"
        if rows:
            self.catalog_status.setText(
                "%d set(s) in the folder, %d loaded." % (len(rows), loaded))
        else:
            self.catalog_status.setText(
                "Nothing in %s yet. Drop a .txt of whitespace- or "
                "comma-separated integers in, then press Read folder." % shown)
        return len(rows)

    def _add_catalog_row(self, r):
        # Keyed by filename, not by display name: "a b.txt" and "a-b.txt" both
        # display as "a-b", and two rows sharing a key would silently drop one.
        name = r["name"]
        key = r["file"]
        if key in self.catalog_rows:
            return
        row = QHBoxLayout()
        is_loaded = name in self.engine.series
        if r["missing_file"]:
            badge, tip = "missing", "listed in the manifest, but the file is gone"
        elif is_loaded:
            badge, tip = "loaded", "already in the engine"
        elif r["in_manifest"]:
            badge, tip = "saved", "written by this tool"
        else:
            badge, tip = "on disk", "found in the folder; not in the manifest"
        info = QLabel("%d  %s" % (r["count"], badge))
        info.setObjectName("dimInfo")
        info.setToolTip(tip)
        info.setFixedWidth(96)
        pick = QPushButton("Load")
        pick.setFixedWidth(48)
        pick.setEnabled(not is_loaded and not r["missing_file"])
        pick.clicked.connect(lambda _=False, n=name: self._load_catalog_entry(n))
        rm = QPushButton("\u2715")
        rm.setFixedSize(UI_BUTTON_H, UI_BUTTON_H)
        rm.setToolTip("Delete %s from the folder" % r["file"])
        rm.clicked.connect(
            lambda _=False, n=name, f=r["file"]: self._delete_catalog_entry(n, f))
        cbox = QCheckBox(name)
        cbox.setEnabled(False)
        cbox.setToolTip("load it to toggle it")
        row.addWidget(cbox, 1)
        row.addWidget(info)
        row.addWidget(pick)
        row.addWidget(rm)
        self.catalog_dyn.addLayout(row)
        self.catalog_rows[key] = {
            "row": row, "cbox": cbox, "info": info, "pick": pick, "rm": rm,
            "name": name}

    def _load_catalog_entry(self, name):
        from app.data.series_store import catalog, read_integers
        for r in catalog():
            if r["name"] != name:
                continue
            if r["path"] is None:
                self.catalog_status.setText("%s: the file is missing." % name)
                return False
            vals = read_integers(r["path"])
            if not vals:
                self.catalog_status.setText(
                    "%s: no integers >= 2 in it." % r["file"])
                return False
            try:
                self.window._add_series(name=name, values=vals)
            except Exception as exc:
                self.catalog_status.setText("%s: %s" % (name, exc))
                return False
            self.read_catalog()
            return True
        return False

    def _delete_catalog_entry(self, name, filename):
        from app.data.series_store import SERIES_DIR
        was_loaded = name in self.engine.series
        answer = QMessageBox.question(
            self.window, "Delete set",
            "Delete %s from the folder?%s\n\nThis removes the file. It cannot "
            "be undone."
            % (filename,
               ("\n\nIt is in the engine now, and will leave it too."
                if was_loaded else "")),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer != QMessageBox.Yes:
            return False
        # The engine first, through the path that already knows how to drop a
        # series and rebuild its row. Deleting only the file left the set live:
        # it went on filtering and drawing, and the manifest went on naming a
        # file that was no longer there.
        #
        # This also covers the file. save_series rewrites the manifest, and
        # save() removes the files it owned but no longer names -- so a
        # manifest-owned file goes here, and the unlink below is the safety
        # net for a file dropped into the folder by hand.
        if was_loaded:
            self._remove_series(name, confirm=False)
        path = SERIES_DIR / filename
        try:
            if path.exists():
                path.unlink()
        except Exception as exc:
            self.catalog_status.setText("Could not delete %s: %s" % (filename, exc))
            return False
        self.read_catalog()
        self.catalog_status.setText(
            "%s deleted%s" % (filename, " and dropped from the engine"
                              if was_loaded else ""))
        return True

    # ---- datasets section --------------------------------------------------

    def build_datasets_section(self, host):
        """The datasets section: Read folder and a checkbox per file."""
        from app.data.dataset_loader import DATASETS_DIR

        row = QHBoxLayout()
        read = QPushButton("Read folder")
        read.setToolTip(
            "Rescan engine/data/datasets/ for .csv files. A file needs `n` and at "
            "least one field of your own; it is matched to the carrier by n, "
            "and an n the carrier does not carry is left out rather than "
            "computed. Nothing is loaded by this.")
        read.clicked.connect(self.read_datasets)
        row.addWidget(read)
        gen = QPushButton("Regenerate")
        gen.setToolTip("Regenerate all generated and materialized datasets.")

        def _regen():
            from app.data import dataset_generators as dg
            ans = QMessageBox.question(self.window, "Regenerate datasets",
                "Regenerate all generated and materialized datasets for the "
                "total carrier size?\n\nThis may be expensive.",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if ans != QMessageBox.Yes:
                return
            res = dg.regenerate_everything()
            ok = sum(1 for r in res if r.get("ok") and not r.get("skipped"))
            bad = [r.get("name") for r in res if not r.get("ok")]
            self.dat_status.setText(
                "Regenerated %d dataset(s)." % ok
                + (" Failed: %s" % ", ".join(bad) if bad else ""))
            self.read_datasets()
        gen.clicked.connect(_regen)
        row.addWidget(gen)
        row.addStretch(1)
        self._dat_layout = QVBoxLayout()
        host.layout().addLayout(row)
        host.layout().addLayout(self._dat_layout)
        self.dat_rows = {}
        self.dat_status = QLabel("")
        self.dat_status.setObjectName("datStatus")
        self.dat_status.setWordWrap(True)
        host.layout().addWidget(self.dat_status)
        self.dat_dir = DATASETS_DIR
        self._new_field_row(host)
        self.read_datasets()

    def _new_field_row(self, host):
        """A name + expression row and the two ways to persist a field.

        The engine already speaks the rule language over the carrier's columns,
        so a formula can become a column: `Add field` keeps it as a computed
        field (re-derived on the next carrier), `Materialize` writes it to
        engine/data/datasets/ so it is a file like any other.
        """
        name_row = QHBoxLayout()
        self.field_name = QLineEdit()
        self.field_name.setPlaceholderText("field name")
        self.field_expr = QLineEdit()
        self.field_expr.setPlaceholderText("expression, e.g. K / Omega")
        name_row.addWidget(self.field_name, 1)
        name_row.addWidget(self.field_expr, 2)
        host.layout().addLayout(name_row)
        btn_row = QHBoxLayout()
        add = QPushButton("Add field")
        add.setToolTip(
            "Register the expression as a computed column the rule and the "
            "axis/colour pickers may use. Saved in settings.json and re-derived "
            "whenever a carrier is loaded.")
        add.clicked.connect(self._add_computed_field)
        mat = QPushButton("Materialize")
        mat.setToolTip(
            "Write the expression to engine/data/datasets/<name>.csv, so it is "
            "a dataset file like any other.")
        mat.clicked.connect(self._materialize_field)
        btn_row.addWidget(add)
        btn_row.addWidget(mat)
        btn_row.addStretch(1)
        host.layout().addLayout(btn_row)

        # What is registered, and a way out. `Add field` could register and
        # nothing in the UI could unregister: remove_computed existed and had no
        # caller outside the test suite, so a computed field was permanent --
        # and persisted, so it came back on the next launch. A list rather than
        # a "remove the one in the box" button, because otherwise there is no
        # way to see what is registered in the first place.
        self.field_rows = {}
        self.field_dyn = QVBoxLayout()
        host.layout().addLayout(self.field_dyn)
        self.refresh_computed_rows()

    def refresh_computed_rows(self):
        """Rebuild the list of computed fields from the engine."""
        self._rebuild_rows("field_rows", self.field_dyn)
        for name in self.engine.computed_field_names():
            row = QHBoxLayout()
            label = QLabel(name)
            label.setToolTip("%s\n\n%s" % (name, self.engine.computed_exprs.get(name, "")))
            row.addWidget(label, 1)
            rm = QPushButton("✕")
            rm.setFixedSize(UI_BUTTON_H, UI_BUTTON_H)
            rm.setToolTip("Forget the computed field %r" % name)
            rm.clicked.connect(
                lambda _=False, n=name: self._remove_computed_field(n))
            row.addWidget(rm)
            self.field_dyn.addLayout(row)
            self.field_rows[name] = {"row": row, "rm": rm, "label": label}

    def _remove_computed_field(self, name):
        """Drop a computed field and everything that referenced it."""
        from PySide6.QtWidgets import QMessageBox
        ans = QMessageBox.question(self.window, "Remove computed field",
            "Are you sure? Deletion is irreversible.\n\nRemove %r?" % name,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ans != QMessageBox.Yes:
            return False
        from app.data.settings_store import PersistError
        try:
            if not self.engine.remove_computed(name):
                self.dat_status.setText("no computed field named %r." % name)
                return False
            note = " It is gone from settings.json."
        except PersistError:
            # The field is gone from the engine either way; only the write
            # failed, and it will be back on the next launch unless told.
            note = (" It is gone from this session only -- settings.json "
                    "still lists it.")
        self.refresh_computed_rows()
        self.dat_status.setText("field %r dropped.%s" % (name, note))
        self.window._sync_field_combos()
        self.window._sync_preset_controls()
        self.window._refresh_focus()
        return True

    def _add_computed_field(self):
        name = self.field_name.text().strip()
        expr = self.field_expr.text().strip()
        try:
            self.engine.register_computed(name, expr)
        except ValueError as exc:
            # Refused: nothing was added.
            self.dat_status.setText(str(exc))
            return
        except Exception as exc:
            # Added in memory; the write to settings.json is what failed.
            self.refresh_computed_rows()
            self.dat_status.setText(
                "field %r added to this session only, NOT saved: %s"
                % (name, exc))
            self.window._sync_field_combos()
            self.window._sync_preset_controls()
            self.window._refresh_focus()
            return
        self.refresh_computed_rows()
        self.dat_status.setText("field %r added (computed, persisted)." % name)
        self.window._sync_field_combos()
        self.window._sync_preset_controls()
        self.window._refresh_focus()

    def _materialize_field(self):
        from app.data.dataset_materializer import materialize
        name = self.field_name.text().strip()
        expr = self.field_expr.text().strip()
        try:
            path = materialize(self.engine, name, expr,
                               directory=self.dat_dir, overwrite=True)
        except Exception as exc:
            self.dat_status.setText(str(exc))
            return
        self.read_datasets()
        self.dat_status.setText("wrote %s; tick it to apply." % path.name)

    def read_datasets(self):
        """Rescan the datasets folder and rebuild the checkbox rows."""
        from app.data.dataset_loader import list_datasets
        self._rebuild_rows("dat_rows", self._dat_layout)
        try:
            found = list_datasets(self.dat_dir, carrier_size=self.engine.n_max)
        except Exception as exc:
            self.dat_status.setText("Could not read the folder: %s" % exc)
            return 0
        applied = set(self.engine.dataset_names())
        try:
            from app.data import dataset_manifest
            manifest = dataset_manifest.load_manifest()
            known = manifest.setdefault("datasets", {})
            added = [i["name"] for i in found if i["name"] not in known]
            for name in added:
                known[name] = {"type": "file", "name": name}
            if added:
                dataset_manifest.save_manifest(manifest)
        except Exception:
            pass
        for info in found:
            self._add_dataset_row(info, info["name"] in applied)
        if not found:
            self.dat_status.setText(
                "No .csv in engine/data/datasets/ usable up to n<=%d. "
                "A file is `n` plus one or more fields of your own; each row is "
                "matched to the carrier by n." % self.engine.n_max)
        else:
            self.dat_status.setText(
                "%d file(s), %d applied." % (len(found), len(applied)))
        return len(found)

    def _add_dataset_row(self, info, applied):
        name = info["name"]
        if name in self.dat_rows:
            return
        row = QHBoxLayout()
        fields = ", ".join(info["columns"])
        label = name if info["ok"] else "%s   not usable" % name
        cbox = QCheckBox(label)
        try:
            from app.data import dataset_manifest
            entry = dataset_manifest.get_entry(name) or {}
        except Exception:
            entry = {}
        origin = ("formula: %s" % entry["expr"]
                  if entry.get("expr") else "origin: %s" % entry.get("type", "unknown"))
        cbox.setToolTip(info["reason"] or (
            "%s\nfields: %s\n%s\n\neach row is matched to the carrier by n"
            % (info["path"], fields or "none", origin)))
        cbox.setEnabled(bool(info["ok"]))
        cbox.setChecked(bool(applied) and bool(info["ok"]))
        cbox.toggled.connect(
            lambda on, p=info["path"]: self._toggle_dataset(p, on))
        row.addWidget(cbox, 1)
        rm = QPushButton("✕")
        rm.setFixedSize(UI_BUTTON_H, UI_BUTTON_H)
        rm.setToolTip("Delete this dataset from disk")
        rm.clicked.connect(lambda _=False, p=info["path"]: self._delete_dataset(p))
        row.addWidget(rm)
        self._dat_layout.addLayout(row)
        self.dat_rows[name] = {"row": row, "cbox": cbox, "info": info, "rm": rm}


    def _delete_dataset(self, path):
        from PySide6.QtWidgets import QMessageBox
        p = Path(path)
        name = p.stem
        answer = QMessageBox.question(
            self.window, "Delete dataset",
            "Are you sure? Deletion is irreversible.\n\nDelete %s from disk?"
            % p.name,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer != QMessageBox.Yes:
            return False
        if name in self.engine.dataset_names():
            try:
                self.engine.remove_dataset(name)
            except Exception:
                pass
        try:
            if p.exists():
                p.unlink()
        except Exception as exc:
            self.dat_status.setText("Could not delete %s: %s" % (p.name, exc))
            return False
        try:
            from app.data import dataset_manifest
            dataset_manifest.remove_dataset(name)
        except Exception:
            pass
        if name in self.dat_rows:
            try:
                self.window._destroy_row(self._dat_layout, self.dat_rows[name]["row"])
            except Exception:
                pass
            self.dat_rows.pop(name, None)
        self.window._sync_field_combos()
        self.window._sync_preset_controls()
        self.window._refresh_focus()
        self.dat_status.setText("%s deleted." % p.name)
        return True

    def _toggle_dataset(self, path, on):
        """Apply or drop a dataset, and say what the alignment cost."""
        from app.data.dataset_loader import load_dataset, DatasetError

        name = Path(path).stem
        try:
            if on:
                res = load_dataset(path, carrier_n=self.engine.n,
                                   reserved=self.engine.reserved_rule_names())
                self.engine.set_dataset_columns(name, res["n"], res["columns"])
                dropped = len(res["skipped"])
                self.dat_status.setText(
                    "%s: %d field(s), %d value(s) placed%s"
                    % (name, res["n_fields"], len(res["placed"]),
                       "" if not dropped else
                       ", %d n not in the carrier and left out" % dropped))
            else:
                self.engine.remove_dataset(name)
                self.dat_status.setText("%s dropped." % name)
        except DatasetError as exc:
            self.dat_rows[name]["cbox"].blockSignals(True)
            self.dat_rows[name]["cbox"].setChecked(False)
            self.dat_rows[name]["cbox"].blockSignals(False)
            self.dat_status.setText(str(exc))
            return
        self.window._sync_field_combos()
        self.window._sync_preset_controls()
        self.window._refresh_focus()

    # ---- carrier section ---------------------------------------------------

    def set_carrier_label(self, path=None):
        n_rows = len(self.engine.n)
        label = "Open: %s" % (path or self.window.carrier_path or "carrier")
        self.car_current.setText("%s\n%d rows loaded, n up to %d"
                                 % (label, n_rows, self.engine.n_max))

    def _reload_engine(self, total=None, loaded=None):
        """Load the one carrier, sliced to `loaded`; no files are recreated."""
        from app.data.dataset_loader import (
            load_carrier, carrier_path, configured_total_carrier_size,
            configured_loaded_carrier_size)
        if self._loading:
            self.car_status.setText("Already loading a carrier.")
            return False
        total = int(total or configured_total_carrier_size())
        loaded = min(int(loaded or configured_loaded_carrier_size()), total)
        self._loading = True
        self.car_status.setText("Loading carrier ...")
        self._set_busy(True)
        QApplication.processEvents()
        try:
            data = load_carrier(size=total, limit=loaded)
            from app.core.filter_engine import FilterEngine
            engine = FilterEngine(data)
            self.window.rebind(engine)
            self.window.carrier_path = str(carrier_path(total))
        except Exception as exc:
            self.car_status.setText("Could not load carrier: %s" % exc)
            return False
        finally:
            self._loading = False
            self._set_busy(False)
        self.set_carrier_label(self.window.carrier_path)
        self.read_datasets()
        self.car_status.setText(
            "Loaded n<=%d of the total n<=%d." % (self.engine.n_max, total))
        return True

    def apply_loaded_size(self, size):
        """Save the loaded size and re-ingest; the carrier file is untouched."""
        from app.data import settings_store
        s = settings_store.load_settings()
        total = int(s["total_carrier_size"])
        size = min(max(1_000, int(size)), total)
        s["loaded_carrier_size"] = size
        saved = True
        try:
            settings_store.save_settings(s)
        except Exception:
            saved = False
        ok = self._reload_engine(total=total, loaded=size)
        if ok and not saved:
            self.car_status.setText(
                "Loaded n<=%d, but the size was not saved." % size)
        return ok

    def apply_total_size(self, size):
        """Save the total, regenerate everything, then load the configured slice."""
        from app.data import settings_store, dataset_generators
        from app.data.dataset_loader import ensure_carrier
        size = max(1_000, int(size))
        s = settings_store.load_settings()
        loaded = min(int(s["loaded_carrier_size"]), size)
        s["total_carrier_size"] = size
        s["loaded_carrier_size"] = loaded
        saved = True
        try:
            settings_store.save_settings(s)
        except Exception as exc:
            saved = False
            self.car_status.setText("Total size not saved: %s" % exc)
        self.car_status.setText("Generating carrier n<=%d ..." % size)
        self._set_busy(True)
        QApplication.processEvents()
        try:
            ensure_carrier(size, force=True)
            self.car_status.setText("Regenerating datasets at n<=%d ..." % size)
            QApplication.processEvents()
            res = dataset_generators.regenerate_everything(size)
            bad = [r.get("name") for r in res if not r.get("ok")]
        except Exception as exc:
            self.car_status.setText("Could not regenerate: %s" % exc)
            return False
        finally:
            self._set_busy(False)
        ok = self._reload_engine(total=size, loaded=loaded)
        if ok:
            note = " Failed: %s" % ", ".join(bad) if bad else ""
            if not saved:
                note += " The total size was not saved."
            self.car_status.setText(
                "Regenerated everything at n<=%d; loaded n<=%d.%s"
                % (size, loaded, note))
        return ok

    def _set_busy(self, on):
        """A visible, non-blocking busy state for a load that takes seconds."""
        if on:
            if self._busy_label is None:
                lab = QLabel("Loading carrier…", self.window)
                lab.setObjectName("busyOverlay")
                lab.setAlignment(Qt.AlignCenter)
                self._busy_label = lab
            self._busy_label.resize(220, 40)
            parent = self.window.canvas.native
            self._busy_label.setParent(parent)
            self._busy_label.move(max(0, parent.width() // 2 - 110),
                                  max(0, parent.height() // 2 - 20))
            self._busy_label.raise_()
            self._busy_label.show()
        elif self._busy_label is not None:
            self._busy_label.hide()

    # ---- series section ----------------------------------------------------

    def add_series_row(self, name):
        if name in self.series_rows:
            return
        row = QHBoxLayout()
        btn = QPushButton("■")
        btn.setObjectName("seriesSwatch")
        btn.setFixedSize(26, UI_BUTTON_H)
        self._paint_swatch(btn, name)
        btn.clicked.connect(lambda _=False, n=name: self._pick_series_color(n))
        cbox = QCheckBox(name)
        cbox.setChecked(self.engine.series_visible.get(name, True))
        cbox.toggled.connect(lambda on, n=name: self._toggle_series(n, on))
        count = QLabel("%d" % int(self.engine.series[name].size))
        count.setObjectName("dimInfo")
        count.setFixedWidth(48)
        rm = QPushButton("\u2715")
        rm.setFixedSize(UI_BUTTON_H, UI_BUTTON_H)
        rm.clicked.connect(lambda _=False, n=name: self._remove_series(n))
        row.addWidget(btn)
        row.addWidget(cbox, 1)
        row.addWidget(count)
        row.addWidget(rm)
        self.series_dyn.addLayout(row)
        self.series_rows[name] = {"row": row, "btn": btn, "cbox": cbox,
                                  "count": count, "rm": rm}

    def add_series(self, name=None, values=None, label=None):
        name = str(name or (self.series_name.text() if self.series_name else "") or "").strip()
        if not name:
            self.series_status.setText("Enter a series name first.")
            return False
        if values is None:
            values, ignored = self.window._parse_ints(self.series_text.toPlainText())
        else:
            ignored = 0
        if not values:
            self.series_status.setText(
                "No integers parsed (%d ignored)." % ignored
            )
            return False
        try:
            in_carrier, clipped = self.engine.add_series(name, values)
        except Exception as exc:
            self.series_status.setText("Add failed: %s" % exc)
            return False
        if self.series_text:
            self.series_text.clear()
        if self.series_name:
            self.series_name.clear()
        self.add_series_row(name)
        self.window._refresh_bounds()
        self.series_status.setText(
            "%s: %d member(s) in carrier, %d clipped. Toggleable layer; "
            "filter with in_series('%s')." % (name, in_carrier, clipped, name)
        )
        self.save_series(silent=True)
        return True

    def add_series_file(self):
        """Pick a .txt/.csv of integers and add it as one series."""
        path, _ = QFileDialog.getOpenFileName(
            self.window, "Select series file (integer list or CSV)", "",
            "Text/CSV (*.txt *.csv);;All files (*)")
        if not path:
            return
        txt = Path(path).read_text(encoding="utf-8", errors="ignore")
        vals, _ = self.window._parse_ints(txt)
        if not vals:
            self.series_status.setText("No integers found in %s" % path)
            return
        self.add_series(name=Path(path).stem, values=vals)

    def _toggle_series(self, name, on):
        self.engine.series_visible[name] = bool(on)
        self.window._refresh_focus()

    def _series_color(self, name):
        """A series' colour, or the active theme's fallback if it has none.

        The fallback comes from the engine, which was seeded from the active
        theme's scene colours; hard-coding one here would paint dark's green
        swatch on the other three themes.
        """
        return np.asarray(
            self.engine.series_colors.get(name, self.engine.series_fallback),
            dtype=float)

    def _paint_swatch(self, btn, name):
        """Set only the swatch's colour; the .qss owns everything else."""
        btn.setStyleSheet("QPushButton#seriesSwatch{ color:%s; }"
                          % qcolor(self._series_color(name)))

    def _pick_series_color(self, name):
        from PySide6.QtGui import QColor, QColorDialog
        cur = self._series_color(name)
        rgb = np.clip(cur[:3] * 255.0, 0, 255)
        alpha = int(cur[3] * 255) if cur.size > 3 else 255
        q = QColorDialog.getColor(
            QColor(int(rgb[0]), int(rgb[1]), int(rgb[2]), alpha), self.window, name
        )
        if not q.isValid():
            return
        self.engine.series_colors[name] = np.array(
            [q.red() / 255.0, q.green() / 255.0, q.blue() / 255.0, q.alpha() / 255.0]
        )
        self._paint_swatch(self.series_rows[name]["btn"], name)
        self.window._refresh_focus()
        self.save_series(silent=True)

    def _remove_series(self, name, confirm=True):
        if confirm:
            from PySide6.QtWidgets import QMessageBox
            ans = QMessageBox.question(self.window, "Remove series",
                "Are you sure? Deletion is irreversible.\n\nRemove %r?" % name,
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if ans != QMessageBox.Yes:
                return False
        self.engine.remove_series(name)
        row = self.series_rows.pop(name, None)
        if row is not None:
            self.window._destroy_row(self.series_dyn, row["row"])
        self.window._sync_field_combos()
        self.window._sync_preset_controls()
        self.window._refresh_focus()
        self.save_series(silent=True)
        return True

    def refresh_bounds(self):
        """After the carrier grows: reclip series and rebuild rows."""
        hi = self.engine.n_max
        self.engine.reclip_series()
        for name in list(self.engine.series):
            self.add_series_row(name)
            rows = self.series_rows.get(name)
            if rows:
                rows["count"].setText("%d" % int(self.engine.series[name].size))
        self.update_base_label()
        self.window._refresh_focus()

    def update_base_label(self):
        """Rewrite the "Base: n = .. rows" line for the live carrier."""
        self.base_label.setText(
            "Base: n = %d .. %d  (%d rows)  \u00b7  series layered over it."
            % (self.engine.n_min, self.engine.n_max, len(self.engine.n))
        )

    def save_series(self, silent=False):
        """Write the series store from the engine and rebuild the rows."""
        try:
            from app.data.series_store import save
            n = save(self.engine)
            if not silent:
                self.series_status.setText(
                    "Saved %d series to engine/data/series/." % n)
        except Exception as exc:
            if not silent:
                self.series_status.setText("Save failed: %s" % exc)

    def load_series(self):
        """Read the series store back into the engine and rebuild the rows."""
        try:
            from app.data.series_store import load
            before = set(self.engine.series)
            n = load(self.engine)
            for name in self.engine.series:
                self.add_series_row(name)
            if n or set(self.engine.series) != before:
                self.refresh_bounds()
            self.series_status.setText(
                "Loaded %d saved series." % n if n else "No saved series found."
            )
        except Exception as exc:
            self.series_status.setText("Reload failed: %s" % exc)