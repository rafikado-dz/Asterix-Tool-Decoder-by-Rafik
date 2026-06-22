#!/usr/bin/env python3
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QPalette, QColor
from PyQt6.QtCore import Qt
from gui.main_window import MainWindow


def apply_dark_theme(app):
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(30, 30, 30))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(220, 220, 220))
    palette.setColor(QPalette.ColorRole.Base, QColor(20, 20, 20))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(40, 40, 40))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(50, 50, 50))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(220, 220, 220))
    palette.setColor(QPalette.ColorRole.Text, QColor(220, 220, 220))
    palette.setColor(QPalette.ColorRole.Button, QColor(45, 45, 45))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(220, 220, 220))
    palette.setColor(QPalette.ColorRole.BrightText, QColor(0, 255, 0))
    palette.setColor(QPalette.ColorRole.Link, QColor(0, 180, 0))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(0, 120, 0))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(255, 255, 255))
    app.setPalette(palette)

    app.setStyleSheet("""
        QMainWindow { background-color: #1e1e1e; }
        QTableWidget { gridline-color: #333; background-color: #141414; }
        QTableWidget::item:selected { background-color: #006600; }
        QHeaderView::section { background-color: #2a2a2a; color: #ddd; padding: 4px; border: 1px solid #333; }
        QTreeWidget { background-color: #141414; }
        QTreeWidget::item:selected { background-color: #006600; }
        QGroupBox { color: #00aa00; border: 1px solid #333; margin-top: 6px; padding-top: 14px; }
        QGroupBox::title { subcontrol-origin: margin; padding: 0 5px; }
        QToolBar { background-color: #252525; border-bottom: 1px solid #333; spacing: 5px; }
        QToolBar QToolButton { color: #ddd; padding: 5px 10px; }
        QToolBar QToolButton:hover { background-color: #006600; }
        QStatusBar { background-color: #1a1a1a; color: #00aa00; }
        QComboBox { background-color: #2a2a2a; color: #ddd; border: 1px solid #444; padding: 3px; }
        QSpinBox { background-color: #2a2a2a; color: #ddd; border: 1px solid #444; padding: 3px; }
        QPushButton { background-color: #2a2a2a; color: #ddd; border: 1px solid #444; padding: 5px 15px; }
        QPushButton:checked { background-color: #006600; }
        QPushButton:hover { background-color: #333; }
        QTabWidget::pane { border: 1px solid #333; }
        QTabBar::tab { background-color: #2a2a2a; color: #ddd; padding: 8px 15px; border: 1px solid #333; }
        QTabBar::tab:selected { background-color: #006600; color: white; }
        QLabel { color: #ddd; }
        QMenuBar { background-color: #252525; color: #ddd; }
        QMenuBar::item:selected { background-color: #006600; }
        QMenu { background-color: #2a2a2a; color: #ddd; }
        QMenu::item:selected { background-color: #006600; }
    """)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Asterix Tool Decoder by Rafik")
    apply_dark_theme(app)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
