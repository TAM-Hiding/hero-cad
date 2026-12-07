"""Scrollable operation parameters above a persistent action row."""
from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import (QComboBox, QFormLayout, QLabel, QScrollArea,
                               QSizePolicy, QVBoxLayout, QWidget)


class OperationFeedback(QLabel):
    """Publish enough minimum height for every line as the viewport changes."""
    def setText(self, text):
        super().setText(text)
        self.fit_text()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if event.size().width() != event.oldSize().width():
            self.fit_text()

    def fit_text(self):
        if self.width() > 0:
            self.setMinimumHeight(max(0, self.heightForWidth(self.width())))


class OperationScrollArea(QScrollArea):
    def sizeHint(self):
        form = self.widget()
        if form is None:
            return super().sizeHint()
        hint = form.sizeHint()
        return QSize(min(500, hint.width()+18), min(530, hint.height()+4))


def operation_layout(content, form, footer, parent=None):
    root = QWidget() if parent is None else parent
    root.setMinimumSize(320, 175)
    layout = QVBoxLayout(root)
    layout.setContentsMargins(4, 4, 4, 4)
    form.setRowWrapPolicy(QFormLayout.WrapLongRows)
    form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
    for control in content.findChildren(QComboBox):
        control.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        control.setMinimumContentsLength(10)
        control.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        control.currentTextChanged.connect(control.setToolTip)
        control.setToolTip(control.currentText())
    for label in content.findChildren(QLabel):
        label.setWordWrap(True)
        _, role = form.getWidgetPosition(label)
        if role != QFormLayout.LabelRole:
            label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
    scroll = OperationScrollArea()
    scroll.setObjectName('operationScroll')
    scroll.viewport().setObjectName('operationScrollViewport')
    scroll.setWidgetResizable(True)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    scroll.setWidget(content)
    layout.addWidget(scroll, 1)
    layout.addWidget(footer)
    return root, scroll
