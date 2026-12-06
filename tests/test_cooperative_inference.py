"""Exact local geometry, bounded screen acquisition and truthful relationships."""
from math import hypot
import pytest
from hero_cad.inference_preferences import DEFAULTS, validated_options
from hero_cad.ui.angular_inference import AngularInference, cross
from hero_cad.ui.model_references import ModelReferences, ReferenceLine, ReferencePoint, ReferenceArc
from hero_cad.ui.snapping import snap_point
from hero_cad.ui.snap_indicators import angular_paths


def acquire(point, refs=ModelReferences(), *, scale=20, anchor=None, options=None, **kwargs):
    project = lambda p: tuple(x*scale for x in p)
    return snap_point(point, project(point), project, 1., origin=False, model=refs,
                      anchor=anchor, angle_options=options or (DEFAULTS if anchor is not None else None), **kwargs)


@pytest.mark.parametrize('a,b,point,expected', [
    ((0., 10.3), (20., 10.3), (3.12, 10.35), (3., 10.3)),
    ((10.3, 0.), (10.3, 20.), (10.35, 3.12), (10.3, 3.)),
    ((0., .3), (20., 10.3), (4.13, 2.39), (4., 2.3)),
])
def test_edge_and_grid_keep_exact_off_grid_reference(a, b, point, expected):
    line = ReferenceLine(a, b, 4)
    refs = ModelReferences(lines=(line,))
    result = acquire(point, refs)
    assert result.point == pytest.approx(expected, abs=1e-12)
    assert result.target == 'MODEL EDGE' and result.relations == ('GRID',)
    assert cross(tuple(result.point[i]-a[i] for i in range(2)),
                 tuple(b[i]-a[i] for i in range(2))) == pytest.approx(0., abs=1e-12)
    continuous = acquire(point, refs, grid=False)
    assert continuous.target == 'MODEL EDGE' and continuous.relations == ()
    assert continuous.point != result.point


@pytest.mark.parametrize('kind', ['MODEL ENDPOINT', 'MODEL CENTER'])
def test_exact_points_and_midpoints_outrank_edge_grid(kind):
    exact = (3.123456789123, 10.3)
    line = ReferenceLine((0., 10.3), (20., 10.3))
    refs = ModelReferences(points=(ReferencePoint(exact, kind),), lines=(line,))
    assert acquire(exact, refs).point == exact
    refs = ModelReferences(midpoints=(ReferencePoint(exact, 'MODEL MIDPOINT'),), lines=(line,))
    assert acquire(exact, refs).point == exact


@pytest.mark.parametrize('scale', [2, 20, 200])
def test_combined_edge_grid_does_not_expand_acquisition_radius(scale):
    refs = ModelReferences(lines=(ReferenceLine((0., 10.3), (100., 10.3)),))
    point = (3+3/scale, 10.3+3/scale)
    acquired = acquire(point, refs, scale=scale)
    assert acquired.point[1] == 10.3
    assert acquired.point[0] == int(acquired.point[0])
    assert abs(acquired.point[0]-point[0]) <= .5
    assert acquired.relations == ('GRID',)
    far = acquire((3., 10.3+9/scale), refs, scale=scale, grid=False)
    assert far.target == 'FREE'


@pytest.mark.parametrize('point,kind,expected', [
    ((10.1, .17), 'HORIZONTAL', (10.1, 0.)),
    ((.17, -10.1), 'VERTICAL', (0., -10.1)),
])
def test_local_horizontal_vertical_inference(point, kind, expected):
    result = acquire(point, anchor=(0., 0.), grid=False)
    assert result.point == pytest.approx(expected, abs=1e-12)
    assert result.angle.kind == kind and result.target == kind


def test_long_lines_have_bounded_pixel_capture_and_common_angles_are_optional():
    assert acquire((1000., 10.), anchor=(0., 0.), grid=False).target == 'FREE'
    assert acquire((10., 10.1), anchor=(0., 0.), grid=False).target == 'FREE'
    result = acquire((10., 10.1), anchor=(0., 0.), grid=False,
                     options={**DEFAULTS, 'common_angles': True})
    assert result.angle.kind == '45°'
    assert result.point[0] == pytest.approx(result.point[1])


