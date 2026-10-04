"""VisPy 3D canvas for the K(n) Explorer.

Embeddable SceneCanvas with a TurntableCamera over the arithmetic volume.
Each visibility class is drawn as its own Markers (GPU) visual so toggling
a class is an O(1) flag flip that does not re-upload geometry. The custom
rule highlight is a distinct neon Markers layer. 3D axes rendered as regular
scenegraph Axis visuals; Omega lattice planes are translucent quads.
Hover picking projects all filtered points to the camera viewport and finds
the nearest point within a click radius.
"""

from __future__ import annotations

import math

import numpy as np
from vispy import app, scene
from vispy.scene import SceneCanvas, visuals
from vispy.scene.cameras import FlyCamera
from vispy.util import keys
from vispy.util.quaternion import Quaternion

app.use_app("pyside6")

CLASS_COLORS = {
    "Primes": np.array([0.95, 0.20, 0.20]),
    "Prime Powers": np.array([0.95, 0.62, 0.10]),
    "Semiprimes": np.array([0.20, 0.80, 0.35]),
    "Square-free Composites": np.array([0.25, 0.55, 0.95]),
    "Carmichael Numbers": np.array([0.85, 0.25, 0.90]),
    "Lucas PRPs": np.array([0.95, 0.90, 0.10]),
    "Perfect Numbers": np.array([1.00, 0.84, 0.00]),
    "Abundant Numbers": np.array([0.00, 0.90, 0.70]),
    "Deficient Numbers": np.array([0.55, 0.50, 0.68]),
    "Twin Primes": np.array([0.99, 0.40, 0.75]),
    "Cousin Primes": np.array([0.60, 0.80, 0.30]),
    "Sexy Primes": np.array([0.95, 0.55, 0.35]),
    "Fibonacci Numbers": np.array([0.25, 0.75, 1.00]),
    "Lucas Numbers": np.array([0.65, 0.50, 0.95]),
    "General Composites": np.array([0.45, 0.42, 0.45]),
}
HIGHLIGHT_COLOR = np.array([1.0, 1.0, 1.0])
FIBER_COLOR = np.array([0.0, 1.0, 1.0])
DEFAULT_MARKER_COLOR = np.array([0.75, 0.75, 0.75])
BACKDROP_COLOR = np.array([0.55, 0.58, 0.62])
BACKDROP_ALPHA = 0.16
# Near-white and opaque, so a marked point reads as lit against every class
# colour and both ends of the turbo ramp, which reaches yellow and red. A
# mid-grey mark disappears into both. Not UI_TEXT_STRONG: this is a mark on a
# dark panel, not type on it, and the panel tint would grey it.
MARKED_COLOR = np.array([0.96, 0.97, 1.0])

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

# No marker rim. A thin lighter edge was tried and reverted: it did separate
# overlapping points, but against this palette it read as a bright halo on every
# point and made a dense cluster look like a field of rings. A flat translucent
# disc is the better look here. Kept as a named constant because it is still
# the first thing to reach for if the wash comes back -- the machinery is here
# and _set_markers takes the width as an argument.
POINT_EDGE_WIDTH = 0.0

_NONE_POS = np.zeros((1, 3))
_NONE_SIZE = 0.0
_NONE_COLOR = np.zeros((1, 4))

# Marker glyph per arithmetic class, used when the active preset asks for
# class symbol-coding. Colour carries Omega in that preset, so the symbol is
# what keeps the structural class readable. Every name here is one vispy
# actually accepts -- the glyph vocabulary is short and unforgiving, and an
# unknown name raises at marker-construction time rather than degrading.
CLASS_SYMBOLS = {
    "Primes": "o",
    "Prime Powers": "s",
    "Semiprimes": "diamond",
    "Square-free Composites": "triangle_up",
    "Carmichael Numbers": "star",
    "Lucas PRPs": "x",
    "Perfect Numbers": "++",
    "Abundant Numbers": "v",
    "Deficient Numbers": "^",
    "Twin Primes": ">",
    "Cousin Primes": "ring",
    "Sexy Primes": "clobber",
    "Fibonacci Numbers": "cross",
    "Lucas Numbers": "cross_lines",
    "General Composites": "square",
}
DEFAULT_CLASS_SYMBOL = "disc"


def _lighten(rgb, amount):
    """The same colour, lighter: each channel moved `amount` of the way to white.

    Blending toward white rather than scaling the channels up, because a scale
    clips a saturated hue to a different hue (red 0.95,0.20,0.20 scaled by 1.5
    clips to 1.0,0.30,0.30, a different colour) whereas the blend keeps every
    point on the same hue and only raises its lightness. It also means a rim is
    legible on the darkest colour in the Omega ramp as well as the lightest.
    """
    rgb = np.asarray(rgb, dtype=np.float64)
    return rgb + (1.0 - rgb) * float(amount)


