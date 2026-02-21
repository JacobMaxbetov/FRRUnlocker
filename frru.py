import cmd
import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox
import winreg
import threading
import ctypes
import os
import sys
import time
import subprocess
try:
    import psutil
    PSUTIL_OK = True
except ImportError:
    PSUTIL_OK = False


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
    "title": "FRRUnlocker",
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
    "Autorun Pro",
    "Обход ограничений",
    "Питание",
    "Операции с пользователями",
    "Инструменты",
    "USB / Съёмные носители",
    "О программе"
]
POLICIES_EXPLORER = {
    "NoRun": {
        "desc": "Блокировка окна «Выполнить» (Win+R)",
        "path": r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer",
        "value": "NoRun",
        "block": 1
    },
    "NoFind": {
        "desc": "Блокировка поиска в пуске",
        "path": r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer",
        "value": "NoFind",
        "block": 1
    },
    "NoDrives": {
        "desc": "Скрытие дисков из проводника",
        "path": r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer",
        "value": "NoDrives",
        "block": lambda v: v != 0  # любое ненулевое значение скрывает диски
    },
    "NoViewOnDrive": {
        "desc": "Блокировка доступа к дискам",
        "path": r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer",
        "value": "NoViewOnDrive",
        "block": lambda v: v != 0
    },
    "NoControlPanel": {
        "desc": "Блокировка Панели управления и Параметры",
        "path": r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer",
        "value": "NoControlPanel",
        "block": 1
    },
    "NoFolderOptions": {
        "desc": "Блокировка «Параметры папок»",
        "path": r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer",
        "value": "NoFolderOptions",
        "block": 1
    },
    "NoContextMenu": {
        "desc": "Блокировка контекстного меню (в некоторых местах)",
        "path": r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer",
        "value": "NoContextMenu",  # иногда NoContextMenusInStart
        "block": 1
    },
    "NoTrayContextMenu": {
        "desc": "Блокировка контекстного меню панели задач",
        "path": r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer",
        "value": "NoTrayContextMenu",
        "block": 1
    },
    "NoClose": {
        "desc": "Скрытие пункта выключения/перезагрузки",
        "path": r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer",
        "value": "NoClose",
        "block": 1
    },
    "NoCommonGroups": {
        "desc": "Скрытие общих групп в меню Пуск",
        "path": r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer",
        "value": "NoCommonGroups",
        "block": 1
    },
    "NoWinKeys": {
        "desc": "Отключение клавиши Win",
        "path": r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer",
        "value": "NoWinKeys",
        "block": 1
    },
    "NoChangingWallPaper": {
        "desc": "Запрет смены обоев",
        "path": r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer",
        "value": "NoChangingWallPaper",
        "block": 1
    },
    "NoSetTaskbar": {
        "desc": "Запрет изменений панели задач",
        "path": r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer",
        "value": "NoSetTaskbar",
        "block": 1
    },
    # Из System ветки
    "DisableTaskMgr": {
        "desc": "Блокировка диспетчера задач",
        "path": r"Software\Microsoft\Windows\CurrentVersion\Policies\System",
        "value": "DisableTaskMgr",
        "block": 1
    },
    "DisableRegistryTools": {
        "desc": "Блокировка regedit и regedt32",
        "path": r"Software\Microsoft\Windows\CurrentVersion\Policies\System",
        "value": "DisableRegistryTools",
        "block": 1
    },
    "DisableCMD": {
        "desc": "Блокировка cmd.exe (и иногда bat)",
        "path": r"Software\Policies\Microsoft\Windows\System",
        "value": "DisableCMD",
        "block": lambda v: v in (1, 2)  # 1 - cmd, 2 - cmd + скрипты
    },
    # Другие, которые реже, но можно добавить
    "DisableLockWorkstation": {
        "desc": "Запрет блокировки рабочего стола (Win+L)",
        "path": r"Software\Microsoft\Windows\CurrentVersion\Policies\System",
        "value": "DisableLockWorkstation",
        "block": 1
    },
    "DisableChangePassword": {
        "desc": "Запрет смены пароля",
        "path": r"Software\Microsoft\Windows\CurrentVersion\Policies\System",
        "value": "DisableChangePassword",
        "block": 1
    },

}

