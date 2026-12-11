# -*- coding: utf-8 -*-
"""Template-based plotting and atlas export for QGIS 4."""
from qgis.PyQt.QtCore import QDir, QFile, QFileInfo, QIODevice, QSettings
from qgis.PyQt.QtWidgets import (
    QDialog,
    QFileDialog,
    QListWidgetItem,
    QMessageBox,
)
from qgis.PyQt.QtXml import QDomDocument
from qgis.core import (
    Qgis,
    QgsLayoutExporter,
    QgsLayoutItemMap,
    QgsPrintLayout,
    QgsProject,
    QgsReadWriteContext,
)

from .batch_plotting import Ui_BatchPlottingDialog
from .base_classes import dialog_path, tr
from . import config
from .surveying_util import get_vector_layers_by_type

class BatchPlottingDialog(QDialog):
    """Create a map from a QPT template or export a selected-polygon atlas."""

    def __init__(self, iface, batch_plotting):
        super().__init__()
        self.ui = Ui_BatchPlottingDialog()
        self.ui.setupUi(self)
        self.iface = iface
        self.batch_plotting = batch_plotting
        self.pdfpath = ""
        self.templatepath = config.template_dir
        self.layout = None

        self.ui.OutputTab.setCurrentIndex(2)
        self.ui.OutputTab.setTabText(1, tr("Print via Layout Designer"))
        self.ui.OutputTab.setTabText(2, tr("Layout Designer"))
        if not self.batch_plotting:
            self.setWindowTitle(tr("Plot by Template"))
            self.ui.OutputTab.setTabEnabled(0, False)
            self.ui.OutputTab.setTabEnabled(1, False)
        else:
            self.ui.OutputPDFEdit.setText("[% @atlas_pagename %]")
            self.ui.SingleFileCheckbox.stateChanged.connect(
                self.changedSingleFileCheckbox
            )

        self.ui.PlotButton.clicked.connect(self.onPlotButton)
        self.ui.TempDirButton.clicked.connect(self.onTempDirButton)
        self.ui.CloseButton.clicked.connect(self.onCloseButton)
        self.ui.TemplateList.setSortingEnabled(True)

    def showEvent(self, event):
        self.templatepath = QSettings().value(
            "SurveyingCalculation/template_dir", config.template_dir
        )
        self.fillLayersCombo()
        self.fillTemplateList()
        super().showEvent(event)

    def fillLayersCombo(self):
        old_selected_layer = self.ui.LayersComboBox.currentText()
        self.ui.LayersComboBox.clear()
        if not self.batch_plotting:
            self.ui.LayersComboBox.addItem(tr("<Map view>"))
            self.ui.LayersComboBox.setCurrentIndex(0)
            return

        polygon_layers = get_vector_layers_by_type(Qgis.GeometryType.Polygon)
        for layer in polygon_layers or []:
            self.ui.LayersComboBox.addItem(layer.name(), layer)

        active_layer = self.iface.activeLayer()
        active_name = active_layer.name() if active_layer else ""
        chosen_name = old_selected_layer or active_name
        index = self.ui.LayersComboBox.findText(chosen_name)
        if index >= 0:
            self.ui.LayersComboBox.setCurrentIndex(index)

    def fillTemplateList(self):
        old_selected_template = ""
        current_item = self.ui.TemplateList.currentItem()
        if current_item is not None:
            old_selected_template = current_item.text()

        self.ui.TemplateList.clear()
        template_dir = QDir(self.templatepath)
        if not template_dir.exists():
            return

        entries = template_dir.entryInfoList(
            ["*.qpt"],
            QDir.Filter.Files
            | QDir.Filter.NoDotAndDotDot
            | QDir.Filter.NoSymLinks,
            QDir.SortFlag.NoSort,
        )
        for entry in entries:
            item = QListWidgetItem(entry.fileName())
            self.ui.TemplateList.addItem(item)
            if entry.fileName() == old_selected_template:
                self.ui.TemplateList.setCurrentItem(item)

    def onTempDirButton(self):
        template_path = QFileDialog.getExistingDirectory(
            self,
            tr("Select Directory"),
            self.templatepath,
            QFileDialog.Option.ShowDirsOnly,
        )
        if template_path:
            self.templatepath = template_path
            QSettings().setValue("SurveyingCalculation/template_dir", template_path)
            QSettings().sync()
        self.fillTemplateList()

    def changedSingleFileCheckbox(self, state):
        self.ui.OutputPDFEdit.setEnabled(not self.ui.SingleFileCheckbox.isChecked())

    def _load_layout(self, template_filename, layout_name):
        template_file = QFile(template_filename)
        if not template_file.open(QIODevice.OpenModeFlag.ReadOnly):
            raise ValueError(tr("The selected template could not be opened."))
        content = template_file.readAll()
        template_file.close()

        document = QDomDocument()
        parsed = document.setContent(content)
        if isinstance(parsed, tuple):
            valid, error_text = parsed[0], parsed[1]
        else:
            valid, error_text = bool(parsed), ""
        if not valid:
            raise ValueError(tr("The selected template is not valid XML: %s") % error_text)

        project = QgsProject.instance()
        layout = QgsPrintLayout(project)
        layout.initializeDefaults()
        loaded_items, loaded = layout.loadFromTemplate(
            document, QgsReadWriteContext(), True
        )
        if not loaded or not loaded_items:
            raise ValueError(
                tr("QGIS could not load this template. It may need to be resaved as a current QGIS print layout.")
            )
        layout.setName(layout_name)
        map_item = layout.itemById("0")
        if not isinstance(map_item, QgsLayoutItemMap):
            map_items = [
                item for item in layout.items()
                if isinstance(item, QgsLayoutItemMap)
            ]
            if not map_items:
                raise ValueError(tr("The selected template contains no map item."))
            # Pick the largest map item on the page if multiple exist (ignoring tiny overview insets)
            map_item = max(
                map_items,
                key=lambda m: m.rect().width() * m.rect().height()
            )
        return layout, map_item

    def _add_layout_to_project(self, layout):
        manager = QgsProject.instance().layoutManager()
        base_name = layout.name() or tr("Surveying Calculation")
        name = base_name
        suffix = 2
        while manager.layoutByName(name):
            name = "%s (%d)" % (base_name, suffix)
            suffix += 1
        layout.setName(name)
        if not manager.addLayout(layout):
            raise ValueError(tr("QGIS could not add the layout to the current project."))

    def _configure_atlas(self, layout, map_item, selected_layer, scale):
        atlas = layout.atlas()
        atlas.setEnabled(True)
        atlas.setCoverageLayer(selected_layer)
        atlas.setHideCoverage(False)
        atlas.setSortFeatures(False)
        atlas.setFilterFeatures(True)
        selected_ids = [feature.id() for feature in selected_layer.selectedFeatures()]
        valid, error_text = atlas.setFilterExpression(
            "$id IN (%s)" % ",".join(str(feature_id) for feature_id in selected_ids)
        )
        if not valid:
            raise ValueError(tr("The atlas selection filter is invalid: %s") % error_text)

        expression = self.ui.OutputPDFEdit.text().strip() or "[% @atlas_pagename %]"
        valid, error_text = atlas.setFilenameExpression(expression)
        if not valid:
            raise ValueError(tr("The PDF filename expression is invalid: %s") % error_text)

        map_item.setAtlasDriven(True)
        scaling_mode = (
            QgsLayoutItemMap.AtlasScalingMode.Fixed
            if scale > 0
            else QgsLayoutItemMap.AtlasScalingMode.Auto
        )
        map_item.setAtlasScalingMode(scaling_mode)
        if scale > 0:
            map_item.setScale(scale)
            grid = map_item.grid()
            if grid is not None:
                grid.setIntervalX(scale / 10.0)
                grid.setIntervalY(scale / 10.0)
        return atlas

    def _export_pdf(self, layout, atlas, output_path, single_file):
        settings = QgsLayoutExporter.PdfExportSettings()
        if atlas is None:
            exporter = QgsLayoutExporter(layout)
            result = exporter.exportToPdf(output_path, settings)
            error_text = exporter.errorMessage()
        elif single_file:
            result, error_text = QgsLayoutExporter.exportToPdf(
                atlas, output_path, settings
            )
        else:
            result, error_text = QgsLayoutExporter.exportToPdfs(
                atlas, output_path, settings
            )

        if result != QgsLayoutExporter.ExportResult.Success:
            message = error_text or tr("QGIS could not export the selected layout.")
            raise ValueError(message)

    def onPlotButton(self):
        if self.ui.LayersComboBox.currentIndex() < 0:
            QMessageBox.warning(self, tr("Warning"), tr("Select a layer!"))
            self.ui.LayersComboBox.setFocus()
            return
        if self.ui.TemplateList.currentItem() is None:
            QMessageBox.warning(self, tr("Warning"), tr("Select a layout template!"))
            self.ui.TemplateList.setFocus()
            return

        template_filename = QDir(self.templatepath).absoluteFilePath(
            self.ui.TemplateList.currentItem().text()
        )
        scale_text = self.ui.ScaleCombo.currentText()
        if scale_text == "<extent>":
            scale = -1
        else:
            try:
                scale = int(scale_text)
            except ValueError:
                scale = 0
            if scale <= 0:
                QMessageBox.warning(
                    self,
                    tr("Warning"),
                    tr("Scale must be a positive integer value!"),
                )
                self.ui.ScaleCombo.setFocus()
                return

        selected_layer = None
        if self.batch_plotting:
            selected_layer = self.ui.LayersComboBox.currentData()
            if selected_layer is None or not selected_layer.selectedFeatureCount():
                layer_name = selected_layer.name() if selected_layer else ""
                QMessageBox.warning(
                    self,
                    tr("Warning"),
                    tr("Select at least one polygon on layer '%s'!") % layer_name,
                )
                return

        output_tab = self.ui.OutputTab.currentIndex()
        single_file = self.ui.SingleFileCheckbox.isChecked()
        if self.batch_plotting and output_tab == 0 and not single_file:
            if not self.ui.OutputPDFEdit.text().strip():
                reply = QMessageBox.warning(
                    self,
                    tr("Warning"),
                    tr("The filename pattern is empty. A default one will be used."),
                    QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
                    QMessageBox.StandardButton.Ok,
                )
                if reply == QMessageBox.StandardButton.Cancel:
                    return
                self.ui.OutputPDFEdit.setText("[% @atlas_pagename %]")

        layout_name = self.ui.ComposerEdit.text().strip()
        if not layout_name:
            layout_name = QFileInfo(template_filename).baseName()
        try:
            layout, map_item = self._load_layout(template_filename, layout_name)
            atlas = None
            if self.batch_plotting:
                atlas = self._configure_atlas(layout, map_item, selected_layer, scale)
            else:
                extent = self.iface.mapCanvas().extent()
                map_item.zoomToExtent(extent)
                if scale > 0:
                    map_item.setScale(scale)
                    grid = map_item.grid()
                    if grid is not None:
                        grid.setIntervalX(scale / 10.0)
                        grid.setIntervalY(scale / 10.0)

            if output_tab == 0:
                if single_file:
                    default_path = self.pdfpath or QgsProject.instance().homePath() or QDir.homePath()
                    default_file = QDir(default_path).absoluteFilePath("qgis.pdf")
                    output_file = dialog_path(
                        QFileDialog.getSaveFileName(
                            self,
                            tr("Choose a file name to save the map as"),
                            default_file,
                            tr("PDF Format (*.pdf *.PDF)"),
                        )
                    )
                    if not output_file:
                        return
                    if not output_file.lower().endswith(".pdf"):
                        output_file += ".pdf"
                    self.pdfpath = QFileInfo(output_file).absolutePath()
                    self._export_pdf(layout, atlas, output_file, True)
                else:
                    output_dir = QFileDialog.getExistingDirectory(
                        self,
                        tr("Directory where to save PDF files"),
                        self.pdfpath or QgsProject.instance().homePath() or QDir.homePath(),
                        QFileDialog.Option.ShowDirsOnly,
                    )
                    if not output_dir:
                        return
                    if not QDir(output_dir).exists() or not QFileInfo(output_dir).isWritable():
                        raise ValueError(tr("The selected output directory is not writable."))
                    self.pdfpath = output_dir
                    self._export_pdf(layout, atlas, output_dir, False)
                QMessageBox.information(self, tr("Export complete"), tr("The PDF export is complete."))
                return

            self._add_layout_to_project(layout)
            if output_tab == 1:
                QMessageBox.information(
                    self,
                    tr("Print layout ready"),
                    tr("The layout is open in QGIS. Use the layout's Print button to choose a printer and print it."),
                )
            self.iface.openLayoutDesigner(layout)
        except Exception as error:
            QMessageBox.warning(self, tr("Plotting error"), str(error))

    def onCloseButton(self):
        self.reject()
