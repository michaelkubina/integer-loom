"""Rule help: render docs/rule_help.md into the session's help dialog.

The markdown is the content and the only copy of it. This module reads it and
renders it -- as HTML for the dialog, and as the HTML the tests assert on.
What the help *claims* about the engine is checked in the selftest, against
this same markdown, so a column added to the loader without a line in the
document is caught rather than shipped undocumented.
"""

from pathlib import Path

HELP_PATH = Path(__file__).resolve().parents[2] / "docs" / "rule_help.md"


def get_help_markdown() -> str:
    """Load the rule help markdown document."""
    return HELP_PATH.read_text(encoding="utf-8")


def _session_series_md(engine) -> str:
    """The session's series as a markdown section, appended per open.

    Shared by both renderers so the dialog and the tests' HTML cannot describe
    different sessions.
    """
    if not engine.series:
        return ""
    lines = ["- `%s` (%d members)  —  `in_series('%s')`"
             % (name, len(engine.series[name]), name)
             for name in sorted(engine.series)]
    return "\n\n## Current Session Series\n\n" + "\n".join(lines) + "\n"


def build_html(engine):
    """Render the help for this session as HTML, the string the tests read."""
    import markdown
    text = get_help_markdown() + _session_series_md(engine)
    return markdown.markdown(text, extensions=['tables', 'fenced_code'])


def build_dialog(engine, parent=None):
    """The help dialog: markdown rendered dark, built for this session."""
    from PySide6.QtWidgets import QDialog, QTextBrowser, QVBoxLayout
    from PySide6.QtGui import QPalette, QColor
    from app.ui import theme
    from app.ui.window import VERSION
    c = theme.chrome_colors(theme.active_theme())
    font = c.get("font", "8pt monospace")
    dlg = QDialog(parent)
    dlg.setWindowTitle("Search Bar Help — Integer Loom %s" % VERSION)
    dlg.resize(880, 680)
    dlg.setModal(True)
    layout = QVBoxLayout(dlg)
    browser = QTextBrowser()
    browser.setOpenExternalLinks(False)

    html = build_html(engine)
    css = f"""
        body {{ background-color: {c['background']}; color: {c['color']}; {font}
                margin: 0; padding: 0; }}
        html {{ background-color: {c['background']}; }}
        table {{ border-collapse: collapse; width: 100%; }}
        th, td {{ border: 1px solid {c['border']}; padding: 4px 8px; }}
        th {{ background-color: {c['border']}; color: {c['color']}; }}
        h1, h2, h3, h4 {{ color: {c['color']}; {font} }}
        code {{ background-color: {c['border']}; color: {c['color']}; padding: 2px 4px; border-radius: 3px; {font} }}
        pre {{ background-color: {c['border']}; color: {c['color']}; padding: 8px; overflow: auto; {font} }}
        a {{ color: {c['color']}; }}
    """
    dark_html = f"<html><head><style>{css}</style></head>" \
                f"<body>{html}</body></html>"
    browser.setHtml(dark_html)
    browser.setStyleSheet(f"""
        QTextBrowser {{
            background-color: {c['background']};
            color: {c['color']};
        }}
    """)
    browser.viewport().setStyleSheet(f"background-color: {c['background']};")
    browser.viewport().setAutoFillBackground(True)
    pal = browser.viewport().palette()
    pal.setColor(QPalette.Base, QColor(c['background']))
    pal.setColor(QPalette.Text, QColor(c['color']))
    browser.viewport().setPalette(pal)
    browser.document().setDefaultStyleSheet(css)

    layout.addWidget(browser)
    dlg.help_view = browser  # for tests

    stylesheet = (
        "QDialog{{ background:{0}; }}"
        "h2{{ color:{4}; }}"
        "code{{ color:{4}; }}"
        "QPushButton{{ background:{0}; color:{1}; border:1px solid {2}; border-radius:3px; {3} }}"
        "QPushButton:hover{{ background:{5}; }}"
        "QScrollBar:vertical{{ background:transparent; width:11px; margin:0; }}"
        "QScrollBar::handle:vertical{{ background:{0}; border-radius:5px; min-height:24px; }}"
        "QScrollBar::add-line, QScrollBar::sub-line{{ height:0; width:0; }}"
        "QScrollBar::add-page, QScrollBar::sub-page{{ background:transparent; }}"
    ).format(c['background'], c['color'], c['border'], font, c['color'],
             c['hover_bg'])
    dlg.setStyleSheet(stylesheet)
    dlg.setObjectName("ruleHelp")
    return dlg