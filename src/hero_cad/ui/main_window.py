import os
from pathlib import Path
from dataclasses import fields as data_fields, replace

from PySide6.QtCore import Qt, QSignalBlocker, QItemSelectionModel, QEvent, QSize, QStandardPaths
from PySide6.QtGui import QAction, QActionGroup, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QComboBox, QLabel, QSpinBox, QStackedWidget, QDockWidget, QFormLayout, QMainWindow, QMessageBox,
    QPushButton, QTreeWidget, QTreeWidgetItem, QWidget, QAbstractItemView, QMenu, QLineEdit,
    QSlider, QHBoxLayout, QWidgetAction, QInputDialog, QHeaderView, QTabWidget, QPlainTextEdit,
)
from hero_cad import __version__
from hero_cad.chamfers import edge_description
from hero_cad.document import BoxParameters, Document
from hero_cad.features import ExtrudeParameters, ChamferParameters, FilletParameters, FeatureError
from hero_cad.geometry import volume, compound
from hero_cad.sketch import Arc, Circle, Line, Rectangle, Slot, PLANES
from hero_cad.ui.viewport import Viewport
from hero_cad.ui.operation_panel import OperationPanel
from hero_cad.ui.commands import CommandRegistry
from hero_cad.ui.tool_island import ToolIsland
from hero_cad.history_inspection import feature_history_text, first_failure
from hero_cad.ui.feature_icons import feature_icon
from hero_cad.persistence import DOCUMENT_EXTENSION
from hero_cad.manufacturing_export import export_document
from hero_cad.ui.document_dialog import DocumentDialog, SaveDocumentDialog
from hero_cad.ui.export_dialog import ExportDialog
from hero_cad.ui.dimension_spinbox import DimensionSpinBox
from hero_cad.ui.construction_planes import ConstructionPlanes, request_offset
from hero_cad.ui.mobile_housing import SOLID_TYPES, HOUSING_TYPES
from hero_cad.perf import timed


LAST_DOCUMENT_DIRECTORY = 'documents/last_directory'
LAST_EXPORT_DIRECTORY = 'exports/last_directory'
UNTITLED_FILENAME = f'Untitled{DOCUMENT_EXTENSION}'
TOOL_LABELS = {'select':'Select', 'line':'Line', 'rectangle':'Rectangle',
               'center_rectangle':'Center Rectangle', 'circle':'Circle', 'slot':'Slot',
               'center_arc':'Center Arc', 'three_point_arc':'Three-Point Arc'}
TOOL_NAMES = {label:name for name,label in TOOL_LABELS.items()}


