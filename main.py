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
        return QgsLocatorFilter.Flag.FlagFast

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
        self.dialog = None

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
        # Imported here so QGIS starts quickly; the window is only needed on use.
        from .dialog import ReportExportDialog

        self.dialog = ReportExportDialog(self.iface.mainWindow())
        self.dialog.exec()
        self.dialog = None
