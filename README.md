# Report PDF Export

QGIS plugin to export a QGIS report to a single PDF with a reliable page-by-page progress indicator.

## Why

For some reports, the built-in PDF export of QGIS reports completion long before the PDF has actually been written. This plugin first counts the exact number of pages and then renders the report page by page, so the progress shown is always real and the total never changes during the export.

## Usage

1. Open a QGIS project that contains at least one report (Project > Layout Manager > Report).
2. Start the plugin from the toolbar button, from *Plugins > Report PDF Export*, or by typing `Report PDF Export` in the locator bar (bottom left).
3. Select the report and click *Export as PDF*, then choose where to save the PDF.
4. When the export is finished, open the PDF or its folder directly from the window.

The plugin checks first whether the target file can be written. If the PDF is still open in a PDF viewer, you get a clear message instead of a generic file error. A running export can be canceled at any time; no partial PDF is left behind.

## Languages

The window is available in German, French and English. Switch with the flags in the top right corner; the choice is remembered.

## Requirements

QGIS 3.40 or newer.

## Issues

Please report bugs and feature requests at https://github.com/coftphilipp/report-pdf-export/issues

## License

GNU General Public License v3.0 or later. See [LICENSE](LICENSE).
