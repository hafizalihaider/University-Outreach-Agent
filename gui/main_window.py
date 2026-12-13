
from datetime import datetime

from PySide6.QtCore import Qt, QSize, QTimer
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
from PySide6.QtGui import QIcon

from gui.dashboard import Dashboard, DashboardHeader
from gui.draft_emails import GmailDraftsPage
from gui.sent_emails import SentEmailsPage
from gui.incoming_emails import IncomingEmailsPage
from gui.universities import UniversitiesPage
from gui.email_template import EmailTemplatePage
from gui.bulk_email import BulkEmail
from gui.gmail_connection import GmailConnectionPage
from gui.activity_history import ActivityHistoryPage
from gui.styles import APP_STYLE
from gui.icons import IconWidget, make_icon

from services.activity_logger import ActivityLogger
from services.gmail_worker import GmailWorker


class MainWindow(QMainWindow):

    PAGE_INFO = {
        0: (
            "Dashboard Overview",
            "Monitor institutional outreach, email activity, "
            "and application outcomes.",
            "UNIVERSITY OUTREACH COMMAND CENTER",
        ),
        1: (
            "Drafts Emails",
            "Review, search, and manage drafts stored in Gmail.",
            "GMAIL DRAFT MANAGEMENT",
        ),
        2: (
            "Sent Emails",
            "Review emails successfully sent to universities "
            "and inspect their complete message history.",
            "SENT EMAIL RECORDS",
        ),
        3: (
            "Incoming Emails",
            "Review incoming university emails and replies, "
            "and respond within existing Gmail conversations.",
            "UNIVERSITY INCOMING CORRESPONDENCE",
        ),
        4: (
            "Universities",
            "Manage institutions, contact details, and outreach progress.",
            "UNIVERSITY DIRECTORY",
        ),
        5: (
            "Email Template",
            "Create and manage reusable personalized outreach messages.",
            "EMAIL PERSONALIZATION",
        ),
        6: (
            "Bulk Email",
            "Generate separate university-specific outreach drafts "
            "using local AI, then review each message.",
            "LOCAL AI OUTREACH GENERATION",
        ),
        7: (
            "Gmail Connection",
            "Authorize and manage the Google account used for Gmail.",
            "GOOGLE ACCOUNT AUTHORIZATION",
        ),
        8: (
            "Activity History",
            "Review application events, Gmail operations, "
            "and AI workflows.",
            "APPLICATION ACTIVITY LOG",
        ),
    }

    NAVIGATION_ITEMS = [
        ("dashboard", "Dashboard", 0, None),
        ("mail", "Drafts Emails", 1, "drafts"),
        ("send", "Sent Emails", 2, "sent"),
        ("mail", "Incoming Emails", 3, "incoming"),
        ("university", "Universities", 4, None),
        ("mail", "Email Template", 5, None),
        ("send", "Bulk Email", 6, None),
        ("outreach", "Gmail Connection", 7, None),
        ("history", "Activity History", 8, None),
    ]

    NAV_BUTTON_HEIGHT = 49
    NAV_ICON_SIZE = QSize(22, 22)

    GMAIL_SYNC_INTERVAL_MS = 10 * 60 * 1000

    def __init__(self, database):
        super().__init__()

        self.database = database
        self.activity_logger = ActivityLogger(database)

        self.navigation_buttons = []
        self.navigation_icons = []
        self.navigation_targets = []
        self.navigation_badge_keys = []
        self.navigation_custom_labels = {}

        self.gmail_status_icon = None
        self.gmail_status_label = None

        self.gmail_count_worker = None
        self.gmail_count_refresh_pending = False

        self.gmail_sync_worker = None
        self.gmail_sync_refresh_pending = False
        self.gmail_sync_pending_reason = None

        self.last_gmail_sync_at = None

        self.correspondence_count_labels = {}
        self.gmail_drafts_count_label = None

        self.gmail_sync_timer = QTimer(self)
        self.gmail_sync_timer.setInterval(
            self.GMAIL_SYNC_INTERVAL_MS
        )
        self.gmail_sync_timer.timeout.connect(
            lambda: self._start_university_message_sync("scheduled")
        )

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

        self._refresh_correspondence_counts()

    # ---------------------------------------------------------
    # PAGE INITIALIZATION
    # ---------------------------------------------------------

    def _initialize_pages(self):
        self.dashboard = Dashboard(self.database)

        self.gmail_drafts_page = GmailDraftsPage(
            self.database
        )

        self.sent_emails_page = SentEmailsPage(
            self.database
        )

        self.incoming_emails_page = IncomingEmailsPage(
            self.database
        )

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

        self.activity_history_page = ActivityHistoryPage(
            self.database,
            self.activity_logger,
        )

        self.content_pages = {
            0: self.dashboard,
            1: self.gmail_drafts_page,
            2: self.sent_emails_page,
            3: self.incoming_emails_page,
            4: self.universities_page,
            5: self.email_template_page,
            6: self.bulk_email_page,
            7: self.gmail_connection_page,
            8: self.activity_history_page,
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

        # Bulk Email completion signal.
        self.bulk_email_page.drafts_created.connect(
            self._on_bulk_drafts_created
        )

    # ---------------------------------------------------------
    # NAVIGATION BUTTON STYLING
    # ---------------------------------------------------------

    def _navigation_button_style(self, active=False):
        if active:
            background = "#173653"
            border = "#285B80"
            text = "#70D1FF"
            weight = "700"
        else:
            background = "transparent"
            border = "transparent"
            text = "#9CAFC7"
            weight = "600"

        return f"""
            QPushButton {{
                background-color: {background};
                color: {text};
                border: 1px solid {border};
                border-radius: 9px;
                text-align: left;
                padding: 0px 14px;
                min-height: 49px;
                max-height: 49px;
                font-size: 14px;
                font-weight: {weight};
                spacing: 12px;
            }}

            QPushButton:hover {{
                background-color: #1B4162;
                border: 1px solid #34739D;
                color: #70D1FF;
            }}

            QPushButton:checked {{
                background-color: #173653;
                border: 1px solid #285B80;
                color: #70D1FF;
                font-weight: 700;
            }}

            QPushButton:focus {{
                outline: none;
            }}

            QPushButton:pressed {{
                background-color: #214B6D;
                border: 1px solid #4385B0;
            }}

            QPushButton:disabled {{
                background-color: transparent;
                color: #607187;
                border: 1px solid transparent;
            }}
        """

    def _apply_navigation_style(self, button, active=False):
        button.setStyleSheet(
            self._navigation_button_style(active)
        )
        button.style().unpolish(button)
        button.style().polish(button)
        button.update()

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
        logo_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        logo_icon = IconWidget("outreach", "#66D2FF", 30)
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

        section = QLabel("WORKSPACE")
        section.setObjectName("SidebarSection")

        layout.addWidget(section)
        layout.addSpacing(5)

        for icon_name, name, page_index, badge_key in (
            self.NAVIGATION_ITEMS
        ):
            button = QPushButton()
            button.setObjectName("Navigation")
            button.setCursor(
                Qt.CursorShape.PointingHandCursor
            )
            button.setMinimumHeight(self.NAV_BUTTON_HEIGHT)
            button.setMaximumHeight(self.NAV_BUTTON_HEIGHT)
            button.setCheckable(True)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)

            active = page_index == 0
            button.setChecked(active)

            self._apply_navigation_style(button, active)

            button.clicked.connect(
                lambda checked=False, target=page_index:
                self.navigate_to(target)
            )

            self.navigation_buttons.append(button)
            self.navigation_icons.append(icon_name)
            self.navigation_targets.append(page_index)
            self.navigation_badge_keys.append(badge_key)

            if badge_key is not None:
                self._build_badged_navigation_button(
                    button,
                    icon_name,
                    name,
                    badge_key,
                    active,
                )
            else:
                button.setText(name)
                button.setIcon(
                    make_icon(
                        icon_name,
                        "#70D1FF" if active else "#9CAFC7",
                        24,
                    )
                )
                button.setIconSize(self.NAV_ICON_SIZE)

            layout.addWidget(button)

        layout.addStretch()

        gmail_panel = QFrame()
        gmail_panel.setObjectName("GmailStatusPanel")

        gmail_layout = QVBoxLayout(gmail_panel)
        gmail_layout.setContentsMargins(14, 14, 14, 14)
        gmail_layout.setSpacing(7)

        gmail_heading = QHBoxLayout()

        self.gmail_status_icon = QLabel("●")
        self.gmail_status_icon.setObjectName(
            "GmailStatusIndicator"
        )
        self.gmail_status_icon.setStyleSheet(
            "color: #FFB45B; font-size: 12px;"
        )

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

        manage_button = QPushButton("Manage Connection")
        manage_button.setObjectName("SecondaryButton")
        manage_button.setIcon(
            make_icon("mail", "#9FC9E8", 18)
        )
        manage_button.setIconSize(QSize(17, 17))
        manage_button.setMinimumHeight(36)
        manage_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        manage_button.clicked.connect(
            lambda: self.navigate_to(7)
        )

        gmail_layout.addLayout(gmail_heading)
        gmail_layout.addWidget(self.gmail_status_label)
        gmail_layout.addWidget(manage_button)

        layout.addWidget(gmail_panel)

        footer = QLabel(
            "UNIVERSITY OUTREACH AGENT  •  v1.0"
        )
        footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        footer.setObjectName("SidebarFooter")

        layout.addWidget(footer)

        return sidebar

    def _build_badged_navigation_button(
        self,
        button,
        icon_name,
        name,
        badge_key,
        active,
    ):
        button.setIcon(QIcon())
        button.setText("")

        button_layout = QHBoxLayout(button)
        button_layout.setContentsMargins(14, 0, 10, 0)
        button_layout.setSpacing(10)

        icon_label = QLabel()
        icon_label.setFixedSize(self.NAV_ICON_SIZE)
        icon_label.setPixmap(
            make_icon(
                icon_name,
                "#70D1FF" if active else "#9CAFC7",
                24,
            ).pixmap(self.NAV_ICON_SIZE)
        )

        text_label = QLabel(name)
        text_label.setStyleSheet(f"""
            background: transparent;
            border: none;
            color: {"#70D1FF" if active else "#9CAFC7"};
            font-size: 14px;
            font-weight: {700 if active else 600};
        """)

        count_label = QLabel("—")
        count_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        count_label.setFixedSize(29, 29)
        count_label.setStyleSheet("""
            QLabel {
                background-color: #243449;
                color: #FFFFFF;
                border: 1px solid #6685A5;
                border-radius: 5px;
                font-size: 10px;
                font-weight: 700;
                padding: 0px;
            }
        """)

        button_layout.addWidget(icon_label)
        button_layout.addWidget(text_label, 1)
        button_layout.addWidget(count_label)

        if badge_key == "drafts":
            self.gmail_drafts_count_label = count_label
        else:
            self.correspondence_count_labels[badge_key] = count_label

        self.navigation_custom_labels[button] = {
            "icon": icon_label,
            "text": text_label,
            "icon_name": icon_name,
        }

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

        self._update_dashboard_sync_schedule()

        if page_index == 1:
            self._refresh_gmail_draft_count()

    def _update_navigation_buttons(self, active_page):
        for index, button in enumerate(self.navigation_buttons):
            is_active = (
                self.navigation_targets[index] == active_page
            )

            button.setChecked(is_active)
            self._apply_navigation_style(button, is_active)

            custom = self.navigation_custom_labels.get(button)

            if custom:
                icon_color = (
                    "#70D1FF" if is_active else "#9CAFC7"
                )

                custom["icon"].setPixmap(
                    make_icon(
                        custom["icon_name"],
                        icon_color,
                        24,
                    ).pixmap(self.NAV_ICON_SIZE)
                )

                custom["text"].setStyleSheet(f"""
                    background: transparent;
                    border: none;
                    color: {icon_color};
                    font-size: 14px;
                    font-weight: {700 if is_active else 600};
                """)

    # ---------------------------------------------------------
    # PAGE REFRESH
    # ---------------------------------------------------------

    def _refresh_page(self, page_index):
        page = self.content_pages.get(page_index)

        if page is None:
            return

        refresh_method = getattr(page, "refresh", None)

        if callable(refresh_method):
            try:
                refresh_method()
            except Exception as error:
                print(
                    f"Page refresh failed "
                    f"(page {page_index}): {error}"
                )

    def _refresh_correspondence_pages(self):
        for page in (
            self.sent_emails_page,
            self.incoming_emails_page,
        ):
            refresh_method = getattr(page, "refresh", None)

            if callable(refresh_method):
                try:
                    refresh_method()
                except Exception as error:
                    print(
                        f"Correspondence page refresh failed: {error}"
                    )

    # ---------------------------------------------------------
    # CORRESPONDENCE COUNTS
    # ---------------------------------------------------------

    def _refresh_correspondence_counts(self):
        """Read stored incoming and sent message totals."""
        try:
            with self.database.connect() as connection:
                rows = connection.execute("""
                    SELECT direction, COUNT(*) AS total
                    FROM gmail_messages
                    WHERE direction IN ('incoming', 'sent')
                    GROUP BY direction
                """).fetchall()

            counts = {
                "incoming": 0,
                "sent": 0,
            }

            for row in rows:
                counts[row["direction"]] = row["total"]

            for direction, label in (
                self.correspondence_count_labels.items()
            ):
                count = counts.get(direction, 0)
                label.setText(str(count))
                label.setToolTip(
                    f"{count} stored {direction} email(s)"
                )

        except Exception as error:
            print(
                f"Correspondence count refresh failed: {error}"
            )

            for label in self.correspondence_count_labels.values():
                label.setText("!")

    # ---------------------------------------------------------
    # GMAIL CONNECTION STATUS
    # ---------------------------------------------------------

    def _update_gmail_sidebar(self, connected, email):
        if connected:
            self.gmail_status_icon.setStyleSheet(
                "color: #63D7A7; font-size: 12px;"
            )

            self.gmail_status_label.setText(
                email or "Connected"
            )

            self._refresh_gmail_draft_count()
            self._refresh_correspondence_counts()

            self._update_dashboard_sync_schedule()

        else:
            self.gmail_sync_timer.stop()
            self.gmail_sync_refresh_pending = False
            self.gmail_sync_pending_reason = None

            self.gmail_status_icon.setStyleSheet(
                "color: #FFB45B; font-size: 12px;"
            )

            self.gmail_status_label.setText("Not connected")

            self.gmail_count_refresh_pending = False
            self._set_gmail_draft_count("—")

    # ---------------------------------------------------------
    # UNIVERSITY MESSAGE SYNCHRONIZATION
    # ---------------------------------------------------------

    def _update_dashboard_sync_schedule(self):
        """Run Gmail synchronization only while Dashboard is visible."""
        dashboard_visible = (
            self.pages.currentIndex() == 0
            and self.gmail_connection_page.connected
        )

        if not dashboard_visible:
            self.gmail_sync_timer.stop()
            return

        if not self.gmail_sync_timer.isActive():
            self.gmail_sync_timer.start()

        self._start_university_message_sync("dashboard opened")

    def _start_university_message_sync(
        self,
        trigger="scheduled",
    ):
        if not self.gmail_connection_page.connected:
            return

        if self.pages.currentIndex() != 0:
            return

        if (
            self.gmail_sync_worker is not None
            and self.gmail_sync_worker.isRunning()
        ):
            if trigger != "scheduled":
                self.gmail_sync_refresh_pending = True
                self.gmail_sync_pending_reason = trigger
            return

        self.gmail_connection_page.diagnostic_label.setText(
            f"Synchronizing university emails ({trigger})..."
        )

        worker = GmailWorker(
            operation="sync_university_messages",
            arguments={"max_results_per_query": 500},
            parent=self,
        )

        self.gmail_sync_worker = worker

        worker.operation_succeeded.connect(
            self._on_university_sync_succeeded
        )
        worker.operation_failed.connect(
            self._on_university_sync_failed
        )
        worker.finished.connect(
            self._on_university_sync_finished
        )

        worker.start()

    def _get_stored_message_count(self):
        with self.database.connect() as connection:
            return connection.execute(
                "SELECT COUNT(*) FROM gmail_messages"
            ).fetchone()[0]

    def _get_stored_association_count(self):
        with self.database.connect() as connection:
            return connection.execute(
                "SELECT COUNT(*) FROM gmail_message_universities"
            ).fetchone()[0]

    def _get_classification_counts(self):
        with self.database.connect() as connection:
            rows = connection.execute("""
                SELECT
                    direction,
                    COUNT(*) AS total,
                    SUM(
                        CASE WHEN ai_category IS NOT NULL
                        THEN 1 ELSE 0 END
                    ) AS ai_classified,
                    SUM(
                        CASE WHEN manual_category IS NOT NULL
                        THEN 1 ELSE 0 END
                    ) AS manually_classified,
                    SUM(
                        CASE WHEN ai_category IS NULL
                          AND manual_category IS NULL
                        THEN 1 ELSE 0 END
                    ) AS pending
                FROM gmail_messages
                GROUP BY direction
            """).fetchall()

        result = {
            direction: {
                "total": 0,
                "ai": 0,
                "manual": 0,
                "pending": 0,
            }
            for direction in ("incoming", "sent", "draft")
        }

        for row in rows:
            result[row["direction"]] = {
                "total": row["total"] or 0,
                "ai": row["ai_classified"] or 0,
                "manual": row["manually_classified"] or 0,
                "pending": row["pending"] or 0,
            }

        return result

    def _on_university_sync_succeeded(self, operation, result):
        if operation != "sync_university_messages":
            return

        if not self.gmail_connection_page.connected:
            return

        if isinstance(result, dict):
            messages = result.get("messages", [])
            classification_summary = result.get(
                "classification", {}
            )
        elif isinstance(result, list):
            messages = result
            classification_summary = {}
        else:
            self.gmail_connection_page.diagnostic_label.setText(
                "Gmail synchronization returned an invalid result."
            )
            return

        if not isinstance(messages, list):
            self.gmail_connection_page.diagnostic_label.setText(
                "Gmail synchronization returned invalid message data."
            )
            return

        incoming = sum(
            1 for message in messages
            if message.get("direction") == "incoming"
        )

        sent = sum(
            1 for message in messages
            if message.get("direction") == "sent"
        )

        drafts = sum(
            1 for message in messages
            if message.get("direction") == "draft"
        )

        matched_universities = set()

        for message in messages:
            for university in message.get(
                "matched_universities", []
            ):
                university_id = university.get("id")
                university_email = university.get("email", "")

                identity = (
                    university_id
                    or university_email.lower().strip()
                )

                if identity:
                    matched_universities.add(identity)

        try:
            stored_messages = self._get_stored_message_count()
            stored_associations = (
                self._get_stored_association_count()
            )
            classifications = self._get_classification_counts()

        except Exception as error:
            self.gmail_connection_page.diagnostic_label.setText(
                "Gmail synchronization retrieved messages, "
                "but database verification failed: "
                f"{error}"
            )
            return

        self.last_gmail_sync_at = datetime.now().astimezone()

        sync_time = self.last_gmail_sync_at.strftime(
            "%d-%m-%Y %I:%M:%S %p"
        )

        incoming_stats = classifications["incoming"]
        sent_stats = classifications["sent"]
        draft_stats = classifications["draft"]

        ai_summary = (
            f"AI classified this sync: "
            f"{classification_summary.get('classified', 0)} | "
            f"Classification failures: "
            f"{classification_summary.get('failed', 0)}"
        )

        summary = (
            "University email synchronization completed. "
            f"Verified this sync: {len(messages)} | "
            f"Incoming: {incoming} | "
            f"Sent: {sent} | "
            f"Drafts: {drafts} | "
            f"Matched universities: {len(matched_universities)} | "
            f"Messages stored: {stored_messages} | "
            f"University associations: {stored_associations} | "
            f"AI classified: "
            f"{incoming_stats['ai'] + sent_stats['ai'] + draft_stats['ai']} | "
            f"Awaiting classification: "
            f"{incoming_stats['pending'] + sent_stats['pending'] + draft_stats['pending']} | "
            f"{ai_summary} | "
            f"Last sync: {sync_time}"
        )

        self.gmail_connection_page.diagnostic_label.setText(summary)

        self._refresh_correspondence_counts()
        self._refresh_correspondence_pages()

        self.dashboard.refresh()

        # A synchronization can also update university correspondence.
        if hasattr(self.universities_page, "refresh"):
            self.universities_page.refresh()

        print("\n========== UNIVERSITY GMAIL SYNC ==========")
        print(summary)

        for direction, stats in classifications.items():
            print(
                f"{direction.capitalize()}: "
                f"{stats['total']} total, "
                f"{stats['ai']} AI classified, "
                f"{stats['manual']} manually classified, "
                f"{stats['pending']} pending"
            )

        print("===========================================\n")

    def _on_university_sync_failed(
        self,
        operation,
        error_message,
    ):
        if operation != "sync_university_messages":
            return

        print(
            "University Gmail synchronization failed: "
            f"{error_message}"
        )

        if self.gmail_connection_page.connected:
            self.gmail_connection_page.diagnostic_label.setText(
                "University email synchronization failed: "
                f"{error_message}"
            )

    def _on_university_sync_finished(self):
        worker = self.gmail_sync_worker
        self.gmail_sync_worker = None

        if worker is not None:
            worker.deleteLater()

        if not self.gmail_sync_refresh_pending:
            return

        trigger = (
            self.gmail_sync_pending_reason
            or "queued refresh"
        )

        self.gmail_sync_refresh_pending = False
        self.gmail_sync_pending_reason = None

        if (
            self.gmail_connection_page.connected
            and self.pages.currentIndex() == 0
        ):
            self._start_university_message_sync(trigger)

    # ---------------------------------------------------------
    # GMAIL DRAFT COUNT
    # ---------------------------------------------------------

    def _set_gmail_draft_count(self, value):
        if self.gmail_drafts_count_label is None:
            return

        self.gmail_drafts_count_label.setText(str(value))

        if value == "—":
            tooltip = "Gmail draft count unavailable"
        elif value == "...":
            tooltip = "Retrieving Gmail draft count..."
        elif value == "!":
            tooltip = "Could not retrieve Gmail draft count"
        else:
            tooltip = f"{value} draft(s) stored in Gmail"

        self.gmail_drafts_count_label.setToolTip(tooltip)

    def _refresh_gmail_draft_count(self):
        if not self.gmail_connection_page.connected:
            self._set_gmail_draft_count("—")
            return

        if (
            self.gmail_count_worker is not None
            and self.gmail_count_worker.isRunning()
        ):
            self.gmail_count_refresh_pending = True
            return

        self._set_gmail_draft_count("...")

        worker = GmailWorker(
            operation="count_drafts",
            arguments={},
            parent=self,
        )

        self.gmail_count_worker = worker

        worker.operation_succeeded.connect(
            self._on_gmail_count_succeeded
        )
        worker.operation_failed.connect(
            self._on_gmail_count_failed
        )
        worker.finished.connect(
            self._on_gmail_count_finished
        )

        worker.start()

    def _on_gmail_count_succeeded(self, operation, result):
        if operation != "count_drafts":
            return

        if not self.gmail_connection_page.connected:
            self._set_gmail_draft_count("—")
            return

        if (
            isinstance(result, bool)
            or not isinstance(result, int)
            or result < 0
        ):
            self._set_gmail_draft_count("!")
            return

        self._set_gmail_draft_count(result)

    def _on_gmail_count_failed(self, operation, error_message):
        if operation != "count_drafts":
            return

        print(
            f"Gmail draft count failed: {error_message}"
        )
        self._set_gmail_draft_count("!")

    def _on_gmail_count_finished(self):
        self.gmail_count_worker = None

        if self.gmail_count_refresh_pending:
            self.gmail_count_refresh_pending = False

            if self.gmail_connection_page.connected:
                self._refresh_gmail_draft_count()
            else:
                self._set_gmail_draft_count("—")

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

            if self.gmail_connection_page.connected:
                self._refresh_gmail_draft_count()

        except Exception as error:
            print(
                f"Activity logging failed: {error}"
            )

    # ---------------------------------------------------------
    # BULK EMAIL DRAFT GENERATION
    # ---------------------------------------------------------

    def _on_bulk_drafts_created(self, count):
        """
        Refresh application pages after Bulk Email generation.

        This signal is expected to be emitted after local draft creation
        and the BulkEmail workflow's pending Gmail operations finish.
        """

        try:
            count = int(count)
        except (TypeError, ValueError):
            print(
                "Bulk draft generation returned an invalid count."
            )
            return

        if count <= 0:
            return

        print(
            f"\n========== BULK EMAIL COMPLETED ==========\n"
            f"Drafts created: {count}\n"
        )

        # 1. Refresh Dashboard KPIs and recent activity.
        self._safe_refresh_page(
            self.dashboard,
            "Dashboard",
        )

        # 2. Refresh the University Directory.
        self._safe_refresh_page(
            self.universities_page,
            "Universities",
        )

        # 3. Refresh Gmail Drafts.
        self._safe_refresh_page(
            self.gmail_drafts_page,
            "Gmail Drafts",
        )

        # 4. Refresh Activity History.
        self._safe_refresh_page(
            self.activity_history_page,
            "Activity History",
        )

        # 5. Refresh university-dependent template information.
        try:
            self.email_template_page._load_universities()
            self.email_template_page.update_preview()
        except Exception as error:
            print(
                f"Email Template refresh failed: {error}"
            )

        # 6. Refresh university selection in Bulk Email.
        try:
            self.bulk_email_page.load_universities()
        except Exception as error:
            print(
                f"Bulk Email university refresh failed: {error}"
            )

        # 7. Update the actual Gmail draft count.
        # Never assume every locally created draft reached Gmail.
        if self.gmail_connection_page.connected:
            self._refresh_gmail_draft_count()
        else:
            self._set_gmail_draft_count("—")

        # 8. Refresh correspondence totals without changing their values.
        self._refresh_correspondence_counts()

        print(
            "Application refresh completed after bulk generation."
        )
        print("==========================================\n")

    def _safe_refresh_page(self, page, page_name):
        """
        Refresh a page without allowing one page failure to interrupt
        the remaining application refresh operations.
        """

        if page is None:
            return

        refresh_method = getattr(page, "refresh", None)

        if not callable(refresh_method):
            return

        try:
            refresh_method()
        except Exception as error:
            print(
                f"{page_name} refresh failed: {error}"
            )

    # ---------------------------------------------------------
    # UNIVERSITY DATA UPDATES
    # ---------------------------------------------------------

    def _on_university_data_changed(self):
        self._safe_refresh_page(
            self.dashboard,
            "Dashboard",
        )

        if self.email_template_page:
            try:
                self.email_template_page._load_universities()
                self.email_template_page.update_preview()
            except Exception as error:
                print(
                    f"Email Template refresh failed: {error}"
                )

        if self.bulk_email_page:
            try:
                self.bulk_email_page.load_universities()
            except Exception as error:
                print(
                    f"Bulk Email university refresh failed: {error}"
                )

        if (
            self.gmail_connection_page.connected
            and self.pages.currentIndex() == 0
        ):
            self._start_university_message_sync(
                "university directory update"
            )
