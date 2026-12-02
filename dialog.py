# Report PDF Export - QGIS plugin
# Copyright (C) 2026 COFT
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version. See the LICENSE file for details.

"""Plugin window in the COFT style, with language selection (DE / FR / EN)."""

import os
import re

from qgis.PyQt.QtCore import QEvent, QRectF, QSize, Qt, QTimer, QUrl, pyqtSignal
from qgis.PyQt.QtGui import QColor, QDesktopServices, QFontDatabase, QIcon, QPainter
from qgis.PyQt.QtWidgets import (
    QDialog, QFileDialog, QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel,
    QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QStackedWidget,
    QToolButton, QVBoxLayout, QWidget,
)
from qgis.core import QgsProject, QgsReport, QgsReportSectionFieldGroup, QgsSettings

from . import export_engine as engine
from .i18n import LANGUAGES, default_language, save_language, tr

HERE = os.path.dirname(__file__)
FLAGS = {
    "de": os.path.join(HERE, "flags", "flag_DE_AT.svg"),
    "fr": os.path.join(HERE, "flags", "flag_FR.svg"),
    "en": os.path.join(HERE, "flags", "flag_UK.svg"),
}
LAST_FOLDER_KEY = "report_pdf_export/last_folder"

# Colours taken from the COFT QField plugins
GREEN = "#80cc28"
# Same font as the QField plugins on Windows (system font Segoe UI); the others are
# fallbacks for macOS and Linux. QGIS itself uses the older "MS Shell Dlg 2".
FONT_FAMILIES = ["Segoe UI", "Noto Sans", "Helvetica Neue", "Arial"]
STYLE = f"""
QFrame#card {{ background: #ffffff; border-radius: 12px; }}
QFrame#header {{ background: #212121; border-top-left-radius: 12px; border-top-right-radius: 12px; }}
QLabel#title {{ color: #ffffff; font-size: 15px; font-weight: bold; }}
QToolButton#flag {{ background: transparent; border: 1px solid #606060; border-radius: 5px; }}
QToolButton#flag:hover {{ border-color: #9a9a9a; }}
QToolButton#flag:checked {{ background: #42513b; border: 2px solid {GREEN}; }}
QToolButton#close {{ background: transparent; border: none; color: #ff6464;
                     font-size: 22px; font-weight: bold; }}
QToolButton#close:hover {{ background: #333333; border-radius: 6px; }}
QToolButton#close:disabled {{ color: #999999; }}
QLabel#heading {{ color: #1f1f1f; font-size: 15px; font-weight: bold; }}
QLabel#text {{ color: #333333; font-size: 13px; }}
QLabel#strong {{ color: #1f1f1f; font-size: 13px; font-weight: bold; }}
QLabel#hint {{ color: #555555; font-size: 13px; }}
QScrollArea, QWidget#rows {{ background: transparent; border: none; }}
QFrame#row {{ background: #353535; border-radius: 5px; }}
QFrame#row[alt="true"] {{ background: #404040; }}
QFrame#row:hover {{ background: #4a4a4a; }}
QLabel#rowName {{ color: #f7f8fa; font-size: 14px; font-weight: bold; }}
QLabel#rowSub {{ color: #c8ccd2; font-size: 12px; }}
QLabel#check {{ background: #2a2a2a; border: 2px solid #8a8a8a; border-radius: 4px;
                color: transparent; font-size: 15px; font-weight: bold; }}
QLabel#check[checked="true"] {{ background: {GREEN}; border: 2px solid {GREEN}; color: #ffffff; }}
QPushButton#action {{ background: #e0e0e0; color: #1f1f1f; border: none; border-radius: 14px;
                      min-height: 40px; font-size: 13px; padding: 0 16px; }}
QPushButton#action:hover {{ background: #d5d5d5; }}
QPushButton#action:pressed {{ background: #c8c8c8; }}
QPushButton#action:disabled {{ background: #efefef; color: #a0a0a0; }}
QPlainTextEdit {{ background: #f4f4f4; color: #333333; border: 1px solid #dddddd; border-radius: 6px;
                  font-family: Consolas, monospace; font-size: 11px; }}
"""


def _shadow(widget, blur=10, dy=2, alpha=70):
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(blur)
    effect.setOffset(0, dy)
    effect.setColor(QColor(0, 0, 0, alpha))
    widget.setGraphicsEffect(effect)


