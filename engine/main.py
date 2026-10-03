"""K(n) Explorer - 3D Arithmetic Volume Engine entry point.

Usage:
    python main.py [--csv path] [--selftest] [--uitest]

--selftest runs in headless mode: loads the dataset, verifies loader and
filter engine, prints layer counts and exits without opening the GUI.
--uitest builds the real window under an offscreen Qt platform and walks the
controls, the mouse schema and the two view modes.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main(argv=None):
    _here = Path(__file__).resolve().parent
    default_csv = _here / "datasets" / "spectral_geometry_dataset_100k.csv"
    parser = argparse.ArgumentParser(description="K(n) Explorer - Arithmetic Volume Engine")
    parser.add_argument("--csv", default=str(default_csv),
                        help="path to the spectral geometry dataset CSV "
                             "(default: fast 100k sample; pass the full 1M path to load it)")
    parser.add_argument("--generate", action="store_true",
                        help="regenerate the default dataset CSV first")
    parser.add_argument("--selftest", action="store_true",
                        help="run headless loader/filter checks and exit")
    parser.add_argument("--uitest", action="store_true",
                        help="build the window offscreen and check the Qt "
                             "chrome (action bar, point size, overlays) and exit")
    args = parser.parse_args(argv)

    sys.path.insert(0, str(_here))
    # The tests live in tests/ but import each other, and the engine, by
    # top-level name, so that directory has to be importable as well.
    sys.path.insert(0, str(_here / "tests"))
    from dataset_loader import load_dataset
    from filter_engine import FilterEngine

    csv_path = Path(args.csv)
    explicit = args.csv != str(default_csv)
    if args.generate or not csv_path.exists():
        from dataset_generator import main as gen_main
        if explicit:
            print("dataset not found (%s); running full generator..." % csv_path)
            ok = gen_main(["--out", str(csv_path)]) == 0
        else:
            print("default 100k dataset not found; generating it...")
            ok = gen_main(["--out", str(csv_path), "--max", "100000"]) == 0
        if not ok:
            return 1

    data = load_dataset(str(csv_path))
    engine = FilterEngine(data)

    if args.selftest:
        import selftest
        return selftest.run(engine, data)

    if args.uitest:
        import uitest
        return uitest.run(engine)

    from PySide6.QtWidgets import QApplication
    from vispy_canvas import VolumeCanvas
    from ui_main import VolumeWindow, apply_ui_font
    from fibre_store import load_fibres
    from series_store import load as load_series

    try:
        restored = load_series(engine)
        if restored:
            print("restored %d saved series" % restored)
    except Exception as exc:
        # Not silent: a broken store used to look exactly like an empty one, and
        # that is how 24 saved series became unreachable with no trace.
        print("saved series not loaded: %s" % exc)
    try:
        rays, _fail = load_fibres(engine)
        if rays:
            print("restored %d fibre set(s)" % rays)
    except Exception as exc:
        print("saved power rays not loaded: %s" % exc)

    app = QApplication.instance() or QApplication(sys.argv)
    apply_ui_font(app)
    win = VolumeWindow(engine, VolumeCanvas(engine),
                     dataset_path=str(csv_path))
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())