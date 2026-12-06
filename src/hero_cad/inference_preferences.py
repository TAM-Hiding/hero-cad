"""Session/application inference preferences; never document constraints."""
from math import isfinite

PREFIX = 'inference/v1/'
OPTIONS = {
    'enabled': ('Angle Snap', True, bool, (), 0, 0),
    'tolerance_degrees': ('Angular acquisition tolerance (degrees)', 5., float, (), 1., 15.),
    'pixel_tolerance': ('Angular acquisition distance (px)', 8., float, (), 2., 24.),
    'common_angles': ('Also acquire 45-degree directions', False, bool, (), 0, 0),
    'guides': ('Show temporary alignment guides', True, bool, (), 0, 0),
    'free_modifier': ('Hold to release angular inference', 'Alt', str, ('Alt', 'Control'), 0, 0),
    'lock_modifier': ('Hold to lock the acquired direction', 'Shift', str, ('Shift', 'Control'), 0, 0),
}
DEFAULTS = {name: row[1] for name, row in OPTIONS.items()}


def validated_options(values):
    if not isinstance(values, dict) or not set(values).issubset(OPTIONS):
        raise ValueError('Unknown angular inference settings')
    for name, value in values.items():
        _, _, kind, choices, minimum, maximum = OPTIONS[name]
        try:
            valid = (type(value) is bool if kind is bool else
                     type(value) is str and value in choices if kind is str else
                     type(value) in (int, float) and isfinite(value) and minimum <= value <= maximum)
        except (ValueError, OverflowError):
            valid = False
        if not valid:
            raise ValueError('Invalid angular inference setting: '+name)
    return dict(values)