class MainWindow(QMainWindow):
    def __init__(self, *, settings=None, document=None):
        super().__init__()
        from hero_cad.ui.tool_island import application_settings
        self.preferences = settings if settings is not None else application_settings()
        from hero_cad.preferences import Preferences
        self.preference_store = Preferences(self.preferences, self)
        self.preferences_dialog = None
        self.commands = CommandRegistry(self)
        self.resize(1200, 780)
        self.document = Document() if document is None else document
        self.entity_context = None
        self.browser_key = None
        self.viewport = Viewport(self)
        from hero_cad.ui.body_highlight import BodyHighlight
        self.body_highlight = BodyHighlight(self)
        self.construction_planes = ConstructionPlanes(self.viewport)
        self.viewport.update_support_face = self.update_sketch_face
        self.setCentralWidget(self.viewport)
        self.browser = QTreeWidget()
        self.browser.setObjectName("modelBrowser")
        self.browser.setIconSize(QSize(22, 14))
        self.browser.setColumnCount(2)
        self.browser.setHeaderLabels(['Model · mm', 'Visible'])
        self.browser.header().setStretchLastSection(False)
        self.browser.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.browser.header().setSectionResizeMode(1, QHeaderView.Fixed)
        self.browser.setColumnWidth(1, 54)
        self.browser.viewport().installEventFilter(self)
        self.browser.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.browser.installEventFilter(self)
        self.browser.setContextMenuPolicy(Qt.CustomContextMenu)
        self.browser.customContextMenuRequested.connect(self.browser_context_menu)
        self.box_item = None
        self.add_panel("Model browser", self.browser, Qt.LeftDockWidgetArea)
        panel = QWidget()
        form = QFormLayout(panel)
        self.fields = {}
        self._box_property_id = None
        for name, label in (("width", "Width · X"), ("depth", "Depth · Y"), ("height", "Height · Z")):
            field = DimensionSpinBox()
            field.setDecimals(3)
            field.setRange(0.001, 100000)
            field.setSuffix(" mm")
            field.setValue(getattr(self.document.parameters, name))
            field.setKeyboardTracking(False)
            field.valueChanged.connect(self.update_actions)
            self.fields[name] = field
            form.addRow(label, field)
        self.apply_button = QPushButton("Apply dimensions")
        self.apply_button.clicked.connect(self.apply_dimensions)
        form.addRow(self.apply_button)
        self.property_stack = QStackedWidget()
        self.property_stack.addWidget(panel)
        self.entity_panel = QWidget()
        self.entity_form = QFormLayout(self.entity_panel)
        self.entity_fields = {}
        self.property_stack.addWidget(self.entity_panel)
        self.property_info = QLabel("Select an origin plane to create a sketch")
        self.property_info.setWordWrap(True)
        info_panel = QWidget()
        info_layout = QFormLayout(info_panel)
        info_layout.addRow(self.property_info)
        self.edit_operation_button = QPushButton("Edit operation / target / extent…")
        self.edit_operation_button.clicked.connect(self.edit_operation)
        info_layout.addRow(self.edit_operation_button)
        self.property_stack.addWidget(info_panel)
        self.property_tabs = QTabWidget()
        self.property_tabs.setObjectName("propertiesPanel")
        self.property_tabs.addTab(self.property_stack, 'Edit')
        self.history_inspector = QPlainTextEdit()
        self.history_inspector.setObjectName("historyInspector")
        self.history_inspector.setReadOnly(True)
        self.history_inspector.setAccessibleName('Feature history inspector')
        self.history_inspector.setPlaceholderText('Select a feature in the model browser to inspect its history.')
        self.property_tabs.addTab(self.history_inspector, 'History')
        self.property_tabs.setTabToolTip(1, 'Read-only feature parameters, dependencies and regeneration status')
        self.add_panel("Properties", self.property_tabs, Qt.RightDockWidgetArea)
        self.browser.currentItemChanged.connect(self.browser_selection)
        self.browser.itemSelectionChanged.connect(self.browser_multi_selection)
        self.browser.itemClicked.connect(self.body_item_clicked)
        self.browser.itemDoubleClicked.connect(lambda *_: self.edit_sketch())
        toolbar = self.addToolBar("View")
        fit = self.fit_action = QAction("Fit all", self)
        fit.setShortcut("F")
        fit.triggered.connect(self.viewport.fit)
        toolbar.addAction(fit)
        self.previous_view_action = QAction("Previous View", self)
        self.previous_view_action.setEnabled(False)
        self.previous_view_action.setToolTip("Restore the camera from before the latest face-normal alignment (one level)")
        self.previous_view_action.triggered.connect(self.viewport.previous_view)
        self.viewport.previousViewAvailable.connect(self.previous_view_action.setEnabled)
        self.viewport.previousViewAvailable.connect(lambda _: self.update_actions())
        self.viewport.viewFeedback.connect(lambda text: self.statusBar().showMessage(text, 4000))
        toolbar.addAction(self.previous_view_action)
        self.look_sketch_action = QAction('Look at Sketch', self)
        self.look_sketch_action.triggered.connect(self.viewport.look_at_sketch)
        self.look_sketch_action.setEnabled(False)
        toolbar.addAction(self.look_sketch_action)
        self.high_vis_action = QAction('High Vis', self)
        self.high_vis_action.setCheckable(True)
        toolbar.addAction(self.high_vis_action)
        self.selection_choice = QComboBox()
        for label, mode in (("Faces Only", "face"), ("Edges Only", "edge"),
                            ("Smart Select", "smart"), ("Profiles Only", "profile")):
            self.selection_choice.addItem(label, mode)
        self.selection_choice.setToolTip("Smart Select acquires nearby edges, faces and sketch regions. Explicit filters remain available.")
        self.selection_choice.currentIndexChanged.connect(self.selection_filter_changed)
        toolbar.addWidget(self.selection_choice)
        self.pick_radius = QSpinBox()
        self.pick_radius.setRange(2, 20)
        self.pick_radius.setValue(10)
        self.pick_radius.setSuffix(" px")
        self.pick_radius.setToolTip("Edge picking radius; independent of the thin rendered line")
        self.pick_radius.valueChanged.connect(lambda value: setattr(self.viewport, 'edge_tolerance_px', value))
        toolbar.addWidget(self.pick_radius)
        self.view_choice = QComboBox()
        self.view_choice.addItems(["Isometric", "Front", "Top", "Right"])
        self.view_choice.setToolTip("Standard views (select a preset to fit the model)")
        self.view_choice.textActivated.connect(self.viewport.orient)
        toolbar.addWidget(self.view_choice)
        self.axes_action = QAction("Origin Axes", self)
        self.axes_action.setCheckable(True)
        self.axes_action.setChecked(True)
        self.axes_action.setToolTip("World origin axes: X red, Y yellow, Z blue")
        self.axes_action.toggled.connect(self.viewport.sketch.guides.set_axes_visible)
        toolbar.addAction(self.axes_action)
        self.viewport.selectionChanged.connect(lambda _: self.update_status())
        self.viewport.selectionChanged.connect(lambda selection:self.clear_body_highlight() if selection is not None else None)
        self.new_sketch_action = QAction("New Sketch", self)
        self.new_sketch_action.triggered.connect(self.create_sketch)
        toolbar.addAction(self.new_sketch_action)
        self.offset_plane_action = QAction('Create Offset Plane', self)
        self.offset_plane_action.triggered.connect(self.create_offset_plane)
        toolbar.addAction(self.offset_plane_action)
        self.edit_sketch_action = QAction("Edit Sketch", self)
        self.edit_sketch_action.triggered.connect(self.edit_sketch)
        toolbar.addAction(self.edit_sketch_action)
        self.addToolBarBreak()
        self.sketch_toolbar = self.addToolBar("Sketch construction")
        self.tool_choice = QComboBox()
        self.tool_choice.addItems(list(TOOL_LABELS.values()))
        self.tool_actions = {}
        self.tool_group = QActionGroup(self)
        for name,label in TOOL_LABELS.items():
            action = QAction(label, self)
            action.setCheckable(True)
            self.tool_group.addAction(action)
            action.triggered.connect(lambda checked, tool=name: self.activate_tool(tool))
            self.commands.register('tool.'+name, action, contexts=('sketch',))
            self.tool_actions[name] = action
        self.tool_choice.currentTextChanged.connect(lambda label: self.commands.execute('tool.'+TOOL_NAMES[label]))
        self.sketch_toolbar.addWidget(self.tool_choice)
        self.construction_action = QAction('Construction', self)
        self.construction_action.setCheckable(True)
        self.construction_action.setToolTip('Draw construction geometry. X converts selected sketch entities in Select mode or toggles drawing mode.')
        self.construction_action.toggled.connect(self.set_construction_mode)
        self.sketch_toolbar.addAction(self.construction_action)
        self.construction_shortcut = QShortcut(QKeySequence('X'), self)
        self.construction_shortcut.setAutoRepeat(False)
        self.construction_shortcut.activated.connect(self.construction_key)
        self.grid_action = QAction("Grid", self)
        self.grid_action.setCheckable(True)
        self.grid_action.setChecked(True)
        self.grid_action.setToolTip("Show major and minor grid lines; independent of snapping")
        self.grid_action.toggled.connect(self.viewport.sketch.guides.set_grid_visible)
        self.sketch_toolbar.addAction(self.grid_action)
        grid_menu = QMenu('Grid appearance', self)
        self.grid_color = QComboBox()
        self.grid_color.addItems(self.viewport.sketch.guides.COLORS)
        self.grid_color.setAccessibleName('Grid color')
        color_widget = QWidgetAction(self)
        color_widget.setDefaultWidget(self.grid_color)
        grid_menu.addAction(color_widget)
        self.grid_scale_action = grid_menu.addAction('Grid Scale')
        self.grid_fade_action = grid_menu.addAction('Fade Grid in X-Ray')
        guides = self.viewport.sketch.guides
        for action, name in ((self.grid_scale_action, 'scale_visible'),
                             (self.grid_fade_action, 'fade_xray')):
            action.setCheckable(True)
            checked = self.preference_store.get('grid/v1/'+name)
            action.setChecked(checked)
            setattr(guides, name, checked)
            action.toggled.connect(lambda value, key=name: self.grid_preference(key, value))
        color = self.preference_store.get('grid/v1/color')
        guides.color = color if isinstance(color, str) and color in guides.COLORS else 'Light Grey'
        self.grid_color.setCurrentText(guides.color)
        self.grid_color.currentTextChanged.connect(lambda value: self.grid_preference('color', value))
        grid_button = QPushButton('Grid appearance ▾')
        grid_button.setMenu(grid_menu)
        self.sketch_toolbar.addWidget(grid_button)

        self.snap_grid_action = QAction("Snap to Grid", self)
        self.snap_origin_action = QAction("Origin Snap", self)
        self.snap_center_action = QAction("Center Snap", self)
        self.auto_grid_action = QAction("Auto Grid", self)
        for action, option in ((self.snap_grid_action, 'snap_grid'),
                               (self.snap_origin_action, 'snap_origin'),
                               (self.snap_center_action, 'snap_center'),
                               (self.auto_grid_action, 'automatic')):
            action.setCheckable(True)
            action.setChecked(True)
            action.toggled.connect(lambda checked, name=option: self.viewport.sketch.guides.set_option(name, checked))
            self.sketch_toolbar.addAction(action)
        self.snap_grid_action.setToolTip("Snap construction points within 8 screen pixels to minor grid intersections")
        self.snap_origin_action.setToolTip("Prioritize the local sketch origin within 8 screen pixels, independent of grid snapping")
        self.snap_center_action.setToolTip("Snap to exact circle and slot-end centers before grid intersections, independent of grid snapping")
        self.manual_grid_spacing = DimensionSpinBox()
        self.manual_grid_spacing.setDecimals(6)
        self.manual_grid_spacing.setRange(0.000001, 100000)
        self.manual_grid_spacing.setValue(1)
        self.manual_grid_spacing.setSuffix(" mm minor")
        self.manual_grid_spacing.setKeyboardTracking(False)
        self.manual_grid_spacing.setToolTip("Manual minor interval; major interval is 10 times this value. Disable Auto Grid to edit.")
        self.manual_grid_spacing.setEnabled(False)
        self.auto_grid_action.toggled.connect(lambda checked: self.manual_grid_spacing.setEnabled(not checked))
        self.manual_grid_spacing.valueChanged.connect(lambda value: self.viewport.sketch.guides.set_option('manual_spacing', value))
        self.sketch_toolbar.addWidget(self.manual_grid_spacing)
        self.finish_sketch_action = QAction("Finish Sketch", self)
        self.finish_sketch_action.triggered.connect(self.finish_sketch)
        self.sketch_toolbar.addAction(self.finish_sketch_action)
        self.finish_sketch_button = self.sketch_toolbar.widgetForAction(self.finish_sketch_action)
        self.finish_sketch_button.setObjectName('finishSketchButton')
        self.sketch_toolbar.hide()
        self.viewport.cancelRequested.connect(self.cancel_interaction)
        self.viewport.entityCreated.connect(self.entity_created)
        self.viewport.sketchEntityPicked.connect(self.entity_picked)
        self.viewport.toolHintChanged.connect(lambda _: self.update_status())
        self.viewport.toolChanged.connect(self.sync_tool)
        file_menu = self.menuBar().addMenu("&File")
        self.new_action = self.action(file_menu, "&New", QKeySequence.New, self.new_document)
        self.open_action = self.action(file_menu, "&Open…", QKeySequence.Open, self.open_document)
        self.save_action = self.action(file_menu, "&Save", QKeySequence.Save, self.save_document)
        self.action(file_menu, "Save &As…", QKeySequence.SaveAs, lambda: self.save_document(save_as=True))
        export_menu = file_menu.addMenu("&Export")
        export_menu.addAction("STL…", lambda: self.export_manufacturing("stl"))
        export_menu.addAction("STEP…", lambda: self.export_manufacturing("step"))
        edit_menu = self.menuBar().addMenu("&Edit")
        self.undo_action = self.action(edit_menu, "&Undo", QKeySequence.Undo, self.undo)
        self.redo_action = self.action(edit_menu, "&Redo", QKeySequence.Redo, self.redo)
        self.delete_action = QAction("Delete", self)
        self.delete_action.setToolTip('Delete / Backspace in the viewport or model browser')
        self.delete_action.triggered.connect(self.delete_selected)
        edit_menu.addAction(self.delete_action)
        self.viewport.deleteRequested.connect(self.delete_selected)
        self.viewport.sketchContextRequested.connect(self.viewport_context_menu)
        self.viewport.faceContextRequested.connect(self.face_context_menu)
        self.viewport.edgeContextRequested.connect(self.edge_context_menu)
        self.profile_action = QAction("Select Profile", self)
        self.profile_action.setCheckable(True)
        self.profile_action.setToolTip("Click inside an enclosed material region; holes stay empty. Select a sketch in the browser to access its profiles through bodies.")
        self.profile_action.toggled.connect(self.profile_mode_changed)
        self.profile_action.toggled.connect(lambda _: self.update_actions())
        toolbar.addAction(self.profile_action)
        self.sketch_toolbar.addAction(self.profile_action)
        self.extrude_action = QAction("Extrude…", self)
        self.extrude_action.setEnabled(False)
        self.extrude_action.triggered.connect(self.extrude_selected)
        toolbar.addAction(self.extrude_action)
        self.sketch_toolbar.addAction(self.extrude_action)
        self.viewport.profilePicked.connect(lambda _: self.update_actions())
        self.viewport.profileContextRequested.connect(self.profile_context_menu)
        self.combine_action = QAction("Combine…", self)
        self.combine_action.triggered.connect(self.combine_selected)
        toolbar.addAction(self.combine_action)
        self.chamfer_action = QAction('Chamfer…', self)
        self.chamfer_action.setToolTip('Equal-distance, asymmetric or distance-angle chamfer on selected straight, circular or arc edges of one solid')
        self.chamfer_action.triggered.connect(self.chamfer_selected)
        toolbar.addAction(self.chamfer_action)
        self.fillet_action = QAction('Fillet…', self)
        self.fillet_action.setToolTip('Round selected solid edges with a constant radius')
        self.fillet_action.triggered.connect(lambda: self.treat_selected_edges(fillet=True))
        toolbar.addAction(self.fillet_action)
        self.connected_chain_action = QAction('Select Connected Chain…', self)
        self.connected_chain_action.triggered.connect(self.select_connected_chain)
        self.tangent_chain_action = QAction('Select Tangent Chain', self)
        self.tangent_chain_action.setToolTip('Expand one selected edge to its unambiguous tangent-connected chain')
        self.tangent_chain_action.triggered.connect(self.select_tangent_chain)
        self.viewport.selectionChanged.connect(lambda _: self.update_actions())
        view_menu = self.menuBar().addMenu("&View")
        self.first_failure_action = view_menu.addAction('Go to First Unresolved Feature')
        self.first_failure_action.triggered.connect(self.go_to_first_failure)
        toolbar.addWidget(QLabel(" X-Ray: "))
        self.xray_choice = QComboBox()
        self.xray_choice.addItems(['Off', 'Celadon', 'Orange'])
        self.xray_choice.setAccessibleName('X-Ray appearance')
        self.xray_choice.currentTextChanged.connect(self.viewport.set_xray_mode)
        toolbar.addWidget(self.xray_choice)
        xray_menu = view_menu.addMenu('X-Ray')
        self.xray_actions, self.xray_group = {}, QActionGroup(self)
        for name in ('Off', 'Celadon', 'Orange'):
            action = xray_menu.addAction(name)
            action.setCheckable(True)
            action.setChecked(name == 'Off')
            self.xray_group.addAction(action)
            action.triggered.connect(lambda checked, mode=name: self.viewport.set_xray_mode(mode))
            self.xray_actions[name] = action
        self.viewport.xrayChanged.connect(self.sync_xray)
        modes = view_menu.addMenu("Display Mode")
        self.display_actions = {}
        self.display_group = QActionGroup(self)
        for mode in ('Shaded with CAD Edges', 'Shaded', 'CAD Wireframe', 'Mesh Debug'):
            action = modes.addAction(mode)
            action.setCheckable(True)
            action.setChecked(mode == self.viewport.display_mode)
            self.display_group.addAction(action)
            action.triggered.connect(lambda checked, name=mode: self.viewport.set_display_mode(name))
            self.display_actions[mode] = action
        self.show_base_box = QAction("Show base box", self)
        self.show_base_box.setCheckable(True)
        self.show_base_box.setChecked(True)
        self._base_box_visibility_explicit = False
        self.show_base_box.toggled.connect(self.base_box_visibility_changed)
        settings_menu = self.menuBar().addMenu("&Settings")
        settings_menu.addAction(self.show_base_box)
        contrast_menu = settings_menu.addMenu('High-Contrast Geometry')
        self.contrast_actions = {}
        self.contrast_group = QActionGroup(self)
        contrast = self.preference_store.get('viewport/v1/contrast')
        for mode in ('Off', 'Auto', 'Always'):
            action = contrast_menu.addAction(mode)
            action.setCheckable(True)
            self.contrast_group.addAction(action)
            action.setChecked(mode == contrast)
            action.triggered.connect(lambda checked, value=mode: self.contrast_preference(value))
            self.contrast_actions[mode] = action
        self.viewport.contrast_mode = contrast
        self.auto_hide_sketches = settings_menu.addAction('Auto-Hide Consumed Sketches')
        self.auto_hide_sketches.setCheckable(True)
        self.auto_hide_sketches.setChecked(self.preference_store.get('viewport/v1/auto_hide_sketches'))
        self.auto_hide_sketches.toggled.connect(lambda value: self.save_view_preference('auto_hide_sketches', value))
        opacity_row = QWidget()
        opacity_layout = QHBoxLayout(opacity_row)
        opacity_layout.addWidget(QLabel("Dimension popup opacity"))
        self.dimension_opacity = QSlider(Qt.Horizontal)
        self.dimension_opacity.setRange(0, 100)
        self.dimension_opacity.setValue(100)
        self.dimension_opacity.setFixedWidth(120)
        self.dimension_opacity.setAccessibleName("Dimension popup opacity")
        self.dimension_opacity.setToolTip("0% hides the dimension popup; saved application preference")
        self.dimension_opacity_value = QLabel("100%")
        self.dimension_opacity_value.setMinimumWidth(45)
        self.dimension_opacity.valueChanged.connect(self.viewport.dimensions.set_opacity)
        self.dimension_opacity.valueChanged.connect(
            lambda value: self.dimension_opacity_value.setText(f"{value}%" if value else "Off"))
        opacity_layout.addWidget(self.dimension_opacity)
        opacity_layout.addWidget(self.dimension_opacity_value)
        opacity_action = QWidgetAction(self)
        opacity_action.setDefaultWidget(opacity_row)
        view_menu.addAction(opacity_action)
        self.setup_commands()
        self.tool_island = ToolIsland(self.viewport, self.commands, settings=self.preferences, preference_store=self.preference_store)
        self.island_action = view_menu.addAction('Floating Tool Island')
        self.island_action.setCheckable(True)
        self.island_action.setChecked(self.tool_island.requested_visible)
        self.island_action.toggled.connect(self.tool_island.set_user_visible)
        self.customize_island_action = view_menu.addAction('Customize HERO Tools…')
        self.customize_island_action.triggered.connect(lambda:self.tool_island.configure())
        view_menu.addAction(self.look_sketch_action)
        view_menu.addAction(self.high_vis_action)
        self.refresh(fit=True)
        self.operation_panel = OperationPanel(self)
        settings_menu.addSeparator()
        self.preferences_action = settings_menu.addAction('Preferences…')
        self.preferences_action.triggered.connect(self.open_preferences)
        from hero_cad.ui.palette_controller import PaletteController
        self.palette_controller = PaletteController(self)
        from hero_cad.ui.presentation import PresentationController
        self.presentation = PresentationController(self)
        self.high_vis_action.toggled.connect(self.presentation.set_high_vis)
        self.presentation.highVisChanged.connect(self.high_vis_action.setChecked)
        from hero_cad.ui.preference_bindings import bind_preferences
        bind_preferences(self)
        self.palette_editor = None
        experimental = settings_menu.addMenu('Experimental')
        self.palette_action = experimental.addAction('UI Palette')
        self.palette_action.triggered.connect(self.open_palette)
        from hero_cad.ui.mobile_housing import install
        install(self)
        self.model_menu.addAction(self.chamfer_action)
        self.model_menu.addAction(self.fillet_action)
        self.model_menu.addAction(self.tangent_chain_action)
        self.model_menu.addAction(self.connected_chain_action)
        from hero_cad.ui.body_management import install as install_bodies
        install_bodies(self)
        from hero_cad.ui.body_transform import install as install_move
        install_move(self)
        self.commands.register('model.move', self.move_body_action, contexts=('model', 'face'))
        from hero_cad.ui.interaction_bindings import install as install_interaction
        install_interaction(self, edit_menu, view_menu)
        from hero_cad.ui.input_policy import install_input_policy
        from hero_cad.ui.shortcut_config import ShortcutController
        self.input_policy = install_input_policy(self)
        self.shortcuts = ShortcutController(self)
        self.shortcuts_action = settings_menu.addAction('Keyboard Shortcuts…')
        self.shortcuts_action.triggered.connect(self.shortcuts.show_dialog)
        self.update_actions()

    def selection_filter_changed(self, *_):
        mode = self.selection_choice.currentData() or 'smart'
        if hasattr(self, 'profile_action'):
            self.profile_action.setChecked(mode == 'profile')
        self.viewport.set_selection_mode(mode)

    def open_palette(self):
        from hero_cad.ui.palette_editor import PaletteEditor
        if self.palette_editor is None:
            self.palette_editor = PaletteEditor(self.palette_controller, self)
        self.palette_editor.show()
        self.palette_editor.raise_()
        self.palette_editor.activateWindow()

    def open_preferences(self):
        from hero_cad.ui.preferences_dialog import PreferencesDialog
        if self.preferences_dialog is None:
            self.preferences_dialog = PreferencesDialog(self.preference_store, self)
        self.preferences_dialog.show()
        self.preferences_dialog.raise_()
        self.preferences_dialog.activateWindow()

    def save_view_preference(self, name, value):
        self.preference_store.set('viewport/v1/'+name, value)

    def contrast_preference(self, value):
        self.save_view_preference('contrast', value)

    def grid_preference(self, name, value):
        self.preference_store.set('grid/v1/'+name, value)
        self.viewport.sketch.guides.set_option(name, value)

    def sync_xray(self, mode):
        with QSignalBlocker(self.xray_choice):
            self.xray_choice.setCurrentText(mode)
        self.xray_actions[mode].setChecked(True)

    def setup_commands(self):
        model, sketch, both = ('model', 'face'), ('sketch',), ('model', 'face', 'sketch')
        for identifier, action, contexts in (
            ('sketch.new', self.new_sketch_action, model),
            ('sketch.edit', self.edit_sketch_action, model),
            ('profile.select', self.profile_action, both),
            ('model.extrude', self.extrude_action, both),
            ('model.combine', self.combine_action, model),
            ('model.fillet', self.fillet_action, model),
            ('model.chamfer', self.chamfer_action, model),
            ('sketch.finish', self.finish_sketch_action, sketch),
            ('view.fit', self.fit_action, both),
            ('view.previous', self.previous_view_action, model),
            ('view.look_sketch', self.look_sketch_action, sketch),
            ('view.high_vis', self.high_vis_action, both),
            ('view.axes', self.axes_action, both),
            ('sketch.grid', self.grid_action, sketch),
            ('sketch.snap_grid', self.snap_grid_action, sketch),
            ('sketch.snap_origin', self.snap_origin_action, sketch),
            ('sketch.snap_center', self.snap_center_action, sketch),
            ('edit.undo', self.undo_action, both),
            ('edit.redo', self.redo_action, both),
            ('file.save', self.save_action, ()),
        ):
            self.commands.register(identifier, action, contexts=contexts)

    def activate_tool(self, name):
        self.clear_operation_preview()
        # Toolbar and island share one action; Slot uses the existing CircleTool
        # slot stages, not a separate construction implementation.
        if hasattr(self, 'profile_action'):
            self.profile_action.setChecked(False)
        self.viewport.sketch.set_tool(name)

    def profile_mode_changed(self, active):
        mode = 'profile' if active else self.selection_choice.currentData()
        if not active and mode == 'profile':
            mode = 'smart'
        with QSignalBlocker(self.selection_choice):
            self.selection_choice.setCurrentIndex(self.selection_choice.findData(mode))
        self.viewport.selection_mode = mode
        key = self.browser_key or ()
        scope = self.viewport.sketch.active_id
        if not scope and key and key[0] in ('sketch', 'entity'):
            scope = key[1]
        elif not scope and key and key[0] in ('extrude', 'revolve', 'split'):
            try:
                scope = self.document.feature(key[1]).parameters.sketch_id
            except StopIteration:
                pass
        self.viewport.profiles.set_mode(active, sketch_id=scope)

    def selected_face_reference(self):
        selection = self.viewport.selection
        if selection is None or selection.kind != 'face':
            return None, 'Select an origin plane or a supported planar face.'
        try:
            return self.document.face_reference(selection.shape, point=selection.point), ''
        except ValueError as error:
            return None, str(error)

    def selected_browser_plane(self):
        key = self.browser_key
        if not key or self.viewport.selection is not None:
            return None
        if key[0] == 'plane':
            return 'plane:' + key[1]
        if key[0] == 'offset_plane' and key[1] in self.document.plane_frames:
            return key[1]
        return None

    def update_commands(self):
        active = self.viewport.sketch.active_id is not None
        if hasattr(self, 'sketch_clipboard'):
            from hero_cad.ui.interaction_bindings import update_actions
            update_actions(self)
        key = self.browser_key or ()
        reference, face_reason = self.selected_face_reference() if not active else (None, '')
        plane = self.selected_browser_plane() is not None
        self.offset_plane_action.setEnabled(not active and (reference is not None or plane))
        self.construction_shortcut.setEnabled(active)
        self.construction_action.setEnabled(active)
        with QSignalBlocker(self.construction_action):
            self.construction_action.setChecked(active and self.viewport.sketch.construction_mode)
        self.commands.enable('sketch.new', not active and (reference is not None or plane),
                             'Finish the current sketch first.' if active else face_reason)
        editable = bool(key and key[0] in ('sketch', 'entity', 'extrude', 'revolve', 'split'))
        status = self.document.statuses.get(key[1]) if editable else None
        valid = bool(status and status.valid)
        self.commands.enable('sketch.edit', not active and editable and valid,
                             'Finish the current sketch first.' if active else 'Select a resolved sketch or extrusion in the browser.')
        self.commands.enable('sketch.finish', active, 'No sketch is being edited.')
        self.commands.enable('view.look_sketch', active, 'Enter a sketch first.')
        self.commands.enable('model.extrude', self.viewport.profiles.selection is not None,
                             'Use Select Profile and click inside an enclosed material region.')
        self.commands.enable('model.combine', not active and len(self.selected_body_ids()) >= 2,
                             'Finish sketch editing and select at least two current bodies.')
        edge, edge_reason = self.selected_chamfer_edge() if not active else (None, 'Finish the current sketch first.')
        self.commands.enable('model.chamfer', edge is not None, edge_reason)
        self.commands.enable('model.fillet', edge is not None, edge_reason)
        self.connected_chain_action.setEnabled(not active and edge is not None)
        self.tangent_chain_action.setEnabled(not active and edge is not None and len(self.viewport.selections) == 1)
        if not self.viewport.sketch.features and self.profile_action.isChecked():
            self.profile_action.setChecked(False)
        self.commands.enable('profile.select', bool(self.viewport.sketch.features), 'Create a sketch with a closed profile first.')
        for name, action in self.tool_actions.items():
            self.commands.enable('tool.'+name, active, 'Enter a sketch first.')
            action.setChecked(active and not self.viewport.profiles.active and self.viewport.sketch.controller.name == name)
        for identifier in ('sketch.grid', 'sketch.snap_grid', 'sketch.snap_origin', 'sketch.snap_center'):
            self.commands.enable(identifier, active, 'Enter a sketch first.')
        for identifier in ('edit.undo', 'edit.redo', 'view.previous'):
            action = self.commands.commands[identifier].action
            self.commands.enable(identifier, action.isEnabled(),
                                 'No previous face-aligned view.' if identifier == 'view.previous' else 'No history step available.')
        if hasattr(self, 'create_box_action'):
            from hero_cad.ui.body_management import update_actions
            update_actions(self)
        if hasattr(self, 'move_body_action'):
            from hero_cad.ui.body_transform import update_actions
            update_actions(self)
        if hasattr(self, 'arc_action'):
            from hero_cad.ui.mobile_housing import update_actions
            update_actions(self)
        if hasattr(self, 'tool_island'):
            context = 'sketch' if active else 'face' if reference is not None else 'model'
            hint = ('Draw in the active sketch; Esc cancels construction.' if active else
                    'New Sketch attaches to the selected planar face.' if reference is not None else
                    'New Sketch uses the selected plane.' if plane else face_reason)
            self.tool_island.set_context(context, hint)

    def add_panel(self, title, widget, area):
        dock = QDockWidget(title, self)
        dock.setWidget(widget)
        self.addDockWidget(area, dock)

    def eventFilter(self, watched, event):
        if watched is self.browser.viewport() and event.type() in (QEvent.MouseButtonPress, QEvent.MouseButtonRelease, QEvent.MouseButtonDblClick):
            pos = event.position().toPoint()
            item = self.browser.itemAt(pos)
            key = item.data(0, Qt.UserRole) if item else None
            if self.browser.columnAt(pos.x()) == 1 and key and key[0] == 'body':
                if event.type() == QEvent.MouseButtonRelease and event.button() == Qt.LeftButton:
                    from hero_cad.ui.body_management import toggle_visibility
                    toggle_visibility(self,(key[1],))
                return True
            if self.browser.columnAt(pos.x()) == 1 and key and key[0] == 'offset_plane':
                if event.type() == QEvent.MouseButtonRelease and event.button() == Qt.LeftButton:
                    feature = self.document.feature(key[1])
                    try:
                        self.edit_document(lambda d: d.set_plane_visibility(feature.id, not feature.plane_visible),
                                           reuse_unchanged_solids=True)
                    except ValueError as error:
                        self.statusBar().showMessage(str(error), 5000)
                        return True
                    self._prepared_refresh = None
                    item.setText(1, '○' if feature.plane_visible else '●')
                    item.setToolTip(1, 'Click to show plane' if feature.plane_visible else 'Click to hide plane')
                    self.update_history_inspector()
                    self.viewport.update_clipping()
                    self.viewport.GetRenderWindow().Render()
                return True
            if self.browser.columnAt(pos.x()) == 1 and key and key[0] == 'sketch':
                if event.type() == QEvent.MouseButtonRelease and event.button() == Qt.LeftButton:
                    feature = self.document.feature(key[1])
                    try:
                        self.edit_document(lambda d: d.set_sketch_visibility(feature.id, not feature.sketch_visible), reuse_unchanged_solids=True)
                    except Exception as error:
                        self.statusBar().showMessage(str(error), 5000)
                        return True
                    self._prepared_refresh = None
                    self.viewport.sketch.update(f for f in self.document.sketches if self.document.statuses[f.id].valid)
                    item.setText(1, '●' if not feature.sketch_visible else '○')
                    item.setToolTip(1, 'Click to hide sketch' if not feature.sketch_visible else 'Click to show sketch; editing temporarily reveals it')
                    self.update_history_inspector()
                    self.update_actions()
                    self.update_status()
                    self.viewport.GetRenderWindow().Render()
                return True
        if watched is self.browser and event.type() == QEvent.KeyPress and event.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            self.delete_selected()
            return True
        return super().eventFilter(watched, event)

    def action(self, menu, title, shortcut, callback):
        action = QAction(title, self)
        action.setShortcut(shortcut)
        action.triggered.connect(callback)
        menu.addAction(action)
        return action

    def interpret_property_text(self):
        if not self.entity_context and self._box_property_id is None:
            return
        fields = self.entity_fields if self.entity_context else self.fields
        for field in fields.values():
            field.interpretText()

    def field_parameters(self):
        current = self.document.feature(self._box_property_id).parameters
        return BoxParameters(**{
            n: f.value() if f.value() != self._shown_values[n] else getattr(current, n)
            for n, f in self.fields.items()
        })

    def has_pending_edits(self):
        if self.entity_context:
            return any(f.value() != self.entity_shown[n] for n, f in self.entity_fields.items())
        return self._box_property_id is not None and any(f.value() != self._shown_values[n] for n, f in self.fields.items())

    def update_actions(self):
        # Signals can arrive while the property panel is being constructed.
        if not hasattr(self, 'undo_action'):
            return
        pending = self.has_pending_edits()
        if hasattr(self, 'combine_action'):
            self.combine_action.setEnabled(not self.viewport.sketch.active_id and len(self.selected_body_ids()) >= 2)
        self.undo_action.setEnabled(pending or self.document.can_undo)
        self.redo_action.setEnabled(not pending and self.document.can_redo)
        active = self.viewport.sketch.active_id is not None
        key = self.browser_key or ()
        self.sketch_toolbar.setVisible(active)
        self.selection_choice.setEnabled(not active)
        self.view_choice.setEnabled(not active)
        name = self.document.path.name if self.document.path else "Untitled"
        marker = " *" if self.document.dirty or pending else ""
        self.setWindowTitle(f"HERO-CAD {__version__} — {name}{marker}")
        if hasattr(self, 'show_base_box'):
            from hero_cad.ui.body_management import legacy_box
            self.show_base_box.setEnabled(any(f.id in self.document.active_body_ids and legacy_box(self.document,f.id) for f in self.document.features if f.type == 'box'))
            self.show_base_box.setToolTip('Legacy unnamed Box visibility. Named intentional bodies use their visibility control in Bodies.')
        if 'sketch.new' in self.commands.commands:
            self.update_commands()

    def base_box_visibility_changed(self, checked):
        self.clear_operation_preview()
        previous = getattr(self, '_displayed_solid_state', None)
        try:
            self.display_solids()
        except Exception as error:
            if previous is not None:
                with QSignalBlocker(self.show_base_box):
                    self.show_base_box.setChecked(previous[2])
            self.document.last_failure = FeatureError('display', str(error), stage=getattr(error, 'stage', None) or 'display_preparation')
            self.statusBar().showMessage(str(error), 5000)
            return
        self._base_box_visibility_explicit = True
        self.viewport.sketch.update(self.viewport.sketch.features)
        self.viewport.GetRenderWindow().Render()
        self.update_status()

    def update_sketch_face(self):
        from hero_cad.ui.support_face import update_support_face
        update_support_face(self)

    @timed('ui.prepare_display')
    def prepare_document_display(self, document, *, fit=False, reuse_unchanged_solids=False, preview_surface=None, finish_sketch=False):
        """Fallible display work happens before any document/history publication."""
        checked = self.show_base_box.isChecked()
        has_extrusions = any(f.type in SOLID_TYPES and f.type != 'box' and document.statuses[f.id].valid for f in document.features)
        from hero_cad.ui.body_management import legacy_box
        has_legacy_box = any(legacy_box(document,f.id) for f in document.features if f.type == 'box')
        if has_legacy_box and not self._base_box_visibility_explicit and (not has_extrusions or not getattr(self, '_had_extrusions', False)):
            checked = not has_extrusions
        # Empty or named-body documents do not use this legacy filter. Retain
        # the explicit session preference for a later legacy document instead
        # of resetting it while the action is disabled.
        bodies = self.current_visible_body_ids(document=document,checked=checked)
        previous = getattr(self, '_displayed_solid_state', None)
        owner = getattr(document, '_candidate_owner', document)
        unchanged = (previous is not None and previous[0] is owner
                     and previous[1] is document.shape and previous[2] == checked
                     and len(previous) > 3 and previous[3] == bodies)
        solid, visible_volume, label = None, getattr(self, 'visible_volume', 0.), getattr(self, 'volume_label', 'Volume')
        # Preview temporarily blanks live solid mappings. An unchanged native
        # document can reuse its retained baseline, never that empty viewport.
        panel = getattr(self, 'operation_panel', None)
        saved = getattr(panel, '_base_display', None)
        if unchanged and saved is not None and saved[0] is owner and saved[2] == checked:
            solid = saved[3]
        if not unchanged:
            shapes = [document.solid_shapes[i] for i in bodies]
            visible = compound(shapes)
            visible_volume = volume(visible)
            label = 'Volume (sum of bodies)' if len(shapes) > 1 else 'Volume'
            surface = preview_surface[1] if preview_surface is not None and preview_surface[0] == bodies else None
            solid = self.viewport.prepare_shape(visible, surface=surface)
        sketches = tuple(f for f in document.sketches if document.statuses[f.id].valid)
        sketch_display = self.viewport.sketch.prepare_features(sketches, reset_preview=True, finish=finish_sketch)
        from hero_cad.ui.support_face import prepare_support_face
        v = self.viewport
        active = None if finish_sketch else next((f for f in sketches if f.id == v.sketch.active_id), None)
        faces = solid.faces if solid is not None else getattr(v, 'faces', [])
        surface = solid.mapper.GetInput() if solid is not None else v.mapper.GetInput()
        support = prepare_support_face(self, document, active, faces, surface, checked, force=not unchanged)
        support_mapper = v.support_mapper
        if support[1] and support[2] is not support_mapper.GetInput():
            from vtkmodules.vtkRenderingCore import vtkPolyDataMapper
            support_mapper = vtkPolyDataMapper()
            support_mapper.ScalarVisibilityOff()
            support_mapper.SetResolveCoincidentTopologyToPolygonOffset()
            support_mapper.SetRelativeCoincidentTopologyPolygonOffsetParameters(-1, -1)
            support_mapper.SetInputData(support[2])
        return dict(solid=solid, sketch_display=sketch_display, sketches=sketches,
                    support=support, support_mapper=support_mapper,
                    planes=self.construction_planes.prepare(document, self.browser_key),
                    checked=checked, has_extrusions=has_extrusions,
                    volume=visible_volume, label=label, body_ids=bodies)

    @timed('ui.publish_display')
    def publish_document_display(self, candidate, prepared, *, replacement=False):
        """One synchronous reference swap; no regeneration, conversion or render."""
        old_document = self.document
        old_features = old_document.features
        old_state = old_document.__dict__
        v = self.viewport
        old_solid, old_sketch = v.solid_state(), v.sketch.display_state()
        old_sketches = v.sketch.features
        old_planes = self.construction_planes.state
        old_support = (v.support_mapper, getattr(v, '_support_key', None),
                       getattr(v, '_support_available', False), v.support_actor.GetVisibility())
        presentation = getattr(self, 'presentation', None)
        old_presentation = (list(presentation.contexts), v.xray_mode, presentation._effective_override) if presentation else None
        stage = 'document_publication'
        try:
            if replacement and candidate is not old_document and presentation is not None:
                presentation.reset_contexts()
            if replacement:
                self.document = candidate
            else:
                old_document.adopt_candidate(candidate)
            stage = 'viewport_presentation'
            if prepared['solid'] is not None:
                v.install_shape(prepared['solid'])
            v.sketch.install_display(prepared['sketch_display'])
            v.sketch.features = prepared['sketches']
            self.construction_planes.install(prepared['planes'])
            v.support_actor.SetMapper(prepared['support_mapper'])
            v.support_mapper = prepared['support_mapper']
            v._support_key, v._support_available, _ = prepared['support']
            v.support_actor.SetVisibility(v._support_available)
        except Exception as error:
            self.document = old_document
            old_document.__dict__ = old_state
            if old_presentation is not None:
                presentation.contexts, v.xray_mode, presentation._effective_override = old_presentation
                self.sync_xray(v.xray_mode)
            v.install_shape(old_solid)
            v.sketch.install_display(old_sketch)
            v.sketch.features = old_sketches
            self.construction_planes.install(old_planes)
            v.support_mapper, v._support_key, v._support_available, visible = old_support
            v.support_actor.SetMapper(v.support_mapper)
            v.support_actor.SetVisibility(visible)
            raise FeatureError('display', str(error), stage=stage) from error
        self._prepared_refresh = (self.document, self.document.features, self.document.shape, prepared)
        if replacement and old_document is not self.document:
            self._isolated_body_ids = None
            self._isolation_document = None
            self.clear_body_highlight(render=False)
        self.visible_volume, self.volume_label = prepared['volume'], prepared['label']
        with QSignalBlocker(self.show_base_box):
            self.show_base_box.setChecked(prepared['checked'])
        if prepared['solid'] is not None:
            self._displayed_solid_state = (self.document, self.document.shape, prepared['checked'], prepared['body_ids'])
            self.viewport.clear_selection(render=False)
        if self.document is not old_document or self.document.features != old_features:
            # The model/display transaction has committed. Optional feedback
            # teardown cannot turn that valid publication into a reported
            # failed edit after the old document has already been replaced.
            try:
                self.clear_operation_preview()
            except Exception as error:
                preview = getattr(self, 'temporary_preview', None)
                if preview is not None:
                    preview.timer.stop()
                    preview.actor.VisibilityOff()
                self.statusBar().showMessage('Document updated; preview cleanup unavailable: '+str(error),6000)

    def edit_document(self, edit, *, fit=False, reuse_unchanged_solids=False):
        candidate = self.document.candidate()
        try:
            result = edit(candidate)
        except FeatureError as error:
            failure = error if error.stage else FeatureError(error.feature_id, error.status.error, stage='geometry_evaluation')
            self.document.last_failure = failure
            if failure is error:
                raise
            raise failure from error
        try:
            prepared = self.prepare_document_display(candidate, fit=fit, reuse_unchanged_solids=reuse_unchanged_solids)
            self.publish_document_display(candidate, prepared)
        except Exception as error:
            failure = error if isinstance(error, FeatureError) else FeatureError('display', str(error), stage=getattr(error, 'stage', None) or 'display_preparation')
            self.document.last_failure = failure
            if failure is error:
                raise
            raise failure from error
        if hasattr(self, 'operation_panel') and self.operation_panel.active:
            self.operation_panel.cancel(restore=False)
        return result

    def display_solids(self, fit=False, *, prepared=None):
        if prepared is None:
            shown = set(self.current_visible_body_ids())
            shapes = [shape for identifier,shape in self.document.solid_shapes.items() if identifier in shown]
            visible = compound(shapes)
            visible_volume = volume(visible)
            solid = self.viewport.prepare_shape(visible)
            previous = self.viewport.solid_state()
            try:
                self.viewport.install_shape(solid)
            except Exception:
                self.viewport.install_shape(previous)
                raise
            self.visible_volume = visible_volume
            self.volume_label = 'Volume (sum of bodies)' if len(shapes) > 1 else 'Volume'
        else:
            self.visible_volume, self.volume_label = prepared['volume'], prepared['label']
        self.viewport.present_shape(fit=fit)
        self._displayed_solid_state = (self.document, self.document.shape, self.show_base_box.isChecked(),self.current_visible_body_ids())

    @timed('ui.refresh')
    def refresh(self, fit=False, *, reuse_unchanged_solids=False):
        self.clear_body_highlight(render=False)
        pending = getattr(self, '_prepared_refresh', None)
        if (pending is not None and pending[0] is self.document and pending[1] is self.document.features
                and pending[2] is self.document.shape):
            prepared = pending[3]
        else:
            prepared = self.prepare_document_display(self.document, fit=fit, reuse_unchanged_solids=reuse_unchanged_solids)
            self.publish_document_display(self.document, prepared, replacement=True)
        self._prepared_refresh = None
        if hasattr(self, 'operation_panel') and self.operation_panel.active:
            self.operation_panel.cancel(restore=False)
        self.viewport.dimensions.reset()
        self.viewport.profiles.clear()
        self.viewport.profiles.cache.clear()
        with QSignalBlocker(self.show_base_box):
            self.show_base_box.setChecked(prepared['checked'])
        self._had_extrusions = prepared['has_extrusions']
        for name, field in self.fields.items():
            with QSignalBlocker(field):
                field.setValue(getattr(self.document.parameters, name))
                field.setToolTip(f"Stored dimension: {getattr(self.document.parameters, name):.15g} mm")
        # Preserve untouched loaded values even if the editor displays fewer decimals.
        self._shown_values = {n: f.value() for n, f in self.fields.items()}
        # Entity commits may retain the entire evaluated solid state. Keep its
        # meshes AND picking maps together, never meshes over regenerated shapes.
        if prepared['solid'] is not None:
            self.display_solids(fit=fit, prepared=prepared)
        else:
            self.viewport.clear_selection(render=False)
        self.viewport.sketch.update(f for f in self.document.sketches if self.document.statuses[f.id].valid)
        scope = self.viewport.profiles.scope_id
        if scope and not any(f.id == scope for f in self.viewport.sketch.features):
            self.profile_action.setChecked(False)
        self.viewport.sketch.preview_actor.VisibilityOff()
        if self.viewport.sketch.controller.tool:
            self.viewport.sketch.controller.tool.cancel()
        if self.entity_context:
            try:
                self.current_entity()
            except (StopIteration, AttributeError):
                self.entity_context = None
        self.rebuild_browser()
        self.construction_planes.install(self.construction_planes.prepare(self.document, self.browser_key))
        self.show_properties()
        if fit:
            self.viewport.fit()
        self.update_status()
        self.update_actions()
        # set_shape renders before sketch meshes and previews are refreshed.
        # Present the completed scene now, without waiting for another input.
        if not fit:
            self.viewport.GetRenderWindow().Render()

    def apply_dimensions(self):
        try:
            self.interpret_property_text()
            if not self.has_pending_edits():
                if self.operation_panel.active:
                    self.operation_panel.cancel()
                return True
            if self.entity_context:
                entity = self.current_entity()
                values = self.entity_values()
                if self.entity_context[0] in ('extrude', 'chamfer', 'fillet'):
                    feature = self.document.feature(self.entity_context[1])
                    self.edit_document(lambda d: d.replace_feature(replace(feature, parameters=replace(entity, **values))), reuse_unchanged_solids=True)
                else:
                    self.edit_document(lambda d: d.update_entity(self.entity_context[0], replace(entity, **values)), reuse_unchanged_solids=True)
            else:
                parameters = self.field_parameters()
                feature = self.document.feature(self._box_property_id)
                self.edit_document(lambda d: d.replace_feature(replace(feature, parameters=parameters)),
                                   reuse_unchanged_solids=True)
        except Exception as error:
            QMessageBox.warning(self, "Cannot update parameters", str(error))
            return False
        self.refresh(reuse_unchanged_solids=True)
        return True

    def cancel_interaction(self, *, history=False, restore=True):
        """End temporary input routing without changing camera or preferences."""
        self.clear_operation_preview()
        self.clear_body_highlight()
        self.profile_action.setChecked(False)
        self.viewport.profiles.set_mode(False)
        self.viewport.dimensions.reset()
        if self.viewport.sketch.controller.tool and not history:
            self.viewport.sketch.set_tool('select')
        if self.operation_panel.active:
            self.operation_panel.cancel(restore=restore)
        self.update_actions()

    def undo(self):
        self.clear_operation_preview()
        try:
            # Undo first cancels uncommitted property edits.
            if not self.has_pending_edits():
                self.edit_document(lambda d: d.undo())
        except Exception as error:
            QMessageBox.warning(self, "Cannot undo", str(error))
            return
        self.cancel_interaction(history=True, restore=False)
        self.refresh()

    def redo(self):
        if self.has_pending_edits():
            return
        self.clear_operation_preview()
        try:
            self.edit_document(lambda d: d.redo())
        except Exception as error:
            QMessageBox.warning(self, "Cannot redo", str(error))
            return
        self.cancel_interaction(history=True, restore=False)
        self.refresh()

    def document_directory(self, *, for_save=False):
        current = self.document.path
        last = self.preferences.value(LAST_DOCUMENT_DIRECTORY, '', type=str)
        for directory in (current.parent if current else None, Path(last) if last else None):
            if directory and directory.is_absolute() and os.path.isdir(directory):
                return directory

        documents = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
        home = Path.home()
        root = Path(documents) if Path(documents).is_absolute() else home
        models = root / 'HERO-CAD' / 'Models'
        if for_save:
            try:
                models.mkdir(parents=True, exist_ok=True)
                if not os.access(models, os.R_OK | os.W_OK | os.X_OK):
                    raise PermissionError(f'Cannot read or write {models}')
                return models
            except OSError as error:
                fallback = os.path.isdir(home) and os.access(home, os.R_OK | os.W_OK | os.X_OK)
                message = f'Cannot use the HERO-CAD Models directory at {models}.\n{error}'
                if fallback:
                    message += f'\nSave As will start in {home}.'
                QMessageBox.warning(self, 'HERO-CAD Models directory unavailable', message)
                return home if fallback else None
        return next((directory for directory in (models, root) if os.path.isdir(directory)), home)

    def remember_document_directory(self):
        self.preferences.setValue(LAST_DOCUMENT_DIRECTORY, str(self.document.path.parent))
        self.preferences.sync()

    def select_document_save_path(self, directory, filename):
        return SaveDocumentDialog(self, directory, filename).select_path()

    def select_document_open_path(self, directory):
        return DocumentDialog(self, directory).select_path()

    def save_document(self, checked=False, *, save_as=False):
        path = self.document.path
        if save_as or path is None or path.suffix.lower() != DOCUMENT_EXTENSION:
            directory = self.document_directory(for_save=True)
            if directory is None:
                return False
            filename = path.name if path and path.suffix.lower() == DOCUMENT_EXTENSION else UNTITLED_FILENAME
            path = self.select_document_save_path(directory, filename)
            if not path:
                return False
        if not self.apply_dimensions():
            return False
        try:
            self.document.save(path)
        except Exception as error:
            QMessageBox.warning(self, "Cannot save document", str(error))
            return False
        self.remember_document_directory()
        self.update_actions()
        return True

    def export_manufacturing(self, format_name):
        from hero_cad.ui.export_controller import export_manufacturing
        return export_manufacturing(self,format_name)

    def confirm_replace(self):
        # Commit text to spinbox values before checking staged edits.
        self.interpret_property_text()
        if not (self.document.dirty or self.has_pending_edits()):
            return True
        answer = QMessageBox.question(
            self, "Unsaved changes", "Save changes before continuing?",
            QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
            QMessageBox.Save)
        if answer == QMessageBox.Save:
            return self.save_document()
        return answer == QMessageBox.Discard

    def new_document(self):
        if not self.confirm_replace():
            return
        self.clear_operation_preview()
        try:
            replacement = Document()
            prepared = self.prepare_document_display(replacement, fit=True)
            self.publish_document_display(replacement, prepared, replacement=True)
        except Exception as error:
            self.document.last_failure = FeatureError('display', str(error), stage=getattr(error, 'stage', None) or 'display_preparation')
            QMessageBox.warning(self, 'Cannot create document', str(error))
            return
        self.refresh(fit=True)

    def open_document(self):
        selected = self.select_document_open_path(self.document_directory())
        if not selected:
            return
        try:
            replacement = Document.load(selected)
        except Exception as error:
            QMessageBox.warning(self, "Cannot open document", str(error))
            return
        if not self.confirm_replace():
            return
        try:
            # Saving in the prompt may have changed the selected file itself.
            replacement = Document.load(selected)
        except Exception as error:
            QMessageBox.warning(self, "Cannot open document", str(error))
            return
        try:
            self.clear_operation_preview()
            prepared = self.prepare_document_display(replacement, fit=True)
            self.publish_document_display(replacement, prepared, replacement=True)
        except Exception as error:
            failure = FeatureError('display', str(error), stage=getattr(error, 'stage', None) or 'display_preparation')
            self.document.last_failure = failure
            QMessageBox.warning(self, 'Cannot open document', str(failure))
            return
        self.remember_document_directory()
        self.refresh(fit=True)

    def current_entity(self):
        sketch_id, entity_id = self.entity_context
        if sketch_id in ('extrude', 'chamfer', 'fillet'):
            return self.document.feature(entity_id).parameters
        return next(e for e in self.document.feature(sketch_id).parameters.entities if e.id == entity_id)

    def entity_values(self):
        entity = self.current_entity()
        return {n: (f.value() if f.value() != self.entity_shown[n] else getattr(entity, n))
                for n, f in self.entity_fields.items()}

    @timed('ui.properties')
    def show_properties(self):
        self._box_property_id = None
        self.update_history_inspector()
        self.edit_operation_button.setVisible(bool(self.browser_key and (self.browser_key[0] in ('extrude','extrude_part','transform','boolean','chamfer','fillet',*HOUSING_TYPES) or self.browser_key[0] == 'body' and self.document.feature(self.browser_key[1]).type != 'box')))
        if self.entity_context:
            while self.entity_form.rowCount():
                self.entity_form.removeRow(0)
            self.entity_fields = {}
            entity = self.current_entity()
            extrusion = self.entity_context[0] == 'extrude'
            chamfer = self.entity_context[0] in ('chamfer', 'fillet')
            fillet = self.entity_context[0] == 'fillet'
            solid_operation = extrusion or chamfer
            self.entity_form.addRow(QLabel('Fillet · constant radius' if fillet else 'Chamfer · ' + entity.mode.replace('_', ' ') if chamfer else f"Extrusion · {entity.operation} · {entity.extent}" if extrusion else type(entity).__name__ + " · local sketch coordinates"))
            if chamfer:
                status = self.document.statuses[self.entity_context[1]]
                info = QLabel('Target: ' + self.body_label(entity.target_id) + f'\nSelected edges: {len(entity.edges)}' + ('\n' + edge_description(entity.edges[0]) if len(entity.edges) == 1 else '')
                              + ('\nResolved' if status.valid else '\n' + status.error))
                info.setWordWrap(True)
                self.entity_form.addRow(info)
            for parameter in data_fields(entity):
                editable_distances = ('distance', 'distance2') if extrusion and entity.extent == 'two_sides' else ('distance',)
                if fillet:
                    editable_distances = ('radius',)
                if parameter.name in ('id', 'construction') or (solid_operation and parameter.name not in editable_distances):
                    continue
                name = parameter.name
                field = DimensionSpinBox()
                field.setDecimals(9)
                field.setRange(0.000001 if name in ('width', 'height', 'radius', 'distance') else -1000000, 1000000)
                if extrusion:
                    field.setRange(0 if entity.extent == 'two_sides' else .000001 if entity.extent == 'symmetric' else -100000, 100000)
                elif chamfer:
                    field.setRange(0.000001, 100000)
                field.setSuffix(" °" if name in ('angle','start','sweep') else " mm")
                field.setValue(getattr(entity, name))
                field.setToolTip(f"Stored: {getattr(entity, name):.17g}")
                field.setEnabled(not extrusion or entity.extent in ('distance', 'symmetric', 'two_sides'))
                field.setKeyboardTracking(False)
                field.valueChanged.connect(self.update_actions)
                self.entity_fields[name] = field
                label = ('Total thickness' if entity.extent == 'symmetric' else
                         'Along normal (+)' if name == 'distance' else 'Opposite normal (−)') if extrusion and entity.extent in ('symmetric', 'two_sides') else name.replace('_', ' ').title()
                self.entity_form.addRow(label, field)
            self.entity_shown = {n: f.value() for n, f in self.entity_fields.items()}
            self.entity_apply = QPushButton('Apply fillet radius' if fillet else 'Apply chamfer distance' if chamfer else "Apply extrusion distance" if extrusion else "Apply entity parameters")
            self.entity_apply.clicked.connect(self.apply_dimensions)
            self.entity_form.addRow(self.entity_apply)
            if extrusion:
                button = QPushButton('Edit operation / target / extent…')
                button.clicked.connect(self.edit_operation)
                self.entity_form.addRow(button)
            self.property_stack.setCurrentIndex(1)
            self.viewport.sketch.select_entity(None if solid_operation else entity.id)
        elif self.browser_key and self.browser_key[0] != 'box':
            self.property_stack.setCurrentIndex(2)
            if self.browser_key[0] == 'body':
                identifier = self.browser_key[1]
                self.property_info.setText(self.document.body_name(identifier) + '\nCurrent ' + self.document.feature(identifier).type.replace('_',' ') + f' body · {volume(self.document.solid_shapes[identifier]):.9g} mm³\n' + ('Visible' if self.document.body_visible(identifier) else 'Hidden'))
            elif self.browser_key[0] == 'offset_plane':
                feature = self.document.feature(self.browser_key[1])
                status = self.document.statuses[feature.id]
                self.property_info.setText(f'Offset plane · {feature.parameters.offset:g} mm\n' +
                                           (status.error or 'Use Edit Offset in the browser context menu.'))
            elif self.browser_key[0] == 'boolean':
                feature = self.document.feature(self.browser_key[1])
                p,status = feature.parameters,self.document.statuses[feature.id]
                self.property_info.setText(f'Combine · {p.operation}\nTarget: {self.body_label(p.target_id)}\nTools: ' + ', '.join(self.body_label(t) for t in p.tool_ids) + ('\n'+status.error if not status.valid else ''))
            elif self.browser_key[0] in HOUSING_TYPES:
                feature = self.document.feature(self.browser_key[1])
                status = self.document.statuses[feature.id]
                from hero_cad.ui.mobile_housing import description
                self.property_info.setText(description(self, feature) + ('\n' + status.error if not status.valid else '\nUse Edit Operation to change dimensions.'))
            elif self.browser_key[0] in ('transform', 'extrude_part'):
                feature = self.document.feature(self.browser_key[1])
                self.property_info.setText(feature_history_text(self.document, feature.id))
            elif self.browser_key[0] == 'sketch':
                feature = self.document.feature(self.browser_key[1])
                status = self.document.statuses[feature.id]
                self.property_info.setText(self.sketch_plane_label(feature) + (" · Resolved" if status.valid else " · " + status.error))
            else:
                self.property_info.setText("Select an Origin plane or right-click a supported solid face for New Sketch.")
        else:
            box = (self.document.feature(self.browser_key[1]) if self.browser_key else
                   next((f for f in self.document.features if f.type == 'box'), None))
            if box:
                self._box_property_id = box.id
                parameters = box.parameters
                for name,field in self.fields.items():
                    with QSignalBlocker(field):
                        field.setValue(getattr(parameters,name))
                self._shown_values = {name:field.value() for name,field in self.fields.items()}
                self.property_stack.setCurrentIndex(0)
            else:
                self.property_info.setText('Empty model. Select an Origin plane for New Sketch, or choose Model → Create Box.')
                self.property_stack.setCurrentIndex(2)

    def update_history_inspector(self):
        key = self.browser_key
        identifier = key[1] if key and key[0] in ('box', 'sketch', 'extrude', 'boolean', 'chamfer', 'fillet', 'offset_plane', 'entity', 'body', *HOUSING_TYPES) else None
        if identifier and any(f.id == identifier for f in self.document.features):
            text = feature_history_text(self.document, identifier)
        else:
            text = ''
        # Preserve selection/scroll on redundant refreshes; content is never an
        # editable source of model state and has no textChanged write callback.
        if text != self.history_inspector.toPlainText():
            self.history_inspector.setPlainText(text)

    @timed('ui.browser')
    def rebuild_browser(self):
        expanded = {key: item.isExpanded() for key, item in getattr(self, 'browser_items', {}).items()}
        roots = {self.browser.topLevelItem(i).text(0): self.browser.topLevelItem(i).isExpanded()
                 for i in range(self.browser.topLevelItemCount())}
        earliest = first_failure(self.document)
        self.first_failure_action.setEnabled(earliest is not None)
        with QSignalBlocker(self.browser):
            self.browser.clear()
            origin = QTreeWidgetItem(self.browser, ["Origin"])
            self.browser_items = {}
            for plane in PLANES:
                item = QTreeWidgetItem(origin, [plane + " Plane"])
                key = ('plane', plane)
                item.setData(0, Qt.UserRole, key)
                self.browser_items[key] = item
            origin.setExpanded(True)
            construction = (QTreeWidgetItem(self.browser, ['Construction'])
                            if any(f.type == 'offset_plane' for f in self.document.features) else None)
            if construction is not None:
                construction.setExpanded(True)
            body = QTreeWidgetItem(self.browser, ["Bodies"])
            history = QTreeWidgetItem(self.browser, ["Model History"])
            self.box_item = None
            for feature in self.document.features:
                if feature.id not in self.document.active_body_ids:
                    continue
                item = QTreeWidgetItem(body,[self.document.body_name(feature.id)])
                key = ('body',feature.id)
                item.setData(0,Qt.UserRole,key)
                enabled = self.document.body_visible(feature.id)
                shown = feature.id in self.current_visible_body_ids()
                item.setText(1,'●' if shown else '○')
                item.setToolTip(1,'Click to hide body' if shown else 'Temporarily filtered; click to show body' if enabled else 'Click to show body')
                item.setToolTip(0,f'Current body · {feature.type.replace("_"," ").title()}\nSelect to highlight; right-click to rename, hide or isolate.')
                self.browser_items[key] = item
            for feature in self.document.features:
                status = self.document.statuses[feature.id]
                if feature.type == 'box':
                    item = QTreeWidgetItem(history, ["Box"])
                    self.box_item = item
                    key = ('box', feature.id)
                elif feature.type == 'offset_plane':
                    number = sum(k[0] == 'offset_plane' for k in self.browser_items) + 1
                    item = QTreeWidgetItem(construction, [f'Plane {number} · {feature.parameters.offset:g} mm'])
                    key = ('offset_plane', feature.id)
                    item.setText(1, '●' if feature.plane_visible else '○')
                    item.setToolTip(1, 'Click to hide plane' if feature.plane_visible else 'Click to show plane')
                elif feature.type == 'extrude':
                    item = QTreeWidgetItem(history, [f"Extrusion · {feature.parameters.distance:g} mm · {feature.parameters.operation} · {feature.parameters.extent}"])
                    key = ('extrude', feature.id)
                elif feature.type == 'boolean':
                    item = QTreeWidgetItem(history, [f"Combine · {feature.parameters.operation}"])
                    key = ('boolean', feature.id)
                elif feature.type == 'fillet':
                    item = QTreeWidgetItem(history, [f'Fillet · R{feature.parameters.radius:g} mm'])
                    key = ('fillet', feature.id)
                elif feature.type == 'chamfer':
                    number = len([k for k in self.browser_items if k[0] == 'chamfer']) + 1
                    item = QTreeWidgetItem(history, [f'Chamfer {number} · {feature.parameters.distance:g} mm'])
                    key = ('chamfer', feature.id)
                elif feature.type in (*HOUSING_TYPES, 'transform', 'extrude_part'):
                    item = QTreeWidgetItem(history, [feature.type.replace('_', ' ').title()])
                    key = (feature.type, feature.id)
                else:
                    number = len([k for k in self.browser_items if k[0] == 'sketch']) + 1
                    item = QTreeWidgetItem(self.browser, [f"Sketch {number} · {self.sketch_plane_label(feature)}"])
                    key = ('sketch', feature.id)
                    item.setText(1, '●' if feature.sketch_visible else '○')
                    item.setToolTip(1, 'Click to hide sketch' if feature.sketch_visible else 'Click to show sketch; editing temporarily reveals it')
                    for i, entity in enumerate(feature.parameters.entities, 1):
                        kind = type(entity).__name__
                        label = f'Construction {kind.lower()}' if getattr(entity, 'construction', False) else kind
                        child = QTreeWidgetItem(item, [f'{label} {i}'])
                        child_key = ('entity', feature.id, entity.id)
                        child.setData(0, Qt.UserRole, child_key)
                        self.browser_items[child_key] = child
                    item.setExpanded(feature.id == self.viewport.sketch.active_id)
                if feature.type in SOLID_TYPES:
                    item.setText(0,item.text(0)+(' · current body' if feature.id in self.document.active_body_ids else ' · historical'))
                state = 'valid' if status.valid else 'blocked' if status.blocked_by else 'unresolved'
                if not status.valid:
                    item.setText(0, item.text(0) + ' · ' + state.upper())
                tooltip = 'Valid · ' + feature.id if status.valid else state.title() + ' · ' + (status.error or 'No diagnostic available')
                if status.blocked_by:
                    parent = self.document.feature(status.blocked_by)
                    position = next(i for i, f in enumerate(self.document.features, 1) if f.id == parent.id)
                    tooltip = f'Blocked by #{position} · {parent.type.title()} ({parent.id})\n' + tooltip
                item.setToolTip(0, tooltip)
                item.setIcon(0, feature_icon(feature, state, getattr(self, 'palette_controller', None)))
                if feature.id == earliest and state == 'unresolved':
                    font = item.font(0)
                    font.setBold(True)
                    item.setFont(0, font)
                item.setData(0, Qt.UserRole, key)
                self.browser_items[key] = item
            body.setExpanded(True)
            history.setExpanded(True)
            for key, item in self.browser_items.items():
                if key in expanded:
                    item.setExpanded(expanded[key])
            for i in range(self.browser.topLevelItemCount()):
                item = self.browser.topLevelItem(i)
                if item.text(0) in roots:
                    item.setExpanded(roots[item.text(0)])
            if self.browser_key not in self.browser_items:
                legacy = next((('box',f.id) for f in self.document.features if f.type == 'box' and getattr(f,'body_name',None) is None),None)
                self.browser_key = legacy or next((k for k in self.browser_items if k[0] == 'body'),None)
            self.browser.setCurrentItem(self.browser_items.get(self.browser_key))

    def go_to_first_failure(self):
        identifier = first_failure(self.document)
        if identifier is None:
            return
        feature = self.document.feature(identifier)
        key = (feature.type, identifier)
        item = self.browser_items[key]
        self.browser.setCurrentItem(item)
        if self.browser_key != key:  # An invalid pending edit may refuse selection.
            return
        item = self.browser_items[key]  # Committing pending edits may rebuild the tree.
        ancestor = item.parent()
        while ancestor:
            ancestor.setExpanded(True)
            ancestor = ancestor.parent()
        self.browser.scrollToItem(item)
        self.property_tabs.setCurrentWidget(self.history_inspector)
        self.property_tabs.parentWidget().show()
        self.property_tabs.parentWidget().raise_()
        self.update_history_inspector()
        self.history_inspector.setFocus()

    def browser_selection(self, item, previous):
        key = item.data(0, Qt.UserRole) if item else None
        key = tuple(key) if key else None
        if key == self.browser_key:
            return
        if key and key[0] in (*SOLID_TYPES,'body','plane','offset_plane'):
            self.viewport.clear_selection(render=False)
        if self.has_pending_edits() and not self.apply_dimensions():
            with QSignalBlocker(self.browser):
                self.browser.setCurrentItem(self.browser_items.get(self.browser_key))
            return
        self.browser_key = key
        self.construction_planes.install(self.construction_planes.prepare(self.document, key))
        with QSignalBlocker(self.browser):
            self.browser.setCurrentItem(self.browser_items.get(key), 0, QItemSelectionModel.NoUpdate)
        self.entity_context = (key[1], key[2]) if key and key[0] == 'entity' else None
        if key and key[0] in ('extrude', 'chamfer', 'fillet'):
            self.entity_context = (key[0], key[1])
        self.viewport.sketch.select_entity(self.entity_context[1] if self.entity_context and self.entity_context[0] not in ('extrude', 'chamfer', 'fillet') else None)
        self.show_properties()
        self.highlight_bodies(self.selected_body_ids())
        if self.profile_action.isChecked() and not self.viewport.sketch.active_id:
            self.profile_mode_changed(True)
        self.update_actions()

    def sketch_plane_label(self, feature):
        ref = feature.parameters.attachment
        if feature.parameters.plane_id:
            return self.body_label(feature.parameters.plane_id)
        if not ref:
            return feature.parameters.plane
        parent = self.document.feature(ref.parent_id)
        label = 'Box' if parent.type == 'box' else 'Combine' if parent.type == 'boolean' else self.body_label(parent.id) if parent.type in ('chamfer','fillet',*HOUSING_TYPES,'transform','extrude_part') else 'Extrusion ' + str(
            [f.id for f in self.document.features if f.type == 'extrude'].index(parent.id)+1)
        face = {'start': 'Start Face', 'end': 'End Face', 'side': 'Side Face', 'evaluated': 'Evaluated Planar Face'}.get(ref.face, ref.face)
        return f'{label} / {face}' + (f' / {ref.boundary_id} / {ref.segment}' if ref.face == 'side' else '')

    def face_context_menu(self, hit, position):
        if self.viewport.sketch.active_id:
            return
        self.viewport.select_face(hit[0], hit[1])
        menu = QMenu(self)
        menu.addAction('Choose overlapping face…',lambda:self.choose_face_candidates(position))
        if len(self.selected_body_ids()) >= 2:
            menu.addAction(self.combine_action)
        try:
            reference = self.document.face_reference(hit[0], point=hit[1])
            menu.addAction(self.new_sketch_action)
            menu.addAction(self.offset_plane_action)
        except ValueError as error:
            if menu.isEmpty():
                self.statusBar().showMessage(str(error),5000)
                return
        perimeter = menu.addMenu('Select Face Perimeter')
        for label, scope in [('Entire perimeter', 'all'), ('Exterior boundary only', 'outer'),
                             ('Interior boundaries only', 'inner')]:
            perimeter.addAction(label, lambda checked=False, value=scope: self.select_face_perimeter(hit[0], value))
        menu.addAction('Select All Eligible Body Edges', lambda: self.select_face_perimeter(hit[0], 'body'))
        menu.popup(position)
        self._context_menu = menu

    def choose_face_candidates(self, position):
        self.clear_operation_preview()
        if self.operation_panel.active:
            self.operation_panel.cancel()
        from hero_cad.ui.face_candidates import open_face_candidates
        return open_face_candidates(self,position)

    def create_face_sketch(self, reference):
        if self.has_pending_edits() and not self.apply_dimensions():
            return
        try:
            identifier = self.edit_document(lambda d: d.add_face_sketch(reference))
        except ValueError as error:
            self.statusBar().showMessage(str(error), 5000)
            return
        self.browser_key, self.entity_context = ('sketch', identifier), None
        self.refresh()
        self.viewport.sketch.enter(identifier, context='create_sketch')
        self.update_actions()
        self.update_status()

    def create_offset_plane(self, *, reference=None):
        if self.viewport.sketch.active_id:
            return
        if reference is None:
            face, _ = self.selected_face_reference()
            reference = face or self.selected_browser_plane()
        if reference is None or (self.has_pending_edits() and not self.apply_dimensions()):
            return
        offset = request_offset(self, reference, 0.)
        if offset is None:
            return
        try:
            identifier = self.edit_document(lambda d: d.add_offset_plane(reference, offset))
        except ValueError as error:
            QMessageBox.warning(self, 'Cannot create offset plane', str(error))
            return
        self.browser_key, self.entity_context = ('offset_plane', identifier), None
        self.refresh(fit=True)

    def edit_offset_plane(self):
        key = self.browser_key
        if not key or key[0] != 'offset_plane' or self.viewport.sketch.active_id:
            return
        feature = self.document.feature(key[1])
        status = self.document.statuses[feature.id]
        if not status.valid:
            self.statusBar().showMessage(status.error, 5000)
            return
        p = feature.parameters
        offset = request_offset(self, p.reference, p.offset, editing=feature)
        if offset is None or offset == p.offset:
            return
        try:
            self.edit_document(lambda d: d.replace_feature(replace(feature, parameters=replace(p, offset=offset))))
        except ValueError as error:
            QMessageBox.warning(self, 'Cannot edit offset plane', str(error))
            return
        self.refresh(fit=True)

    def create_sketch(self):
        if not self.viewport.sketch.active_id:
            reference, _ = self.selected_face_reference()
            if reference:
                self.create_face_sketch(reference)
                return
        plane = self.selected_browser_plane()
        if not plane or self.viewport.sketch.active_id:
            return
        if self.has_pending_edits() and not self.apply_dimensions():
            return
        try:
            identifier = self.edit_document(lambda d: d.add_sketch(plane[6:]) if plane.startswith('plane:')
                                            else d.add_plane_sketch(plane))
        except Exception as error:
            QMessageBox.warning(self, "Cannot create sketch", str(error))
            return
        self.browser_key = ('sketch', identifier)
        self.refresh()
        self.viewport.sketch.enter(identifier, context='create_sketch')
        self.update_actions()
        self.update_status()

    def edit_sketch(self):
        key = self.browser_key
        if key and key[0] in ('extrude', 'revolve', 'split'):
            key = ('sketch', self.document.feature(key[1]).parameters.sketch_id)
        if not key or key[0] not in ('sketch', 'entity') or self.viewport.sketch.active_id:
            return
        if self.has_pending_edits() and not self.apply_dimensions():
            return
        if not self.document.statuses[key[1]].valid:
            self.statusBar().showMessage(self.document.statuses[key[1]].error, 5000)
            return
        self.viewport.sketch.enter(key[1])
        self.update_actions()
        self.update_status()

    def finish_sketch(self):
        self.clear_operation_preview()
        if self.has_pending_edits() and not self.apply_dimensions():
            return
        self.viewport.sketch.finish()
        self.update_actions()
        self.update_status()

    def sync_tool(self, name):
        if name != 'select' and hasattr(self, 'profile_action'):
            self.profile_action.setChecked(False)
        with QSignalBlocker(self.tool_choice):
            self.tool_choice.setCurrentText(TOOL_LABELS.get(name,name.title()))
        self.update_actions()

    def set_construction_mode(self, enabled):
        sketch = self.viewport.sketch
        sketch.construction_mode = bool(sketch.active_id and enabled)
        self.viewport.GetRenderWindow().Render()

    def selected_construction_curves(self):
        sketch = self.viewport.sketch
        if not sketch.feature:
            return set()
        return {e.id for e in sketch.feature.parameters.entities
                if isinstance(e, (Line, Circle, Arc, Rectangle, Slot)) and e.id in sketch.entity_ids}

    def construction_key(self):
        sketch = self.viewport.sketch
        if sketch.controller.name == 'select' and self.selected_construction_curves():
            self.convert_construction()
        elif sketch.active_id:
            self.construction_action.toggle()

    def convert_construction(self):
        identifiers = self.selected_construction_curves()
        if not identifiers or (self.has_pending_edits() and not self.apply_dimensions()):
            return
        try:
            self.edit_document(lambda d: d.toggle_construction(self.viewport.sketch.active_id, identifiers),
                               reuse_unchanged_solids=True)
        except ValueError as error:
            self.statusBar().showMessage(str(error), 5000)
            return
        self.refresh(reuse_unchanged_solids=True)

    def entity_created(self, entity):
        identifier = self.viewport.sketch.active_id
        if not identifier:
            return
        if self.has_pending_edits() and not self.apply_dimensions():
            return
        if self.viewport.sketch.construction_mode and isinstance(entity, (Line, Circle, Arc, Rectangle, Slot)):
            entity = replace(entity, construction=True)
        try:
            self.edit_document(lambda d: d.add_entity(identifier, entity), reuse_unchanged_solids=True)
        except Exception as error:
            # Construction failures are inline feedback, never placement dialogs.
            self.statusBar().showMessage(str(error))
            return
        self.entity_context = (identifier, entity.id)
        self.browser_key = ('entity', identifier, entity.id)
        self.refresh(reuse_unchanged_solids=True)

    def entity_picked(self, identifier):
        if identifier is None:
            if self.has_pending_edits() and not self.apply_dimensions():
                return
            self.entity_context = None
            active = self.viewport.sketch.active_id
            self.browser_key = ('sketch', active) if active else next((k for k in self.browser_items if k[0] == 'box'), None)
            with QSignalBlocker(self.browser):
                self.browser.setCurrentItem(self.browser_items.get(self.browser_key))
            self.viewport.sketch.select_entity(None)
            self.show_properties()
            self.update_actions()
            return
        sketch_id, entity_id = identifier if isinstance(identifier, tuple) else (self.viewport.sketch.active_id, identifier)
        key = ('entity', sketch_id, entity_id)
        if key in self.browser_items:
            selected = set(self.viewport.sketch.entity_ids)
            self.browser.setCurrentItem(self.browser_items[key])
            with QSignalBlocker(self.browser):
                for k, item in self.browser_items.items():
                    item.setSelected(k[0] == 'entity' and k[2] in selected)
            self.viewport.sketch.entity_ids = selected
            self.viewport.sketch.prepare_display()

    def browser_multi_selection(self):
        self.update_actions()
        self.highlight_bodies(self.selected_body_ids())
        ids = {tuple(i.data(0, Qt.UserRole))[2] for i in self.browser.selectedItems()
               if i.data(0, Qt.UserRole) and i.data(0, Qt.UserRole)[0] == 'entity'}
        self.viewport.sketch.entity_ids = ids
        self.viewport.sketch.prepare_display()
        self.viewport.GetRenderWindow().Render()

    def body_item_clicked(self, item, column):
        key = item.data(0,Qt.UserRole) if item is not None else None
        if column == 0 and key and key[0] in (*SOLID_TYPES,'body'):
            # Clicking an already-current row does not emit currentItemChanged.
            # The explicit browser choice must still override a stale face pick.
            self.viewport.clear_selection(render=False)
            self.highlight_bodies(self.selected_body_ids())
            self.update_actions()

    def selected_keys(self):
        return {tuple(i.data(0, Qt.UserRole)) for i in self.browser.selectedItems() if i.data(0, Qt.UserRole)}

    def delete_selected(self):
        # Text fields own Delete/Backspace while editing; never delete geometry there.
        from PySide6.QtWidgets import QApplication, QAbstractSpinBox
        focus = QApplication.focusWidget()
        if isinstance(focus, (QLineEdit, QAbstractSpinBox)):
            return
        keys = self.selected_keys()
        if not keys:
            return
        keys = {(self.document.feature(k[1]).type,k[1]) if k[0] == 'body' else k for k in keys}
        feature_types = (*SOLID_TYPES, 'sketch', 'offset_plane')
        if any(k[0] not in ('entity', *feature_types) for k in keys):
            self.statusBar().showMessage('Select sketch entities or unreferenced model features to delete', 4000)
            return
        try:
            self.edit_document(lambda d: d.delete(features=[k[1] for k in keys if k[0] in feature_types],
                                                 entities=[k[1:] for k in keys if k[0] == 'entity']))
        except Exception as error:
            self.statusBar().showMessage(str(error), 5000)
            return
        self.entity_context = None
        self.browser_key = ('sketch', self.viewport.sketch.active_id) if self.viewport.sketch.active_id else None
        self.viewport.sketch.select_entity(None)
        self.refresh()

    def context_menu(self, key):
        """Only implemented actions are exposed; future actions can append here."""
        menu = QMenu(self)
        if self.selected_body_ids() and hasattr(self,'rename_body_action'):
            menu.addAction(self.rename_body_action)
            menu.addAction(self.body_visibility_action)
            menu.addAction(self.isolate_bodies_action)
            menu.addAction(self.restore_bodies_action)
            menu.addSeparator()
        if key and key[0] == 'body':
            feature = self.document.feature(key[1])
            menu.addAction('Edit Parameters' if feature.type == 'box' else 'Edit Operation…',
                           lambda: self.edit_body_parameters(feature.id))
            menu.addAction(self.move_body_action)
            menu.addAction('Delete Body',self.delete_selected)
        elif key and key[0] == 'box':
            menu.addAction('Delete Body',self.delete_selected)
        if len(self.selected_body_ids()) >= 2:
            menu.addAction(self.combine_action)
        if key and key[0] in ('plane', 'offset_plane'):
            menu.addAction(self.new_sketch_action)
            menu.addAction(self.offset_plane_action)
        if key and key[0] == 'offset_plane':
            if not self.viewport.sketch.active_id:
                menu.addAction('Edit Offset…', self.edit_offset_plane)
            menu.addAction('Delete', self.delete_selected)
        if key and key[0] == 'entity' and self.selected_construction_curves():
            menu.addAction('Toggle Construction', self.convert_construction)
        if key and key[0] in ('extrude','extrude_part','transform','boolean','chamfer','fillet',*HOUSING_TYPES):
            menu.addAction('Edit Operation…',self.edit_operation)
        if key and key[0] in ('extrude_part','transform','boolean','chamfer','fillet',*HOUSING_TYPES):
            menu.addAction('Delete',self.delete_selected)
        if key and key[0] in ('entity', 'box', 'extrude', 'chamfer', 'fillet'):
            menu.addAction('Edit Parameters', self.focus_parameters)
        if key and key[0] in ('entity', 'sketch', 'extrude'):
            menu.addAction(self.edit_sketch_action)
            menu.addAction('Delete', self.delete_selected)
        return menu

    def profile_context_menu(self, position):
        menu = QMenu(self)
        menu.addAction(self.extrude_action)
        menu.popup(position)
        self._context_menu = menu

    def current_visible_body_ids(self, *, document=None, checked=None):
        from hero_cad.ui.body_management import visible_ids
        return visible_ids(self,document,checked)

    def clear_operation_preview(self, *, exclude=None):
        """End disposable feedback before changing its document or tools."""
        clipboard = getattr(self, 'sketch_clipboard', None)
        if clipboard is not None and clipboard is not exclude and not getattr(clipboard, '_applying', False):
            clipboard.cancel()
        panel = getattr(self, 'operation_panel', None)
        if (panel is not None and panel is not exclude and panel.active
                and not getattr(panel, '_applying', False)):
            panel.cancel()
        move = getattr(self, 'body_transform_dialog', None)
        if move is not None and move is not exclude and not getattr(move, '_applying', False):
            from shiboken6 import isValid
            if isValid(move):
                move.reject()
        dialog = getattr(self, 'housing_dialog', None)
        if dialog is not None and dialog is not exclude and not getattr(dialog, '_applying', False):
            from shiboken6 import isValid
            if isValid(dialog) and dialog.isVisible():
                dialog.reject()
        preview = getattr(self, 'temporary_preview', None)
        if preview is None:
            return
        if (dialog is not None and getattr(dialog, 'live_preview', None) is preview
                and getattr(dialog, '_applying', False)):
            return
        preview.cancel(render=False)

    def highlight_bodies(self, identifiers):
        self.body_highlight.show(identifiers)

    def clear_body_highlight(self, *, render=True):
        self.body_highlight.clear(render=render)

    def rename_body(self, name=None):
        from hero_cad.ui.body_management import rename
        return rename(self,name)

    def set_body_visibility(self, identifiers, visible):
        from hero_cad.ui.body_management import set_visibility
        return set_visibility(self,identifiers,visible)

    def isolate_selected_bodies(self):
        from hero_cad.ui.body_management import isolate
        return isolate(self)

    def restore_body_visibility(self):
        from hero_cad.ui.body_management import restore
        return restore(self)

    def edit_body_parameters(self, identifier):
        feature = self.document.feature(identifier)
        if feature.type == 'box':
            self.browser.setCurrentItem(self.browser_items[('box',identifier)])
            self.focus_parameters()
        else:
            self.edit_operation()

    def body_label(self, identifier):
        feature = self.document.feature(identifier)
        if feature.type in SOLID_TYPES:
            return self.document.body_name(identifier)
        number = [f.id for f in self.document.features if f.type == feature.type].index(identifier)+1
        label = 'Plane' if feature.type == 'offset_plane' else feature.type.replace('_', ' ').title()
        return f'{label} {number} · {identifier[:8]}'

    def selected_body_ids(self, *, unambiguous=False):
        result = {k[1] for k in self.selected_keys() if k[0] in (*SOLID_TYPES,'body') and k[1] in self.document.active_body_ids}
        if self.viewport.selections:
            result = set()
            from OCP.TopAbs import TopAbs_FACE, TopAbs_EDGE
            from hero_cad.ui.display_geometry import subshapes
            for selection in self.viewport.selections:
                kind = TopAbs_FACE if selection.kind == 'face' else TopAbs_EDGE
                owners = {
                    identifier for identifier in self.document.active_body_ids
                    if any(subshape.IsSame(selection.shape)
                           for subshape in subshapes(self.document.solid_shapes[identifier], kind))
                }
                if unambiguous and len(owners) != 1:
                    return ()
                result.update(owners)
        return tuple(f.id for f in self.document.features if f.id in result)

    def combine_selected(self):
        ids = self.selected_body_ids()
        if len(ids) < 2:
            return
        if self.has_pending_edits() and not self.apply_dimensions():
            return
        self.operation_panel.open(bodies=ids)

    def edit_operation(self):
        key = self.browser_key
        if key and key[0] == 'body':
            key = (self.document.feature(key[1]).type,key[1])
        if not key or key[0] not in ('extrude','extrude_part','transform','boolean','chamfer','fillet',*HOUSING_TYPES):
            return
        if self.has_pending_edits() and not self.apply_dimensions():
            return
        feature = self.document.feature(key[1])
        if feature.type == 'extrude_part':
            feature = self.document.feature(feature.parameters.extrude_id)
        if feature.type == 'transform':
            from hero_cad.ui.body_transform import move
            return move(self, feature=feature)
        p = feature.parameters
        if feature.type in HOUSING_TYPES:
            from hero_cad.ui import mobile_housing
            if feature.type == 'split_part':
                feature = self.document.feature(p.split_id)
            return mobile_housing.open_form(self, getattr(mobile_housing, feature.type), feature)
        if feature.type in ('chamfer', 'fillet'):
            self.operation_panel.open_chamfer(p, feature=feature)
            return
        self.operation_panel.open(feature=feature,
                                  source=(p.sketch_id,p.outer_id,p.hole_ids) if feature.type == 'extrude' else None,
                                  bodies=(p.target_id,*p.tool_ids) if feature.type == 'boolean' else ())

    def selected_chamfer_edge(self):
        selections = self.viewport.selections
        if not selections or any(item.kind != 'edge' for item in selections):
            return None, 'Select one or more straight, circular or arc edges on one current solid body.'
        try:
            return self.document.edge_references(item.shape for item in selections), ''
        except ValueError as error:
            return None, str(error)

    def select_tangent_chain(self):
        if self.viewport.sketch.active_id or len(self.viewport.selections) != 1:
            return
        selected = self.viewport.selection
        if selected is None or selected.kind != 'edge':
            return
        try:
            edges = self.document.tangent_edges(selected.shape)
            self.viewport.select_edges(edges)
        except ValueError as error:
            self.statusBar().showMessage(str(error),8000)
            return
        self.statusBar().showMessage(f'Selected tangent chain: {len(edges)} edge(s). Review or Shift-click to adjust before Chamfer.',8000)

    def edge_context_menu(self, hit, position):
        if self.viewport.sketch.active_id:
            return
        if not any(item.kind == 'edge' and item.index == hit.index for item in self.viewport.selections):
            self.viewport.selections = [hit]
            self.viewport.show_selection()
        menu = QMenu(self)
        menu.addAction(self.tangent_chain_action)
        menu.addAction(self.connected_chain_action)
        menu.addAction(self.fillet_action)
        menu.addAction(self.chamfer_action)
        menu.popup(position)
        self._context_menu = menu

    def select_face_perimeter(self, face, scope='all'):
        from hero_cad.chamfers import face_perimeter
        doc = self.document
        owners = [i for i in doc.active_body_ids
                  if any(face.IsSame(f) for f, _ in doc.face_lineages[i])]
        try:
            if len(owners) != 1:
                raise ValueError('Select a face belonging to one current body.')
            target = owners[0]
            if scope == 'body':
                from OCP.TopAbs import TopAbs_EDGE
                from hero_cad.chamfers import edge_reference
                from hero_cad.face_history import subshapes
                edges = []
                for edge in subshapes(doc.solid_shapes[target], TopAbs_EDGE):
                    try:
                        edge_reference(edge, doc.face_lineages[target])
                    except ValueError:
                        continue
                    edges.append(edge)
            else:
                edges = face_perimeter(face, doc.face_lineages[target], scope)
            if not edges:
                raise ValueError('This boundary contains no eligible edges.')
            doc.edge_references(edges)
            if self.viewport.selection_mode in ('face', 'profile'):
                self.selection_choice.setCurrentIndex(self.selection_choice.findData('edge'))
            self.viewport.select_edges(edges)
            self.statusBar().showMessage(f'{len(edges)} boundary edges selected. Shift-click to adjust.', 8000)
        except ValueError as error:
            self.statusBar().showMessage(str(error), 8000)

    def select_connected_chain(self):
        from hero_cad.chamfers import connected_candidates, edge_description
        from PySide6.QtGui import QCursor
        selected, reason = self.selected_chamfer_edge()
        if selected is None:
            self.statusBar().showMessage(reason, 5000)
            return
        target, _ = selected
        edges = [item.shape for item in self.viewport.selections]
        doc = self.document
        candidates = connected_candidates(edges, doc.solid_shapes[target], doc.face_lineages[target])
        if not candidates:
            self.statusBar().showMessage('No adjacent eligible edges remain.', 5000)
            return
        menu = QMenu('Add a connected edge', self)
        for edge in candidates:
            _, ref = doc.edge_reference(edge)
            action = menu.addAction(edge_description(ref))
            action.hovered.connect(lambda e=edge: self.viewport.select_edges((*edges, e)))
            action.triggered.connect(lambda checked=False, e=edge: self.viewport.select_edges((*edges, e)))
        menu.aboutToHide.connect(lambda: self.viewport.select_edges(edges))
        self._context_menu = menu
        menu.popup(QCursor.pos())

    def chamfer_selected(self):
        self.treat_selected_edges(fillet=False)

    def treat_selected_edges(self, *, fillet):
        if self.viewport.sketch.active_id:
            return
        if self.has_pending_edits() and not self.apply_dimensions():
            return
        selected, reason = self.selected_chamfer_edge()
        if selected is None:
            self.statusBar().showMessage(reason, 5000)
            return
        target, edge = selected
        parameters = FilletParameters(target, edge) if fillet else ChamferParameters(target, edge)
        self.operation_panel.open_chamfer(parameters)

    def extrude_selected(self):
        selected = self.viewport.profiles.selection
        if not selected:
            return
        if self.has_pending_edits() and not self.apply_dimensions():
            return
        sketch_id,region = selected
        profiles = tuple(r.reference for _, r in self.viewport.profiles.selections)
        self.operation_panel.open(source=(sketch_id,region.outer_id,region.hole_ids), quick=True, profiles=profiles)

    def focus_parameters(self):
        self.property_tabs.setCurrentIndex(0)
        self.show_properties()
        fields = self.entity_fields if self.entity_context else self.fields
        if fields:
            next(iter(fields.values())).setFocus()

    def browser_context_menu(self, position):
        item = self.browser.itemAt(position)
        if not item:
            return
        key = item.data(0, Qt.UserRole)
        key = tuple(key) if key else None
        if not key or not self.select_for_context(key):
            return
        menu = self.context_menu(key)
        if not menu.isEmpty():
            menu.popup(self.browser.viewport().mapToGlobal(position))
            self._context_menu = menu

    def viewport_context_menu(self, hit, position):
        if hit is None:
            return
        key = ('entity', *hit)
        if not self.select_for_context(key):
            return
        menu = self.context_menu(key)
        if not self.viewport.sketch.active_id:
            # A finished curve on the face must not hide New Sketch. Keep its
            # existing edit/delete actions and also offer the solid beneath it.
            point = self.viewport.mapFromGlobal(position)
            width, height = self.viewport.GetRenderWindow().GetSize()
            face = self.viewport.face_pick_at(point.x()*width/max(self.viewport.width(), 1),
                                              height-1-point.y()*height/max(self.viewport.height(), 1))
            if face:
                try:
                    reference = self.document.face_reference(face[0], point=face[1])
                except ValueError:
                    pass
                else:
                    menu.addAction('New Sketch', lambda: self.create_face_sketch(reference))
                    menu.addAction('Create Offset Plane', lambda: self.create_offset_plane(reference=reference))
        menu.popup(position)
        self._context_menu = menu

    def select_for_context(self, key):
        if key not in self.browser_items:
            return False
        selected = self.selected_keys()
        keep = selected if key in selected else {key}
        self.browser.setCurrentItem(self.browser_items[key], 0, QItemSelectionModel.NoUpdate)
        if self.browser_key != key:  # Pending invalid edits rejected the selection change.
            return False
        # Applying pending parameters may have rebuilt the tree. Use fresh items.
        with QSignalBlocker(self.browser):
            for item_key, item in self.browser_items.items():
                item.setSelected(item_key in keep)
        self.browser_multi_selection()
        return True

    def update_status(self):
        if self.viewport.sketch.active_id:
            self.statusBar().showMessage(self.viewport.sketch.controller.hint + ' | ' + self.viewport.sketch.precision_hint
                                        + " | Middle / Shift-right: Pan | Wheel: Zoom")
            return
        selected = self.viewport.selection
        unresolved = sum(not s.valid for s in self.document.statuses.values())
        selection_text = (f"Selected {selected.kind} {selected.index + 1} ({len(self.viewport.selections)} total)  |  "
                          if selected is not None else "")
        self.statusBar().showMessage(
            f"{str(unresolved) + ' unresolved feature(s) · ' if unresolved else ''}{selection_text}{self.volume_label}: {self.visible_volume:.3f} mm³  |  "
            "Left drag: orbit · middle/Shift-right drag: pan · Shift-right double-click: face normal · wheel: zoom · F: fit"
        )

    def closeEvent(self, event):
        if not self.confirm_replace():
            event.ignore()
            return
        self.tool_island.save_layout()
        self.clear_operation_preview()
        self.clear_body_highlight(render=False)
        menu = getattr(self, 'face_candidate_menu', None)
        if menu is not None:
            from shiboken6 import isValid
            if isValid(menu):
                menu.close()
        self.viewport.Finalize()
        super().closeEvent(event)

