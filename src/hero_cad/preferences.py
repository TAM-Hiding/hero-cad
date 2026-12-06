"""Small typed catalogue over the application's existing QSettings keys."""
from dataclasses import dataclass
from math import isfinite
from PySide6.QtCore import QObject, Signal
from hero_cad.palette import COLORS, PREFIX, ENABLED, CONTRAST, hex_color
from hero_cad.snap_appearance import OPTIONS, PREFIX as SNAP_PREFIX
from hero_cad.inference_preferences import OPTIONS as INFERENCE_OPTIONS, PREFIX as INFERENCE_PREFIX
from hero_cad.presentation_options import OPTIONS as PRESENTATION_OPTIONS, PREFIX as PRESENTATION_PREFIX, shortcut


@dataclass(frozen=True)
class Preference:
    category: str
    label: str
    default: object
    kind: type
    choices: tuple = ()
    minimum: float = 0
    maximum: float = 100
    exposed: bool = True
    color: bool = False
    validator: object = None

    def validated(self, value, *, stored=False):
        if self.validator is not None:
            return self.validator(value)
        if value is None and self.default is None:
            return None
        if self.kind is bool:
            if type(value) is bool:
                return value
            if stored and isinstance(value, str) and value.lower() in ('true', 'false'):
                return value.lower() == 'true'
        elif self.kind is str:
            if self.color:
                return hex_color(value)
            if isinstance(value, str) and value in self.choices:
                return value
        elif type(value) is not bool:
            try:
                number = float(value) if stored else value
                if type(number) not in (float, int) or not isfinite(number):
                    raise ValueError()
                if self.minimum <= number <= self.maximum and (self.kind is float or int(number) == number):
                    return self.kind(number)
            except (ValueError, TypeError, OverflowError):
                pass
        raise ValueError('Invalid preference value: '+self.label)


CATEGORIES = ('Appearance', 'X-ray Appearance', 'Automatic X-ray Behavior', 'Sketch Visibility',
              'High Visibility Mode', 'Grid & Snapping', 'Viewport', 'Sketching', 'Interface')
PREFERENCES = {
    'viewport/v1/sketch_xray': Preference('Sketch Visibility', 'Show surrounding bodies transparently while sketching', True, bool),
    'viewport/v1/xray_opacity': Preference('X-ray Appearance', 'Body opacity in model X-ray (%)', 85, int),
    'viewport/v1/sketch_opacity': Preference('Sketch Visibility', 'Surrounding body opacity while sketching (%)', 35, int),
    'viewport/v1/sketch_face': Preference('Sketch Visibility', 'Show active sketch support face', True, bool),
    'viewport/v1/contrast': Preference('Appearance', 'High-Contrast Geometry', 'Auto', str, ('Off', 'Auto', 'Always')),
    'grid/v1/grid_visible': Preference('Grid & Snapping', 'Show grid', True, bool),
    'grid/v1/color': Preference('Grid & Snapping', 'Grid color', 'Light Grey', str, ('Light Grey', 'White', 'Orange', 'Purple', 'Celadon')),
    'grid/v1/scale_visible': Preference('Grid & Snapping', 'Numeric grid scale labels', False, bool),
    'grid/v1/fade_xray': Preference('Grid & Snapping', 'Fade grid in X-Ray', False, bool),
    'grid/v1/snap_grid': Preference('Grid & Snapping', 'Snap to Grid', True, bool),
    'grid/v1/snap_origin': Preference('Grid & Snapping', 'Origin Snap', True, bool),
    'grid/v1/snap_center': Preference('Grid & Snapping', 'Center Snap', True, bool),
    'grid/v1/automatic': Preference('Grid & Snapping', 'Automatic grid spacing', True, bool),
    'grid/v1/manual_spacing': Preference('Grid & Snapping', 'Manual minor interval (mm)', 1., float, minimum=.000001, maximum=100000),
    'viewport/v1/xray': Preference('X-ray Appearance', 'Ordinary model X-ray preset', 'Off', str, ('Off', 'Celadon', 'Orange')),
    'viewport/v1/edge_tolerance': Preference('Viewport', 'Edge selection hitbox (px)', 10, int, minimum=2, maximum=20),
    'viewport/v1/display_mode': Preference('Viewport', 'Display mode', 'Shaded with CAD Edges', str, ('Shaded with CAD Edges', 'Shaded', 'CAD Wireframe', 'Mesh Debug')),
    'viewport/v1/axes_visible': Preference('Viewport', 'World origin axes', True, bool),
    'viewport/v1/auto_hide_sketches': Preference('Sketching', 'Auto-Hide Consumed Sketches', True, bool),
    'interface/v1/dimension_opacity': Preference('Sketching', 'Dimension popup opacity (%)', 100, int),
    'tool_island/v1/visible': Preference('Interface', 'Show floating tool island', True, bool),
    'tool_island/v1/size': Preference('Interface', 'Tool island size', 'Medium', str, ('Compact', 'Medium', 'Expanded', 'Custom')),
    'tool_island/v1/collapsed': Preference('Interface', 'Collapse tool island', False, bool),
    'tool_island/v1/x': Preference('Interface', 'Island horizontal position', None, int, minimum=-10000000, maximum=10000000, exposed=False),
    'tool_island/v1/y': Preference('Interface', 'Island vertical position', None, int, minimum=-10000000, maximum=10000000, exposed=False),
}

