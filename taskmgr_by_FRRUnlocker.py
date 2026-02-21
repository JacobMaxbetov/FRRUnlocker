# taskmgr_gui_advanced_by_FRRUnlocker.py
# pip install psutil matplotlib psutil[pids]   ← для suspend/resume может потребоваться права администратора

from click import style
import psutil
import time
import threading
import queue
import tkinter as tk
from tkinter import ttk, messagebox
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from collections import deque
import json
import os
import sys
import logging
from datetime import datetime

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class AdvancedTaskManagerGUI:
    def __init__(self):
        self.paused = False
        self.last_selected_pid = None
        
        self.root = tk.Tk()
        self.root.title("Расширенный Диспетчер задач — FRRUnlocker")
        self.root.geometry("1280x780")
        self.root.minsize(1000, 650)

        self.running = True
        self.data_queue = queue.Queue()
        self.refresh_interval = 1.3
        
        self.sort_column = "CPU %"
        self.sort_reverse = True
        self.tree_items = {}                # ← здесь, один раз

        # История
        self.history_size = 120
        self.cpu_hist = deque(maxlen=self.history_size)
        self.ram_hist = deque(maxlen=self.history_size)
        self.disk_hist = deque(maxlen=self.history_size)

        self.setup_ui()
        self.start_monitoring()
        
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.root.mainloop()               # ← последняя строка в __init__

    def setup_ui(self):
        notebook = ttk.Notebook(self.root)
        notebook.pack(fill="both", expand=True, padx=8, pady=8)
        style = ttk.Style()

        # Общие настройки дерева
        # В setup_ui, сразу после style = ttk.Style()
        
        style.configure("Treeview", 
            rowheight=26,
            indent=36          # ← основной отступ для всех дочерних уровней
        )
        
        # Опционально: сделать корневой уровень визуально чище
        style.configure("RootLevel.Treeview", indent=0)  # не работает, но можно оставить для совместимости

        # Цвета критичности (если ещё не добавлены)
        style.configure("crit_high.Treeview",   foreground="#c62828", font=("Segoe UI", 10, "bold"))
        style.configure("crit_medium.Treeview", foreground="#f57c00")
        style.configure("crit_low.Treeview",    foreground="#616161")
        # ─── Вкладка Обзор ───
        self.tab_overview = ttk.Frame(notebook)
        notebook.add(self.tab_overview, text="Обзор")

        # ─── Вкладка Процессы ───
        self.tab_processes = ttk.Frame(notebook)
        notebook.add(self.tab_processes, text="Процессы")

        frame_progress = ttk.LabelFrame(self.tab_overview, text="Нагрузка", padding=10)
        frame_progress.pack(fill="x", padx=10, pady=10)

        self.cpu_label = ttk.Label(frame_progress, text="CPU: 0%")
        self.cpu_label.pack(anchor="w")
        self.cpu_pb = ttk.Progressbar(frame_progress, length=500, mode="determinate")
        self.cpu_pb.pack(fill="x", pady=3)

        self.ram_label = ttk.Label(frame_progress, text="RAM: 0%")
        self.ram_label.pack(anchor="w", pady=(12,0))
        self.ram_pb = ttk.Progressbar(frame_progress, length=500, mode="determinate")
        self.ram_pb.pack(fill="x", pady=3)

        self.disk_label = ttk.Label(frame_progress, text="Диск: 0%")
        self.disk_label.pack(anchor="w", pady=(12,0))
        self.disk_pb = ttk.Progressbar(frame_progress, length=500, mode="determinate")
        self.disk_pb.pack(fill="x", pady=3)

        # График
        frame_graph = ttk.LabelFrame(self.tab_overview, text="История нагрузки", padding=10)
        frame_graph.pack(fill="both", expand=True, padx=10, pady=10)
        self.figure = plt.Figure(figsize=(10, 3.8), dpi=100)
        self.ax = self.figure.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.figure, frame_graph)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

        # ─── Вкладка Процессы ───
        self.columns = ("PID", "Имя", "Пользователь", "CPU %", "RAM %", "Память", "Потоки", "Приоритет", "Критичность", "Статус")

        self.tree = ttk.Treeview(
            self.tab_processes,
            columns=self.columns,
            show="tree headings",
            height=25,
            selectmode="extended"   # позволяет множественное выделение
        )

        # Колонка для дерева (иконки ±)
        self.tree.heading("#0", text="")
        self.tree.column("#0", width=40, anchor="center")

        for col in self.columns:
            self.tree.heading(col, text=col, anchor="w", command=lambda c=col: self.sort_by_column(c))
            self.tree.column(col, width=110 if col not in ("Имя", "Критичность") else 220 if col == "Имя" else 130, anchor="w")

        self.tree.column("PID", width=80)
        self.tree.column("CPU %", width=80)
        self.tree.column("RAM %", width=80)
        self.tree.column("Память", width=110)
        self.tree.column("Потоки", width=70)
        self.tree.column("Критичность", width=130, anchor="center")

        self.tree.pack(fill="both", expand=True, padx=5, pady=5)

        control_frame = ttk.Frame(self.tab_processes)
        control_frame.pack(fill="x", pady=6, padx=8)

        self.pause_btn = ttk.Button(control_frame, text="Пауза обновления", command=self.toggle_pause)
        self.pause_btn.pack(side="left", padx=5)

        ttk.Button(control_frame, text="Обновить сейчас", command=self.force_update_once).pack(side="left", padx=5)

        scrollbar = ttk.Scrollbar(self.tab_processes, orient="vertical", command=self.tree.yview)
        scrollbar.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=scrollbar.set)

        # Контекстное меню (как было раньше)
        self.context_menu = tk.Menu(self.root, tearoff=0)
        self.context_menu.add_command(label="Завершить процесс", command=self.kill_selected)
        self.context_menu.add_command(label="Завершить дерево", command=self.kill_tree)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="Приостановить (заморозить)", command=self.suspend_selected)
        self.context_menu.add_command(label="Возобновить", command=self.resume_selected)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="Понизить приоритет", command=self.lower_priority)
        self.context_menu.add_command(label="Свойства", command=self.show_properties)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="Anti-GDI (эксперимент)", command=self.anti_gdi_heuristic)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="Сделать не критичным", command=self.make_non_critical)

        self.tree.bind("<Button-3>", self.on_right_click)
        
    def on_right_click(self, event):
        item = self.tree.identify_row(event.y)
        if item:
            if item not in self.tree.selection():
                self.tree.selection_set(item)
            self.tree.see(item)
        
        # Запоминаем PID для других операций (если нужно)
        if self.tree.selection():
            try:
                values = self.tree.item(self.tree.selection()[0])["values"]
                self.last_selected_pid = int(values[0])
            except:
                self.last_selected_pid = None
        
        self.context_menu.post(event.x_root, event.y_root)
        return "break"

    def show_context_menu(self, event):
        item = self.tree.identify_row(event.y)
        if item:
            self.tree.selection_set(item)
            self.context_menu.post(event.x_root, event.y_root)

    def get_selected_pid(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Ошибка", "Выберите процесс")
            return None
        values = self.tree.item(sel[0])["values"]
        return int(values[0])

    def kill_selected(self):
        pid = self.get_selected_pid()
        if not pid: return
        if messagebox.askyesno("Подтверждение", f"Завершить процесс PID {pid}?"):
            try:
                p = psutil.Process(pid)
                p.terminate()
                time.sleep(0.4)
                if p.is_running():
                    p.kill()
                messagebox.showinfo("Успех", f"Процесс {pid} завершён")
            except Exception as e:
                messagebox.showerror("Ошибка", str(e))

    def kill_tree(self):
        pid = self.get_selected_pid()
        if not pid: return
        if not messagebox.askyesno("Опасно!", f"Убить ВСЁ дерево процессов PID {pid}?"):
            return
        try:
            p = psutil.Process(pid)
            for child in p.children(recursive=True):
                try:
                    child.kill()
                except:
                    pass
            p.kill()
            messagebox.showinfo("Успех", "Дерево процессов уничтожено")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def suspend_selected(self):
        pid = self.get_selected_pid()
        if not pid: return
        try:
            p = psutil.Process(pid)
            p.suspend()   # Windows only! На Linux → psutil не поддерживает напрямую
            messagebox.showinfo("Успех", f"Процесс {pid} заморожен (suspend)")
        except AttributeError:
            messagebox.showerror("Ошибка", "Suspend поддерживается только на Windows")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def resume_selected(self):
        pid = self.get_selected_pid()
        if not pid: return
        try:
            p = psutil.Process(pid)
            p.resume()
            messagebox.showinfo("Успех", f"Процесс {pid} возобновлён")
        except AttributeError:
            messagebox.showerror("Ошибка", "Resume поддерживается только на Windows")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def lower_priority(self):
        pid = self.get_selected_pid()
        if not pid: return
        try:
            p = psutil.Process(pid)
            p.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS if os.name == 'nt' else -10)
            messagebox.showinfo("Успех", f"Приоритет процесса {pid} понижен")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def show_properties(self):
        pid = self.get_selected_pid()
        if not pid: return
        try:
            p = psutil.Process(pid)
            info = f"PID: {pid}\n" \
                   f"Имя: {p.name()}\n" \
                   f"Путь: {p.exe()}\n" \
                   f"Пользователь: {p.username()}\n" \
                   f"Создан: {datetime.fromtimestamp(p.create_time()).strftime('%Y-%m-%d %H:%M:%S')}\n" \
                   f"CPU: {p.cpu_percent():.1f}%\n" \
                   f"Память: {p.memory_info().rss / 1024**2:.1f} MB\n" \
                   f"Потоки: {p.num_threads()}\n" \
                   f"Статус: {p.status()}\n" \
                   f"Приоритет: {p.nice()}"
            messagebox.showinfo("Свойства процесса", info)
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def anti_gdi_heuristic(self):
        if not messagebox.askyesno("Anti-GDI", "Запустить эвристику против GDI-утечек?\n(понизит приоритет и заморозит процессы с >30 потоками и CPU >40%)"):
            return

        count = 0
        for p in psutil.process_iter(['pid', 'name', 'num_threads', 'cpu_percent']):
            try:
                if p.num_threads() > 30 and p.cpu_percent() > 40:
                    p.nice(psutil.IDLE_PRIORITY_CLASS if os.name == 'nt' else 19)
                    try:
                        p.suspend()
                    except:
                        pass
                    count += 1
                    logger.info(f"Заморожен подозрительный процесс: {p.name()} ({p.pid})")
            except:
                pass

        messagebox.showinfo("Anti-GDI", f"Обработано подозрительных процессов: {count}")

    # ─── Сбор данных ───
    def collect_data(self):
        try:
            data = {
                "timestamp": datetime.now().strftime("%H:%M:%S"),
                "cpu": psutil.cpu_percent(interval=0.15),
                "ram": psutil.virtual_memory()._asdict(),
                "disk": psutil.disk_usage('C:\\' if os.name == 'nt' else '/')._asdict(),
                "processes": []
            }

            procs = []
            for proc in psutil.process_iter(['pid', 'name', 'username', 'cpu_percent', 'memory_percent', 'memory_info', 'num_threads', 'status', 'nice']):
                try:
                    info = proc.info
                    info['cpu_percent'] = info['cpu_percent'] or 0.0
                    procs.append(info)
                except:
                    pass

            procs.sort(key=lambda x: x.get('cpu_percent', 0), reverse=True)
            data["processes"] = procs[:80]

            self.cpu_hist.append(data["cpu"])
            self.ram_hist.append(data["ram"]["percent"])
            self.disk_hist.append(data["disk"]["percent"])

            return data
        except Exception as e:
            logger.error(f"Ошибка сбора: {e}")
            return None

    def update_ui(self):
        while not self.data_queue.empty() and self.running:
            data = self.data_queue.get()
            if not data:
                continue

            # ─── Обновление обзора и графика ───
            self.cpu_label.config(text=f"CPU: {data['cpu']:.1f}%")
            self.cpu_pb["value"] = data['cpu']

            ram_used = data['ram']["used"] / (1024**3)
            ram_tot  = data['ram']["total"] / (1024**3)
            self.ram_label.config(text=f"RAM: {data['ram']['percent']:.1f}%  ({ram_used:.1f}/{ram_tot:.1f} GB)")
            self.ram_pb["value"] = data['ram']["percent"]

            disk_used = data['disk']["used"] / (1024**3)
            disk_tot  = data['disk']["total"] / (1024**3)
            self.disk_label.config(text=f"Диск: {data['disk']['percent']:.1f}%  ({disk_used:.1f}/{disk_tot:.1f} GB)")
            self.disk_pb["value"] = data['disk']["percent"]

            # График
            self.ax.clear()
            x = list(range(len(self.cpu_hist)))
            self.ax.plot(x, self.cpu_hist, label="CPU", color="#e74c3c", lw=1.5)
            self.ax.plot(x, self.ram_hist, label="RAM", color="#3498db", lw=1.5)
            self.ax.plot(x, self.disk_hist, label="Disk", color="#2ecc71", lw=1.5)
            self.ax.legend()
            self.ax.set_ylim(0, 100)
            self.ax.grid(True, alpha=0.25)
            self.canvas.draw()

            # ─── Сохранение состояния дерева ───
            open_pids    = set()
            selected_pids = set()

            def collect_state(iid=""):
                for child in self.tree.get_children(iid):
                    try:
                        values = self.tree.item(child)["values"]
                        if values:
                            pid = int(values[0])
                            if self.tree.item(child, "open"):
                                open_pids.add(pid)
                            if child in self.tree.selection():
                                selected_pids.add(pid)
                    except:
                        pass
                    collect_state(child)

            collect_state()

            # Очистка
            self.tree.delete(*self.tree.get_children())
            self.tree_items.clear()

            # ─── Построение дерева процессов ───
            processes = data.get("processes", {})
            if not processes:
                continue

            all_pids = set(processes.keys())

            # Корневые = те, чей ppid НЕТ в списке процессов (или ppid == 0)
            root_pids = []
            for pid, info in processes.items():
                ppid = info.get('ppid', 0)
                if ppid == 0 or ppid not in all_pids:
                    root_pids.append(pid)

            # Сортируем корневые процессы по текущему критерию
            root_pids.sort(
                key=lambda pid: self._get_sort_key(processes.get(pid, {})),
                reverse=self.sort_reverse
            )
            print(f"Найдено корневых процессов: {len(root_pids)} из {len(processes)}")
            print("Примеры корневых:", [pid for pid in root_pids[:5]])

            # Рекурсивная вставка
            for pid in root_pids:
                self._insert_process_recursive(pid, "", processes, open_pids, selected_pids)

            # Находим корневые процессы
            all_pids = set(processes.keys())
            child_pids = {info.get('ppid') for info in processes.values() if info.get('ppid') in all_pids}
            root_pids = all_pids - child_pids

            # Сортируем корневые процессы
            root_pids = sorted(
                root_pids,
                key=lambda pid: self._get_sort_key(processes.get(pid, {})),
                reverse=self.sort_reverse
            )

            # Рекурсивная вставка
            for pid in root_pids:
                self._insert_process_recursive(pid, "", processes, open_pids, selected_pids)

    def monitor_thread(self):
        while self.running:
            if not self.paused:
                data = self.collect_data()
                if data:
                    self.data_queue.put(data)
            time.sleep(self.refresh_interval)

    def start_monitoring(self):
        t = threading.Thread(target=self.monitor_thread, daemon=True)
        t.start()
        self.update_loop()

    def update_loop(self):
        if not self.running:
            return
        if not self.paused:
            self.update_ui()
        self._after_id = self.root.after(700, self.update_loop)

    def on_closing(self):
        self.running = False
        self.root.destroy()

    def toggle_pause(self):
        self.paused = not self.paused
        if self.paused:
            self.pause_btn.config(text="Возобновить обновление")
            self.root.after_cancel(self._after_id) if hasattr(self, '_after_id') else None
        else:
            self.pause_btn.config(text="Пауза обновления")
            self.update_loop()  # перезапустить цикл

    def force_update_once(self):
        data = self.collect_data()
        if data:
            self.data_queue.put(data)
        self.update_ui()



    def sort_by_column(self, col):
        """Переключение сортировки по столбцу"""
        if self.sort_column == col:
            self.sort_reverse = not self.sort_reverse
        else:
            self.sort_column = col
            self.sort_reverse = False   # новый столбец → по возрастанию сначала

        # Пересортировываем текущее дерево
        self._sort_tree_recursive("")


    def _sort_tree_recursive(self, parent_iid):
        children = list(self.tree.get_children(parent_iid))
        if not children:
            return

        def sort_key(iid):
            values = self.tree.item(iid)["values"]
            if values is None:
                return (0, "")
            try:
                idx = self.columns.index(self.sort_column)
                val = values[idx]
                if self.sort_column in ("CPU %", "RAM %"):
                    return (float(val.rstrip("%")), "")
                if self.sort_column == "Память":
                    return (float(val.rstrip(" MB")), "")
                if self.sort_column in ("Потоки", "PID"):
                    return (int(val), "")
                # строковые поля
                return (0, str(val).lower())
            except:
                return (0, str(val).lower() if val else "")

        children.sort(key=sort_key, reverse=self.sort_reverse)

        # Перемещаем в новом порядке
        for index, child_iid in enumerate(children):
            self.tree.move(child_iid, parent_iid, index)
            self._sort_tree_recursive(child_iid)


    def collect_data(self):
        try:
            data = {
                "timestamp": datetime.now().strftime("%H:%M:%S"),
                "cpu": psutil.cpu_percent(interval=0.15),
                "ram": psutil.virtual_memory()._asdict(),
                "disk": psutil.disk_usage('C:\\' if os.name == 'nt' else '/')._asdict(),
                "processes": {},   # теперь словарь pid → info
            }

            for proc in psutil.process_iter([
                'pid', 'ppid', 'name', 'username', 'cpu_percent',
                'memory_percent', 'memory_info', 'num_threads', 'status', 'nice'
            ]):
                try:
                    info = proc.info
                    info['cpu_percent'] = info['cpu_percent'] or 0.0
                    info['ppid'] = proc.ppid()
                    data["processes"][info["pid"]] = info
                except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                    continue

            self.cpu_hist.append(data["cpu"])
            self.ram_hist.append(data["ram"]["percent"])
            self.disk_hist.append(data["disk"]["percent"])

            return data
        except Exception as e:
            logger.error(f"Ошибка сбора данных: {e}")
            return None


    def _get_sort_key(self, info):
        col = self.sort_column
        try:
            if col == "PID":
                return info["pid"]
            if col == "CPU %":
                return info["cpu_percent"]
            if col == "RAM %":
                return info["memory_percent"]
            if col == "Память":
                return info["memory_info"].rss / (1024 * 1024) if info.get("memory_info") else 0
            if col == "Потоки":
                return info["num_threads"]
            # для строковых — лексикографически
            val = str(info.get(col.lower().replace(" %", ""), "")).lower()
            return (0, val)
        except:
            return (0, "")


    def _insert_process_recursive(self, pid, parent_iid, processes, open_pids, selected_pids):
        if pid not in processes:
            return

        info = processes[pid]

        # Получаем память безопасно
        mem_mb = 0
        try:
            if info.get("memory_info") and hasattr(info["memory_info"], 'rss'):
                mem_mb = info["memory_info"].rss / (1024 * 1024)
        except Exception:
            pass

        prio = self._format_priority(info.get("nice"))

        # Критичность (эвристика)
        username = (info.get("username") or "").lower()
        name_lower = (info.get("name") or "").lower()
        cpu = info.get('cpu_percent', 0.0)
        threads = info.get('num_threads', 0)

        criticality = "Нет"
        criticality_tag = "crit_low"

        if "system" in username or "nt authority" in username:
            criticality = "Высокая"
            criticality_tag = "crit_high"
        elif name_lower in {"csrss.exe", "winlogon.exe", "lsass.exe", "smss.exe", "services.exe", "svchost.exe"}:
            criticality = "Высокая"
            criticality_tag = "crit_high"
        elif cpu > 25 and threads > 40 and "system" in username:
            criticality = "Средняя"
            criticality_tag = "crit_medium"
        elif prio in ["Высокий", "Реального времени"]:
            criticality = "Средняя"
            criticality_tag = "crit_medium"

        values = (
            str(pid),
            (info.get("name", "???") or "???")[:40],
            (info.get("username") or "SYSTEM")[:25],
            f"{cpu:.1f}",
            f"{info.get('memory_percent', 0.0):.1f}",
            f"{mem_mb:.0f} MB",
            str(threads),
            prio,
            criticality,
            info.get("status", "?")
        )

        # Определяем тег уровня (отступ)
        if parent_iid == "":
            level_tag = "RootLevel.Treeview"      # минимальный отступ
        else:
            level_tag = "ChildLevel.Treeview"     # заметный отступ

        # Вставляем процесс
        iid = self.tree.insert(
            parent_iid,
            "end",
            text="",
            values=values,
            open=(pid in open_pids),
            tags=(level_tag, criticality_tag)
        )

        # Проверяем наличие детей
        has_children = any(
            inf.get("ppid") == pid and c_pid != pid
            for c_pid, inf in processes.items()
        )

        # Если есть дети → добавляем placeholder, чтобы появился «+»
        if has_children:
            placeholder_iid = self.tree.insert(
                iid,
                "end",
                values=("", "   ↳ дочерние процессы...", "", "", "", "", "", "", "", ""),
                tags=("placeholder",)
            )

        # Выделяем, если был выбран ранее
        if pid in selected_pids:
            self.tree.selection_add(iid)
            self.tree.see(iid)

        # Добавляем реальных детей
        children = [
            c_pid for c_pid, inf in processes.items()
            if inf.get("ppid") == pid and c_pid != pid
        ]
        children.sort(
            key=lambda cp: self._get_sort_key(processes.get(cp, {})),
            reverse=self.sort_reverse
        )

        for child_pid in children:
            self._insert_process_recursive(
                child_pid, iid, processes, open_pids, selected_pids
            )

        # Удаляем placeholder после добавления реальных детей
        if has_children:
            for child_iid in list(self.tree.get_children(iid)):
                tags = self.tree.item(child_iid, "tags") or ()
                if "placeholder" in tags:
                    self.tree.delete(child_iid)


    def _format_priority(self, nice_value):
        if os.name != 'nt':
            return str(nice_value or "?")
        mapping = {
            psutil.IDLE_PRIORITY_CLASS: "Idle",
            psutil.BELOW_NORMAL_PRIORITY_CLASS: "Ниже нормального",
            psutil.NORMAL_PRIORITY_CLASS: "Обычный",
            psutil.ABOVE_NORMAL_PRIORITY_CLASS: "Выше обычного",
            psutil.HIGH_PRIORITY_CLASS: "Высокий",
            psutil.REALTIME_PRIORITY_CLASS: "Реального времени"
        }
        return mapping.get(nice_value, str(nice_value or "?"))
    

    def make_non_critical(self):
        pid = self.get_selected_pid()
        if not pid:
            return

        if not messagebox.askyesno("Сделать не критичным", 
                                  f"Понизить приоритет и попытаться снять защиту процесса {pid}?\n"
                                  f"(требуются права администратора)"):
            return

        try:
            p = psutil.Process(pid)

            # 1. Понижаем приоритет максимально
            if os.name == 'nt':
                p.nice(psutil.IDLE_PRIORITY_CLASS)
            else:
                p.nice(19)

            # 2. Уменьшаем affinity (оставляем только 1-2 ядра, если много)
            if hasattr(p, 'cpu_affinity'):
                cpus = p.cpu_affinity()
                if len(cpus) > 2:
                    p.cpu_affinity(cpus[:2])  # оставляем первые два ядра

            # 3. Пытаемся снять критический флаг (требует админ-прав и Win10+)
            try:
                import ctypes
                from ctypes import wintypes

                kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
                ntdll = ctypes.WinDLL('ntdll')

                PROCESS_ALL_ACCESS = 0x1F0FFF
                ProcessBreakOnTermination = 29  # ProcessInformationClass

                handle = kernel32.OpenProcess(PROCESS_ALL_ACCESS, False, pid)
                if not handle:
                    raise ctypes.WinError(ctypes.get_last_error())

                class ULONG(ctypes.c_ulong):
                    pass

                break_on_termination = ULONG(0)
                return_length = wintypes.ULONG()

                status = ntdll.NtSetInformationProcess(
                    handle,
                    ProcessBreakOnTermination,
                    ctypes.byref(break_on_termination),
                    ctypes.sizeof(ULONG)
                )

                kernel32.CloseHandle(handle)

                if status == 0:
                    messagebox.showinfo("Успех", f"Процесс {pid} сделан некритичным (приоритет Idle + флаг снят)")
                else:
                    messagebox.showwarning("Частичный успех", "Приоритет понижен, но флаг защиты снять не удалось")
            except Exception as inner_e:
                messagebox.showwarning("Частичный успех", f"Приоритет понижен, но ошибка снятия защиты:\n{inner_e}")

        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сделать процесс некритичным:\n{e}")
if __name__ == "__main__":
    try:
        app = AdvancedTaskManagerGUI()
    except Exception as e:
        logger.critical(f"Критическая ошибка: {e}")
        sys.exit(1)