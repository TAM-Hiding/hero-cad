"""Deliberate wheel editing for existing Qt controls, independent of modeling."""
from PySide6.QtCore import QObject, QEvent, QPointF, QCoreApplication
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication, QWidget, QComboBox, QAbstractSpinBox, QAbstractScrollArea, QSlider


def belongs_to(widget, window):
    while isinstance(widget, QWidget):
        if widget is window:
            return True
        widget = widget.parentWidget()
    return False


class DeliberateWheelInput(QObject):
    """Closed choices require a click; only focused numeric fields wheel-edit.

    Unconsumed wheel input goes to an enclosing scroll area when available.
    It never becomes an accidental model mutation or synthetic viewport zoom.
    """
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        QApplication.instance().installEventFilter(self)

    def eventFilter(self, watched, event):
        if event.type() != QEvent.Wheel or not belongs_to(watched, self.window):
            return False
        control = watched
        while isinstance(control, QWidget) and not isinstance(control, (QComboBox, QAbstractSpinBox, QSlider)):
            control = control.parentWidget()
        if control is None:
            return False
        if isinstance(control, QComboBox):
            if control.view().isVisible():
                return False
        else:
            focused = QApplication.focusWidget()
            if focused is control or focused is not None and control.isAncestorOf(focused):
                return False
        ancestor = control.parentWidget()
        while ancestor is not None and not isinstance(ancestor, QAbstractScrollArea):
            ancestor = ancestor.parentWidget()
        if ancestor is not None:
            target = ancestor.viewport()
            point = target.mapFromGlobal(event.globalPosition().toPoint())
            forwarded = QWheelEvent(QPointF(point), event.globalPosition(), event.pixelDelta(),
                                    event.angleDelta(), event.buttons(), event.modifiers(),
                                    event.phase(), event.inverted())
            QCoreApplication.sendEvent(target, forwarded)
        event.accept()
        return True


def install_input_policy(window):
    existing = getattr(window, '_deliberate_wheel_input', None)
    if existing is None:
        existing = window._deliberate_wheel_input = DeliberateWheelInput(window)
    return existing
