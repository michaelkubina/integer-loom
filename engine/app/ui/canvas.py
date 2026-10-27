"""VisPy 3D canvas for the Integer Loom.

Embeddable SceneCanvas with a TurntableCamera over the gcd-defect point cloud.
Each visibility class is drawn as its own Markers (GPU) visual so toggling
a class is an O(1) flag flip that does not re-upload geometry. The custom
rule highlight is a distinct neon Markers layer. 3D axes rendered as regular
scenegraph Axis visuals; Omega lattice planes are translucent quads.
Hover picking projects all filtered points to the camera viewport and finds
the nearest point within a click radius.
"""

from __future__ import annotations

import numpy as np
from vispy import app, scene
from vispy.scene import SceneCanvas, visuals
from vispy.util.quaternion import Quaternion

app.use_app("pyside6")

from app.ui.camera import (
    FLY_UP_AXIS,
    FirstPersonCamera,
    _quat_from_forward,
    _quat_from_matrix,
)
from app.ui import theme
from app.ui.colors import omega_color_table

# Every scene colour lives in the active theme (app/ui/theme.py): the
# background, the grids, the highlight and the backdrop. apply_theme copies the
# values onto the canvas, which is the drop-replacement for exported constants.

# Point size is a named scale, not a continuous knob: five steps, in pixels,
# so a saved view means the same thing to everyone who opens it.
POINT_SIZE_STEPS = (
    (2.0, "very small"),
    (4.0, "small"),
    (6.0, "normal"),
    (9.0, "big"),
    (13.0, "very big"),
)
POINT_SIZE_DEFAULT_INDEX = 2
POINT_SIZE_DEFAULT = POINT_SIZE_STEPS[POINT_SIZE_DEFAULT_INDEX][0]

_NONE_POS = np.zeros((1, 3))
_NONE_SIZE = 0.0
_NONE_COLOR = np.zeros((1, 4))


def _scene_font_face():
    """The concrete monospace face the scene labels must use.

    vispy's Text default is a bundled proportional OpenSans, and it cannot take
    the generic name "monospace" (fontconfig resolves that alias to a symbol
    face). So the same alias the chrome resolves through Qt -- QFont("monospace")
    with the Monospace style hint, exactly as window.set_theme sets the
    application font -- is resolved to its concrete family and handed to vispy,
    keeping both surfaces on the face the platform actually picked.
    """
    from PySide6.QtGui import QFont, QFontInfo
    q = QFont("monospace")
    q.setStyleHint(QFont.StyleHint.Monospace)
    q.setFixedPitch(True)
    return QFontInfo(q).family()

# The per-class glyph table went with the per-class colour table. Both were
# driven by a preset flag asking to symbol-code the classes, and both were
# unreachable in practice: the class channels did not exist on screen to
# carry a glyph.
DEFAULT_MARKER_SYMBOL = "disc"


# The pick radius, in pixels. It lives here rather than in window.py because this
# is the module that applies it, and the window imports it to name the number in
# the inspector: a second copy of a 14 could drift from the 14.
PICK_RADIUS_PX = 14.0

# Vispy's BaseCamera defaults depth_value to 1e6, and against a scene the size of
# ours that leaves the entire point cloud ten distinguishable depth levels. The
# cloud is normalised to a unit cube, so its NDC z spans 1.16e-06, and 24 bits of
# depth over the full [-1, 1] range has a step of 1.2e-07 -- about ten of them
# fit inside the cloud. Points sharing a level are then ordered by nothing:
# whichever is drawn first writes depth and every other one fails the test, so
# which point covers which changes with the pointing direction instead of with
# the camera. That is the artifact.
#
# TURNTABLE_DEPTH_VALUE is the near-to-far distance (orthographic). The cube's
# diagonal is 1.73, so 100 leaves 28x the geometry's extent in hand and still
# buys ~10^5 levels, a 10,000x improvement. Checked: all 99,999 points stay
# inside the frustum at every azimuth and elevation, at every zoom step and after
# a pan, so the tighter range clips nothing.
#
# FLY_CAMERA_DEPTH_VALUE is a far/near *ratio* (the fly camera is perspective at
# fov 50). Tighter is better precision, but a small ratio clips what the camera
# closes on while flying, so it is kept conservative and still worth 30x.
TURNTABLE_DEPTH_VALUE = 100.0
FLY_CAMERA_DEPTH_VALUE = 1000.0


