import json
import sys
from pathlib import Path
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import (
    QColor, QPainter, QPen, QBrush, QFont, QPixmap,
    QPainterPath, QLinearGradient, QRadialGradient
)
from PySide6.QtWidgets import (
    QApplication, QDialog, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QFrame, QGraphicsDropShadowEffect
)

# Paleta Neon consistente com hanoi_neon.py
BG = QColor("#080d16")
PANEL = QColor("#101a29")
CYAN = QColor("#36e6df")
AQUA = QColor("#65f5d0")
BLUE = QColor("#268cff")
MAGENTA = QColor("#d34cff")
RED = QColor("#ff405d")
TEXT = QColor("#e7f5ff")
MUTED = QColor("#8da8bc")

APP_DIR = Path(__file__).resolve().parent
SCORES_FILE = APP_DIR / "scores.json"


def load_passed_counts(scores_path: Path | str | None = None) -> dict[int, int]:
    """Lê scores.json (se existir) e retorna a contagem de vitórias por level (3..10)."""
    counts = {lvl: 0 for lvl in range(3, 11)}
    target = Path(scores_path) if scores_path is not None else SCORES_FILE

    if not target.exists():
        return counts

    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return counts

    if not isinstance(raw, dict) or not isinstance(raw.get("scores"), list):
        return counts

    for item in raw["scores"]:
        if not isinstance(item, dict):
            continue
        try:
            disks = int(item["disks"])
        except (KeyError, TypeError, ValueError):
            continue
        if disks in counts:
            counts[disks] += 1

    return counts


LEVEL_TITLES = {
    3: "Chimpanzee",
    4: "Super Chimpanzee",
    5: "Dimwit",
    6: "Normal",
    7: "Intelligent",
    8: "Very Intelligent",
    9: "Gifted",
    10: "Alien",
}


