"""Point colours for the canvas: the count ramp and its translucency."""

import numpy as np

# The translucency of every point in the count cloud. One value for all ramps:
# the ramps are vispy's colormaps and differ only in hue, so a per-ramp alpha
# would be a knob that changes nothing the encoder relies on.
RAMP_ALPHA = 0.85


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

