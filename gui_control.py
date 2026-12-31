#!/usr/bin/env python3
"""
Fan Control GUI - Martech DF1203812B2FN (майнинг-вентилятор 12V 4.5A)

Схема: Intel 4-wire, БЕЗ MOSFET, напрямую:
  D9 --------> синий провод (PWM вход, 25 кГц, БЕЗ резистора)
  D3 --------> жёлтый провод (FG тахометр)
  Красный/Чёрный -> +12V/GND БП (общая земля с Arduino!)

Протокол: SET <0-100>, MAX <10-100>, GETMAX, AUTO <0|1>, GETAUTO,
STATUS, STATUS2, ON, OFF, STOP

Полная спецификация: SPECIFICATION.md
"""

import tkinter as tk
from tkinter import ttk, messagebox
import serial
import serial.tools.list_ports
import threading
import time
import json
import queue
import subprocess
import sys
import os
import socket
import fcntl
from pathlib import Path

try:
    from tray_icon import FanTray, TRAY_OK, PIL_OK
except Exception:
    FanTray = None
    TRAY_OK = PIL_OK = False

_lock_file = None   # держим открытым до выхода (блокировка от 2-го экземпляра)
AUTOSTART_FILE = Path.home() / '.config' / 'autostart' / 'fan-control-gui.desktop'
STATUS_SOCKET = '/tmp/fan_control_status.sock'   # сокет статуса для fan_control_status.sh
AUTO_MIN_PCT = 14   # минимальная скорость в авто-режиме (шкала 0-100)


class ArduinoController:
    def __init__(self):
        self.serial_conn = None
        self.connected = False
        self.lock = threading.Lock()
        self.rx_queue = queue.Queue()
        self._reader_thread = None
        self._stop_event = threading.Event()
        self._awaiting = threading.Event()
        self.config_file = Path(__file__).resolve().parent / 'gui_control.json'
        self.config_data = self._load_config()
        self.saved_port = self.config_data.get('last_port')
        self.on_heartbeat = None
        self.on_message = None
        self.on_lost = None        # колбэк: связь потерялась не по нашей команде

    def _load_config(self):
        try:
            if self.config_file.exists():
                with open(self.config_file) as f:
                    return json.load(f)
        except Exception:
            pass
        # Одноразовая миграция со старого расположения конфига
        # (~/.arduino_d9_control_config.json -> gui_control.json рядом
        # со скриптом): копируем значения, старый файл помечаем .migrated
        try:
            legacy = Path.home() / '.arduino_d9_control_config.json'
            if legacy.exists():
                with open(legacy) as f:
                    data = json.load(f)
                with open(self.config_file, 'w') as f:
                    json.dump(data, f)
                legacy.rename(str(legacy) + '.migrated')
                return data
        except Exception:
            pass
        return {}

    def _save_config(self):
        try:
            with open(self.config_file, 'w') as f:
                json.dump(self.config_data, f)
        except Exception:
            pass

    def _save_port(self, port):
        self.config_data['last_port'] = port
        self.saved_port = port   # сторож переподключения ищет с этого порта
        self._save_config()

    def list_ports(self):
        return [p.device for p in serial.tools.list_ports.comports()]

    def connect(self, port, baudrate=9600, save=True):
        # Открываем порт без дёргания DTR/RTS - чтобы не перезагружать
        # Arduino при каждом открытии GUI (вентилятор не дёргается)
        self.serial_conn = serial.Serial()
        self.serial_conn.port = port
        self.serial_conn.baudrate = baudrate
        self.serial_conn.timeout = 0.2
        self.serial_conn.dtr = False
        self.serial_conn.rts = False
        self.serial_conn.open()
        self.connected = True
        if save:
            self._save_port(port)
        time.sleep(2)
        self.serial_conn.reset_input_buffer()
        self._stop_event.clear()
        self._reader_thread = threading.Thread(target=self._reader, daemon=True)
        self._reader_thread.start()

    def _reader(self):
        lost = False
        while not self._stop_event.is_set() and self.connected:
            try:
                if not self.serial_conn or not self.serial_conn.is_open:
                    lost = True
                    break
                raw = self.serial_conn.readline()
                if not raw:
                    continue
                line = raw.decode(errors='ignore').strip()
                if not line:
                    continue
                if self._awaiting.is_set():
                    self._awaiting.clear()
                    self.rx_queue.put(line)
                elif line == 'OK':
                    if self.on_heartbeat:
                        self.on_heartbeat(line)
                else:
                    self.rx_queue.put(line)
                    if self.on_message:
                        self.on_message(line)
            except Exception:
                lost = True
                break
        # Связь потерялась не по нашей команде (кабель выдернули и т.п.) -
        # Сообщить GUI: он покажет состояние и запустит поиск порта
        if lost and not self._stop_event.is_set():
            self.connected = False
            if self.serial_conn:
                try:
                    self.serial_conn.close()
                except Exception:
                    pass
            if self.on_lost:
                try:
                    self.on_lost()
                except Exception:
                    pass

    def ping(self):
        """PING Arduino (без ответа): по нему прошивка мигает диодом,
        пока GUI жив. Пишем под локом, но НЕ ставим _awaiting - ответа
        не будет, а чужую строку в очередь нельзя."""
        if not self.connected or not self.serial_conn:
            return
        try:
            with self.lock:
                if self.serial_conn.is_open:
                    self.serial_conn.write(b'PING\n')
        except Exception:
            pass

    def disconnect(self):
        self.connected = False
        self._stop_event.set()
        if self.serial_conn and self.serial_conn.is_open:
            try:
                self.serial_conn.close()
            except Exception:
                pass
        while not self.rx_queue.empty():
            try:
                self.rx_queue.get_nowait()
            except queue.Empty:
                break

    def send(self, command, timeout=0.6):
        if not self.connected or not self.serial_conn:
            raise ConnectionError('Не подключено к Arduino')
        with self.lock:
            while not self.rx_queue.empty():
                try:
                    self.rx_queue.get_nowait()
                except queue.Empty:
                    break
            self.serial_conn.write((command + '\n').encode())
            self._awaiting.set()
            try:
                return self.rx_queue.get(timeout=timeout)
            except queue.Empty:
                return ''


