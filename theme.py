from PySide6.QtGui import QPalette, QColor
from PySide6.QtWidgets import QApplication, QMessageBox, QDialogButtonBox

LIGHT_QSS = """
* {
    color: #222;
}
QMainWindow, QWidget {
    background-color: #F5F6FA;
}
QTabWidget::pane {
    border: none;
    background: #F5F6FA;
}
QTabBar::tab {
    background: #E3E6F0;
    color: #333;
    padding: 6px 14px;
    border: 1px solid #C5CAD8;
    border-bottom: none;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
    margin-right: 2px;
}
QTabBar::tab:selected {
    background: #FFFFFF;
    color: #1A237E;
    font-weight: bold;
}
QTabBar::tab:hover {
    background: #EEF0F8;
}
QLineEdit, QTextEdit, QComboBox {
    background: #FFFFFF;
    color: #222;
    border: 1px solid #C5CAD8;
    border-radius: 4px;
    padding: 3px 6px;
    selection-background-color: #5C6BC0;
    selection-color: #FFFFFF;
}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus {
    border: 1px solid #5C6BC0;
}
QComboBox QAbstractItemView {
    background: #FFFFFF;
    color: #222;
    border: 1px solid #C5CAD8;
    selection-background-color: #E8EAF6;
    selection-color: #1A237E;
    outline: none;
}
QComboBox::drop-down {
    border: none;
    width: 18px;
}
QPushButton {
    background: #FFFFFF;
    color: #222;
    border: 1px solid #C5CAD8;
    border-radius: 4px;
    padding: 4px 10px;
}
QPushButton:hover {
    background: #EEF0F8;
    border: 1px solid #9FA8DA;
}
QPushButton:pressed {
    background: #DDE1F0;
}
QPushButton:disabled {
    color: #999;
    background: #F0F0F0;
    border: 1px solid #DDD;
}
QLabel {
    color: #222;
}
QScrollArea {
    background: transparent;
    border: none;
}
QScrollBar:vertical {
    background: #EEF0F8;
    width: 12px;
    margin: 0;
}
QScrollBar::handle:vertical {
    background: #B8BED0;
    border-radius: 5px;
    min-height: 30px;
}
QScrollBar::handle:vertical:hover {
    background: #9FA8DA;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QMessageBox, QDialog {
    background: #F5F6FA;
}
QDialogButtonBox QPushButton {
    min-width: 80px;
}
QFrame[card="true"] {
    background: #FFFFFF;
    border: 1px solid #D0D5E0;
    border-radius: 6px;
}
QMenu {
    background: #FFFFFF;
    color: #222;
    border: 1px solid #C5CAD8;
    padding: 4px;
}
QMenu::item {
    padding: 4px 22px 4px 12px;
    border-radius: 3px;
}
QMenu::item:selected {
    background: #E8EAF6;
    color: #1A237E;
}
QMenu::separator {
    height: 1px;
    background: #E0E3EC;
    margin: 4px 6px;
}
"""


def apply_light_theme(app: QApplication):
    """Принудительно включает светлую тему независимо от темы ОС."""
    app.setStyle("Fusion")
    pal = QPalette()
    pal.setColor(QPalette.Window, QColor("#F5F6FA"))
    pal.setColor(QPalette.WindowText, QColor("#222"))
    pal.setColor(QPalette.Base, QColor("#FFFFFF"))
    pal.setColor(QPalette.AlternateBase, QColor("#EEF0F8"))
    pal.setColor(QPalette.ToolTipBase, QColor("#FFFFFF"))
    pal.setColor(QPalette.ToolTipText, QColor("#222"))
    pal.setColor(QPalette.Text, QColor("#222"))
    pal.setColor(QPalette.Button, QColor("#FFFFFF"))
    pal.setColor(QPalette.ButtonText, QColor("#222"))
    pal.setColor(QPalette.BrightText, QColor("#D32F2F"))
    pal.setColor(QPalette.Highlight, QColor("#5C6BC0"))
    pal.setColor(QPalette.HighlightedText, QColor("#FFFFFF"))
    pal.setColor(QPalette.Link, QColor("#3949AB"))
    pal.setColor(QPalette.PlaceholderText, QColor("#888"))
    app.setPalette(pal)
    app.setStyleSheet(LIGHT_QSS)


# ------------------------------------------------------------
# Локализованные диалоги (Да / Нет / ОК) независимо от ОС
# ------------------------------------------------------------
def question_yes_no(parent, title, text, default_yes=False):
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Question)
    box.setWindowTitle(title)
    box.setText(text)
    yes_btn = box.addButton("Да", QMessageBox.YesRole)
    no_btn = box.addButton("Нет", QMessageBox.NoRole)
    box.setDefaultButton(yes_btn if default_yes else no_btn)
    box.setEscapeButton(no_btn)
    box.exec()
    return box.clickedButton() is yes_btn


def informational_ok(parent, title, text):
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Information)
    box.setWindowTitle(title)
    box.setText(text)
    ok_btn = box.addButton("ОК", QMessageBox.AcceptRole)
    box.setDefaultButton(ok_btn)
    box.setEscapeButton(ok_btn)
    box.exec()


def critical_ok(parent, title, text):
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Critical)
    box.setWindowTitle(title)
    box.setText(text)
    ok_btn = box.addButton("ОК", QMessageBox.AcceptRole)
    box.setDefaultButton(ok_btn)
    box.setEscapeButton(ok_btn)
    box.exec()


def warning_ok(parent, title, text):
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Warning)
    box.setWindowTitle(title)
    box.setText(text)
    ok_btn = box.addButton("ОК", QMessageBox.AcceptRole)
    box.setDefaultButton(ok_btn)
    box.setEscapeButton(ok_btn)
    box.exec()