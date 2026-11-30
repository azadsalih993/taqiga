"""Colours and the application style sheet (blue / white / dark-gray)."""

PRIMARY = "#1f3864"
ACCENT = "#2f6fdb"
SIDEBAR = "#1b2433"
SIDEBAR_HOVER = "#263247"
BG = "#f3f5f9"
CARD = "#ffffff"
BORDER = "#dde3ec"
TEXT = "#1f2733"
MUTED = "#6b778a"
GREEN, YELLOW, RED, BLUE, GRAY = "#1e9e5a", "#e0a800", "#d64545", "#2f6fdb", "#8a94a6"

FONT = "Noto Sans Arabic"

QSS = f"""
* {{ font-family: '{FONT}', 'Segoe UI', 'Tahoma'; font-size: 10pt; color: {TEXT}; }}
QMainWindow, QWidget#Page, QScrollArea, QScrollArea > QWidget > QWidget {{ background: {BG}; }}
QWidget#Sidebar {{ background: {SIDEBAR}; }}
QLabel#AppTitle {{ color: white; font-size: 11pt; font-weight: bold; }}
QLabel#AppSub {{ color: #9fb0c8; font-size: 8.5pt; }}
QListWidget#Nav {{ background: transparent; border: none; outline: none; }}
QListWidget#Nav::item {{ color: #c9d3e3; padding: 9px 12px; border-radius: 8px; margin: 1px 8px; }}
QListWidget#Nav::item:hover {{ background: {SIDEBAR_HOVER}; color: white; }}
QListWidget#Nav::item:selected {{ background: {ACCENT}; color: white; }}
QWidget#TopBar {{ background: white; border-bottom: 1px solid {BORDER}; }}
QLabel#PageTitle {{ font-size: 15pt; font-weight: bold; color: {PRIMARY}; }}
QLabel#H2 {{ font-size: 11.5pt; font-weight: bold; color: {PRIMARY}; }}
QLabel#Muted {{ color: {MUTED}; }}
QFrame#Card {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 12px; }}
QFrame#StatCard {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 12px; }}
QLabel#StatValue {{ font-size: 21pt; font-weight: bold; }}
QLabel#StatLabel {{ color: {MUTED}; font-size: 9pt; }}
QGroupBox {{ background: white; border: 1px solid {BORDER}; border-radius: 10px; margin-top: 14px;
            padding: 12px 10px 10px 10px; font-weight: bold; color: {PRIMARY}; }}
QGroupBox::title {{ subcontrol-origin: margin; subcontrol-position: top right; right: 14px; padding: 0 6px;
                    background: {BG}; }}
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit {{
    background: white; border: 1px solid #c9d2df; border-radius: 6px; padding: 5px 7px;
    selection-background-color: {ACCENT}; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus {{ border: 1px solid {ACCENT}; }}
QLineEdit:read-only {{ background: #f1f4f8; color: #4a5566; }}
QPushButton {{ background: white; border: 1px solid #c3ccda; border-radius: 7px; padding: 6px 14px; }}
QPushButton:hover {{ background: #eef3fb; border-color: {ACCENT}; }}
QPushButton:pressed {{ background: #dfe8f7; }}
QPushButton:disabled {{ color: #a0a8b5; background: #f4f6f9; }}
QPushButton#Primary {{ background: {ACCENT}; color: white; border: 1px solid {ACCENT}; font-weight: bold; }}
QPushButton#Primary:hover {{ background: #2560c4; }}
QPushButton#Danger {{ color: {RED}; border-color: #e7b3b3; }}
QPushButton#Danger:hover {{ background: #fdeeee; }}
QPushButton#Link {{ border: none; color: {ACCENT}; background: transparent; padding: 2px 4px; }}
QToolButton {{ border: none; border-radius: 6px; padding: 4px; }}
QToolButton:hover {{ background: #e8eef8; }}
QTableWidget, QTableView, QTreeWidget, QListWidget {{ background: white; border: 1px solid {BORDER};
    border-radius: 8px; gridline-color: #e8ecf2; selection-background-color: #d6e4fb;
    selection-color: {TEXT}; alternate-background-color: #f7f9fc; }}
QHeaderView::section {{ background: #eef2f8; color: {PRIMARY}; font-weight: bold; padding: 6px;
    border: none; border-left: 1px solid #dde3ec; border-bottom: 1px solid #dde3ec; }}
QTabWidget::pane {{ border: 1px solid {BORDER}; border-radius: 8px; background: white; top: -1px; }}
QTabBar::tab {{ background: #e9eef5; padding: 7px 14px; margin-left: 2px; border-top-left-radius: 7px;
    border-top-right-radius: 7px; color: #4a5566; }}
QTabBar::tab:selected {{ background: white; color: {PRIMARY}; font-weight: bold; }}
QProgressBar {{ border: none; border-radius: 5px; background: #e6ebf2; height: 10px; text-align: center; }}
QProgressBar::chunk {{ border-radius: 5px; background: {ACCENT}; }}
QStatusBar {{ background: white; border-top: 1px solid {BORDER}; }}
QScrollBar:vertical {{ width: 10px; background: transparent; }}
QScrollBar::handle:vertical {{ background: #c5cedb; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QToolTip {{ background: {SIDEBAR}; color: white; border: none; padding: 5px; }}
"""
