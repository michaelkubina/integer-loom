"""UI checks: the screenshot tool.

The render itself is not touched, deliberately: this suite runs offscreen
without a usable GL context, and a check that called `render()` would fail on
the environment rather than on the tool. What is under test is everything
around it -- the camera each declared panel is taken from, the tiling of four
panels into one image, the file format, and the two buttons reaching their
handler with the right mode. The handler's cancelled-dialog path is exercised
too, because that is the half that can run without rendering anything.
"""

from __future__ import annotations


def run(ctx):
    import tempfile
    from pathlib import Path

    import numpy as np
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QGroupBox, QPushButton

    win, app, chk = ctx.win, ctx.app, ctx.chk
    from app.data.screenshot import compose_quad, save_png
    from app.ui import theme
    from app.ui.canvas import VolumeCanvas
    from app.ui.window import VIEW_CUBE

    # ---- the camera each declared panel is rendered from -------------------
    # The angles are what the bar's own plane buttons promise, so a panel has
    # to be that camera exactly: a half-degree off is a picture of the wrong
    # thing, and nothing downstream would notice.
    off = []
    for name, (az, elev) in VIEW_CUBE.items():
        cam = VolumeCanvas.view_camera(az, elev)
        if (round(cam.azimuth, 6) != az or round(cam.elevation, 6) != elev
                or round(cam.roll, 6) != 0.0 or round(cam.fov, 6) != 0.0
                or cam.up != "+z"):
            off.append((name, cam.azimuth, cam.elevation, cam.roll,
                        cam.fov, cam.up))
    chk("every declared view is exactly the camera it names",
        len(VIEW_CUBE) == 4 and not off,
        "views=%s off=%s" % (sorted(VIEW_CUBE), off[:2]))

    # ---- four panels become one image -------------------------------------
    colours = [(10, 20, 30, 255), (40, 50, 60, 255),
               (70, 80, 90, 255), (100, 110, 120, 255)]
    panels = [np.full((40, 40, 4), c, dtype=np.uint8) for c in colours]
    quad = compose_quad(panels, gap_color=theme.hex_rgb(theme.scene_colors(theme.active_theme())["view_bg"]), gap=1)
    h = w = panels[0].shape[0] // 2
    chk("four panels tile to one image with a one-pixel gutter",
        quad.shape == (2 * h + 1, 2 * w + 1, 4)
        and quad.dtype == np.uint8,
        "shape=%s want=%s" % (quad.shape, (2 * h + 1, 2 * w + 1, 4)))
    # Reading order: current view top-left, Top X/Y beside it, Side Y/Z and
    # Front X/Z underneath. Checked at each tile's centre, which is where a
    # panel's own colour is unambiguous; `gap` steps over the gutter.
    mid, gap = h // 2, 1
    got = [tuple(int(v) for v in quad[y, x])
           for y, x in ((mid, mid), (mid, w + gap + mid),
                        (h + gap + mid, mid),
                        (h + gap + mid, w + gap + mid))]
    chk("the four panels land in reading order",
        got == colours, "got=%s" % got)
    _view_bg = theme.scene_colors(theme.active_theme())["view_bg"]
    chk("the gutter is the view background, not black",
        tuple(int(v) for v in quad[h, mid])[:3] == theme.hex_rgb(_view_bg)
        and tuple(int(v) for v in quad[mid, w])[:3] == theme.hex_rgb(_view_bg),
        "gutter=%s view-bg=%s" % (tuple(int(v) for v in quad[h, mid]),
                                  theme.hex_rgb(_view_bg)))

    # Nearest-neighbour halving, not a resample: a screenshot that averaged
    # two samples would invent pixels the renderer never produced, and the
    # check that sees it is a panel whose only values are 0 and 255.
    edge = np.zeros((8, 8, 4), dtype=np.uint8)
    edge[:, :4, :3] = 255
    edge[:, :, 3] = 255
    halved = compose_quad([edge] * 4)[..., :3]
    unique = sorted(set(int(v) for v in np.unique(halved)))
    chk("panels are halved by picking pixels, never by averaging them",
        unique == [0, 255], "values=%s" % unique)

    try:
        compose_quad(panels[:3])
        refused = False
    except ValueError:
        refused = True
    chk("a composed screenshot refuses anything but four panels", refused)

    # ---- the file ---------------------------------------------------------
    with tempfile.TemporaryDirectory() as tmp:
        path = str(Path(tmp) / "shot.png")
        image = np.zeros((6, 5, 4), dtype=np.uint8)
        image[0, 0] = (10, 20, 30, 255)
        written = save_png(path, image)
        back = QImage(written)
        chk("a screenshot is written as a readable PNG of its own size",
            back.width() == 5 and back.height() == 6
            and not back.isNull(),
            "%dx%d null=%s" % (back.width(), back.height(), back.isNull()))
        # pixel() is 0xAARRGGBB, so the channels come out in reverse order.
        px = back.pixel(0, 0)
        got = (px >> 16) & 0xFF, (px >> 8) & 0xFF, px & 0xFF
        chk("the pixels come back as they were written",
            got == (10, 20, 30), "got=%s" % (got,))

    # ---- the swap, and the put-back ---------------------------------------
    # The render needs GL and the swap does not, and the swap is the half that
    # can break the window: a panel camera left in place leaves the view turned,
    # and one left in the scene is a leak that grows with every screenshot.
    # `render` is replaced by a stub that reports what it was handed.
    live = win.canvas.view.camera
    scene = win.canvas.view.scene
    children_before = len(scene.children)
    handed = []

    def _fake_render(region=None, size=None, bgcolor=None, crop=None,
                    alpha=True):
        handed.append(win.canvas.view.camera)
        return np.zeros((4, 4, 4), dtype=np.uint8)

    real_render = win.canvas.render
    win.canvas.render = _fake_render
    try:
        out = win.canvas.render_view(0.0, 90.0)
    finally:
        win.canvas.render = real_render
    chk("a panel renders through its own camera, framed as the view is, and "
        "the view is put back",
        len(handed) == 1 and handed[0] is not live
        and handed[0].scale_factor == live.scale_factor
        and tuple(handed[0].center) == tuple(live.center)
        and win.canvas.view.camera is live
        and len(scene.children) == children_before
        and out.shape == (4, 4, 4),
        "handed=%d swapped=%s scale=%s centre=%s back=%s children %d->%d"
        % (len(handed), handed[0] is not live if handed else None,
           getattr(handed[0], "scale_factor", None) if handed else None,
           getattr(handed[0], "center", None) if handed else None,
           win.canvas.view.camera is live,
           children_before, len(scene.children)))

    # ---- the two buttons reach the handler with their own mode -------------
    shot_box = next(g for g in win.findChildren(QGroupBox)
                    if g.title() == "Screenshot")
    node = shot_box.parentWidget()
    while node is not None and node.objectName() != "popover":
        node = node.parentWidget()
    # findChildren, not a visibility filter: the popover is closed here, and a
    # control inside a closed panel is still a control.
    buttons = shot_box.findChildren(QPushButton)
    chk("the screenshot popover offers the two files it can write",
        node is not None
        and [b.text() for b in buttons]
        == ["Current view", "All 3 sides + current"],
        "buttons=%s in-popover=%s" % ([b.text() for b in buttons],
                                      node is not None))

    called, original = [], win._on_screenshot
    win._on_screenshot = lambda mode="current": called.append(mode)
    try:
        for btn in buttons:
            btn.click()
            app.processEvents()
    finally:
        win._on_screenshot = original
    chk("each button asks for its own file, in the order it is offered",
        called == ["current", "quad"], "modes=%s" % called)

    # A cancelled save must render nothing and write nothing: the dialog comes
    # first, so a cancelled one returns before any GL call -- which is exactly
    # why this path can be exercised here and the rendering one cannot.
    import app.ui.window as winmod

    shot_pop = next(p for p in win._popovers
                    if p._trigger.text() == "Screenshot")
    asked, real_dialog = [], winmod.QFileDialog

    class _Cancel:
        @staticmethod
        def getSaveFileName(parent, caption, default, pattern):
            asked.append(Path(default).name)
            return "", ""

    winmod.QFileDialog = _Cancel
    try:
        results = []
        for mode in ("current", "quad"):
            shot_pop._trigger.click()
            app.processEvents()
            results.append(win._on_screenshot(mode))
            app.processEvents()
    finally:
        winmod.QFileDialog = real_dialog
        win._close_popover()
        app.processEvents()
    chk("a cancelled save writes nothing and asks for its own file name",
        results == [0, 0]
        and asked == ["scene.png", "scene_all_views.png"]
        and not shot_pop.isVisible(),
        "returns=%s asked=%s open=%s"
        % (results, asked, shot_pop.isVisible()))
