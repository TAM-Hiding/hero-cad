from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QFormLayout, QLabel, QPushButton, QWidget
from hero_cad.ui.operation_layout import operation_layout


def test_long_references_and_feedback_scroll_independently_of_apply(qtbot):
    content = QWidget()
    form = QFormLayout(content)
    combo = QComboBox()
    name = 'Long unbroken reference ' + 'A' * 256
    combo.addItem(name)
    form.addRow('Reference face', combo)
    form.addRow(QLabel('Detailed failure information ' * 100))
    footer = QPushButton('Apply')
    window, scroll = operation_layout(content, form, footer)
    qtbot.addWidget(window)
    window.resize(350, 200)
    window.show()
    qtbot.waitUntil(lambda: scroll.verticalScrollBar().maximum() > 0)
    position = footer.pos()
    scroll.verticalScrollBar().setValue(scroll.verticalScrollBar().maximum())
    assert footer.isVisible() and footer.pos() == position
    assert window.rect().contains(footer.geometry())
    assert combo.toolTip() == name and combo.width() <= scroll.viewport().width()
    assert scroll.horizontalScrollBarPolicy() == Qt.ScrollBarAlwaysOff