def _rim_color(face_color, amount=0.55):
    """An opaque (N, 4) rim colour: the face colour, lightened.

    Unused while POINT_EDGE_WIDTH is 0, and kept for the same reason the width
    constant is kept: a thin rim is the first thing to reach for if the wash
    ever comes back, and it is a look that is easier to re-enable than to
    rewrite. Alpha is forced to 1 rather than inherited, because a translucent
    rim disappears exactly where it is needed -- under the accumulated alpha of
    its neighbours.
    """
    face = np.asarray(face_color, dtype=np.float64)
    if face.ndim != 2 or face.shape[0] == 0 or face.shape[1] < 3:
        return None
    return np.column_stack([_lighten(face[:, :3], amount),
                            np.ones(face.shape[0])])


def omega_color_table(z_max, alpha=0.85):
    """One (z_max, 4) RGBA row per count value, index value-1.

    Named for Omega but the table is over whichever count the engine holds; the
    caller passes its extent. The argument kept its old name for the same reason
    _zmax did -- see _color_max -- and was renamed for the same reason.

    Steps are equal per integer, not per point count. Omega is heavily skewed
    (in the 100k carrier 58.6% of rows have Omega <= 3, and 77.3% have Omega
    <= 4), so a rank/quantile ramp would spread the colours better and would
    also quietly lie about the arithmetic: equal colour steps here mean equal
    arithmetic steps, and the rare high-Omega points are meant to stand out.

    That skew is also why the two counts do not read alike. Omega reaches 19 in
    that carrier against omega's 6, so the same colormap spans 19 steps or 6
    depending on the switch, and the perceptual spacing between neighbouring
    levels is not comparable between the two.
    """
    from vispy.color import get_colormap

    z_max = max(1, int(z_max))
    t = np.linspace(0.0, 1.0, z_max)
    rgb = np.asarray(get_colormap("turbo").map(t), dtype=np.float64)[:, :3]
    return np.column_stack([rgb, np.full(z_max, alpha)])


# The pick radius, in pixels. It lives here rather than in ui_main because this
# is the module that applies it, and the window imports it to name the number in
# the inspector: a second copy of a 14 could drift from the 14.
PICK_RADIUS_PX = 14.0


def _quat_from_matrix(m):
    m00, m01, m02, m10, m11, m12, m20, m21, m22 = m.ravel()
    tr = m00 + m11 + m22
    if tr > 0.0:
        s = np.sqrt(tr + 1.0) * 2.0
        return Quaternion(0.25 * s, (m21 - m12) / s, (m02 - m20) / s,
                          (m10 - m01) / s)
    if m00 > m11 and m00 > m22:
        s = np.sqrt(1.0 + m00 - m11 - m22) * 2.0
        return Quaternion((m21 - m12) / s, 0.25 * s, (m01 + m10) / s,
                          (m02 + m20) / s)
    if m11 > m22:
        s = np.sqrt(1.0 + m11 - m00 - m22) * 2.0
        return Quaternion((m02 - m20) / s, (m01 + m10) / s, 0.25 * s,
                          (m12 + m21) / s)
    s = np.sqrt(1.0 + m22 - m00 - m11) * 2.0
    return Quaternion((m10 - m01) / s, (m02 + m20) / s, (m12 + m21) / s,
                      0.25 * s)


# ---- the free-fly "up" axis -------------------------------------------------
# One axis, declared once, because four places used to disagree about it and the
# two cameras disagreed *with each other*: the turntable renders with vispy's
# default up='+z', so +z -- the Omega layer axis -- is what a user sees stacked
# upwards, while the fly camera declared up='+y' -- the K axis. Switching modes
# therefore rolled the volume by ~81 degrees from the view the user had just
# chosen, which is what "free-fly tilts the view axis" was. Measured: the +z
# axis has a screen-up component of +1.00 in Regular and +0.16 in Free-Fly, and
# +y has +0.00 and +0.86.
#
# It has to be the axis the *other* mode already renders up. Any axis would be
# defensible on its own; two would not.
FLY_UP_AXIS = "z"
FLY_UP = np.array([0.0, 0.0, 1.0])
# Any direction perpendicular to FLY_UP, to measure yaw against. The choice only
# fixes where yaw reads zero, and re-anchoring on every press means even that is
# not observable -- but it must be fixed *somewhere*, and a constant is a place
# where "somewhere" is written down.
FLY_EAST = np.array([1.0, 0.0, 0.0])