class VolumeCanvas(SceneCanvas):
    """Vispy canvas: depth-tested point cloud, orbit/fly cameras, hover picking.

    Each visibility class is its own Markers visual so toggling one is the same
    kind of flag flip as the one beside it, and the hover payload is identical in
    both view modes. See UI_RULES.md sections 5-7.
    """
    @staticmethod
    def _marker_args(coords, color_spec, size):
        """Positions, sizes and an (N, 4) face colour for one marker layer.

        `color_spec` is either a single rgba (one colour for the whole layer,
        the per-class case) or an (N, 4) array giving each point its own colour
        (the Omega case). Per-point is what lets one layer hold many Omega
        values without splitting the layer per Omega level, which would
        multiply the draw calls by the number of levels.
        """
        if len(coords):
            pos = np.asarray(coords, dtype=np.float32)
            spec = np.asarray(color_spec, dtype=np.float64)
            if spec.ndim == 2 and spec.shape[0] == len(pos):
                return pos, size, spec
            rgb = spec[:3]
            alpha = spec[3] if spec.size > 3 else 0.85
            color = np.column_stack(
                [np.repeat(rgb[None, :], len(pos), axis=0), np.full(len(pos), alpha)]
            )
            return pos, size, color
        return _NONE_POS, _NONE_SIZE, _NONE_COLOR

    def _set_markers(self, layer, pos, size, face_color):
        """Single entry point for marker uploads.

        `edge_width` and `edge_color` are passed on every set_data call, and
        both are pinned to zero/None: VisPy bakes the width into the vertex
        buffer as `a_edgewidth` and omits it only by defaulting to 1.0, which
        draws a black ring and inflates each point's footprint by
        4*(1.0 + 1.5*antialias) px. Each point is therefore a flat translucent
        disc exactly `size` across, so a point is as big as it claims to be and
        a dense cloud is one wash rather than a field of overlapping rings.
        """
        layer.set_data(
            pos=pos,
            size=size,
            face_color=face_color,
            edge_width=0.0,
            edge_color=None,
        )

    @staticmethod
    def _new_point_layer(parent):
        """A point layer, with the one rendering contract the cloud uses.

        Depth testing is ON, and it only orders the cloud at all because the
        camera runs TURNTABLE_DEPTH_VALUE: vispy's default of 1e6 spread 24
        bits over a range a million times wider than the scene, leaving the
        cloud ten distinguishable levels, so points sharing a level were
        ordered by nothing and the answer changed with the pointing direction.
        Depth testing off would be worse: it makes draw order the only answer,
        and draw order is row order.

        Antialiasing is OFF, and that is not cosmetic. The soft edge is drawn as
        a rim fading to transparent (`gl_FragColor = vec4(rgb, alpha*face.a)` in
        vispy's marker shader), but the depth buffer ignores alpha: the rim wrote
        depth for pixels that were nearly invisible, so every point left a dark
        ring that occluded the points behind it, and a dense cloud summed those
        rings into black seams. There is no way to keep the fade and drop the
        depth write -- alpha-to-coverage is not offered here -- so the edge is
        hard, and the depth buffer matches what is drawn.
        """
        layer = visuals.Markers(parent=parent, scaling=False, antialias=0)
        layer.set_gl_state("translucent", depth_test=True)
        return layer

    def __init__(self, engine, point_size=POINT_SIZE_DEFAULT):
        # keys=None, not keys="interactive": that preset binds Escape to
        # "close the canvas" and F11 to "toggle fullscreen", and the engine
        # needs both -- F11 to switch view mode, Escape to leave free-fly
        # before it does anything else. vispy's keys_check does not consult
        # `handled`, so a later handler cannot claim them; they have to never
        # have been bound. VolumeWindow._on_key owns them instead, and it owns
        # Escape-to-close too (last in the escalation), so nothing is lost.
        super().__init__(keys=None, size=(1100, 760), vsync=True)
        self.unfreeze()
        self.engine = engine
        self.point_size = point_size
        self.on_hover = None
        self._hovered_idx = None
        self.view = self.central_widget.add_view()
        self.turntable = scene.cameras.TurntableCamera(
            fov=0.0, elevation=28.0, azimuth=-55.0
        )
        self.turntable.depth_value = TURNTABLE_DEPTH_VALUE
        self.camera = self.turntable
        self.view.camera = self.turntable
        # The mouse belongs to the window, which implements the engine's
        # declared schema (MOUSE_SCHEMA in window.py), so the orbit camera's
        # own bindings are switched off. Two reasons, both about there being
        # exactly one authority for the mouse:
        #
        # - vispy's turntable binds right-drag to a zoom, and the schema gives
        #   that button to pan. Handling the schema afterwards cannot undo it:
        #   the scene delivery rewrites `handled` on the way out, so the camera
        #   has already zoomed.
        # - vispy routes a viewbox event only when something was picked under
        #   the pointer, which is why the schema is connected at the canvas.
        #
        # Free fly is the exception and keeps its camera interactive: it is a
        # different control set (WASD flight, mouse-look, wheel dolly) and the
        # schema's rotate/pan/zoom do not describe it. See UI_RULES.md §7.
        self.turntable.interactive = False
        self.fly_camera = None
        self.is_fly = False
        self._fly_entry = None
        self.apply_theme(theme.scene_colors(theme.active_theme()))

        self._color_key = None
        self._color_max = 1
        # Cache for RGBA colour tables: (ramp_name, z_max) -> (N, 4) array.
        # Avoids reallocating the full Omega table on every refresh when the
        # colour count field has a large extent (e.g. phi, tau, n).
        self._omega_table_cache = {}
        self._current_ramp = None
        self.axis = visuals.XYZAxis(parent=self.view.scene)
        self.axis.set_gl_state("translucent", depth_test=True)
        self.axis_texts = []
        self._build_axes_labels()

        self.backdrop_layer = self._new_point_layer(self.view.scene)
        self.backdrop_layer.visible = False

        # One Markers per *accent channel*, not per class. A point belongs to
        # 2.9 of the 15 classes on average (up to 7), so drawing a visual per
        # class stacked ~3 translucent copies of every point and made "which
        # colour am I looking at" ambiguous. focus_channels() assigns each
        # focused point exactly one channel, so a point is drawn once.
        self.markers = {}
        self.channel_keys = ()
        # Row indices of the three drawn populations, rewritten by every
        # refresh(). Empty until the first one.
        self.populations = {"focus": np.zeros(0, int),
                            "marked": np.zeros(0, int),
                            "plain": np.zeros(0, int)}

        # The marked population gets its own layer above the channels. See
        # _sync_channel_markers for why it is not simply another channel.
        self.marked_layer = self._new_point_layer(self.view.scene)
        self.marked_layer.visible = False

        self.grid_quads = []
        self.grid_texts = []
        self._lo = np.array([0.0, 0.0, 1.0])
        self._spn = np.array([1.0, 1.0, 1.0])
        self._snapshot = (np.zeros((0, 3)), np.zeros(len(engine.n), dtype=bool))
        # Picking state. See _pick_pixels: the projection is a function of the
        # camera and the data, not of the mouse, so it is computed once per
        # camera change and reused for every mouse-move until then.
        self._pick_gen = 0
        self._pick_cache = None
        self._pick_ambiguity = []
        self.refresh()
        self.reset_view()
        self.freeze()

    def apply_theme(self, colors):
        """Copy the scene colours dict onto this canvas.

        The values are read fresh so switching theme at runtime repaints purely
        by calling this again; the textures always draw the current theme, and
        a theme switch does not need this canvas rebuilt.
        """
        self.axis_label_color = tuple(colors["axis_label"])
        self.grid_label_color = tuple(colors["grid_label"])
        self.grid_slab = tuple(colors["grid_slab"])
        self.highlight_color = np.asarray(colors["highlight"])
        self.marker_color = np.asarray(colors["marker"])
        self.marked = tuple(np.append(np.asarray(colors["marked"]), colors["marked_alpha"]))
        self.backdrop = tuple(np.append(np.asarray(colors["backdrop"]), colors["backdrop_alpha"]))
        self.view.bgcolor = colors["view_bg"]
        for s in getattr(self, "axis_texts", []):
            s.color = self.axis_label_color
        for s in getattr(self, "grid_texts", []):
            s.color = self.grid_label_color

    def set_ramp(self, ramp):
        """Set the active colour ramp name and clear the Omega table cache.

        Called when the ramp override changes. The cache is keyed by
        (ramp, z_max), so a new ramp invalidates all cached tables.
        """
        if self._current_ramp is ramp:
            return
        self._current_ramp = ramp
        self._omega_table_cache.clear()
        self._color_key = None
        self._color_max = 1

    def _get_omega_table(self, z_max):
        """Return cached or newly built RGBA table for the current ramp."""
        if self._current_ramp is None:
            from app.ui import theme
            self._current_ramp = theme.active_ramp()
        key = (self._current_ramp, z_max)
        table = self._omega_table_cache.get(key)
        if table is None:
            from app.ui.colors import omega_color_table
            table = omega_color_table(z_max, self._current_ramp)
            self._omega_table_cache[key] = table
        return table

    def _norm(self, points):
        p = np.asarray(points, dtype=np.float64)
        return (p - self._lo) / self._spn

    def _build_axes_labels(self, labels=("n", "K(n)", "Omega(n)")):
        for t in getattr(self, "axis_texts", []):
            t.parent = None
        self.axis_texts = [
            scene.visuals.Text(labels[0], color=self.axis_label_color,
                               parent=self.view.scene, font_size=7,
                               face=_scene_font_face()),
            scene.visuals.Text(labels[1], color=self.axis_label_color,
                               parent=self.view.scene, font_size=7,
                               face=_scene_font_face()),
            scene.visuals.Text(labels[2], color=self.axis_label_color,
                               parent=self.view.scene, font_size=7,
                               face=_scene_font_face()),
        ]
        self._position_axis_labels()

    def _position_axis_labels(self):
        # preset_labels() is literal, so these are tweaks on top of it, never
        # sources of axis truth.
        for t, label in zip(self.axis_texts, self.engine.preset_labels()):
            t.text = label
        self.axis_x, self.axis_y, self.axis_z = self.axis_texts
        self.axis_x.pos = (1.05, 0.0, 0.0)
        self.axis_y.pos = (0.0, 1.05, 0.0)
        self.axis_z.pos = (0.0, 0.0, 1.05)

    def _build_omega_planes(self, levels):
        for q in self.grid_quads:
            q.parent = None
        for t in self.grid_texts:
            t.parent = None
        self.grid_quads = []
        self.grid_texts = []
        z_key = self.engine.preset_columns()[2]
        if z_key != "Omega":
            return
        z_lo = float(self._lo[2])
        z_span = float(self._spn[2])
        if z_span < 1e-9:
            z_span = 1.0
        sx = 0.02
        slab_rgba = self.grid_slab

        def emit(zc, half_h, color, label=None):
            zn = (zc - z_lo) / z_span
            half = half_h / z_span
            quad = visuals.Mesh(
                vertices=np.array(
                    [
                        [sx, 0.0, zn - half],
                        [sx, 1.0, zn - half],
                        [sx, 1.0, zn + half],
                        [sx, 0.0, zn + half],
                    ],
                    dtype=np.float32,
                ),
                faces=np.array([[0, 1, 2], [0, 2, 3]], dtype=np.uint32),
                parent=self.view.scene,
                color=color,
            )
            quad.set_gl_state("translucent", depth_test=True)
            self.grid_quads.append(quad)
            if label is not None:
                t = scene.visuals.Text(
                    label,
                    color=self.grid_label_color,
                    parent=self.view.scene,
                    font_size=7,
                    face=_scene_font_face(),
                )
                t.pos = (sx + 0.02, 0.0, zn)
                self.grid_texts.append(t)

        for z in sorted(levels):
            emit(float(z), 0.5, slab_rgba,
                 "Omega=%d" % z if z % 5 == 0 else None)

    def _channel_look(self, key):
        """(colour, size_boost) for one accent channel key.

        The size boost is what makes the priority legible in a view coloured by
        Omega rather than by channel: there the colours agree, so a strictly
        increasing size by precedence is the only place the ordering shows.
        series > neutral.
        """
        if key == "neutral":
            return self.highlight_color, 1.2
        if key.startswith("series:"):
            name = key.split(":", 1)[1]
            colour = self.engine.series_colors.get(name)
            if colour is None:
                colour = np.asarray(theme.scene_colors(theme.active_theme())["series_fallback"], dtype=float)
            return np.asarray(colour, dtype=float), 0.6
        return self.marker_color, 0.0

    def _sync_channel_markers(self, npos, ids, descs, omega_colors, marked,
                              drawable):
        """One Markers per live channel, plus one for the marked population.

        `marked` is the highlight. It is subtracted from every channel so a
        marked point is drawn once, by the marked layer: a point in both would
        render as two overlapping discs, which reads as brighter rather than as
        marked, and the class colour would show through a white mark.

        A visual per class name would stack and draw every point about 2.9 times
        over; ids gives each focused point exactly one channel, so the number of
        overlapping translucent copies of a point is exactly one.
        """
        marked = np.asarray(marked, dtype=bool)
        # In Context mode the unmarked reduced set is the backdrop's alone, so
        # the channels stand down: a full-alpha channel disc over the faint
        # one makes the fade invisible and Context reads as Focus.
        faded = bool(self.engine.highlight_mode)
        live = {key for key, _label in descs}
        for key in list(self.markers):
            if key not in live:
                self.markers[key].parent = None
                del self.markers[key]
        for i, (key, _label) in enumerate(descs, start=1):
            mk = self.markers.get(key)
            if mk is None:
                mk = self._new_point_layer(self.view.scene)
                self.markers[key] = mk
            rows = (np.array([], dtype=int) if faded
                    else np.flatnonzero((ids == i) & ~marked & drawable))
            colour, boost = self._channel_look(key)
            if omega_colors is not None and len(rows):
                # The table is already RGBA, one row per count value: passing it
                # through as-is is what _marker_args documents. Appending an
                # alpha here made the face colour 5 components wide, which
                # vispy/gl rejected -- the points went invisible and the Omega
                # rainbow with them.
                # The column is the engine's choice between the two counts, not a
                # literal: this one line is the whole of the colour switch, and
                # it covers the cloud and the channel markers together because
                # they share this table. Clipped, because a count can exceed the
                # built extent if the switch flipped after the table was made.
                # Use axis_column so dataset columns are supported, not just carrier fields.
                counts = self.engine.axis_column(self.engine.color_count_key())[rows]
                # A count that is absent or non-finite has no ramp entry; cast
                # to int64 would turn it into an arbitrary level. Those points
                # keep the channel colour instead.
                finite = np.isfinite(counts)
                z = np.clip(np.where(finite, counts, 1).astype(np.int64),
                            1, len(omega_colors)) - 1
                rgba = omega_colors[z]
                rgba[~finite] = np.append(colour, 1.0)
            else:
                # _channel_look returns RGB, so the alpha is added here.
                rgba = np.append(colour, 1.0)
            mpos, msize, mcolor = self._marker_args(
                npos[rows], rgba, self.point_size + boost)
            self._set_markers(mk, mpos, msize, mcolor)
            # An all-marked channel draws nothing, and that leaves an empty
            # Markers holding a one-element position buffer at size 0 -- which
            # vispy accepts at set_data and then rejects at draw with
            # GL_INVALID_VALUE. So the layer is hidden and its buffer emptied,
            # rather than merely told to draw nothing.
            mk.visible = len(rows) > 0
            if not len(rows):
                self._set_markers(mk, _NONE_POS, _NONE_SIZE, _NONE_COLOR)

        # The marked population, drawn once, in one colour, whatever channel or
        # Omega level those points belong to. Their own layer rather than
        # another channel: a highlight is not an arithmetic identity, so it must
        # not be given a class colour, and a marked Semiprime has to keep reading
        # as a Semiprime everywhere else.
        rows = np.flatnonzero(marked & drawable)
        if len(rows):
            mpos, msize, mcolor = self._marker_args(
                npos[rows], np.asarray(self.marked), self.point_size)
            self._set_markers(self.marked_layer, mpos, msize, mcolor)
            self.marked_layer.visible = True
        else:
            self._set_markers(self.marked_layer, _NONE_POS, _NONE_SIZE,
                              _NONE_COLOR)
            self.marked_layer.visible = False

    def rebind(self, engine):
        """Point the canvas at a different carrier, keeping the camera.

        A carrier switch must not look like a relaunch. The camera, the
        colours, the point size and the symbol scheme are the user's view of
        the *window* and survive; only what belongs to the data is rebuilt: the
        Omega colour ramp length, the channel marker visuals (their keys name
        classes and series that may no longer exist), the axis labels, the
        Omega planes and the frame.

        Rebuilding the visuals is not optional and not cosmetic: a marker left
        keyed on a class the new carrier has different membership for would
        draw the old selection, and the axis labels are the preset's names,
        which can differ.
        """
        self.engine = engine
        # The ramp's extent is NOT set here. It depends on the colour count, and
        # the window restores that from the carried state *after* rebinding the
        # canvas -- so reading it here sized the ramp for whichever count the new
        # engine defaulted to, and a switch left a 6-level key colouring through
        # a 19-row table. It is derived where it is used instead.
        self._color_key = None
        for key in list(self.markers):
            self.markers[key].parent = None
            del self.markers[key]
        self.channel_keys = ()
        self._build_axes_labels()
        self._lo = np.array([0.0, 0.0, 1.0])
        self._spn = np.array([1.0, 1.0, 1.0])
        self._snapshot = (np.zeros((0, 3)), np.zeros(len(engine.n), dtype=bool))
        self._pickable = np.zeros(len(engine.n), dtype=bool)
        # A new carrier invalidates the cached projection twice over: the rows are
        # different, and so is every pixel they land on. A generation counter
        # rather than a null, so a stale object cannot be resurrected by a later
        # id() being reused.
        self._pick_gen += 1
        self._pick_cache = None
        self._pick_ambiguity = []
        self._hovered_idx = None
        if self.on_hover:
            self.on_hover(None)

    def repaint_colors(self, rule_text=""):
        """Redraw after a change in how points are coloured, not what is selected.

        The ramp's extent is the chosen count's maximum, so flipping the switch
        invalidates the table and not only the colours -- omega tops out at 6
        where Omega reaches 19, so the two tables are not the same size and the
        old one cannot simply be re-indexed.

        Routed through refresh rather than a second draw path, so painting stays
        in one place, and the ramp's extent follows from the key there. The
        engine's rule epoch is deliberately untouched by a colour change, so the
        focus is already correct and nothing is recomputed that did not have to.
        """
        self.refresh(rule_text)

    def refresh(self, rule_text="", point_size=None):
        """Repaint for a new rule or point size."""
        self.engine.set_rule_text(rule_text)
        if point_size:
            self.point_size = point_size
        pos = self.engine.coordinates()
        # A coordinate can be undefined: a dataset value the current carrier
        # does not carry, or a value expression that produced inf/nan. Those
        # rows are not drawn, and they do not stretch the frame -- otherwise a
        # single NaN would make every extent NaN with it.
        drawable = np.isfinite(pos).all(axis=1)
        # The axis extent is measured over the WHOLE carrier, never over the
        # focus. Measuring it over the focus made every filter change rescale
        # the axes, so narrowing the rule shrank the world to the remaining
        # points and the coordinates you were reading jumped under you -- the
        # point you had just clicked was somewhere else afterwards. The frame is
        # a property of the projection, not of the selection, so it does not
        # move when the selection does.
        #
        # From `pos`, not `npos`: _norm divides by this extent, so taking it
        # from the normalised positions would be circular -- the normalised
        # extent is 0..1 by construction, and the frame would collapse to
        # 0..1 after the first refresh and stay there.
        frame = pos[drawable]
        if len(frame):
            mins = frame.min(axis=0)
            spans = frame.max(axis=0) - mins
            spans = np.where(spans < 1e-9, 1.0, spans)
            self._lo = mins
            self._spn = spans
        npos = self._norm(pos)

        # Two searches, three populations, and the excluded set is never drawn:
        #
        #   focus                 the reduced set -- what filter() kept
        #   focus & highlight     marked within it
        #   focus & ~highlight    the reduced set, unmarked
        #   ~focus                excluded -- not drawn, in EITHER mode
        #
        # The backdrop is the THIRD of these, not the complement of the first. The
        # old Highlight mode drew everything the filter had *rejected* behind the
        # selection, so the faint layer grew as the filter narrowed -- the
        # opposite of a reduced set, which is why the toggle could not simply be
        # re-labelled and had to be redefined as a highlighting mode.
        focus = self.engine.focus_mask()
        if focus is None:
            # A rule that does not parse. refresh() is not called in that case
            # (the window holds the last good focus), so this is a guard.
            focus = np.zeros(len(self.engine.n), dtype=bool)
        hl = self.engine.highlight_mask()
        # No highlight asked for: every reduced point is unmarked, so the faint
        # layer is the whole reduced set rather than the whole carrier.
        marked = (np.zeros(len(self.engine.n), dtype=bool) if hl is None
                  else np.asarray(hl, dtype=bool) & focus)
        plain = focus & ~marked

        # The channels describe the reduced set as a whole; which population a
        # point is in is decided by the masks below, not by the channel.
        ids, descs = self.engine.focus_channels(focus)
        # The three populations, as row indices, kept for the next refresh and
        # for the checks: a renderer that decides what to draw from three masks
        # is not much use to anyone reading the screen state afterwards. Rows
        # with an undefined coordinate belong to none of them; nothing can draw
        # a point that has no position.
        self.populations = {
            "focus": np.flatnonzero(focus & drawable),
            "marked": np.flatnonzero(marked & drawable),
            "plain": np.flatnonzero(plain & drawable),
        }

        if self.engine.highlight_mode:
            bpos, bsize, bcolor = self._marker_args(
                npos[plain & drawable],
                np.asarray(self.backdrop),
                max(1.0, self.point_size * 0.5),
            )
            self._set_markers(self.backdrop_layer, bpos, bsize, bcolor)
            self.backdrop_layer.visible = bool((plain & drawable).any())
        else:
            self._set_markers(self.backdrop_layer, _NONE_POS, _NONE_SIZE,
                              _NONE_COLOR)
            self.backdrop_layer.visible = False

        omega_colors = None
        if self.engine.preset_color_scheme() == "omega":
            key = self.engine.color_count_key()
            if key != self._color_key:
                # Recomputed only on a change of count, so this costs one pass
                # over an integer column per switch rather than one per redraw.
                self._color_key = key
                self._color_max = self.engine.color_count_max()
            omega_colors = self._get_omega_table(self._color_max)
        self._sync_channel_markers(npos, ids, descs, omega_colors, marked,
                                   drawable)

        # Picking is the focus, and in Highlight mode the backdrop is
        # deliberately NOT pickable.
        #
        # The backdrop is context, not content: it is there so a selection can be
        # read against the whole cloud rather than against nothing. It carries no
        # channel, no colour of its own, and no readout -- hovering it would put
        # an inspector full of numbers in front of a dot the user never selected,
        # which argues for the selection they did make. So a backdrop point is
        # visible and inert, and this is a decision rather than an oversight.
        #
        # It also means there is no second pickable set to keep in step with the
        # drawn one.
        self._pickable = focus & drawable
        self.channel_keys = tuple(key for key, _ in descs)
        self._snapshot = (npos, focus & drawable)
        self._build_omega_planes(range(1, self.engine.omega_range + 1))
        self._position_axis_labels()
        self._hovered_idx = None
        # The filter just changed, so the set of pickable rows and every pixel
        # they land on have both moved. Bumping the generation is the whole
        # invalidation -- without it here, a carrier-sized cache built under one
        # filter is reused under the next, and a pick returns a row that is no
        # longer selected. Found by a check that compared the cached candidate
        # count against the live pickable count after another suite had changed
        # the rule: 70201 cached against 999999 live.
        self._pick_gen += 1
        self._pick_cache = None
        self._pick_ambiguity = []
        if self.on_hover:
            self.on_hover(None)
        self.update()

    def _render_transform(self):
        """The visual->render transform, or None when there is no marker yet."""
        try:
            first = next(iter(self.markers.values()))
            return first.get_transform("visual", "render")
        except Exception:
            return None

    def _render_matrix(self, tform, probe):
        """The render transform as a 4x4 row-vector matrix, or None.

        `ChainTransform.map` costs 364 ms on 999,999 points; the same projection
        as a plain matmul costs 50 ms, and the difference is 7x on the one
        operation that still runs per camera change.

        The matrix is *recovered numerically* -- map the origin and the three
        basis directions, then solve -- rather than read out of vispy's internals,
        because the internal attribute names differ between versions and the one
        that exists (`ChainTransform.transforms` is a TransformSystem, not a
        list) is not iterable. Recovery assumes the transform is affine
        projective, which a perspective camera's render transform is, so the
        result is verified against vispy on a handful of real points and
        discarded if it disagrees by more than a millionth of an NDC. That keeps
        the fast path honest: a vispy that ever stops being projective would cost
        the speed, not the correctness.

        float32 is not used. It is 14x rather than 7x, but the error is 7.7e-3
        NDC, which is ~3.5 px on a 900 px canvas -- a quarter of the 14 px pick
        radius, so a point could be picked at the wrong place. float64 agrees to
        2.9e-9 NDC, about a micro-pixel.
        """
        try:
            basis = np.array([[0.0, 0.0, 0.0],
                              [1.0, 0.0, 0.0],
                              [0.0, 1.0, 0.0],
                              [0.0, 0.0, 1.0]])
            img = np.asarray(tform.map(basis), dtype=np.float64)
            if img.shape != (4, 4):
                return None
            src = np.hstack([basis, np.ones((4, 1))])
            mat, *_ = np.linalg.lstsq(src, img, rcond=None)
            # Verified on real data, not on the basis it was fitted to.
            sample = np.asarray(probe, dtype=np.float64)[:8]
            if not len(sample):
                return mat
            hom = np.ones((len(sample), 4))
            hom[:, :3] = sample
            with np.errstate(divide="ignore", invalid="ignore"):
                clip = hom @ mat
                mine = clip[:, :3] / clip[:, 3:4]
                raw = np.asarray(tform.map(sample), dtype=np.float64)
                ref = raw[:, :3] / raw[:, 3:4]
            if not np.allclose(mine, ref, atol=1e-6, equal_nan=True):
                return None
            return mat
        except Exception:
            return None

    def _project_positions(self, pos):
        tform = self._render_transform()
        if tform is None:
            return None
        mat = self._render_matrix(tform, pos)
        if mat is not None:
            # One cast, not two: the carrier's coordinates are float32, and an
            # explicit asarray(..., dtype=float64) first would copy 24 MB at 1M
            # rows for nothing, since assigning into the float64 row below casts
            # the same values anyway.
            hom = np.ones((len(pos), 4))
            hom[:, :3] = pos
            with np.errstate(divide="ignore", invalid="ignore"):
                clip = hom @ mat
                return clip[:, :3] / clip[:, 3:4]
        try:
            px = tform.map(pos)
            with np.errstate(divide="ignore", invalid="ignore"):
                ndc = px[:, :3] / px[:, 3:4]
            return ndc
        except Exception:
            return None

    def _camera_signature(self):
        """A cheap fingerprint of everything that can move a projected pixel.

        Deliberately only public camera state: the rendered projection is a
        function of the data, the camera and the canvas size, and all three are
        named here. It is a *hint*, not the authority -- _pick_pixels verifies
        the cache against a sample of real points, so a camera attribute this
        does not list cannot produce a stale answer, only a needless recompute.
        Every entry is read defensively: a camera in another mode may not have
        the attribute at all, and a signature that raised would turn every hover
        into an exception.
        """
        cam = self.camera
        w, h = self.size
        return (
            w, h, self._pick_gen,
            float(getattr(self.view, "_scale_factor", 1.0) or 1.0),
            float(getattr(cam, "fov", 0.0) or 0.0),
            float(getattr(cam, "distance", 0.0) or 0.0),
            float(getattr(cam, "azimuth", 0.0) or 0.0),
            float(getattr(cam, "elevation", 0.0) or 0.0),
            float(getattr(cam, "roll", 0.0) or 0.0),
            tuple(float(v) for v in getattr(cam, "center", (0, 0, 0))),
            # `up` is a direction *specifier* in vispy ("+z", "-y"), not a
            # vector, so it is compared as the string it is.
            str(getattr(cam, "up", "+z")),
            float(getattr(cam, "scale_factor", 0.0) or 0.0),
        )

    def _pick_pixels(self):
        """(rows, x_pixels, y_pixels) for every pickable row, cached.

        This is the whole of the picking performance story. The projection was
        recomputed on *every mouse-move*, and it is a function of the camera and
        the data only -- so between two mouse-moves with an unmoved camera it is
        bit-for-bit the same array. Measured on this machine: 45.7 ms at 101k
        rows and 398.9 ms at 999,999, against a 16.7 ms frame at 60 Hz. Caching
        it turns a pick into a vector subtract over an array already in memory:
        0.63 ms and 6.55 ms respectively.

        There is no cap here: the projection is paid once per camera change, and
        dropping points that are on screen is worse than any cost it could save.
        """
        sig = self._camera_signature()
        cache = self._pick_cache
        if cache is not None and cache["sig"] == sig and \
                self._pick_cache_still_valid(cache):
            return cache["rows"], cache["xs"], cache["ys"]
        pos, base = self._snapshot
        rows = np.flatnonzero(getattr(self, "_pickable", base))
        if not len(rows):
            return np.empty(0, dtype=np.int64), np.empty(0), np.empty(0)
        ndc = self._project_positions(pos[rows])
        if ndc is None or not len(ndc):
            return np.empty(0, dtype=np.int64), np.empty(0), np.empty(0)
        # A point behind the camera, or one whose w is 0, projects to a non-finite
        # NDC and would otherwise land at a made-up pixel. Filtered after
        # projecting, so the count of pickable rows stays honest.
        keep = np.isfinite(ndc).all(axis=1)
        w, h = self.size
        rows = rows[keep]
        xs = (ndc[:, 0] + 1.0) * 0.5 * w
        ys = (1.0 - ndc[:, 1]) * 0.5 * h
        self._pick_cache = {
            "sig": sig, "rows": rows, "xs": xs[keep], "ys": ys[keep],
            "probe": (np.linspace(0, len(rows) - 1, min(64, len(rows)))
                      .astype(np.int64) if len(rows)
                      else np.empty(0, dtype=np.int64)),
        }
        return rows, xs[keep], ys[keep]

    def _pick_cache_still_valid(self, cache):
        """Re-project the probe rows through the live transform and compare.

        This is what makes the signature a hint rather than a contract. 64 points
        is free, and it turns a camera attribute the signature missed into one
        wasted recompute rather than a pick that silently returns the wrong n.
        """
        probe = cache["probe"]
        if not len(probe):
            return True
        pos, _base = self._snapshot
        rows = cache["rows"]
        ndc = self._project_positions(pos[rows[probe]])
        if ndc is None:
            return False
        w, h = self.size
        xs = (ndc[:, 0] + 1.0) * 0.5 * w
        ys = (1.0 - ndc[:, 1]) * 0.5 * h
        return bool(np.allclose(xs, cache["xs"][probe], atol=0.5, rtol=0)
                    and np.allclose(ys, cache["ys"][probe], atol=0.5, rtol=0))

    def _pick_candidates(self, event, radius=None):
        """Every pickable row within `radius` px of the cursor, nearest first.

        A *list*, because the 3D-to-2D screen projection is not injective: the
        selftest proves M1 is injective in data space, which says nothing about
        whether two points land on one pixel, and on a dense cloud they do -- a
        single hover in the 1M carrier was measured at 9081 points inside the
        radius. The old picker returned argmin and said nothing, so a stack of
        points reported one of them as "the" point. Callers that want one take
        [0].

        The radius defaults to PICK_RADIUS_PX rather than a literal, because the
        inspector names the number to the user and a second copy could drift.
        """
        radius = PICK_RADIUS_PX if radius is None else float(radius)
        ev = getattr(event, "pos", None)
        if ev is None:
            return None
        rows, xs, ys = self._pick_pixels()
        if not len(rows):
            return None
        dx = xs - ev[0]
        dy = ys - ev[1]
        dist2 = dx * dx + dy * dy
        near = np.flatnonzero(dist2 <= radius * radius)
        if not len(near):
            return None
        near = near[np.argsort(dist2[near], kind="stable")]
        return rows[near]

    def _pick(self, event, radius=None):
        cand = self._pick_candidates(event, radius=radius)
        return None if cand is None or not len(cand) else int(cand[0])


    def update_hover(self, event):
        """Repoint the inspector at the pick under the cursor."""
        # No picking while a button is down. Two reasons, and the second is the
        # one that matters: during a drag the camera is moving, so the cached
        # projection is invalidated on every mouse-move and each pick would pay
        # a full re-projection -- the 400 ms this cache was built to avoid. It is
        # also not a question worth answering, because the point under the cursor
        # during a pan is whatever swept past it, not what the user aimed at.
        if getattr(event, "press_event", None) is not None and getattr(
                event, "buttons", None):
            return self._clear_hover()
        cand = self._pick_candidates(event)
        if cand is None or not len(cand):
            return self._clear_hover()
        idx = int(cand[0])
        # The stack is kept for the ambiguity readout and for cycling, and is
        # cleared by the next hover that resolves elsewhere.
        self._pick_ambiguity = [int(v) for v in cand]
        if idx == self._hovered_idx:
            return None
        self._hovered_idx = idx
        info = self.format_point(idx)
        if self.on_hover:
            self.on_hover(info)
        return info

    def _clear_hover(self):
        if self._hovered_idx is not None:
            self._hovered_idx = None
            self._pick_ambiguity = []
            if self.on_hover:
                self.on_hover(None)
        return None

    def cycle_pick(self, step=1):
        """Step to another point from the stack under the cursor.

        Only meaningful when the last pick found more than one, which on a dense
        cloud is the normal case rather than an exception. Returns the newly
        hovered index, or None when there is nothing to cycle through -- so a
        key press with a single point under the cursor is a no-op and does not
        flash the readout.
        """
        stack = list(getattr(self, "_pick_ambiguity", ()) or ())
        if len(stack) < 2:
            return None
        try:
            at = stack.index(self._hovered_idx)
        except ValueError:
            at = 0
        nxt = stack[(at + int(step)) % len(stack)]
        if nxt == self._hovered_idx:
            return None
        self._hovered_idx = nxt
        info = self.format_point(nxt)
        if self.on_hover:
            self.on_hover(info)
        return nxt

    def format_point(self, idx):
        """The full hover payload for one point, identical in every view mode.

        Leads with the exact fibre F(n) = {(p_i, e_i)} and then M1 and M2
        derived from it, in the order the Moment-Fibre projection uses them.
        M1 and M2 together are a lossy projection -- they do not determine
        F(n) -- so the fibre is shown first and the whole of it, not a summary.

        This is deliberately mode-independent: the moment lines describe the
        *point*, not the projection, and both views are on M1 in x -- the
        separation view's x is the same ln n as M1. A readout that changes with the
        view mode is a readout the reader has to re-learn. The `factorization`
        key is kept because it is the dataset's own stored string and is useful
        when debugging, but the renderer shows the fibre and not this, so the
        factors appear exactly once.
        """
        d = self.engine.data
        # Three tags, all arithmetic on columns that are always present, so the
        # line is the same length whatever the user has loaded. Carmichael numbers
        # and the Lucas PRP set are series files now: a tag that appeared only when
        # the file happened to be loaded would be a readout that changes with
        # session state, and in_series('carmichael') says the same thing.
        tags = [
            t
            for t, m in (
                ("prime", d["K"][idx] == 0),
                ("semiprime", int(d["Omega"][idx]) == 2),
                ("square-free", int(d["omega"][idx]) == int(d["Omega"][idx])),
            )
            if m
        ]
        pairs = self.engine.fibre_pairs(idx)
        return {
            "n": int(d["n"][idx]),
            "fibre": "{" + ", ".join("%d^%d" % (p, e) for p, e in pairs) + "}",
            "K": float(d["K"][idx]),
            "K_exact": str(d["K_exact"][idx]),
            "M1": float(d["M1"][idx]),
            "M2": float(d["M2"][idx]),
            "Omega": int(d["Omega"][idx]),
            "omega": int(d["omega"][idx]),
            "tags": ", ".join(tags) if tags else "-",
            "factorization": d["factorization"][idx],
            "arithmetic": self._format_arithmetic(idx),
        }

    def _format_arithmetic(self, idx):
        """The divisor-function arithmetic for one row, as plain Python types.

        tau, phi, sigma, rad and the ratios were queryable in a rule but not
        visible, so the only way to learn one was to type a rule and read the
        status line back -- a round trip to answer "what is tau here".
        """
        d = self.engine.data
        out = {}
        for key, cast in (("tau", int), ("phi", int), ("sigma", int),
                          ("rad", int), ("max_exponent", int),
                          ("number_of_prime_power_factors", int),
                          ("divisor_entropy", float),
                          ("smallest_prime_factor", int),
                          ("largest_prime_factor", int),
                          ("exponent_variance", float)):
            if key in d:
                out[key] = cast(d[key][idx])
        return out

    def turntable_forward(self):
        """The turntable camera's forward direction in scene coordinates."""
        az, ev = self.turntable.azimuth, self.turntable.elevation
        az, ev = np.radians(az), np.radians(ev)
        return np.array(
            [-np.sin(az), np.cos(az) * np.cos(ev), -np.cos(az) * np.sin(ev)]
        )

    def _aim_fly(self, forward):
        cam = self.fly_camera
        cam.rotation1 = _quat_from_forward(forward)
        cam.rotation2 = Quaternion()
        cam._update_from_mouse = False
        cam.view_changed()

    @staticmethod
    def _quat_from_matrix(m):
        return _quat_from_matrix(m)

    def _pose_fly_entry(self):
        fwd = np.asarray(self.turntable_forward(), dtype=float)
        fov_r = np.radians(50.0)
        dist = self.turntable.scale_factor / (2.0 * np.tan(fov_r * 0.5))
        pos = np.asarray(self.turntable.center, dtype=float) - fwd * dist
        self._fly_entry = (fwd.copy(), pos.copy(), float(self.turntable.scale_factor))
        cam = self.fly_camera
        cam.center = tuple(pos)
        cam.scale_factor = float(self.turntable.scale_factor)
        self._aim_fly(fwd)

    def set_fly_mode(self, enabled):
        """Enter or leave Free-Fly mode; a repeat call is a no-op."""
        enabled = bool(enabled)
        if enabled == self.is_fly:
            return
        if enabled:
            if self.fly_camera is None:
                self.fly_camera = FirstPersonCamera(fov=50.0,
                                                    up="+%s" % FLY_UP_AXIS)
                self.fly_camera.depth_value = FLY_CAMERA_DEPTH_VALUE
            self.view.camera = self.fly_camera
            self.camera = self.fly_camera
            self.is_fly = True
            self._pose_fly_entry()
        else:
            self.camera = self.turntable
            self.view.camera = self.turntable
            self.is_fly = False
            self._fly_entry = None
            self.reset_view()
        self.update()

    def aim_fly(self, az, elev):
        """Point the fly camera at azimuth/elevation, in degrees."""
        if not self.is_fly:
            return
        az, ev = np.radians(az), np.radians(elev)
        fwd = np.array(
            [-np.sin(az), np.cos(az) * np.cos(ev), -np.cos(az) * np.sin(ev)]
        )
        self._aim_fly(fwd)
        self.update()

    def reset_view(self, limits=None):
        """Re-fit the camera to the frame, or to the fly entry's saved pose."""
        if self.is_fly and self._fly_entry is not None:
            fwd, pos, scale = self._fly_entry
            cam = self.fly_camera
            cam.center = tuple(pos)
            cam.scale_factor = scale
            self._aim_fly(fwd)
            self.update()
            return
        if limits is None:
            limits = (0.0, 1.0, 0.0, 1.0, 0.0, 1.0)
        x0, x1, y0, y1, z0, z1 = limits
        self.camera.set_range(
            x=(x0, x1), y=(y0, y1), z=(z0, z1), margin=0.02
        )
        self.update()

    # ---- screenshots -------------------------------------------------------
    # The render lives here, not in the window: the camera, the scene and the
    # framebuffers do. What happens to the pixels afterwards -- tiling four
    # panels, writing the PNG -- needs no GL and is in app/data/screenshot.py.

    @staticmethod
    def view_camera(azimuth, elevation):
        """The camera one declared view is rendered from.

        The same camera the view itself runs, fov 0.0 being vispy's
        orthographic branch, so a panel is the same picture as the view only
        turned. Framing is not set here: scale_factor and center are copied
        from the live camera when the view is rendered, because a screenshot
        that quietly re-framed would not be the view being captured.
        """
        cam = scene.cameras.TurntableCamera(
            fov=0.0, up="+z", azimuth=azimuth, elevation=elevation)
        # The same depth range the live view runs: a panel is the view turned, so
        # it has to order the cloud the same way or a screenshot would disagree
        # with what the reader has just been looking at.
        cam.depth_value = TURNTABLE_DEPTH_VALUE
        return cam

    def render_frame(self, size=None):
        """The scene as it stands, as an (h, w, 4) uint8 RGBA image."""
        return np.asarray(self.render(size=size or self.size))

    def render_view(self, azimuth, elevation, size=None):
        """The scene from one declared angle, as an (h, w, 4) uint8 RGBA image.

        The angle's camera is swapped in for the render and the reader's own
        put back afterwards, in a `finally`: a render that throws must not
        leave the window turned to some other angle. `set_range` comes before
        the framing is copied because a camera only derives its range from the
        viewbox once the viewbox has been handed it, and the copy is what makes
        the panel framed exactly as the view on screen.
        """
        live = self.view.camera
        cam = self.view_camera(azimuth, elevation)
        try:
            self.view.camera = cam
            cam.set_range(x=(0.0, 1.0), y=(0.0, 1.0), z=(0.0, 1.0),
                          margin=0.02)
            scale = getattr(live, "scale_factor", None)
            if scale is not None:
                cam.scale_factor = scale
            center = getattr(live, "center", None)
            if center is not None:
                cam.center = tuple(float(v) for v in center)
            return np.asarray(self.render(size=size or self.size))
        finally:
            self.view.camera = live
            # Detached from the scene graph, or every panel ever rendered would
            # remain a child of the view.
            cam.parent = None
            self.update()