import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox
import winreg
import threading
import ctypes

def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except:
        return False


# В __init__ после super().__init__()
if not is_admin():
    messagebox.showwarning(
        title="Ограниченные права",
        message="Программа запущена без прав администратора.\n\n"
                "Большинство операций с реестром (особенно очистка IFEO в HKLM)\n"
                "не будут работать.\n\n"
                "Рекомендуется:\n"
                "• Закрыть программу\n"
                "• Правой кнопкой мыши → «Запуск от имени администратора»\n\n"
                "Продолжить в режиме только чтения?"
    )
    # Можно добавить кнопку "Перезапустить от админа", но это сложнее, так что пока просто предупреждаем и продолжаем.
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

# ─── Тексты (оставляем только необходимые) ───────────────────────────────
T = {
    "title": "Реестр Unlocker",
    "categories_title": "Категории",
    "select_category": "Выберите категорию",
    "status_title": "Журнал",
    "clear_log": "Очистить",
    "exit": "Закрыть",
    "scan_ifoe": "Сканировать IFEO (Debugger)",
    "scan_disallow": "Сканировать DisallowRun",
    "unlock_ifoe": "Очистить все Debugger (IFEO)",
    "unlock_disallow": "Очистить DisallowRun",
    "scanning": "Сканирование...",
    "no_found": "Ничего не найдено",
    "found": "Найдено: {}",
    "removed": "Удалено: {}",
    "error": "Ошибка: {}",
    "confirm_ifoe": "Удалить ВСЕ Debugger из IFEO?\n\nТребуются права администратора.",
    "confirm_disallow": "Удалить все ограничения DisallowRun?\n\nИзменения применятся после перезапуска explorer.exe или перезагрузки.",
}

# Категории (оставляем только релевантные)
CATEGORIES = [
    "Реестр → IFEO",
    "Реестр → DisallowRun",
    "Системные политики",
    "Автозагрузка",
    "Обход ограничений",
    "Питание",
    "Операции с пользователями",
    "Инструменты",
    "О программе"
]

