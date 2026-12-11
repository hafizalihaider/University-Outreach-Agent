
from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QFrame,
    QLabel,
    QPushButton,
    QStackedWidget,
)

from gui.dashboard import Dashboard, DashboardHeader
from gui.universities import UniversitiesPage
from gui.email_template import EmailTemplatePage
from gui.bulk_email import BulkEmail
from gui.gmail_connection import GmailConnectionPage
from gui.gmail_drafts import GmailDraftsPage
from gui.activity_history import ActivityHistoryPage

from gui.styles import APP_STYLE
from gui.icons import IconWidget, make_icon

from services.activity_logger import ActivityLogger


class MainWindow(QMainWindow):

    PAGE_INFO = {
        0: (
            "Dashboard Overview",
            "Monitor institutional outreach, email activity, "
            "and application outcomes.",
            "UNIVERSITY OUTREACH COMMAND CENTER",
        ),
        1: (
            "Universities",
            "Manage institutions, contact details, and outreach progress.",
            "UNIVERSITY DIRECTORY",
        ),
        2: (
            "Email Template",
            "Create and manage reusable personalized outreach messages.",
            "EMAIL PERSONALIZATION",
        ),
        3: (
            "Bulk Email",
            "Generate separate university-specific outreach drafts "
            "using local AI, then review and approve each message.",
            "LOCAL AI OUTREACH GENERATION",
        ),
        4: (
            "Gmail Connection",
            "Authorize and manage the Google account used for Gmail drafts.",
            "GOOGLE ACCOUNT AUTHORIZATION",
        ),
        5: (
            "Gmail Drafts",
            "Review, search, and manage drafts stored in your Gmail account.",
            "GMAIL DRAFT MANAGEMENT",
        ),
        6: (
            "Activity History",
            "Review application events, Gmail operations, and AI workflows.",
            "APPLICATION ACTIVITY LOG",
        ),
    }

    NAVIGATION_ITEMS = [
        ("dashboard", "Dashboard"),
        ("university", "Universities"),
        ("mail", "Email Template"),
        ("mail", "Bulk Email"),
        ("mail", "Gmail Connection"),
        ("send", "Gmail Drafts"),
        ("history", "Activity History"),
    ]

    def __init__(self, database):
        super().__init__()

        self.database = database
        self.activity_logger = ActivityLogger(database)

        self.navigation_buttons = []

        self.gmail_status_icon = None
        self.gmail_status_label = None

        self.navigation_icons = [
            icon_name for icon_name, _ in self.NAVIGATION_ITEMS
        ]

        self.setWindowTitle("University Outreach Agent")
        self.resize(1500, 940)
        self.setMinimumSize(1180, 740)
        self.setStyleSheet(APP_STYLE)

        self.build_ui()

    # ---------------------------------------------------------
    # MAIN UI
    # ---------------------------------------------------------

    def build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        sidebar = self._build_sidebar()

        content_area = QWidget()

        content_layout = QVBoxLayout(content_area)
        content_layout.setContentsMargins(25, 17, 25, 22)
        content_layout.setSpacing(16)

        self.header_panel = DashboardHeader()
        content_layout.addWidget(self.header_panel)

        self.pages = QStackedWidget()
        self.pages.setContentsMargins(0, 0, 0, 0)

        self._initialize_pages()

        content_layout.addWidget(self.pages, 1)

        main_layout.addWidget(sidebar)
        main_layout.addWidget(content_area, 1)

    # ---------------------------------------------------------
    # PAGE INITIALIZATION
    # ---------------------------------------------------------

    def _initialize_pages(self):

        self.dashboard = Dashboard(self.database)

        self.universities_page = UniversitiesPage(
            self.database
        )

        self.email_template_page = EmailTemplatePage(
            self.database
        )

        self.bulk_email_page = BulkEmail(
            self.database
        )

        self.gmail_connection_page = GmailConnectionPage(
            self.database
        )

        self.gmail_drafts_page = GmailDraftsPage(
            self.database
        )

        self.activity_history_page = ActivityHistoryPage(
            self.database,
            self.activity_logger,
        )

        self.content_pages = {
            0: self.dashboard,
            1: self.universities_page,
            2: self.email_template_page,
            3: self.bulk_email_page,
            4: self.gmail_connection_page,
            5: self.gmail_drafts_page,
            6: self.activity_history_page,
        }

        for page in self.content_pages.values():
            self.pages.addWidget(page)

        self._connect_page_signals()

    # ---------------------------------------------------------
    # PAGE SIGNALS
    # ---------------------------------------------------------

    def _connect_page_signals(self):

        self.universities_page.records_changed.connect(
            self._on_university_data_changed
        )

        self.gmail_connection_page.status_changed.connect(
            self._update_gmail_sidebar
        )

        self.gmail_drafts_page.activity_requested.connect(
            self._record_page_activity
        )

    # ---------------------------------------------------------
    # SIDEBAR
    # ---------------------------------------------------------

    def _build_sidebar(self):

        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(258)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(17, 25, 17, 20)
        layout.setSpacing(9)

        # BRAND

        brand = QFrame()
        brand.setObjectName("SidebarBrand")

        brand_layout = QHBoxLayout(brand)
        brand_layout.setContentsMargins(5, 0, 5, 0)
        brand_layout.setSpacing(12)

        logo = QFrame()
        logo.setObjectName("LogoIcon")
        logo.setFixedSize(49, 49)

        logo_layout = QVBoxLayout(logo)
        logo_layout.setContentsMargins(0, 0, 0, 0)
        logo_layout.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        logo_icon = IconWidget(
            "outreach",
            "#66D2FF",
            30,
        )

        logo_layout.addWidget(
            logo_icon,
            0,
            Qt.AlignmentFlag.AlignCenter,
        )

        brand_text = QVBoxLayout()
        brand_text.setSpacing(3)

        brand_title = QLabel("OUTREACH")
        brand_title.setObjectName("BrandTitle")

        brand_subtitle = QLabel("UNIVERSITY AGENT")
        brand_subtitle.setObjectName("BrandSubtitle")

        brand_text.addWidget(brand_title)
        brand_text.addWidget(brand_subtitle)

        brand_layout.addWidget(logo)
        brand_layout.addLayout(brand_text, 1)

        layout.addWidget(brand)
        layout.addSpacing(30)

        # NAVIGATION SECTION

        section = QLabel("WORKSPACE")
        section.setObjectName("SidebarSection")

        layout.addWidget(section)
        layout.addSpacing(5)

        for index, (icon_name, name) in enumerate(
            self.NAVIGATION_ITEMS
        ):

            button = QPushButton(name)

            button.setObjectName(
                "ActiveNavigation"
                if index == 0
                else "Navigation"
            )

            icon_color = (
                "#70D1FF"
                if index == 0
                else "#9CAFC7"
            )

            button.setIcon(
                make_icon(
                    icon_name,
                    icon_color,
                    24,
                )
            )

            button.setIconSize(QSize(22, 22))

            button.setCursor(
                Qt.CursorShape.PointingHandCursor
            )

            button.setMinimumHeight(49)
            button.setCheckable(True)
            button.setChecked(index == 0)

            button.clicked.connect(
                lambda checked=False, page=index:
                self.navigate_to(page)
            )

            layout.addWidget(button)
            self.navigation_buttons.append(button)

        layout.addStretch()

        # GMAIL CONNECTION STATUS

        gmail_panel = QFrame()
        gmail_panel.setObjectName("GmailStatusPanel")

        gmail_layout = QVBoxLayout(gmail_panel)
        gmail_layout.setContentsMargins(14, 14, 14, 14)
        gmail_layout.setSpacing(7)

        gmail_heading = QHBoxLayout()

        self.gmail_status_icon = QLabel("●")

        self.gmail_status_icon.setStyleSheet("""
            color: #FFB45B;
            font-size: 12px;
            background: transparent;
        """)

        gmail_title = QLabel("GMAIL CONNECTION")
        gmail_title.setObjectName("GmailStatusTitle")

        gmail_heading.addWidget(self.gmail_status_icon)
        gmail_heading.addWidget(gmail_title)
        gmail_heading.addStretch()

        self.gmail_status_label = QLabel(
            "Checking connection..."
        )

        self.gmail_status_label.setObjectName(
            "GmailStatusDescription"
        )

        self.gmail_status_label.setWordWrap(True)

        manage_button = QPushButton(
            "Manage Connection"
        )

        manage_button.setMinimumHeight(31)

        manage_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        manage_button.clicked.connect(
            lambda: self.navigate_to(4)
        )

        gmail_layout.addLayout(gmail_heading)
        gmail_layout.addWidget(self.gmail_status_label)
        gmail_layout.addWidget(manage_button)

        layout.addWidget(gmail_panel)

        # FOOTER

        footer = QLabel(
            "UNIVERSITY OUTREACH AGENT  •  v1.0"
        )

        footer.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        footer.setStyleSheet("""
            color: #60758F;
            font-size: 9px;
            font-weight: 700;
            padding-top: 12px;
            background: transparent;
        """)

        layout.addWidget(footer)

        return sidebar

    # ---------------------------------------------------------
    # NAVIGATION
    # ---------------------------------------------------------

    def navigate_to(self, page_index):

        if not isinstance(page_index, int):
            return

        if page_index < 0 or page_index >= self.pages.count():
            return

        self.pages.setCurrentIndex(page_index)

        self._update_navigation_buttons(page_index)

        self.header_panel.set_page_info(
            *self.PAGE_INFO[page_index]
        )

        self._refresh_page(page_index)

    def _update_navigation_buttons(self, active_index):

        for index, button in enumerate(
            self.navigation_buttons
        ):

            is_active = index == active_index

            button.setChecked(is_active)

            button.setObjectName(
                "ActiveNavigation"
                if is_active
                else "Navigation"
            )

            icon_color = (
                "#70D1FF"
                if is_active
                else "#9CAFC7"
            )

            button.setIcon(
                make_icon(
                    self.navigation_icons[index],
                    icon_color,
                    24,
                )
            )

            button.style().unpolish(button)
            button.style().polish(button)
            button.update()

    def _refresh_page(self, page_index):

        page = self.content_pages.get(page_index)

        if page is None:
            return

        refresh_method = getattr(
            page,
            "refresh",
            None,
        )

        if callable(refresh_method):
            try:
                refresh_method()

            except Exception as error:
                print(
                    f"Page refresh failed "
                    f"(page {page_index}): {error}"
                )

    # ---------------------------------------------------------
    # GMAIL STATUS
    # ---------------------------------------------------------

    def _update_gmail_sidebar(self, connected, email):

        if connected:

            self.gmail_status_icon.setStyleSheet("""
                color: #63D7A7;
                font-size: 12px;
                background: transparent;
            """)

            self.gmail_status_label.setText(
                email or "Connected"
            )

        else:

            self.gmail_status_icon.setStyleSheet("""
                color: #FFB45B;
                font-size: 12px;
                background: transparent;
            """)

            self.gmail_status_label.setText(
                "Not connected"
            )

    # ---------------------------------------------------------
    # ACTIVITY HISTORY
    # ---------------------------------------------------------

    def _record_page_activity(
        self,
        action,
        description,
        metadata=None,
    ):

        try:

            self.activity_logger.record(
                action=action,
                description=description,
                metadata=metadata or {},
            )

            self.activity_history_page.refresh()

        except Exception as error:

            print(
                f"Activity logging failed: {error}"
            )

    # ---------------------------------------------------------
    # UNIVERSITY DATA UPDATES
    # ---------------------------------------------------------

    def _on_university_data_changed(self):

        self.dashboard.refresh()

        if self.email_template_page:

            self.email_template_page._load_universities()
            self.email_template_page.update_preview()

        if self.bulk_email_page:
            self.bulk_email_page.load_universities()
