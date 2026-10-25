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
    """The session's series as a markdown section, appended per open."""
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
    c = theme.chrome_colors(theme.active_theme())
    font = theme.active_font()
    dlg = QDialog(parent)
    dlg.setWindowTitle("Integer Loom Help")
    dlg.resize(880, 680)
    dlg.setModal(True)
    layout = QVBoxLayout(dlg)
    browser = QTextBrowser()
    browser.setOpenExternalLinks(False)

    html = build_html(engine)
    css = f"""
        body {{ background-color: {c['background']}; color: {c['color']}; {font}
                margin: 0; padding: 12px 16px; line-height: 1.4; }}
        html {{ background-color: {c['background']}; }}
        table {{ border-collapse: collapse; width: 100%; margin: 8px 0 16px 0; }}
        thead tr {{ background-color: {c['border']}; }}
        th {{ border: 1px solid {c['border']}; padding: 6px 10px; text-align: left; font-weight: 600; }}
        td {{ border: 1px solid {c['border']}; padding: 4px 10px; }}
        tbody tr:nth-child(even) {{ background-color: rgba(255,255,255,0.02); }}
        tbody tr:hover {{ background-color: rgba(255,255,255,0.04); }}
        h1, h2, h3, h4 {{ color: {c['color']}; {font} margin-top: 18px; margin-bottom: 10px; }}
        code {{ background-color: {c['border']}; color: {c['color']}; padding: 2px 4px; border-radius: 3px; {font} }}
        pre {{ background-color: {c['border']}; color: {c['color']}; padding: 8px; overflow: auto; {font} border: 1px solid {c['border']}; border-radius: 3px; }}
        a {{ color: {c['color']}; }}
        p {{ margin: 6px 0; }}
        ul, ol {{ margin: 6px 0 12px 20px; }}
        li {{ margin: 2px 0; }}
    """
    dark_html = f"<html><head><style>{css}</style></head>" \
                f"<body>{html}</body></html>"
    browser.setHtml(dark_html)
    # The widget around the document is styled by QTextBrowser in the .qss; the
    # viewport inside it is not reachable by that selector, so it is painted
    # directly. The HTML itself is not Qt and is styled by the block above.
    browser.viewport().setStyleSheet(f"background-color: {c['background']};")
    browser.viewport().setAutoFillBackground(True)
    pal = browser.viewport().palette()
    pal.setColor(QPalette.Base, QColor(c['background']))
    pal.setColor(QPalette.Text, QColor(c['color']))
    browser.viewport().setPalette(pal)
    browser.document().setDefaultStyleSheet(css)

    layout.addWidget(browser)
    dlg.help_view = browser  # for tests
    return dlg