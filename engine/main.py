"""Integer Loom entry point.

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
    parser = argparse.ArgumentParser(description="Integer Loom")
    parser.add_argument("--csv", default=None,
                        help="path to a carrier CSV (default: the size in "
                             "settings.json, generated on demand)")
    parser.add_argument("--size", type=int, default=None,
                        help="carrier size n<=N (default: settings, 1M)")
    parser.add_argument("--generate", action="store_true",
                        help="regenerate the carrier CSV first")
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
    from app.data.dataset_loader import (
        load_carrier, ensure_carrier, carrier_path_for_size,
        carrier_size_from_name, configured_carrier_size)
    from app.core.filter_engine import FilterEngine

    def announce(size):
        print("carrier n<=%d not found; generating it..." % size)

    if args.csv is not None:
        csv_path = Path(args.csv)
        if args.generate or not csv_path.exists():
            size = (args.size or carrier_size_from_name(csv_path)
                    or configured_carrier_size())
            from app.data.dataset_generator import main as gen_main
            print("generating carrier %s (n<=%d)..." % (csv_path, size))
            if gen_main(["--out", str(csv_path), "--max", str(size)]) != 0:
                return 1
    elif args.selftest or args.uitest:
        # The checks only need the shape of a carrier, and the 100k set keeps
        # them fast; the GUI gets the size the settings ask for.
        csv_path = ensure_carrier(args.size or 100_000, progress=announce)
    else:
        size = args.size or configured_carrier_size()
        if args.generate:
            print("regenerating carrier n<=%d ..." % size)
            from app.data.dataset_generator import generate_carrier
            csv_path = generate_carrier(size, carrier_path_for_size(size))
        else:
            csv_path = ensure_carrier(size, progress=announce)

    data = load_carrier(str(csv_path))
    engine = FilterEngine(data)

    if args.selftest:
        import selftest
        return selftest.run(engine, data)

    if args.uitest:
        import uitest
        return uitest.run(engine)

    from PySide6.QtWidgets import QApplication
    from app.ui.canvas import VolumeCanvas
    from app.ui.window import VolumeWindow, apply_ui_font
    from app.data.series_store import load as load_series

    try:
        restored = load_series(engine)
        if restored:
            print("restored %d saved series" % restored)
    except Exception as exc:
        # Not silent: a broken store used to look exactly like an empty one, and
        # that is how 24 saved series became unreachable with no trace.
        print("saved series not loaded: %s" % exc)
    app = QApplication.instance() or QApplication(sys.argv)
    apply_ui_font(app)
    win = VolumeWindow(engine, VolumeCanvas(engine),
                     carrier_path=str(csv_path))
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())