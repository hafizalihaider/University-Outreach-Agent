
"""Reply method selection and workflow router."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog, QFrame, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton,
)

from gui.reply_template_selector import ReplyTemplateSelector
from gui.reply_manual_composer import ReplyManualComposer
from gui.reply_ai_composer import ReplyAIComposer


class ReplyComposerDialog(QDialog):
    """Opens the selected reply-composition workflow."""

    draft_created = Signal(object)
    method_selected = Signal(str)

    METHODS = (
        (
            "template",
            "Use Template",
            "Start your reply using a saved email template.",
            "#70BFFF",
        ),
        (
            "ai",
            "Write with AI",
            "Compose a contextual reply using AI.",
            "#C29BFF",
        ),
        (
            "manual",
            "Write Manually",
            "Write your reply yourself from a blank editor.",
            "#65D6B0",
        ),
    )

    def __init__(
        self,
        original_message=None,
        database=None,
        method="choose",
        parent=None,
    ):
        super().__init__(parent)

        self.original_message = dict(original_message or {})
        self.database = database
        self.method = method
        self.selected_method = None

        self.setWindowTitle("Choose Reply Method")
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.FramelessWindowHint
        )
        self.setModal(True)
        self.setFixedSize(540, 450)

        self._drag_offset = None
        self._build_ui()
        self._apply_style()

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(1, 1, 1, 1)
        outer.setSpacing(0)

        title_bar = QFrame()
        title_bar.setObjectName("TitleBar")

        title_layout = QHBoxLayout(title_bar)
        title_layout.setContentsMargins(17, 7, 9, 7)

        title = QLabel("Choose Reply Method")
        title.setObjectName("WindowTitle")
        title_layout.addWidget(title)
        title_layout.addStretch()

        close = QPushButton("×")
        close.setObjectName("Close")
        close.setFixedSize(32, 30)
        close.clicked.connect(self.reject)
        title_layout.addWidget(close)

        outer.addWidget(title_bar)
        self.title_bar = title_bar

        content = QFrame()
        root = QVBoxLayout(content)
        root.setContentsMargins(25, 22, 25, 20)
        root.setSpacing(12)

        heading = QLabel("Choose Reply Method")
        heading.setStyleSheet(
            "font-size:20px;font-weight:800;color:#EAF2FC;"
        )
        root.addWidget(heading)

        subtitle = QLabel(
            "Select how you want to compose your reply."
        )
        subtitle.setStyleSheet(
            "font-size:11px;color:#91A5BD;"
        )
        root.addWidget(subtitle)

        root.addSpacing(9)

        self.method_cards = {}

        for key, label, description, accent in self.METHODS:
            card = QPushButton()
            card.setObjectName("MethodCard")
            card.setCursor(Qt.CursorShape.PointingHandCursor)
            card.setMinimumHeight(76)
            card.setText(f"{label}\n{description}")
            card.setStyleSheet(
                f"""
                QPushButton#MethodCard {{
                    text-align: left;
                    padding: 12px 15px;
                    color: #EAF2FC;
                    background: #14243A;
                    border: 1px solid #263B53;
                    border-left: 3px solid {accent};
                    border-radius: 9px;
                    font-size: 12px;
                    font-weight: 700;
                }}
                QPushButton#MethodCard:hover {{
                    background: #1A304A;
                    border-color: {accent};
                }}
                """
            )

            card.clicked.connect(
                lambda checked=False, value=key:
                    self._open_workflow(value)
            )

            self.method_cards[key] = card
            root.addWidget(card)

        root.addStretch()

        footer = QHBoxLayout()
        footer.addStretch()

        cancel = QPushButton("Cancel")
        cancel.setFixedSize(105, 38)
        cancel.clicked.connect(self.reject)
        footer.addWidget(cancel)

        root.addLayout(footer)
        outer.addWidget(content, 1)

    def _apply_style(self):
        self.setStyleSheet("""
            QDialog {
                background: #0B1422;
                border: 1px solid #30445D;
                border-radius: 10px;
            }
            QFrame#TitleBar {
                background: #111D2C;
                border-bottom: 1px solid #26384D;
            }
            QLabel#WindowTitle {
                color: #DCE8F5;
                font-size: 12px;
                font-weight: 700;
                background: transparent;
            }
            QPushButton#Close {
                color: #A9B9CB;
                background: transparent;
                border: none;
                font-size: 21px;
            }
            QPushButton#Close:hover {
                color: white;
                background: #D94F61;
                border-radius: 5px;
            }
            QPushButton {
                color: #C8D7E8;
                background: #172A40;
                border: 1px solid #30465E;
                border-radius: 7px;
                padding: 8px 13px;
                font-size: 11px;
                font-weight: 700;
            }
            QPushButton:hover {
                color: white;
                background: #203B57;
                border-color: #47708F;
            }
        """)

    def _open_workflow(self, method):
        workflows = {
            "template": ReplyTemplateSelector,
            "manual": ReplyManualComposer,
            "ai": ReplyAIComposer,
        }

        workflow_class = workflows.get(method)
        if workflow_class is None:
            return

        self.selected_method = method
        self.method = method
        self.method_selected.emit(method)

        workflow = workflow_class(
            original_message=self.original_message,
            database=self.database,
            parent=self,
        )

        workflow.draft_created.connect(
            self._on_draft_created
        )

        result = workflow.exec()

        if result == QDialog.DialogCode.Accepted:
            self.accept()

    def _on_draft_created(self, result):
        self.draft_created.emit(result)

    def mousePressEvent(self, event):
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self.title_bar.geometry().contains(
                event.position().toPoint()
            )
        ):
            self._drag_offset = (
                event.globalPosition().toPoint()
                - self.frameGeometry().topLeft()
            )
            event.accept()
            return

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if (
            self._drag_offset is not None
            and event.buttons() & Qt.MouseButton.LeftButton
        ):
            self.move(
                event.globalPosition().toPoint()
                - self._drag_offset
            )
            event.accept()
            return

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_offset = None
        super().mouseReleaseEvent(event)