class FanGUI:
    def __init__(self, root):
        self.root = root
        self.root.title('Fan Control - Martech DF1203812B2FN (PWM 25 kHz)')
        self.root.geometry('560x600')
        self.root.minsize(480, 400)

        self.ctrl = ArduinoController()
        self.ctrl.on_heartbeat = self._on_heartbeat
        self.ctrl.on_message = self._on_message
        self.ctrl.on_lost = self._on_connection_lost

        self.speed = tk.IntVar(value=AUTO_MIN_PCT)
        self.auto_temp = tk.BooleanVar(value=False)
        self.max_pct = tk.IntVar(value=100)  # макс. мощность (устанавливается на Arduino)
        self._auto_stop = threading.Event()
        self._srv_stop = threading.Event()     # остановка сокета статуса
        self._auto_thread = None            # поток авто-режима (если жив)
        self._last_auto_pct = None           # последняя скорость, отправленная авто-режимом
        self._last_sent_pct = None           # последняя скорость, известная Arduino
        self._slider_job = None              # debounce-таймер ползунка
        self._conn_busy = threading.Lock()   # одно подключение за раз
        self._reconnect = threading.Event()  # нужен поиск/переподключение
        self._reconnect.set()                # при старте-connect уже нужен
        self._search_announced = False       # «Arduino не найдена» - один раз
        self._last_rpm = None                # последние RPM (для файла состояния)
        self._last_fan_max = None            # макс. мощность (для файла состояния)
        self.autostart_var = tk.BooleanVar(value=AUTOSTART_FILE.exists())
        self.autoconnect_var = tk.BooleanVar(
            value=self.ctrl.config_data.get('auto_connect', True))
        self.tray = None
        self._setup_ui()
        self._refresh_ports()
        # Закрытие окна = сворачивание в трей (выход - только из меню трея)
        self.root.protocol('WM_DELETE_WINDOW', self._on_close)
        if FanTray:
            self.tray = FanTray(on_show=self._tray_show,
                                on_quit=self._tray_quit)
            self.tray.start()
        # Сокет статуса: fan_control_status.sh забирает все параметры отсюда
        threading.Thread(target=self._status_server, daemon=True).start()
        # PING каждые 3 сек: диод на Arduino мигает, пока GUI на связи
        threading.Thread(target=self._ping_loop, daemon=True).start()
        # Автоподключение к сохранённому порту через мгновение после старта
        self.root.after(800, self._auto_connect)
        # Сторож: если стоит галочка «Автоконнект» и нет связи -
        # искать Arduino на всех портах каждые 2 сек
        threading.Thread(target=self._reconnect_watch, daemon=True).start()

    def _setup_ui(self):
        conn = ttk.LabelFrame(self.root, text='Подключение', padding=10)
        conn.pack(fill='x', padx=10, pady=5)
        ttk.Label(conn, text='Порт:').grid(row=0, column=0)
        self.port_combo = ttk.Combobox(conn, width=18)
        self.port_combo.grid(row=0, column=1, padx=5)
        ttk.Button(conn, text='Обновить', command=self._refresh_ports).grid(row=0, column=2, padx=5)
        self.connect_btn = ttk.Button(conn, text='Подключить', command=self._toggle)
        self.connect_btn.grid(row=0, column=3, padx=5)
        ttk.Checkbutton(conn, text='Автоконнект (искать Arduino на всех портах)',
                        variable=self.autoconnect_var,
                        command=self._toggle_autoconnect).grid(
                            row=1, column=0, columnspan=4, sticky='w', pady=(6, 0))

        ast = ttk.Frame(self.root)
        ast.pack(fill='x', padx=12)
        ttk.Checkbutton(ast, text='Запускать при входе в систему',
                        variable=self.autostart_var,
                        command=self._toggle_autostart).pack(side='left')

        ctrl = ttk.LabelFrame(self.root, text='Скорость вентилятора', padding=10)
        ctrl.pack(fill='x', padx=10, pady=5)

        self.speed_slider = ttk.Scale(ctrl, from_=0, to=100, orient='horizontal',
                                      variable=self.speed, command=self._on_speed)
        self.speed_slider.pack(fill='x', pady=2)

        row = ttk.Frame(ctrl)
        row.pack(fill='x')
        self.speed_label = ttk.Label(row, text=f'Скорость: {AUTO_MIN_PCT}%', font=('Arial', 12, 'bold'))
        self.speed_label.pack(side='left')
        self.rpm_label = tk.Label(row, text='RPM: ----', font=('Arial', 12, 'bold'), fg='blue')
        self.rpm_label.pack(side='left', padx=20)

        btns = ttk.Frame(ctrl)
        btns.pack(pady=8)
        ttk.Button(btns, text='ON (100%)', command=self._on).pack(side='left', padx=3)
        ttk.Button(btns, text='OFF (0%)', command=self._off).pack(side='left', padx=3)
        ttk.Button(btns, text='STATUS', command=self._status).pack(side='left', padx=3)
        ttk.Button(btns, text='RPM', command=self._rpm).pack(side='left', padx=3)

        auto = ttk.Frame(ctrl)
        auto.pack(fill='x', pady=2)
        ttk.Checkbutton(auto, text='Режим мониторинга GPU',
                        variable=self.auto_temp, command=self._toggle_auto).pack(side='left')
        self.gpu_label = tk.Label(auto, text='GPU: --', font=('Arial', 11, 'bold'), fg='gray')
        self.gpu_label.pack(side='right')

        maxf = ttk.LabelFrame(self.root, text='Максимальная мощность вентилятора',
                              padding=10)
        maxf.pack(fill='x', padx=10, pady=5)
        row = ttk.Frame(maxf)
        row.pack(fill='x')
        ttk.Label(row, text='Значение:').pack(side='left')
        ttk.Spinbox(row, from_=10, to=100, width=6, textvariable=self.max_pct,
                    font=('Arial', 12)).pack(side='left', padx=5)
        tk.Label(row, text='% (10-100). Режет все команды 0-100% на Arduino',
                 font=('Arial', 9), fg='gray').pack(side='left')
        self.max_status = tk.Label(maxf, text='Текущее значение: —', fg='gray')
        self.max_status.pack(anchor='w', pady=(4, 0))
        ttk.Button(maxf, text='Установить максимальную мощность вентилятора',
                   command=self._apply_max).pack(pady=6, fill='x')

        st = ttk.LabelFrame(self.root, text='Лог', padding=5)
        st.pack(fill='both', expand=True, padx=10, pady=5)
        self.log_text = tk.Text(st, height=10, state='disabled')
        self.log_text.pack(fill='both', expand=True)
        sb = ttk.Scrollbar(st, command=self.log_text.yview)
        sb.pack(side='right', fill='y')
        self.log_text.config(yscrollcommand=sb.set)

        self.status_bar = tk.Label(self.root, text='Не подключено', relief=tk.SUNKEN,
                                   anchor=tk.W, height=2, bd=2)
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X, padx=5, pady=5)

    # ---------- трей / закрытие / автозапуск ----------

    def _on_close(self):
        # Закрытие окна = сворачивание в трей; реальный выход - только
        # через меню трея («Выход»). Если трей недоступен - выходим сразу.
        if self.tray is None:
            self._real_quit()
            return
        self.root.withdraw()
        self.log('GUI свёрнут в трей. Выйти: меню иконки -> Выход')

    def _tray_show(self):
        self.root.after(0, self._show_window)

    def _show_window(self):
        self.root.deiconify()
        self.root.lift()

    def _tray_quit(self):
        self.root.after(0, self._real_quit)

    def _real_quit(self):
        self._auto_stop.set()
        self._srv_stop.set()
        try:
            self.ctrl.disconnect()
        except Exception:
            pass
        if self.tray:
            self.tray.stop()
        self.root.quit()
        self.root.destroy()

    def _toggle_autostart(self):
        try:
            if self.autostart_var.get():
                AUTOSTART_FILE.parent.mkdir(parents=True, exist_ok=True)
                script = Path(__file__).resolve()
                exe = sys.executable or '/usr/bin/python3'
                AUTOSTART_FILE.write_text(
                    '[Desktop Entry]\n'
                    'Type=Application\n'
                    'Name=Fan Control\n'
                    'Comment=Управление вентилятором Martech через Arduino Nano\n'
                    f'Exec={exe} {script} --minimized\n'
                    'Terminal=false\n'
                    'X-GNOME-Autostart-enabled=true\n'
                    'X-GNOME-Autostart-Delay=3\n')
                self.log('Автозапуск при входе в систему: ВКЛ')
            else:
                if AUTOSTART_FILE.exists():
                    AUTOSTART_FILE.unlink()
                self.log('Автозапуск при входе в систему: выкл')
        except Exception as e:
            self.log(f'Ошибка автозапуска: {e}')
            self.autostart_var.set(not self.autostart_var.get())

    # ---------- соединение ----------

    def _refresh_ports(self):
        ports = self.ctrl.list_ports()
        self.port_combo['values'] = ports
        if self.ctrl.saved_port and self.ctrl.saved_port in ports:
            self.port_combo.set(self.ctrl.saved_port)
            self.log(f'Сохранённый порт: {self.ctrl.saved_port}')
        elif ports:
            self.port_combo.current(0)
        else:
            self.log('Порты не найдены')

    def _toggle(self):
        if self.ctrl.connected:
            self.ctrl.disconnect()
            self._reconnect.clear()   # пользователь отключился сам - не искать
            self._auto_stop.set()   # гасим авто-режим при отключении
            self._auto_thread = None
            if self.tray:
                self.tray.set_connected(False)
            self.connect_btn.config(text='Подключить')
            self.status_bar.config(text='Не подключено', fg='black')
            self.log('Отключено')
            return
        port = self.port_combo.get()
        if not port:
            messagebox.showerror('Ошибка', 'Выберите порт')
            return
        threading.Thread(target=self._connect_and_sync,
                         args=(port, False), daemon=True).start()

    def _toggle_autoconnect(self):
        """Галочка «Автоконнект» - сохранять в настройках приложения."""
        self.ctrl.config_data['auto_connect'] = bool(self.autoconnect_var.get())
        self.ctrl._save_config()
        self.log(f'Автоконнект: {"вкл" if self.autoconnect_var.get() else "выкл"}')
        # Включили и связи нет - сразу приступить к поиску
        if self.autoconnect_var.get() and not self.ctrl.connected:
            self._reconnect.set()

    def _connect_and_sync(self, port, auto, quiet=False):
        """Подключиться к Arduino и синхронизировать состояние.

        Если включён автоконнект (галочка) - при неудаче перебираем
        остальные порты, пока Arduino не отзовётся (STATUS отвечает).
        Найденный порт сохраняется в настройках (last_port).
        quiet=True - фоновый поиск (без спама в лог, без всплывающих окон)."""
        if not self._conn_busy.acquire(blocking=False):
            return                      # подключение уже выполняется
        try:
            self._connect_and_sync_inner(port, auto, quiet)
        finally:
            self._conn_busy.release()

    def _connect_and_sync_inner(self, port, auto, quiet):
        candidates = [port] if port else []
        if self.autoconnect_var.get():
            candidates += [p for p in self.ctrl.list_ports()
                           if p not in candidates]
        last_err = None
        for p in candidates:
            try:
                self.ctrl.connect(p, save=False)
            except Exception as e:
                msg = str(e)
                # Нет прав на порты вообще - на других будет то же
                if 'error(13' in msg or 'ermission' in msg:
                    last_err = e
                    if not quiet:
                        self.root.after(0, lambda: self._ask_port_access(port))
                    break
                last_err = e
                continue       # порт не открылся - пробуем следующий
            # Порт открыт: это точно Arduino? (STATUS должен ответить)
            resp = self.ctrl.send('STATUS')
            if not resp.startswith('STATUS '):
                time.sleep(1.5)
                resp = self.ctrl.send('STATUS')
            if not resp.startswith('STATUS '):
                self.ctrl.disconnect()      # молчит - не наша Arduino
                last_err = RuntimeError(f'На {p} нет ответа Arduino')
                continue
            # --- это Arduino: фиксируем порт и синхронизируем состояние ---
            self._reconnect.clear()
            self._search_announced = False
            self.ctrl._save_port(p)
            self.root.after(0, lambda: self.connect_btn.config(text='Отключить'))
            if self.tray:
                self.tray.set_connected(True)
            note = 'Автоподключение' if auto else 'Подключено'
            if port and p != port:
                note += f' (найден на {p})'
            self.root.after(0, lambda n=note, pp=p: self.log(f'{n} к {pp}'))
            pct = int(resp.split()[1])
            self.root.after(0, lambda v=pct: self._set_slider(v))
            self.root.after(0, lambda v=pct: self.log(f'Скорость с Arduino: {v}%'))
            self._sync_max_from_arduino()
            self._sync_auto_from_arduino()
            return
        # Не удалось на всех кандидатах
        if auto and quiet:
            # фоновый повтор каждые 2 сек - не спамим лог
            if not self._search_announced:
                self._search_announced = True
                self.root.after(0, lambda: self.log(
                    'Arduino не найдена - продолжаю поиск каждые 2 сек'))
        elif auto:
            self.root.after(0, lambda e=last_err: self.log(f'Автоподключение не удалось: {e}'))
        else:
            self.root.after(0, lambda e=last_err: messagebox.showerror('Ошибка', str(e)))

    # ---------- поиск/переподключение (сторож каждые 2 сек) ----------

    def _ping_loop(self):
        """Пока есть связь - слать Arduino PING каждые 3 сек.
        Прошивка по PING мигает диодом на пине 13 (раз в 3 сек);
        пропало 8 сек PING - диод гаснет."""
        while True:
            time.sleep(3)
            try:
                if self.ctrl.connected:
                    self.ctrl.ping()
            except Exception:
                pass

    def _on_connection_lost(self):
        """Связь потерялась не по нашей команде - включить поиск."""
        self._reconnect.set()
        self.root.after(0, self._ui_disconnected)

    def _ui_disconnected(self):
        self.connect_btn.config(text='Подключить')
        if self.tray:
            self.tray.set_connected(False)
        self.status_bar.config(text='Нет связи с Arduino', fg='black')
        self.log('Связь с Arduino потеряна')

    def _reconnect_watch(self):
        """Если стоит галочка «Автоконнект» и нет связи - искать Arduino
        на всех порты каждые 2 сек, пока не найдём."""
        while True:
            time.sleep(2)
            try:
                if not self._reconnect.is_set():
                    continue
                if self.ctrl.connected:
                    self._reconnect.clear()
                    continue
                if not self.autoconnect_var.get():
                    continue
                self._connect_and_sync(self.ctrl.saved_port, True, quiet=True)
            except Exception:
                pass

    def _ask_port_access(self, port):
        """Один раз спросить разрешение на доступ к порту и сохранить."""
        if self.ctrl.config_data.get('port_permission_asked'):
            self.log(f'Нет прав на {port} (разрешение запрашивалось ранее - '
                     f'выполните: sudo usermod -aG dialout $USER и перезайдите)')
            return
        # Решение сохраняется единожды - больше не спрашиваем
        self.ctrl.config_data['port_permission_asked'] = True
        self.ctrl._save_config()

        if not messagebox.askyesno(
                'Нет доступа к порту',
                f'Не удалось открыть {port}: нет прав доступа.\n\n'
                'Добавить вашего пользователя в группу dialout?\n'
                'Появится системный запрос прав (один раз).\n'
                'После подтверждения нужен перезапуск GUI.',
                icon='warning'):
            self.log('Доступ к порту не выдан (решение сохранено)')
            return

        def do():
            import getpass
            try:
                r = subprocess.run(
                    ['pkexec', 'usermod', '-aG', 'dialout', getpass.getuser()],
                    capture_output=True, text=True, timeout=180)
                if r.returncode == 0:
                    self.ctrl.config_data['port_permission_asked'] = True
                    self.ctrl._save_config()
                    self.root.after(0, lambda: messagebox.showinfo(
                        'Доступ выдан',
                        'Пользователь добавлен в группу dialout.\n'
                        'Перезапустите GUI (и при необходимости сеанс), '
                        'чтобы права вступили в силу.'))
                    self.root.after(0, lambda: self.log(
                        'Права на порт выданы (dialout, одноразово)'))
                else:
                    self.root.after(0, lambda: messagebox.showerror(
                        'Ошибка', f'Не удалось выдать права: {r.stderr.strip()
                                                      or r.returncode}'))
            except Exception as e:
                self.root.after(0, lambda: messagebox.showerror(
                    'Ошибка', f'Не удалось выдать права: {e}'))
        threading.Thread(target=do, daemon=True).start()

    def _auto_connect(self):
        """Автоподключение при старте - только если стоит галочка
        «Автоконнект» (включена по умолчанию, хранится в конфиге)."""
        if not self.autoconnect_var.get():
            return
        port = self.port_combo.get()
        if port:
            threading.Thread(target=self._connect_and_sync,
                             args=(port, True), daemon=True).start()

    # ---------- колбэки из потока чтения ----------

    def _on_heartbeat(self, line):
        t = time.strftime('%H:%M:%S')
        self.root.after(0, lambda: self.status_bar.config(text=f'{t} - Arduino: OK', fg='green'))

    def _on_message(self, line):
        if line.startswith('RPM:'):
            rpm = line.split(':')[1].strip()
            self._last_rpm = rpm
            self.root.after(0, lambda: self.rpm_label.config(text=f'RPM: {rpm}'))
        else:
            self.log(f'Сообщение: {line}')

    # ---------- ползунок ----------

    def _on_speed(self, value):
        pct = int(float(value))
        self.speed_label.config(text=f'Скорость: {pct}%')
        # Отправляем сразу, но с debounce 400 мс (чтобы не спамить
        # последовательный порт, пока пользователь тянет ползунок)
        if self._slider_job is not None:
            self.root.after_cancel(self._slider_job)
        self._slider_job = self.root.after(400, lambda: self._send_slider(pct))

    def _send_slider(self, pct):
        self._slider_job = None
        if not self.ctrl.connected:
            return
        if pct == self._last_sent_pct:
            return   # Arduino уже на этой скорости (авто-режим/кнопки/синк)
        self._last_sent_pct = pct

        def do():
            try:
                resp = self.ctrl.send(f'SET {pct}')
                self.root.after(0, lambda: self.log(
                    f'SET {pct} -> {resp or "(нет ответа)"}'))
            except Exception as e:
                self.root.after(0, lambda: self.log(f'Ошибка: {e}'))
        threading.Thread(target=do, daemon=True).start()

    # ---------- авто-режим по температуре GPU ----------

    def _read_gpu_temp(self):
        """Максимальная температура из всех GPU (nvidia-smi), None если нет."""
        try:
            r = subprocess.run(
                ['nvidia-smi', '--query-gpu=temperature.gpu',
                 '--format=csv,noheader,nounits'],
                capture_output=True, text=True, timeout=5)
            if r.returncode == 0 and r.stdout.strip():
                # новые драйверы (>=550) отдают дробную температуру
                # ("64.72") даже с --nounits - парсим через float
                temps = []
                for l in r.stdout.strip().splitlines():
                    try:
                        temps.append(int(round(float(l.strip()))))
                    except ValueError:
                        pass
                if temps:
                    return max(temps)   # несколько карт - берём самую горячую
        except Exception:
            pass
        return None

    def _toggle_auto(self):
        if self.auto_temp.get():
            self._start_auto(send=True)
        else:
            self._stop_auto(send=True)

    def _start_auto(self, send=True):
        """Запустить цикл авто-режима (идемпотентно)."""
        if self._auto_thread is not None and self._auto_thread.is_alive():
            return   # уже работает
        self._last_auto_pct = None
        self._auto_stop.clear()
        self._auto_thread = threading.Thread(target=self._auto_loop, daemon=True)
        self._auto_thread.start()
        self.log(f'Режим мониторинга GPU: 50°C={AUTO_MIN_PCT}%, 75°C=100% (Arduino режет под свой максимум)')
        if send and self.ctrl.connected:
            self._bg(lambda: self.ctrl.send('AUTO 1'), 'AUTO 1')

    def _stop_auto(self, send=True):
        self._auto_stop.set()
        self._auto_thread = None
        self.gpu_label.config(text='GPU: --', fg='gray')
        self.log('Режим мониторинга GPU выключен')
        if send and self.ctrl.connected:
            self._bg(lambda: self.ctrl.send('AUTO 0'), 'AUTO 0')

    def _sync_auto_from_arduino(self):
        """Восстановить состояние авто-режима с Arduino (GETAUTO)."""
        def do():
            try:
                resp = self.ctrl.send('GETAUTO')
                if resp.startswith('GETAUTO '):
                    val = int(resp.split()[1])

                    def apply():
                        self.auto_temp.set(bool(val))
                        alive = (self._auto_thread is not None
                                 and self._auto_thread.is_alive())
                        if val and not alive:
                            self._start_auto(send=False)
                        elif not val and alive:
                            self._stop_auto(send=False)
                    self.root.after(0, apply)
            except Exception:
                pass
        threading.Thread(target=do, daemon=True).start()

    def _auto_pct_for(self, temp):
        """Линейная кривая в шкале 0-100: 50°C -> 14%, 75°C -> 100%.
        Arduino сама умножает на свою максимальную мощность."""
        if temp <= 50:
            return AUTO_MIN_PCT
        if temp >= 75:
            return 100
        return int(round(AUTO_MIN_PCT + (temp - 50) * (100 - AUTO_MIN_PCT) / 25.0))

    def _auto_loop(self):
        while not self._auto_stop.is_set():
            temp = self._read_gpu_temp()
            if temp is None:
                self.root.after(0, lambda: self.gpu_label.config(
                    text='GPU: n/a', fg='red'))
            else:
                color = 'red' if temp >= 75 else ('orange' if temp >= 65 else 'green')
                self.root.after(0, lambda t=temp, c=color: self.gpu_label.config(
                    text=f'GPU: {t}°C', fg=c))
                if self.ctrl.connected and not self._auto_stop.is_set():
                    pct = self._auto_pct_for(temp)
                    if pct != self._last_auto_pct:
                        self._last_auto_pct = pct
                        self.ctrl.send(f'SET {pct}')
                        self.root.after(0, lambda p=pct: self._set_slider(p))
                        self.root.after(0, lambda t=temp, p=pct: self.log(
                            f'GPU {t}°C - скорость {p}%'))
            self._auto_stop.wait(1)   # опрос каждую секунду

    # ---------- максимальная мощность ----------

    def _apply_max(self):
        if not self.ctrl.connected:
            self.max_status.config(text='Нет подключения к Arduino', fg='red')
            return
        m = self.max_pct.get()
        if m < 10 or m > 100:
            self.max_status.config(text='Допустимо только 10-100%', fg='red')
            return

        def do():
            try:
                resp = self.ctrl.send(f'MAX {m}')

                def done():
                    if resp.startswith('OK MAX'):
                        self._last_fan_max = m
                        self.max_status.config(text=f'Текущее значение: {m}%', fg='green')
                        self.log(f'Максимальная мощность вентилятора: {m}%')
                    else:
                        self.max_status.config(
                            text=f'Ошибка: {resp or "(нет ответа)"}', fg='red')
                self.root.after(0, done)
            except Exception as e:
                self.root.after(0, lambda: self.max_status.config(
                    text=f'Ошибка: {e}', fg='red'))
        threading.Thread(target=do, daemon=True).start()

    def _sync_max_from_arduino(self):
        """Прочитать MAX с Arduino и показать в поле (при подключении)."""
        def do():
            try:
                resp = self.ctrl.send('GETMAX')
                if resp.startswith('GETMAX '):
                    cur = int(resp.split()[1])

                    def show():
                        self._last_fan_max = cur
                        self.max_status.config(text=f'Текущее значение: {cur}%', fg='black')
                        self.max_pct.set(cur)
                    self.root.after(0, show)
                else:
                    self.root.after(0, lambda: self.max_status.config(
                        text='Текущее значение: нет ответа', fg='red'))
            except Exception:
                self.root.after(0, lambda: self.max_status.config(
                    text='Текущее значение: нет связи', fg='red'))
        threading.Thread(target=do, daemon=True).start()

    # ---------- команды ----------

    def _bg(self, func, prefix):
        if not self.ctrl.connected:
            messagebox.showerror('Ошибка', 'Не подключено к Arduino')
            return

        def do():
            try:
                resp = func()
                self.root.after(0, lambda: self.log(f'{prefix} -> {resp or "(нет ответа)"}'))
            except Exception as e:
                self.root.after(0, lambda: self.log(f'Ошибка: {e}'))

        threading.Thread(target=do, daemon=True).start()

    def _on(self):
        self._last_sent_pct = 100
        self._bg(lambda: self.ctrl.send('ON'), 'ON')
        self.speed.set(100)
        self.speed_label.config(text='Скорость: 100%')

    def _off(self):
        self._last_sent_pct = 0
        self._bg(lambda: self.ctrl.send('OFF'), 'OFF')
        self.speed.set(0)
        self.speed_label.config(text='Скорость: 0%')

    def _status(self):
        self._bg(self._status_parse, 'STATUS')

    def _status_parse(self):
        resp = self.ctrl.send('STATUS')
        if resp.startswith('STATUS '):
            self.root.after(0, lambda: self._set_slider(int(resp.split()[1])))
        return resp

    def _set_slider(self, pct):
        self._last_sent_pct = pct   # Arduino уже на этой скорости - не дублировать
        self.speed.set(pct)
        self.speed_label.config(text=f'Скорость: {pct}%')

    # ---------- сокет статуса (для fan_control_status.sh) ----------

    def _status_server(self):
        """Unix-сокет: любой запрос -> JSON со всеми текущими параметрами.
        GUI - единственный источник истины о состоянии (порт держит он)."""
        try:
            os.unlink(STATUS_SOCKET)
        except FileNotFoundError:
            pass
        try:
            srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            srv.bind(STATUS_SOCKET)
            srv.listen(4)
            srv.settimeout(1.0)
        except Exception as e:
            self.root.after(0, lambda: self.log(f'Сокет статуса: {e}'))
            return
        while not self._srv_stop.is_set():
            try:
                conn, _ = srv.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            try:
                conn.settimeout(3.0)
                req = ''
                try:
                    req = conn.recv(64).decode(errors='ignore').strip()
                except Exception:
                    pass
                if req.upper().startswith('SETMAX'):
                    data = self._socket_set_max(req)
                else:
                    data = self._collect_status()
                    # GPU опрашиваем только при включённом мониторинге
                    # (nvidia-smi может висеть до 3 сек - не тормозим статус)
                    if data.get('auto_mode'):
                        data['gpu'] = self._gpu_status()
                conn.sendall((json.dumps(data, ensure_ascii=False)
                              + '\n').encode())
            except Exception:
                pass
            finally:
                try:
                    conn.close()
                except Exception:
                    pass
        try:
            srv.close()
            os.unlink(STATUS_SOCKET)
        except Exception:
            pass

    def _socket_set_max(self, req):
        """Установить максимальную мощность по запросу из консоли:
        SETMAX <10-100>. Выполняется в потоке сокета статуса."""
        parts = req.split()
        if len(parts) != 2:
            return {'ok': False, 'error': 'Формат: SETMAX <10-100>'}
        try:
            m = int(parts[1])
        except ValueError:
            return {'ok': False, 'error': 'Нужно целое число 10-100'}
        if m < 10 or m > 100:
            return {'ok': False, 'error': 'Допустимо только 10-100%'}
        if not self.ctrl.connected:
            return {'ok': False, 'error': 'Нет подключения к Arduino'}
        try:
            resp = self.ctrl.send(f'MAX {m}')
        except Exception as e:
            return {'ok': False, 'error': f'Ошибка связи: {e}'}
        if not resp.startswith('OK MAX'):
            return {'ok': False,
                    'error': f'Ответ Arduino: {resp or "(нет ответа)"}'}
        self._last_fan_max = m

        def apply_ui():
            try:
                self.max_pct.set(m)
                self.max_status.config(text=f'Текущее значение: {m}%', fg='green')
                self.log(f'Максимальная мощность вентилятора (консоль): {m}%')
            except Exception:
                pass
        try:
            self.root.after(0, apply_ui)
        except Exception:
            pass
        return {'ok': True, 'fan_max': m,
                'message': f'Максимальная мощность вентилятора: {m}%'}

    def _collect_status(self):
        """Собрать параметры в ГЛАВНОМ потоке (tkinter-переменные доступны
        только оттуда) и вернуть dict для JSON."""
        result = {}
        ev = threading.Event()

        def grab():
            try:
                pct = int(self.speed.get() or 0)
                fm = self._last_fan_max
                result.update({
                    'ts': time.time(),
                    'time': time.strftime('%H:%M:%S'),
                    'connected': bool(self.ctrl.connected),
                    'speed_pct': pct,
                    'rpm': self._last_rpm,
                    'fan_max': fm,
                    'effective_pct': (round(pct * int(fm) / 100, 1)
                                      if fm else None),
                    'auto_mode': bool(self.auto_temp.get()),
                    'autostart': AUTOSTART_FILE.exists(),
                    'tray': self.tray is not None,
                })
            except Exception:
                pass
            ev.set()

        self.root.after(0, grab)
        ev.wait(timeout=2.5)
        return result

    def _gpu_status(self):
        """Связь с видеокартами для сокета статуса: максимальная температура
        по всем картам или None, если nvidia-smi не отвечает. Вызывается из
        сокета-потока - интерфейс не блокирует."""
        try:
            r = subprocess.run(
                ['nvidia-smi', '--query-gpu=temperature.gpu',
                 '--format=csv,noheader,nounits'],
                capture_output=True, text=True, timeout=3)
            if r.returncode == 0 and r.stdout.strip():
                # новые драйверы (>=550) отдают дробную температуру
                # ("64.72") даже с --nounits - парсим через float
                temps = []
                for l in r.stdout.strip().splitlines():
                    try:
                        temps.append(int(round(float(l.strip()))))
                    except ValueError:
                        pass
                if temps:
                    return {'available': True, 'count': len(temps),
                            'max_temp': max(temps)}
        except Exception:
            pass
        return {'available': False}

    def _rpm(self):
        self._bg(lambda: self.ctrl.send('STATUS2'), 'STATUS2')

    # ---------- лог ----------

    def log(self, message):
        def do():
            self.log_text.config(state='normal')
            self.log_text.insert(tk.END, f'[{time.strftime("%H:%M:%S")}] {message}\n')
            lines = int(self.log_text.index('end-1c').split('.')[0])
            if lines > 500:
                self.log_text.delete('1.0', f'{lines - 500}.0')
            self.log_text.see(tk.END)
            self.log_text.config(state='disabled')

        if threading.current_thread() is not threading.main_thread():
            self.root.after(0, do)
        else:
            do()


def _socket_command(req, timeout=5.0):
    """Отправить строку в сокет статуса GUI и вернуть JSON-ответ."""
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect(STATUS_SOCKET)
        s.sendall((req + '\n').encode())
        buf = b''
        while b'\n' not in buf:
            chunk = s.recv(4096)
            if not chunk:
                break
            buf += chunk
        line = buf.split(b'\n', 1)[0].decode(errors='ignore').strip()
        if not line:
            raise RuntimeError('пустой ответ сокета')
        return json.loads(line)
    finally:
        s.close()


def _direct_serial_command(command, expect_prefix, timeout=3.0):
    """Отправить команду в Arduino напрямую (когда GUI не запущен)."""
    cfg = Path(__file__).resolve().parent / 'gui_control.json'
    port = None
    try:
        if cfg.exists():
            with open(cfg) as f:
                port = json.load(f).get('last_port')
    except Exception:
        pass
    ports = [p.device for p in serial.tools.list_ports.comports()]
    candidates = ([port] if port else []) + [p for p in ports if p != port]
    if not candidates:
        raise RuntimeError('порт Arduino не найден')
    last_err = None
    for p in candidates:
        ser = serial.Serial()
        ser.port = p
        ser.baudrate = 9600
        ser.timeout = 0.2
        ser.dtr = False
        ser.rts = False
        try:
            ser.open()
        except Exception as e:
            last_err = e
            continue
        try:
            time.sleep(2)
            ser.reset_input_buffer()
            ser.write((command + '\n').encode())
            deadline = time.time() + timeout
            while time.time() < deadline:
                raw = ser.readline()
                if not raw:
                    continue
                line = raw.decode(errors='ignore').strip()
                if line.startswith(expect_prefix):
                    return p, line
            last_err = RuntimeError(f'нет ответа на {command} от {p}')
        except Exception as e:
            last_err = e
        finally:
            try:
                ser.close()
            except Exception:
                pass
    raise RuntimeError(str(last_err) if last_err else 'Arduino не найдена')


def console_set_max(m):
    if m < 10 or m > 100:
        print('Ошибка: максимальная мощность должна быть 10-100%',
              file=sys.stderr)
        return 1
    try:
        data = _socket_command(f'SETMAX {m}')
    except Exception:
        # GUI не запущен или сокет недоступен - шлём команду напрямую
        try:
            port, _ = _direct_serial_command(f'MAX {m}', 'OK MAX')
        except Exception as e:
            print(f'Ошибка: {e}', file=sys.stderr)
            return 1
        print(f'Максимальная мощность вентилятора: {m}% (напрямую, {port})')
        return 0
    if data.get('ok'):
        print(data.get('message',
                      f'Максимальная мощность вентилятора: {m}%'))
        return 0
    print(f"Ошибка: {data.get('error', 'не удалось установить максимум')}",
          file=sys.stderr)
    return 1


def console_get_max():
    try:
        data = _socket_command('STATUS')
    except Exception:
        try:
            _, line = _direct_serial_command('GETMAX', 'GETMAX ')
            print(line.split()[1])
            return 0
        except Exception as e:
            print(f'Ошибка: {e}', file=sys.stderr)
            return 1
    fm = data.get('fan_max')
    if fm is None:
        print('Максимальная мощность: N/A (нет связи с Arduino)',
              file=sys.stderr)
        return 1
    print(fm)
    return 0


def _parse_args(argv):
    import argparse
    parser = argparse.ArgumentParser(
        description='Fan Control - управление вентилятором через Arduino')
    parser.add_argument(
        '--minimized', action='store_true',
        help='запустить GUI сразу в трее (для автозапуска)')
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        '--set-max', type=int, metavar='N',
        help='установить максимальную мощность вентилятора (10-100%%)')
    group.add_argument(
        '--get-max', action='store_true',
        help='показать текущую максимальную мощность (%)')
    return parser.parse_args(argv)


def main():
    args = _parse_args(sys.argv[1:])
    if args.set_max is not None:
        sys.exit(console_set_max(args.set_max))
    if args.get_max:
        sys.exit(console_get_max())

    # Защита от двух экземпляров: два GUI на одном порту крадут ответы
    # друг друга и постоянно перезагружают Arduino
    global _lock_file
    _lock_file = open('/tmp/fan_control_gui.lock', 'w')
    try:
        fcntl.flock(_lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print('GUI уже запущен - этот экземпляр закрывается')
        sys.exit(1)

    root = tk.Tk()
    # --minimized: старт сразу в трее (используется автозапуском при входе)
    minimized = args.minimized
    if minimized:
        root.withdraw()          # окно вообще не показываем
    app = FanGUI(root)
    if minimized and app.tray is None:
        root.deiconify()         # нет трея - прятаться некуда, покажем окно
    root.mainloop()


if __name__ == '__main__':
    main()
