from hero_cad.features import BoxParameters
from copy import deepcopy
import pytest
from hero_cad.document import Document
from hero_cad.persistence import serialize,deserialize
from hero_cad.sketch import Arc


def test_arc_cannot_upgrade_declared_legacy_schema():
    d = Document(BoxParameters())
    s = d.add_sketch('XY')
    d.add_entity(s,Arc(0,0,5))
    encoded = serialize(d.features)
    assert encoded['version'] == 18
    for version in (3,16,17):
        legacy = deepcopy(encoded)
        legacy['version'] = version
        with pytest.raises(ValueError,match='Unsupported sketch entity'):
            deserialize(legacy)


@pytest.mark.parametrize('entity',[None,{}, {'parameters':{}}, {'type':'arc'}])
def test_malformed_arc_records_use_schema_validation(entity):
    d = Document(BoxParameters())
    d.add_sketch('XY')
    data = serialize(d.features)
    data['version'] = 18
    data['features'][-1]['parameters']['entities'] = [entity]
    with pytest.raises(ValueError,match='Invalid document fields'):
        deserialize(data)