def _quat_from_forward(fwd):
    """Orientation quaternion that looks along `fwd`, horizon level to FLY_UP.

    The one forward-to-quaternion mapping in the engine, and the reason the fly
    look goes through it. A near-identical twin used to live here too --
    `_quat_from_axes` -- which took the axes as explicit arguments and stacked
    them as *columns* with no determinant guard, and did not produce the forward
    it was given: asking for (0.819, 0.506, -0.269) came out as
    (-0.041, -0.363, 0.931), a 118-degree error. That is the number the fly
    look's "zero-pixel move" measured, so the whole of the harsh jumping was
    this helper. `_quat_from_forward` rows the axes and flips `r` when the
    determinant goes negative, and entering free-fly -- the one path that has
    always looked right -- goes through it.
    """
    fwd = np.asarray(fwd, dtype=float)
    fwd = fwd / np.linalg.norm(fwd)
    u = FLY_UP - (FLY_UP @ fwd) * fwd
    n = np.linalg.norm(u)
    if n < 1e-6:  # looking along FLY_UP: no horizon to be level to
        u = FLY_EAST - (FLY_EAST @ fwd) * fwd
        n = np.linalg.norm(u)
    u = u / n
    r = np.cross(u, fwd)
    m = np.array([r, u, -fwd])
    if np.linalg.det(m) < 0:
        r = -r
        m = np.array([r, u, -fwd])
    return _quat_from_matrix(m)


