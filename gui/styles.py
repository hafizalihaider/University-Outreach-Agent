
APP_STYLE = """
/* =========================================================
   GLOBAL
   ========================================================= */

QWidget {
    background-color: #0B1220;
    color: #E5EDF8;
    font-family: "Segoe UI";
    font-size: 14px;
}

QMainWindow {
    background-color: #0B1220;
}

/* =========================================================
   SIDEBAR
   ========================================================= */

QFrame#Sidebar {
    background-color: #0D1829;
    border: none;
}

QFrame#SidebarBrand {
    background-color: transparent;
    border: none;
}

QFrame#LogoIcon {
    background-color: #153B59;
    border: 1px solid #24618A;
    border-radius: 13px;
}

QLabel#LogoGlyph {
    color: #66D2FF;
    font-size: 27px;
    font-weight: 800;
    background: transparent;
}

QLabel#BrandTitle {
    color: #F3F8FF;
    font-size: 19px;
    font-weight: 800;
    background: transparent;
}

QLabel#BrandSubtitle {
    color: #8299B5;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 2px;
    background: transparent;
}

QLabel#SidebarSection {
    color: #657D9A;
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 1.5px;
    padding-left: 12px;
    background: transparent;
}

QLabel#SidebarFooter {
    color: #60758F;
    font-size: 9px;
    font-weight: 700;
    padding-top: 12px;
    background: transparent;
}

/* =========================================================
   NAVIGATION BUTTONS
   ========================================================= */

QPushButton#Navigation,
QPushButton#ActiveNavigation {
    min-height: 23px;
    border-radius: 10px;
    text-align: left;
    padding: 12px 14px;
    font-size: 14px;
}

QPushButton#Navigation {
    background-color: transparent;
    border: 1px solid transparent;
    color: #9CAFC7;
    font-weight: 600;
}

QPushButton#Navigation:hover {
    background-color: #172A40;
    color: #F2F7FF;
    border: 1px solid #203B57;
}

QPushButton#Navigation:pressed {
    background-color: #1C334D;
}

QPushButton#ActiveNavigation {
    background-color: #173653;
    border: 1px solid #285B80;
    color: #70D1FF;
    font-weight: 700;
}

QPushButton#ActiveNavigation:hover {
    background-color: #1B4162;
    border-color: #34739D;
}

QPushButton#ActiveNavigation:pressed {
    background-color: #214B6D;
}

/* =========================================================
   GMAIL STATUS PANEL
   ========================================================= */

QFrame#GmailStatusPanel {
    background-color: #14243A;
    border: 1px solid #263E59;
    border-radius: 12px;
}

QLabel#GmailStatusIndicator {
    background: transparent;
    font-size: 12px;
}

QLabel#GmailStatusTitle {
    color: #E7F0FC;
    font-size: 13px;
    font-weight: 700;
    background: transparent;
}

QLabel#GmailStatusDescription {
    color: #A2B4CA;
    font-size: 11px;
    background: transparent;
}

/* =========================================================
   SHARED BUTTON SYSTEM
   Default QPushButton = secondary action.
   ========================================================= */

QPushButton {
    background-color: #192A40;
    border: 1px solid #29415D;
    border-radius: 9px;
    padding: 9px 15px;
    min-height: 20px;
    color: #EAF2FF;
    font-size: 13px;
    font-weight: 650;
    spacing: 8px;
}

QPushButton:hover {
    background-color: #243D5B;
    border-color: #3A5D80;
}

QPushButton:pressed {
    background-color: #12243A;
    border-color: #315779;
    padding-top: 10px;
    padding-bottom: 8px;
}

QPushButton:focus {
    border: 1px solid #59BCEB;
}

QPushButton:disabled {
    background-color: #141F2E;
    border: 1px solid #263447;
    color: #60738A;
}

/* Primary action: save, generate, import, export confirmation. */

QPushButton#PrimaryButton {
    background-color: #147FC0;
    color: #FFFFFF;
    border: 1px solid #2498D7;
    font-weight: 700;
}

QPushButton#PrimaryButton:hover {
    background-color: #2299DE;
    border-color: #55B8EA;
}

QPushButton#PrimaryButton:pressed {
    background-color: #0F669D;
}

QPushButton#PrimaryButton:disabled {
    background-color: #24445D;
    border-color: #34536B;
    color: #8199AE;
}

/* Secondary action: refresh, cancel, manage, ordinary controls. */

QPushButton#SecondaryButton {
    background-color: #192A40;
    color: #DCE8F7;
    border: 1px solid #29415D;
}

QPushButton#SecondaryButton:hover {
    background-color: #243D5B;
    border-color: #3A5D80;
}

/* Destructive action: delete, remove, discard. */

QPushButton#DangerButton {
    background-color: #40202C;
    color: #FF9BA9;
    border: 1px solid #743747;
    font-weight: 700;
}

QPushButton#DangerButton:hover {
    background-color: #592635;
    border-color: #A64A60;
    color: #FFD5DB;
}

QPushButton#DangerButton:pressed {
    background-color: #321923;
}

QPushButton#DangerButton:disabled {
    background-color: #281D27;
    border-color: #49313D;
    color: #80616C;
}

/* Compact icon-only action buttons. */

QPushButton#IconButton {
    background-color: #17283D;
    border: 1px solid #2A425D;
    border-radius: 8px;
    padding: 5px;
    min-width: 28px;
    min-height: 28px;
    max-width: 38px;
    max-height: 38px;
}

QPushButton#IconButton:hover {
    background-color: #25415F;
    border-color: #4A7195;
}

QPushButton#IconButton:pressed {
    background-color: #122238;
}

QPushButton#IconButton:disabled {
    background-color: #141F2E;
    border-color: #263447;
}

/* =========================================================
   PAGE HEADERS AND TEXT
   ========================================================= */

QLabel#PageTitle {
    color: #F5F8FF;
    font-size: 32px;
    font-weight: 800;
    background: transparent;
}

QLabel#Subtitle {
    color: #9FB1C9;
    font-size: 14px;
    background: transparent;
}

QLabel#SectionTitle {
    color: #EDF5FF;
    font-size: 17px;
    font-weight: 750;
    background: transparent;
}

QLabel#SectionDescription {
    color: #8FA4BE;
    font-size: 12px;
    background: transparent;
}

QLabel#MetricTitle {
    color: #A8BAD0;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.5px;
    background: transparent;
}

QLabel#MetricValue {
    color: #FFFFFF;
    font-size: 40px;
    font-weight: 800;
    background: transparent;
}

QLabel#StatusName {
    color: #C6D3E3;
    font-size: 12px;
    font-weight: 600;
    background: transparent;
}

QLabel#StatusCount {
    color: #F3F7FF;
    font-size: 13px;
    font-weight: 800;
    background: transparent;
}

QLabel#DateLabel {
    color: #A9BCD3;
    font-size: 12px;
    font-weight: 600;
    background: transparent;
}

/* =========================================================
   PANELS AND CARDS
   ========================================================= */

QFrame#Panel {
    background-color: #121F32;
    border: 1px solid #1D3048;
    border-radius: 16px;
}

QFrame#MetricCard {
    background-color: #121F32;
    border: 1px solid #203650;
    border-radius: 16px;
}

QFrame#MetricIcon {
    border: none;
    border-radius: 12px;
}

QLabel#MetricIconLabel {
    background: transparent;
    font-size: 23px;
    font-weight: 800;
}

/* =========================================================
   TABLES
   ========================================================= */

QTableWidget {
    background-color: transparent;
    alternate-background-color: #16263A;
    border: none;
    gridline-color: transparent;
    selection-background-color: #203F5D;
    selection-color: white;
    outline: none;
    font-size: 12px;
}

QTableWidget::item {
    border: none;
    padding: 10px 8px;
    color: #D5E0EE;
}

QTableWidget::item:selected {
    background-color: #203F5D;
    color: #FFFFFF;
}

QHeaderView {
    background-color: transparent;
    border: none;
}

QHeaderView::section {
    background-color: #192B42;
    color: #AFC2D9;
    border: none;
    padding: 13px 9px;
    font-size: 11px;
    font-weight: 800;
}

QTableCornerButton::section {
    background-color: #192B42;
    border: none;
}

/* =========================================================
   INPUTS
   ========================================================= */

QLineEdit,
QComboBox,
QDateEdit,
QSpinBox,
QDoubleSpinBox,
QTimeEdit {
    background-color: #111F31;
    color: #E5EDF8;
    border: 1px solid #2A405B;
    border-radius: 8px;
    padding: 8px 10px;
    selection-background-color: #24618A;
    selection-color: #FFFFFF;
}

QLineEdit:hover,
QComboBox:hover,
QDateEdit:hover,
QSpinBox:hover,
QDoubleSpinBox:hover,
QTimeEdit:hover {
    border-color: #3C6387;
}

QLineEdit:focus,
QComboBox:focus,
QDateEdit:focus,
QSpinBox:focus,
QDoubleSpinBox:focus,
QTimeEdit:focus {
    border: 1px solid #48A9DB;
}

QLineEdit:disabled,
QComboBox:disabled,
QDateEdit:disabled,
QSpinBox:disabled,
QDoubleSpinBox:disabled,
QTimeEdit:disabled {
    color: #71839A;
    background-color: #101A28;
    border-color: #263447;
}

QComboBox QAbstractItemView {
    background-color: #14243A;
    color: #E5EDF8;
    border: 1px solid #2A405B;
    selection-background-color: #244B6D;
    outline: none;
}

/* =========================================================
   SCROLLBARS
   ========================================================= */

QScrollBar:vertical {
    background: transparent;
    width: 7px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background: #405A78;
    border-radius: 3px;
    min-height: 25px;
}

QScrollBar::handle:vertical:hover {
    background: #58799D;
}

QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical {
    height: 0;
    border: none;
}

QScrollBar::add-page:vertical,
QScrollBar::sub-page:vertical {
    background: transparent;
}

QScrollBar:horizontal {
    background: transparent;
    height: 7px;
}

QScrollBar::handle:horizontal {
    background: #405A78;
    border-radius: 3px;
}

QScrollBar::handle:horizontal:hover {
    background: #58799D;
}

QScrollBar::add-line:horizontal,
QScrollBar::sub-line:horizontal {
    width: 0;
    border: none;
}

/* =========================================================
   DASHBOARD HEADER
   ========================================================= */

QFrame#DashboardHeader {
    background-color: #12243A;
    border: 1px solid #29445F;
    border-radius: 17px;
}
"""
