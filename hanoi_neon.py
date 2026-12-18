import json
import sys
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QRectF, QPointF, QTimer, QEasingCurve, QPropertyAnimation, Property, QSize
from PySide6.QtGui import QColor, QPainter, QPen, QBrush, QFont, QLinearGradient, QRadialGradient
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QSpinBox, QLineEdit, QComboBox, QFrame, QMessageBox,
    QGraphicsDropShadowEffect, QSizePolicy, QDialog, QStyle
)

from hanoi_level import show_levels_and_avatars, get_level_avatar

APP_DIR = Path(__file__).resolve().parent
SCORES_FILE = APP_DIR / "scores.json"

BG = QColor("#080d16")
PANEL = QColor("#101a29")
CYAN = QColor("#36e6df")
AQUA = QColor("#65f5d0")
BLUE = QColor("#268cff")
MAGENTA = QColor("#d34cff")
RED = QColor("#ff405d")
TEXT = QColor("#e7f5ff")
MUTED = QColor("#8da8bc")


def minimum_moves(disks: int) -> int:
    return (1 << disks) - 1


class ScoreStore:
    """Persistência simples e independente por quantidade de discos."""

    def __init__(self, path: Path):
        self.path = path
        self.data = {"scores": []}
        self.load()

    def load(self):
        if not self.path.exists():
            self.save()
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(raw, dict) and isinstance(raw.get("scores"), list):
                valid = []
                for item in raw["scores"]:
                    if not isinstance(item, dict):
                        continue
                    try:
                        name = str(item["player"]).strip()[:24]
                        disks = int(item["disks"])
                        moves = int(item["moves"])
                        date = str(item["date"])
                        if name and 3 <= disks <= 10 and moves >= minimum_moves(disks):
                            valid.append({
                                "player": name, "disks": disks,
                                "moves": moves, "date": date
                            })
                    except (KeyError, TypeError, ValueError):
                        continue
                self.data = {"scores": valid}
            else:
                self.data = {"scores": []}
        except (OSError, json.JSONDecodeError):
            # Mantém o jogo utilizável; o arquivo inválido não é sobrescrito
            # automaticamente para evitar perda silenciosa dos dados.
            self.data = {"scores": []}

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".json.tmp")
        temp.write_text(
            json.dumps(self.data, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )
        temp.replace(self.path)

    def add(self, player: str, disks: int, moves: int):
        record = {
            "player": player.strip()[:24],
            "disks": disks,
            "moves": moves,
            "date": datetime.now().strftime("%Y-%m-%d %H:%M")
        }
        self.data["scores"].append(record)
        category = [s for s in self.data["scores"] if s["disks"] == disks]
        category.sort(key=lambda s: (s["moves"], s["date"]))
        keep_ids = {id(s) for s in category[:10]}
        self.data["scores"] = [
            s for s in self.data["scores"]
            if s["disks"] != disks or id(s) in keep_ids
        ]
        self.save()

    def get(self, disks: int):
        rows = [s.copy() for s in self.data["scores"] if s["disks"] == disks]
        return sorted(rows, key=lambda s: (s["moves"], s["date"]))[:10]


class HanoiBoard(QWidget):
    """Tabuleiro customizado: desenho, arraste, validação e animação."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(390)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.disks_count = 3
        self.pegs = [[], [], []]  # cada lista: base -> topo
        self.moves = 0
        self.drag_disk = None
        self.drag_source = None
        self.drag_pos = QPointF()
        self.drag_origin = QPointF()
        self.error_disk = None
        self.error_timer = QTimer(self)
        self.error_timer.setSingleShot(True)
        self.error_timer.timeout.connect(self._clear_error)
        self.anim = None
        self.anim_disk = None
        self.anim_from = QPointF()
        self.anim_to = QPointF()
        self.anim_pos = QPointF()
        self.anim_target_peg = None
        self.on_move = None
        self.on_win = None
        self.won = False
        self.reset(3)

    def reset(self, count: int):
        self.disks_count = count
        self.pegs = [list(range(count, 0, -1)), [], []]
        self.moves = 0
        self.drag_disk = None
        self.drag_source = None
        self.error_disk = None
        self.won = False
        if self.anim:
            self.anim.stop()
        self.anim = None
        self.update()

    def peg_centers(self):
        w = self.width()
        return [w * 0.20, w * 0.50, w * 0.80]

    def base_y(self):
        return self.height() * 0.82

    def disk_height(self):
        return min(25.0, max(17.0, (self.height() * 0.52) / max(self.disks_count, 5)))

    def disk_width(self, disk):
        max_width = min(self.width() * 0.245, 210)
        min_width = min(54, max_width * 0.34)
        if self.disks_count <= 1:
            return max_width
        return min_width + (disk - 1) * (max_width - min_width) / (self.disks_count - 1)

    def disk_rect(self, peg, level, disk):
        cx = self.peg_centers()[peg]
        h = self.disk_height()
        y = self.base_y() - (level + 1) * h
        width = self.disk_width(disk)
        return QRectF(cx - width / 2, y, width, h - 3)

    def peg_at(self, x):
        centers = self.peg_centers()
        return min(range(3), key=lambda i: abs(centers[i] - x))

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), BG)

        # brilho ambiente
        glow = QRadialGradient(self.width() * 0.5, self.height() * 0.48, self.width() * 0.65)
        glow.setColorAt(0, QColor(19, 65, 85, 55))
        glow.setColorAt(1, QColor(8, 13, 22, 0))
        p.fillRect(self.rect(), QBrush(glow))

        base = self.base_y()
        centers = self.peg_centers()

        # linhas de referência
        p.setPen(QPen(QColor(45, 91, 117, 75), 1, Qt.DotLine))
        for x in centers:
            p.drawLine(QPointF(x, 48), QPointF(x, base + 10))

        # base
        p.setPen(Qt.NoPen)
        base_grad = QLinearGradient(0, base, 0, base + 13)
        base_grad.setColorAt(0, QColor("#24516a"))
        base_grad.setColorAt(1, QColor("#102334"))
        p.setBrush(QBrush(base_grad))
        p.drawRoundedRect(QRectF(self.width() * 0.075, base, self.width() * 0.85, 13), 6, 6)

        # pinos
        for x in centers:
            p.setPen(QPen(QColor(54, 230, 223, 80), 8, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x, base - 2), QPointF(x, 52))
            p.setPen(QPen(CYAN, 2))
            p.drawLine(QPointF(x, base - 2), QPointF(x, 52))
            p.setBrush(QColor("#17364a"))
            p.setPen(QPen(CYAN, 1.5))
            p.drawEllipse(QPointF(x, 49), 6, 6)

        # peças
        for peg_index, stack in enumerate(self.pegs):
            for level, disk in enumerate(stack):
                if self.drag_disk == disk and self.drag_source == peg_index:
                    continue
                if self.anim_disk == disk and self.anim_target_peg == peg_index:
                    continue
                rect = self.disk_rect(peg_index, level, disk)
                self._draw_disk(p, rect, disk == self.error_disk)

        # peça sob o cursor
        if self.drag_disk is not None:
            rect = self._disk_at_center(self.drag_pos, self.drag_disk)
            self._draw_disk(p, rect, False, dragged=True)

        # peça em animação
        if self.anim_disk is not None:
            rect = self._disk_at_center(self.anim_pos, self.anim_disk)
            self._draw_disk(p, rect, False)

        # nomes dos pinos
        p.setFont(QFont("Segoe UI", 9, QFont.DemiBold))
        p.setPen(MUTED)
        for i, x in enumerate(centers):
            p.drawText(QRectF(x - 50, base + 18, 100, 22), Qt.AlignCenter, f"NODE 0{i+1}")

        p.end()

    def _disk_at_center(self, center, disk):
        return QRectF(center.x() - self.disk_width(disk) / 2,
                      center.y() - (self.disk_height() - 3) / 2,
                      self.disk_width(disk), self.disk_height() - 3)

    def _draw_disk(self, p, rect, is_error=False, dragged=False):
        color = RED if is_error else AQUA
        if dragged:
            color = QColor("#9affeb")
        p.save()
        p.setPen(Qt.NoPen)
        # halo
        halo = QColor(color)
        halo.setAlpha(70 if dragged or is_error else 38)
        p.setBrush(halo)
        p.drawRoundedRect(rect.adjusted(-4, -4, 4, 4), 9, 9)
        grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        grad.setColorAt(0, color.lighter(135))
        grad.setColorAt(0.48, color)
        grad.setColorAt(1, color.darker(165))
        p.setBrush(QBrush(grad))
        p.drawRoundedRect(rect, 7, 7)
        p.setPen(QPen(QColor("#eaffff") if not is_error else QColor("#ffe6eb"), 1))
        p.drawLine(rect.left() + 9, rect.top() + 3, rect.right() - 9, rect.top() + 3)
        p.restore()

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton or self.won or self.anim is not None:
            return
        pos = event.position()
        for peg in range(3):
            if not self.pegs[peg]:
                continue
            disk = self.pegs[peg][-1]
            rect = self.disk_rect(peg, len(self.pegs[peg]) - 1, disk)
            if rect.adjusted(-5, -5, 5, 5).contains(pos):
                self.drag_disk = disk
                self.drag_source = peg
                self.drag_pos = pos
                self.drag_origin = QPointF(rect.center().x(), rect.center().y())
                self.update()
                return

    def mouseMoveEvent(self, event):
        if self.drag_disk is not None:
            self.drag_pos = event.position()
            self.update()

    def mouseReleaseEvent(self, event):
        if self.drag_disk is None:
            return

        source = self.drag_source
        disk = self.drag_disk
        target = self.peg_at(event.position().x())
        drop_pos = QPointF(event.position())

        self.drag_disk = None
        self.drag_source = None

        valid = target != source and (
            not self.pegs[target] or self.pegs[target][-1] > disk
        )
        if not valid:
            self.error_disk = disk
            self.error_timer.start(450)
            self.update()
            return

        self._start_move(source, target, disk, drop_pos)

    def _start_move(self, source, target, disk, start_pos):
        self.pegs[source].pop()
        start = start_pos
        target_level = len(self.pegs[target])
        target_rect = self.disk_rect(target, target_level, disk)
        end = QPointF(target_rect.center().x(), target_rect.center().y())
        self.anim_disk = disk
        self.anim_target_peg = target
        self.anim_from = start
        self.anim_to = end
        self.anim_pos = start
        self.anim = QPropertyAnimation(self, b"diskPosition", self)
        self.anim.setDuration(260)
        self.anim.setStartValue(start)
        self.anim.setEndValue(end)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.anim.finished.connect(lambda: self._finish_move(target, disk))
        self.anim.start()
        self.update()

    def _get_disk_position(self):
        return self.anim_pos

    def _set_disk_position(self, value):
        self.anim_pos = value
        self.update()

    diskPosition = Property(QPointF, _get_disk_position, _set_disk_position)

    def _finish_move(self, target, disk):
        self.pegs[target].append(disk)
        self.anim_disk = None
        self.anim_target_peg = None
        self.anim = None
        self.moves += 1
        self.update()
        if self.on_move:
            self.on_move(self.moves)
        if len(self.pegs[target]) == self.disks_count and target in (1, 2):
            self.won = True
            if self.on_win:
                self.on_win(self.moves)

    def _clear_error(self):
        self.error_disk = None
        self.update() 


class NeonModal(QDialog):
    """Quadro modal reutilizável para qualquer conteúdo QWidget."""

    def __init__(self, parent=None, width=520, height=320,
                 title="HANOI // NEON", content=None):
        super().__init__(parent)

        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setWindowModality(Qt.ApplicationModal)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(width, height)

        self.overlay = None

        # Quadro principal
        self.container = QFrame(self)
        self.container.setGeometry(0, 0, width, height)
        self.container.setObjectName("modalContainer")
        self.container.setStyleSheet("""
            QFrame#modalContainer {
                background-color: #101a29;
                border: 1px solid #36e6df;
                border-radius: 14px;
            }
        """)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(30)
        shadow.setOffset(0, 0)
        shadow.setColor(QColor(54, 230, 223, 100))
        self.container.setGraphicsEffect(shadow)

        # Layout principal
        self.main_layout = QVBoxLayout(self.container)
        self.main_layout.setContentsMargins(22, 15, 22, 20)
        self.main_layout.setSpacing(12)

        # Cabeçalho
        header = QHBoxLayout()

        self.title_label = QLabel(title)
        self.title_label.setFont(QFont("Segoe UI", 12, QFont.Bold))
        self.title_label.setStyleSheet(
            "color: #36e6df; border: none;"
        )

        header.addWidget(self.title_label)
        header.addStretch()

        self.close_button = QPushButton("×")
        self.close_button.setFixedSize(32, 32)
        self.close_button.setCursor(Qt.PointingHandCursor)
        self.close_button.setStyleSheet("""
            QPushButton {
                color: #8da8bc;
                background: transparent;
                border: none;
                font-size: 25px;
                font-weight: bold;
            }
            QPushButton:hover {
                color: #ff405d;
                background: #1b3042;
                border-radius: 6px;
            }
        """)
        self.close_button.clicked.connect(self.reject)

        header.addWidget(self.close_button)
        self.main_layout.addLayout(header)

        # Separador
        separator = QFrame()
        separator.setFixedHeight(1)
        separator.setStyleSheet(
            "background: #28516a; border: none;"
        )
        self.main_layout.addWidget(separator)

        # Área de conteúdo
        self.content_area = QVBoxLayout()
        self.content_area.setContentsMargins(4, 8, 4, 4)
        self.content_area.setSpacing(10)
        self.main_layout.addLayout(self.content_area, 1)

        if content is not None:
            self.set_content(content)

    def set_content(self, content):
        """Recebe qualquer QWidget como conteúdo do modal."""

        while self.content_area.count():
            item = self.content_area.takeAt(0)
            widget = item.widget()

            if widget:
                widget.setParent(None)

        self.content_area.addWidget(content)

    def show_text(self, text, font_size=12,
                  color="#e7f5ff", alignment=Qt.AlignCenter):
        """Exibe texto formatado."""

        label = QLabel(text)
        label.setWordWrap(True)
        label.setAlignment(alignment)
        label.setFont(QFont("Segoe UI", font_size))
        label.setStyleSheet(f"""
            QLabel {{
                color: {color};
                background: transparent;
                border: none;
                padding: 8px;
            }}
        """)

        self.set_content(label)
        return label

    def showEvent(self, event):
        super().showEvent(event)

        parent = self.parentWidget()

        if parent:
            central = parent.centralWidget()

            if central:
                if self.overlay is None:
                    self.overlay = QWidget(central)
                    self.overlay.setStyleSheet("""
                        background-color: rgba(0, 0, 0, 165);
                        border: none;
                    """)

                self.overlay.setGeometry(central.rect())
                self.overlay.show()
                self.overlay.raise_()

            center = parent.mapToGlobal(parent.rect().center())

            self.move(
                center.x() - self.width() // 2,
                center.y() - self.height() // 2
            )

        self.raise_()

    def done(self, result):
        if self.overlay is not None:
            self.overlay.hide()

        super().done(result)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("HANOI // NEON PUZZLE")
        self.resize(1050, 760)
        self.setMinimumSize(780, 620)
        self.store = ScoreStore(SCORES_FILE)
        self.player_name = ""
        self._build_ui()
        # A aplicação abre pronta para configuração; o jogador informa o nome
        # e inicia a primeira partida pelo botão NEW GAME.
        self.update_moves(0)
        self.minimum_value[1].setText(str(minimum_moves(self.disk_spin.value())))

    def _build_ui(self):
        root = QWidget()
        root.setStyleSheet(f"background:{BG.name()}; color:{TEXT.name()};")
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(13)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("HANOI <span style='color:#36e6df'>//</span> NEON")
        title.setTextFormat(Qt.RichText)
        title.setFont(QFont("Segoe UI", 25, QFont.Black))
        subtitle = QLabel("LOGIC PUZZLE  •  THREE NODES  •  ONE SOLUTION")
        subtitle.setStyleSheet(f"color:{MUTED.name()}; letter-spacing:2px;")
        subtitle.setFont(QFont("Consolas", 9))
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch()
        self.status_label = QLabel("SYSTEM READY")
        self.status_label.setStyleSheet(f"color:{AQUA.name()}; border:1px solid #24516a; padding:8px 13px;")
        self.status_label.setFont(QFont("Consolas", 9, QFont.Bold))
        header.addWidget(self.status_label)
        layout.addLayout(header)

        panel = QFrame()
        panel.setStyleSheet("QFrame{background:#101a29;border:1px solid #1e3b50;border-radius:12px;}")
        controls = QHBoxLayout(panel)
        controls.setContentsMargins(15, 10, 15, 10)
        controls.setSpacing(10)

        controls.addWidget(self._small_label("PLAYER"))
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Your name")
        self.name_input.setMaxLength(24)
        self.name_input.setFixedWidth(150)
        self.name_input.setStyleSheet(self._input_style())
        controls.addWidget(self.name_input)

        controls.addSpacing(8)
        controls.addWidget(self._small_label("DISKS"))
        self.disk_spin = QSpinBox()
        self.disk_spin.setRange(3, 10)
        self.disk_spin.setValue(3)
        self.disk_spin.setFixedWidth(68)
        self.disk_spin.setStyleSheet(self._input_style())
        controls.addWidget(self.disk_spin)

        self.levels_info_button = QPushButton()
        self.levels_info_button.setIcon(
            self.style().standardIcon(QStyle.SP_MessageBoxInformation)
        )

        self.levels_info_button.setIconSize(QSize(30, 30))
        self.levels_info_button.setToolTip("Levels and Avatars")
        self.levels_info_button.setFixedSize(34, 34)
        self.levels_info_button.setCursor(Qt.PointingHandCursor)
        self.levels_info_button.setStyleSheet("""
            QPushButton {
                background: #14283a;
                border: 1px solid #28617a;
                border-radius: 6px;
            }
            QPushButton:hover {
                background: #1b3a50;
                border-color: #36e6df;
            }
        """)
        self.levels_info_button.clicked.connect(self.show_levels_modal)
        controls.addWidget(self.levels_info_button)

        self.new_button = QPushButton("▶  NEW GAME")
        self.new_button.setStyleSheet(self._button_style())
        self.new_button.clicked.connect(self.start_new_game)
        controls.addWidget(self.new_button)

        self.reset_button = QPushButton("↻  RESTART")
        self.reset_button.setStyleSheet(self._button_style(secondary=True))
        self.reset_button.clicked.connect(self.restart_game)
        controls.addWidget(self.reset_button)
        controls.addStretch()
        layout.addWidget(panel)

        stats = QHBoxLayout()
        self.moves_value = self._stat_card("MOVES", "0", CYAN)
        self.minimum_value = self._stat_card("THEORETICAL MINIMUM", "31", AQUA)
        self.progress_value = self._stat_card("EFFICIENCY", "—", MAGENTA)
        stats.addWidget(self.moves_value[0])
        stats.addWidget(self.minimum_value[0])
        stats.addWidget(self.progress_value[0])
        layout.addLayout(stats)

        self.board = HanoiBoard()
        self.board.on_move = self.update_moves
        self.board.on_win = self.handle_win
        layout.addWidget(self.board, 1)

        bottom = QHBoxLayout()
        self.hint_label = QLabel("DRAG THE TOP DISK TO ANOTHER NODE  •  NEVER PLACE A LARGER DISK ON A SMALLER ONE")
        self.hint_label.setStyleSheet(f"color:{MUTED.name()};")
        self.hint_label.setFont(QFont("Consolas", 8))
        bottom.addWidget(self.hint_label, 1)
        self.ranking_button = QPushButton("★  TOP SCORES")
        self.ranking_button.setStyleSheet(self._button_style(secondary=True))
        self.ranking_button.clicked.connect(self.show_ranking)
        bottom.addWidget(self.ranking_button)
        layout.addLayout(bottom)

    def _small_label(self, text):
        label = QLabel(text)
        label.setFont(QFont("Consolas", 8, QFont.Bold))
        label.setStyleSheet(f"color:{MUTED.name()};")
        return label

    def _input_style(self):
        return ("QLineEdit,QSpinBox{background:#09121e;color:#e7f5ff;border:1px solid #28516a;"
                "border-radius:6px;padding:7px;font-family:Consolas;font-size:11pt;}"
                "QLineEdit:focus,QSpinBox:focus{border:1px solid #36e6df;}")

    def _button_style(self, secondary=False):
        if secondary:
            return ("QPushButton{background:#14283a;color:#65f5d0;border:1px solid #28617a;"
                    "border-radius:7px;padding:9px 13px;font-family:Consolas;font-weight:bold;}"
                    "QPushButton:hover{background:#1b3a50;border-color:#36e6df;}")
        return ("QPushButton{background:#123e4b;color:#eaffff;border:1px solid #36e6df;"
                "border-radius:7px;padding:9px 13px;font-family:Consolas;font-weight:bold;}"
                "QPushButton:hover{background:#176071;}")

    def _stat_card(self, caption, value, accent):
        frame = QFrame()
        frame.setStyleSheet("QFrame{background:#101a29;border:1px solid #1e3b50;border-radius:10px;}")
        box = QVBoxLayout(frame)
        box.setContentsMargins(14, 8, 14, 8)
        cap = QLabel(caption)
        cap.setFont(QFont("Consolas", 8, QFont.Bold))
        cap.setStyleSheet(f"color:{MUTED.name()};border:0;")
        val = QLabel(value)
        val.setFont(QFont("Consolas", 21, QFont.Bold))
        val.setStyleSheet(f"color:{accent.name()};border:0;")
        box.addWidget(cap)
        box.addWidget(val)
        return frame, val

    def start_new_game(self):
        name = self.name_input.text().strip()
        if not name:
            self.show_warning("Enter the player name before starting the match.")
            self.name_input.setFocus()
            return
        self.player_name = name[:24]
        count = self.disk_spin.value()
        self.board.reset(count)
        self.update_moves(0)
        self.minimum_value[1].setText(str(minimum_moves(count)))
        self.status_label.setText("SYSTEM READY")
        self.hint_label.setText("DRAG THE TOP DISK TO ANOTHER NODE  •  GOOD LUCK, " + self.player_name.upper())

    def restart_game(self):
        if not self.player_name:
            self.start_new_game()
            return
        self.board.reset(self.disk_spin.value())
        self.update_moves(0)
        self.status_label.setText("SYSTEM RESET")
        self.hint_label.setText("NEW ATTEMPT  •  YOUR BEST SCORE IS PRESERVED")

    def update_moves(self, moves):
        self.moves_value[1].setText(str(moves))
        minimum = minimum_moves(self.board.disks_count)
        efficiency = f"{(minimum / moves * 100):.1f}%" if moves else "—"
        self.progress_value[1].setText(efficiency)

    
    def handle_win(self, moves):
        self.status_label.setText("MISSION COMPLETE")
        self.hint_label.setText(
            f"YOU WIN, {self.player_name.upper()}  •  {moves} MOVES"
        )

        # Identificação do jogador, somente se o nome estiver vazio
        save_score = True

        if not self.player_name:
            content = QWidget()
            layout = QVBoxLayout(content)
            layout.setContentsMargins(12, 15, 12, 15)
            layout.setSpacing(8)
            prompt = QLabel("ENTER YOUR PLAYER NAME")
            prompt.setAlignment(Qt.AlignCenter)
            prompt.setFont(QFont("Segoe UI", 12, QFont.Bold))
            prompt.setStyleSheet(
                "color: #36e6df; background: transparent; border: none;"
            )

            name_field = QLineEdit()
            name_field.setMaxLength(24)
            name_field.setFixedHeight(42)
            name_field.setPlaceholderText("Player name")
            name_field.setStyleSheet("""
                QLineEdit {
                    color: #e7f5ff;
                    background: #09121e;
                    border: 1px solid #28516a;
                    border-radius: 6px;
                    padding: 9px;
                }
            """)

            error_label = QLabel("")
            error_label.setAlignment(Qt.AlignCenter)
            error_label.setStyleSheet(
                "color: #ff405d; border: none; padding-top: 7px;"
            )

            confirm = QPushButton("CONFIRM")
            confirm.setStyleSheet(self._button_style())
            confirm.setCursor(Qt.PointingHandCursor)

            layout.addWidget(prompt)
            layout.addWidget(name_field)
            layout.addWidget(error_label)
            layout.addWidget(confirm, alignment=Qt.AlignCenter)

            name_modal = NeonModal(
                self,
                width=440,
                height=260,
                title="HANOI // PLAYER IDENTIFICATION",
                content=content
            )

            def confirm_name():
                name = name_field.text().strip()

                if not name:
                    error_label.setText("NAME CANNOT BE EMPTY")
                    name_field.setFocus()
                    return

                self.player_name = name[:24]
                name_modal.accept()

            confirm.clicked.connect(confirm_name)
            name_field.returnPressed.connect(confirm_name)
            name_field.setFocus()

            if name_modal.exec() != QDialog.Accepted:
                save_score = False

        # Gravação no JSON
        if save_score:
            try:
                self.store.add(
                    self.player_name,
                    self.board.disks_count,
                    moves
                )
            except OSError as exc:
                self.show_warning(f"The match was completed, but the ranking could not be saved:\n{exc}")

        count = self.board.disks_count
        minimum = minimum_moves(count)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(10, 15, 10, 15)
        layout.setSpacing(15)

        # Título de vitória
        victory = QLabel("YOU WIN!")
        victory.setAlignment(Qt.AlignCenter)
        victory.setFont(QFont("Segoe UI", 27, QFont.Black))
        victory.setStyleSheet("""
            color: #36e6df;
            background: transparent;
            border: none;
        """)

        # Jogador
        player = QLabel(self.player_name.upper())
        player.setAlignment(Qt.AlignCenter)
        player.setFont(QFont("Segoe UI", 17, QFont.Bold))
        player.setStyleSheet("""
            color: #e7f5ff;
            background: transparent;
            border: none;
        """)

        # Resultados
        results = QHBoxLayout()
        results.setSpacing(12)

        def result_card(caption, value, color):
            card = QFrame()
            card.setStyleSheet("""
                QFrame {
                    background: #09121e;
                    border: 1px solid #28516a;
                    border-radius: 9px;
                }
            """)

            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(12, 12, 12, 12)
            card_layout.setSpacing(6)

            label = QLabel(caption)
            label.setAlignment(Qt.AlignCenter)
            label.setFont(QFont("Consolas", 8, QFont.Bold))
            label.setStyleSheet(
                "color: #8da8bc; border: none;"
            )

            number = QLabel(str(value))
            number.setAlignment(Qt.AlignCenter)
            number.setFont(QFont("Consolas", 22, QFont.Bold))
            number.setStyleSheet(
                f"color: {color}; border: none;"
            )

            card_layout.addWidget(label)
            card_layout.addWidget(number)

            return card

        results.addWidget(
            result_card("DISKS", count, "#65f5d0")
        )
        results.addWidget(
            result_card("MOVES", moves, "#36e6df")
        )
        results.addWidget(
            result_card("MINIMUM", minimum, "#d34cff")
        )

        layout.addWidget(victory)
        layout.addWidget(player)
        layout.addLayout(results)

        modal = NeonModal(
            self,
            width=540,
            height=330,
            title="HANOI - MISSION COMPLETE",
            content=content
        )

        modal.exec()


    
    def show_ranking(self):
        count = self.disk_spin.value()
        rows = self.store.get(count)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(10)

        top_row = QHBoxLayout() 
        top_row.setAlignment(Qt.AlignVCenter)
        
        avatar_size = 75
        avatar_label = QLabel()
        avatar_label.setFixedSize(avatar_size, avatar_size)
        avatar_label.setAlignment(Qt.AlignCenter)
        avatar_label.setStyleSheet("background: transparent; border: none;")
        avatar_label.setPixmap(get_level_avatar(count, avatar_size))

        title_col = QVBoxLayout()
        title_col.setContentsMargins(0, 0, 0, 0)
        title_col.setSpacing(4)

        # Cabeçalho da classificação
        heading = QLabel(
            f"TOP SCORES  //  {count} DISKS"
        )
        heading.setAlignment(Qt.AlignCenter)
        heading.setFont(QFont("Segoe UI", 17, QFont.Black))
        heading.setStyleSheet("""
            color: #36e6df;
            background: transparent;
            border: none;
        """)
        title_col.addWidget(heading, alignment=Qt.AlignHCenter)
        
        minimum = QLabel(
            f"THEORETICAL MINIMUM: {minimum_moves(count)} MOVES"
        )
        minimum.setAlignment(Qt.AlignCenter)
        minimum.setFont(QFont("Consolas", 9, QFont.Bold))
        minimum.setStyleSheet("""
            color: #8da8bc;
            background: transparent;
            border: none;
        """)
        title_col.addWidget(minimum, alignment=Qt.AlignHCenter)

        top_row.addWidget(avatar_label)
        top_row.addLayout(title_col, 1)
        top_row.addSpacing(avatar_size)
        layout.addLayout(top_row)

        # Área dos classificados
        if not rows:
            empty = QLabel(
                "NO SCORES REGISTERED YET"
            )
            empty.setAlignment(Qt.AlignCenter)
            empty.setFont(QFont("Segoe UI", 12))
            empty.setStyleSheet("""
                color: #8da8bc;
                background: transparent;
                border: none;
                padding: 30px;
            """)
            layout.addWidget(empty)

        else:
            # Cabeçalho das colunas
            header = QHBoxLayout()
            header.setContentsMargins(8, 4, 8, 4)

            columns = [
                ("RANK", 55),
                ("PLAYER", 1),
                ("MOVES", 85),
                ("DATE", 125)
            ]

            for caption, width in columns:
                label = QLabel(caption)
                label.setFont(QFont("Consolas", 8, QFont.Bold))
                label.setStyleSheet(
                    "color: #36e6df; border: none;"
                )
                if width != 1:
                    label.setFixedWidth(width)
                else:
                    label.setMinimumWidth(100)
                header.addWidget(label)

            layout.addLayout(header)

            # Cores e troféus
            medals = [
                ("🏆", "#e5bd45"),
                ("🥈", "#c0cbd5"),
                ("🥉", "#bd825c")
            ]

            for index, row in enumerate(rows):
                rank = index + 1

                line = QFrame()
                line.setStyleSheet("""
                    QFrame {
                        background: #091725;
                        border: 1px solid #1e3b50;
                        border-radius: 7px;
                    }
                """)

                line_layout = QHBoxLayout(line)
                line_layout.setContentsMargins(8, 7, 8, 7)
                line_layout.setSpacing(5)

                if index < 3:
                    medal, color = medals[index]
                    rank_text = medal
                else:
                    color = "#8da8bc"
                    rank_text = f"{rank:02d}"

                position = QLabel(rank_text)
                position.setFixedWidth(55)
                position.setAlignment(Qt.AlignCenter)
                position.setFont(QFont("Segoe UI", 15, QFont.Bold))
                position.setStyleSheet(
                    f"color: {color}; border: none;"
                )

                player = QLabel(row["player"])
                player.setMinimumWidth(100)
                player.setFont(QFont("Segoe UI", 10, QFont.Bold))
                player.setStyleSheet("""
                    color: #e7f5ff;
                    border: none;
                """)

                moves = QLabel(str(row["moves"]))
                moves.setFixedWidth(85)
                moves.setAlignment(Qt.AlignCenter)
                moves.setFont(QFont("Consolas", 11, QFont.Bold))
                moves.setStyleSheet(
                    f"color: {color}; border: none;"
                )

                date = QLabel(row["date"])
                date.setFixedWidth(125)
                date.setAlignment(Qt.AlignCenter)
                date.setFont(QFont("Consolas", 8))
                date.setStyleSheet("""
                    color: #8da8bc;
                    border: none;
                """)

                line_layout.addWidget(position)
                line_layout.addWidget(player, 1)
                line_layout.addWidget(moves)
                line_layout.addWidget(date)

                layout.addWidget(line)

        layout.addStretch()

        modal = NeonModal(
            self,
            width=700,
            height=750,
            title="HANOI // HALL OF FAME",
            content=content
        )

        modal.exec()
    
    def show_levels_modal(self):
        show_levels_and_avatars(parent=self, scores_path=SCORES_FILE)

    def show_warning(self, message, width=440, height=210, icon_size=36, font_size=11, color="#e7f5ff"):
        container = QWidget()
        row = QHBoxLayout(container)
        row.setContentsMargins(10, 10, 10, 10)
        row.setSpacing(14)

        icon_label = QLabel()
        icon_label.setPixmap(
            self.style().standardIcon(QStyle.SP_MessageBoxWarning).pixmap(icon_size, icon_size)
        )
        icon_label.setFixedSize(icon_size + 4, icon_size + 4)
        icon_label.setAlignment(Qt.AlignCenter)
        icon_label.setStyleSheet("background: transparent; border: none;")

        label = QLabel(message)
        label.setWordWrap(True)
        label.setFont(QFont("Segoe UI", font_size))
        label.setStyleSheet(f"""
            QLabel {{
                color: {color};
                background: transparent;
                border: none;
            }}
        """)

        row.addWidget(icon_label)
        row.addWidget(label, 1)

        modal = NeonModal(self, width=width, height=height, title="Warning", content=container)
        return modal.exec()    

def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