class FirstPersonCamera(FlyCamera):
    """FlyCamera with X4-style mouse look and stable flight.

    Holding the left button steers: the view follows the mouse one pixel of
    rotation per pixel of travel and stops where it is when the button comes
    up, the way a flight sim's mouse-stick behaves. It does not remember where
    the button went down, so there is no rubber band to drag back out of.

    The look is a (yaw, pitch) parameterisation rather than an accumulated
    orientation, and both halves of that are load-bearing:

    - The delta is between two *screen pixels* (`event.mouse_event.pos`).
      `SceneMouseEvent.pos` is the mouse mapped through the camera's transform,
      so it is a scene-space point whose size depends on where the camera looks
      and how far the scene is: differencing it turned a **zero-pixel** move
      into a **118-degree** swing, and 40 pixels of real travel into 61 degrees
      back the other way.
    - The angles are re-anchored on every press, so the first move of a drag
      starts from the orientation the camera actually has -- including one set
      by entering free-fly, by a view-snap button, or by the camera's own keys.
    - The pitch is clamped, so the drag cannot be pulled through the pole where
      the basis is undefined. Clamping the *angle* works; clamping the geometry
      afterwards does not, because the axis is still nearly degenerate at the
      limit and the next step becomes a roll.

    WASD/arrows/Space/Shift fly with the base camera's smoothed velocity (no
    position jumps when a timer tick is delayed), and the wheel hops
    forward/back a fixed step instead of feeding the glide accumulator.

    See UI_RULES.md section 8.
    """

    WHEEL_HOP = 0.12
    # Degrees of rotation per pixel of mouse travel, the same rate the orbit
    # schema uses, so the two modes turn at the same speed.
    LOOK_DEG_PER_PX = 0.5
    # How far the look may pitch from the horizon, and why the look is stored
    # as (yaw, pitch) rather than accumulated as quaternions: with a pitch axis
    # of `fwd x world-up`, that axis is undefined when the view *is* world-up,
    # so near the pole the pitch degenerates into a roll and the camera bounces
    # between -89 and -81 degrees forever. Clamping the *angle* instead keeps
    # the singularity out of reach: at the limit the axis is used once to build
    # the orientation and the pitch simply stops, which is what a flight sim
    # does at its pitch limit. The turntable clamps its elevation for the same
    # reason.
    MAX_ELEVATION_DEG = 89.0

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._keymap = dict(self._keymap)
        self._keymap[keys.SPACE] = (+1, 3)
        self._keymap[keys.SHIFT] = (-1, 3)
        # The previous raw pixel position of a held drag, or None when the
        # button is up, plus the (yaw, pitch) the look is parameterised in and
        # the two signs that turn a mouse axis into a turn. All re-anchored on
        # every press, so a drag always starts from the orientation the camera
        # actually has.
        self._look_prev = None
        self._look_yaw = 0.0
        self._look_pitch = 0.0
        self._yaw_toward_right = 1.0
        self._pitch_toward_up = 1.0
        # Y is the natural "up" of the data volume; a roll-free yaw/pitch
        # look must NOT be re-leveled by the base class's auto-roll, or the
        # horizon spins as you pitch and looking around feels broken.
        self.auto_roll = False

    def _move_basis(self):
        """(forward, right, up) derived from the camera's render orientation.

        vispy's `_get_directions()` picks an arbitrary basis when the view
        direction is parallel to the up-axis (straight down/up), so arrow
        keys felt inverted in a top-down view. Derive the basis from the
        view direction with the same `right = cross(fwd, up)` convention the
        turntable renders with, using a stable reference axis at the poles
        instead of an arbitrary one.
        """
        fwd, _, _, _ = self._get_directions()
        fwd = np.asarray(fwd, dtype=float)
        n = np.linalg.norm(fwd)
        if n < 1e-9:
            return fwd, FLY_EAST, FLY_UP
        fwd = fwd / n
        world_up = FLY_UP
        if abs(float(fwd @ world_up)) > 0.9999:  # pole: use a stable reference
            world_up = FLY_EAST
        right = np.cross(fwd, world_up)
        rn = np.linalg.norm(right)
        right = right / rn if rn > 1e-9 else FLY_EAST
        up = np.cross(right, fwd)
        return fwd, right, up

    @staticmethod
    def _look_angles(fwd):
        """(yaw, pitch) in radians for a unit forward vector.

        Yaw sweeps the plane perpendicular to FLY_UP, measured from FLY_EAST;
        pitch lifts out of that plane toward FLY_UP. Exact inverse of
        `_look_forward`, and both are written against the FLY_UP constants so
        the look follows the up axis if it ever changes -- a hard-coded
        `(cos p cos y, sin p, cos p sin y)` silently describes a +y-vertical
        sphere, which is a different parameterisation the moment the horizon is
        not +y.
        """
        fwd = np.asarray(fwd, dtype=float)
        n = np.linalg.norm(fwd)
        if n < 1e-9:
            return 0.0, 0.0
        fwd = fwd / n
        horiz = fwd - float(fwd @ FLY_UP) * FLY_UP
        hn = np.linalg.norm(horiz)
        if hn < 1e-9:  # straight up or down: yaw is undefined, pitch is not
            return 0.0, math.copysign(math.pi / 2.0, float(fwd @ FLY_UP))
        horiz = horiz / hn
        north = np.cross(FLY_UP, FLY_EAST)
        return (math.atan2(float(horiz @ north), float(horiz @ FLY_EAST)),
                math.atan2(float(fwd @ FLY_UP), hn))

    @staticmethod
    def _look_forward(yaw, pitch):
        """The forward vector a (yaw, pitch) look points along."""
        north = np.cross(FLY_UP, FLY_EAST)
        horiz = (math.cos(yaw) * FLY_EAST + math.sin(yaw) * north)
        return math.cos(pitch) * horiz + math.sin(pitch) * FLY_UP

    def _set_look(self, yaw, pitch):
        """Rebuild the orientation from (yaw, pitch) with a level horizon.

        There is no roll state to preserve or re-impose, which is the point: a
        ship in space flies with a level horizon unless something rolls it, and
        here the level horizon is the *definition* rather than an artefact
        re-derived on every mouse move. `_quat_from_forward` builds it, and it
        handles the (anti)parallel-to-FLY_UP case that the pitch limit reaches.
        """
        limit = math.radians(self.MAX_ELEVATION_DEG)
        pitch = max(-limit, min(limit, pitch))
        self._rotation1 = _quat_from_forward(self._look_forward(yaw, pitch))
        self._rotation2 = Quaternion()
        # Remember the angles *as clamped*, because they are the accumulator the
        # next mouse move adds to. Storing the pre-clamp pitch instead would
        # let the view drift back toward the pole while the pointer kept moving.
        self._look_yaw, self._look_pitch = yaw, pitch

    def _calibrate_look(self):
        """Which way each mouse axis turns the view -- derived, not remembered.

        The look is a (yaw, pitch) accumulator, so the sign that turns "drag
        right" into "look right" falls out of the *handedness* of the
        parameterisation, which in turn falls out of which axis is up. That is a
        trap rather than a fact: with the up axis at +y the yaw had to be
        applied backwards, and moving the horizon to +z -- the axis Regular mode
        actually renders up -- silently inverted the look instead of leaving it
        alone. So the sign is measured on every press, by perturbing each angle
        and seeing which way the forward moves in the screen frame the user is
        looking at.

        `_yaw_toward_right` is the sign that moves the view toward the camera's
        own screen-right when yaw increases; `_pitch_toward_up` the same for
        screen-up when pitch increases. `_drag_move` applies the first straight
        and the second negated, because screen y grows downward, so a drag up
        (negative dy) raises the pitch.
        """
        before = self._move_basis()[0]
        saved_rotation = self._rotation1
        yaw0, pitch0 = self._look_yaw, self._look_pitch
        # (angle, index into _move_basis of the screen axis it should move
        # toward, attribute name)
        for angle, toward_idx, attr in (("yaw", 1, "_yaw_toward_right"),
                                        ("pitch", 2, "_pitch_toward_up")):
            probe = 1e-3
            if angle == "yaw":
                self._set_look(yaw0 + probe, pitch0)
            else:
                self._set_look(yaw0, pitch0 + probe)
            basis = self._move_basis()
            toward = float((basis[0] - before) @ np.asarray(basis[toward_idx],
                                                             dtype=float))
            setattr(self, attr, 1.0 if toward > 0 else -1.0)
        # Restore the *orientation*, not the angles. Round-tripping the angles
        # back leaves a ~1e-3 rad residual, which would mean a bare click nudged
        # the view by a fraction of a degree -- small enough to look like nothing
        # and large enough to be wrong.
        self._rotation1 = saved_rotation
        self._look_yaw, self._look_pitch = yaw0, pitch0

    def _drag_press(self, event):
        # Re-anchor the angles on the orientation the camera has *right now*.
        # They are a parameterisation, not the state, so anything that turned
        # the view since the last drag -- entering free-fly, a view-snap, the
        # camera's own look/roll keys -- is picked up here instead of being
        # snapped back by the first mouse move.
        fwd, _, _ = self._move_basis()
        self._look_yaw, self._look_pitch = self._look_angles(fwd)
        self._calibrate_look()
        # Seed the run from the pixel the button went down on, so the very
        # first move is a delta between two real pixels rather than between
        # "wherever the click was" and itself.
        self._look_prev = np.asarray(event.mouse_event.pos, dtype=float)

    def _drag_release(self, event):
        self._look_prev = None

    def _drag_move(self, event):
        if self._look_prev is None:
            return
        now = np.asarray(event.mouse_event.pos, dtype=float)
        d = now - self._look_prev
        self._look_prev = now
        if not d.any():
            return
        # Drag right yaws the view right, drag up pitches it up: each pixel is
        # LOOK_DEG_PER_PX degrees, in the direction the drag reads on screen.
        # Both signs come from _calibrate_look, and the pitch is negated
        # because screen y grows downward.
        self._set_look(
            self._look_yaw
            + self._yaw_toward_right * math.radians(self.LOOK_DEG_PER_PX) * float(d[0]),
            self._look_pitch
            - self._pitch_toward_up * math.radians(self.LOOK_DEG_PER_PX) * float(d[1]),
        )
        # Render now rather than waiting for the flight timer's next tick: a
        # mouse-look that renders at 60Hz-worth-of-latency feels like input lag,
        # and a user who only ever steers never starts that timer at all.
        self.view_changed()


    def viewbox_mouse_event(self, event):
        if event.type == "mouse_wheel":
            modifiers = getattr(event.mouse_event, "modifiers", None) or ()
            if not modifiers:
                pf, _, _ = self._move_basis()
                dv = np.array([1.0 / d for d in self._flip_factors])
                self._center = tuple(
                    np.array(self._center)
                    + pf * dv[0] * event.delta[1] * self.WHEEL_HOP * self._scale_factor
                )
                self._update_from_mouse = True
                event.handled = True
                return
            return super().viewbox_mouse_event(event)

        if not self.interactive:
            return

        if event.type == "mouse_move":
            if (
                event.press_event is not None
                and event.buttons
                and 1 in event.buttons
                and not event.mouse_event.modifiers
            ):
                self._drag_move(event)
                event.handled = True
                return
            return super().viewbox_mouse_event(event)

        if event.type == "mouse_press" and 1 in event.buttons:
            self._drag_press(event)
            if not self._timer.running:
                self._timer.start()

        if event.type == "mouse_release":
            # Releasing ends the look. Without this the previous pixel stays
            # armed, and the next drag would start from a pixel the mouse was
            # never at.
            self._drag_release(event)

        return super().viewbox_mouse_event(event)

    def on_timer(self, event):
        # Clamp dt: a stalled frame (window drag, breakpoint) would otherwise
        # teleport the camera by a whole frame of travel on the next tick.
        rel_speed = min(0.05, max(0.0, float(getattr(event, "dt", None) or 0.016)))
        acc = self._acc
        dv = np.array([1.0 / d for d in self._flip_factors])

        # Smooth acceleration/deceleration exactly like the base FlyCamera:
        # velocity ramps toward the held keys and decays on release, so an
        # erratic timer dt (a stutter frame) never produces a position jump.
        self._speed += acc * 0.1
        reduce = np.array([0.05, 0.05, 0.05, 0.1, 0.1, 0.1])
        reduce[self._brake > 0] = 0.2
        self._speed -= self._speed * reduce
        if np.abs(self._speed).max() < 0.05:
            self._speed *= 0.0

        if self._speed[:3].any():
            pf, pr, pu = self._move_basis()
            move = (
                self._speed[0] * pf * dv[0]
                + self._speed[1] * pr * dv[1]
                + self._speed[2] * pu * dv[2]
            ) * (self._scale_factor * rel_speed)
            self._center = tuple(np.array(self._center) + move)

        # Rotate from the *ramped* speed vector, not the raw key thrust, so
        # look keys (IKJL / QE) ease in and coast to a stop instead of
        # snapping to a raw multi-hundred-degrees-per-second spin. Commit
        # d76b261, and it is live: the uitest asserts it.
        if self._speed[3:].any():
            angles = self._speed[3:] * np.array([1.0, 1.5, 1.0]) * 3 * math.pi / 180.0
            q1 = Quaternion.create_from_axis_angle(angles[0], -1, 0, 0)
            q2 = Quaternion.create_from_axis_angle(angles[1], 0, 1, 0)
            q3 = Quaternion.create_from_axis_angle(angles[2], 0, 0, -1)
            self._rotation1 = ((q1 * q2 * q3) * self._rotation1).normalize()

        # auto-roll is deliberately off (set in __init__ and never enabled), so
        # vispy's roll block is not merely unused -- it could not run. It also
        # references `pl`, which nothing binds here, so leaving it in place
        # meant 20 lines of unreachable code holding a latent NameError, and a
        # `roll_angle` term that could only ever be 0.0. The horizon stays put
        # while you pitch and yaw, which is what commit d76b261 was for: with
        # up=+y inherited True, look-around wobbled and spun.

        if self._speed.any() or self._update_from_mouse:
            self._update_from_mouse = False
            self.view_changed()


