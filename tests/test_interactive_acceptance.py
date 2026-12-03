from dataclasses import replace
import pytest
from hero_cad.document import Document
from hero_cad.geometry import volume
from tools.build_interactive_acceptance import build,model,qt_checks


def test_interactive_fixture_native_export_and_upstream_collar_edit(tmp_path):
    report=build(tmp_path)
    document=Document.load(tmp_path/'interactive-housing.hcad')
    assert len(document.active_body_ids)==2
    assert not any(f.type=='box' for f in document.features)
    assert all(s.valid for s in document.statuses.values())
    feature=document.feature(report['metadata']['outside_plane'])
    before=volume(document.shape)
    names={document.body_name(i) for i in document.active_body_ids}
    document.replace_feature(replace(feature,parameters=replace(feature.parameters,offset=55)))
    assert all(s.valid for s in document.statuses.values())
    assert volume(document.shape)>before
    assert {document.body_name(i) for i in document.active_body_ids}==names
    document.undo();assert volume(document.shape)==pytest.approx(before,rel=1e-10)
    document.redo();assert volume(document.shape)>before
    assert all((tmp_path/name).stat().st_size>100 for name in report['exports'])


def test_combined_presentation_pointer_previews_and_revolve_are_temporary(qtbot,tmp_path):
    document,metadata=model()
    report=qt_checks(document,metadata,tmp_path)
    assert report['document_and_history_unchanged']
    assert len(report['operations'])>=15
    assert (tmp_path/'acceptance-appearance.json').is_file()
    assert (tmp_path/'acceptance-island-layout.json').is_file()