def _style_with_font():
    """The style sheet, led by the first font of FONT_FAMILIES installed on this computer."""
    try:
        available = set(QFontDatabase.families())    # Qt 6
    except TypeError:
        available = set(QFontDatabase().families())  # Qt 5
    family = next((name for name in FONT_FAMILIES if name in available), "")
    # The style sheet sets font sizes; the family therefore has to be set here as
    # well, otherwise Qt falls back to the QGIS font.
    return (f'QWidget {{ font-family: "{family}"; }}\n' if family else "") + STYLE


def _repolish(widget):
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def _label(object_name, wrap=True):
    label = QLabel()
    label.setObjectName(object_name)
    label.setWordWrap(wrap)
    return label


def _button(slot):
    button = QPushButton()
    button.setObjectName("action")
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.clicked.connect(slot)
    _shadow(button, blur=8, dy=2, alpha=60)
    return button


def _global_point(event):
    """Mouse position on screen; Qt 6 renamed globalPos() to globalPosition()."""
    if hasattr(event, "globalPosition"):
        return event.globalPosition().toPoint()
    return event.globalPos()


def _breakable(text):
    """Lets long paths wrap at folder separators instead of widening the window."""
    return text.replace("\\", "\\​").replace("/", "/​")


def _grouping_fields(section, result=None):
    """Field names the report is grouped by, outermost first."""
    result = [] if result is None else result
    for child in section.childSections():
        if isinstance(child, QgsReportSectionFieldGroup) and child.field() and child.field() not in result:
            result.append(child.field())
        _grouping_fields(child, result)
    return result


class ProgressStripe(QWidget):
    """
    Green progress bar drawn by the plugin itself.

    QProgressBar repaints itself immediately on every new value; inside this
    window (which has a drop shadow) those repaints do not reach the screen,
    so the bar stayed empty while the percentage kept counting.
    """

    def __init__(self):
        super().__init__()
        self.setFixedHeight(12)
        self._minimum, self._maximum, self._value = 0, 100, 0
        self._busy_position = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(30)
        self._timer.timeout.connect(self._advance_busy)

    def minimum(self):
        return self._minimum

    def maximum(self):
        return self._maximum

    def value(self):
        return self._value

    def setRange(self, minimum, maximum):  # noqa: N802 - same name as QProgressBar
        self._minimum, self._maximum = minimum, maximum
        if maximum <= minimum:
            self._timer.start()
        else:
            self._timer.stop()
        self.update()

    def setValue(self, value):  # noqa: N802 - same name as QProgressBar
        self._value = value
        self.update()

    def _advance_busy(self):
        self._busy_position = (self._busy_position + 0.015) % 1.0
        self.update()

    def hideEvent(self, event):
        self._timer.stop()
        super().hideEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        rect = QRectF(self.rect())
        radius = rect.height() / 2
        painter.setBrush(QColor("#e6e6e6"))
        painter.drawRoundedRect(rect, radius, radius)
        painter.setBrush(QColor(GREEN))
        if self._maximum > self._minimum:
            share = (self._value - self._minimum) / (self._maximum - self._minimum)
            share = max(0.0, min(1.0, share))
            if share > 0:
                width = max(rect.height(), rect.width() * share)
                painter.drawRoundedRect(QRectF(0, 0, width, rect.height()), radius, radius)
        else:
            # unknown total (e.g. while counting pages): a short segment runs from left to right
            segment = rect.width() * 0.25
            x = (rect.width() + segment) * self._busy_position - segment
            painter.setClipRect(rect)
            painter.drawRoundedRect(QRectF(x, 0, segment, rect.height()), radius, radius)
        painter.end()


class ReportRow(QFrame):
    """One report in the list: check mark, name and grouping."""

    clicked = pyqtSignal(object)

    def __init__(self, report, alternate):
        super().__init__()
        self.report = report
        self.setObjectName("row")
        self.setProperty("alt", "true" if alternate else "false")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(58)

        self.check = QLabel("✓")
        self.check.setObjectName("check")
        self.check.setFixedSize(24, 24)
        self.check.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.name = _label("rowName")
        self.name.setText(report.name())
        self.sub = _label("rowSub")

        text = QVBoxLayout()
        text.setSpacing(2)
        text.addWidget(self.name)
        text.addWidget(self.sub)
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 8, 12, 8)
        row.setSpacing(12)
        row.addWidget(self.check, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addLayout(text, 1)

    def set_checked(self, checked):
        self.check.setProperty("checked", "true" if checked else "false")
        _repolish(self.check)

    def retranslate(self, lang):
        fields = _grouping_fields(self.report)
        self.sub.setText(tr(lang, "grouped_by", fields=" › ".join(fields)) if fields else tr(lang, "no_grouping"))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self)
        super().mousePressEvent(event)


class ReportExportDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setModal(True)
        self.setStyleSheet(_style_with_font())
        self.setMinimumSize(460, 560)
        self.setMaximumWidth(760)
        self.resize(500, 680)

        self.lang = default_language()
        self.rows = []
        self.selected = None
        self.busy = False
        self.cancel_requested = False
        self.state = ("select",)
        self.last_pdf = ""
        self._drag_offset = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)
        card = QFrame()
        card.setObjectName("card")
        _shadow(card, blur=24, dy=4, alpha=90)
        outer.addWidget(card)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._build_header())

        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_select_page())
        self.pages.addWidget(self._build_progress_page())
        self.pages.addWidget(self._build_result_page())
        layout.addWidget(self.pages, 1)

        self._load_reports()
        self.retranslate()

    # ---------------------------------------------------------------- layout

    def _build_header(self):
        self.header = QFrame()
        self.header.setObjectName("header")
        self.header.setFixedHeight(52)
        self.header.installEventFilter(self)
        row = QHBoxLayout(self.header)
        row.setContentsMargins(16, 0, 8, 0)
        row.setSpacing(6)

        self.title = _label("title", wrap=False)
        self.title.setMinimumWidth(40)
        self.title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.title.installEventFilter(self)
        row.addWidget(self.title, 1)

        self.flag_buttons = {}
        for lang in LANGUAGES:
            button = QToolButton()
            button.setObjectName("flag")
            button.setCheckable(True)
            button.setFixedSize(34, 34)
            button.setIcon(QIcon(FLAGS[lang]))
            button.setIconSize(QSize(25, 18))
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setToolTip(tr(lang, "language_name"))
            button.clicked.connect(lambda _checked=False, code=lang: self.set_language(code))
            self.flag_buttons[lang] = button
            row.addWidget(button)

        row.addSpacing(4)
        self.close_button = QToolButton()
        self.close_button.setObjectName("close")
        self.close_button.setText("✕")
        self.close_button.setFixedSize(40, 40)
        self.close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_button.clicked.connect(self.reject)
        row.addWidget(self.close_button)
        return self.header

    @staticmethod
    def _page():
        page = QWidget()
        column = QVBoxLayout(page)
        column.setContentsMargins(20, 18, 20, 20)
        column.setSpacing(10)
        return page, column

    def _build_select_page(self):
        page, column = self._page()
        self.select_heading = _label("heading")
        self.select_intro = _label("text")
        self.found_label = _label("strong")
        column.addWidget(self.select_heading)
        column.addWidget(self.select_intro)
        column.addSpacing(6)
        column.addWidget(self.found_label)
        self.empty_label = _label("hint")
        column.addWidget(self.empty_label)

        self.rows_widget = QWidget()
        self.rows_widget.setObjectName("rows")
        self.rows_layout = QVBoxLayout(self.rows_widget)
        self.rows_layout.setContentsMargins(0, 0, 0, 0)
        self.rows_layout.setSpacing(3)
        self.rows_layout.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(self.rows_widget)
        column.addWidget(scroll, 1)

        self.selected_label = _label("strong")
        column.addWidget(self.selected_label)
        column.addSpacing(4)
        self.export_button = _button(self.start_export)
        column.addWidget(self.export_button)
        return page

    def _build_progress_page(self):
        page, column = self._page()
        self.progress_heading = _label("heading")
        self.progress_report = _label("strong")
        self.progress_bar = ProgressStripe()
        self.progress_status = _label("text")
        column.addWidget(self.progress_heading)
        column.addWidget(self.progress_report)
        column.addSpacing(8)
        column.addWidget(self.progress_bar)
        column.addWidget(self.progress_status)
        column.addStretch(1)
        self.cancel_button = _button(self.request_cancel)
        column.addWidget(self.cancel_button)
        return page

    def _build_result_page(self):
        page, column = self._page()
        self.result_heading = _label("heading")
        self.result_text = _label("text")
        self.result_text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.details_label = _label("strong")
        self.details_text = QPlainTextEdit()
        self.details_text.setReadOnly(True)
        self.details_text.setMaximumHeight(150)
        column.addWidget(self.result_heading)
        column.addWidget(self.result_text)
        column.addSpacing(6)
        column.addWidget(self.details_label)
        column.addWidget(self.details_text)
        column.addStretch(1)
        self.open_pdf_button = _button(self.open_pdf)
        self.open_folder_button = _button(self.open_folder)
        self.again_button = _button(self.show_selection)
        for button in (self.open_pdf_button, self.open_folder_button, self.again_button):
            column.addWidget(button)
        return page

    # ----------------------------------------------------------------- reports

    def _load_reports(self):
        manager = QgsProject.instance().layoutManager()
        reports = sorted((layout for layout in manager.layouts() if isinstance(layout, QgsReport)),
                         key=lambda report: report.name().lower())
        for index, report in enumerate(reports):
            row = ReportRow(report, alternate=index % 2 == 1)
            row.clicked.connect(self._select_row)
            self.rows_layout.insertWidget(self.rows_layout.count() - 1, row)
            self.rows.append(row)
        if self.rows:
            self._select_row(self.rows[0])

    def _select_row(self, row):
        self.selected = row
        for other in self.rows:
            other.set_checked(other is row)
        self._update_selection_text()

    def select_report(self, name):
        """Selects a report by name (used by tests)."""
        for row in self.rows:
            if row.report.name() == name:
                self._select_row(row)
                return True
        return False

    def _update_selection_text(self):
        if self.selected:
            self.selected_label.setText(tr(self.lang, "selected", name=self.selected.report.name()))
        else:
            self.selected_label.setText(tr(self.lang, "selected_none"))
        self.export_button.setEnabled(self.selected is not None)

    # ------------------------------------------------------------- language

    def set_language(self, lang):
        self.lang = lang
        save_language(lang)
        self.retranslate()

    def retranslate(self):
        t = lambda key, **v: tr(self.lang, key, **v)  # noqa: E731
        for code, button in self.flag_buttons.items():
            button.setChecked(code == self.lang)
        self.setWindowTitle(t("title"))
        self.title.setText(t("title"))
        self.close_button.setToolTip(t("close"))

        self.select_heading.setText(t("heading_select"))
        self.select_intro.setText(t("intro_select"))
        count = len(self.rows)
        self.found_label.setText(t("found_one") if count == 1 else t("found_many", n=count))
        self.found_label.setVisible(count > 0)
        self.empty_label.setText(t("none_found"))
        self.empty_label.setVisible(count == 0)
        self.selected_label.setVisible(count > 0)
        for row in self.rows:
            row.retranslate(self.lang)
        self._update_selection_text()
        self.export_button.setText(t("export"))

        self.progress_heading.setText(t("heading_progress"))
        self.cancel_button.setText(t("cancel"))
        self.open_pdf_button.setText(t("open_pdf"))
        self.open_folder_button.setText(t("open_folder"))
        self.again_button.setText(t("again"))
        self.details_label.setText(t("details"))
        self._render_state()

    def _render_state(self):
        """Shows the current page and its texts in the chosen language."""
        kind = self.state[0]
        if kind == "select":
            self.pages.setCurrentIndex(0)
        elif kind == "progress":
            self.pages.setCurrentIndex(1)
            _, phase, page, total = self.state
            self.progress_report.setText(self.selected.report.name() if self.selected else "")
            self.progress_status.setText(self._progress_text(phase, page, total))
        elif kind == "result":
            self.pages.setCurrentIndex(2)
            self._render_result(*self.state[1:])

    def _progress_text(self, phase, page, total):
        t = lambda key, **v: tr(self.lang, key, **v)  # noqa: E731
        if self.cancel_requested:
            return t("canceling")
        if phase == engine.PHASE_COUNTING:
            return t("counting")
        if phase == engine.PHASE_SAVING:
            return t("saving")
        if total:
            percent = round(100 * min(page, total) / total)
            key = "rendering" if phase == engine.PHASE_RENDERING else "page_done"
            return t(key, page=page, total=total, percent=percent)
        return t("rendering_unknown" if phase == engine.PHASE_RENDERING else "page_done_unknown", page=page)

    def _render_result(self, code, detail, pages, path):
        t = lambda key, **v: tr(self.lang, key, **v)  # noqa: E731
        ok = code == engine.SUCCESS
        if ok:
            self.result_heading.setText(t("heading_done"))
            path = _breakable(path)
            self.result_text.setText(t("done_text_one", path=path) if pages == 1
                                     else t("done_text", pages=pages, path=path))
        elif code == engine.CANCELED:
            self.result_heading.setText(t("heading_canceled"))
            self.result_text.setText(t("canceled_text"))
        else:
            self.result_heading.setText(t("heading_error"))
            self.result_text.setText(t("err_" + code))
        show_details = not ok and code != engine.CANCELED and bool(detail)
        self.details_label.setVisible(show_details)
        self.details_text.setVisible(show_details)
        self.details_text.setPlainText(detail if show_details else "")
        self.details_text.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.open_pdf_button.setVisible(ok)
        self.open_folder_button.setVisible(ok)
        self.again_button.setText(t("again") if ok else t("back"))

    # --------------------------------------------------------------- export

    def _default_path(self):
        folder = QgsSettings().value(LAST_FOLDER_KEY, "", type=str)
        if not folder or not os.path.isdir(folder):
            project_path = QgsProject.instance().absolutePath()
            folder = project_path if project_path and os.path.isdir(project_path) else os.path.expanduser("~")
        name = re.sub(r'[\\/:*?"<>|]+', "_", self.selected.report.name()).strip() or "report"
        return os.path.join(folder, name + ".pdf")

    def start_export(self):
        if not self.selected or self.busy:
            return
        output_path, _ = QFileDialog.getSaveFileName(
            self, tr(self.lang, "save_title"), self._default_path(), tr(self.lang, "pdf_filter"))
        if not output_path:
            return
        if not output_path.lower().endswith(".pdf"):
            output_path += ".pdf"
        QgsSettings().setValue(LAST_FOLDER_KEY, os.path.dirname(output_path))

        problem, detail = engine.check_target_writable(output_path)
        if problem:
            self._show_result(problem, detail, 0, output_path)
            return

        self.busy = True
        self.cancel_requested = False
        self.cancel_button.setEnabled(True)
        self.close_button.setEnabled(False)
        self.progress_bar.setRange(0, 0)
        self.state = ("progress", engine.PHASE_COUNTING, 0, 0)
        self._render_state()
        try:
            result = engine.export_report_to_pdf(
                self.selected.report, output_path, self._on_progress, lambda: self.cancel_requested)
        finally:
            self.busy = False
            self.progress_bar.setRange(0, 1)  # stops the running segment
            self.close_button.setEnabled(True)
        self._show_result(result.code, result.detail, result.pages, output_path)

    def _on_progress(self, phase, page, total):
        if phase == engine.PHASE_COUNTING or not total:
            self.progress_bar.setRange(0, 0)
        else:
            self.progress_bar.setRange(0, total)
            done = page if phase in (engine.PHASE_PAGE_DONE, engine.PHASE_SAVING) else page - 1
            self.progress_bar.setValue(max(0, min(done, total)))
        self.state = ("progress", phase, page, total)
        self._render_state()

    def request_cancel(self):
        if self.busy:
            self.cancel_requested = True
            self.cancel_button.setEnabled(False)
            self._render_state()

    def _show_result(self, code, detail, pages, path):
        self.last_pdf = path if code == engine.SUCCESS else ""
        self.state = ("result", code, detail, pages, path)
        self._render_state()

    def show_selection(self):
        self.state = ("select",)
        self._render_state()

    def open_pdf(self):
        if self.last_pdf:
            QDesktopServices.openUrl(QUrl.fromLocalFile(self.last_pdf))

    def open_folder(self):
        if self.last_pdf:
            QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(self.last_pdf)))

    # ------------------------------------------------------- window behaviour

    def reject(self):
        # Esc and the close button cancel a running export instead of closing.
        if self.busy:
            self.request_cancel()
            return
        super().reject()

    def closeEvent(self, event):
        if self.busy:
            self.request_cancel()
            event.ignore()
            return
        super().closeEvent(event)

    def eventFilter(self, watched, event):
        # The window has no system title bar, so it is moved by dragging the header.
        # getattr: Qt already sends events while the header is still being built.
        if watched is getattr(self, "header", None) or watched is getattr(self, "title", None):
            if event.type() == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
                self._drag_offset = _global_point(event) - self.frameGeometry().topLeft()
                return True
            if event.type() == QEvent.Type.MouseMove and self._drag_offset is not None:
                self.move(_global_point(event) - self._drag_offset)
                return True
            if event.type() == QEvent.Type.MouseButtonRelease:
                self._drag_offset = None
        return super().eventFilter(watched, event)