@pytest.mark.parametrize('kind,point', [('PARALLEL', (8., 4.1)), ('PERPENDICULAR', (-4.1, 8.))])
def test_angled_reference_relationships_are_analytic(kind, point):
    line = ReferenceLine((-10., -5.), (10., 5.), entity_id='source', segment=0)
    result = acquire(point, ModelReferences(lines=(line,)), anchor=(0., 0.), grid=False)
    assert result.angle.kind == kind
    direction = tuple(result.point[i] for i in range(2))
    edge = (20., 10.)
    if kind == 'PARALLEL':
        assert cross(direction, edge) == pytest.approx(0., abs=1e-12)
    else:
        assert sum(direction[i]*edge[i] for i in range(2)) == pytest.approx(0., abs=1e-12)


def test_angle_edge_intersection_preserves_both_exact_relationships():
    line = ReferenceLine((-20., 10.3), (20., 10.3), edge_index=4)
    result = acquire((.11, 10.32), ModelReferences(lines=(line,)), anchor=(0., 0.))
    assert result.point == pytest.approx((0., 10.3), abs=1e-12)
    assert result.target == 'MODEL EDGE' and result.angle.kind == 'VERTICAL'
    assert not result.relations  # Neither coordinate was rounded after solving.


def test_precise_point_conflict_is_explicit_and_locked_direction_is_authoritative():
    refs = ModelReferences(points=(ReferencePoint((10., .2), 'MODEL ENDPOINT', 3),))
    result = acquire((10., .1), refs, anchor=(0., 0.), grid=False)
    assert result.point == (10., .2) and result.angle is None
    locked = AngularInference((0., 0.), (1., 0.), 'HORIZONTAL')
    result = acquire((10., 2.), refs, anchor=(0., 0.), grid=False, locked_angle=locked)
    assert result.point == pytest.approx((10., 0.))
    assert result.angle.locked and result.target == 'HORIZONTAL'


def test_angle_grid_keeps_off_grid_anchor_elevation_and_disabled_mode_is_free():
    result = acquire((4.12, 10.35), anchor=(0., 10.3))
    assert result.point == pytest.approx((4., 10.3), abs=1e-12)
    assert result.target == 'GRID' and result.angle.kind == 'HORIZONTAL'
    result = acquire((4.12, 10.35), anchor=(0., 10.3), grid=False,
                     options={**DEFAULTS, 'enabled': False})
    assert result.point == (4.12, 10.35) and result.angle is None


def test_oblique_projection_uses_exact_local_angle_and_screen_tolerance():
    project = lambda p: (11*p[0]+4*p[1], 3*p[1])
    point = (.1, 10.)
    result = snap_point(point, project(point), project, 1, grid=False, origin=False,
                        anchor=(0., 0.), angle_options=DEFAULTS)
    assert result.angle.kind == 'VERTICAL' and result.point[0] == 0.
    assert hypot(*(a-b for a,b in zip(project(point), project(result.point)))) <= 8.


def test_angle_acquires_exact_circular_boundary_instead_of_rounding_it():
    circle = ReferenceArc((0., 0.), 10., entity_id='circle')
    result = acquire((.1, 10.1), ModelReferences(arcs=(circle,)), anchor=(0., 0.), grid=False)
    assert result.point == pytest.approx((0., 10.), abs=1e-12)
    assert result.target == 'SKETCH CURVE' and result.angle.kind == 'VERTICAL'


def test_grid_intersection_on_farther_edge_does_not_steal_nearer_curve():
    arc = ReferenceArc((0., 0.), 10., entity_id='circle')
    line = ReferenceLine((-20., 10.3), (20., 10.3), edge_index=3)
    result = acquire((.15, 10.), ModelReferences(lines=(line,), arcs=(arc,)))
    assert result.target == 'SKETCH CURVE' and result.entity_id == 'circle'


@pytest.mark.parametrize('values', [{'tolerance_degrees': 0}, {'tolerance_degrees': float('nan')},
                                    {'pixel_tolerance': True}, {'enabled': 1}, {'free_modifier': 'Meta'},
                                    {'pixel_tolerance': 10**1000}, []])
def test_invalid_inference_preferences_are_rejected(values):
    with pytest.raises(ValueError):
        validated_options(values)


def test_right_angle_glyph_is_square_and_glyphs_are_distinct():
    paths = angular_paths('PERPENDICULAR')
    assert ((-.5, 0), (-.5, .5), (0, .5)) in paths
    assert len({angular_paths(kind) for kind in ('HORIZONTAL', 'VERTICAL', 'PARALLEL', 'PERPENDICULAR', '45°')}) == 5
