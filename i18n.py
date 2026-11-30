# Report PDF Export - QGIS plugin
# Copyright (C) 2026 COFT
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version. See the LICENSE file for details.

"""User interface texts in German, French and English."""

from qgis.core import QgsSettings

LANGUAGES = ("de", "fr", "en")
SETTINGS_KEY = "report_pdf_export/language"

TEXTS = {
    "de": {
        "title": "COFT – Bericht als PDF",
        "language_name": "Deutsch",
        "close": "Schließen",
        "heading_select": "Welchen Bericht exportieren?",
        "intro_select": "Wähle einen Bericht aus dem aktuellen Projekt. Das Plugin erstellt daraus eine "
                        "einzige PDF-Datei und zeigt dabei den echten Fortschritt – Seite für Seite.",
        "found_one": "1 Bericht gefunden",
        "found_many": "{n} Berichte gefunden",
        "none_found": "Im aktuellen Projekt gibt es keinen Bericht. Lege im Layout-Manager einen "
                      "Bericht an und öffne dieses Fenster dann erneut.",
        "grouped_by": "Gruppiert nach: {fields}",
        "no_grouping": "Ohne Gruppierung",
        "selected": "Ausgewählt: {name}",
        "selected_none": "Kein Bericht ausgewählt",
        "export": "Als PDF exportieren …",
        "save_title": "PDF speichern",
        "pdf_filter": "PDF-Dateien (*.pdf)",
        "heading_progress": "PDF wird erstellt",
        "counting": "Seiten werden gezählt …",
        "rendering": "Seite {page} von {total} wird exportiert ({percent} %)",
        "rendering_unknown": "Seite {page} wird exportiert …",
        "page_done": "Seite {page} von {total} fertig ({percent} %)",
        "page_done_unknown": "Seite {page} fertig",
        "saving": "PDF wird gespeichert …",
        "cancel": "Abbrechen",
        "canceling": "Export wird abgebrochen …",
        "heading_done": "PDF erstellt",
        "done_text": "{pages} Seiten wurden exportiert nach:\n{path}",
        "done_text_one": "1 Seite wurde exportiert nach:\n{path}",
        "open_pdf": "PDF öffnen",
        "open_folder": "Ordner öffnen",
        "again": "Weiteren Bericht exportieren",
        "back": "Zurück zur Auswahl",
        "heading_canceled": "Export abgebrochen",
        "canceled_text": "Der Export wurde abgebrochen. Es wurde keine PDF-Datei geschrieben.",
        "heading_error": "Export fehlgeschlagen",
        "details": "Technische Details",
        "err_folder_missing": "Der Zielordner existiert nicht.",
        "err_file_locked": "Die PDF-Datei kann nicht überschrieben werden. Wahrscheinlich ist sie noch "
                           "in einem PDF-Programm geöffnet. Bitte schließe sie und starte den Export erneut.",
        "err_file_not_writable": "Die PDF-Datei kann nicht überschrieben werden.",
        "err_folder_not_writable": "In den Zielordner kann keine Datei geschrieben werden.",
        "err_start_failed": "Der Bericht konnte nicht gestartet werden.",
        "err_invalid_section": "Ein Abschnitt des Berichts enthält kein gültiges Layout.",
        "err_no_sections": "Der Bericht enthält keine exportierbaren Seiten.",
        "err_pdf_open_failed": "Die PDF-Datei konnte nicht zum Schreiben geöffnet werden.",
        "err_new_page_failed": "In der PDF-Datei konnte keine neue Seite angelegt werden.",
        "err_save_locked": "Die fertige PDF konnte nicht gespeichert werden. Die vorhandene Datei ist "
                           "wahrscheinlich noch geöffnet.",
        "err_save_failed": "Die fertige PDF konnte nicht am Zielort gespeichert werden.",
        "err_unexpected": "Beim Erstellen der PDF ist ein unerwarteter Fehler aufgetreten.",
    },
    "fr": {
        "title": "COFT – Rapport en PDF",
        "language_name": "Français",
        "close": "Fermer",
        "heading_select": "Quel rapport exporter ?",
        "intro_select": "Choisissez un rapport du projet actuel. Le plugin en crée un seul fichier PDF "
                        "et affiche la progression réelle, page par page.",
        "found_one": "1 rapport trouvé",
        "found_many": "{n} rapports trouvés",
        "none_found": "Le projet actuel ne contient aucun rapport. Créez un rapport dans le "
                      "gestionnaire de mises en page, puis rouvrez cette fenêtre.",
        "grouped_by": "Regroupé par : {fields}",
        "no_grouping": "Sans regroupement",
        "selected": "Sélectionné : {name}",
        "selected_none": "Aucun rapport sélectionné",
        "export": "Exporter en PDF …",
        "save_title": "Enregistrer le PDF",
        "pdf_filter": "Fichiers PDF (*.pdf)",
        "heading_progress": "Création du PDF",
        "counting": "Comptage des pages …",
        "rendering": "Export de la page {page} sur {total} ({percent} %)",
        "rendering_unknown": "Export de la page {page} …",
        "page_done": "Page {page} sur {total} terminée ({percent} %)",
        "page_done_unknown": "Page {page} terminée",
        "saving": "Enregistrement du PDF …",
        "cancel": "Annuler",
        "canceling": "Annulation de l’export …",
        "heading_done": "PDF créé",
        "done_text": "{pages} pages ont été exportées vers :\n{path}",
        "done_text_one": "1 page a été exportée vers :\n{path}",
        "open_pdf": "Ouvrir le PDF",
        "open_folder": "Ouvrir le dossier",
        "again": "Exporter un autre rapport",
        "back": "Retour à la sélection",
        "heading_canceled": "Export annulé",
        "canceled_text": "L’export a été annulé. Aucun fichier PDF n’a été écrit.",
        "heading_error": "Échec de l’export",
        "details": "Détails techniques",
        "err_folder_missing": "Le dossier de destination n’existe pas.",
        "err_file_locked": "Le fichier PDF ne peut pas être remplacé. Il est probablement encore ouvert "
                           "dans un lecteur PDF. Fermez-le et relancez l’export.",
        "err_file_not_writable": "Le fichier PDF ne peut pas être remplacé.",
        "err_folder_not_writable": "Impossible d’écrire un fichier dans le dossier de destination.",
        "err_start_failed": "Le rapport n’a pas pu être démarré.",
        "err_invalid_section": "Une section du rapport ne contient pas de mise en page valide.",
        "err_no_sections": "Le rapport ne contient aucune page exportable.",
        "err_pdf_open_failed": "Le fichier PDF n’a pas pu être ouvert en écriture.",
        "err_new_page_failed": "Impossible d’ajouter une nouvelle page au fichier PDF.",
        "err_save_locked": "Le PDF terminé n’a pas pu être enregistré. Le fichier existant est "
                           "probablement encore ouvert.",
        "err_save_failed": "Le PDF terminé n’a pas pu être enregistré à l’emplacement choisi.",
        "err_unexpected": "Une erreur inattendue s’est produite lors de la création du PDF.",
    },
    "en": {
        "title": "COFT – Report PDF Export",
        "language_name": "English",
        "close": "Close",
        "heading_select": "Which report should be exported?",
        "intro_select": "Choose a report from the current project. The plugin turns it into a single "
                        "PDF file and shows the real progress, page by page.",
        "found_one": "1 report found",
        "found_many": "{n} reports found",
        "none_found": "The current project contains no report. Create a report in the Layout Manager "
                      "and open this window again.",
        "grouped_by": "Grouped by: {fields}",
        "no_grouping": "No grouping",
        "selected": "Selected: {name}",
        "selected_none": "No report selected",
        "export": "Export as PDF …",
        "save_title": "Save PDF",
        "pdf_filter": "PDF files (*.pdf)",
        "heading_progress": "Creating PDF",
        "counting": "Counting pages …",
        "rendering": "Exporting page {page} of {total} ({percent}%)",
        "rendering_unknown": "Exporting page {page} …",
        "page_done": "Page {page} of {total} finished ({percent}%)",
        "page_done_unknown": "Page {page} finished",
        "saving": "Saving PDF …",
        "cancel": "Cancel",
        "canceling": "Canceling export …",
        "heading_done": "PDF created",
        "done_text": "{pages} pages were exported to:\n{path}",
        "done_text_one": "1 page was exported to:\n{path}",
        "open_pdf": "Open PDF",
        "open_folder": "Open folder",
        "again": "Export another report",
        "back": "Back to selection",
        "heading_canceled": "Export canceled",
        "canceled_text": "The export was canceled. No PDF file was written.",
        "heading_error": "Export failed",
        "details": "Technical details",
        "err_folder_missing": "The target folder does not exist.",
        "err_file_locked": "The PDF file cannot be overwritten. It is probably still open in a PDF "
                           "viewer. Please close it and start the export again.",
        "err_file_not_writable": "The PDF file cannot be overwritten.",
        "err_folder_not_writable": "No file can be written to the target folder.",
        "err_start_failed": "The report could not be started.",
        "err_invalid_section": "A section of the report does not contain a valid layout.",
        "err_no_sections": "The report does not contain any exportable pages.",
        "err_pdf_open_failed": "The PDF file could not be opened for writing.",
        "err_new_page_failed": "A new page could not be created in the PDF file.",
        "err_save_locked": "The finished PDF could not be saved. The existing file is probably still open.",
        "err_save_failed": "The finished PDF could not be saved to the target location.",
        "err_unexpected": "An unexpected error occurred while creating the PDF.",
    },
}


def default_language():
    """The saved choice, otherwise the QGIS interface language, otherwise English."""
    settings = QgsSettings()
    saved = settings.value(SETTINGS_KEY, "", type=str)
    if saved in LANGUAGES:
        return saved
    locale = settings.value("locale/userLocale", "", type=str)[:2].lower()
    return locale if locale in LANGUAGES else "en"


def save_language(lang):
    QgsSettings().setValue(SETTINGS_KEY, lang)


def tr(lang, key, **values):
    text = TEXTS.get(lang, TEXTS["en"]).get(key) or TEXTS["en"][key]
    return text.format(**values) if values else text
