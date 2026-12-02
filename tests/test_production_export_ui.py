from pathlib import Path
from PySide6.QtCore import QTimer,Qt
from PySide6.QtWidgets import QApplication,QLineEdit,QMessageBox
import pytest
from hero_cad.document import Document
from hero_cad.features import BoxParameters
from hero_cad.manufacturing_export import (body_export_filenames,body_export_paths,
    export_separate_bodies,export_document)
from hero_cad.sketch import Circle
from hero_cad.ui.export_dialog import ExportDialog
from test_manufacturing_export import read_step
from test_sketch_ui import window


def bodies():
    d = Document(BoxParameters(10,10,10))
    first = d.features[0].id
    sid = d.add_sketch('XY')
    circle = Circle(25,5,3)
    d.add_entity(sid,circle)
    second = d.add_extrusion(sid,circle.id,distance=8)
    d.set_body_name(first,'Housing')
    d.set_body_name(second,'Panel')
    return d,first,second


def test_filenames_are_safe_deterministic_and_collision_free():
    values = body_export_filenames(['../A/B','..\\A\\B','..','Housing','housing','x\n\x00','😀'*100],'stl')
    assert values[:6] == ('_A_B.stl','_A_B (2).stl','Body.stl','Housing.stl','housing (2).stl','x__.stl')
    assert all('/' not in value and '\\' not in value and len(value.encode()) < 255 for value in values)
    assert body_export_filenames(['Housing','housing'],'step') == ('Housing.step','housing (2).step')


def test_dialog_lists_real_scope_names_and_highlights_without_geometry(qtbot,tmp_path):
    calls = []
    dialog = ExportDialog(None,tmp_path,'assembly','step',1,2,
                          bodies=(('a','Housing'),('b','Panel')),selected_ids=('a',),
                          visible_ids=('b',),highlight=lambda ids:calls.append(tuple(ids)))
    qtbot.addWidget(dialog)
    assert dialog.scope.currentData() is True
    assert dialog.requested_ids() == ('a',)
    assert 'Housing' in dialog.summary.text()
    dialog.scope.setCurrentIndex(dialog.scope.findData('visible'))
    assert dialog.requested_ids() == ('b',) and calls[-1] == ('b',)
    dialog.scope.setCurrentIndex(dialog.scope.findData(False))
    assert dialog.requested_ids() == ('a','b')
    dialog.body_list.clearSelection()
    dialog.body_list.item(1).setSelected(True)
    assert dialog.scope.currentData() is True and dialog.requested_ids() == ('b',)
    dialog.separate.setChecked(True)
    assert 'Panel.step' in dialog.output_note.text()
    dialog.highlight.setChecked(False)
    assert calls[-1] == ()


def test_separate_exports_validate_each_body_names_and_do_not_clobber(tmp_path):
    d,a,b = bodies()
    before = d.features,tuple(d._undo),d.path
    paths = export_separate_bodies(d,tmp_path,'step',body_ids=(a,b))
    assert [p.name for p in paths] == ['Housing.step','Panel.step']
    assert all(len(read_step(p)) == 1 for p in paths)
    with pytest.raises(FileExistsError,match='Confirm replacement'):
        export_separate_bodies(d,tmp_path,'step',body_ids=(a,b))
    assert before == (d.features,tuple(d._undo),d.path)
    assert not list(tmp_path.glob('.hero-export-*'))


def test_batch_staging_failure_preserves_all_destinations(tmp_path,monkeypatch):
    import hero_cad.manufacturing_export as module
    d,a,b = bodies()
    paths = [tmp_path/'Housing.step',tmp_path/'Panel.step']
    for i,path in enumerate(paths):
        path.write_bytes(f'old-{i}'.encode())
    original,calls = module._write_step,[]
    def fail_second(*args):
        calls.append(1)
        if len(calls) == 2:
            raise RuntimeError('second body failed')
        return original(*args)
    monkeypatch.setattr(module,'_write_step',fail_second)
    with pytest.raises(RuntimeError,match='second body'):
        export_separate_bodies(d,tmp_path,'step',body_ids=(a,b),overwrite=paths)
    assert [p.read_bytes() for p in paths] == [b'old-0',b'old-1']
    assert not list(tmp_path.glob('.hero-export-*'))


def test_batch_publication_failure_restores_earlier_destination(tmp_path,monkeypatch):
    import hero_cad.manufacturing_export as module
    d,a,b = bodies()
    paths = [tmp_path/'Housing.step',tmp_path/'Panel.step']
    for i,path in enumerate(paths):
        path.write_bytes(f'old-{i}'.encode())
    original,failed = module.os.replace,[]
    def fail_second(source,destination):
        if Path(destination) == paths[1] and not failed:
            failed.append(1)
            raise OSError('second publication failed')
        return original(source,destination)
    monkeypatch.setattr(module.os,'replace',fail_second)
    with pytest.raises(OSError,match='second publication'):
        export_separate_bodies(d,tmp_path,'step',body_ids=(a,b),overwrite=paths)
    assert [p.read_bytes() for p in paths] == [b'old-0',b'old-1']
    assert not list(tmp_path.glob('.hero-export-*'))


