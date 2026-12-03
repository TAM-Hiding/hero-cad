"""Experimental RGB property catalogue and portable palette JSON, independent of CAD."""
from dataclasses import dataclass
import json
import re
from hero_cad.snap_appearance import validated_options
from hero_cad.presentation_options import validated_options as validated_presentation

PREFIX = 'palette/v1/'
ENABLED = PREFIX+'enabled'
CONTRAST = PREFIX+'text_contrast'


@dataclass(frozen=True)
class Color:
    category: str
    label: str
    default: str | None  # None: use the platform's existing Qt palette.


COLORS = {}
def category(name, rows):
    for key, label, default in rows:
        COLORS[key] = Color(name, label, default)


category('Windows', (
    ('ui.background', 'Main application background', None),
    ('browser.background', 'Model browser background', None),
    ('properties.background', 'Properties background', None),
    ('tools.background', 'HERO Tools background', '#242E34'),
    ('dialogs.background', 'Dialog backgrounds', None),
    ('operation.background', 'Operation / numeric popup surface', '#B87743'),
    ('operation.surround', 'Operation window surround', '#874923'),
    ('operation.text', 'Operation / numeric-popup labels', '#241C16'),
    ('ui.border', 'Panel borders', '#566D72'),
    ('ui.heading', 'Panel / tab headings', None),
    ('ui.text', 'General interface text (non-controls)', None),
    ('ui.secondary', 'Secondary hints / property info', '#BED3D0'),
))
category('Controls', (
    ('controls.normal', 'Normal buttons', None),
    ('controls.active', 'Active buttons', '#865227'),
    ('controls.hover', 'Hovered buttons', '#425960'),
    ('controls.disabled', 'Disabled controls', '#29353C'),
    ('controls.text', 'Button text', None),
    ('controls.active_text', 'Active button text', '#FFE2B4'),
    ('controls.disabled_text', 'Disabled control text', '#7E9094'),
    ('controls.selection', 'Selected browser entries', None),
    ('controls.selection_text', 'Selected browser text', None),
    ('controls.input', 'Input backgrounds', None),
    ('controls.input_text', 'Enabled input text', None),
    ('controls.input_border', 'Input borders', '#53666D'),
    ('controls.focus', 'Keyboard focus ring', '#D9B590'),
))
category('Sketch', (
    ('sketch.normal', 'Normal / reference sketch lines', '#52B8E0'),
    ('sketch.active', 'Active sketch lines', '#66D9F2'),
    ('sketch.selected', 'Selected sketch entities', '#FFA626'),
    ('sketch.profile', 'Selected material profile fill', '#FFA626'),
    ('sketch.preview', 'Construction preview guides', '#A6F2B2'),
    ('sketch.origin', 'Sketch origin marker', '#CCD9E6'),
    ('snap.grid', 'Grid snap marker', '#FFD940'),
    ('snap.origin', 'Origin snap marker', '#FF59E6'),
    ('snap.center', 'Center snap marker', '#59A6FF'),
    ('grid.major', 'Major grid lines', '#B8C2CC'),
    ('grid.minor', 'Minor grid lines', '#777E85'),
    ('grid.labels', 'Grid labels', '#B8C2CC'),
    ('sketch.support', 'Active support face', '#E6A04B'),
))
category('Viewport', (
    ('viewport.background', 'Viewport background', '#171F29'),
    ('viewport.model', 'Normal model shading', '#A6C9DB'),
    ('viewport.edges', 'Model edge lines', '#213340'),
    ('viewport.contrast_edges', 'High-contrast model edges', '#0E1318'),
    ('viewport.faces', 'Selected faces', '#FFA626'),
    ('viewport.selected_edges', 'Selected edges', '#FFA626'),
    ('xray.orange', 'Orange X-Ray shading', '#FFA626'),
    ('xray.celadon', 'Celadon X-Ray shading', '#A6C9DB'),
    ('xray.orange_highlight', 'Orange X-Ray selection', '#FFEDA6'),
    ('xray.celadon_highlight', 'Celadon X-Ray selection', '#FFA626'),
    ('operation.preview', 'Operation preview shading', '#FFA626'),
))
category('History & Diagnostics', (
    ('history.valid', 'Valid feature indicator', '#65B879'),
    ('history.unresolved', 'Unresolved feature indicator', '#E6A04B'),
    ('history.blocked', 'Blocked feature indicator', '#D95C5C'),
    ('diagnostics.error', 'Error messages', '#D95C5C'),
    ('diagnostics.warning', 'Warning messages', '#E6A04B'),
    ('history.selection', 'Selected history text', None),
))
# Original PR44 exports have all 55 base roles; extensions are optional in v1.
BASE_COLORS = frozenset(COLORS)
SNAP_COLORS = {key: 'snap.center' for key in ('snap.endpoint', 'snap.midpoint', 'snap.edge', 'snap.guide')}
for key, label in (('snap.endpoint', 'Endpoint / vertex indicator'),
                   ('snap.midpoint', 'Midpoint indicator'), ('snap.edge', 'Edge-location indicator'),
                   ('snap.guide', 'Temporary centerline guide')):
    COLORS[key] = Color('Sketch', label, None)