class VolumeCanvas(SceneCanvas):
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

    def _set_markers(self, layer, pos, size, face_color,
                     edge_width=POINT_EDGE_WIDTH):
        """Single entry point for marker uploads.

        `edge_width` must be passed on every set_data call: VisPy bakes it into
        the vertex buffer as `a_edgewidth`, and omitting it makes it default to
        1.0, which draws a black ring and inflates each point's footprint by
        4*(1.0 + 1.5*antialias) px. So the width is always pinned, and it is
        pinned to zero: each point is a flat translucent disc exactly `size`
        across, so a point is as big as it claims to be and a dense cloud is one
        wash rather than a field of overlapping rings.
        """
        edge_color = _rim_color(face_color) if edge_width > 0.0 else None
        layer.set_data(
            pos=pos,
            size=size,
            face_color=face_color,
            edge_width=edge_width,
            edge_color=edge_color,
        )

    def __init__(self, engine, colors=None, point_size=POINT_SIZE_DEFAULT):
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
        self.colors = dict(CLASS_COLORS if colors is None else colors)
        self.point_size = point_size
        self.on_hover = None
        self._hovered_idx = None
        self.view = self.central_widget.add_view()
        self.turntable = scene.cameras.TurntableCamera(
            fov=0.0, elevation=28.0, azimuth=-55.0
        )
        self.camera = self.turntable
        self.view.camera = self.turntable
        # The mouse belongs to the window, which implements the engine's
        # declared schema (MOUSE_SCHEMA in ui_main.py), so the orbit camera's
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
        self.view.bgcolor = "#0b0e14"

        self._color_key = None
        self._color_max = 1
        self.axis = visuals.XYZAxis(parent=self.view.scene)
        self.axis.set_gl_state("translucent", depth_test=True)
        self.axis_texts = []
        self._build_axes_labels()

        self.backdrop_layer = visuals.Markers(parent=self.view.scene, scaling=False)
        self.backdrop_layer.set_gl_state("translucent", depth_test=False)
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
        self.marked_layer = visuals.Markers(parent=self.view.scene, scaling=False)
        self.marked_layer.set_gl_state("translucent", depth_test=False)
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

    def _norm(self, points):
        p = np.asarray(points, dtype=np.float64)
        return (p - self._lo) / self._spn

    def _build_axes_labels(self, labels=("n", "K(n)", "Omega(n)")):
        for t in getattr(self, "axis_texts", []):
            t.parent = None
        self.axis_texts = [
            scene.visuals.Text(labels[0], color="w", parent=self.view.scene, font_size=7),
            scene.visuals.Text(labels[1], color="w", parent=self.view.scene, font_size=7),
            scene.visuals.Text(labels[2], color="w", parent=self.view.scene, font_size=7),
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
        slab_rgba = (0.30, 0.35, 0.45, 0.08)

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
                    color=(0.75, 0.8, 0.9),
                    parent=self.view.scene,
                    font_size=7,
                )
                t.pos = (sx + 0.02, 0.0, zn)
                self.grid_texts.append(t)

        for z in sorted(levels):
            emit(float(z), 0.5, slab_rgba,
                 "Omega=%d" % z if z % 5 == 0 else None)

    def _apply_symbol_scheme(self):
        """(Re)apply the active preset's symbol coding to the channel layers.

        Called from refresh rather than only at construction, because the
        scheme is a property of the preset and the preset changes at runtime.
        A preset that does not ask for class symbols puts every channel back on
        the default disc, so switching modes is reversible.
        """
        by_symbol = self.engine.preset_symbol_scheme() == "class"
        for key, mk in getattr(self, "markers", {}).items():
            name = key.split(":", 1)[1] if key.startswith("class:") else None
            mk.symbol = (CLASS_SYMBOLS.get(name, DEFAULT_CLASS_SYMBOL)
                         if by_symbol and name else DEFAULT_CLASS_SYMBOL)

    def _channel_look(self, key):
        """(colour, size_boost) for one accent channel key.

        The size boost is what makes the priority legible in the intrinsic view,
        which colours by Omega rather than by class: there the class colour is
        not on screen, so a strictly increasing size by precedence is the only
        place the ordering shows. Fibre > series > class > neutral.
        """
        if key == "fiber":
            return FIBER_COLOR, 1.4
        if key == "neutral":
            return HIGHLIGHT_COLOR, 1.2
        if key.startswith("series:"):
            name = key.split(":", 1)[1]
            colour = self.engine.series_colors.get(name)
            if colour is None:
                colour = np.array([0.2, 1.0, 0.45])
            return np.asarray(colour, dtype=float), 0.6
        name = key.split(":", 1)[1] if key.startswith("class:") else key
        return np.asarray(self.colors.get(name, DEFAULT_MARKER_COLOR),
                          dtype=float), 0.0

    def _sync_channel_markers(self, npos, ids, descs, omega_colors, marked):
        """One Markers per live channel, plus one for the marked population.

        `marked` is the highlight. It is subtracted from every channel so a
        marked point is drawn once, by the marked layer: a point in both would
        render as two overlapping discs, which reads as brighter rather than as
        marked, and the class colour would show through a white mark.

        Replaces the old per-class visuals. The previous code kept a visual per
        class name and let them stack, which drew every point about 2.9 times
        over; here ids gives each focused point exactly one channel, so the
        number of overlapping translucent copies of a point is exactly one.
        """
        marked = np.asarray(marked, dtype=bool)
        live = {key for key, _label in descs}
        for key in list(self.markers):
            if key not in live:
                self.markers[key].parent = None
                del self.markers[key]
        for i, (key, _label) in enumerate(descs, start=1):
            mk = self.markers.get(key)
            if mk is None:
                mk = visuals.Markers(parent=self.view.scene, scaling=False)
                mk.set_gl_state("translucent", depth_test=False)
                self.markers[key] = mk
            rows = np.flatnonzero((ids == i) & ~marked)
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
                counts = self.engine.data[self.engine.color_count_key()][rows]
                z = np.clip(counts.astype(np.int64), 1, len(omega_colors)) - 1
                rgba = omega_colors[z]
            else:
                # _channel_look returns RGB, so the alpha is added here.
                rgba = np.append(colour, 1.0)
            mpos, msize, mcolor = self._marker_args(
                npos[rows], rgba, self.point_size + boost)
            self._set_markers(mk, mpos, msize, mcolor)
            # An all-marked channel draws nothing, and that leaves an empty
            # Markers holding a one-element position buffer at size 0 -- which
            # vispy accepts at set_data and then rejects at draw with
            # GL_INVALID_VALUE. It used to be unreachable: a channel was only
            # ever empty when the whole carrier was unfocused, and that case is
            # settled before we get here. So the layer is hidden and its buffer
            # emptied, rather than merely told to draw nothing.
            mk.visible = len(rows) > 0
            if not len(rows):
                self._set_markers(mk, _NONE_POS, _NONE_SIZE, _NONE_COLOR,
                                  edge_width=0.0)

        # The marked population, drawn once, in one colour, whatever channel or
        # Omega level those points belong to. Their own layer rather than
        # another channel: a highlight is not an arithmetic identity, so it must
        # not be given a class colour, and a marked Semiprime has to keep reading
        # as a Semiprime everywhere else.
        rows = np.flatnonzero(marked)
        if len(rows):
            mpos, msize, mcolor = self._marker_args(
                npos[rows], np.append(MARKED_COLOR, 1.0), self.point_size)
            self._set_markers(self.marked_layer, mpos, msize, mcolor,
                              edge_width=0.0)
            self.marked_layer.visible = True
        else:
            self._set_markers(self.marked_layer, _NONE_POS, _NONE_SIZE,
                              _NONE_COLOR, edge_width=0.0)
            self.marked_layer.visible = False

    def rebind(self, engine):
        """Point the canvas at a different carrier, keeping the camera.

        A dataset switch must not look like a relaunch. The camera, the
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

    def refresh(self, rule_text="", point_size=None, colors=None):
        self.engine.set_rule_text(rule_text)
        if colors:
            self.colors.update(colors)
        if point_size:
            self.point_size = point_size
        self._apply_symbol_scheme()
        pos = self.engine.coordinates()
        # The axis extent is measured over the WHOLE carrier, never over the
        # focus. Measuring it over the focus made every filter change rescale
        # the axes, so unticking a class shrank the world to the remaining
        # points and the coordinates you were reading jumped under you -- the
        # point you had just clicked was somewhere else afterwards. The frame is
        # a property of the projection, not of the selection, so it does not
        # move when the selection does.
        #
        # From `pos`, not `npos`: _norm divides by this extent, so taking it
        # from the normalised positions would be circular -- the normalised
        # extent is 0..1 by construction, and the frame would collapse to
        # 0..1 after the first refresh and stay there.
        if len(pos):
            mins = pos.min(axis=0)
            spans = pos.max(axis=0) - mins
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
        # is not much use to anyone reading the screen state afterwards.
        self.populations = {
            "focus": np.flatnonzero(focus),
            "marked": np.flatnonzero(marked),
            "plain": np.flatnonzero(plain),
        }

        if self.engine.highlight_mode:
            bpos, bsize, bcolor = self._marker_args(
                npos[plain],
                np.append(BACKDROP_COLOR, BACKDROP_ALPHA),
                max(1.0, self.point_size * 0.5),
            )
            self._set_markers(self.backdrop_layer, bpos, bsize, bcolor,
                              edge_width=0.0)
            self.backdrop_layer.visible = bool(plain.any())
        else:
            self._set_markers(
                self.backdrop_layer, _NONE_POS, _NONE_SIZE, _NONE_COLOR,
                edge_width=0.0,
            )
            self.backdrop_layer.visible = False

        omega_colors = None
        if self.engine.preset_color_scheme() == "omega":
            key = self.engine.color_count_key()
            if key != self._color_key:
                # Recomputed only on a change of count, so this costs one pass
                # over an integer column per switch rather than one per redraw.
                self._color_key = key
                self._color_max = self.engine.color_count_max()
            omega_colors = omega_color_table(self._color_max)
        self._sync_channel_markers(npos, ids, descs, omega_colors, marked)

        # Picking is the focus, and in Highlight mode the backdrop is
        # deliberately NOT pickable.
        #
        # The backdrop is context, not content: it is there so a selection can be
        # read against the whole cloud rather than against nothing. It carries no
        # channel, no colour of its own, and no readout -- hovering it would put
        # an inspector full of numbers in front of a dot the user never selected,
        # which argues for the selection they did make. So a backdrop point is
        # visible and inert, and this is a decision rather than an oversight: the
        # earlier comment here claimed "everything on screen is the focus", which
        # is false in Highlight mode and would have invited the next reader to
        # "fix" it.
        #
        # It also means there is no second pickable set to keep in step with the
        # drawn one, which is what used to make a point hoverable in one mode and
        # not the other.
        self._pickable = focus
        self.channel_keys = tuple(key for key, _ in descs)
        self._snapshot = (npos, focus)
        self._build_omega_planes(self.engine.omega_layers)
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

        The old code also subsampled to 250,000 rows (stride 4 at 1M), so three
        rows in four were not pick candidates at all while being drawn. There is
        no cap here: the projection is paid once per camera change, and dropping
        points that are on screen is worse than any cost it could save.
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
        # NDC and would otherwise land at a made-up pixel. The old code filtered
        # these out too -- after projecting everything, so the count of pickable
        # rows stays honest.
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

        Leads with the exact fibre F(n) = {(p_i, e_i)} and then the moments
        derived from it, in the order the Moment-Fibre projection uses them. The
        moments are a lossy projection -- M1 and M2 together do not determine
        F(n) -- so the fibre is shown first and the whole of it, not a summary.

        This is deliberately mode-independent. It used to branch: the intrinsic
        view got the fibre and the moments, every other view a cheaper form
        whose y carried an omega offset instead. That was wrong twice over. The
        moment lines describe the *point*, not the projection, and both
        surviving views are logarithmic in x -- the separation view's x is the
        same ln n as M1 -- so "no axis is a moment" was never true of anything
        but the moment it was branching away from. And a readout that changes
        with the view mode is a readout the reader has to re-learn: the same
        n, in a different format, depending on a control. The `factorization`
        key is kept because it is the dataset's own stored string and is useful
        when debugging, but the renderer shows the fibre and not this, so the
        factors appear exactly once.
        """
        d = self.engine.data
        tags = [
            t
            for t, m in (
                ("prime", d["is_prime"][idx]),
                ("semiprime", d["is_semiprime"][idx]),
                ("square-free", d["is_squarefree"][idx]),
                ("carmichael", d["is_carmichael"][idx]),
                ("lucas-PRP", d["is_lucas_prp"][idx]),
            )
            if m
        ]
        pairs = self.engine.fibre_pairs(idx)
        m1, m2 = self.engine.moments()
        return {
            "n": int(d["n"][idx]),
            "fibre": "{" + ", ".join("%d^%d" % (p, e) for p, e in pairs) + "}",
            "K": float(d["K"][idx]),
            "K_exact": str(d["K_exact"][idx]),
            "M1": float(m1[idx]),
            "M2": float(m2[idx]),
            "Omega": int(d["Z"][idx]),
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
                          ("phi_over_n", float), ("sigma_over_n", float),
                          ("divisor_entropy", float),
                          ("smallest_prime_factor", int),
                          ("largest_prime_factor", int),
                          ("exponent_variance", float)):
            if key in d:
                out[key] = cast(d[key][idx])
        return out

    def turntable_forward(self):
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
        enabled = bool(enabled)
        if enabled == self.is_fly:
            return
        if enabled:
            if self.fly_camera is None:
                self.fly_camera = FirstPersonCamera(fov=50.0,
                                                    up="+%s" % FLY_UP_AXIS)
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
        if not self.is_fly:
            return
        az, ev = np.radians(az), np.radians(elev)
        fwd = np.array(
            [-np.sin(az), np.cos(az) * np.cos(ev), -np.cos(az) * np.sin(ev)]
        )
        self._aim_fly(fwd)
        self.update()

    def reset_view(self, limits=None):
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