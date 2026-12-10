
APP_STYLE = """
QWidget {
    background-color: #0B1220;
    color: #E5EDF8;
    font-family: "Segoe UI";
    font-size: 14px;
}

QMainWindow {
    background-color: #0B1220;
}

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

QPushButton#Navigation {
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 10px;
    color: #9CAFC7;
    text-align: left;
    padding: 13px 14px;
    font-size: 14px;
    font-weight: 600;
}

QPushButton#Navigation:hover {
    background-color: #172A40;
    color: #F2F7FF;
    border: 1px solid #203B57;
}

QPushButton#ActiveNavigation {
    background-color: #173653;
    border: 1px solid #285B80;
    border-radius: 10px;
    color: #70D1FF;
    text-align: left;
    padding: 13px 14px;
    font-size: 14px;
    font-weight: 700;
}

QFrame#GmailStatusPanel {
    background-color: #14243A;
    border: 1px solid #263E59;
    border-radius: 12px;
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

QPushButton {
    background-color: #192A40;
    border: 1px solid #29415D;
    border-radius: 9px;
    padding: 10px 15px;
    color: #EAF2FF;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #243D5B;
}

QPushButton#PrimaryButton {
    background-color: #147FC0;
    color: white;
    border: 1px solid #2498D7;
}

QPushButton#PrimaryButton:hover {
    background-color: #2299DE;
}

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

QScrollBar::add-line:horizontal,
QScrollBar::sub-line:horizontal {
    width: 0;
    border: none;
}

QFrame#DashboardHeader {
    background-color: #12243A;
    border: 1px solid #29445F;
    border-radius: 17px;
}
"""