MODE_COLORS = {f'sketch.{mode}.{role}':f'sketch.{role}'
               for mode in ('orange', 'celadon') for role in ('normal', 'active', 'selected')}
for key, base in MODE_COLORS.items():
    mode = key.split('.')[1].title()
    COLORS[key] = Color('Sketch', mode+' X-Ray · '+COLORS[base].label, None)
COLORS['sketch.finish'] = Color('Sketch', 'Finish Sketch Highlight', '#E6A04B')
PRESENTATION_COLORS={'viewport.body':'viewport.faces'}
for key,label,default in (
        ('viewport.body','Body target selection',None),
        ('highvis.active','High Vis active sketch','#40FF70'),
        ('highvis.plane','High Vis active sketch plane','#55FF99'),
        ('highvis.selection','High Vis selected references','#FFF23F'),
        ('highvis.preview','High Vis operation preview','#4DFFFF'),
        ('highvis.snap','High Vis snap indicators','#FFEA00')):
    COLORS[key] = Color('Viewport',label,default)
CATEGORIES = tuple(dict.fromkeys(c.category for c in COLORS.values()))


def hex_color(value):
    if not isinstance(value, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', value):
        raise ValueError('Colors must be hexadecimal RGB: #RRGGBB')
    return value.upper()


def rgb(value):
    value = hex_color(value)
    return tuple(int(value[i:i+2], 16)/255 for i in (1, 3, 5))


def decode_palette(text, *, include_contrast=False, include_snap=False, include_presentation=False):
    """Strict complete v1 snapshots; validate everything before publishing anything."""
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate JSON property: '+key)
            result[key] = value
        return result
    if len(text) > 65536:
        raise ValueError('Palette file exceeds 64 KiB')
    data = json.loads(text, object_pairs_hook=unique)
    required = {'format', 'version', 'colors'}
    if (not isinstance(data, dict) or not required.issubset(data)
            or not set(data).issubset(required | {'overrides', 'text_contrast', 'snap_indicators', 'presentation'})
            or data['format'] != 'hero-ui-palette' or type(data['version']) is not int or data['version'] != 1):
        raise ValueError('Expected hero-ui-palette version 1 with known fields')
    if (not isinstance(data['colors'], dict) or not BASE_COLORS.issubset(data['colors'])
            or not set(data['colors']).issubset(COLORS)):
        raise ValueError('Palette must contain every original color and no unknown properties')
    text_contrast = data.get('text_contrast', 'Automatic')
    if text_contrast not in ('Automatic', 'Manual'):
        raise ValueError('Text contrast must be Automatic or Manual')
    colors = {key:hex_color(value) for key, value in data['colors'].items()}
    overrides = data.get('overrides', list(colors))
    if (not isinstance(overrides, list) or any(not isinstance(key, str) or key not in colors for key in overrides)
            or len(set(overrides)) != len(overrides)):
        raise ValueError('Overrides must be unique known color property names')
    result = {key:colors.get(key) if key in overrides else None for key in COLORS}
    indicators = validated_options(data.get('snap_indicators', {}))
    presentation = validated_presentation(data.get('presentation', {}))
    if include_presentation:
        return result, text_contrast, indicators, presentation
    if include_snap:
        return result, text_contrast, indicators
    return (result, text_contrast) if include_contrast else result


def encode_palette(colors, overrides=None, *, text_contrast='Automatic', snap_indicators=None, presentation=None):
    data = {'format':'hero-ui-palette', 'version':1, 'colors':dict(sorted(colors.items())),
            'text_contrast':text_contrast}
    if overrides is not None:
        data['overrides'] = sorted(overrides)
    if snap_indicators is not None:
        data['snap_indicators'] = validated_options(snap_indicators)
    if presentation is not None:
        data['presentation'] = validated_presentation(presentation)
    text = json.dumps(data, indent=2)+'\n'
    decode_palette(text)
    return text
