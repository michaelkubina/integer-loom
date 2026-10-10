"""Mouse schema dispatch for the Integer Loom window.

Routes vispy mouse events to the declared actions (rotate, pan, zoom) for
Regular mode. Free-Fly mode is handled by FirstPersonCamera and does not
go through this class.

The schema is connected to the *canvas* (not the viewbox) so events arrive
whether or not a point was picked. Handlers are connected "first" so they
run before the canvas's hover pick-up.
"""

from __future__ import annotations

import numpy as np
from vispy.util import keys


class MouseSchema:
    """Dispatch mouse events to the declared schema actions.

    One instance per window. Owns the gesture state and the event bindings;
    delegates panning back to the window (which owns the camera helpers).
    """

    def __init__(self, window):
        self.window = window
        self._gesture = None
        self._bind()

    def _bind(self):
        """Connect the schema handlers to the canvas events."""
        events = self.window.canvas.events
        events.mouse_press.connect(self._on_press, position="first")
        events.mouse_move.connect(self._on_move, position="first")
        events.mouse_release.connect(self._on_release, position="first")
        events.mouse_wheel.connect(self._on_wheel, position="first")
        # A touchpad pinch is the same continuous zoom as a wheel-button drag.
        pinch = getattr(self.window.canvas.view.events, "gesture_zoom", None)
        if pinch is not None:
            pinch.connect(self._on_pinch, position="first")

    def _schema_action(self, button, modifiers):
        """Action the schema gives this button, or None if it has no binding."""
        from app.ui.window import MOUSE_SCHEMA_BY_BUTTON
        action = MOUSE_SCHEMA_BY_BUTTON.get(button)
        if action is None:
            return None
        if button == 1 and keys.SHIFT in modifiers:
            return "pan"
        return action

    @staticmethod
    def _zoom_scale(value):
        """Clamp a scale factor into the volume's zoomable range."""
        from app.ui.window import ZOOM_SCALE_MIN, ZOOM_SCALE_MAX
        return float(min(max(float(value), ZOOM_SCALE_MIN), ZOOM_SCALE_MAX))

    def _on_press(self, event):
        if self.window.canvas.is_fly:
            return
        button = getattr(event, "button", None)
        held = getattr(event, "buttons", ()) or ()
        if self._gesture is not None:
            if self._gesture["button"] in held:
                return
            self._gesture = None
        action = self._schema_action(button, getattr(event, "modifiers", ()) or ())
        if action is None:
            return
        cam = self.window.canvas.camera
        self._gesture = {
            "action": action,
            "button": button,
            "pos": np.asarray(event.pos, dtype=float),
            "azimuth": float(cam.azimuth),
            "elevation": float(cam.elevation),
            "scale": float(cam.scale_factor),
            "center": tuple(float(c) for c in cam.center),
        }

    def _on_move(self, event):
        from app.ui.window import ROTATE_DEG_PER_PX, ZOOM_DRAG_PER_PX
        gesture = self._gesture
        if gesture is None or self.window.canvas.is_fly:
            return
        if gesture["button"] not in (getattr(event, "buttons", ()) or ()):
            self._gesture = None
            return
        d = np.asarray(event.pos, dtype=float) - gesture["pos"]
        cam = self.window.canvas.camera
        action = gesture["action"]
        if action == "rotate":
            cam.azimuth = gesture["azimuth"] - ROTATE_DEG_PER_PX * float(d[0])
            cam.elevation = gesture["elevation"] + ROTATE_DEG_PER_PX * float(d[1])
            return
        if action == "pan":
            self.window._pan_to(gesture["center"], d)
            return
        cam.scale_factor = self._zoom_scale(
            gesture["scale"] * np.exp(ZOOM_DRAG_PER_PX * float(d[1]))
        )

    def _on_release(self, event):
        if (self._gesture is not None
                and getattr(event, "button", None) == self._gesture["button"]):
            self._gesture = None

    def _on_wheel(self, event):
        from app.ui.window import ZOOM_NOTCH
        if self.window.canvas.is_fly:
            return
        cam = self.window.canvas.camera
        notches = float(np.asarray(event.delta, dtype=float)[1])
        if not notches:
            return
        cam.scale_factor = self._zoom_scale(
            float(cam.scale_factor) * ZOOM_NOTCH ** (-notches)
        )

    def _on_pinch(self, event):
        if self.window.canvas.is_fly:
            return
        self.window.canvas.camera.scale_factor = self._zoom_scale(
            float(self.window.canvas.camera.scale_factor) * (1.0 - float(event.scale))
        )

    def clear_gesture(self):
        """Reset the gesture state (e.g. when entering Free-Fly)."""
        self._gesture = None