def test_separate_confirmation_covers_actual_body_names(qtbot,tmp_path,monkeypatch):
    dialog = ExportDialog(None,tmp_path,'unused','step',0,2,
                          bodies=(('a','Housing'),('b','Panel')),visible_ids=('a','b'))
    qtbot.addWidget(dialog)
    dialog.separate.setChecked(True)
    (tmp_path/'Panel.step').write_bytes(b'existing')
    prompts = []
    monkeypatch.setattr(QMessageBox,'question',lambda *args:(prompts.append(args[2]) or QMessageBox.No))
    dialog.accept()
    assert dialog.result() == 0 and not dialog.options_confirmed
    assert 'Panel.step' in prompts[-1] and 'unused' not in prompts[-1]
    monkeypatch.setattr(QMessageBox,'question',lambda *args:QMessageBox.Yes)
    dialog.accept()
    assert dialog.options_confirmed and dialog.body_ids == ('a','b')
    assert dialog.approved_overwrites == (tmp_path/'Panel.step',)


def test_visible_and_all_export_scopes_after_native_reopen(qtbot,tmp_path,monkeypatch):
    w = window(qtbot)
    d,a,b = bodies()
    d.set_body_visibility((a,),False)
    path = tmp_path/'named.hcad'
    d.save(path)
    w.document = Document.load(path)
    w.refresh()
    native_bytes = path.read_bytes()
    before = w.document.features,tuple(w.document._undo),w.document.dirty
    def accept_visible():
        dialog = QApplication.activeModalWidget()
        assert isinstance(dialog,ExportDialog)
        dialog.setDirectory(str(tmp_path))
        dialog.scope.setCurrentIndex(dialog.scope.findData('visible'))
        dialog.findChild(QLineEdit,'fileNameEdit').setText('visible.step')
        assert dialog.requested_ids() == (b,)
        dialog.accept()
    QTimer.singleShot(0,accept_visible)
    assert w.export_manufacturing('step')
    assert len(read_step(tmp_path/'visible.step')) == 1
    def accept_all():
        dialog = QApplication.activeModalWidget()
        dialog.setDirectory(str(tmp_path))
        dialog.scope.setCurrentIndex(dialog.scope.findData(False))
        dialog.findChild(QLineEdit,'fileNameEdit').setText('all.step')
        assert dialog.requested_ids() == (a,b)
        dialog.accept()
    QTimer.singleShot(0,accept_all)
    assert w.export_manufacturing('step')
    assert len(read_step(tmp_path/'all.step')) == 2
    assert before == (w.document.features,tuple(w.document._undo),w.document.dirty)
    assert path.read_bytes() == native_bytes


def test_duplicate_body_filename_ownership_survives_modification(tmp_path):
    d,a,b = bodies()
    d.set_body_name(a,'Part')
    d.set_body_name(b,'Part')
    before = dict(body_export_paths(d,tmp_path,'step',(a,b)))
    modified = d.add_shell(a,1)
    after = dict(body_export_paths(d,tmp_path,'step',(modified,b)))
    assert after[modified].name == before[a].name == 'Part.step'
    assert after[b].name == before[b].name == 'Part (2).step'


def test_multiple_explicit_list_selection_exports_hidden_body_without_regeneration(qtbot,tmp_path,monkeypatch):
    w = window(qtbot)
    d,a,b = bodies()
    d.set_body_visibility((a,),False)
    w.document = d
    w.refresh()
    before = d.features,tuple(d._undo),d.shape
    def forbidden(*args,**kwargs):
        raise AssertionError('Export scope or candidate feedback must not regenerate geometry')
    monkeypatch.setattr(d,'_regenerate',forbidden)
    def choose_both():
        dialog = QApplication.activeModalWidget()
        dialog.setDirectory(str(tmp_path))
        dialog.body_list.clearSelection()
        for row in range(dialog.body_list.count()):
            dialog.body_list.item(row).setSelected(True)
        assert dialog.scope.currentData() is True
        assert dialog.requested_ids() == (a,b)
        dialog.findChild(QLineEdit,'fileNameEdit').setText('selected.step')
        dialog.accept()
    QTimer.singleShot(0,choose_both)
    assert w.export_manufacturing('step')
    assert len(read_step(tmp_path/'selected.step')) == 2
    assert before == (d.features,tuple(d._undo),d.shape)
    assert not w.body_highlight.actor.GetVisibility()


def test_cancel_export_clears_temporary_candidates_without_state_changes(qtbot,tmp_path):
    w = window(qtbot)
    w.document,a,b = bodies()
    w.refresh()
    before = w.document.features,tuple(w.document._undo),w.document.path
    QTimer.singleShot(0,lambda: QApplication.activeModalWidget().reject())
    assert not w.export_manufacturing('step')
    assert before == (w.document.features,tuple(w.document._undo),w.document.path)
    assert not w.body_highlight.actor.GetVisibility()