PREFERENCES.update({SNAP_PREFIX+key: Preference('Appearance', label, default, kind, choices,
                                             minimum=minimum, maximum=maximum)
                    for key, (label, default, kind, choices, minimum, maximum) in OPTIONS.items()})
PREFERENCES.update({INFERENCE_PREFIX+key: Preference('Grid & Snapping', label, default, kind, choices,
                                                   minimum=minimum, maximum=maximum)
                    for key, (label, default, kind, choices, minimum, maximum) in INFERENCE_OPTIONS.items()})
PREFERENCES.update({PRESENTATION_PREFIX+key: Preference(category,label,default,kind,choices,
                    minimum=minimum,maximum=maximum,validator=shortcut if key=='high_vis_shortcut' else None)
                    for key,(category,label,default,kind,choices,minimum,maximum) in PRESENTATION_OPTIONS.items()})
PREFERENCES[CONTRAST] = Preference('Experimental Palette', 'Text Contrast', 'Automatic', str, ('Automatic', 'Manual'), exposed=False)
PREFERENCES[ENABLED] = Preference('Experimental Palette', 'Use Custom palette', False, bool, exposed=False)
PREFERENCES.update({PREFIX+key:Preference('Experimental Palette', spec.label, None, str, exposed=False, color=True)
                    for key, spec in COLORS.items()})
for key in ('viewport.body','viewport.faces','viewport.selected_edges','sketch.support','sketch.active',
            'operation.preview','xray.orange','xray.celadon','xray.orange_highlight','xray.celadon_highlight',
            'highvis.active','highvis.plane','highvis.selection','highvis.preview','highvis.snap'):
    category = ('High Visibility Mode' if key.startswith('highvis.') else 'X-ray Appearance' if key.startswith('xray.')
                else 'Sketch Visibility' if key.startswith('sketch.') else 'Appearance')
    PREFERENCES[PREFIX+key] = Preference(category,
                                        COLORS[key].label,None,str,exposed=True,color=True)


class Preferences(QObject):
    changed = Signal(str, object)
    batch_changed = Signal(tuple)

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.values = {}
        for key, spec in PREFERENCES.items():
            try:
                default = spec.default
                if (key == PRESENTATION_PREFIX+'high_vis_body_brightness' and not settings.contains(key)
                        and settings.contains(PRESENTATION_PREFIX+'high_vis_inactive_brightness')):
                    old_key = PRESENTATION_PREFIX+'high_vis_inactive_brightness'
                    default = PREFERENCES[old_key].validated(settings.value(old_key), stored=True)
                self.values[key] = spec.validated(settings.value(key, default), stored=True)
            except ValueError:
                self.values[key] = spec.default

    def get(self, key):
        return self.values[key]

    def set(self, key, value):
        self.set_many({key:value})

    def set_many(self, values):
        validated = {key:PREFERENCES[key].validated(value) for key, value in values.items()}
        changed = {key:value for key, value in validated.items() if self.values[key] != value}
        if not changed:
            return
        self.values.update(changed)
        for key, value in changed.items():
            if value is None:
                self.settings.remove(key)
            else:
                self.settings.setValue(key, value)
        self.settings.sync()
        for key, value in changed.items():
            self.changed.emit(key, value)
        self.batch_changed.emit(tuple(changed))

    def restore_category(self, category):
        if category not in CATEGORIES:
            raise ValueError('Unknown preference category')
        for key, spec in PREFERENCES.items():
            if spec.category == category:
                self.set(key, spec.default)
