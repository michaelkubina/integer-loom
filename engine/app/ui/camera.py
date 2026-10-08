"""Free-fly camera: the shared up axis, quaternion math, FirstPersonCamera."""

import math

import numpy as np
from vispy.scene.cameras import FlyCamera
from vispy.util import keys
from vispy.util.quaternion import Quaternion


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

