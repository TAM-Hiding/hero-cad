"""Validated, appearance-only settings portable with a palette snapshot."""
from math import isfinite

PREFIX = 'presentation/v1/'
CONTEXTS = {
    'model': 'Ordinary modeling',
    'create_sketch': 'Creating a sketch',
    'edit_sketch': 'Editing a sketch',
    'face_selection': 'Overlapping face selection',
    'preview': 'Operation preview',
    'isolation': 'Body isolation',
}
XRAY_POLICIES = ('Inherit', 'Off', 'Celadon', 'Orange')
# Category, label, default, type, choices, minimum, maximum.
OPTIONS = {
    'highlight_intensity': ('Appearance', 'Highlight intensity (%)', 120, int, (), 25, 200),
    'plane_opacity': ('Sketch Visibility', 'Active sketch plane opacity (%)', 30, int, (), 0, 100),
    'active_brightness': ('Sketch Visibility', 'Active sketch geometry brightness (%)', 100, int, (), 25, 200),
    'inactive_brightness': ('Sketch Visibility', 'Surrounding geometry brightness (%)', 100, int, (), 10, 150),
    'preview_opacity': ('Appearance', 'Operation preview opacity (%)', 65, int, (), 5, 100),
    'isolation_contrast': ('Appearance', 'Isolated body emphasis (%)', 110, int, (), 100, 180),
    'high_vis_shortcut': ('High Visibility Mode', 'High Vis keyboard shortcut', 'Ctrl+Shift+H', str, (), 0, 0),
    'high_vis_line_weight': ('High Visibility Mode', 'Active sketch line weight (px)', 2.5, float, (), 1, 6),
    'high_vis_plane_opacity': ('High Visibility Mode', 'Active sketch plane opacity (%)', 55, int, (), 0, 100),
    'high_vis_body_brightness': ('High Visibility Mode', 'Body brightness during ordinary modeling (%)', 100, int, (), 10, 150),
    'high_vis_inactive_brightness': ('High Visibility Mode', 'Brightness of surrounding bodies while sketching (%)', 85, int, (), 10, 100),
    'high_vis_active_brightness': ('High Visibility Mode', 'Active sketch geometry brightness (%)', 100, int, (), 25, 200),
    'high_vis_grid_contrast': ('High Visibility Mode', 'Grid contrast (%)', 115, int, (), 25, 200),
    'high_vis_selection_intensity': ('High Visibility Mode', 'Selected body, face and edge emphasis (%)', 150, int, (), 100, 250),
    'high_vis_snap_size': ('High Visibility Mode', 'Snap indicator size (px)', 20, int, (), 8, 40),
    'high_vis_snap_weight': ('High Visibility Mode', 'Snap indicator line weight (px)', 2.5, float, (), .5, 4),
    'high_vis_preview_opacity': ('High Visibility Mode', 'Operation preview opacity (%)', 80, int, (), 5, 100),
}
for name,label in CONTEXTS.items():
    OPTIONS['xray_'+name] = ('Automatic X-ray Behavior', label+' preset', 'Inherit', str, XRAY_POLICIES, 0, 0)

# Portable aliases retain the existing QSettings keys and their single controls.
LEGACY_PORTABLE = {
    'general_xray_opacity': ('viewport/v1/xray_opacity', int, (), 0, 100),
    'sketch_xray_opacity': ('viewport/v1/sketch_opacity', int, (), 0, 100),
    'sketch_xray_enabled': ('viewport/v1/sketch_xray', bool, (), 0, 0),
    'sketch_face_enabled': ('viewport/v1/sketch_face', bool, (), 0, 0),
}


def shortcut(value):
    """Single modified shortcut; bare construction keys remain available."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QKeySequence
    if type(value) is not str or len(value)>40:
        raise ValueError('High Vis requires one modified keyboard shortcut')
    if not value:
        return ''
    sequence = QKeySequence.fromString(value, QKeySequence.PortableText)
    allowed = Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier
    if sequence.count()!=1 or not sequence[0].keyboardModifiers() & allowed:
        raise ValueError('Use Ctrl, Alt or Meta with a key; bare sketch keys are reserved')
    if sequence[0].key() in (Qt.Key_unknown,0):
        raise ValueError('Choose a complete keyboard shortcut')
    normalized=sequence.toString(QKeySequence.PortableText)
    if normalized in {'Ctrl+N','Ctrl+O','Ctrl+S','Ctrl+Shift+S','Ctrl+Z','Ctrl+Shift+Z','Ctrl+Y',
                       'Ctrl+C','Ctrl+V','Ctrl+X','Ctrl+A','Ctrl+F','Alt+F4'}:
        raise ValueError('This shortcut is reserved for file, editing or window controls')
    return normalized


def validated_options(values):
    if not isinstance(values,dict) or not set(values).issubset(set(OPTIONS)|set(LEGACY_PORTABLE)):
        raise ValueError('Unknown viewport presentation setting')
    result = {}
    for key,value in values.items():
        if key in LEGACY_PORTABLE:
            _,kind,choices,minimum,maximum=LEGACY_PORTABLE[key]
        else:_,_,_,kind,choices,minimum,maximum = OPTIONS[key]
        if key=='high_vis_shortcut':
            result[key] = shortcut(value)
            continue
        if kind is bool:
            valid=type(value) is bool
        elif kind is str:
            valid = type(value) is str and value in choices
        else:
            valid = (type(value) in (int,float) and isfinite(value) and minimum<=value<=maximum
                     and (kind is float or int(value)==value))
        if not valid:
            raise ValueError('Invalid viewport presentation setting: '+key)
        result[key] = kind(value)
    # Old portable snapshots used one brightness for every High Vis solid.
    # Preserve that explicit appearance when introducing an independent model
    # brightness control. Unspecified settings continue to use fresh defaults.
    if 'high_vis_inactive_brightness' in result and 'high_vis_body_brightness' not in result:
        result['high_vis_body_brightness'] = result['high_vis_inactive_brightness']
    return result
