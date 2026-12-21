import http.client
import json
import math
import os
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path
from tkinter import messagebox

import pyautogui
from pynput import keyboard

APP_VERSION = "1.1.1"
LATEST_RELEASE_API_URL = (
    "https://api.github.com/repos/elitz707/Elite-Autoclicker/releases/latest"
)
RELEASES_PAGE_URL = (
    "https://github.com/elitz707/Elite-Autoclicker/releases"
)
IS_FROZEN = bool(getattr(sys, "frozen", False))

pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0


def resource_path(filename):
    base_path = getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)
    return Path(base_path) / filename


class AutoClicker:
    THEME_PALETTES = {
        "dark": {
            "background": "#171923",
            "surface": "#252a38",
            "foreground": "#f2f4f8",
            "muted": "#a0a6b5",
            "entry_background": "#171923",
            "count_entry_background": "#252a38",
            "title": "#d4af37",
            "start_background": "#22c55e",
            "start_foreground": "#102016",
            "start_active": "#16a34a",
            "secondary_active": "#343b4d",
            "radio_select": "#252a38",
            "curve": "#667085",
            "status_ready": "#cbd5e1",
            "status_success": "#4ade80",
            "status_warning": "#fbbf24",
            "status_error": "#f87171",
            "menu_active": "#16a34a"
        },
        "light": {
            "background": "#f4f6fb",
            "surface": "#e7ebf2",
            "foreground": "#202938",
            "muted": "#586579",
            "entry_background": "#ffffff",
            "count_entry_background": "#ffffff",
            "title": "#8a6700",
            "start_background": "#15803d",
            "start_foreground": "#ffffff",
            "start_active": "#166534",
            "secondary_active": "#d5dce7",
            "radio_select": "#d5dce7",
            "curve": "#b08a24",
            "status_ready": "#475569",
            "status_success": "#166534",
            "status_warning": "#8a6700",
            "status_error": "#b42318",
            "menu_active": "#166534"
        }
    }

    def __init__(self, root):
        self.root = root
        self.app_title = "ELITE Autoclicker"
        self.theme = "dark"
        self.theme_widgets = []
        self.interval_sections = []
        self.status_color_role = "status_ready"
        self.running = False
        self.update_check_in_progress = False
        self.click_thread = None
        self.stop_event = None
        self.hotkey = None
        self.waiting_for_hotkey = False
        self.hotkey_is_down = False
        self.pending_hotkey = None
        self.hotkey_lock = threading.Lock()
        self.closing = False
        self.integer_hint_after_id = None
        app_data = Path(os.environ.get("LOCALAPPDATA", Path.home()))
        self.settings_path = (
            app_data / "Elite Autoclicker" / "settings.json"
        )
        self.legacy_settings_path = Path(__file__).with_name("settings.json")

        palette = self.THEME_PALETTES[self.theme]
        background = palette["background"]
        surface = palette["surface"]
        foreground = palette["foreground"]
        muted = palette["muted"]
        integer_validation = (
            root.register(self.validate_integer_input),
            "%P"
        )

        root.title(self.app_title)
        root.iconbitmap(str(resource_path("elite_autoclicker.ico")))
        root.configure(bg=background)

        header_frame = self.register_theme_widget(
            tk.Frame(root, bg=background),
            "background"
        )
        header_frame.pack(fill=tk.X, padx=30, pady=(6, 8))
        header_frame.grid_columnconfigure(0, weight=1)
        header_frame.grid_columnconfigure(2, weight=1)

        title = self.register_theme_widget(tk.Label(
            header_frame,
            text="ELITE Autoclicker",
            font=("Segoe UI", 15, "bold"),
            bg=background,
            fg=palette["title"]
        ), "title")
        title.grid(row=0, column=1)

        self.theme_variable = tk.StringVar(value="Dark")
        self.theme_menu = self.register_theme_widget(
            tk.OptionMenu(
                header_frame,
                self.theme_variable,
                "Dark",
                "Light",
                command=self.change_theme
            ),
            "theme_menu"
        )
        self.theme_menu.config(
            font=("Segoe UI", 9),
            padx=8,
            pady=4,
            relief=tk.FLAT,
            borderwidth=0,
            highlightthickness=0
        )
        self.theme_menu.grid(row=0, column=2, sticky="e")

        interval_heading = self.register_theme_widget(
            tk.Frame(root, bg=background),
            "background"
        )
        interval_heading.pack(anchor="w", padx=42)
        self.register_theme_widget(tk.Label(
            interval_heading,
            text="Click interval",
            font=("Segoe UI", 12, "bold"),
            bg=background,
            fg=foreground
        ), "primary_label").pack(side=tk.LEFT)
        self.integer_input_hint = self.register_theme_widget(tk.Label(
            interval_heading,
            text="",
            font=("Segoe UI", 8),
            bg=background,
            fg=palette["status_error"]
        ), "hint")
        self.integer_input_hint.pack(side=tk.LEFT, padx=(10, 0))

        interval_frame = self.register_theme_widget(
            tk.Frame(root, bg=background),
            "background"
        )
        interval_frame.pack(pady=(8, 18))
        self.interval_accent_canvas = self.register_theme_widget(
            tk.Canvas(
                interval_frame,
                bg=background,
                highlightthickness=0,
                borderwidth=0,
                takefocus=0
            ),
            "accent_canvas"
        )
        self.interval_accent_canvas.place(
            x=0,
            y=0,
            relwidth=1,
            relheight=1
        )
        self.interval_accent_configure_binding = self.interval_accent_canvas.bind(
            "<Configure>",
            self.draw_interval_accents
        )

        self.interval_fields = {
            "Hours": tk.StringVar(value="0"),
            "Minutes": tk.StringVar(value="0"),
            "Seconds": tk.StringVar(value="1"),
            "Milliseconds": tk.StringVar(value="0")
        }
        self.interval_entries = {}
        for column, (unit, value) in enumerate(self.interval_fields.items()):
            section = self.register_theme_widget(
                tk.Frame(interval_frame, bg=surface, padx=12, pady=10),
                "surface"
            )
            section.grid(row=0, column=column, padx=9)
            self.interval_sections.append(section)

            entry = self.register_theme_widget(tk.Entry(
                section,
                textvariable=value,
                width=7,
                justify="center",
                bg=palette["entry_background"],
                fg=foreground,
                insertbackground=foreground,
                disabledbackground=surface,
                disabledforeground=muted,
                relief=tk.FLAT,
                validate="key",
                validatecommand=integer_validation
            ), "interval_entry")
            entry.pack()
            entry.bind(
                "<KeyPress>",
                self.block_hotkey_entry_input,
                add="+"
            )
            entry.bind(
                "<FocusOut>",
                lambda _event, field=unit: self.default_empty_interval(field),
                add="+"
            )
            self.interval_entries[unit] = entry

            self.register_theme_widget(tk.Label(
                section,
                text=unit,
                font=("Segoe UI", 9),
                bg=surface,
                fg=muted
            ), "surface_muted_label").pack(pady=(6, 0))

        repeat_frame = self.register_theme_widget(
            tk.Frame(root, bg=background),
            "background"
        )
        repeat_frame.pack(pady=(0, 16))

        self.repeat_mode = tk.StringVar(value="infinite")
        self.register_theme_widget(tk.Label(
            repeat_frame,
            text="Repeat clicks:",
            font=("Segoe UI", 11, "bold"),
            bg=background,
            fg=foreground
        ), "primary_label").pack(side=tk.LEFT, padx=(0, 10))

        count_mode_button = self.register_theme_widget(tk.Radiobutton(
            repeat_frame,
            text="Count",
            variable=self.repeat_mode,
            value="count",
            bg=background,
            fg=foreground,
            selectcolor=surface,
            activebackground=background,
            activeforeground=foreground
        ), "radio")
        count_mode_button.pack(side=tk.LEFT)

        self.repeat_count = tk.StringVar(value="100")
        self.repeat_count_entry = self.register_theme_widget(tk.Entry(
            repeat_frame,
            textvariable=self.repeat_count,
            width=6,
            justify="center",
            bg=surface,
            fg=foreground,
            insertbackground=foreground,
            disabledbackground=surface,
            disabledforeground=muted,
            relief=tk.FLAT,
            validate="key",
            validatecommand=integer_validation
        ), "count_entry")
        self.repeat_count_entry.pack(side=tk.LEFT, padx=(2, 4))
        self.repeat_count_entry.bind(
            "<KeyPress>",
            self.block_hotkey_entry_input,
            add="+"
        )

        self.register_theme_widget(tk.Label(
            repeat_frame,
            text="times",
            bg=background,
            fg=muted
        ), "muted_label").pack(side=tk.LEFT)

        infinite_mode_button = self.register_theme_widget(tk.Radiobutton(
            repeat_frame,
            text="Until stopped",
            variable=self.repeat_mode,
            value="infinite",
            bg=background,
            fg=foreground,
            selectcolor=surface,
            activebackground=background,
            activeforeground=foreground
        ), "radio")
        infinite_mode_button.pack(side=tk.LEFT, padx=(8, 0))
        self.repeat_mode_buttons = [
            count_mode_button,
            infinite_mode_button
        ]

        self.repeat_count_entry.config(state=tk.DISABLED)
        self.repeat_mode.trace_add(
            "write",
            self.update_repeat_count_state
        )

        button_frame = self.register_theme_widget(
            tk.Frame(root, bg=background),
            "background"
        )
        button_frame.pack(pady=15)

        self.start_button = self.register_theme_widget(tk.Button(
            button_frame,
            text="Start",
            command=self.start,
            width=12,
            height=2,
            bg=palette["start_background"],
            fg=palette["start_foreground"],
            activebackground=palette["start_active"],
            activeforeground="#ffffff",
            disabledforeground="#d1d5db",
            relief=tk.FLAT,
            borderwidth=0
        ), "start_button")
        self.start_button.pack(side=tk.LEFT, padx=8)

        self.hotkey_preview = self.register_theme_widget(tk.Label(
            button_frame,
            text="[Not set]",
            font=("Segoe UI", 11, "bold"),
            bg=surface,
            fg=foreground,
            padx=10,
            pady=8
        ), "surface_label")
        self.hotkey_preview.pack(side=tk.LEFT, padx=(0, 8))

        self.stop_button = self.register_theme_widget(tk.Button(
            button_frame,
            text="Stop",
            command=self.stop,
            width=12,
            height=2,
            state=tk.DISABLED,
            bg=surface,
            fg=foreground,
            activebackground=palette["secondary_active"],
            activeforeground=foreground,
            disabledforeground="#687083",
            relief=tk.FLAT,
            borderwidth=0
        ), "secondary_button")
        self.stop_button.pack(side=tk.LEFT, padx=8)

        utility_frame = self.register_theme_widget(
            tk.Frame(root, bg=background),
            "background"
        )
        utility_frame.pack(pady=(0, 8))

        self.hotkey_button = self.register_theme_widget(tk.Button(
            utility_frame,
            text="Hotkey setting",
            command=self.begin_hotkey_capture,
            bg=surface,
            fg=foreground,
            activebackground=palette["secondary_active"],
            activeforeground=foreground,
            relief=tk.FLAT,
            borderwidth=0,
            padx=14,
            pady=8
        ), "secondary_button")
        self.hotkey_button.pack(side=tk.LEFT, padx=(0, 6))

        self.check_updates_button = self.register_theme_widget(tk.Button(
            utility_frame,
            text="Check for updates",
            command=self.check_for_updates,
            bg=surface,
            fg=foreground,
            activebackground=palette["secondary_active"],
            activeforeground=foreground,
            disabledforeground=muted,
            relief=tk.FLAT,
            borderwidth=0,
            padx=14,
            pady=8
        ), "secondary_button")
        self.check_updates_button.pack(side=tk.LEFT)

        self.status = self.register_theme_widget(tk.Label(
            root,
            text="Ready",
            font=("Segoe UI", 11),
            bg=background,
            fg=palette["status_ready"]
        ), "status")
        self.status.pack(pady=10)

        root.update_idletasks()
        width = max(760, root.winfo_reqwidth() + 32)
        height = max(440, root.winfo_reqheight() + 24)
        root.geometry(f"{width}x{height}")
        root.resizable(False, False)

        root.bind_all(
            "<Button-1>",
            self.clear_parameter_focus,
            add="+"
        )
        root.protocol("WM_DELETE_WINDOW", self.close_app)
        settings = self.load_saved_settings()
        saved_theme = settings.get("theme")
        if (
            isinstance(saved_theme, str)
            and saved_theme in self.THEME_PALETTES
        ):
            self.theme = saved_theme
        self.theme_variable.set(self.theme.title())
        self.load_saved_hotkey(settings)
        self.apply_theme()
        self.hotkey_listener = keyboard.Listener(
            on_press=self.on_global_key_press,
            on_release=self.on_global_key_release
        )
        self.hotkey_listener.start()

    def register_theme_widget(self, widget, role):
        self.theme_widgets.append((widget, role))
        return widget

    def apply_theme(self):
        palette = self.THEME_PALETTES[self.theme]
        self.root.configure(bg=palette["background"])
        styles = {
            "background": {
                "bg": palette["background"]
            },
            "surface": {
                "bg": palette["surface"]
            },
            "primary_label": {
                "bg": palette["background"],
                "fg": palette["foreground"]
            },
            "surface_muted_label": {
                "bg": palette["surface"],
                "fg": palette["muted"]
            },
            "muted_label": {
                "bg": palette["background"],
                "fg": palette["muted"]
            },
            "title": {
                "bg": palette["background"],
                "fg": palette["title"]
            },
            "theme_menu": {
                "bg": palette["surface"],
                "fg": palette["foreground"],
                "activebackground": palette["secondary_active"],
                "activeforeground": palette["foreground"],
                "highlightbackground": palette["background"],
                "highlightthickness": 0,
                "relief": tk.FLAT,
                "borderwidth": 0
            },
            "hint": {
                "bg": palette["background"],
                "fg": palette["status_error"]
            },
            "accent_canvas": {
                "bg": palette["background"]
            },
            "interval_entry": {
                "bg": palette["entry_background"],
                "fg": palette["foreground"],
                "insertbackground": palette["foreground"],
                "disabledbackground": palette["surface"],
                "disabledforeground": palette["muted"]
            },
            "count_entry": {
                "bg": palette["count_entry_background"],
                "fg": palette["foreground"],
                "insertbackground": palette["foreground"],
                "disabledbackground": palette["surface"],
                "disabledforeground": palette["muted"]
            },
            "radio": {
                "bg": palette["background"],
                "fg": palette["foreground"],
                "selectcolor": palette["radio_select"],
                "activebackground": palette["background"],
                "activeforeground": palette["foreground"],
                "disabledforeground": palette["muted"]
            },
            "start_button": {
                "bg": palette["start_background"],
                "fg": palette["start_foreground"],
                "activebackground": palette["start_active"],
                "activeforeground": "#ffffff",
                "disabledforeground": palette["muted"]
            },
            "secondary_button": {
                "bg": palette["surface"],
                "fg": palette["foreground"],
                "activebackground": palette["secondary_active"],
                "activeforeground": palette["foreground"],
                "disabledforeground": palette["muted"]
            },
            "surface_label": {
                "bg": palette["surface"],
                "fg": palette["foreground"]
            }
        }
        for widget, role in self.theme_widgets:
            if role == "status":
                widget.configure(
                    bg=palette["background"],
                    fg=palette[self.status_color_role]
                )
            else:
                widget.configure(**styles[role])

        menu = self.theme_menu["menu"]
        menu.configure(
            bg=palette["surface"],
            fg=palette["foreground"],
            activebackground=palette["menu_active"],
            activeforeground="#ffffff",
            relief=tk.FLAT,
            borderwidth=0
        )
        self.draw_interval_accents()

    def change_theme(self, selected_theme):
        selected_theme = selected_theme.lower()
        if selected_theme not in self.THEME_PALETTES:
            self.theme_variable.set(self.theme.title())
            return
        if selected_theme == self.theme:
            self.theme_variable.set(self.theme.title())
            return

        try:
            self.update_settings({"theme": selected_theme})
        except (OSError, ValueError) as error:
            self.theme_variable.set(self.theme.title())
            messagebox.showerror(
                "Could not save theme",
                f"The theme preference could not be saved:\n{error}"
            )
            return

        self.theme = selected_theme
        self.theme_variable.set(self.theme.title())
        self.apply_theme()

    def draw_interval_accents(self, event=None):
        if event is not None and event.widget is not self.interval_accent_canvas:
            return
        canvas = self.interval_accent_canvas
        canvas.delete("all")
        if canvas.winfo_width() <= 1 or canvas.winfo_height() <= 1:
            return

        palette = self.THEME_PALETTES[self.theme]
        center_y = canvas.winfo_height() / 2
        for left, right in zip(
            self.interval_sections,
            self.interval_sections[1:]
        ):
            gap_left = left.winfo_x() + left.winfo_width()
            gap_right = right.winfo_x()
            if gap_right - gap_left < 8:
                continue
            center_x = (gap_left + gap_right) / 2
            canvas.create_line(
                center_x - 5,
                center_y + 4,
                center_x,
                center_y - 4,
                center_x + 5,
                center_y + 4,
                smooth=True,
                splinesteps=12,
                fill=palette["curve"],
                width=2
            )

    def set_status(self, text, color_role):
        self.status_color_role = color_role
        palette = self.THEME_PALETTES[self.theme]
        self.status.config(text=text, fg=palette[color_role])

    @staticmethod
    def parse_version(version):
        if not isinstance(version, str):
            raise ValueError("Release version must be text.")
        normalized_version = version[1:] if version.startswith("v") else version
        parts = normalized_version.split(".")
        if (
            len(parts) != 3
            or any(
                not part
                or any(
                    character < "0" or character > "9"
                    for character in part
                )
                for part in parts
            )
            or any(len(part) > 1 and part.startswith("0") for part in parts)
        ):
            raise ValueError(f"Invalid release version: {version}")
        return tuple(int(part) for part in parts)

    @staticmethod
    def get_latest_release():
        request = urllib.request.Request(
            LATEST_RELEASE_API_URL,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": "Elite-Autoclicker"
            }
        )
        with urllib.request.urlopen(request, timeout=10) as response:
            release_data = json.loads(response.read().decode("utf-8"))

        if not isinstance(release_data, dict):
            raise ValueError("GitHub returned an invalid release response.")
        tag = release_data.get("tag_name")
        if not isinstance(tag, str):
            raise ValueError("The latest release has no valid version tag.")
        version = AutoClicker.parse_version(tag)
        release_url = f"{RELEASES_PAGE_URL}/tag/{tag}"
        assets = release_data.get("assets")
        if not isinstance(assets, list):
            raise ValueError("The latest release has no valid assets.")
        asset = next(
            (
                item for item in assets
                if isinstance(item, dict)
                and isinstance(item.get("name"), str)
                and item["name"].replace(" ", ".").lower()
                == "elite.autoclicker.exe"
            ),
            None
        )
        if asset is None:
            raise ValueError("The latest release has no Windows executable.")
        download_url = asset.get("browser_download_url")
        asset_size = asset.get("size")
        parsed_url = urllib.parse.urlparse(download_url or "")
        if (
            parsed_url.scheme != "https"
            or parsed_url.hostname != "github.com"
            or not parsed_url.path.startswith(
                "/elitz707/Elite-Autoclicker/releases/download/"
            )
        ):
            raise ValueError("The latest release has an invalid download URL.")
        if type(asset_size) is not int or asset_size <= 0:
            raise ValueError("The latest release has an invalid executable size.")
        return tag, version, release_url, download_url, asset_size

    def check_for_updates(self):
        if self.update_check_in_progress or self.closing:
            return
        self.update_check_in_progress = True
        self.check_updates_button.config(state=tk.DISABLED)
        self.set_status("Checking for updates...", "status_ready")
        threading.Thread(
            target=self.run_update_check,
            daemon=True
        ).start()

    def run_update_check(self):
        try:
            release = self.get_latest_release()
        except (
            OSError,
            http.client.HTTPException,
            urllib.error.URLError,
            ValueError
        ) as error:
            self.queue_update_check_callback(
                self.handle_update_check_error,
                error
            )
            return
        self.queue_update_check_callback(
            self.handle_update_check_result,
            *release
        )

    def queue_update_check_callback(self, callback, *args):
        if self.closing:
            return
        try:
            self.root.after(0, callback, *args)
        except (RuntimeError, tk.TclError):
            if not self.closing:
                raise

    def handle_update_check_error(self, error):
        self.update_check_in_progress = False
        if self.closing:
            return
        self.check_updates_button.config(state=tk.NORMAL)
        self.set_status("Could not check for updates", "status_error")
        messagebox.showerror(
            "Could not check for updates",
            f"Check your internet connection and try again.\n\n{error}"
        )

    def handle_update_check_result(
        self,
        tag,
        version,
        release_url,
        download_url,
        asset_size
    ):
        self.update_check_in_progress = False
        if self.closing:
            return
        self.check_updates_button.config(state=tk.NORMAL)
        current_version = self.parse_version(APP_VERSION)
        if version > current_version:
            self.set_status(f"Update available: {tag}", "status_warning")
            if IS_FROZEN and sys.platform == "win32":
                should_install = messagebox.askyesno(
                    "Update available",
                    f"Version {tag} is available. Download and install it now?"
                )
                if should_install:
                    self.begin_update_install(
                        download_url,
                        asset_size,
                        release_url
                    )
            else:
                should_open_release = messagebox.askyesno(
                    "Update available",
                    f"Version {tag} is available. Open its GitHub release page?"
                )
                if should_open_release:
                    if webbrowser.open(release_url):
                        self.set_status(
                            f"Opened release page for {tag}",
                            "status_success"
                        )
                    else:
                        messagebox.showerror(
                            "Could not open release page",
                            f"Open this release page manually:\n{release_url}"
                        )
        elif version == current_version:
            self.set_status(f"Up to date ({APP_VERSION})", "status_success")
            messagebox.showinfo(
                "No updates available",
                f"You are using the latest version ({APP_VERSION})."
            )
        else:
            self.set_status(
                "Installed version is newer than the latest release",
                "status_success"
            )
            messagebox.showinfo(
                "No newer release",
                "This installed version is newer than the latest GitHub release."
            )

    def begin_update_install(self, download_url, asset_size, release_url):
        self.update_check_in_progress = True
        self.check_updates_button.config(state=tk.DISABLED)
        self.set_status("Downloading update...", "status_ready")
        threading.Thread(
            target=self.run_update_install,
            args=(download_url, asset_size, release_url),
            daemon=True
        ).start()

    def run_update_install(self, download_url, asset_size, release_url):
        try:
            update_path = self.download_update(download_url, asset_size)
        except (
            OSError,
            http.client.HTTPException,
            urllib.error.URLError,
            ValueError
        ) as error:
            self.queue_update_check_callback(
                self.handle_update_install_error,
                error,
                release_url
            )
            return
        if self.closing:
            os.remove(update_path)
            return
        self.queue_update_check_callback(
            self.launch_update_installer,
            update_path,
            release_url
        )

    @staticmethod
    def download_update(download_url, asset_size):
        request = urllib.request.Request(
            download_url,
            headers={"User-Agent": "Elite-Autoclicker"}
        )
        file_descriptor, update_path = tempfile.mkstemp(
            prefix="elite-autoclicker-update-",
            suffix=".exe"
        )
        downloaded_size = 0
        try:
            with os.fdopen(file_descriptor, "wb") as update_file:
                with urllib.request.urlopen(request, timeout=60) as response:
                    while True:
                        chunk = response.read(1024 * 1024)
                        if not chunk:
                            break
                        update_file.write(chunk)
                        downloaded_size += len(chunk)
            if downloaded_size != asset_size:
                raise ValueError(
                    "The downloaded update size does not match the release."
                )
            return update_path
        except (
            OSError,
            http.client.HTTPException,
            urllib.error.URLError,
            ValueError
        ):
            try:
                os.remove(update_path)
            except FileNotFoundError:
                pass
            raise

    def launch_update_installer(self, update_path, release_url):
        if self.closing:
            return
        executable_path = Path(sys.executable)
        script_path = None
        try:
            with tempfile.NamedTemporaryFile(
                "w",
                encoding="utf-8",
                suffix=".ps1",
                prefix="elite-autoclicker-update-",
                delete=False
            ) as script_file:
                script_path = script_file.name
                script_file.write(
                    self.update_installer_script(
                        update_path,
                        executable_path,
                        script_path,
                        os.getpid(),
                        release_url
                    )
                )
            creation_flags = (
                getattr(subprocess, "CREATE_NO_WINDOW", 0)
                | getattr(subprocess, "DETACHED_PROCESS", 0)
            )
            subprocess.Popen(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    script_path
                ],
                creationflags=creation_flags
            )
        except OSError as error:
            if script_path and os.path.exists(script_path):
                os.remove(script_path)
            if os.path.exists(update_path):
                os.remove(update_path)
            self.handle_update_install_error(error, release_url)
            return

        self.set_status("Installing update...", "status_warning")
        self.close_app()

    @staticmethod
    def update_installer_script(
        update_path,
        executable_path,
        script_path,
        pid,
        release_url
    ):
        def quote(value):
            return "'" + str(value).replace("'", "''") + "'"

        return f"""$ErrorActionPreference = 'Stop'
$processIdToWait = {int(pid)}
$downloadPath = {quote(update_path)}
$targetPath = {quote(executable_path)}
$scriptPath = {quote(script_path)}
$releaseUrl = {quote(release_url)}
try {{
    while (Get-Process -Id $processIdToWait -ErrorAction SilentlyContinue) {{
        Start-Sleep -Milliseconds 500
    }}
    Move-Item -LiteralPath $downloadPath -Destination $targetPath -Force
    Start-Process -FilePath $targetPath
}} catch {{
    Add-Type -AssemblyName System.Windows.Forms
    [System.Windows.Forms.MessageBox]::Show(
        "The update could not be installed. Open this release page to download it:`n" +
        $releaseUrl,
        "Update failed"
    ) | Out-Null
    Start-Process -FilePath $releaseUrl
    Remove-Item -LiteralPath $downloadPath -Force -ErrorAction SilentlyContinue
}} finally {{
    Remove-Item -LiteralPath $scriptPath -Force -ErrorAction SilentlyContinue
}}
"""

    def handle_update_install_error(self, error, release_url):
        self.update_check_in_progress = False
        if self.closing:
            return
        self.check_updates_button.config(state=tk.NORMAL)
        self.set_status("Could not install update", "status_error")
        should_open_release = messagebox.askyesno(
            "Could not install update",
            f"The update could not be installed:\n{error}\n\n"
            "Open the release page to download it manually?"
        )
        if should_open_release:
            if webbrowser.open(release_url):
                self.set_status(
                    "Opened release page",
                    "status_success"
                )
            else:
                messagebox.showerror(
                    "Could not open release page",
                    f"Open this release page manually:\n{release_url}"
                )

    def start(self):
        try:
            hours = int(self.interval_fields["Hours"].get() or "0")
            minutes = int(self.interval_fields["Minutes"].get() or "0")
            seconds_part = int(
                self.interval_fields["Seconds"].get() or "0"
            )
            milliseconds = int(
                self.interval_fields["Milliseconds"].get() or "0"
            )
            if min(hours, minutes, seconds_part, milliseconds) < 0:
                raise ValueError
            total_milliseconds = (
                hours * 3_600_000
                + minutes * 60_000
                + seconds_part * 1_000
                + milliseconds
            )
            if total_milliseconds == 0:
                raise ValueError
            seconds = total_milliseconds / 1_000
            if not math.isfinite(seconds):
                raise OverflowError
        except ValueError:
            messagebox.showerror(
                "Invalid interval",
                "Enter whole numbers of 0 or more in each interval field. "
                "The total interval must be greater than 0."
            )
            return
        except OverflowError:
            messagebox.showerror(
                "Invalid interval",
                "That interval is too large. Enter a smaller value."
            )
            return

        click_limit = None
        if self.repeat_mode.get() == "count":
            try:
                click_limit = int(self.repeat_count.get())
                if click_limit <= 0:
                    raise ValueError
            except ValueError:
                messagebox.showerror(
                    "Invalid click count",
                    "Enter a positive whole number of clicks."
                )
                return

        stop_event = threading.Event()
        self.stop_event = stop_event
        self.running = True
        self.start_button.config(state=tk.DISABLED)
        self.stop_button.config(state=tk.NORMAL)
        self.root.title(f"{self.app_title} - Clicking")
        self.set_status("Clicking...", "status_success")

        self.click_thread = threading.Thread(
            target=self.click_loop,
            args=(seconds, click_limit, stop_event),
            daemon=True
        )
        self.click_thread.start()

    def validate_integer_input(self, proposed_value):
        is_valid = not proposed_value or all(
            "0" <= character <= "9"
            for character in proposed_value
        )
        if not is_valid:
            self.show_integer_input_hint()
        return is_valid

    def show_integer_input_hint(self):
        if self.integer_hint_after_id is not None:
            self.root.after_cancel(self.integer_hint_after_id)
        self.integer_input_hint.config(
            text="Please enter integers only."
        )
        self.integer_hint_after_id = self.root.after(
            1800,
            self.clear_integer_input_hint
        )

    def clear_integer_input_hint(self):
        self.integer_input_hint.config(text="")
        self.integer_hint_after_id = None

    def block_hotkey_entry_input(self, _):
        with self.hotkey_lock:
            hotkey_is_down = self.hotkey_is_down
            hotkey = self.hotkey
        if hotkey_is_down and (
            not self.is_digit_hotkey(hotkey) or self.running
        ):
            return "break"
        return None

    def clear_parameter_focus(self, event):
        parameter_entries = tuple(self.interval_entries.values()) + (
            self.repeat_count_entry,
        )
        if event.widget not in parameter_entries:
            self.root.focus_set()

    def default_empty_interval(self, unit):
        if not self.interval_fields[unit].get():
            self.interval_fields[unit].set("0")

    @staticmethod
    def is_digit_hotkey(key):
        if not isinstance(key, keyboard.KeyCode):
            return False
        if key.char is not None:
            return "0" <= key.char <= "9"
        return key.vk is not None and (
            0x30 <= key.vk <= 0x39 or 0x60 <= key.vk <= 0x69
        )

    def handle_global_hotkey(self):
        if not self.running and self.is_digit_hotkey(self.hotkey):
            focused_widget = self.root.focus_get()
            parameter_entries = tuple(self.interval_entries.values()) + (
                self.repeat_count_entry,
            )
            if (
                focused_widget in parameter_entries
                and focused_widget.cget("state") != tk.DISABLED
            ):
                return
        self.toggle_clicking()

    def update_repeat_count_state(self, *_):
        state = (
            tk.NORMAL
            if (
                self.repeat_mode.get() == "count"
                and not self.waiting_for_hotkey
            )
            else tk.DISABLED
        )
        self.repeat_count_entry.config(state=state)

    def begin_hotkey_capture(self):
        with self.hotkey_lock:
            self.waiting_for_hotkey = True
            self.hotkey_is_down = False
            self.pending_hotkey = None
        self.set_parameter_controls_enabled(False)
        self.hotkey_button.focus_set()
        self.hotkey_button.config(text="Press any key...")
        self.set_status(
            "Press the key you want to use as the hotkey.",
            "status_warning"
        )

    def set_parameter_controls_enabled(self, enabled):
        state = tk.NORMAL if enabled else tk.DISABLED
        for entry in self.interval_entries.values():
            entry.config(state=state)
        for button in self.repeat_mode_buttons:
            button.config(state=state)
        self.update_repeat_count_state()

    def on_global_key_press(self, key):
        capture_key = False
        toggle_clicking = False
        with self.hotkey_lock:
            if self.closing:
                return
            if self.waiting_for_hotkey:
                if self.pending_hotkey is None:
                    self.hotkey_is_down = True
                    self.pending_hotkey = key
                    capture_key = True
            elif key == self.hotkey and not self.hotkey_is_down:
                self.hotkey_is_down = True
                toggle_clicking = True

        if capture_key:
            self.root.after(0, self.set_hotkey, key)
        elif toggle_clicking:
            self.root.after(0, self.handle_global_hotkey)

    def on_global_key_release(self, key):
        with self.hotkey_lock:
            if key == self.hotkey or key == self.pending_hotkey:
                self.hotkey_is_down = False
                if key == self.pending_hotkey and not self.waiting_for_hotkey:
                    self.pending_hotkey = None

    def set_hotkey(self, key):
        try:
            self.save_hotkey(key)
        except (OSError, ValueError) as error:
            messagebox.showerror(
                "Could not save hotkey",
                f"The hotkey could not be saved:\n{error}"
            )
            self.finish_hotkey_capture()
            return

        with self.hotkey_lock:
            self.hotkey = key
            self.waiting_for_hotkey = False
            if not self.hotkey_is_down:
                self.pending_hotkey = None
        label = self.format_hotkey(key)
        self.hotkey_preview.config(text=f"[{label}]")
        self.hotkey_button.config(text="Hotkey setting")
        self.set_parameter_controls_enabled(True)
        self.set_status(f"Hotkey set to [{label}]", "status_success")

    def finish_hotkey_capture(self):
        with self.hotkey_lock:
            self.waiting_for_hotkey = False
            self.hotkey_is_down = False
            self.pending_hotkey = None
        self.hotkey_button.config(text="Hotkey setting")
        self.set_parameter_controls_enabled(True)

    def save_hotkey(self, key):
        self.settings_path.parent.mkdir(parents=True, exist_ok=True)

        if isinstance(key, keyboard.KeyCode):
            if key.char is not None:
                saved_key = {"kind": "char", "value": key.char}
            elif key.vk is not None:
                saved_key = {"kind": "vk", "value": key.vk}
            else:
                raise ValueError("This key cannot be saved.")
        else:
            saved_key = {"kind": "special", "value": key.name}

        self.update_settings({"hotkey": saved_key})

    def load_saved_settings(self):
        migrated_from_legacy = False
        try:
            with self.settings_path.open("r", encoding="utf-8") as settings_file:
                settings = json.load(settings_file)
        except FileNotFoundError:
            try:
                with self.legacy_settings_path.open(
                    "r",
                    encoding="utf-8"
                ) as settings_file:
                    settings = json.load(settings_file)
                migrated_from_legacy = True
            except FileNotFoundError:
                return {}
            except (OSError, json.JSONDecodeError) as error:
                messagebox.showwarning(
                    "Could not load settings",
                    f"Saved settings could not be loaded:\n{error}"
                )
                return {}
        except (OSError, json.JSONDecodeError) as error:
            messagebox.showwarning(
                "Could not load settings",
                f"Saved settings could not be loaded:\n{error}"
            )
            return {}

        if not isinstance(settings, dict):
            messagebox.showwarning(
                "Could not load settings",
                "Saved settings must contain a JSON object."
            )
            return {}

        if migrated_from_legacy:
            try:
                self.write_settings(settings)
            except OSError as error:
                messagebox.showwarning(
                    "Could not save settings",
                    f"Saved settings could not be moved to your user "
                    f"settings folder:\n{error}"
                )
        return settings

    def write_settings(self, settings):
        self.settings_path.parent.mkdir(parents=True, exist_ok=True)
        with self.settings_path.open("w", encoding="utf-8") as settings_file:
            json.dump(settings, settings_file)

    def update_settings(self, updates):
        try:
            with self.settings_path.open("r", encoding="utf-8") as settings_file:
                settings = json.load(settings_file)
        except FileNotFoundError:
            settings = {}

        if not isinstance(settings, dict):
            raise ValueError("Saved settings must contain a JSON object.")
        settings.update(updates)
        self.write_settings(settings)

    def load_saved_hotkey(self, settings):
        if "hotkey" not in settings:
            return

        try:
            saved_key = settings["hotkey"]
            kind = saved_key["kind"]
            value = saved_key["value"]
            if kind == "char" and isinstance(value, str) and len(value) == 1:
                key = keyboard.KeyCode.from_char(value)
            elif kind == "vk" and isinstance(value, int):
                key = keyboard.KeyCode.from_vk(value)
            elif kind == "special" and isinstance(value, str):
                key = keyboard.Key[value]
            else:
                raise ValueError("Invalid saved hotkey.")
        except (KeyError, TypeError, ValueError) as error:
            messagebox.showwarning(
                "Could not load hotkey",
                f"The saved hotkey is invalid:\n{error}"
            )
            return

        self.hotkey = key
        self.hotkey_preview.config(text=f"[{self.format_hotkey(key)}]")

    @staticmethod
    def format_hotkey(key):
        if isinstance(key, keyboard.KeyCode):
            if key.char:
                return key.char.upper() if key.char.isalpha() else key.char
            return f"VK {key.vk}"
        return key.name.replace("_", " ").title()

    def toggle_clicking(self):
        if self.running:
            self.stop()
        else:
            self.start()

    def click_loop(self, seconds, click_limit, stop_event):
        try:
            clicks = 0
            while not stop_event.is_set() and (
                click_limit is None or clicks < click_limit
            ):
                pyautogui.click()
                clicks += 1
                if click_limit is not None and clicks >= click_limit:
                    break
                if not self.wait_while_running(seconds, stop_event):
                    return

            if (
                click_limit is not None
                and not stop_event.is_set()
                and self.stop_event is stop_event
            ):
                self.running = False
                self.root.after(
                    0,
                    self.finish_clicking,
                    clicks,
                    stop_event
                )
        except pyautogui.FailSafeException:
            if self.stop_event is stop_event and not stop_event.is_set():
                self.running = False
                stop_event.set()
                self.root.after(0, self.handle_clicking_error, stop_event)

    def wait_while_running(self, seconds, stop_event):
        end_time = time.monotonic() + seconds
        while not stop_event.is_set():
            remaining = end_time - time.monotonic()
            if remaining <= 0:
                return True
            if stop_event.wait(min(remaining, 0.1)):
                return False
        return False

    def handle_clicking_error(self, stop_event):
        if self.stop_event is not stop_event:
            return
        self.set_status("Clicking stopped", "status_error")
        self.root.title(self.app_title)
        self.reset_buttons()

    def finish_clicking(self, clicks, stop_event):
        if self.stop_event is not stop_event or stop_event.is_set():
            return
        self.set_status(
            f"Completed {clicks} clicks",
            "status_success"
        )
        self.root.title(self.app_title)
        self.reset_buttons()

    def stop(self):
        self.running = False
        if self.stop_event is not None:
            self.stop_event.set()
        self.set_status("Stopped", "status_ready")
        self.root.title(self.app_title)
        self.reset_buttons()

    def reset_buttons(self):
        self.start_button.config(state=tk.NORMAL)
        self.stop_button.config(state=tk.DISABLED)

    def close_app(self):
        with self.hotkey_lock:
            self.closing = True
        self.running = False
        if self.stop_event is not None:
            self.stop_event.set()
        self.hotkey_listener.stop()
        self.interval_accent_canvas.unbind(
            "<Configure>",
            self.interval_accent_configure_binding
        )
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = AutoClicker(root)
    root.mainloop()