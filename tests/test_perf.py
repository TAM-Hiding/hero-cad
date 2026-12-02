import json
import pytest
from hero_cad.perf import timing,timed,capture_timings,profiling_enabled


def test_profiling_default_off_preserves_results_and_exceptions(monkeypatch,tmp_path):
    monkeypatch.delenv('HERO_PROFILE',raising=False)
    assert not profiling_enabled()
    @timed('test.add')
    def add(a,b):return a+b
    assert add(2,3)==5
    assert add.__name__=='add'
    with timing('test.no_file'):
        pass
    assert not list(tmp_path.iterdir())
    with pytest.raises(RuntimeError,match='unchanged'):
        with timing('test.failure'):
            raise RuntimeError('unchanged')


def test_capture_and_local_jsonl_are_explicit_and_restore_nested_capture(monkeypatch,tmp_path):
    output=tmp_path/'timing.jsonl'
    monkeypatch.setenv('HERO_PROFILE',str(output))
    @timed('test.function')
    def execute():
        with timing('test.inner',count=3,unserializable=object()):
            return 42
    with capture_timings() as outer:
        assert profiling_enabled()
        assert execute()==42
        with capture_timings() as inner:
            with pytest.raises(ValueError):
                with timing('test.error'):
                    raise ValueError('private exception text')
        with timing('test.last'):pass
    assert [r['phase'] for r in outer]==['test.inner','test.function','test.last']
    assert len(inner)==1 and inner[0]['outcome']=='error'
    rows=[json.loads(line) for line in output.read_text().splitlines()]
    assert len(rows)==4 and all(r['elapsed_ms']>=0 for r in rows)
    assert rows[0]['count']==3 and 'unserializable' not in rows[0]
    assert 'private exception text' not in output.read_text()


def test_invalid_profile_path_does_not_fail_modeling(monkeypatch,tmp_path):
    monkeypatch.setenv('HERO_PROFILE',str(tmp_path/'missing'/'timing.jsonl'))
    with pytest.warns(RuntimeWarning,match='Could not write'):
        with timing('test.failure_to_write'):
            result=42
    assert result==42
    assert not (tmp_path/'missing').exists()
