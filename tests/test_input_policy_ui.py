from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QComboBox, QSpinBox, QPushButton,
    QScrollArea, QLabel, QSlider,
)
from hero_cad.ui.dimension_spinbox import DimensionSpinBox
from hero_cad.ui.input_policy import install_input_policy


def wheel(widget, amount=120):
    point = widget.rect().center()
    event = QWheelEvent(QPointF(point), QPointF(widget.mapToGlobal(point)), QPoint(),
                        QPoint(0, amount), Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
    QApplication.sendEvent(widget, event)
    QApplication.processEvents()


def controls(qtbot):
    window = QWidget()
    qtbot.addWidget(window)
    layout = QVBoxLayout(window)
    combo = QComboBox()
    combo.addItems([str(i) for i in range(40)])
    combo.setCurrentIndex(10)
    spin = DimensionSpinBox()
    spin.setRange(-100, 100)
    spin.setValue(12.125)
    button = QPushButton('Focus elsewhere')
    for widget in (combo, spin, button):
        layout.addWidget(widget)
    install_input_policy(window)
    window.show()
    qtbot.waitExposed(window)
    window.activateWindow()
    button.setFocus()
    qtbot.waitUntil(button.hasFocus)
    return window, combo, spin, button


def test_closed_operation_choices_ignore_wheel_even_when_focused(qtbot):
    window, combo, spin, button = controls(qtbot)
    for focused in (False, True):
        (combo if focused else button).setFocus()
        QApplication.processEvents()
        for amount in (120, -120):
            wheel(combo, amount)
            assert combo.currentIndex() == 10
    assert install_input_policy(window) is window._deliberate_wheel_input


def test_focused_numeric_wheel_is_deliberate_and_unfocused_is_unchanged(qtbot):
    window, combo, spin, button = controls(qtbot)
    original = spin.value()
    wheel(spin)
    assert spin.value() == original
    spin.setFocus()
    qtbot.waitUntil(spin.hasFocus)
    wheel(spin)
    assert spin.value() == original+spin.singleStep()
    button.setFocus()
    wheel(spin.lineEdit(), -120)
    assert spin.value() == original+spin.singleStep()


def test_opened_dropdown_retains_scrolling_and_keyboard_selection(qtbot):
    window, combo, spin, button = controls(qtbot)
    combo.setStyleSheet('QComboBox { combobox-popup: 0; }')
    combo.setMaxVisibleItems(5)
    combo.showPopup()
    qtbot.waitUntil(combo.view().isVisible)
    view = combo.view()
    initial = view.verticalScrollBar().value()
    wheel(view.viewport(), -120)
    assert view.verticalScrollBar().value() > initial
    qtbot.keyClick(view, Qt.Key_Down)
    selected = view.currentIndex().row()
    qtbot.keyClick(view, Qt.Key_Return)
    assert combo.currentIndex() == selected


def test_angle_sliders_also_require_deliberate_focus_before_wheel_edit(qtbot):
    window, combo, spin, button = controls(qtbot)
    slider = QSlider(Qt.Horizontal)
    slider.setRange(0, 360)
    slider.setValue(90)
    window.layout().addWidget(slider)
    QApplication.processEvents()
    button.setFocus()
    wheel(slider)
    assert slider.value() == 90
    slider.setFocus()
    qtbot.waitUntil(slider.hasFocus)
    wheel(slider)
    assert slider.value() > 90


def test_blocked_numeric_wheel_scrolls_enclosing_form(qtbot):
    window = QWidget()
    qtbot.addWidget(window)
    layout = QVBoxLayout(window)
    area = QScrollArea()
    body = QWidget()
    content = QVBoxLayout(body)
    spin = QSpinBox()
    spin.setValue(20)
    content.addWidget(spin)
    label = QLabel('A deliberately tall options panel')
    label.setMinimumHeight(600)
    content.addWidget(label)
    area.setWidget(body)
    area.setWidgetResizable(True)
    layout.addWidget(area)
    button = QPushButton('Do not edit the field')
    layout.addWidget(button)
    window.resize(250, 200)
    install_input_policy(window)
    window.show()
    qtbot.waitExposed(window)
    window.activateWindow()
    button.setFocus()
    qtbot.waitUntil(button.hasFocus)
    assert area.verticalScrollBar().value() == 0
    wheel(spin, -120)
    assert spin.value() == 20
    assert area.verticalScrollBar().value() > 0