class RegistryUnlocker(ctk.CTk):





    def __init__(self):
        super().__init__()
        self.title(T["title"])
        self.geometry("1000x650")
        self.resizable(True, True)
        self.current_debugger_cmd = ""
        self.selected_processes = set()
        

        # Проверяем права один раз
        self.admin_mode = self.is_admin()

        # ─── Верхняя панель с предупреждением (если нет прав) ───────────────
        if not self.admin_mode:
            top_frame = ctk.CTkFrame(self, fg_color="#1e293b", corner_radius=0)
            top_frame.pack(fill="x", pady=0, padx=0)  # pack сверху

            warning_text = (
                "Программа запущена без прав администратора.\n"
                "Многие функции (создание пользователей, очистка реестра и т.д.) будут недоступны."
            )
            ctk.CTkLabel(top_frame, text=warning_text, text_color="#f87171", 
                         font=("Segoe UI", 13), justify="center").pack(pady=10)

            ctk.CTkButton(top_frame, text="Перезапустить с правами администратора",
                          fg_color="#22c55e", hover_color="#16a34a",
                          command=self.restart_as_admin).pack(pady=(0, 10))

        # ─── Основной контейнер для grid-раскладки ───────────────────────────
        main_container = ctk.CTkFrame(self, fg_color="transparent")
        main_container.pack(fill="both", expand=True)

        # Настраиваем grid внутри main_container
        main_container.grid_columnconfigure(0, weight=0)      # левая панель
        main_container.grid_columnconfigure(1, weight=1)      # центр
        main_container.grid_columnconfigure(2, weight=0)      # правая панель
        main_container.grid_rowconfigure(0, weight=1)

        # ─── Левая панель ────────────────────────────────────────────────────
        self.left_frame = ctk.CTkFrame(main_container, width=220, corner_radius=0)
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

        # ─── Центральная область ─────────────────────────────────────────────
        self.center_frame = ctk.CTkScrollableFrame(main_container, corner_radius=0)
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

        # ─── Правая панель (лог) ─────────────────────────────────────────────
        self.right_frame = ctk.CTkFrame(main_container, width=300, corner_radius=0)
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
            self.create_action_button(
                self.center_frame,
                text="Открыть в regedit (IFEO)",
                command=lambda: self.open_regedit_to_path(
                    r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options"
                ),
                fg_color="#0ea5e9",
                hover_color="#0284c7"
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
            self.create_action_button(
                self.center_frame,
                text="Открыть в regedit (HKLM DisallowRun)",
                command=lambda: self.open_regedit_to_path(
                    r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer"
                ),
                fg_color="#0ea5e9",
                hover_color="#0284c7"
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

            self.create_action_button(
                self.center_frame,
                text="Заменить sethc.exe на cmd.exe",
                command=self.replace_sethc,
                fg_color="#ef4444",
                hover_color="#dc2626",
                text_color="white"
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
            self.create_action_button(
            self.center_frame,
            text="Открыть в regedit (Explorer Policies)",
            command=lambda: self.open_regedit_to_path(
                r"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Policies\Explorer"
            ),
            fg_color="#0ea5e9",
            hover_color="#0284c7"
            )
            self.create_action_button(
                    self.center_frame,
                    text="Сканировать все ограничения",
                    command=self.scan_all_explorer_policies,
                    fg_color="#a855f7",
                    hover_color="#9333ea",
                    font=("Segoe UI", 16, "bold"),
                    height=50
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


            self.create_action_button(
                self.center_frame,
                text="Debugger Manager",
                command=self.open_debugger_manager,
                fg_color="#8b5cf6",
                hover_color="#7c3aed",
                font=("Segoe UI", 16, "bold"),
                height=50
            )

            self.create_action_button(
                self.center_frame,
                text="Вернуть язык системы (en-US)",
                command=self.reset_system_language,
                fg_color="#8b5cf6",
                hover_color="#7c3aed"
            )
            self.create_action_button(
                self.center_frame,
                text="Вернуть стандартный шрифт",
                command=self.reset_system_font,
                fg_color="#8b5cf6",
                hover_color="#7c3aed"
            )
            self.create_action_button(
                self.center_frame,
                text="Включить UAC",
                command=self.enable_uac,
                fg_color="#22c55e",
                hover_color="#16a34a"
            )

            self.create_action_button(
                self.center_frame,
                text="Добавить в автозагрузку",
                command=self.add_to_startup,
                fg_color="#8b5cf6",
                hover_color="#7c3aed"
            )
            self.create_action_button(
                self.center_frame,
                text="Удалить из автозагрузки",
                command=self.remove_from_startup,
                fg_color="#dc2626",
                hover_color="#b91c1c",
                text_color="white"
            )
            self.create_action_button(
                self.center_frame,
                text="Открыть Task Manager (v0.2, внешний, на python, в разработке)",
                command=self.open_taskmgr_v2,
                fg_color="#2563eb",
                hover_color="#1d4ed8"
            )
            self.create_action_button(
                self.center_frame,
                text="Открыть Task Manager (v0.1, внутри этого кода, в разработке)",
                command=self.open_task_manager,
                fg_color="#2563eb",
                hover_color="#1d4ed8"
            )
        

        elif category == "USB / Съёмные носители":
            self.create_action_button(
                self.center_frame,
                text="Сканировать USB-политики",
                command=self.scan_usb_policies,
                fg_color="#8b5cf6",
                hover_color="#7c3aed"
            )
            
            self.create_action_button(
                self.center_frame,
                text="Разрешить все USB-устройства",
                command=self.unlock_usb_policies,
                fg_color="#dc2626",
                hover_color="#b91c1c",
                text_color="white"
            )
            
            self.create_action_button(
                self.center_frame,
                text="Открыть в regedit (USBSTOR)",
                command=lambda: self.open_regedit_to_path(
                    r"HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Services\USBSTOR"
                ),
                fg_color="#0ea5e9",
                hover_color="#0284c7"
            )
            
            self.create_action_button(
                self.center_frame,
                text="Открыть в regedit (RemovableStorage)",
                command=lambda: self.open_regedit_to_path(
                    r"HKEY_LOCAL_MACHINE\SOFTWARE\Policies\Microsoft\Windows\RemovableStorageDevices"
                ),
                fg_color="#0ea5e9",
                hover_color="#0284c7"
            )



            

            self.create_action_button(
                self.center_frame,
                text="Запретить USB (Start=4)",
                command=self.disable_usb_quick,
                fg_color="#f97316",
                hover_color="#ea580c",
                text_color="white"
            )

            self.create_action_button(
                self.center_frame,
                text="Включить USB 'только чтение'",
                command=lambda: self.set_usb_read_only(True),
                fg_color="#f97316",
                hover_color="#ea580c"
            )

            self.create_action_button(
                self.center_frame,
                text="Выключить USB 'только чтение'",
                command=lambda: self.set_usb_read_only(False),
                fg_color="#22c55e",
                hover_color="#16a34a"
            )            
            

        elif category == "Autorun Pro":
            self.create_action_button(
            self.center_frame,
            text="Открыть Autorun Analyzer Pro",
            command=self.open_autorun_pro,
            fg_color="#8b5cf6",
            hover_color="#7c3aed",
            height=60,
            font=("Segoe UI", 16, "bold")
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
        removed = 0
        base_path = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options"
        
        try:
            # Открываем базовый ключ с правами на перечисление и удаление
            base_key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base_path, 0,
                                      winreg.KEY_READ | winreg.KEY_WRITE | winreg.KEY_ENUMERATE_SUB_KEYS)
            
            i = 0
            while True:
                try:
                    sub_name = winreg.EnumKey(base_key, i)
                    i += 1
                    
                    try:
                        sub_key = winreg.OpenKey(base_key, sub_name, 0,
                                                 winreg.KEY_READ | winreg.KEY_WRITE)
                        
                        # Проверяем, есть ли Debugger
                        has_debugger = False
                        debugger_value = None
                        j = 0
                        while True:
                            try:
                                val_name, val_data, val_type = winreg.EnumValue(sub_key, j)
                                j += 1
                                if val_name == "Debugger":
                                    has_debugger = True
                                    debugger_value = val_data
                                    self.log(f"Найден Debugger в {sub_name} → {val_data}")
                            except OSError:
                                break
                            
                        if has_debugger:
                            # Удаляем значение Debugger
                            try:
                                winreg.DeleteValue(sub_key, "Debugger")
                                removed += 1
                                self.log(f"Удалён Debugger из {sub_name}")
                            except:
                                pass
                            
                            # Проверяем, пустой ли ключ теперь (только стандартные значения или пусто)
                            # Если пустой — удаляем весь subkey
                            values_left = []
                            try:
                                k = 0
                                while True:
                                    values_left.append(winreg.EnumValue(sub_key, k)[0])
                                    k += 1
                            except OSError:
                                pass
                            
                            if not values_left or (len(values_left) == 1 and "Debugger" in values_left):  # был только он
                                try:
                                    winreg.DeleteKey(base_key, sub_name)
                                    self.log(f"Удалён пустой ключ {sub_name}")
                                    removed += 1  # считаем как удаление записи
                                except PermissionError:
                                    self.log(f"Нет прав удалить ключ {sub_name}", error=True)
                                except OSError as e:
                                    self.log(f"Не удалось удалить ключ {sub_name}: {e}", error=True)
                        
                        winreg.CloseKey(sub_key)
                    except PermissionError as e:
                        self.log(f"Отказано в доступе к ключу {sub_name} (защищённый, пропускаем): {e}", warning=True)
                        continue  # ← важно: продолжаем перебор следующих ключей!
                    
                except OSError:  # больше нет субключей
                    break
                
            winreg.CloseKey(base_key)
            
            if removed > 0:
                self.log(f"Очистка IFEO завершена. Удалено: {removed} элементов/ключей")
            else:
                self.log("Ничего не найдено для удаления в IFEO")
        
        except PermissionError:
            self.log("Нет прав администратора на HKLM\\...\\IFEO", error=True)
        except Exception as e:
            self.log(f"Ошибка очистки IFEO: {str(e)}", error=True)
        
        self.after(0, self.stop_progress)

    # ─── DisallowRun ──────────────────────────────────────────────────

    def scan_disallowrun(self):
        self.log(T["scanning"])
        self.start_progress()
        threading.Thread(target=self._scan_disallowrun_thread, daemon=True).start()

    def _scan_disallowrun_thread(self):
        found = False
        locations = [
            (winreg.HKEY_CURRENT_USER,  "HKCU", r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer"),
            (winreg.HKEY_LOCAL_MACHINE, "HKLM", r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer"),
        ]

        for hive, short, base_path in locations:
            try:
                key = winreg.OpenKey(hive, base_path, 0, winreg.KEY_READ)
                try:
                    val, _ = winreg.QueryValueEx(key, "DisallowRun")
                    self.log(f"[{short}] DisallowRun = {val}")
                    found = True
                except FileNotFoundError:
                    pass

                sub_path = base_path + r"\DisallowRun"
                try:
                    sub = winreg.OpenKey(hive, sub_path, 0, winreg.KEY_READ)
                    i = 0
                    while True:
                        try:
                            name, value, _ = winreg.EnumValue(sub, i)
                            i += 1
                            self.log(f"[{short}\\DisallowRun] {value} (№{name})")
                            found = True
                        except OSError:
                            break
                    winreg.CloseKey(sub)
                except FileNotFoundError:
                    pass
                winreg.CloseKey(key)
            except Exception as e:
                self.log(f"Ошибка чтения {short}: {str(e)}", error=True)

        if not found:
            self.log(T["no_found"])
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
        locations = [
            (winreg.HKEY_CURRENT_USER,  r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer"),
        ]

        for hive, base_path in locations:
            try:
                key = winreg.OpenKey(hive, base_path, 0, winreg.KEY_READ | winreg.KEY_WRITE)
                try:
                    winreg.DeleteValue(key, "DisallowRun")
                    self.log(f"Удалён DisallowRun в { 'HKCU' if hive == winreg.HKEY_CURRENT_USER else 'HKLM' }")
                    removed = True
                except FileNotFoundError:
                    pass

                sub_path = base_path + r"\DisallowRun"
                try:
                    winreg.DeleteKey(hive, sub_path)
                    self.log(f"Удалён ключ DisallowRun в { 'HKCU' if hive == winreg.HKEY_CURRENT_USER else 'HKLM' }")
                    removed = True
                except FileNotFoundError:
                    pass
                winreg.CloseKey(key)
            except PermissionError:
                self.log(f"Нет прав на запись в { 'HKCU' if hive == winreg.HKEY_CURRENT_USER else 'HKLM' }", error=True)
            except Exception as e:
                self.log(f"Ошибка очистки { 'HKCU' if hive == winreg.HKEY_CURRENT_USER else 'HKLM' }: {str(e)}", error=True)

        if removed:
            self.log("Очистка завершена. Может потребоваться перезапуск explorer.exe")
        else:
            self.log("Ничего не найдено для удаления.")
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
        # Основные точки запуска программ
        (winreg.HKEY_CURRENT_USER,   r"Software\Microsoft\Windows\CurrentVersion\Run",         "Run (пользователь)"),
        (winreg.HKEY_LOCAL_MACHINE,  r"Software\Microsoft\Windows\CurrentVersion\Run",         "Run (машина)"),
        (winreg.HKEY_CURRENT_USER,   r"Software\Microsoft\Windows\CurrentVersion\RunOnce",     "RunOnce (пользователь)"),
        (winreg.HKEY_LOCAL_MACHINE,  r"Software\Microsoft\Windows\CurrentVersion\RunOnce",     "RunOnce (машина)"),

        # Winlogon — только Shell и Userinit (остальное — не автозагрузка программ)
        (winreg.HKEY_LOCAL_MACHINE,  r"Software\Microsoft\Windows NT\CurrentVersion\Winlogon", "Winlogon Shell / Userinit"),

        # AppInit_DLLs — классика для инъекций DLL
        (winreg.HKEY_LOCAL_MACHINE,  r"Software\Microsoft\Windows NT\CurrentVersion\Windows",  "AppInit_DLLs"),

        # Boot Execute — сессионные менеджеры и известные DLL
        (winreg.HKEY_LOCAL_MACHINE,  r"System\CurrentControlSet\Control\Session Manager",     "BootExecute / KnownDlls"),

        # Wow6432Node — для 32-битных программ на 64-битной системе
        (winreg.HKEY_LOCAL_MACHINE,  r"Software\Wow6432Node\Microsoft\Windows\CurrentVersion\Run", "Run (Wow6432Node)"),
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

    def open_autorun_editor(self, item):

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
            lbl = ctk.CTkLabel(
                header_row,
                text=h,
                width=widths[i],
                wraplength=widths[i] - 20,
                anchor="w",
                padx=10
            )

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

                ctk.CTkLabel(row, text=item["location"], width=widths[0], anchor="w", padx=10, wraplength=widths[0]-20).pack(side="left")
                ctk.CTkLabel(row, text=item["key"], width=widths[1], anchor="w", padx=10, wraplength=widths[1]-20).pack(side="left")
                val_text = item["value"][:70] + "..." if len(item["value"]) > 70 else item["value"]
                ctk.CTkLabel(row, text=val_text, width=widths[2], anchor="w", padx=10, wraplength=widths[2]-20).pack(side="left")
                ctk.CTkLabel(row, text=item["path"], width=widths[3], anchor="w", padx=10, wraplength=widths[3]-20).pack(side="left")
                
                sig = item.get("signature", "—")
                sig_color = "#22c55e" if "Trusted" in sig or "Microsoft" in sig else \
                            "#ef4444" if "Unsigned" in sig or "Suspicious" in sig else "gray"

                ctk.CTkLabel(row, text=sig, width=140, anchor="w", padx=10, text_color=sig_color).pack(side="left")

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

                        # Фильтр мусора: пропускаем типичные неисполняемые значения
                        if name in ["CachedLogonsCount", "LegalNoticeCaption", "LegalNoticeText",
                                    "PowerdownAfterShutdown", "PreCreateKnownFolders", "ReportBootOk",
                                    "AutoLogonSID", "LastUsedUserName", "DeviceNotSelectedTimeout",
                                    "TransmissionRetryTimeout", "Win32kLastWriteTime", "scremoveoption"]:
                            continue

                        # Пропускаем нулевые/пустые значения
                        if vtype == winreg.REG_DWORD and value == 0:
                            continue
                        if vtype == winreg.REG_SZ and (value.strip() == "" or value.strip() == "0"):
                            continue

                        # Для Winlogon оставляем только Shell и Userinit
                        if "Winlogon" in desc and name not in ["Shell", "Userinit", "ShellAppRuntime", "ShellInfrastructure"]:
                            continue

                        file_path = self._extract_file_path(value)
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
                    full = os.path.join(sp, file)
                    if file.lower().endswith(('.lnk', '.exe', '.bat', '.cmd', '.vbs', '.js', '.ps1')):
                        items.append({
                            "location": "Startup Folder",
                            "key": file,
                            "value": full,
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




    def open_autorun_pro(self):
        self.log("Открытие Autorun Analyzer Pro...")
        self.start_progress()
        threading.Thread(target=self._scan_autorun_thread, daemon=True).start()
        
        def after_scan():
            self.stop_progress()
            self.open_autorun_editor(None)
        self.after(500, after_scan)



    def _get_advanced_autorun_items(self):
        items = []

        # Реестр (Run, RunOnce, Winlogon и др.)
        for hive, path, desc in self.AUTORUN_LOCATIONS:
            try:
                key = winreg.OpenKey(hive, path, 0, winreg.KEY_READ)
                i = 0
                while True:
                    try:
                        name, value, _ = winreg.EnumValue(key, i)
                        i += 1
                        file_path = self._extract_file_path(value)
                        hash_val = self._get_file_hash(file_path) if file_path else "—"
                        sig = self._get_signature_status(file_path) if file_path else "—"

                        items.append({
                            "location": desc,
                            "key": name,
                            "value": value,
                            "path": path,
                            "hive": hive,
                            "type": "registry",
                            "hash": hash_val,
                            "signature": sig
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
                    full = os.path.join(sp, file)
                    if file.lower().endswith(('.lnk', '.exe', '.bat', '.cmd', '.vbs', '.js', '.ps1')):
                        hash_val = self._get_file_hash(full)
                        sig = self._get_signature_status(full)
                        items.append({
                            "location": "Startup Folder",
                            "key": file,
                            "value": full,
                            "path": sp,
                            "hive": None,
                            "type": "file",
                            "hash": hash_val,
                            "signature": sig
                        })

        return items

    def _extract_file_path(self, value):
        """Пытается извлечь путь к исполняемому файлу из значения реестра"""
        import re
        match = re.search(r'([a-zA-Z]:\\[^"]+?\.(exe|bat|cmd|vbs|js|ps1))', value, re.IGNORECASE)
        return match.group(1) if match else None

    def _get_file_hash(self, path):
        """Вычисляет SHA256 хеш файла"""
        if not path or not os.path.exists(path):
            return "—"
        try:
            import hashlib
            sha256 = hashlib.sha256()
            with open(path, "rb") as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    sha256.update(chunk)
            return sha256.hexdigest()[:16] + "..."
        except:
            return "Ошибка"

    def _get_signature_status(self, path):
        if not path or not os.path.exists(path):
            return "—"

        try:
            result = subprocess.run(
                ['powershell', '-NoProfile', '-Command',
                 f'(Get-AuthenticodeSignature "{path}").Status'],
                capture_output=True, text=True, timeout=5
            )
            status = result.stdout.strip()

            if "Valid" in status:
                signer = subprocess.run(
                    ['powershell', '-NoProfile', '-Command',
                     f'(Get-AuthenticodeSignature "{path}").SignerCertificate.Subject'],
                    capture_output=True, text=True, timeout=4
                ).stdout.strip().lower()

                if "microsoft" in signer:
                    return "Trusted (Microsoft)"
                elif "adobe" in signer or "google" in signer or "apple" in signer or "mozilla" in signer:
                    return "Trusted (известный вендор)"
                else:
                    return "Подписан"
            elif "NotSigned" in status:
                return "Unsigned (без подписи)"
            elif "HashMismatch" in status:
                return "Suspicious (повреждена подпись)"
            else:
                return "Unknown"
        except:
            return "Unsigned"

    def open_task_manager(self):
        win = ctk.CTkToplevel(self)
        win.title("Диспетчер задач")
        win.geometry("1400x850")
        win.transient(self)
        win.grab_set()

        ctk.CTkLabel(win, text="Диспетчер задач", font=("Segoe UI", 18, "bold")).pack(pady=15)

        # Панель управления
        controls = ctk.CTkFrame(win, fg_color="transparent")
        controls.pack(fill="x", padx=15, pady=5)

        ctk.CTkLabel(controls, text="Поиск:").pack(side="left", padx=5)
        search_entry = ctk.CTkEntry(controls, width=350)
        search_entry.pack(side="left", padx=5)

        sort_var = tk.StringVar(value="Память ↓")
        sort_menu = ctk.CTkOptionMenu(controls, values=["PID ↑", "PID ↓", "Имя ↑", "Имя ↓", "Память ↑", "Память ↓"],
                                      variable=sort_var)
        sort_menu.pack(side="left", padx=15)

        kill_selected_btn = ctk.CTkButton(controls, text="Завершить выбранные", fg_color="#ef4444", hover_color="#dc2626",
                                          state="disabled", command=lambda: self._kill_selected_processes(win))
        kill_selected_btn.pack(side="right", padx=5)

        ctk.CTkButton(controls, text="Обновить", command=lambda: refresh()).pack(side="right", padx=5)

        table_frame = ctk.CTkScrollableFrame(win)
        table_frame.pack(fill="both", expand=True, padx=15, pady=10)

        selected_pids = set()  # множество выделенных PID

        def refresh():
            nonlocal selected_pids
            selected_pids.clear()
            kill_selected_btn.configure(state="disabled")

            # Очистка старой таблицы
            for w in table_frame.winfo_children():
                w.destroy()

            search_text = search_entry.get().lower().strip()
            sort_option = sort_var.get()

            # Заголовок таблицы
            header = ctk.CTkFrame(table_frame, fg_color="#2d3748")
            header.pack(fill="x")

            cols = ["PID", "Имя", "Пользователь", "CPU %", "Память", "Путь", "Запущен"]
            widths = [80, 200, 120, 80, 110, 400, 110]

            for title, w in zip(cols, widths):
                ctk.CTkLabel(header, text=title, width=w, anchor="w", padx=8, font=("Segoe UI", 11, "bold")).pack(side="left")

            # Сбор процессов
            processes = []
            try:
                for p in psutil.process_iter(['pid', 'name', 'exe', 'memory_info', 'memory_percent',
                                              'cpu_percent', 'create_time', 'username']):
                    try:
                        info = {
                            'pid': p.pid,
                            'name': p.name() or '—',
                            'user': p.username() or '—',
                            'cpu_pct': round(p.cpu_percent(interval=0.1), 1),
                            'mem_mb': round(p.memory_info().rss / 1024 / 1024, 1) if p.memory_info() else 0,
                            'path': p.exe() or '—',
                            'start_time': time.strftime("%H:%M:%S", time.localtime(p.create_time())) if p.create_time() else '—'
                        }
                        if search_text and search_text not in info['name'].lower() and search_text not in info['path'].lower():
                            continue
                        processes.append(info)
                    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                        continue
                    
                # Сортировка
                if sort_option == "Память ↓":
                    processes.sort(key=lambda x: x['mem_mb'], reverse=True)
                elif sort_option == "Память ↑":
                    processes.sort(key=lambda x: x['mem_mb'])
                elif sort_option == "PID ↓":
                    processes.sort(key=lambda x: x['pid'], reverse=True)
                elif sort_option == "PID ↑":
                    processes.sort(key=lambda x: x['pid'])
                elif sort_option == "Имя ↓":
                    processes.sort(key=lambda x: x['name'].lower(), reverse=True)
                elif sort_option == "Имя ↑":
                    processes.sort(key=lambda x: x['name'].lower())

                # Отрисовка строк
                for info in processes[:500]:  # лимит на случай тысяч процессов
                    row = ctk.CTkFrame(table_frame, fg_color="transparent")
                    row.pack(fill="x", pady=1)

                    # Выделение при клике
                    def on_click(event, pid=info['pid'], r=row):
                        nonlocal selected_pids
                        if pid in selected_pids:
                            selected_pids.remove(pid)
                            r.configure(fg_color="transparent")
                        else:
                            selected_pids.add(pid)
                            r.configure(fg_color="#374151")  # серый фон выделения

                        kill_selected_btn.configure(state="normal" if selected_pids else "disabled")

                    row.bind("<Button-1>", on_click)
                    for child in row.winfo_children():
                        child.bind("<Button-1>", lambda e, pid=info['pid'], r=row: on_click(e, pid, r))

                    # Контекстное меню (ПКМ)
                    def show_menu(event, pid=info['pid']):
                        menu = tk.Menu(win, tearoff=0)
                        menu.add_command(label=f"Завершить {len(selected_pids) if selected_pids else 'процесс'}",
                                         command=lambda: self._kill_selected_processes(win))
                        try:
                            menu.tk_popup(event.x_root, event.y_root)
                        finally:
                            menu.grab_release()

                    row.bind("<Button-3>", show_menu)
                    for child in row.winfo_children():
                        child.bind("<Button-3>", lambda e, pid=info['pid']: show_menu(e, pid))

                    # Заполнение строки
                    values = [
                        str(info['pid']),
                        info['name'],
                        info['user'],
                        f"{info['cpu_pct']}%",
                        f"{info['mem_mb']} МБ",
                        info['path'][:60] + "..." if len(info['path']) > 60 else info['path'],
                        info['start_time'],
                    ]

                    for val, w in zip(values, widths):
                        lbl = ctk.CTkLabel(row, text=val, width=w, anchor="w", padx=8, wraplength=w-16)
                        lbl.pack(side="left")

                    kill_btn = ctk.CTkButton(row, text="⊗", width=30, height=24,
                                             fg_color="#dc2626", hover_color="#b91c1c",
                                             command=lambda p=info['pid']: self._kill_process(p, refresh))
                    kill_btn.pack(side="right", padx=4, pady=2)

            except Exception as e:
                ctk.CTkLabel(table_frame, text=f"Ошибка: {str(e)}", text_color="#ef4444").pack(pady=40)

        refresh()





    def _kill_process(self, pid, refresh_callback):
        try:
            p = psutil.Process(pid)
            p.terminate()
            self.log(f"Завершён процесс PID {pid}")
        except Exception as e:
            self.log(f"Ошибка завершения PID {pid}: {str(e)}", error=True)
        refresh_callback()


    def _kill_selected_processes(self, window):
        if not selected_pids:
            messagebox.showinfo("Нет выбора", "Выделите хотя бы один процесс")
            return

        count = len(selected_pids)
        if not messagebox.askyesno("Подтверждение", f"Завершить {count} процессов?\nЭто может привести к потере данных."):
            return

        killed = 0
        errors = []

        for pid in list(selected_pids):
            try:
                p = psutil.Process(pid)
                p.terminate()
                killed += 1
                self.log(f"Завершён процесс PID {pid}")
            except Exception as e:
                errors.append(f"PID {pid}: {str(e)}")

        messagebox.showinfo("Результат", f"Завершено: {killed} из {count}\nОшибок: {len(errors)}")
        if errors:
            self.log("Ошибки завершения:\n" + "\n".join(errors), error=True)

        refresh()  # обновляем таблицу

    def _get_process_criticality(self, name, path):
        """Оценка критичности процесса (Low / Medium / High / Critical)"""
        name_lower = name.lower()
        path_lower = path.lower() if path else ""

        # Критические системные процессы (нельзя трогать)
        if name_lower in ["system", "smss.exe", "csrss.exe", "wininit.exe", "services.exe",
                          "lsass.exe", "svchost.exe", "winlogon.exe", "explorer.exe"]:
            return "Critical (системный)"

        # Высокая критичность (часто используются малварью)
        high_risk = ["cmd.exe", "powershell.exe", "wscript.exe", "cscript.exe", "mshta.exe",
                     "rundll32.exe", "regsvr32.exe", "conhost.exe", "dllhost.exe"]
        if name_lower in high_risk or "temp" in path_lower or "appdata" in path_lower:
            return "High (риск)"

        # Средняя (браузеры, подозрительные пути)
        if "chrome.exe" in name_lower or "firefox.exe" in name_lower or "msedge.exe" in name_lower:
            return "Medium (браузер)"

        # Всё остальное
        return "Low"
    

    def restart_as_admin(self):
        """Перезапуск программы с правами администратора"""
        import sys
        import ctypes

        if self.is_admin():
            return  # уже админ

        try:
            # Запускаем себя заново с runas
            ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, " ".join(sys.argv), None, 1)
            self.quit()  # закрываем текущий экземпляр
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось перезапустить с правами:\n{str(e)}")

    def open_regedit_to_path(self, reg_path):
        """Открывает regedit и переходит к указанной ветке через LastKey"""
        try:
            # Полный путь должен начинаться с HKEY_XXX\...
            # Если путь уже с HKEY_, оставляем как есть
            full_path = reg_path
            if not full_path.startswith("HKEY_") and not full_path.startswith("HK"):
                full_path = "HKEY_LOCAL_MACHINE\\" + reg_path.lstrip("\\")

            # Записываем в LastKey
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Applets\Regedit",
                0,
                winreg.KEY_WRITE
            )
            winreg.SetValueEx(key, "LastKey", 0, winreg.REG_SZ, full_path)
            winreg.CloseKey(key)

            # Запускаем regedit (с -m для множественных экземпляров, если уже открыт)
            subprocess.Popen(["regedit", "-m"])

            self.log(f"Открыт regedit → {full_path}")

        except PermissionError:
            self.log("Нет прав на запись в HKCU\\...\\Regedit\\LastKey", error=True)
            messagebox.showerror("Ошибка", "Запустите программу от имени администратора")
        except FileNotFoundError:
            # Ключ Applets\Regedit может не существовать — создаём
            try:
                winreg.CreateKey(
                    winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Applets\Regedit"
                )
                # Повторяем попытку
                self.open_regedit_to_path(reg_path)  # рекурсия 1 раз
            except Exception as e:
                self.log(f"Не удалось создать/открыть LastKey: {str(e)}", error=True)
        except Exception as e:
            self.log(f"Ошибка открытия regedit: {str(e)}", error=True)








#USB

    def scan_usb_policies(self):
        self.log("Сканирование настроек USB и съёмных носителей...")
        self.start_progress()
        threading.Thread(target=self._scan_usb_policies_thread, daemon=True).start()

    def _scan_usb_policies_thread(self):
        found_restriction = False

        # 1. USBSTOR
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                 r"SYSTEM\CurrentControlSet\Services\USBSTOR",
                                 0, winreg.KEY_READ)
            try:
                val, typ = winreg.QueryValueEx(key, "Start")
                if val == 4:
                    self.log("USBSTOR → Start = 4 → USB-накопители **отключены**")
                    found_restriction = True
                else:
                    self.log(f"USBSTOR → Start = {val} → включён ({val})")
            except FileNotFoundError:
                self.log("Значение 'Start' в USBSTOR не найдено (очень странно, драйвер сломан?)", error=True)
            winreg.CloseKey(key)
        except FileNotFoundError:
            self.log("Ключ USBSTOR отсутствует → USB-накопители не устанавливались никогда", warning=True)  # или info
        except Exception as e:
            self.log(f"Ошибка чтения USBSTOR: {str(e)}", error=True)

        # 2. RemovableStorageDevices\Deny_All
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                 r"SOFTWARE\Policies\Microsoft\Windows\RemovableStorageDevices",
                                 0, winreg.KEY_READ)
            try:
                val, _ = winreg.QueryValueEx(key, "Deny_All")
                if val == 1:
                    self.log("Deny_All = 1 → все съёмные носители запрещены (политика)")
                    found_restriction = True
                else:
                    self.log(f"Deny_All = {val} (не 1 → не активно)")
            except FileNotFoundError:
                self.log("Ключ RemovableStorageDevices/Deny_All не существует → нет такой политики")
            winreg.CloseKey(key)
        except FileNotFoundError:
            self.log("Раздел RemovableStorageDevices не существует → нет групповых политик по USB")
        except Exception as e:
            self.log(f"Ошибка чтения RemovableStorageDevices: {str(e)}", error=True)

        if not found_restriction:
            self.log("Активных ограничений USB/съёмных носителей **не обнаружено** (нормально для большинства ПК)")
        else:
            self.log("Обнаружены активные блокировки USB — можно разблокировать кнопкой выше")


    def unlock_usb_policies(self):
        if not messagebox.askyesno("USB", "Разрешить USB-устройства и съёмные носители?\n(удалить блокировки)"):
            return
        self.log("Разблокировка USB...")
        self.start_progress()
        threading.Thread(target=self._unlock_usb_policies_thread, daemon=True).start()

    def _unlock_usb_policies_thread(self):
        try:
            # Восстановить USBSTOR (Start=3)
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                r"SYSTEM\CurrentControlSet\Services\USBSTOR", 0, winreg.KEY_WRITE)
            winreg.SetValueEx(key, "Start", 0, winreg.REG_DWORD, 3)
            winreg.CloseKey(key)
            self.log("USBSTOR → Start = 3 (включено)")

            # Удалить Deny_All
            try:
                winreg.DeleteKey(winreg.HKEY_LOCAL_MACHINE,
                    r"SOFTWARE\Policies\Microsoft\Windows\RemovableStorageDevices")
                self.log("Удалён ключ RemovableStorageDevices")
            except FileNotFoundError:
                pass

            self.log("Обычно изменения применятся после перезагрузки\nНа моем ПК без перезагрузки сработало, я хз как.")
        except Exception as e:
            self.log(f"Ошибка: {str(e)}", error=True)
        self.after(0, self.stop_progress)


    def scan_applocker(self):
        self.log("Проверка AppLocker / WDAC...")
        self.start_progress()
        threading.Thread(target=self._scan_applocker_thread, daemon=True).start()

    def _scan_applocker_thread(self):
        try:
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 "Get-AppLockerPolicy -Effective | Select -ExpandProperty RuleCollections"],
                capture_output=True, text=True, timeout=8
            )
            if "RuleCollection" in result.stdout or len(result.stdout.strip()) > 10:
                self.log("AppLocker правила обнаружены:")
                self.log(result.stdout.strip()[:800] + "..." if len(result.stdout) > 800 else result.stdout.strip())
            else:
                self.log("AppLocker / WDAC правила не найдены или не активны")

            # WDAC
            wdac = subprocess.run(
                ["powershell", "-Command", "(Get-CimInstance -Namespace root\\Microsoft\\Windows\\CI -ClassName MSFT_CIPolicyInfo).PolicyID"],
                capture_output=True, text=True
            )
            if wdac.stdout.strip():
                self.log(f"WDAC политика активна (PolicyID: {wdac.stdout.strip()})")
            else:
                self.log("WDAC не обнаружен")
        except Exception as e:
            self.log(f"Ошибка проверки AppLocker/WDAC: {str(e)}", error=True)
        self.after(0, self.stop_progress)

    def disable_usb_quick(self):
        if not messagebox.askyesno("Блокировка USB",
                                  "Запретить все USB-устройства?\n\n"
                                  "(Start=4 в USBSTOR)\n"
                                  "Требуется перезагрузка для полного эффекта."):
            return

        self.log("Быстрая блокировка USB...")
        self.start_progress()
        threading.Thread(target=self._disable_usb_thread, daemon=True).start()

    def _disable_usb_thread(self):
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                r"SYSTEM\CurrentControlSet\Services\USBSTOR", 0,
                winreg.KEY_WRITE)
            winreg.SetValueEx(key, "Start", 0, winreg.REG_DWORD, 4)
            winreg.CloseKey(key)
            self.log("USBSTOR → Start = 4 (отключено)")
            self.log("Для применения → перезагрузите компьютер")
        except PermissionError:
            self.log("Нет прав администратора", error=True)
        except FileNotFoundError:
            self.log("Ключ USBSTOR не найден", error=True)
        except Exception as e:
            self.log(f"Ошибка: {str(e)}", error=True)
        finally:
            self.after(0, self.stop_progress)


    def scan_all_explorer_policies(self):
        self.log("Сканирование всех популярных ограничений Explorer / System...")
        self.start_progress()
        threading.Thread(target=self._scan_all_policies_thread, daemon=True).start()

    def _scan_all_policies_thread(self):
        global POLICIES_EXPLORER
        found_count = 0
        locations = [
            (winreg.HKEY_CURRENT_USER,  "HKCU"),
            (winreg.HKEY_LOCAL_MACHINE, "HKLM"),
        ]

        for hive, short in locations:
            for name, info in POLICIES_EXPLORER.items():
                path = info["path"]
                val_name = info["value"]
                block_cond = info["block"]

                try:
                    key = winreg.OpenKey(hive, path, 0, winreg.KEY_READ)
                    try:
                        val, _ = winreg.QueryValueEx(key, val_name)
                        is_blocked = (
                            callable(block_cond) and block_cond(val)
                        ) or (
                            not callable(block_cond) and val == block_cond
                        )

                        if is_blocked:
                            self.log(f"[{short}] {name} = {val} → {info['desc']}")
                            found_count += 1
                        # else: можно логировать "не активно", но чтобы не засорять — пропускаем
                    except FileNotFoundError:
                        pass  # значения нет — ок
                    winreg.CloseKey(key)
                except FileNotFoundError:
                    pass  # пути нет — ок
                except Exception as e:
                    self.log(f"Ошибка проверки [{short}\\{path}\\{val_name}]: {e}", error=True)

        if found_count == 0:
            self.log("Активных ограничений из списка не обнаружено")
        else:
            self.log(f"Обнаружено активных ограничений: {found_count}")
            self.log("Для очистки используйте соответствующие кнопки или добавьте 'Очистить все'")

        self.after(0, self.stop_progress)





    def open_debugger_manager(self):
        if not self.admin_mode:
            messagebox.showwarning("Права", "Функция требует запуска от имени администратора!")
            return

        # Создаём модальное окно
        self.debugger_win = ctk.CTkToplevel(self)
        self.debugger_win.title("Debugger Manager — Ловушки процессов")
        self.debugger_win.geometry("1100x700")
        self.debugger_win.resizable(True, True)
        self.debugger_win.transient(self)
        self.debugger_win.grab_set()

        # Сброс состояний
        if not hasattr(self, 'selected_processes'):
            self.selected_processes = set()
        self.selected_processes.clear()

        if not hasattr(self, 'proc_check_vars'):
            self.proc_check_vars = {}
        else:
            self.proc_check_vars.clear()

        # Переменная для счётчика выбранных
        self.selected_label_var = tk.StringVar(value="Выбрано: ничего")

        # Основная сетка
        self.debugger_win.grid_columnconfigure(0, weight=1)
        self.debugger_win.grid_columnconfigure(1, weight=2)
        self.debugger_win.grid_columnconfigure(2, weight=1)
        self.debugger_win.grid_rowconfigure(0, weight=1)

        # ─── Левая панель: Запущенные процессы ────────────────────────────────
        left_frame = ctk.CTkFrame(self.debugger_win, fg_color="transparent")
        left_frame.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)

        ctk.CTkLabel(left_frame, text="Запущенные процессы", font=("Segoe UI", 16, "bold")).pack(pady=10)

        # Поиск + кнопка обновить
        search_frame = ctk.CTkFrame(left_frame, fg_color="transparent")
        search_frame.pack(fill="x", pady=5)

        self.proc_search = ctk.CTkEntry(search_frame, placeholder_text="Поиск по имени...")
        self.proc_search.pack(side="left", fill="x", expand=True, padx=(0, 5))

        ctk.CTkButton(search_frame, text="Обновить", width=80, command=self.refresh_process_list).pack(side="right")

        # Список с чекбоксами
        self.proc_list_frame = ctk.CTkScrollableFrame(left_frame, fg_color="#1e293b")
        self.proc_list_frame.pack(fill="both", expand=True, pady=5)

        # ─── Центр: Настройка ловушки ────────────────────────────────────────
        center_frame = ctk.CTkFrame(self.debugger_win, fg_color="transparent")
        center_frame.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)

        ctk.CTkLabel(center_frame, text="Настройка ловушки", font=("Segoe UI", 18, "bold")).pack(pady=15)

        # Счётчик
        ctk.CTkLabel(center_frame, textvariable=self.selected_label_var, text_color="#94a3b8").pack(pady=5)

        # Шаблон замены
        ctk.CTkLabel(center_frame, text="Шаблон замены:").pack(anchor="w", padx=10, pady=5)
        self.template_combo = ctk.CTkComboBox(
            center_frame,
            values=[
                "Тихий выход (рекомендуется)",
                "Пустой cmd (exit)",
                "Открыть калькулятор скрыто",
                "Записать в лог и выйти",
                "Custom команда..."
            ],
            state="readonly"
        )
        self.template_combo.pack(fill="x", padx=10, pady=5)
        self.template_combo.bind("<<ComboboxSelected>>", self.on_template_select)

        # Поле команды
        ctk.CTkLabel(center_frame, text="Команда Debugger:").pack(anchor="w", padx=10, pady=5)
        self.debugger_cmd_entry = ctk.CTkEntry(center_frame, height=60, font=("Consolas", 12))
        self.debugger_cmd_entry.pack(fill="x", padx=10, pady=5)

        # Чекбокс скрытого запуска
        self.hidden_var = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            center_frame,
            text="Скрытый запуск (добавить -WindowStyle Hidden и т.п.)",
            variable=self.hidden_var
        ).pack(anchor="w", padx=10, pady=5)

        self.blacklist_warning = ctk.CTkLabel(center_frame, text="", text_color="#f87171", wraplength=350)
        self.blacklist_warning.pack(pady=5)

        # Кнопки действий
        btn_frame = ctk.CTkFrame(center_frame, fg_color="transparent")
        btn_frame.pack(pady=20)

        ctk.CTkButton(btn_frame, text="Применить ловушку", fg_color="#dc2626", hover_color="#b91c1c",
                      command=self.apply_selected_debugger).pack(side="left", padx=10)

        ctk.CTkButton(btn_frame, text="Отмена", fg_color="#4b5563", hover_color="#374151",
                      command=self.debugger_win.destroy).pack(side="left", padx=10)

        # Предпросмотр
        preview_label = ctk.CTkLabel(center_frame, text="Предпросмотр:", font=("Segoe UI", 12, "bold"))
        preview_label.pack(anchor="w", padx=10, pady=(15,5))

        self.preview_text = ctk.CTkTextbox(center_frame, height=80, state="disabled", fg_color="#111827")
        self.preview_text.pack(fill="x", padx=10)

        # ─── Правая панель: Активные ловушки ────────────────────────────────
        right_frame = ctk.CTkFrame(self.debugger_win, fg_color="transparent")
        right_frame.grid(row=0, column=2, sticky="nsew", padx=10, pady=10)

        ctk.CTkLabel(right_frame, text="Активные ловушки (IFEO)", font=("Segoe UI", 16, "bold")).pack(pady=10)

        self.active_list_frame = ctk.CTkScrollableFrame(right_frame, fg_color="#1e293b")
        self.active_list_frame.pack(fill="both", expand=True, pady=5)

        ctk.CTkButton(right_frame, text="Очистить все ловушки", fg_color="#ef4444", hover_color="#dc2626",
                      command=self.clear_all_debuggers).pack(pady=15, fill="x", padx=10)

        # ─── Инициализация шаблона по умолчанию (БЕЗ рекурсии!) ─────────────
        default_template = "Тихий выход (рекомендуется)"
        self.template_combo.set(default_template)

        # Явно применяем значение шаблона
        templates = {
            "Тихий выход (рекомендуется)": r'"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe" -WindowStyle Hidden -NoProfile -Command "exit"',
            "Пустой cmd (exit)": r'"C:\Windows\System32\cmd.exe" /c exit 0',
            "Открыть калькулятор скрыто": r'"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe" -WindowStyle Hidden -Command "Start-Process calc.exe -WindowStyle Hidden"',
            "Записать в лог и выйти": r'"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe" -WindowStyle Hidden -Command "Add-Content C:\\temp\\blocked.log \"Blocked at $(Get-Date)\"; exit"',
            "Custom команда...": ""
        }

        self.current_debugger_cmd = templates.get(default_template, "")
        self.debugger_cmd_entry.delete(0, "end")
        self.debugger_cmd_entry.insert(0, self.current_debugger_cmd)
        self.debugger_cmd_entry.configure(state="disabled")
        self.update_preview(self.current_debugger_cmd)

        # Загружаем данные
        self.refresh_process_list()
        self.refresh_active_debuggers()


    def refresh_process_list(self):
        for widget in self.proc_list_frame.winfo_children():
            widget.destroy()

        if not PSUTIL_OK:
            ctk.CTkLabel(self.proc_list_frame, text="psutil не установлен", text_color="#ef4444").pack(pady=20)
            return

        filter_text = self.proc_search.get().lower().strip()

        processes = []
        for p in psutil.process_iter(['pid', 'name', 'exe', 'username']):
            try:
                info = p.info
                if filter_text and filter_text not in info['name'].lower():
                    continue
                processes.append(info)
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                pass



        self.proc_check_vars = {}
        self.selected_processes.clear()   # если нужно сбросить выбор

        sorted_processes = sorted(processes, key=lambda x: x['name'].lower())[:300]

        for proc in sorted_processes:
            name = proc['name']
            pid = proc['pid']


            path = proc.get('exe', 'N/A')  
            if path is None:
                path = '[нет пути / системный процесс]'
            elif len(path) > 60:
                path = path[:57] + '...'

            # создаём строку
            row = ctk.CTkFrame(self.proc_list_frame, fg_color="transparent")
            row.pack(fill="x", pady=2, padx=5)

            var = tk.BooleanVar(value=False)
            self.proc_check_vars[name] = var   # ключ — имя exe, значение — переменная

            chk = ctk.CTkCheckBox(
                row,
                text=f"{name} (PID {pid})   →   {path}",
                variable=var,
                font=("Segoe UI", 12),
                command=lambda n=name, v=var: self.toggle_process(n, v.get())
            )
            chk.pack(side="left", fill="x", expand=True)

        if not sorted_processes:
            ctk.CTkLabel(self.proc_list_frame, text="Процессы не найдены", text_color="gray").pack(pady=20)

    def toggle_process(self, name, value):
        if value == 1:
            self.selected_processes.add(name)
        else:
            self.selected_processes.discard(name)
        count = len(self.selected_processes)
        self.selected_label_var.set(f"Выбрано: {count} процесс(ов)" if count else "Выбрано: ничего")

    def on_template_select(self, event):
        templates = {
            "Тихий выход (рекомендуется)": 
                r'"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe" -WindowStyle Hidden -NoProfile -Command "exit"',
            "Пустой cmd (exit)": 
                r'"C:\Windows\System32\cmd.exe" /c exit 0',
            "Открыть калькулятор скрыто": 
                r'"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe" -WindowStyle Hidden -Command "Start-Process calc.exe -WindowStyle Hidden"',
            "Записать в лог и выйти": 
                r'"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe" -WindowStyle Hidden -Command "Add-Content C:\\temp\\blocked.log \"Blocked at $(Get-Date)\"; exit"',
            "Custom команда...": ""
        }

        selected = self.template_combo.get()
        
        self.on_template_select(None)  
        cmd = templates.get(selected, "")

        self.current_debugger_cmd = cmd  # ← сохраняем здесь

        self.debugger_cmd_entry.delete(0, "end")
        self.debugger_cmd_entry.insert(0, cmd)

        if selected == "Custom команда...":
            self.debugger_cmd_entry.configure(state="normal")
            self.debugger_cmd_entry.focus_set()
        else:
            self.debugger_cmd_entry.configure(state="disabled")

        self.update_preview(cmd)

    def update_preview(self, cmd):
        self.preview_text.configure(state="normal")
        self.preview_text.delete("0.0", "end")
        self.preview_text.insert("0.0", cmd or "Введите команду...")
        self.preview_text.configure(state="disabled")

    def apply_selected_debugger(self):
        # Определяем, откуда брать команду
        selected_template = self.template_combo.get()
        if selected_template == "Custom команда...":
            cmd = self.debugger_cmd_entry.get().strip()
        else:
            cmd = self.current_debugger_cmd.strip()

        if not cmd:
            messagebox.showwarning("Ошибка", "Команда Debugger не задана")
            return

        if not self.selected_processes:
            messagebox.showwarning("Ошибка", "Выберите хотя бы один процесс")
            return

        preview = f"Значение Debugger:\n{cmd}"
        if not messagebox.askyesno("Подтверждение", 
                                  f"Установить ловушку для {len(self.selected_processes)} процессов?\n\n{preview}"):
            return

        success = 0
        skipped = 0

        for exe in self.selected_processes:
            lower_exe = exe.lower()
            if lower_exe in ["explorer.exe", "svchost.exe", "lsass.exe", "csrss.exe", 
                            "winlogon.exe", "services.exe", "ntoskrnl.exe", "smss.exe"]:
                self.log(f"Пропущен критический процесс: {exe}", error=True)
                skipped += 1
                continue

            key_path = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\\" + exe

            try:
                key = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, key_path)
                winreg.SetValueEx(key, "Debugger", 0, winreg.REG_SZ, cmd)
                winreg.CloseKey(key)
                self.log(f"Установлена ловушка: {exe} → {cmd}")
                success += 1
            except PermissionError:
                self.log("Нет прав администратора на HKLM", error=True)
                break
            except Exception as e:
                self.log(f"Ошибка для {exe}: {str(e)}", error=True)

        msg = f"Успешно установлено: {success}"
        if skipped:
            msg += f"\nПропущено критических: {skipped}"
        messagebox.showinfo("Результат", msg)

        self.refresh_active_debuggers()

    def refresh_active_debuggers(self):
        for widget in self.active_list_frame.winfo_children():
            widget.destroy()

        base_path = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options"
        try:
            base_key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base_path, 0, winreg.KEY_READ)
            i = 0
            while True:
                try:
                    sub_name = winreg.EnumKey(base_key, i)
                    i += 1
                    sub_key = winreg.OpenKey(base_key, sub_name, 0, winreg.KEY_READ)
                    try:
                        dbg, _ = winreg.QueryValueEx(sub_key, "Debugger")
                        row = ctk.CTkFrame(self.active_list_frame, fg_color="transparent")
                        row.pack(fill="x", pady=3, padx=5)

                        ctk.CTkLabel(row, text=f"{sub_name} → {dbg[:60]}{'...' if len(dbg)>60 else ''}",
                                     font=("Consolas", 11)).pack(side="left", fill="x", expand=True)

                        ctk.CTkButton(row, text="Удалить", width=80, fg_color="#ef4444", hover_color="#dc2626",
                                      command=lambda k=sub_name: self.remove_debugger(k)).pack(side="right")
                    except FileNotFoundError:
                        pass
                    winreg.CloseKey(sub_key)
                except OSError:
                    break
            winreg.CloseKey(base_key)
        except Exception as e:
            ctk.CTkLabel(self.active_list_frame, text=f"Ошибка чтения IFEO: {e}", text_color="#ef4444").pack(pady=20)

    def remove_debugger(self, exe_name):
        if not messagebox.askyesno("Удаление", f"Удалить ловушку для {exe_name}?"):
            return

        key_path = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\\" + exe_name
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path, 0, winreg.KEY_WRITE)
            winreg.DeleteValue(key, "Debugger")
            winreg.CloseKey(key)
            self.log(f"Удалена ловушка: {exe_name}")
            # Если ключ пустой — можно удалить весь ключ, но опционально
        except FileNotFoundError:
            pass
        except Exception as e:
            self.log(f"Ошибка удаления {exe_name}: {e}", error=True)

        self.refresh_active_debuggers()

    def clear_all_debuggers(self):
        if not messagebox.askyesno("Очистка", "Удалить ВСЕ ловушки IFEO?\nЭто затронет все программы с установленным Debugger!"):
            return
        # Здесь можно перебрать все ключи и удалить значение Debugger
        # Для простоты — пока просто сообщение
        messagebox.showinfo("В разработке", "Полная очистка всех ловушек пока в разработке.\nИспользуйте удаление по одной.")


    def reset_system_language(self):
        if not messagebox.askyesno("Язык", "Вернуть системный язык на английский (en-US)?\n\nИзменения применятся после перезагрузки."):
            return

        self.log("Восстановление языка...")
        self.start_progress()
        threading.Thread(target=self._reset_language_thread, daemon=True).start()

    def _reset_language_thread(self):
        try:
            # PowerShell команда для установки en-US как дефолт
            cmd = [
                "powershell",
                "-Command",
                "Set-SystemPreferredUILanguage en-US; Set-WinUILanguageOverride en-US; Set-WinUserLanguageList en-US -Force"
            ]
            subprocess.run(cmd, check=True, capture_output=True)
            self.log("Язык системы установлен на en-US. Перезагрузите компьютер.")
        except Exception as e:
            self.log(f"Ошибка восстановления языка: {str(e)}", error=True)
        self.after(0, self.stop_progress)


    def reset_system_font(self):
        if not messagebox.askyesno("Шрифт", "Вернуть стандартный системный шрифт (Segoe UI)?\n\nТребуется перезапуск explorer.exe."):
            return

        self.log("Восстановление шрифта...")
        self.start_progress()
        threading.Thread(target=self._reset_font_thread, daemon=True).start()

    def _reset_font_thread(self):
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts", 0, winreg.KEY_WRITE)
            # Стандартные значения для Segoe UI
            winreg.SetValueEx(key, "Segoe UI (TrueType)", 0, winreg.REG_SZ, "segoeui.ttf")
            winreg.SetValueEx(key, "Segoe UI Bold (TrueType)", 0, winreg.REG_SZ, "segoeuib.ttf")
            winreg.SetValueEx(key, "Segoe UI Italic (TrueType)", 0, winreg.REG_SZ, "segoeuii.ttf")
            winreg.CloseKey(key)
            self.log("Шрифт восстановлен. Перезапускаем explorer...")
            subprocess.run("taskkill /f /im explorer.exe & start explorer.exe", shell=True)
            self.log("Шрифт применён.")
        except Exception as e:
            self.log(f"Ошибка восстановления шрифта: {str(e)}", error=True)
        self.after(0, self.stop_progress)

    def enable_uac(self):
        if not messagebox.askyesno("UAC", "Включить UAC (Контроль учётных записей)?\n\nИзменения применятся после перезагрузки."):
            return

        self.log("Включение UAC...")
        self.start_progress()
        threading.Thread(target=self._enable_uac_thread, daemon=True).start()

    def _enable_uac_thread(self):
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System", 0, winreg.KEY_WRITE)
            winreg.SetValueEx(key, "EnableLUA", 0, winreg.REG_DWORD, 1)
            winreg.SetValueEx(key, "ConsentPromptBehaviorAdmin", 0, winreg.REG_DWORD, 5)  # Prompt for consent
            winreg.SetValueEx(key, "PromptOnSecureDesktop", 0, winreg.REG_DWORD, 1)
            winreg.CloseKey(key)
            self.log("UAC включён. Перезагрузите компьютер для применения.")
        except Exception as e:
            self.log(f"Ошибка включения UAC: {str(e)}", error=True)
        self.after(0, self.stop_progress)

    def set_usb_read_only(self, enable):
        desc = "включить" if enable else "выключить"
        if not messagebox.askyesno("USB", f"{desc.capitalize()} режим 'только чтение' для USB-флешек?\n\nЗапрет записи на съёмные носители. Применится после перезагрузки."):
            return

        self.log(f"{desc.capitalize()} USB 'только чтение'...")
        self.start_progress()
        threading.Thread(target=self._set_usb_read_only_thread, args=(enable,), daemon=True).start()

    def _set_usb_read_only_thread(self, enable):
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\StorageDevicePolicies", 0, winreg.KEY_WRITE)
            val = 1 if enable else 0
            winreg.SetValueEx(key, "WriteProtect", 0, winreg.REG_DWORD, val)
            winreg.CloseKey(key)
            self.log(f"WriteProtect = {val}. Перезагрузите для применения. Для теста — отключите/подключите USB.")
        except FileNotFoundError:
            # Ключ не существует — создаём
            key = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\StorageDevicePolicies")
            val = 1 if enable else 0
            winreg.SetValueEx(key, "WriteProtect", 0, winreg.REG_DWORD, val)
            winreg.CloseKey(key)
            self.log(f"Ключ создан, WriteProtect = {val}. Перезагрузите.")
        except Exception as e:
            self.log(f"Ошибка: {str(e)}", error=True)
        self.after(0, self.stop_progress)

    def add_to_startup(self):
       if not messagebox.askyesno("Автозагрузка", 
                                 "Добавить программу в автозагрузку текущего пользователя?\n\n"
                                 "Она будет запускаться при входе в систему."):
           return

       try:
           # Получаем полный путь к текущему exe
           exe_path = sys.executable if getattr(sys, 'frozen', False) else os.path.abspath(__file__)
           # Если это .py — лучше использовать pythonw.exe + путь к скрипту
           if not exe_path.lower().endswith('.exe'):
               exe_path = f'"{sys.executable}" "{os.path.abspath(__file__)}"'

           key = winreg.OpenKey(
               winreg.HKEY_CURRENT_USER,
               r"Software\Microsoft\Windows\CurrentVersion\Run",
               0,
               winreg.KEY_SET_VALUE
           )
           winreg.SetValueEx(key, "FRRUnlocker", 0, winreg.REG_SZ, exe_path)
           winreg.CloseKey(key)

           self.log("Программа добавлена в автозагрузку (HKCU\\...\\Run)")
           messagebox.showinfo("Успех", "Добавлено в автозагрузку текущего пользователя.")
       except PermissionError:
           self.log("Нет прав на запись в HKCU\\Run", error=True)
           messagebox.showerror("Ошибка", "Не удалось добавить в автозагрузку.")
       except Exception as e:
           self.log(f"Ошибка добавления в автозагрузку: {e}", error=True)
           messagebox.showerror("Ошибка", str(e))
    def remove_from_startup(self):
        if not messagebox.askyesno("Автозагрузка", "Удалить программу из автозагрузки?"):
            return

        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0,
                winreg.KEY_SET_VALUE
            )
            winreg.DeleteValue(key, "FRRUnlocker")
            winreg.CloseKey(key)
            self.log("Программа удалена из автозагрузки")
            messagebox.showinfo("Успех", "Удалено из автозагрузки.")
        except FileNotFoundError:
            messagebox.showinfo("Инфо", "Запись и так отсутствует.")
        except Exception as e:
            self.log(f"Ошибка удаления: {e}", error=True)
            messagebox.showerror("Ошибка", str(e))


    def replace_sethc(self):
        if not messagebox.askyesno("Sethc.exe", 
                                  "Заменить sethc.exe (липкие клавиши) на cmd.exe?\n\n"
                                  "После замены 5× Shift на экране блокировки → cmd с правами SYSTEM.\n"
                                  "Требуются права администратора. Рискованно!"):
            return

        sethc_path = r"C:\Windows\System32\sethc.exe"
        backup_path = r"C:\Windows\System32\sethc.exe.bak"
        cmd_path = r"C:\Windows\System32\cmd.exe"

        try:
            # Делаем бэкап, если ещё нет
            if not os.path.exists(backup_path):
                os.rename(sethc_path, backup_path)
                self.log("Создан бэкап: sethc.exe → sethc.exe.bak")

            # Копируем cmd.exe вместо sethc.exe
            import shutil
            shutil.copy2(cmd_path, sethc_path)
            self.log("sethc.exe заменён на cmd.exe")

            # Даём права на запись (на всякий случай)
            os.system(f'icacls "{sethc_path}" /grant Administrators:F')
            self.log("Права на sethc.exe обновлены")

            messagebox.showinfo("Успех", 
                               "Замена выполнена!\n\n"
                               "Теперь 5 раз Shift на экране блокировки → cmd от SYSTEM.\n"
                               "Для возврата: переименуйте sethc.exe.bak обратно в sethc.exe")
        except PermissionError:
            self.log("Нет прав. Запустите от имени администратора + возможно отключить Secure Boot\n\n\n!ЕСЛИ УЖЕ ЗАПУЩЕНО С АДМИНОМ, ТО ЗАМЕНИТЬ БЕЗ WinRE НЕ ПОЛУЧИТСЯ!\nЭто ограничение работает на запущеной win", error=True)
            messagebox.showerror("Ошибка", "Нет прав на замену файла.\nПопробуйте запустить от админа.")
        except Exception as e:
            self.log(f"Ошибка замены sethc.exe: {e}", error=True)
            messagebox.showerror("Ошибка", str(e))

    def open_taskmgr_v2(self):
        try:
            subprocess.Popen("taskmgr_by_FRRUnlocker.exe")
            self.log("Открыт Task Manager от FRRUnlocker")
        except Exception as e:
            self.log(f"Ошибка запуска Task Manager: {e}", error=True)
            messagebox.showerror("Ошибка", str(e))
            


if __name__ == "__main__":
    app = RegistryUnlocker()
    app.mainloop()