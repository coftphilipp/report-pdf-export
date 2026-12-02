# Report PDF Export - QGIS plugin
# Copyright (C) 2026 COFT
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version. See the LICENSE file for details.

"""
Export engine: renders a QGIS report page by page into one PDF.

This module contains no user interface. It reports progress through a
callback and returns result codes, so the dialog can show every message in
the language the user has chosen.

Why render manually?
For some reports, the built-in PDF export reports completion very early,
although QGIS keeps writing the PDF for a long time afterwards. Here the
report is first walked through once without drawing to count the exact
number of pages, then every page is rendered on its own, so the progress
shown is always real.

Problems that do not stop the export (for example a page size that cannot
be converted) are written to the QGIS message log under "Report PDF Export".
"""

import os
import tempfile
import traceback

from qgis.PyQt.QtCore import QCoreApplication, QMarginsF, QSizeF
from qgis.PyQt.QtGui import QPainter, QPdfWriter
from qgis.core import Qgis, QgsLayoutExporter, QgsMessageLog, QgsUnitTypes

LOG_TAG = "Report PDF Export"

# Result codes (the dialog turns them into translated messages)
SUCCESS = "success"
CANCELED = "canceled"
FOLDER_MISSING = "folder_missing"
FILE_LOCKED = "file_locked"
FILE_NOT_WRITABLE = "file_not_writable"
FOLDER_NOT_WRITABLE = "folder_not_writable"
START_FAILED = "start_failed"
INVALID_SECTION = "invalid_section"
NO_SECTIONS = "no_sections"
PDF_OPEN_FAILED = "pdf_open_failed"
NEW_PAGE_FAILED = "new_page_failed"
SAVE_LOCKED = "save_locked"
SAVE_FAILED = "save_failed"
UNEXPECTED = "unexpected"

# Progress phases passed to the progress callback
PHASE_COUNTING = "counting"
PHASE_RENDERING = "rendering"
PHASE_PAGE_DONE = "page_done"
PHASE_SAVING = "saving"


class ExportResult:
    def __init__(self, code, detail="", pages=0):
        self.code = code
        self.detail = detail
        self.pages = pages

    @property
    def ok(self):
        return self.code == SUCCESS


def _log(context, error):
    """Records a problem that does not stop the export in the QGIS message log."""
    QgsMessageLog.logMessage(f"{context}: {error}", LOG_TAG, Qgis.MessageLevel.Warning)


def _process_events():
    QCoreApplication.processEvents()


def check_target_writable(output_path):
    """
    Checks before exporting whether the target PDF can be written.

    On Windows a PDF that is still open in a PDF viewer is usually locked.
    Without this check the export would only fail at the very end.
    Returns (None, "") when everything is fine, otherwise (code, detail).
    """
    output_dir = os.path.dirname(os.path.abspath(output_path)) or os.getcwd()

    if not os.path.isdir(output_dir):
        return FOLDER_MISSING, output_dir

    if os.path.exists(output_path):
        try:
            # "rb+" checks write access without clearing the file.
            with open(output_path, "rb+"):
                pass
        except PermissionError:
            return FILE_LOCKED, output_path
        except OSError as error:
            return FILE_NOT_WRITABLE, f"{error}\n{output_path}"

    try:
        fd, test_path = tempfile.mkstemp(prefix="qgis_pdf_export_test_", suffix=".tmp", dir=output_dir)
        os.close(fd)
        os.remove(test_path)
    except OSError as error:
        return FOLDER_NOT_WRITABLE, f"{error}\n{output_dir}"

    return None, ""


def _layout_unit_millimeters():
    layout_unit = getattr(Qgis, "LayoutUnit", None)  # QGIS 3.30 and newer
    if layout_unit is not None:
        return layout_unit.Millimeters
    return QgsUnitTypes.LayoutUnit.LayoutMillimeters


def _page_size_mm(layout, page_index):
    size = layout.pageCollection().page(page_index).pageSize()
    try:
        converted = layout.renderContext().measurementConverter().convert(size, _layout_unit_millimeters())
        return float(converted.width()), float(converted.height())
    except Exception as error:  # noqa: BLE001
        # In normal QGIS layouts page sizes are already stored in millimeters.
        _log("Page size could not be converted, using the stored size", error)
        return float(size.width()), float(size.height())


def _set_writer_page_size(writer, width_mm, height_mm):
    size = QSizeF(width_mm, height_mm)
    if hasattr(writer, "setPageSizeMM"):  # Qt 5
        writer.setPageSizeMM(size)
        return
    try:  # Qt 6
        from qgis.PyQt.QtGui import QPageLayout, QPageSize
        writer.setPageSize(QPageSize(size, QPageSize.Unit.Millimeter))
        writer.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Unit.Millimeter)
    except Exception as error:  # noqa: BLE001
        _log("PDF page size could not be set, using the default size", error)


def _set_writer_margins(writer):
    try:
        writer.setPageMargins(QMarginsF(0, 0, 0, 0))
    except Exception as error:  # noqa: BLE001
        _log("PDF page margins could not be set", error)


