from hero_cad.document import Document
from tools.build_production_acceptance import build


def test_sketch_first_production_fixture_edit_reopen_and_manufacturing(tmp_path):
    result=build(tmp_path)
    document=Document.load(tmp_path/'production-housing.hcad')
    assert len(document.active_body_ids)==2
    assert {row['name'] for row in result['bodies']}=={'Lower Housing','Upper Housing'}
    assert all(document.statuses[f.id].valid for f in document.features)
    assert not any(f.type=='box' for f in document.features)
    assert result['edited_material_volume_mm3']>result['material_volume_mm3']
    assert all((tmp_path/name).stat().st_size>100 for name in result['exports'])
