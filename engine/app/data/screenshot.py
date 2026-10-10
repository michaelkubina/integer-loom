"""Screenshot files: composing the views into one image, and writing a PNG.

Pure functions over uint8 RGBA arrays, deliberately free of GL: the canvas
renders, this module tiles and writes. That split is what lets the composition
and the file format be checked without a rendering context, which the offscreen
test environment has none of.

The rendering itself is `VolumeCanvas.render_frame` (the view as it stands) and
`VolumeCanvas.render_view` (one declared cube angle); both hand back
`(h, w, 4)` uint8.
"""

from __future__ import annotations

import numpy as np
from PySide6.QtGui import QImage


def hex_rgb(text):
    """(r, g, b) for a "#rrggbb" colour, the form canvas.VIEW_BG is declared in."""
    digits = str(text).lstrip("#")
    if len(digits) != 6:
        raise ValueError("not a #rrggbb colour: %r" % (text,))
    return tuple(int(digits[i:i + 2], 16) for i in (0, 2, 4))


def compose_quad(panels, gap_color=(0, 0, 0), gap=1):
    """Four views as one 2x2 image, separated by a `gap`-pixel gutter.

    Reading order, row by row: the current view, then Top X/Y beside it, then
    Side Y/Z and Front X/Z underneath -- so the picture you were looking at is
    the one you read first and the three planes are arranged around it.

    Every panel is halved (nearest-neighbour, so no invented pixel averages
    two samples) before it is tiled, which keeps a composed screenshot about
    the size of a single one and the four tiles equal whatever they were
    rendered at.

    Raises ValueError unless there are exactly four equally shaped RGBA
    panels: a compose that silently dropped or stretched one would be a file
    that lies about what was rendered.
    """
    if len(panels) != 4:
        raise ValueError("a composed screenshot needs 4 panels, got %d"
                         % len(panels))
    tiles = []
    for i, panel in enumerate(panels):
        arr = np.asarray(panel, dtype=np.uint8)
        if arr.ndim != 3 or arr.shape[2] != 4:
            raise ValueError("panel %d is not an (h, w, 4) RGBA image: %s"
                             % (i, arr.shape))
        tiles.append(arr[::2, ::2])
    h, w = tiles[0].shape[:2]
    for i, tile in enumerate(tiles):
        if tile.shape[:2] != (h, w):
            raise ValueError("panel %d is %s, the others are %s"
                             % (i, tile.shape[:2], (h, w)))
    fill = tuple(int(c) for c in gap_color)
    if len(fill) == 3:
        fill = fill + (255,)
    out = np.empty((2 * h + gap, 2 * w + gap, 4), dtype=np.uint8)
    out[...] = fill
    out[0:h, 0:w] = tiles[0]
    out[0:h, w + gap:] = tiles[1]
    out[h + gap:, 0:w] = tiles[2]
    out[h + gap:, w + gap:] = tiles[3]
    return out


def save_png(path, image):
    """Write an RGBA array to `path` as a PNG. Raises OSError on failure.

    `tobytes` rather than wrapping the array's own buffer: the image is often a
    local, and a QImage that outlives the array it points at writes whatever
    the buffer happens to hold afterwards.
    """
    arr = np.asarray(image, dtype=np.uint8)
    if arr.ndim != 3 or arr.shape[2] != 4:
        raise ValueError("not an (h, w, 4) RGBA image: %s" % (arr.shape,))
    h, w = arr.shape[:2]
    img = QImage(arr.tobytes(), w, h, 4 * w, QImage.Format_RGBA8888)
    if not img.save(str(path), "PNG"):
        raise OSError("could not write %s" % path)
    return str(path)