def _create_canvas(size: int) -> tuple[QPixmap, QPainter]:
    """Cria um QPixmap quadrado transparente e inicia QPainter com antialiasing."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    # Normaliza coordenadas para um espaço lógico 80x80 que escala perfeitamente
    scale = size / 80.0
    p.scale(scale, scale)
    return pixmap, p


def _draw_avatar_badge(p: QPainter, accent: QColor):
    """Fundo circular sutil com borda neon para enquadrar cada avatar."""
    p.save()
    grad = QRadialGradient(40, 36, 38)
    grad.setColorAt(0.0, QColor("#16283d"))
    grad.setColorAt(1.0, QColor("#09121e"))
    p.setBrush(QBrush(grad))
    p.setPen(QPen(accent, 1.8))
    p.drawEllipse(QRectF(2.5, 2.5, 75, 75))
    p.restore()


def _draw_chimp_base(p: QPainter, with_cap: bool = False):
    """Base vetorial compartilhada para o chimpanzé (levels 3 e 4)."""
    # Orelhas grandes
    p.setBrush(QColor("#7d4f2c"))
    p.setPen(QPen(QColor("#3c2210"), 1.5))
    p.drawEllipse(QRectF(10, 30, 15, 20))
    p.drawEllipse(QRectF(55, 30, 15, 20))

    p.setBrush(QColor("#d9a77c"))
    p.setPen(Qt.NoPen)
    p.drawEllipse(QRectF(13, 33, 9, 14))
    p.drawEllipse(QRectF(58, 33, 9, 14))

    # Cabeça / pelagem marrom
    p.setBrush(QColor("#663d1e"))
    p.setPen(QPen(QColor("#3c2210"), 1.6))
    p.drawEllipse(QRectF(19, 18, 42, 48))

    # Tufo de pelo no topo (quando sem boné)
    if not with_cap:
        tuft = QPainterPath()
        tuft.moveTo(35, 19)
        tuft.lineTo(38, 12)
        tuft.lineTo(41, 18)
        tuft.lineTo(45, 13)
        tuft.lineTo(46, 20)
        p.setBrush(QColor("#663d1e"))
        p.drawPath(tuft)

    # Máscara facial clara (região dos olhos)
    p.setBrush(QColor("#e5b88c"))
    p.setPen(Qt.NoPen)
    p.drawEllipse(QRectF(24, 27, 15, 14))
    p.drawEllipse(QRectF(41, 27, 15, 14))

    # Focinho / boca grande
    p.setBrush(QColor("#d9a373"))
    p.setPen(QPen(QColor("#8c5c34"), 1.2))
    p.drawEllipse(QRectF(23, 39, 34, 24))

    # Olhos
    p.setBrush(QColor("#ffffff"))
    p.setPen(QPen(QColor("#2b180a"), 1.0))
    p.drawEllipse(QRectF(27, 30, 8, 8))
    p.drawEllipse(QRectF(45, 30, 8, 8))

    p.setBrush(QColor("#1a1008"))
    p.setPen(Qt.NoPen)
    p.drawEllipse(QRectF(29.5, 32.5, 3.8, 3.8))
    p.drawEllipse(QRectF(47.5, 32.5, 3.8, 3.8))

    # Narinas
    p.setBrush(QColor("#4a2b13"))
    p.drawEllipse(QRectF(36, 44, 2.6, 2.0))
    p.drawEllipse(QRectF(41.4, 44, 2.6, 2.0))

    # Sorriso largo
    smile = QPainterPath()
    smile.moveTo(29, 51)
    smile.quadTo(40, 58, 51, 51)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor("#3c2210"), 1.8, Qt.SolidLine, Qt.RoundCap))
    p.drawPath(smile)

    # Boné vermelho (level 4)
    if with_cap:
        # Copa do boné
        cap = QPainterPath()
        cap.moveTo(20, 26)
        cap.cubicTo(20, 11, 60, 11, 60, 26)
        cap.closeSubpath()
        p.setBrush(QColor("#e62e3d"))
        p.setPen(QPen(QColor("#8f111d"), 1.5))
        p.drawPath(cap)

        # Detalhe branco frontal
        p.setBrush(QColor("#ffffff"))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QRectF(36.5, 16, 7, 5))

        # Aba do boné
        visor = QPainterPath()
        visor.moveTo(18, 25.5)
        visor.quadTo(40, 21, 63, 26.5)
        visor.quadTo(40, 29.5, 18, 25.5)
        p.setBrush(QColor("#ff4757"))
        p.setPen(QPen(QColor("#8f111d"), 1.3))
        p.drawPath(visor)


def face_level_3(size: int = 80) -> QPixmap:
    """Desenha a face de um chimpanzé."""
    pixmap, p = _create_canvas(size)
    _draw_avatar_badge(p, MUTED)
    _draw_chimp_base(p, with_cap=False)
    p.end()
    return pixmap


def face_level_4(size: int = 80) -> QPixmap:
    """Desenha a face de um chimpanzé de boné vermelho."""
    pixmap, p = _create_canvas(size)
    _draw_avatar_badge(p, RED)
    _draw_chimp_base(p, with_cap=True)
    p.end()
    return pixmap


def face_level_5(size: int = 80) -> QPixmap:
    """Desenha a face de Homer Simpson."""
    pixmap, p = _create_canvas(size)
    _draw_avatar_badge(p, QColor("#ffd90f"))

    skin = QColor("#ffd90f")
    beard = QColor("#d4b475")
    outline = QColor("#4a3b00")

    # Orelha esquerda
    p.setBrush(skin)
    p.setPen(QPen(outline, 1.4))
    p.drawEllipse(QRectF(17, 38, 8, 10))

    # Orelha direita
    p.setBrush(skin)
    p.setPen(QPen(outline, 1.4))
    p.drawEllipse(QRectF(55, 38, 8, 10))

    # Cabeça alongada icônica
    p.setBrush(skin)
    p.setPen(QPen(outline, 1.6))
    p.drawRoundedRect(QRectF(22, 14, 36, 52), 18, 18)

    # Dois fios de cabelo no topo
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor("#1a1a1a"), 1.6))
    p.drawArc(QRectF(33, 9, 10, 10), 0, 180 * 16)
    p.drawArc(QRectF(38, 10, 10, 10), 0, 180 * 16)

    # M lateral de cabelo sobre a orelha
    hair_m = QPainterPath()
    hair_m.moveTo(19, 36)
    hair_m.lineTo(22, 31)
    hair_m.lineTo(24.5, 36)
    hair_m.lineTo(27, 31)
    hair_m.lineTo(29, 36)
    p.drawPath(hair_m)

    # Barba por fazer (focinho oval)
    p.setBrush(beard)
    p.setPen(QPen(outline, 1.4))
    p.drawEllipse(QRectF(23, 42, 35, 23))

    # Sorriso bobo
    mouth = QPainterPath()
    mouth.moveTo(29, 53)
    mouth.quadTo(41, 60, 52, 52)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(outline, 1.6, Qt.SolidLine, Qt.RoundCap))
    p.drawPath(mouth)

    # Olhos grandes esbugalhados
    p.setBrush(QColor("#ffffff"))
    p.setPen(QPen(outline, 1.5))
    p.drawEllipse(QRectF(26, 28, 13.5, 13.5))
    p.drawEllipse(QRectF(39.5, 28, 13.5, 13.5))

    # Pupilas levemente desalinhadas
    p.setBrush(QColor("#111111"))
    p.setPen(Qt.NoPen)
    p.drawEllipse(QRectF(31.5, 33.5, 3.2, 3.2))
    p.drawEllipse(QRectF(45.5, 33.0, 3.2, 3.2))

    # Nariz
    p.setBrush(skin)
    p.setPen(QPen(outline, 1.4))
    p.drawEllipse(QRectF(37, 39, 9, 7))

    p.end()
    return pixmap


def face_level_6(size: int = 80) -> QPixmap:
    """Desenha a face de um simples homem."""
    pixmap, p = _create_canvas(size)
    _draw_avatar_badge(p, BLUE)

    skin = QColor("#f2c29b")
    hair = QColor("#4b3621")
    outline = QColor("#3d2817")

    # Pescoço e gola simples
    p.setBrush(skin)
    p.setPen(QPen(outline, 1.3))
    p.drawRect(QRectF(33, 51, 14, 11))

    shirt = QPainterPath()
    shirt.moveTo(20, 68)
    shirt.quadTo(40, 58, 60, 68)
    shirt.lineTo(56, 72)
    shirt.lineTo(24, 72)
    shirt.closeSubpath()
    p.setBrush(QColor("#2c5e8a"))
    p.drawPath(shirt)

    # Orelhas
    p.setBrush(skin)
    p.drawEllipse(QRectF(18, 31, 6, 10))
    p.drawEllipse(QRectF(56, 31, 6, 10))

    # Rosto oval
    p.setBrush(skin)
    p.setPen(QPen(outline, 1.5))
    p.drawEllipse(QRectF(22, 15, 36, 42))

    # Cabelo castanho curto
    hair_path = QPainterPath()
    hair_path.moveTo(22, 31)
    hair_path.cubicTo(20, 11, 60, 11, 58, 31)
    hair_path.quadTo(54, 20, 40, 20)
    hair_path.quadTo(26, 20, 22, 31)
    p.setBrush(hair)
    p.setPen(QPen(outline, 1.3))
    p.drawPath(hair_path)

    # Sobrancelhas
    p.setPen(QPen(hair, 1.8, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(28, 29), QPointF(36, 29))
    p.drawLine(QPointF(44, 29), QPointF(52, 29))

    # Olhos
    p.setBrush(QColor("#ffffff"))
    p.setPen(QPen(outline, 1.0))
    p.drawEllipse(QRectF(29, 31, 6.5, 5.0))
    p.drawEllipse(QRectF(44.5, 31, 6.5, 5.0))

    p.setBrush(QColor("#2c3e50"))
    p.setPen(Qt.NoPen)
    p.drawEllipse(QRectF(31, 32.2, 2.8, 2.8))
    p.drawEllipse(QRectF(46.5, 32.2, 2.8, 2.8))

    # Nariz simples
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor("#b8835a"), 1.4, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(40, 33), QPointF(39, 41))
    p.drawLine(QPointF(39, 41), QPointF(42, 41))

    # Sorriso discreto
    smile = QPainterPath()
    smile.moveTo(34, 47)
    smile.quadTo(40, 50.5, 46, 47)
    p.setPen(QPen(QColor("#8c4a3c"), 1.6, Qt.SolidLine, Qt.RoundCap))
    p.drawPath(smile)

    p.end()
    return pixmap


def _draw_clark_kent_base(p: QPainter, with_glasses: bool = False):
    """Base vetorial compartilhada para Clark Kent (levels 7 e 8)."""
    skin = QColor("#f3c39c")
    hair = QColor("#121926")
    outline = QColor("#1d2636")

    # Pescoço e traje (uniforme azul ou terno com gravata)
    p.setBrush(skin)
    p.setPen(QPen(outline, 1.3))
    p.drawRect(QRectF(33, 51, 14, 11))

    if with_glasses:
        # Terno repórter Planeta Diário
        suit = QPainterPath()
        suit.moveTo(19, 69)
        suit.quadTo(40, 58, 61, 69)
        suit.lineTo(56, 72)
        suit.lineTo(24, 72)
        suit.closeSubpath()
        p.setBrush(QColor("#243447"))
        p.drawPath(suit)

        # Camisa branca e gravata vermelha
        collar = QPainterPath()
        collar.moveTo(33, 60)
        collar.lineTo(40, 71)
        collar.lineTo(47, 60)
        collar.closeSubpath()
        p.setBrush(QColor("#ffffff"))
        p.drawPath(collar)

        tie = QPainterPath()
        tie.moveTo(38.5, 62)
        tie.lineTo(41.5, 62)
        tie.lineTo(42.5, 71)
        tie.lineTo(37.5, 71)
        tie.closeSubpath()
        p.setBrush(QColor("#d62828"))
        p.setPen(Qt.NoPen)
        p.drawPath(tie)
    else:
        # Uniforme azul do Superman com gola vermelha/amarela
        suit = QPainterPath()
        suit.moveTo(19, 69)
        suit.quadTo(40, 58, 61, 69)
        suit.lineTo(56, 72)
        suit.lineTo(24, 72)
        suit.closeSubpath()
        p.setBrush(QColor("#1565c0"))
        p.drawPath(suit)

        emblem = QPainterPath()
        emblem.moveTo(33, 64)
        emblem.lineTo(47, 64)
        emblem.lineTo(40, 71)
        emblem.closeSubpath()
        p.setBrush(QColor("#ffd60a"))
        p.setPen(QPen(QColor("#d62828"), 1.3))
        p.drawPath(emblem)

    # Orelhas
    p.setBrush(skin)
    p.setPen(QPen(outline, 1.3))
    p.drawEllipse(QRectF(18, 31, 5.5, 10))
    p.drawEllipse(QRectF(56.5, 31, 5.5, 10))

    # Maxilar quadrado heroico
    jaw = QPainterPath()
    jaw.moveTo(22, 20)
    jaw.lineTo(58, 20)
    jaw.lineTo(57, 42)
    jaw.quadTo(53, 55, 40, 56)
    jaw.quadTo(27, 55, 23, 42)
    jaw.closeSubpath()
    p.setBrush(skin)
    p.setPen(QPen(outline, 1.5))
    p.drawPath(jaw)

    # Cabelo preto com topete e o famoso cacho "S" na testa
    hair_path = QPainterPath()
    hair_path.moveTo(21, 31)
    hair_path.cubicTo(19, 9, 61, 9, 59, 31)
    hair_path.quadTo(55, 19, 42, 19)
    hair_path.quadTo(26, 19, 21, 31)
    p.setBrush(hair)
    p.setPen(QPen(outline, 1.3))
    p.drawPath(hair_path)

    # Cacho icônico na testa
    curl = QPainterPath()
    curl.moveTo(41, 18)
    curl.cubicTo(37, 21, 38, 25, 42, 24)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(hair, 2.2, Qt.SolidLine, Qt.RoundCap))
    p.drawPath(curl)

    # Sobrancelhas firmes
    p.setPen(QPen(hair, 2.0, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(27, 28.5), QPointF(36, 29.5))
    p.drawLine(QPointF(44, 29.5), QPointF(53, 28.5))

    # Olhos azuis
    p.setBrush(QColor("#ffffff"))
    p.setPen(QPen(outline, 1.0))
    p.drawEllipse(QRectF(28.5, 31, 6.8, 4.8))
    p.drawEllipse(QRectF(44.7, 31, 6.8, 4.8))

    p.setBrush(QColor("#1e88e5"))
    p.setPen(Qt.NoPen)
    p.drawEllipse(QRectF(30.6, 32.1, 2.8, 2.8))
    p.drawEllipse(QRectF(46.8, 32.1, 2.8, 2.8))

    # Nariz esculpido
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor("#b8835a"), 1.4, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(40, 32), QPointF(39, 41))
    p.drawLine(QPointF(39, 41), QPointF(42, 41))

    # Sorriso confiante
    smile = QPainterPath()
    smile.moveTo(33, 47)
    smile.quadTo(40, 50.5, 47, 47)
    p.setPen(QPen(QColor("#7a3e33"), 1.6, Qt.SolidLine, Qt.RoundCap))
    p.drawPath(smile)

    # Óculos grossos de Clark Kent (level 8)
    if with_glasses:
        p.setBrush(QColor(210, 240, 255, 45))
        p.setPen(QPen(QColor("#11161f"), 2.1))
        p.drawRoundedRect(QRectF(25.5, 28.5, 12.0, 9.5), 2.2, 2.2)
        p.drawRoundedRect(QRectF(42.5, 28.5, 12.0, 9.5), 2.2, 2.2)
        p.drawLine(QPointF(37.5, 32.5), QPointF(42.5, 32.5))
        p.drawLine(QPointF(22.5, 31.5), QPointF(25.5, 32.0))
        p.drawLine(QPointF(54.5, 32.0), QPointF(57.5, 31.5))


def face_level_7(size: int = 80) -> QPixmap:
    """Desenha a face de Clark Kent (Superman) SEM óculos."""
    pixmap, p = _create_canvas(size)
    _draw_avatar_badge(p, CYAN)
    _draw_clark_kent_base(p, with_glasses=False)
    p.end()
    return pixmap


def face_level_8(size: int = 80) -> QPixmap:
    """Desenha a face de Clark Kent COM óculos."""
    pixmap, p = _create_canvas(size)
    _draw_avatar_badge(p, AQUA)
    _draw_clark_kent_base(p, with_glasses=True)
    p.end()
    return pixmap


def face_level_9(size: int = 80) -> QPixmap:
    """Desenha a face do Professor Farnsworth (cientista de Futurama)."""
    pixmap, p = _create_canvas(size)
    _draw_avatar_badge(p, MAGENTA)

    skin = QColor("#f5cba7")
    outline = QColor("#4d3319")

    # Jaleco branco de cientista
    coat = QPainterPath()
    coat.moveTo(19, 69)
    coat.quadTo(40, 57, 61, 69)
    coat.lineTo(56, 72)
    coat.lineTo(24, 72)
    coat.closeSubpath()
    p.setBrush(QColor("#f4f7fa"))
    p.setPen(QPen(QColor("#8da8bc"), 1.4))
    p.drawPath(coat)

    # Cabeça careca alongada e curva
    p.setBrush(skin)
    p.setPen(QPen(outline, 1.5))
    p.drawEllipse(QRectF(23, 10, 34, 48))

    # Orelhas nas laterais
    p.setBrush(skin)
    p.setPen(QPen(outline, 1.4))
    p.drawEllipse(QRectF(18, 28, 6, 8))
    p.drawEllipse(QRectF(56, 28, 6, 8))

    # Rugas na testa
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor("#b88761"), 1.1))
    p.drawArc(QRectF(31, 17, 18, 6), 0, 180 * 16)
    p.drawArc(QRectF(33, 21, 14, 5), 0, 180 * 16)

    # Nariz grande e proeminente
    nose = QPainterPath()
    nose.moveTo(39, 33)
    nose.quadTo(45, 40, 38, 44)
    p.setBrush(skin)
    p.setPen(QPen(outline, 1.4, Qt.SolidLine, Qt.RoundCap))
    p.drawPath(nose)

    # Boca senil / pensativa
    mouth = QPainterPath()
    mouth.moveTo(32, 50)
    mouth.quadTo(40, 48, 48, 51)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(outline, 1.4, Qt.SolidLine, Qt.RoundCap))
    p.drawPath(mouth)

    # Óculos gigantes de fundo de garrafa (marca registrada)
    p.setBrush(QColor("#ffffff"))
    p.setPen(QPen(QColor("#2b3642"), 2.2))
    p.drawEllipse(QRectF(23, 24, 16, 16))
    p.drawEllipse(QRectF(41, 24, 16, 16))
    p.drawLine(QPointF(39, 31.5), QPointF(41, 31.5))

    # Reflexo nas lentes grossas
    p.setPen(QPen(QColor("#90e0ef"), 1.3, Qt.SolidLine, Qt.RoundCap))
    p.drawArc(QRectF(25.5, 26.5, 11, 11), 40 * 16, 80 * 16)
    p.drawArc(QRectF(43.5, 26.5, 11, 11), 40 * 16, 80 * 16)

    # Pupilas minúsculas atrás das lentes
    p.setBrush(QColor("#111111"))
    p.setPen(Qt.NoPen)
    p.drawEllipse(QRectF(30.2, 31.2, 2.3, 2.3))
    p.drawEllipse(QRectF(48.2, 31.2, 2.3, 2.3))

    p.end()
    return pixmap


def face_level_10(size: int = 80) -> QPixmap:
    """Desenha a face de um alienígena."""
    pixmap, p = _create_canvas(size)
    _draw_avatar_badge(p, QColor("#39ff14"))

    # Crânio clássico Grey / Neon Alien
    head = QPainterPath()
    head.moveTo(40, 14)
    head.cubicTo(62, 14, 63, 35, 53, 50)
    head.quadTo(45, 63, 40, 64)
    head.quadTo(35, 63, 27, 50)
    head.cubicTo(17, 35, 18, 14, 40, 14)
    head.closeSubpath()

    grad = QLinearGradient(40, 14, 40, 64)
    grad.setColorAt(0.0, QColor("#7cf59b"))
    grad.setColorAt(0.6, QColor("#38c96b"))
    grad.setColorAt(1.0, QColor("#1b7a43"))

    p.setBrush(QBrush(grad))
    p.setPen(QPen(QColor("#0f4d28"), 1.6))
    p.drawPath(head)

    # Olhos amendoados negros gigantes
    left_eye = QPainterPath()
    left_eye.moveTo(23, 34)
    left_eye.cubicTo(24, 27, 35, 31, 37, 41)
    left_eye.cubicTo(32, 45, 22, 41, 23, 34)
    left_eye.closeSubpath()

    right_eye = QPainterPath()
    right_eye.moveTo(57, 34)
    right_eye.cubicTo(56, 27, 45, 31, 43, 41)
    right_eye.cubicTo(48, 45, 58, 41, 57, 34)
    right_eye.closeSubpath()

    p.setBrush(QColor("#060b12"))
    p.setPen(QPen(QColor("#65f5d0"), 1.0))
    p.drawPath(left_eye)
    p.drawPath(right_eye)

    # Brilho cósmico nos olhos
    p.setBrush(QColor("#9affeb"))
    p.setPen(Qt.NoPen)
    p.drawEllipse(QRectF(26.5, 33, 3.2, 2.0))
    p.drawEllipse(QRectF(50.3, 33, 3.2, 2.0))

    # Fendas nasais sutis
    p.setPen(QPen(QColor("#0f4d28"), 1.3, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(38.2, 49), QPointF(38.8, 51.5))
    p.drawLine(QPointF(41.8, 49), QPointF(41.2, 51.5))

    # Boca telepática minimalista
    mouth = QPainterPath()
    mouth.moveTo(35, 56)
    mouth.quadTo(40, 58.2, 45, 56)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor("#0f4d28"), 1.5, Qt.SolidLine, Qt.RoundCap))
    p.drawPath(mouth)

    p.end()
    return pixmap


AVATAR_DRAWERS = {
    3: face_level_3,
    4: face_level_4,
    5: face_level_5,
    6: face_level_6,
    7: face_level_7,
    8: face_level_8,
    9: face_level_9,
    10: face_level_10,
}


class LevelsAndAvatarsModal(QDialog):
    """Quadro modal centralizado exibindo todos os níveis, peças, avatares e aprovados."""

    def __init__(self, parent=None, width=600, height=750, avatar_size=56,
                 passed_counts: dict[int, int] | None = None,
                 scores_path: Path | str | None = None):
        super().__init__(parent)
        self.setWindowTitle("Levels and Avatars")
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setWindowModality(Qt.ApplicationModal)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(width, height)

        self.overlay = None
        self.passed_counts = load_passed_counts(scores_path)
        if passed_counts:
            for lvl, count in passed_counts.items():
                if lvl in self.passed_counts:
                    self.passed_counts[lvl] = int(count)

        # Container principal neon
        self.container = QFrame(self)
        self.container.setGeometry(0, 0, width, height)
        self.container.setObjectName("levelsModalContainer")
        self.container.setStyleSheet("""
            QFrame#levelsModalContainer {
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

        main_layout = QVBoxLayout(self.container)
        main_layout.setContentsMargins(22, 15, 22, 20)
        main_layout.setSpacing(12)

        # Cabeçalho apenas com título e botão X no canto
        header = QHBoxLayout()
        title_label = QLabel("Levels and Avatars")
        title_label.setFont(QFont("Segoe UI", 13, QFont.Bold))
        title_label.setStyleSheet("color: #36e6df; border: none;")
        header.addWidget(title_label)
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
        main_layout.addLayout(header)

        # Separador neon
        separator = QFrame()
        separator.setFixedHeight(1)
        separator.setStyleSheet("background: #28516a; border: none;")
        main_layout.addWidget(separator)

        table_layout = QVBoxLayout()
        table_layout.setContentsMargins(2, 2, 2, 2)
        table_layout.setSpacing(7)

        # Cabeçalho das colunas da tabela
        col_header = QHBoxLayout()
        col_header.setContentsMargins(14, 0, 16, 2)
        col_header.setSpacing(14)

        hdr_avatar = QLabel("AVATAR")
        hdr_avatar.setFixedWidth(avatar_size)
        hdr_avatar.setAlignment(Qt.AlignCenter)
        hdr_avatar.setFont(QFont("Consolas", 8, QFont.Bold))
        hdr_avatar.setStyleSheet("color: #36e6df; border: none;")

        hdr_pieces = QLabel("DISKS")
        hdr_pieces.setFixedWidth(105)
        hdr_pieces.setAlignment(Qt.AlignCenter)
        hdr_pieces.setFont(QFont("Consolas", 8, QFont.Bold))
        hdr_pieces.setStyleSheet("color: #36e6df; border: none;")

        hdr_rank = QLabel("LEVEL TITLE")
        hdr_rank.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        hdr_rank.setFont(QFont("Consolas", 8, QFont.Bold))
        hdr_rank.setStyleSheet("color: #36e6df; border: none;")

        hdr_cleared = QLabel("CLEARED")
        hdr_cleared.setFixedWidth(80)
        hdr_cleared.setAlignment(Qt.AlignCenter)
        hdr_cleared.setFont(QFont("Consolas", 8, QFont.Bold))
        hdr_cleared.setStyleSheet("color: #36e6df; border: none;")

        col_header.addWidget(hdr_avatar)
        col_header.addWidget(hdr_pieces)
        col_header.addWidget(hdr_rank, 1)
        col_header.addWidget(hdr_cleared)
        table_layout.addLayout(col_header)

        self.cleared_labels: dict[int, QLabel] = {}

        # Linhas da tabela: <imagem> | <N pieces> | <Título em Inglês> | <Inteiro: Cleared>
        for level in range(3, 11):
            row_frame = QFrame()
            row_frame.setStyleSheet("""
                QFrame {
                    background: #091725;
                    border: 1px solid #1e3b50;
                    border-radius: 9px;
                }
            """)

            row_layout = QHBoxLayout(row_frame)
            row_layout.setContentsMargins(14, 6, 16, 6)
            row_layout.setSpacing(14)

            # Coluna 1: Avatar escalado
            avatar_label = QLabel()
            avatar_label.setFixedSize(avatar_size, avatar_size)
            avatar_label.setAlignment(Qt.AlignCenter)
            avatar_label.setStyleSheet("background: transparent; border: none;")
            avatar_label.setPixmap(AVATAR_DRAWERS[level](avatar_size))

            # Coluna 2: Quantidade de peças
            pieces_label = QLabel(f"{level} pieces")
            pieces_label.setFixedWidth(105)
            pieces_label.setAlignment(Qt.AlignCenter)
            pieces_label.setFont(QFont("Consolas", 11, QFont.Bold))
            pieces_label.setStyleSheet("color: #65f5d0; background: transparent; border: none;")

            # Coluna 3: Título do nível em inglês (UCFirst)
            rank_label = QLabel(LEVEL_TITLES[level])
            rank_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            rank_label.setFont(QFont("Segoe UI", 12, QFont.Bold))
            rank_label.setStyleSheet("color: #e7f5ff; background: transparent; border: none;")

            # Coluna 4: Quantidade de usuários que passaram no nível (default 0)
            cleared_label = QLabel(str(self.passed_counts[level]))
            cleared_label.setFixedWidth(80)
            cleared_label.setAlignment(Qt.AlignCenter)
            cleared_label.setFont(QFont("Consolas", 12, QFont.Bold))
            cleared_label.setStyleSheet("color: #d34cff; background: transparent; border: none;")
            self.cleared_labels[level] = cleared_label

            row_layout.addWidget(avatar_label)
            row_layout.addWidget(pieces_label)
            row_layout.addWidget(rank_label, 1)
            row_layout.addWidget(cleared_label)

            table_layout.addWidget(row_frame)

        table_layout.addStretch()
        main_layout.addLayout(table_layout, 1)

    def showEvent(self, event):
        super().showEvent(event)
        parent = self.parentWidget()

        if parent:
            central = parent.centralWidget() if hasattr(parent, "centralWidget") else None
            if central:
                if self.overlay is None:
                    self.overlay = QWidget(central)
                    self.overlay.setStyleSheet("background-color: rgba(0, 0, 0, 165); border: none;")
                self.overlay.setGeometry(central.rect())
                self.overlay.show()
                self.overlay.raise_()

            center = parent.mapToGlobal(parent.rect().center())
            self.move(
                center.x() - self.width() // 2,
                center.y() - self.height() // 2
            )
        else:
            screen = QApplication.primaryScreen()
            if screen:
                geom = screen.availableGeometry()
                self.move(
                    geom.center().x() - self.width() // 2,
                    geom.center().y() - self.height() // 2
                )

        self.raise_()

    def done(self, result):
        if self.overlay is not None:
            self.overlay.hide()
        super().done(result)


def show_levels_and_avatars(parent=None, avatar_size=56,
                            passed_counts: dict[int, int] | None = None,
                            scores_path: Path | str | None = None):
    """Função utilitária para abrir o modal dentro de hanoi_neon.py ou standalone."""
    modal = LevelsAndAvatarsModal(
        parent=parent,
        avatar_size=avatar_size,
        passed_counts=passed_counts,
        scores_path=scores_path,
    )
    return modal.exec()

def get_level_avatar(level: int, size: int = 80) -> QPixmap:
    """Seleciona e retorna o QPixmap da face_level_* correspondente ao nível (3..10)."""
    drawers = {
        3: face_level_3,
        4: face_level_4,
        5: face_level_5,
        6: face_level_6,
        7: face_level_7,
        8: face_level_8,
        9: face_level_9,
        10: face_level_10,
    }
    return drawers[level](size)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    show_levels_and_avatars()
