import json
from hero_cad.document import Document
from tools.benchmark_production import build_models,build_dependent_model,core_sample,summarize


def test_production_fixtures_cover_simple_sun_and_twenty_extra_sketches(tmp_path):
    paths=build_models(tmp_path/'models')
    assert set(paths)=={'simple','sun','complex'}
    documents={name:Document.load(path) for name,path in paths.items()}
    assert len(documents['simple'].active_body_ids)==1
    assert len(documents['sun'].active_body_ids)==2
    assert len(documents['complex'].active_body_ids)==2
    assert sum(f.type=='sketch' for f in documents['complex'].features)>=24
    assert {'shell','revolve','split','split_part','extrude'} <= {f.type for f in documents['complex'].features}
    assert all(status.valid for doc in documents.values() for status in doc.statuses.values())
    baseline=paths['simple'].read_bytes()
    for operation in ('open_cold','open_warm','edit_dimension','add_construction_line','undo','redo','stl','step'):
        result=core_sample(paths['simple'],'simple',operation,tmp_path)
        assert result['elapsed_ms']>=0
        assert isinstance(result['phase_inclusive_ms'],dict)
    assert paths['simple'].read_bytes()==baseline
    assert (tmp_path/'simple.stl').stat().st_size>100
    assert (tmp_path/'simple.step').stat().st_size>100


def test_summary_reports_raw_samples_and_inclusive_phase_medians():
    rows=[{'elapsed_ms':n,'phase_inclusive_ms':{'geometry':n/2},'phase_calls':{'geometry':1}} for n in (10,20,30)]
    result=summarize(rows)
    assert result['median_ms']==20
    assert result['min_ms']==10 and result['max_ms']==30
    assert result['phase_inclusive_medians_ms']=={'geometry':10}
    assert result['phase_call_medians']=={'geometry':1}
    json.dumps(result,allow_nan=False)


def test_dependent_fixture_is_sketch_first_named_and_not_comparison_substitution(tmp_path):
    paths=build_models(tmp_path/'models')
    before=paths['complex'].read_bytes()
    document=build_dependent_model(paths['complex'],tmp_path/'dependent.hcad')
    assert not any(f.type=='box' for f in document.features)
    assert document.features[0].type=='sketch'
    assert len(document.active_body_ids)==2
    assert {document.body_name(i) for i in document.active_body_ids}=={'Lower Housing','Upper Housing'}
    assert sum(f.type=='sketch' for f in document.features)>=32
    assert sum(f.type=='extrude' and f.parameters.operation=='cut' for f in document.features)>=9
    assert all(status.valid for status in document.statuses.values())
    reopened=Document.load(tmp_path/'dependent.hcad')
    assert reopened.features==document.features
    assert paths['complex'].read_bytes()==before
