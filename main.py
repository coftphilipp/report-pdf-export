# Report PDF Export - QGIS plugin
# Copyright (C) 2026 COFT
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version. See the LICENSE file for details.

import os

from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction
from qgis.core import QgsLocatorFilter, QgsLocatorResult

PLUGIN_NAME = "Report PDF Export"
SEARCH_TEXT = PLUGIN_NAME.lower()


class Report_Export_ENFilter(QgsLocatorFilter):
    """Lets users start the export from the QGIS locator bar."""

    def __init__(self, iface, callback):
        super().__init__()
        self.iface = iface
        self.callback = callback

    def clone(self):
        return Report_Export_ENFilter(self.iface, self.callback)

    def name(self):
        return "report_pdf_export_filter"

    def displayName(self):
        return PLUGIN_NAME

    def flags(self):
        return QgsLocatorFilter.FlagFast

    def fetchResults(self, search, context, feedback):
        term = search.strip().lower()
        if len(term) >= 3 and term in SEARCH_TEXT:
            result = QgsLocatorResult()
            result.filter = self
            result.displayString = "Run: " + PLUGIN_NAME
            result.score = 100
            self.resultFetched.emit(result)

    def triggerResult(self, result):
        QTimer.singleShot(0, self.callback)


class Report_Export_EN:
    def __init__(self, iface):
        self.iface = iface
        self.action = None
        self.filter = None

    def initGui(self):
        icon = QIcon(os.path.join(os.path.dirname(__file__), "icon.png"))
        self.action = QAction(icon, PLUGIN_NAME, self.iface.mainWindow())
        self.action.triggered.connect(self.run)
        self.iface.addToolBarIcon(self.action)
        self.iface.addPluginToMenu(PLUGIN_NAME, self.action)
        self.filter = Report_Export_ENFilter(self.iface, self.run)
        self.iface.registerLocatorFilter(self.filter)

    def unload(self):
        if self.action:
            self.iface.removeToolBarIcon(self.action)
            self.iface.removePluginMenu(PLUGIN_NAME, self.action)
            self.action.deleteLater()
            self.action = None
        if self.filter:
            self.iface.deregisterLocatorFilter(self.filter)
            self.filter = None

    def run(self):
        # -*- coding: utf-8 -*-
        """
        Export a QGIS report as a PDF semi-automatically - with a manual progress indicator and busy mode.

        Why this version?
        For some reports, QGIS' built-in PDF export feedback reports
        "18 of 18" or 100% very early, even though QGIS continues writing the PDF for a long time afterwards.
        This version therefore does not rely on that feedback signal.

        Instead, the entire report is iterated manually:
        - Page 1 is rendered
        - The progress dialog stays on page 1 and shows a busy bar while rendering
        - Page 2 is rendered
        - The progress dialog only moves forward afterwards
        - and so on.

        Important:
        This version does not open the Report Designer and asks for the save location before exporting.

        Target version: QGIS 3.44.x
        """

        from qgis.PyQt.QtCore import QCoreApplication, Qt, QSizeF, QMarginsF
        from qgis.PyQt.QtGui import QPainter, QPdfWriter
        from qgis.PyQt.QtWidgets import (
            QApplication,
            QFileDialog,
            QInputDialog,
            QMessageBox,
            QProgressDialog,
        )
        from qgis.core import (
            QgsLayoutExporter,
            QgsProject,
            QgsReport,
            QgsReportSectionFieldGroup,
        )

        try:
            from qgis.core import Qgis
        except Exception:
            Qgis = None

        try:
            from qgis.core import QgsUnitTypes
        except Exception:
            QgsUnitTypes = None

        import os
        import tempfile
        import traceback


        # ------------------------------------------------------------
        # HELPER FUNCTIONS
        # ------------------------------------------------------------

        def collect_field_groups(section, result=None, depth=0):
            """
            Collects all field group sections of a report recursively.
            This is no longer used for user selection, only to count the progress indicator
            in the same reliable way as in the previous version.
            """
            if result is None:
                result = []

            try:
                children = section.childSections()
            except Exception:
                children = []

            for child in children:
                if isinstance(child, QgsReportSectionFieldGroup):
                    layer_name = child.layer().name() if child.layer() else "no layer"
                    field_name = child.field() or "no field"

                    try:
                        description = child.description()
                    except Exception:
                        description = f"Group: {layer_name} - {field_name}"

                    result.append((child, description))

                collect_field_groups(child, result, depth + 1)

            return result


        def estimate_progress_total_from_field_groups(report):
            """
            Determines a better total count for the progress indicator.

            The entire report is still exported. For the progress bar, however,
            the number of field group iterations is used because this count was
            reliable in the previous version.
            """
            total = 0

            for group_section, _description in collect_field_groups(report):
                count = safe_iterator_count(group_section)
                if count > 0:
                    total += count

            return total


        def safe_iterator_count(iterator):
            """
            Attempts to determine the number of export iterations in advance.
            Depending on the report, this corresponds to the number of report parts
            or page iterations to be exported.
            """
            try:
                count = int(iterator.count())
                if count > 0:
                    return count
            except Exception:
                pass

            layer = None
            try:
                layer = iterator.layer()
            except Exception:
                layer = None

            if layer is not None:
                try:
                    count = int(layer.featureCount())
                    if count > 0:
                        return count
                except Exception:
                    pass

            return 0


        def check_output_pdf_is_writable(output_path):
            """
            Checks before exporting whether the target PDF can be overwritten.

            This is especially important on Windows: if a PDF is still open in a PDF viewer,
            it is often locked. Without this check, the export would later fail only with
            a generic FileError. This check provides a more understandable message first.
            """
            output_dir = os.path.dirname(os.path.abspath(output_path)) or os.getcwd()

            if not os.path.isdir(output_dir):
                return (
                    "The target folder does not exist.\n\n"
                    f"Target folder:\n{output_dir}"
                )

            if os.path.exists(output_path):
                try:
                    # rb+ checks write access without clearing the file.
                    with open(output_path, "rb+"):
                        pass
                except PermissionError:
                    return (
                        "The selected PDF file cannot be overwritten.\n\n"
                        "Likely reason: The file is still open in a PDF viewer "
                        "or another program.\n\n"
                        "Please close the PDF file and start the export again.\n\n"
                        f"File:\n{output_path}"
                    )
                except OSError as error:
                    return (
                        "The selected PDF file cannot be overwritten.\n\n"
                        f"Reason:\n{error}\n\n"
                        f"File:\n{output_path}"
                    )

            # Additionally check whether the folder is writable in general.
            try:
                fd, test_path = tempfile.mkstemp(prefix="qgis_pdf_export_test_", suffix=".tmp", dir=output_dir)
                os.close(fd)
                os.remove(test_path)
            except Exception as error:
                return (
                    "No file can be written to the target folder.\n\n"
                    f"Reason:\n{error}\n\n"
                    f"Target folder:\n{output_dir}"
                )

            return ""


        def export_result(name, fallback="FileError"):
            """
            Returns a QgsLayoutExporter status robustly.
            """
            if hasattr(QgsLayoutExporter, name):
                return getattr(QgsLayoutExporter, name)
            if hasattr(QgsLayoutExporter, fallback):
                return getattr(QgsLayoutExporter, fallback)
            return None


        def export_result_matches(result, enum_name):
            return hasattr(QgsLayoutExporter, enum_name) and result == getattr(QgsLayoutExporter, enum_name)


        def export_result_label(result):
            known_results = [
                "Success",
                "Canceled",
                "MemoryError",
                "FileError",
                "PrintError",
                "SvgLayerError",
                "IteratorError",
            ]

            for name in known_results:
                if export_result_matches(result, name):
                    return name

            return str(result)


        def build_export_error_message(result, error_message, output_path, was_canceled):
            """
            Builds an understandable error message.
            """
            technical_result = export_result_label(result)
            qgis_message = str(error_message or "").strip()

            if was_canceled or export_result_matches(result, "Canceled"):
                return (
                    "The PDF export was canceled.\n\n"
                    "Reason: The export was canceled by the user."
                )

            if export_result_matches(result, "FileError"):
                file_lock_hint = ""
                if os.path.exists(output_path):
                    try:
                        with open(output_path, "rb+"):
                            pass
                    except PermissionError:
                        file_lock_hint = (
                            "\n\nLikely reason: The PDF file is still open in a "
                            "PDF viewer or another program and cannot "
                            "be overwritten for this reason."
                        )
                    except OSError as error:
                        file_lock_hint = f"\n\nFile check:\n{error}"

                message = (
                    "The PDF export could not be completed.\n\n"
                    "Reason: The target file could not be written."
                    f"{file_lock_hint}\n\n"
                    f"File:\n{output_path}"
                )

                if qgis_message:
                    message += f"\n\nDetails:\n{qgis_message}"

                message += f"\n\nTechnical export status: {technical_result}"
                return message

            if export_result_matches(result, "IteratorError"):
                message = (
                    "The PDF export could not be completed.\n\n"
                    "Reason: An error occurred while iterating through the report elements."
                )
            elif export_result_matches(result, "MemoryError"):
                message = (
                    "The PDF export could not be completed.\n\n"
                    "Reason: QGIS did not have enough memory during the export."
                )
            else:
                message = (
                    "The PDF export could not be completed.\n\n"
                    "Reason: An error occurred while manually rendering the report."
                )

            if qgis_message:
                message += f"\n\nDetails:\n{qgis_message}"

            message += f"\n\nTechnical export status: {technical_result}"
            message += f"\n\nFile:\n{output_path}"

            return message


        def layout_unit_millimeters():
            """
            Returns the appropriate millimeter enum depending on the QGIS version.
            """
            if Qgis is not None:
                try:
                    return Qgis.LayoutUnit.Millimeters
                except Exception:
                    pass

            if QgsUnitTypes is not None:
                try:
                    return QgsUnitTypes.LayoutMillimeters
                except Exception:
                    pass

            return None


        def page_size_mm(layout, page_index=0):
            """
            Returns the page size in millimeters.
            """
            page = layout.pageCollection().page(page_index)
            size = page.pageSize()

            unit_mm = layout_unit_millimeters()
            if unit_mm is not None:
                try:
                    converter = layout.renderContext().measurementConverter()
                    converted = converter.convert(size, unit_mm)
                    return float(converted.width()), float(converted.height())
                except Exception:
                    pass

            # Fallback: in normal QGIS layouts, page sizes are usually already in mm.
            return float(size.width()), float(size.height())


        def set_pdf_writer_page_size(writer, width_mm, height_mm):
            """
            Sets the PDF page size, compatible with different Qt versions.
            """
            size = QSizeF(width_mm, height_mm)

            # Qt 5: QPdfWriter.setPageSizeMM is available.
            if hasattr(writer, "setPageSizeMM"):
                writer.setPageSizeMM(size)
                return

            # Qt 6 / newer Qt versions: QPageSize/QPageLayout may be possible,
            # but are intentionally used only optionally so the script runs under Qt 5.
            try:
                from qgis.PyQt.QtGui import QPageSize, QPageLayout
                writer.setPageSize(QPageSize(size, QPageSize.Millimeter))
                writer.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Millimeter)
            except Exception:
                pass


        def prepare_layout_for_render(layout):
            """
            Refreshes the layout before rendering so the report context and expressions
            are set for the current section.
            """
            try:
                layout.refresh()
            except Exception:
                pass

            QCoreApplication.processEvents()
            QApplication.processEvents()


        def render_iterator_to_single_pdf_manually(iterator, output_path, progress_total=None):
            """
            Manually renders the selected report into a PDF.

            The progress dialog is no longer controlled by the QGIS feedback signal;
            instead, it is updated immediately before and after each rendered section.
            This keeps the display on 1 of 18 while section 1 is actually being rendered
            and prevents it from jumping straight to 18 of 18. During rendering, the bar
            runs in busy mode; the percentage is also shown in the text.
            """
            if progress_total is not None and progress_total > 0:
                total_count = int(progress_total)
            else:
                total_count = safe_iterator_count(iterator)

            maximum = total_count if total_count > 0 else 0

            progress_dialog = QProgressDialog(
                "Preparing PDF export ...",
                "Cancel",
                0,
                maximum,
                None,
            )
            progress_dialog.setWindowTitle("PDF export")
            progress_dialog.setWindowModality(Qt.ApplicationModal)
            progress_dialog.setMinimumDuration(0)
            progress_dialog.setAutoClose(False)
            progress_dialog.setAutoReset(False)
            progress_dialog.setValue(0)

            canceled = {"value": False}

            def progress_percent(current, total):
                """
                Returns the visible percentage value for the text in the progress dialog.
                Important: in busy mode, Qt cannot show a percentage directly in the bar.
                Therefore, the percentage is intentionally shown in the text.
                """
                if total <= 0:
                    return ""
                current = max(0, min(int(current), int(total)))
                percent = int(round((current / float(total)) * 100))
                return f"{percent}%"

            def cancel_export():
                canceled["value"] = True
                progress_dialog.setLabelText("Canceling export ...")
                QApplication.processEvents()

            progress_dialog.canceled.connect(cancel_export)
            progress_dialog.show()
            QApplication.processEvents()

            output_dir = os.path.dirname(os.path.abspath(output_path)) or os.getcwd()
            temp_pdf_path = None
            writer = None
            painter = None
            output_page_created = False
            section_number = 0
            progress_number = 0

            try:
                fd, temp_pdf_path = tempfile.mkstemp(
                    prefix="qgis_report_export_",
                    suffix=".pdf",
                    dir=output_dir,
                )
                os.close(fd)

                # QPdfWriter overwrites the temp file. The temp file is only used
                # to get a safe path in the same folder.
                try:
                    os.remove(temp_pdf_path)
                except Exception:
                    pass

                if not iterator.beginRender():
                    return export_result("IteratorError"), "The report iterator could not be started.", canceled["value"]

                writer = QPdfWriter(temp_pdf_path)
                writer.setCreator("QGIS")
                writer.setTitle(os.path.basename(output_path))
                writer.setResolution(300)

                painter = QPainter()

                # After beginRender(), the iterator returns the first section only with next().
                while iterator.next():
                    if canceled["value"]:
                        return export_result("Canceled"), "", True

                    section_number += 1

                    layout = iterator.layout()
                    if layout is None:
                        return export_result("IteratorError"), f"Section {section_number} does not contain a valid layout.", canceled["value"]

                    prepare_layout_for_render(layout)

                    try:
                        page_count = int(layout.pageCollection().pageCount())
                    except Exception:
                        page_count = 1

                    if page_count < 1:
                        page_count = 1

                    exporter = QgsLayoutExporter(layout)

                    for page_index in range(page_count):
                        if canceled["value"]:
                            return export_result("Canceled"), "", True

                        width_mm, height_mm = page_size_mm(layout, page_index)

                        if not output_page_created:
                            set_pdf_writer_page_size(writer, width_mm, height_mm)
                            try:
                                writer.setPageMargins(QMarginsF(0, 0, 0, 0))
                            except Exception:
                                pass

                            if not painter.begin(writer):
                                return (
                                    export_result("FileError"),
                                    "The PDF file could not be opened for writing.",
                                    canceled["value"],
                                )

                            try:
                                painter.setRenderHint(QPainter.Antialiasing, True)
                                painter.setRenderHint(QPainter.TextAntialiasing, True)
                                painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
                            except Exception:
                                pass

                            output_page_created = True
                        else:
                            # In most reports, all pages have the same size. If not,
                            # the script still attempts to set the size before the next page.
                            try:
                                set_pdf_writer_page_size(writer, width_mm, height_mm)
                            except Exception:
                                pass

                            if not writer.newPage():
                                return (
                                    export_result("FileError"),
                                    "A new page could not be created in the PDF file.",
                                    canceled["value"],
                                )

                        progress_number += 1

                        if total_count > 0:
                            # If the report returns more actual pages than the
                            # field group count determined in advance, the scale is extended
                            # so the indicator does not finish too early.
                            if progress_number > total_count:
                                total_count = progress_number

                            percent = progress_percent(progress_number, total_count)

                            # Busy mode: minimum and maximum are both 0.
                            # This makes Qt show a running/animated bar while
                            # the current page is being rendered.
                            # The percentage remains visible in the text.
                            progress_dialog.setRange(0, 0)
                            progress_dialog.setLabelText(
                                f"Exporting page {progress_number} of {total_count} ({percent})"
                            )
                        else:
                            progress_dialog.setRange(0, 0)
                            progress_dialog.setLabelText(
                                f"Exporting page {progress_number}"
                            )

                        QApplication.processEvents()
                        QCoreApplication.processEvents()

                        exporter.renderPage(painter, page_index)

                        if total_count > 0:
                            percent = progress_percent(progress_number, total_count)
                            # After rendering, briefly switch back to determinate mode
                            # so the reached progress is visible.
                            progress_dialog.setRange(0, total_count)
                            progress_dialog.setValue(min(progress_number, total_count))
                            progress_dialog.setLabelText(
                                f"Page {progress_number} finished ({percent})"
                            )
                        else:
                            progress_dialog.setRange(0, 0)
                            progress_dialog.setLabelText(
                                f"Page {progress_number} finished ..."
                            )

                        QCoreApplication.processEvents()
                        QApplication.processEvents()

                if section_number == 0 or progress_number == 0:
                    return export_result("IteratorError"), "The selected report does not contain any exportable sections.", canceled["value"]

                if painter is not None and painter.isActive():
                    painter.end()

                try:
                    iterator.endRender()
                except Exception:
                    pass

                if canceled["value"]:
                    return export_result("Canceled"), "", True

                final_total = max(progress_number, total_count, 1)
                progress_dialog.setRange(0, final_total)
                progress_dialog.setValue(final_total)
                progress_dialog.setLabelText("Saving PDF ... (100%)")
                QApplication.processEvents()

                try:
                    os.replace(temp_pdf_path, output_path)
                    temp_pdf_path = None
                except PermissionError:
                    return (
                        export_result("FileError"),
                        "The finished PDF could not be written to the target location. "
                        "The existing PDF file is probably still open.",
                        canceled["value"],
                    )
                except OSError as error:
                    return (
                        export_result("FileError"),
                        f"The finished PDF could not be written to the target location.\n{error}",
                        canceled["value"],
                    )

                return export_result("Success"), "", False

            except Exception as error:
                details = f"{error}\n\n{traceback.format_exc()}"
                return export_result("FileError"), details, canceled["value"]

            finally:
                try:
                    if painter is not None and painter.isActive():
                        painter.end()
                except Exception:
                    pass

                try:
                    iterator.endRender()
                except Exception:
                    pass

                if temp_pdf_path and os.path.exists(temp_pdf_path):
                    try:
                        os.remove(temp_pdf_path)
                    except Exception:
                        pass

                QApplication.processEvents()
                progress_dialog.close()


        # ------------------------------------------------------------
        # MAIN PROCESS
        # ------------------------------------------------------------

        def export_report_workflow():
            try:
                project = QgsProject.instance()
                manager = project.layoutManager()

                reports = [
                    item for item in manager.layouts()
                    if isinstance(item, QgsReport)
                ]

                if not reports:
                    QMessageBox.warning(
                        None,
                        "No reports found",
                        "No reports were found in the current QGIS project."
                    )
                    return

                reports.sort(key=lambda r: r.name().lower())
                report_names = [r.name() for r in reports]

                # 1. SELECT REPORT
                report_name, ok = QInputDialog.getItem(
                    None,
                    "Select report",
                    "Which report should be exported as a PDF?",
                    report_names,
                    0,
                    False
                )

                if not ok:
                    return

                report = next(r for r in reports if r.name() == report_name)

                # 2. NO GROUP SELECTION ANYMORE
                # The entire selected report is always exported.
                # For the progress bar, the field group count from the
                # working previous version is used.
                progress_total = estimate_progress_total_from_field_groups(report)

                # 3. ASK FOR SAVE LOCATION - before any export window appears.
                output_path, _ = QFileDialog.getSaveFileName(
                    None,
                    "Save PDF",
                    "",
                    "PDF files (*.pdf)"
                )

                if not output_path:
                    return

                if not output_path.lower().endswith(".pdf"):
                    output_path += ".pdf"

                # 4. CHECK IN ADVANCE WHETHER THE TARGET FILE CAN BE OVERWRITTEN.
                write_problem = check_output_pdf_is_writable(output_path)
                if write_problem:
                    QMessageBox.critical(
                        None,
                        "PDF cannot be overwritten",
                        write_problem
                    )
                    return

                # 5. MANUAL EXPORT WITH A REAL PROGRESS INDICATOR.
                result, error_message, was_canceled = render_iterator_to_single_pdf_manually(
                    report,
                    output_path,
                    progress_total=progress_total,
                )

                if export_result_matches(result, "Success"):
                    QMessageBox.information(
                        None,
                        "PDF export completed",
                        f"PDF file successfully created:\n{output_path}"
                    )
                    return

                QMessageBox.critical(
                    None,
                    "Report export failed",
                    build_export_error_message(
                        result,
                        error_message,
                        output_path,
                        was_canceled,
                    )
                )

            except Exception as error:
                QMessageBox.critical(
                    None,
                    "Report export failed",
                    str(error)
                )


        export_report_workflow()
