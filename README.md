# Report PDF Export

QGIS plugin to export a QGIS report to a single PDF with a reliable page-by-page progress indicator.

## Why

For some reports, the built-in PDF export of QGIS reports 100% (for example "18 of 18") long before the PDF has actually been written. This plugin renders the report page by page and only moves the progress indicator forward once a page is finished.

## Usage

1. Open a QGIS project that contains at least one report (Project > Layout Manager > Report).
2. Start the plugin from the toolbar button, from *Plugins > Report PDF Export*, or by typing `Report PDF Export` in the locator bar (bottom left).
3. Select the report and choose where to save the PDF.

The plugin checks first whether the target file can be written. If the PDF is still open in a PDF viewer, you get a clear message instead of a generic file error.

## Requirements

QGIS 3.40 or newer.

## Issues

Please report bugs and feature requests at https://github.com/coftphilipp/report-pdf-export/issues

## License

GNU General Public License v3.0 or later. See [LICENSE](LICENSE).
