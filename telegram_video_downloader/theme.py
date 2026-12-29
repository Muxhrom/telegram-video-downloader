from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (QStyledItemDelegate, QPushButton, QMenu, QWidgetAction,
                               QVBoxLayout, QWidget, QLabel, QStyle)
import qtawesome as qta
import sys

APP_STYLE = """
QWidget { color:#202939; font:14px "Microsoft YaHei UI"; }
QMainWindow,QDialog,QWidget#page {background:white;}
QWidget#rail {background:#f1f5fb;}
QWidget#chatSidebar,QListWidget {background:#f7f9fd;}
QLabel#heading,QLabel#chatSidebarHeading {font-size:19px;font-weight:600;color:#121928;}
QLabel#muted,QLabel#chatCountLabel {color:#657187;font-size:13px;}
QLabel#summaryLabel {padding:12px;background:#f2f6fe;border-radius:9px;}
QPushButton,QLineEdit,QComboBox,QSpinBox,QDateEdit,QTextEdit,QPlainTextEdit {
 background:white;border:1px solid #d8dfeb;border-radius:8px;padding:6px 11px;min-height:24px;}
QPushButton:hover,QComboBox:hover {background:#f0f6ff;border-color:#b1c9ed;}
QPushButton:pressed {background:#dbeaff;}
QPushButton#nav {background:transparent;border:none;text-align:left;padding:10px 14px;font-size:15px;}
QPushButton#nav:hover {background:#e7eef9;}
QPushButton#nav:checked {background:#dbe9ff;color:#0866e8;font-weight:600;}
QPushButton#primaryButton {background:#096bf4;color:white;border-color:#096bf4;font-weight:600;}
QPushButton#primaryButton:hover {background:#055cdc;}
QPushButton#danger {color:#c13045;}
QPushButton:disabled,QPushButton#primaryButton:disabled {background:#f2f4f8;color:#98a2b3;border-color:#e6eaf0;}
QComboBox::drop-down {border:none;width:22px;}
QPushButton::menu-indicator {width:0;}
QLineEdit:focus,QDateEdit:focus {border-color:#4287f8;}
QListWidget {border:none;outline:none;}
QTableWidget {border:1px solid #e4e9f1;border-radius:10px;background:white;alternate-background-color:#fafbfe;
 selection-background-color:#dfebff;selection-color:#152539;outline:none;}
QTableWidget::item {padding:4px;border-bottom:1px solid #edf1f6;}
QTableWidget::item:hover {background:#f1f6ff;}
QHeaderView::section {background:#f5f7fb;padding:10px 4px;border:none;color:#405069;font-weight:600;}
QSplitter::handle {background:#e4e9f1;width:2px;}
QSplitter::handle:hover {background:#9dc2fa;}
QScrollBar:vertical {background:transparent;width:9px;}
QScrollBar:horizontal {background:transparent;height:9px;}
QScrollBar::handle {background:#cbd5e3;border-radius:4px;min-height:24px;min-width:24px;}
QScrollBar::add-line,QScrollBar::sub-line {height:0;width:0;}
QProgressBar {background:#edf2fa;border:none;border-radius:5px;text-align:center;min-height:16px;}
QProgressBar::chunk {background:#87baff;border-radius:5px;}
QMenu {background:white;border:1px solid #e0e5ef;padding:5px;}
QMenu::item {padding:8px 20px;border-radius:5px;}
QMenu::item:selected {background:#e9f2ff;}
QMenu::item:disabled {color:#a5adbc;}
QToolTip {background:#202c42;color:white;padding:5px;}
"""


if sys.platform.startswith("linux"):
    APP_STYLE = APP_STYLE.replace('font:14px "Microsoft YaHei UI";', "font-size: 14px;")


def icon(name, color="#445064"):
    return qta.icon("ph." + name, color=color, color_on="#096bf4")


def button(text, name, primary=False):
    widget = QPushButton(text)
    widget.setIcon(icon(name, "white" if primary else "#445064"))
    widget.setIconSize(QSize(16, 16))
    if primary:
        widget.setObjectName("primaryButton")
    return widget


def dropdown(text, name, controls):
    trigger = button(text, name)
    menu = QMenu(trigger)
    panel = QWidget()
    layout = QVBoxLayout(panel)
    layout.setSpacing(9)
    for control in controls:
        layout.addWidget(control)
    action = QWidgetAction(menu)
    action.setDefaultWidget(panel)
    menu.addAction(action)
    trigger.setMenu(menu)
    return trigger


def overflow(groups):
    trigger = button("", "dots-three")
    trigger.setAccessibleName("更多操作")
    menu = QMenu(trigger)
    for title, controls in groups:
        if title:
            menu.addSection(title)
        for control in controls:
            action = menu.addAction(control.text(), control.click)
            menu.aboutToShow.connect(lambda a=action, c=control: sync_action(a, c))
    trigger.setMenu(menu)
    return trigger


def sync_action(action, control):
    action.setEnabled(control.isEnabled())
    action.setText(control.text())


class Badge(QStyledItemDelegate):
    def paint(self, painter, option, index):
        text = str(index.data() or "")
        bg, fg = "#e8f1ff", "#195ebd"
        if text in ("未下载", "已取消", "云端缺失"):
            bg, fg = "#edf0f5", "#516078"
        elif any(word in text for word in ("失败", "删除", "疑似")):
            bg, fg = "#fff0e0", "#a65515"
        elif any(word in text for word in ("存在", "完成", "已确认", "已上传", "已下载", "已压缩")):
            bg, fg = "#def7ed", "#087a54"
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        if option.state & QStyle.State_Selected or index.siblingAtColumn(0).data(Qt.CheckStateRole) == Qt.Checked.value:
            painter.fillRect(option.rect, QColor("#dfebff"))
        rect = option.rect
        w = min(rect.width()-4, option.fontMetrics.horizontalAdvance(text)+20)
        box = rect.adjusted(0, 0, 0, 0)
        box.setSize(QSize(w, 26))
        box.moveCenter(rect.center())
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(bg))
        painter.drawRoundedRect(box, 13, 13)
        painter.setPen(QColor(fg))
        painter.drawText(box, Qt.AlignCenter, option.fontMetrics.elidedText(text, Qt.ElideRight, w-8))
        painter.restore()



class VideoCell(QStyledItemDelegate):
    def __init__(self, parent):
        super().__init__(parent)
        self.checked = icon("check-square-fill", "#096bf4")
        self.blank = icon("square", "#acb7c8")

    def paint(self, painter, option, index):
        checked = index.siblingAtColumn(0).data(Qt.CheckStateRole) == Qt.Checked.value
        if checked:
            painter.fillRect(option.rect, QColor("#dfebff"))
        if index.column() == 0:
            if checked:
                painter.fillRect(option.rect, QColor("#dfebff"))
            box = option.rect.adjusted(0, 0, 0, 0)
            box.setSize(QSize(20, 20))
            box.moveCenter(option.rect.center())
            (self.checked if checked else self.blank).paint(painter, box)
            return
        super().paint(painter, option, index)

    def editorEvent(self, event, model, option, index):
        if index.column() == 0 and event.type() == event.Type.MouseButtonRelease:
            if event.button() == Qt.LeftButton:
                state = Qt.Unchecked if index.data(Qt.CheckStateRole) == Qt.Checked.value else Qt.Checked
                return model.setData(index, state.value, Qt.CheckStateRole)
        return super().editorEvent(event, model, option, index)
