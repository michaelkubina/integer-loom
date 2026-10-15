"""Applying a saved session to the window, and writing the current one back.

This is UI restoration, not data: it walks the saved document and drives the
widgets that represent it -- theme and ramp before anything is built, then the
engine and the bar's controls. The document itself is read and written by
`app/data/session_store.py`, which has no opinion about any of this.

One instance per window, owned by the window and reused; every method is a
single call, so constructing one per call would buy nothing.
"""

from __future__ import annotations

from pathlib import Path

from app.data.session_store import save_session


class SessionManager:
    """Centralised session handling: save, load, and restore to window/engine.

    Encapsulates the session schema and the logic for applying a session to
    the engine and window. Replaces the scattered `_apply_session_theme`,
    `_restore_session`, `_apply_session_datasets`, and `_save_session` methods
    that lived in VolumeWindow.
    """

    def __init__(self, window):
        self.window = window

    @property
    def engine(self):
        """The window's engine, read live -- see SidebarManager.engine.        """
        return self.window.engine

    @property
    def carrier_path(self):
        """Read live, not cached: loading another carrier rebinds the window's,
        and a value captured at construction would go stale behind it."""
        return getattr(self.window, "carrier_path", None)

    def save(self, extra=None):
        """Save the current session state. Never raises."""
        from app.ui import theme
        try:
            state = {
                "rule_text": self.engine.rule_text,
                "preset_idx": int(self.engine.preset_idx),
                "color_count": self.engine.color_count_key(),
                "highlight": bool(self.engine.highlight_mode),
                "carrier": self.carrier_path or "",
                "datasets": list(self.engine.dataset_names()),
                "theme": theme.active_theme(),
                "ramp": theme.active_ramp(),
            }
            if extra:
                state.update(extra)
            save_session(self.engine, state)
        except Exception:
            pass

    def load(self):
        """Load session from disk. Returns the doc dict or None."""
        from app.data.session_store import load_session
        return load_session()

    def restore_theme(self, doc):
        """Apply theme/ramp from session before any widgets are built."""
        if not doc:
            return
        from app.ui import theme
        name = doc.get("theme")
        try:
            theme.set_active_theme(name)
        except ValueError:
            pass
        ramp = doc.get("ramp")
        if ramp in theme.ramps() and ramp != theme.active_ramp():
            theme.set_ramp(ramp)

    def restore_state(self, doc):
        """Apply session state to engine and window controls after UI is built.

        Returns True on success, False if session is incompatible (e.g. carrier
        mismatch, invalid rule).
        """
        if not doc:
            return False

        # Carrier check
        saved_carrier = doc.get("carrier") or doc.get("dataset")
        if saved_carrier and self.carrier_path and \
                Path(saved_carrier).name != Path(self.carrier_path).name:
            return False

        try:
            if "color_count" in doc:
                self.engine.set_color_count(doc["color_count"])
                self.window._sync_theme_controls()
            if "preset_idx" in doc:
                self.engine.set_preset(int(doc["preset_idx"]))
            if doc.get("highlight"):
                self.engine.set_highlight_mode(True)
        except Exception:
            return False

        # Sync preset picker and toggles
        self.window._sync_preset_controls()
        self.window.mode_highlight.setChecked(self.engine.highlight_mode)

        # Apply datasets
        self._apply_session_datasets(doc.get("datasets") or doc.get("userdata") or [])

        # Rule text - validate before applying
        text = doc.get("rule_text") or ""
        if text and self.engine.evaluate_rule(text) is None:
            self.window._set_rule_status("invalid rule", False)
            return False
        if text:
            self.window.rule_edit.setText(text)

        self.window._refresh_focus()
        return True

    def _apply_session_datasets(self, names):
        wanted = {str(n) for n in names}
        for name, row in list(self.window.sidebar.dat_rows.items()):
            row["cbox"].setChecked(name in wanted)