class RegistryUnlocker(ctk.CTk):


    def __init__(self):
        super().__init__()
        self.title(T["title"])
        self.geometry("1000x650")
        
        # Делаем окно растягиваемым
        self.resizable(True, True)
        self.grid_columnconfigure(0, weight=0)     # левая панель - фиксированная
        self.grid_columnconfigure(1, weight=1)     # центр - растягивается
        self.grid_columnconfigure(2, weight=0)     # правая панель - фиксированная
        self.grid_rowconfigure(0, weight=1)

        # ─── Левая панель ─────────────────────────────────────
        self.left_frame = ctk.CTkFrame(self, width=220, corner_radius=0)
        self.left_frame.grid(row=0, column=0, sticky="nsew")
        self.left_frame.grid_propagate(False)

        ctk.CTkLabel(self.left_frame, text=T["categories_title"], font=("Segoe UI", 18, "bold")).pack(pady=(20, 10))

        self.category_buttons = []
        self.selected_category = tk.StringVar(value=CATEGORIES[0])

        for cat in CATEGORIES:
            btn = ctk.CTkButton(
                self.left_frame,
                text=cat,
                corner_radius=8,
                height=42,
                anchor="w",
                fg_color="transparent",
                text_color=("gray90", "gray80"),
                hover_color=("gray30", "gray25"),
                command=lambda c=cat: self.select_category(c)
            )
            btn.pack(fill="x", padx=12, pady=3)
            self.category_buttons.append(btn)

        # ─── Центральная область ──────────────────────────────
        self.center_frame = ctk.CTkScrollableFrame(self, corner_radius=0)
        self.center_frame.grid(row=0, column=1, sticky="nsew", padx=1)

        self.center_title = ctk.CTkLabel(
            self.center_frame, text=T["select_category"], font=("Segoe UI", 22, "bold")
        )
        self.center_title.pack(pady=30, padx=20)

        self.progress_bar = ctk.CTkProgressBar(self.center_frame, mode="indeterminate")
        self.progress_bar.pack(pady=20, fill="x", padx=30)
        self.progress_bar.stop()
        self.progress_bar.pack_forget()

        self.center_widgets = []

        # Первоначальная категория
        self.select_category(CATEGORIES[0])

        # ─── Правая панель (лог) ──────────────────────────────
        self.right_frame = ctk.CTkFrame(self, width=300, corner_radius=0)
        self.right_frame.grid(row=0, column=2, sticky="nsew")
        self.right_frame.grid_propagate(False)

        ctk.CTkLabel(self.right_frame, text=T["status_title"], font=("Segoe UI", 16, "bold")).pack(pady=(20, 10))

        self.status_text = ctk.CTkTextbox(self.right_frame, state="disabled", wrap="word")
        self.status_text.pack(padx=15, pady=(0, 10), fill="both", expand=True)

        btn_frame = ctk.CTkFrame(self.right_frame, fg_color="transparent")
        btn_frame.pack(pady=15, fill="x", padx=15)

        ctk.CTkButton(btn_frame, text=T["clear_log"], command=self.clear_log).pack(side="left", padx=8)
        ctk.CTkButton(btn_frame, text=T["exit"], fg_color="#c53030", hover_color="#9b2c2c", command=self.quit).pack(side="right", padx=8)

    def create_action_button(self, parent, text, command, **kwargs):
        default = {
            "corner_radius": 8,
            "height": 52,
            "anchor": "center",
            "font": ("Segoe UI", 14)
        }
        config = {**default, **kwargs}
        config["text"] = text
        config["command"] = command

        btn = ctk.CTkButton(parent, **config)
        btn.pack(fill="x", padx=30, pady=10)
        self.center_widgets.append(btn)
        self.after(60, btn.lift)
        return btn

    def select_category(self, category_name):
        self.selected_category.set(category_name)
        self.center_title.configure(text=category_name)

        for btn in self.category_buttons:
            if btn.cget("text") == category_name:
                btn.configure(fg_color=("gray30", "gray35"), text_color="white", hover=False)
            else:
                btn.configure(fg_color="transparent", text_color=("gray90", "gray80"), hover_color=("gray30", "gray25"))

        self.fade_out_widgets(self.center_widgets, callback=lambda: self.update_center_buttons(category_name))

    def fade_out_widgets(self, widgets, callback=None):
        def fade_step(widget, step=0):
            if step > 8:
                try:
                    widget.destroy()
                except:
                    pass
                return
            gray = max(20, 90 - step * 11)
            try:
                widget.configure(text_color=f"gray{gray}")
            except:
                pass
            self.after(30, lambda: fade_step(widget, step + 1))

        to_fade = [w for w in widgets if w != self.center_title and w != self.progress_bar]

        if not to_fade:
            self.center_widgets = []
            if callback:
                self.after(80, callback)
            return

        for widget in to_fade:
            fade_step(widget)

        self.after(380, lambda: setattr(self, "center_widgets", []))
        if callback:
            self.after(420, callback)

    def update_center_buttons(self, category):
        # Очищаем старые виджеты уже сделано в select_category через fade_out

        if category == "Реестр → IFEO":
            self.create_action_button(
            self.center_frame,
            text="Сканировать все Debugger (IFEO)",
            command=self.scan_all_debuggers,
            fg_color="#2563eb",
            hover_color="#1d4ed8"
            )
            self.create_action_button(
            self.center_frame,
            text="Очистить все Debugger (IFEO)",
            command=self.unlock_all_debuggers,
            fg_color="#dc2626",
            hover_color="#b91c1c",
            text_color="white"
            )

        elif category == "Реестр → DisallowRun":
            self.create_action_button(
            self.center_frame,
            text="Сканировать DisallowRun",
            command=self.scan_disallowrun,
            fg_color="#7c3aed",
            hover_color="#6d28d9"
            )
            self.create_action_button(
            self.center_frame,
            text="Очистить DisallowRun",
            command=self.unlock_disallowrun,
            fg_color="#dc2626",
            hover_color="#b91c1c",
            text_color="white"
            )

        elif category == "Обход ограничений":
            self.create_action_button(
            self.center_frame,
            text="Выполнить команду (cmd bypass)",
            command=self.open_cmd_executor,
            fg_color="#22c55e",
            hover_color="#16a34a"
            )
            self.create_action_button(
            self.center_frame,
            text="Мини-проводник",
            command=self.open_mini_explorer,
            fg_color="#eab308",
            hover_color="#ca8a04"
            )
            self.create_action_button(
            self.center_frame,
            text="Перезапустить explorer.exe",
            command=self.restart_explorer,
            fg_color="#f59e0b",
            hover_color="#d97706"
            )

        elif category == "Системные политики":
            self.create_action_button(
            self.center_frame,
            text="Сканировать Explorer-политики",
            command=self.scan_explorer_policies,
            fg_color="#06b6d4",
            hover_color="#0891b2"
            )
            self.create_action_button(
            self.center_frame,
            text="Очистить Explorer-политики",
            command=self.unlock_explorer_policies,
            fg_color="#dc2626",
            hover_color="#b91c1c",
            text_color="white"
            )

        elif category == "Инструменты":
            self.create_action_button(
            self.center_frame,
            text="Проверить права администратора",
            command=self.check_admin_rights,
            fg_color="#64748b",
            hover_color="#475569"
            )
            self.create_action_button(
            self.center_frame,
            text="Очистить журнал",
            command=self.clear_log,
            fg_color="#6b7280",
            hover_color="#4b5563"
            )

        elif category == "Автозагрузка":
            self.create_action_button(
            self.center_frame,
            text="Сканировать автозагрузку",
            command=self.scan_autorun,
            fg_color="#8b5cf6",
            hover_color="#7c3aed"
            )
            self.create_action_button(
            self.center_frame,
            text="Редактор автозагрузки (таблица)",
            command=self.open_autorun_editor,
            fg_color="#6366f1",
            hover_color="#4f46e5",
            text_color="white"
            )
            self.create_action_button(
            self.center_frame,
            text="Очистить всё (опасно)",
            command=self.unlock_autorun,
            fg_color="#ef4444",
            hover_color="#dc2626",
            text_color="white"
            )
        elif category == "Питание":
            self.create_action_button(
            self.center_frame,
            text="Выключить компьютер",
            command=self.shutdown,
            fg_color="#ef4444",
            hover_color="#dc2626",
            text_color="white"
            )
            self.create_action_button(
            self.center_frame,
            text="Перезагрузить компьютер",
            command=self.restart,
            fg_color="#f59e0b",
            hover_color="#d97706"
            )
            self.create_action_button(
            self.center_frame,
            text="Спящий режим",
            command=self.sleep,
            fg_color="#3b82f6",
            hover_color="#2563eb"
            )
            self.create_action_button(
            self.center_frame,
            text="Гибернация",
            command=self.hibernate,
            fg_color="#8b5cf6",
            hover_color="#7c3aed"
            )

        elif category == "Операции с пользователями":
            self.create_action_button(
                self.center_frame,
                text="Выход из системы",
                command=self.logoff,
                fg_color="#ef4444",
                hover_color="#dc2626",
                text_color="white"
            )
            self.create_action_button(
                self.center_frame,
                text="Заблокировать компьютер",
                command=self.lock,
                fg_color="#f59e0b",
                hover_color="#d97706"
            )
            self.create_action_button(
                self.center_frame,
                text="Создать нового пользователя",
                command=self.open_create_user_window,
                fg_color="#10b981",
                hover_color="#059669"
            )
        elif category == "О программе":
            about_text = (
            "FRRUnlocker / Registry Unlocker\n\n"
            "Версия: 0.1 (2026)\n"
            "Автор: Jacob\n\n"
            "Инструмент для анализа и снятия ограничений запуска программ в Windows.\n"
            "Используется для тестирования вредоносного ПО и обхода блокировок.\n\n"
            "Работает только с правами администратора.\n"
            "Будьте осторожны — удаление ключей может повлиять на систему!\n\n"
            "Source code: https://github.com/JacobMaxbetov/FRRUnlocker\n"
            "Привет, nedohackers!"
            )
            text_label = ctk.CTkLabel(
            self.center_frame,
            text=about_text,
            font=("Segoe UI", 13),
            justify="left",
            text_color="gray90"
            )
            text_label.pack(padx=30, pady=30)
            self.center_widgets.append(text_label)
            
            self.create_action_button(
            self.center_frame,
            text="Открыть GitHub",
            command=lambda: __import__('webbrowser').open('https://github.com/JacobMaxbetov/FRRUnlocker'),
            fg_color="#0ea5e9",
            hover_color="#0284c7"
            )
            

    # ─── Методы сканирования и очистки ────────────────────────────────

    def start_progress(self):
        self.progress_bar.pack(pady=20, fill="x", padx=30)
        self.progress_bar.start()

    def stop_progress(self):
        self.progress_bar.stop()
        self.progress_bar.pack_forget()

    def log(self, message, error=False):
        self.status_text.configure(state="normal")
        color = "#f87171" if error else "#86efac"
        tag = f"tag_{len(self.status_text.get('1.0', 'end'))}"
        self.status_text.insert("end", message + "\n", tag)
        self.status_text.tag_config(tag, foreground=color)
        self.status_text.see("end")
        self.status_text.configure(state="disabled")

    def clear_log(self):
        self.status_text.configure(state="normal")
        self.status_text.delete("1.0", "end")
        self.status_text.configure(state="disabled")

    # ─── IFEO (Debugger) ──────────────────────────────────────────────

    def scan_all_debuggers(self):
        self.log(T["scanning"])
        self.start_progress()
        threading.Thread(target=self._scan_all_debuggers_thread, daemon=True).start()

    def _scan_all_debuggers_thread(self):
        count = 0
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options", 0, winreg.KEY_READ)
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(key, i)
                    i += 1
                    subkey = winreg.OpenKey(key, sub, 0, winreg.KEY_READ)
                    try:
                        val, _ = winreg.QueryValueEx(subkey, "Debugger")
                        self.log(f"{T['found']} {sub} → {val}")
                        count += 1
                    except FileNotFoundError:
                        pass
                    winreg.CloseKey(subkey)
                except OSError:
                    break
            winreg.CloseKey(key)
            if count == 0:
                self.log(T["no_found"])
            else:
                self.log(f"Найдено записей: {count}")
        except Exception as e:
            self.log(f"{T['error']} {str(e)}", error=True)
        finally:
            self.after(0, self.stop_progress)

    def unlock_all_debuggers(self):
        if not messagebox.askyesno("Подтверждение", T["confirm_ifoe"]):
            self.log("Отменено")
            return
        self.log("Очистка IFEO...")
        self.start_progress()
        threading.Thread(target=self._unlock_all_debuggers_thread, daemon=True).start()

    def _unlock_all_debuggers_thread(self):
        count = 0
        try:
            base = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options", 0, winreg.KEY_READ | winreg.KEY_WRITE)
            i = 0
            while True:
                try:
                    sub_name = winreg.EnumKey(base, i)
                    i += 1
                    sub = winreg.OpenKey(base, sub_name, 0, winreg.KEY_READ | winreg.KEY_WRITE)
                    try:
                        winreg.DeleteValue(sub, "Debugger")
                        self.log(f"Удалено: {sub_name}")
                        count += 1
                    except FileNotFoundError:
                        pass
                    winreg.CloseKey(sub)
                except OSError:
                    break
            winreg.CloseKey(base)
            self.log(f"{T['removed']} {count}")
        except PermissionError:
            self.log("Нет прав. Запустите от имени администратора.", error=True)
        except Exception as e:
            self.log(f"{T['error']} {str(e)}", error=True)
        finally:
            self.after(0, self.stop_progress)

    # ─── DisallowRun ──────────────────────────────────────────────────

    def scan_disallowrun(self):
        self.log(T["scanning"])
        self.start_progress()
        threading.Thread(target=self._scan_disallowrun_thread, daemon=True).start()

    def _scan_disallowrun_thread(self):
        found = False
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer", 0, winreg.KEY_READ)
            try:
                val, _ = winreg.QueryValueEx(key, "DisallowRun")
                self.log(f"DisallowRun = {val}")
                found = True
            except FileNotFoundError:
                pass
            winreg.CloseKey(key)

            subkey_path = r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer\DisallowRun"
            try:
                sub = winreg.OpenKey(winreg.HKEY_CURRENT_USER, subkey_path, 0, winreg.KEY_READ)
                i = 0
                while True:
                    try:
                        name, value, _ = winreg.EnumValue(sub, i)
                        i += 1
                        self.log(f"Запрещено: {value} (№{name})")
                        found = True
                    except OSError:
                        break
                winreg.CloseKey(sub)
            except FileNotFoundError:
                pass

            if not found:
                self.log(T["no_found"])
        except Exception as e:
            self.log(f"{T['error']} {str(e)}", error=True)
        finally:
            self.after(0, self.stop_progress)

    def unlock_disallowrun(self):
        if not messagebox.askyesno("Подтверждение", T["confirm_disallow"]):
            self.log("Отменено")
            return
        self.log("Очистка DisallowRun...")
        self.start_progress()
        threading.Thread(target=self._unlock_disallowrun_thread, daemon=True).start()

    def _unlock_disallowrun_thread(self):
        removed = False
        try:
            base_path = r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer"
            base = winreg.OpenKey(winreg.HKEY_CURRENT_USER, base_path, 0, winreg.KEY_READ | winreg.KEY_WRITE)

            try:
                winreg.DeleteValue(base, "DisallowRun")
                self.log("Удалён параметр DisallowRun")
                removed = True
            except FileNotFoundError:
                pass

            sub_path = base_path + r"\DisallowRun"
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, sub_path)
                self.log("Удалён список запрещённых программ")
                removed = True
            except FileNotFoundError:
                pass

            winreg.CloseKey(base)

            if removed:
                self.log("Очистка завершена. Перезагрузка: не требуется.")
            else:
                self.log("Ничего не найдено для удаления.")
        except Exception as e:
            self.log(f"{T['error']} {str(e)}", error=True)
        finally:
            self.after(0, self.stop_progress)



    # ─── Explorer Policies ────────────────────────────────────────────────

    EXPLORER_POLICIES = [
        "NoRun",                # Убрать Run из Start
        "NoFind",               # Убрать Поиск
        "NoClose",              # Запретить завершение работы
        "NoControlPanel",       # Скрыть Панель управления
        "NoSetTaskbar",         # Запретить менять панель задач и Start
        "NoWindowsUpdate",      # Скрыть Windows Update
        "NoDesktop",            # Скрыть рабочий стол
        "NoChangeStartMenu",    # Запретить изменения Start Menu
        "NoWinKeys",            # Отключить Win-горячие клавиши
        "NoSMBalloonTip",       # Отключить подсказки о сетевых ресурсах
        "NoResolveTrack",       # Отключить недавние документы
        # Можно добавить больше: NoTrayContextMenu, NoViewContextMenu и т.д.
    ]

    def scan_explorer_policies(self):
        self.log("Сканирование основных политик Explorer...")
        self.start_progress()
        threading.Thread(target=self._scan_explorer_policies_thread, daemon=True).start()

    def _scan_explorer_policies_thread(self):
        found = False
        count = 0
        try:
            key_path = r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer"
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_READ)
            
            for policy in self.EXPLORER_POLICIES:
                try:
                    value, _ = winreg.QueryValueEx(key, policy)
                    if value == 1:
                        self.log(f"Найдена блокировка: {policy} = 1")
                        found = True
                        count += 1
                    elif value != 0:
                        self.log(f"{policy} = {value} (нестандартное значение)")
                        found = True
                except FileNotFoundError:
                    pass  # значения нет → ок
            
            winreg.CloseKey(key)
            
            if not found:
                self.log("Активных блокирующих политик Explorer не найдено")
            else:
                self.log(f"Обнаружено активных политик: {count}")
                
        except FileNotFoundError:
            self.log("Ветка Policies\\Explorer не существует → политик нет")
        except Exception as e:
            self.log(f"Ошибка сканирования: {str(e)}", error=True)
        finally:
            self.after(0, self.stop_progress)

    def unlock_explorer_policies(self):
        if not messagebox.askyesno(
            "Очистка политик Explorer",
            "Удалить ВСЕ найденные блокирующие политики Explorer?\n\n"
            "(NoRun, NoClose, NoControlPanel и другие)\n"
            "Изменения применятся после перезапуска explorer.exe или перезагрузки."
        ):
            self.log("Очистка политик отменена")
            return

        self.log("Очистка политик Explorer...")
        self.start_progress()
        threading.Thread(target=self._unlock_explorer_policies_thread, daemon=True).start()

    def _unlock_explorer_policies_thread(self):
        removed = 0
        try:
            key_path = r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer"
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_READ | winreg.KEY_WRITE)
            
            for policy in self.EXPLORER_POLICIES:
                try:
                    winreg.DeleteValue(key, policy)
                    self.log(f"Удалено: {policy}")
                    removed += 1
                except FileNotFoundError:
                    pass  # не было → ок
            
            winreg.CloseKey(key)
            
            if removed == 0:
                self.log("Не найдено политик для удаления")
            else:
                self.log(f"Удалено политик: {removed}")
                self.log("Рекомендация: перезапустить explorer.exe или компьютер")
                
        except FileNotFoundError:
            self.log("Ветка не существует → ничего удалять не нужно")
        except PermissionError:
            self.log("Нет прав на запись в реестр", error=True)
        except Exception as e:
            self.log(f"Ошибка очистки: {str(e)}", error=True)
        finally:
            self.after(0, self.stop_progress)




    def open_cmd_executor(self):
        win = ctk.CTkToplevel(self)
        win.title("Выполнить команду (cmd.exe bypass)")
        win.geometry("700x500")
        win.transient(self)
        win.grab_set()

        ctk.CTkLabel(win, text="Введите команду для выполнения в cmd.exe", font=("Segoe UI", 14)).pack(pady=10)

        text_input = ctk.CTkTextbox(win, height=80)
        text_input.pack(padx=15, pady=5, fill="x")

        output = ctk.CTkTextbox(win, state="disabled", height=300)
        output.pack(padx=15, pady=10, fill="both", expand=True)

        def run_command():
            cmd = text_input.get("1.0", "end").strip()
            if not cmd:
                return

            output.configure(state="normal")
            output.insert("end", f"> {cmd}\n")
            output.see("end")
            output.configure(state="disabled")

            try:
                import subprocess
                # Пробуем разные кодировки по очереди
                encodings = ['utf-8', 'cp1251', 'cp866']
                result = None

                for enc in encodings:
                    try:
                        result = subprocess.run(
                            cmd,
                            shell=True,
                            capture_output=True,
                            text=True,
                            encoding=enc,
                            errors='replace',           # заменяем нераспознанные символы на ?
                            timeout=30,
                            creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0
                        )
                        break  # если не упали — значит кодировка подошла
                    except UnicodeDecodeError:
                        continue
                    
                if result is None:
                    # если все кодировки провалились
                    output.configure(state="normal")
                    output.insert("end", f"Не удалось декодировать вывод ни в одной кодировке\n", "error")
                    output.see("end")
                    output.configure(state="disabled")
                    return

                output.configure(state="normal")
                output.insert("end", result.stdout)
                if result.stderr:
                    output.insert("end", f"\n--- Ошибка ---\n{result.stderr}\n", "error")
                output.insert("end", f"\nКод возврата: {result.returncode}\n\n")
                output.tag_config("error", foreground="#ff6b6b")
                output.see("end")
                output.configure(state="disabled")

            except Exception as e:
                output.configure(state="normal")
                output.insert("end", f"Ошибка запуска: {str(e)}\n", "error")
                output.see("end")
                output.configure(state="disabled")

        btn_frame = ctk.CTkFrame(win, fg_color="transparent")
        btn_frame.pack(pady=10, fill="x", padx=15)

        ctk.CTkButton(btn_frame, text="RUN", fg_color="#22c55e", hover_color="#16a34a", command=run_command).pack(side="right", padx=5)
        ctk.CTkButton(btn_frame, text="Очистить вывод", command=lambda: output.configure(state="normal") or output.delete("1.0", "end") or output.configure(state="disabled")).pack(side="left")

    def open_mini_explorer(self):
        win = ctk.CTkToplevel(self)
        win.title("Мини-проводник")
        win.geometry("900x600")
        win.transient(self)
        win.grab_set()

        path_var = tk.StringVar(value="C:\\")
        win.path_var = path_var   # ← сохраняем в атрибут окна

        header = ctk.CTkFrame(win)
        header.pack(fill="x", pady=(10, 0), padx=10)

        ctk.CTkLabel(header, text="Путь:").pack(side="left", padx=(10, 5), pady=8)
        entry = ctk.CTkEntry(header, textvariable=path_var)
        entry.pack(side="left", fill="x", expand=True, padx=5, pady=8)

        def go():
            self.load_folder(win, path_var.get(), tree)

        ctk.CTkButton(header, text="Перейти", width=100, command=go).pack(side="right", padx=10, pady=8)

        tree = ctk.CTkScrollableFrame(win)
        tree.pack(fill="both", expand=True, padx=10, pady=10)

        # начальная загрузка
        self.load_folder(win, path_var.get(), tree)


    def load_folder(self, window, path, container):
        for widget in container.winfo_children():
            widget.destroy()

        try:
            import os
            items = os.listdir(path)
            for item in sorted(items):
                full_path = os.path.join(path, item)
                is_dir = os.path.isdir(full_path)

                color = "#60a5fa" if is_dir else "#cbd5e1"
                icon = "📁" if is_dir else "📄"

                btn = ctk.CTkButton(
                    container,
                    text=f"{icon} {item}",
                    fg_color="transparent",
                    anchor="w",
                    text_color=color,
                    hover_color=("gray30", "gray25"),
                    command=lambda p=full_path, isd=is_dir: (
                        os.system(f'start "" "{p}"') if not isd else (
                            window.path_var.set(p) or
                            self.load_folder(window, p, container)
                        )
                    )
                )
                btn.pack(fill="x", pady=1)

        except PermissionError:
            ctk.CTkLabel(container, text="Нет доступа к этой папке", text_color="#ef4444").pack(pady=20)
        except Exception as e:
            ctk.CTkLabel(container, text=f"Ошибка: {str(e)}", text_color="#ef4444").pack(pady=20)


    def restart_explorer(self):
        if not messagebox.askyesno("Перезапуск", "Перезапустить проводник (explorer.exe)?\n\nЭто может помочь применить изменения после очистки."):
            return
        try:
            import os
            os.system("taskkill /f /im explorer.exe >nul 2>&1")
            os.system("start explorer.exe")
            self.log("Проводник перезапущен.")
        except Exception as e:
            self.log(f"Ошибка перезапуска explorer: {str(e)}", error=True)

    def check_admin_rights(self):
        import ctypes
        is_admin = ctypes.windll.shell32.IsUserAnAdmin() != 0
        if is_admin:
            messagebox.showinfo("Права доступа", "Программа запущена с правами администратора ✓")
            self.log("Права администратора: есть")
        else:
            messagebox.showwarning("Права доступа", "Программа запущена БЕЗ прав администратора ✗\n\nМногие операции очистки не сработают.")
            self.log("Права администратора: отсутствуют", error=True)

    AUTORUN_LOCATIONS = [
        # Run / RunOnce
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Run", "Run (машина)"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\RunOnce", "RunOnce (машина)"),
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", "Run (пользователь)"),
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\RunOnce", "RunOnce (пользователь)"),
        
        # Winlogon
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows NT\CurrentVersion\Winlogon", "Winlogon (Shell / Userinit / Notify)"),
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows NT\CurrentVersion\Winlogon", "Winlogon HKCU"),
    ]

    def _scan_autorun_thread(self):
            found_items = []
            try:
                # 1. Реестр: Run / RunOnce / Winlogon
                for hive, path, desc in self.AUTORUN_LOCATIONS:
                    try:
                        key = winreg.OpenKey(hive, path, 0, winreg.KEY_READ)
                        i = 0
                        while True:
                            try:
                                name, value, value_type = winreg.EnumValue(key, i)
                                i += 1
                                if value_type in (winreg.REG_SZ, winreg.REG_EXPAND_SZ):
                                    found_items.append({
                                        "location": desc,
                                        "key": name,
                                        "value": value,
                                        "path": path,
                                        "hive": hive
                                    })
                                    self.log(f"[{desc}] {name} → {value}")
                            except OSError:
                                break
                        winreg.CloseKey(key)
                    except FileNotFoundError:
                        pass

                # 2. Startup Folders (простая проверка)
                import os
                startup_paths = [
                    os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"),
                    os.path.expandvars(r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs\Startup")
                ]
                for sp in startup_paths:
                    if os.path.exists(sp):
                        for file in os.listdir(sp):
                            if file.lower().endswith(('.lnk', '.exe', '.bat', '.cmd', '.vbs', '.js', '.ps1')):
                                full = os.path.join(sp, file)
                                found_items.append({
                                    "location": "Startup Folder",
                                    "key": file,
                                    "value": full,
                                    "path": sp,
                                    "hive": None
                                })
                                self.log(f"[Startup Folder] {file} → {full}")

                # 3. Scheduled Tasks (базово)
                try:
                    import subprocess
                    result = subprocess.run(
                        ["schtasks", "/query", "/fo", "LIST", "/v"],
                        capture_output=True, text=True, timeout=15
                    )
                    if result.returncode == 0:
                        lines = result.stdout.splitlines()
                        for line in lines:
                            if "TaskName:" in line and "\\" in line:
                                task_name = line.split(":", 1)[1].strip()
                                self.log(f"[Scheduled Task] {task_name}")
                                found_items.append({
                                    "location": "Scheduled Tasks",
                                    "key": task_name,
                                    "value": "Active",
                                    "path": "Task Scheduler",
                                    "hive": None
                                })
                except Exception as e:
                    self.log(f"Ошибка чтения задач: {str(e)}", error=True)

                if not found_items:
                    self.log("Точек автозагрузки не обнаружено")
                else:
                    self.log(f"Найдено записей: {len(found_items)}")

            except Exception as e:
                self.log(f"Общая ошибка сканирования: {str(e)}", error=True)
            finally:
                self.after(0, self.stop_progress)

    def unlock_autorun(self):
            if not messagebox.askyesno(
                "Очистка автозагрузки",
                "Удалить/очистить ВСЕ найденные точки автозагрузки?\n\n"
                "Это включает Run/RunOnce, Winlogon, Startup Folder и задачи.\n"
                "Некоторые изменения требуют перезагрузки."
            ):
                self.log("Очистка автозагрузки отменена")
                return

            self.log("Запуск очистки автозагрузки...")
            self.start_progress()
            threading.Thread(target=self._unlock_autorun_thread, daemon=True).start()

    def open_autorun_editor(self):
        """Окно редактора автозагрузки с возможностью удаления"""
        win = ctk.CTkToplevel(self)
        win.title("Редактор автозагрузки")
        win.geometry("1200x700")
        win.transient(self)
        win.grab_set()
        win.resizable(True, True)

        ctk.CTkLabel(win, text="Точки автозагрузки (двойной клик по строке — редактировать значение)", 
                     font=("Segoe UI", 16, "bold")).pack(pady=12)

        table_frame = ctk.CTkScrollableFrame(win)
        table_frame.pack(fill="both", expand=True, padx=15, pady=(0, 15))

        # Заголовки (добавили колонку Действия)
        headers = ["Источник", "Имя параметра", "Значение", "Путь", "Действия"]
        header_row = ctk.CTkFrame(table_frame, fg_color="#2d3748")
        header_row.pack(fill="x")

        widths = [220, 220, 350, 280, 100]
        for i, h in enumerate(headers):
            lbl = ctk.CTkLabel(header_row, text=h, font=("Segoe UI", 12, "bold"), 
                               width=widths[i], anchor="w", padx=10)
            lbl.pack(side="left")

        self.autorun_rows = []  # для хранения строк

        def refresh_table():
            for row in self.autorun_rows:
                row.destroy()
            self.autorun_rows.clear()

            items = self._get_autorun_items()

            if not items:
                ctk.CTkLabel(table_frame, text="Записей не найдено", text_color="gray").pack(pady=40)
                return

            for item in items:
                row = ctk.CTkFrame(table_frame, fg_color="transparent")
                row.pack(fill="x", pady=2)

                # Источник
                ctk.CTkLabel(row, text=item["location"], width=widths[0], anchor="w", padx=10).pack(side="left")
                # Имя
                ctk.CTkLabel(row, text=item["key"], width=widths[1], anchor="w", padx=10).pack(side="left")
                # Значение (обрезаем длинные)
                val_text = item["value"][:70] + "..." if len(item["value"]) > 70 else item["value"]
                val_lbl = ctk.CTkLabel(row, text=val_text, width=widths[2], anchor="w", padx=10)
                val_lbl.pack(side="left")
                # Путь
                ctk.CTkLabel(row, text=item["path"], width=widths[3], anchor="w", padx=10).pack(side="left")

                # Кнопка удаления
                delete_btn = ctk.CTkButton(
                    row,
                    text="Удалить",
                    width=90,
                    height=28,
                    fg_color="#ef4444",
                    hover_color="#dc2626",
                    command=lambda it=item: self._delete_autorun_item(win, it, refresh_table)
                )
                delete_btn.pack(side="right", padx=10, pady=4)

                # Двойной клик по строке → редактирование (кроме файлов)
                if item["type"] == "registry":
                    for lbl in row.winfo_children()[:-1]:  # все кроме кнопки удаления
                        lbl.bind("<Double-Button-1>", lambda e, it=item: self._edit_autorun_item(win, it))

                self.autorun_rows.append(row)

        # Панель кнопок
        btn_frame = ctk.CTkFrame(win, fg_color="transparent")
        btn_frame.pack(fill="x", pady=10, padx=15)

        ctk.CTkButton(btn_frame, text="Обновить список", command=refresh_table).pack(side="left", padx=5)
        ctk.CTkButton(btn_frame, text="Закрыть", command=win.destroy).pack(side="right", padx=5)

        # Первое заполнение
        refresh_table()

    def _delete_autorun_item(self, parent_win, item, refresh_callback):
        """Удаление одной записи (реестр или файл)"""
        if item["type"] == "file":
            if not messagebox.askyesno("Удаление файла", 
                                      f"Удалить файл автозагрузки?\n{item['value']}\n\nЭто необратимо."):
                return
            try:
                import os
                os.remove(item["value"])
                self.log(f"Удалён файл: {item['value']}")
                messagebox.showinfo("Успех", "Файл удалён")
            except Exception as e:
                messagebox.showerror("Ошибка", f"Не удалось удалить файл:\n{str(e)}")
                self.log(f"Ошибка удаления файла: {str(e)}", error=True)
        else:
            # Реестр
            if not messagebox.askyesno("Удаление параметра", 
                                      f"Удалить параметр '{item['key']}'?\nЗначение: {item['value']}\n\n"
                                      "Это может повлиять на запуск системы."):
                return
            try:
                key = winreg.OpenKey(item["hive"], item["path"], 0, winreg.KEY_WRITE)
                winreg.DeleteValue(key, item["key"])
                winreg.CloseKey(key)
                self.log(f"Удалён параметр: {item['key']} из {item['path']}")
                messagebox.showinfo("Успех", "Параметр удалён")
            except Exception as e:
                messagebox.showerror("Ошибка", f"Не удалось удалить параметр:\n{str(e)}")
                self.log(f"Ошибка удаления: {str(e)}", error=True)

        # Обновляем таблицу после удаления
        refresh_callback()

    def _get_autorun_items(self):
        """Возвращает список всех найденных элементов автозагрузки (как в scan_autorun)"""
        items = []

        # Реестр
        for hive, path, desc in self.AUTORUN_LOCATIONS:
            try:
                key = winreg.OpenKey(hive, path, 0, winreg.KEY_READ)
                i = 0
                while True:
                    try:
                        name, value, vtype = winreg.EnumValue(key, i)
                        i += 1
                        if vtype in (winreg.REG_SZ, winreg.REG_EXPAND_SZ):
                            items.append({
                                "location": desc,
                                "key": name,
                                "value": value,
                                "path": path,
                                "hive": hive,
                                "type": "registry"
                            })
                    except OSError:
                        break
                winreg.CloseKey(key)
            except:
                pass

        # Startup Folder
        import os
        startup_paths = [
            os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"),
            os.path.expandvars(r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs\Startup")
        ]
        for sp in startup_paths:
            if os.path.exists(sp):
                for file in os.listdir(sp):
                    if file.lower().endswith(('.lnk', '.exe', '.bat', '.cmd', '.vbs', '.js', '.ps1')):
                        items.append({
                            "location": "Startup Folder",
                            "key": file,
                            "value": os.path.join(sp, file),
                            "path": sp,
                            "hive": None,
                            "type": "file"
                        })

        return items

    def _edit_autorun_item(self, parent_win, item):
        """Окно редактирования одного параметра"""
        if item["type"] == "file":
            messagebox.showinfo("Редактирование файла", "Файлы в папке Startup редактируются вручную.\nПуть: " + item["value"])
            return

        # Для реестра
        edit_win = ctk.CTkToplevel(parent_win)
        edit_win.title(f"Редактировать: {item['key']}")
        edit_win.geometry("600x300")
        edit_win.transient(parent_win)
        edit_win.grab_set()

        ctk.CTkLabel(edit_win, text=f"Источник: {item['location']}", font=("Segoe UI", 12)).pack(pady=8)
        ctk.CTkLabel(edit_win, text=f"Параметр: {item['key']}", font=("Segoe UI", 12)).pack(pady=4)
        ctk.CTkLabel(edit_win, text="Текущее значение:", font=("Segoe UI", 12)).pack(pady=4)

        current_val = ctk.CTkLabel(edit_win, text=item["value"], wraplength=550, justify="left")
        current_val.pack(pady=4, padx=15)

        ctk.CTkLabel(edit_win, text="Новое значение:", font=("Segoe UI", 12)).pack(pady=(12, 4))

        entry = ctk.CTkEntry(edit_win, width=500, height=36)
        entry.insert(0, item["value"])
        entry.pack(pady=4)

        def save():
            new_val = entry.get().strip()
            if new_val == item["value"]:
                edit_win.destroy()
                return

            if not messagebox.askyesno("Подтверждение", f"Изменить значение '{item['key']}' на:\n{new_val}\n\nПродолжить?"):
                return

            try:
                key = winreg.OpenKey(item["hive"], item["path"], 0, winreg.KEY_WRITE)
                winreg.SetValueEx(key, item["key"], 0, winreg.REG_SZ, new_val)
                winreg.CloseKey(key)
                self.log(f"Изменено: {item['key']} → {new_val}")
                messagebox.showinfo("Успех", "Значение обновлено")
                edit_win.destroy()
            except Exception as e:
                messagebox.showerror("Ошибка", f"Не удалось сохранить:\n{str(e)}")
                self.log(f"Ошибка изменения: {str(e)}", error=True)

        def delete():
            if not messagebox.askyesno("Удаление", f"Удалить параметр '{item['key']}'?\nЭто может повлиять на запуск системы."):
                return

            try:
                key = winreg.OpenKey(item["hive"], item["path"], 0, winreg.KEY_WRITE)
                winreg.DeleteValue(key, item["key"])
                winreg.CloseKey(key)
                self.log(f"Удалён параметр: {item['key']}")
                messagebox.showinfo("Успех", "Параметр удалён")
                edit_win.destroy()
            except Exception as e:
                messagebox.showerror("Ошибка", f"Не удалось удалить:\n{str(e)}")
                self.log(f"Ошибка удаления: {str(e)}", error=True)

        btn_frame = ctk.CTkFrame(edit_win, fg_color="transparent")
        btn_frame.pack(pady=20)

        ctk.CTkButton(btn_frame, text="Сохранить изменения", fg_color="#22c55e", command=save).pack(side="left", padx=10)
        ctk.CTkButton(btn_frame, text="Удалить параметр", fg_color="#ef4444", command=delete).pack(side="left", padx=10)
        ctk.CTkButton(btn_frame, text="Отмена", command=edit_win.destroy).pack(side="right", padx=10)

    def scan_autorun(self):
        self.log("Сканирование точек автозагрузки...")
        self.start_progress()
        threading.Thread(target=self._scan_autorun_thread, daemon=True).start()

        # После завершения потока — открываем редактор
        def after_scan():
            self.open_autorun_editor()
        self.after(100, after_scan)  # небольшая задержка, чтобы лог успел отобразиться

    def shutdown(self):
        if not messagebox.askyesno("Выключение", "Выключить компьютер прямо сейчас?"):
            return
        try:
            import os
            os.system("shutdown /s /t 0")
            self.log("Команда выключения отправлена")
        except Exception as e:
            self.log(f"Ошибка: {str(e)}", error=True)

    def restart(self):
        if not messagebox.askyesno("Перезагрузка", "Перезагрузить компьютер прямо сейчас?"):
            return
        try:
            import os
            os.system("shutdown /r /t 0")
            self.log("Команда перезагрузки отправлена")
        except Exception as e:
            self.log(f"Ошибка: {str(e)}", error=True)

    def sleep(self):
        if not messagebox.askyesno("Спящий режим", "Перевести компьютер в спящий режим?"):
            return
        try:
            import ctypes
            ctypes.windll.powrprof.SetSuspendState(0, 1, 0)  # 0 = сон, 1 = гибернация отключена
            self.log("Переход в спящий режим")
        except Exception as e:
            self.log(f"Ошибка: {str(e)}", error=True)

    def hibernate(self):
        if not messagebox.askyesno("Гибернация", "Перевести компьютер в режим гибернации?"):
            return
        try:
            import ctypes
            ctypes.windll.powrprof.SetSuspendState(1, 1, 0)  # 1 = гибернация
            self.log("Переход в гибернацию")
        except Exception as e:
            self.log(f"Ошибка: {str(e)}", error=True)

    def logoff(self):
        if not messagebox.askyesno("Выход из системы", "Выйти из текущей учётной записи?"):
            return
        try:
            import os
            os.system("shutdown /l")
            self.log("Команда выхода из системы отправлена")
        except Exception as e:
            self.log(f"Ошибка: {str(e)}", error=True)

    def lock(self):
        try:
            import ctypes
            ctypes.windll.user32.LockWorkStation()
            self.log("Рабочая станция заблокирована")
        except Exception as e:
            self.log(f"Ошибка блокировки: {str(e)}", error=True)

    def create_user(self):
        messagebox.showinfo("Создание пользователя", 
                           "Создание нового пользователя требует прав администратора.\n\n"
                           "Запустите cmd от имени администратора и выполните:\n"
                           "net user ИмяПароль /add\nnet localgroup administrators Имя /add")
        self.log("Инструкция по созданию пользователя выведена")


    def about(self):
        messagebox.showinfo(
            "О программе",
            "FRRUnlocker / Registry Unlocker\n\n"
            "Версия: 0.1 (2026)\n"
            "Автор: Jacob\n\n"
            "Инструмент для анализа и снятия ограничений запуска программ в Windows.\n"
            "Используется для тестирования вредоносного ПО и обхода блокировок.\n\n"
            "Работает только с правами администратора.\n"
            "Будьте осторожны — удаление ключей может повлиять на систему!\n\n"
            "Source code: https://github.com/JacobMaxbetov/FRRUnlocker\n"
            "Привет, nedohackers!"
        )

    def open_create_user_window(self):
        """Окно создания нового пользователя"""
        if not self.is_admin():
            messagebox.showerror("Ошибка доступа", 
                                "Создание пользователя требует запуска программы от имени администратора.\n\n"
                                "Закройте программу → правой кнопкой → «Запуск от имени администратора»")
            return

        win = ctk.CTkToplevel(self)
        win.title("Создать нового пользователя")
        win.geometry("500x500")
        win.transient(self)
        win.grab_set()
        win.resizable(False, False)

        ctk.CTkLabel(win, text="Создание новой учётной записи Windows", 
                     font=("Segoe UI", 16, "bold")).pack(pady=(20, 10))

        ctk.CTkLabel(win, text="Имя пользователя (без пробелов):", font=("Segoe UI", 12)).pack(pady=(10, 0))
        username_entry = ctk.CTkEntry(win, width=300, height=36)
        username_entry.pack(pady=5)

        ctk.CTkLabel(win, text="Пароль:", font=("Segoe UI", 12)).pack(pady=(15, 0))
        password_entry = ctk.CTkEntry(win, width=300, height=36, show="*")
        password_entry.pack(pady=5)

        ctk.CTkLabel(win, text="Подтвердите пароль:", font=("Segoe UI", 12)).pack(pady=(10, 0))
        confirm_entry = ctk.CTkEntry(win, width=300, height=36, show="*")
        confirm_entry.pack(pady=5)

        admin_var = tk.BooleanVar(value=False)
        admin_check = ctk.CTkCheckBox(win, text="Добавить в группу Администраторы", variable=admin_var)
        admin_check.pack(pady=15)

        status_label = ctk.CTkLabel(win, text="", text_color="gray", wraplength=450)
        status_label.pack(pady=10)

        def create():
            username = username_entry.get().strip()
            password = password_entry.get()
            confirm = confirm_entry.get()

            if not username:
                status_label.configure(text="Введите имя пользователя", text_color="#ef4444")
                return
            if " " in username:
                status_label.configure(text="Имя не должно содержать пробелы", text_color="#ef4444")
                return
            if len(password) < 4:
                status_label.configure(text="Пароль слишком короткий (минимум 4 символа)", text_color="#ef4444")
                return
            if password != confirm:
                status_label.configure(text="Пароли не совпадают", text_color="#ef4444")
                return

            group = "administrators" if admin_var.get() else "users"

            try:
                import subprocess
                # Создаём пользователя
                cmd_create = f'net user "{username}" "{password}" /add'
                result_create = subprocess.run(cmd_create, shell=True, capture_output=True, text=True)

                if result_create.returncode != 0:
                    status_label.configure(text=f"Ошибка создания: {result_create.stderr.strip()}", text_color="#ef4444")
                    self.log(f"Ошибка net user /add: {result_create.stderr}", error=True)
                    return

                # Добавляем в группу
                cmd_group = f'net localgroup "{group}" "{username}" /add'
                result_group = subprocess.run(cmd_group, shell=True, capture_output=True, text=True)

                if result_group.returncode != 0:
                    status_label.configure(text=f"Пользователь создан, но ошибка добавления в группу: {result_group.stderr.strip()}", text_color="#f59e0b")
                else:
                    status_label.configure(text=f"Пользователь '{username}' успешно создан и добавлен в {group}!", text_color="#22c55e")

                self.log(f"Создан пользователь: {username} (группа: {group})")

                # Предложение войти
                if messagebox.askyesno("Готово", 
                                      f"Пользователь {username} создан.\n\n"
                                      "Выйти из текущей сессии и войти под новым пользователем?\n"
                                      "(Сохраните все открытые файлы!)"):
                    import os
                    os.system("shutdown /l")
            except Exception as e:
                status_label.configure(text=f"Критическая ошибка: {str(e)}", text_color="#ef4444")
                self.log(f"Ошибка создания пользователя: {str(e)}", error=True)

        btn_frame = ctk.CTkFrame(win, fg_color="transparent")
        btn_frame.pack(pady=20, fill="x")

        ctk.CTkButton(btn_frame, text="Создать пользователя", fg_color="#10b981", hover_color="#059669", 
                      command=create).pack(side="left", padx=10)
        ctk.CTkButton(btn_frame, text="Отмена", command=win.destroy).pack(side="right", padx=10)

    def is_admin(self):
        """Проверяет, запущена ли программа от имени администратора"""
        try:
            return ctypes.windll.shell32.IsUserAnAdmin() != 0
        except:
            return False

if __name__ == "__main__":
    app = RegistryUnlocker()
    app.mainloop()