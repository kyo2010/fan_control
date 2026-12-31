"""
Иконка в системном трее: Fan Control GUI.

Зелёный вентилятор  - подключение к Arduino активно
Красный вентилятор  - нет связи

(Мигание «зелёного диода» - это светодиод на самой Arduino, пин 13;
трей-иконка статичная.)

Требуется pystray + Pillow + gir1.2-ayatanaappindicator3-0.1.
Если библиотеки недоступны - GUI работает без трей-иконки
(импортируется через try/except в gui_control.py).
"""
import threading

try:
    import pystray
    from pystray import MenuItem as Item
    TRAY_OK = True
except Exception:
    TRAY_OK = False

try:
    from PIL import Image, ImageDraw
    PIL_OK = True
except Exception:
    PIL_OK = False

GREEN = (60, 180, 75)     # подключено
RED = (220, 50, 47)       # нет связи


def make_fan_icon(color):
    """Простая иконка-вентилятор указанным цветом (64x64, RGBA)."""
    if not PIL_OK:
        return None
    S = 64
    img = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = cy = S // 2
    col = tuple(color) + (255,)
    # 3 лепестка-лопасти
    for ang in (90, 210, 330):
        d.pieslice([cx - 27, cy - 27, cx + 27, cy + 27],
                   ang - 42, ang + 42, fill=col)
    # ступица и ободок
    d.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], fill=(240, 240, 240, 255))
    d.ellipse([cx - 30, cy - 30, cx + 30, cy + 30],
              outline=col, width=3)
    return img


class FanTray:
    """Иконка трея с меню «Показать» / «Выход» и сменой цвета по связи."""

    def __init__(self, on_show, on_quit):
        self._on_show = on_show
        self._on_quit = on_quit
        self._icon = None

    def start(self):
        """Запустить иконку в отдельном потоке. True если запущена."""
        if not (TRAY_OK and PIL_OK):
            return False
        menu = pystray.Menu(
            Item('Показать', lambda icon, item: self._on_show(), default=True),
            Item('Выход', lambda icon, item: self._on_quit()),
        )
        self._icon = pystray.Icon(
            'fan_control', make_fan_icon(RED), 'Fan Control - нет связи', menu)
        threading.Thread(target=self._icon.run, daemon=True).start()
        return True

    def set_connected(self, connected):
        """Сменить иконку: зелёный вентилятор / красный."""
        if self._icon is None:
            return
        try:
            self._icon.icon = make_fan_icon(GREEN if connected else RED)
            self._icon.title = ('Fan Control - подключено' if connected
                                else 'Fan Control - нет связи')
        except Exception:
            pass

    def stop(self):
        if self._icon is not None:
            try:
                self._icon.stop()
            except Exception:
                pass
            self._icon = None