def _prepare_layout(layout):
    """Refreshes the layout so the report context and expressions are current."""
    try:
        layout.refresh()
    except Exception as error:  # noqa: BLE001
        # A failed refresh must not stop the export; the page is drawn as it is.
        _log("Layout could not be refreshed", error)
    _process_events()


def _page_count(layout):
    try:
        return max(1, int(layout.pageCollection().pageCount()))
    except Exception as error:  # noqa: BLE001
        _log("Page count of a section could not be read, assuming one page", error)
        return 1


def _end_render(report):
    try:
        report.endRender()
    except Exception as error:  # noqa: BLE001
        _log("Report could not be closed after rendering", error)


def count_report_pages(report, is_canceled):
    """
    Counts the exact number of pages the export will produce.

    The report is walked through once in the same order as during the export,
    but nothing is drawn. For every section QGIS will export (report header
    and footer, group headers and footers, one body per feature, nested
    groups) the pages of its layout are added up.
    Returns 0 if the pages cannot be counted.
    """
    pages = 0
    try:
        if not report.beginRender():
            return 0
        while report.next():
            if is_canceled():
                return 0
            layout = report.layout()
            if layout is not None:
                _prepare_layout(layout)
                pages += _page_count(layout)
        return pages
    except Exception as error:  # noqa: BLE001
        # Counting is only for the progress display; the export still runs.
        _log("Pages could not be counted in advance", error)
        return 0
    finally:
        _end_render(report)


def export_report_to_pdf(report, output_path, progress, is_canceled):
    """
    Renders the whole report into one PDF file.

    progress(phase, page, total) is called before and after every page;
    total is 0 when the page count is unknown.
    is_canceled() is polled between pages.
    Returns an ExportResult.
    """
    progress(PHASE_COUNTING, 0, 0)
    total = count_report_pages(report, is_canceled)
    if is_canceled():
        return ExportResult(CANCELED)

    output_dir = os.path.dirname(os.path.abspath(output_path)) or os.getcwd()
    temp_pdf_path = None
    painter = None
    page_started = False
    sections = 0
    page_number = 0

    try:
        # A temporary file in the target folder: the existing PDF is only
        # replaced once the new one is complete.
        fd, temp_pdf_path = tempfile.mkstemp(prefix="qgis_report_export_", suffix=".pdf", dir=output_dir)
        os.close(fd)
        os.remove(temp_pdf_path)

        if not report.beginRender():
            return ExportResult(START_FAILED)

        writer = QPdfWriter(temp_pdf_path)
        writer.setCreator("QGIS")
        writer.setTitle(os.path.basename(output_path))
        writer.setResolution(300)
        painter = QPainter()

        while report.next():
            if is_canceled():
                return ExportResult(CANCELED)

            sections += 1
            layout = report.layout()
            if layout is None:
                return ExportResult(INVALID_SECTION, str(sections))

            _prepare_layout(layout)
            exporter = QgsLayoutExporter(layout)

            for page_index in range(_page_count(layout)):
                if is_canceled():
                    return ExportResult(CANCELED)

                width_mm, height_mm = _page_size_mm(layout, page_index)
                if not page_started:
                    _set_writer_page_size(writer, width_mm, height_mm)
                    _set_writer_margins(writer)
                    if not painter.begin(writer):
                        return ExportResult(PDF_OPEN_FAILED)
                    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
                    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
                    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
                    page_started = True
                else:
                    # Pages usually share one size; if not, set it before the next page.
                    _set_writer_page_size(writer, width_mm, height_mm)
                    if not writer.newPage():
                        return ExportResult(NEW_PAGE_FAILED)

                page_number += 1
                if total and page_number > total:
                    total = page_number  # safety net, should not happen

                progress(PHASE_RENDERING, page_number, total)
                _process_events()
                exporter.renderPage(painter, page_index)
                progress(PHASE_PAGE_DONE, page_number, total)
                _process_events()

        if sections == 0 or page_number == 0:
            return ExportResult(NO_SECTIONS)

        painter.end()
        _end_render(report)

        if is_canceled():
            return ExportResult(CANCELED)

        progress(PHASE_SAVING, page_number, max(total, page_number))
        _process_events()

        try:
            os.replace(temp_pdf_path, output_path)
            temp_pdf_path = None
        except PermissionError:
            return ExportResult(SAVE_LOCKED, output_path)
        except OSError as error:
            return ExportResult(SAVE_FAILED, f"{error}\n{output_path}")

        return ExportResult(SUCCESS, pages=page_number)

    except Exception as error:  # noqa: BLE001 - shown to the user with details
        return ExportResult(UNEXPECTED, f"{error}\n\n{traceback.format_exc()}")

    finally:
        if painter is not None and painter.isActive():
            painter.end()
        _end_render(report)
        if temp_pdf_path and os.path.exists(temp_pdf_path):
            try:
                os.remove(temp_pdf_path)
            except OSError as error:
                _log("Temporary PDF could not be deleted", f"{error} ({temp_pdf_path})")
        _process_events()
