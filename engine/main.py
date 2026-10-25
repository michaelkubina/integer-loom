"""Integer Loom entry point.

Usage:
    python main.py [--size N] [--generate] [--selftest] [--uitest]

--selftest runs in headless mode: loads the carrier, verifies loader and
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
    parser.add_argument("--size", type=int, default=None,
                        help="total carrier size n<=N (default: settings)")
    parser.add_argument("--generate", action="store_true",
                        help="regenerate the carrier and all custom datasets")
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
        load_carrier, ensure_carrier, configured_total_carrier_size)
    from app.core.filter_engine import FilterEngine

    def announce(size):
        print("carrier n<=%d not found; generating it..." % size)

    total = args.size or configured_total_carrier_size()
    if args.generate:
        print("regenerating carrier n<=%d and its datasets ..." % total)
        csv_path = ensure_carrier(total, force=True)
        from app.data import dataset_generators
        dataset_generators.regenerate_everything(total)
    else:
        csv_path = ensure_carrier(total, progress=announce)

    # The app always ingests the configured slice; the checks load the whole
    # total so they see the full carrier whatever the loaded setting says.
    data = load_carrier(size=total,
                        limit=total if args.selftest else None)
    engine = FilterEngine(data)

    if args.selftest:
        import selftest
        return selftest.run(engine, data)

    if args.uitest:
        # The checks exercise the series store, and the window saves it on
        # close. Run against a scratch copy so the real set survives the suite.
        import shutil
        import tempfile
        from app.data import series_store
        real_dir = series_store.SERIES_DIR
        series_store.SERIES_DIR = Path(tempfile.mkdtemp(prefix="uitest-series-"))
        try:
            for src in real_dir.glob("*.txt"):
                shutil.copy2(src, series_store.SERIES_DIR / src.name)
            import uitest
            return uitest.run(engine)
        finally:
            shutil.rmtree(series_store.SERIES_DIR, ignore_errors=True)
            series_store.SERIES_DIR = real_dir

    from app.data.series_store import load as load_series
    try:
        restored = load_series(engine)
        if restored:
            print("restored %d saved series" % restored)
    except Exception as exc:
        # Not silent: a broken store must not look exactly like an empty one.
        print("saved series not loaded: %s" % exc)

    from PySide6.QtWidgets import QApplication
    from app.ui.canvas import VolumeCanvas
    from app.ui.window import VolumeWindow
    app = QApplication.instance() or QApplication(sys.argv)
    win = VolumeWindow(engine, VolumeCanvas(engine),
                     carrier_path=str(csv_path))
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())