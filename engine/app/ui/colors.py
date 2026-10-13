"""Point colours for the canvas: the lightening blend and the count ramp."""

import numpy as np

# The translucency of every point in the count cloud. One value for all ramps:
# the ramps are vispy's colormaps and differ only in hue, so a per-ramp alpha
# would be a knob that changes nothing the encoder relies on.
RAMP_ALPHA = 0.85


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


def omega_color_table(z_max, colormap):
    """One (z_max, 4) RGBA row per count value, index value-1.

    `colormap` is a vispy colormap name; the translucency is `RAMP_ALPHA`. The
    caller (canvas) is responsible for caching the result keyed by
    (colormap, z_max) to avoid reallocation on every refresh.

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
    rgb = np.asarray(get_colormap(colormap).map(t), dtype=np.float64)[:, :3]
    return np.column_stack([rgb, np.full(z_max, RAMP_ALPHA)])

