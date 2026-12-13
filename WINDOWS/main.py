import os
import sys
import ast
import json
import math
import shutil
import socket
import operator
import subprocess
import re
from decimal import Decimal, localcontext
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
from pathlib import Path
from datetime import datetime
from urllib.parse import quote

BASE = Path(__file__).resolve().parent
HOME = BASE / "UserData"
FOLDERS = ["Desktop", "Documents", "Downloads", "Pictures", "Pictures/Camera", "Music", "Videos", "Recycle Bin", "Browser"]
for folder in FOLDERS:
    (HOME / folder).mkdir(parents=True, exist_ok=True)
DESKTOP = HOME / "Desktop"
DOWNLOADS = HOME / "Downloads"
CAMERA_FOLDER = HOME / "Pictures" / "Camera"
BROWSER_DATA = HOME / "Browser"
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp"}
MANAGED_WINDOWS = []
BG = "#101827"
PANEL = "#172438"
ACCENT = "#4f8cff"
TEXT = "#f8fafc"
MUTED = "#a8b6c9"
CYAN = '#00FFFF'
FONT = "Segoe UI"
DISPLAY = "#191f30"
KEY_ALT = "#252d42"
KEY = "#35415c"
GREEN = "#4ade80"
BORDER = "#303b52"
MAX_FACTORIAL = 100_000
MAX_TOWER_HEIGHT = 10_000
MAX_PRECISION = 1_000

PI = math.pi
E = math.e

ACCENT_HOVER = "#7c3aed"
RED = "#ef4444"
MAX_BITS = 1_000_000
def safe_calculate(expression):
    operations = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod, ast.USub: operator.neg, ast.UAdd: operator.pos}
    def visit(node):
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in operations:
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Pow) and (abs(right) > 100 or abs(left) > 1e100):
                raise ValueError("Exponent too large")
            result = operations[type(node.op)](left, right)
            if isinstance(result, complex) or not math.isfinite(result) or abs(result) > 1e300:
                raise ValueError("Result too large")
            return result
        if isinstance(node, ast.UnaryOp) and type(node.op) in operations:
            return operations[type(node.op)](visit(node.operand))
        raise ValueError("Invalid expression")
    return visit(ast.parse(expression, mode="eval"))


def launch_windows_target(target):
    target = str(target)
    if os.name == "nt":
        os.startfile(target)
    else:
        subprocess.Popen(["xdg-open", target])


def format_size(size):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} PB"


def register_window(window, title):
    MANAGED_WINDOWS[:] = [(w, t) for w, t in MANAGED_WINDOWS if _exists(w)]
    MANAGED_WINDOWS.append((window, title))
    def remove(event=None):
        if event is None or event.widget == window:
            MANAGED_WINDOWS[:] = [(w, t) for w, t in MANAGED_WINDOWS if w != window]
    window.bind("<Destroy>", remove, add="+")
    window.title(title)


def _exists(widget):
    try:
        return bool(widget.winfo_exists())
    except tk.TclError:
        return False


class FileExplorer:
    def __init__(self, parent, home, start_path=None):
        self.home = Path(home).resolve()
        self.current = self.home
        self.clipboard_path = None
        self.window = tk.Toplevel(parent)
        self.window.title("File Explorer")
        self.window.geometry("1100x700")
        self.window.minsize(780, 500)
        self.window.configure(bg="#f3f6fb")
        register_window(self.window, "File Explorer")
        self.build()
        self.navigate(start_path or self.home)

    def build(self):
        top = tk.Frame(self.window, bg="white")
        top.pack(fill="x")
        for label, command in [("←", self.back), ("↑", self.up), ("↻", self.refresh)]:
            tk.Button(top, text=label, command=command, relief="flat", width=4, bg="white", font=("Segoe UI", 13)).pack(side="left", padx=3, pady=8)
        self.address = tk.StringVar()
        entry = tk.Entry(top, textvariable=self.address, font=("Segoe UI", 10), relief="flat", bg="#edf1f7")
        entry.pack(side="left", fill="x", expand=True, padx=10, ipady=10)
        entry.bind("<Return>", lambda e: self.navigate(self.address.get()))
        tk.Button(top, text="Go", command=lambda: self.navigate(self.address.get()), bg=ACCENT, fg="white", relief="flat").pack(side="right", padx=10)
        bar = tk.Frame(self.window, bg="#f3f6fb")
        bar.pack(fill="x")
        for label, command in [("New folder", self.new_folder), ("New file", self.new_file), ("Copy", self.copy), ("Paste", self.paste), ("Rename", self.rename), ("Delete", self.delete), ("Open", self.open_selected)]:
            tk.Button(bar, text=label, command=command, bg="#f3f6fb", fg="#263449", relief="flat", padx=10, pady=9).pack(side="left")
        body = tk.Frame(self.window, bg="white")
        body.pack(fill="both", expand=True, padx=10, pady=5)
        side = tk.Frame(body, bg="#f7f9fc", width=190)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        for label, path in [("Home", self.home), ("Desktop", self.home/"Desktop"), ("Documents", self.home/"Documents"), ("Downloads", self.home/"Downloads"), ("Pictures", self.home/"Pictures"), ("Camera", self.home/"Pictures"/"Camera"), ("Music", self.home/"Music"), ("Videos", self.home/"Videos"), ("Recycle Bin", self.home/"Recycle Bin")]:
            tk.Button(side, text="  " + label, command=lambda p=path: self.navigate(p), anchor="w", bg="#f7f9fc", fg="#263449", relief="flat", padx=14, pady=10).pack(fill="x")
        main = tk.Frame(body, bg="white")
        main.pack(side="left", fill="both", expand=True)
        self.path_label = tk.Label(main, bg="white", fg="#64748b", anchor="w")
        self.path_label.pack(fill="x", padx=14, pady=10)
        area = tk.Frame(main, bg="white")
        area.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(area, columns=("type", "size", "modified"), show="tree headings")
        for col, title in [("#0", "Name"), ("type", "Type"), ("size", "Size"), ("modified", "Date modified")]:
            self.tree.heading(col, text=title)
        self.tree.column("#0", width=390)
        self.tree.column("type", width=130)
        self.tree.column("size", width=110)
        self.tree.column("modified", width=170)
        scroll = ttk.Scrollbar(area, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda e: self.open_selected())
        self.status = tk.Label(self.window, bg="#edf1f7", fg="#526174", anchor="w", padx=12, pady=7)
        self.status.pack(fill="x")

    def inside_home(self, path):
        try:
            path.resolve().relative_to(self.home)
            return True
        except ValueError:
            return False

    def navigate(self, path):
        target = Path(path).expanduser()
        if not target.is_absolute():
            target = self.current / target
        try:
            target = target.resolve()
            if not self.inside_home(target):
                messagebox.showwarning("File Explorer", "This Explorer manages the OPEN WINDOW's UserData folder.", parent=self.window)
                return
            if not target.is_dir():
                messagebox.showerror("File Explorer", "Folder does not exist.", parent=self.window)
                return
        except OSError as error:
            messagebox.showerror("File Explorer", str(error), parent=self.window)
            return
        self.current = target
        self.refresh()

    def refresh(self):
        self.address.set(str(self.current))
        self.path_label.config(text=str(self.current))
        self.tree.delete(*self.tree.get_children())
        try:
            items = sorted(self.current.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        except OSError as error:
            self.status.config(text=str(error))
            return
        for item in items:
            try:
                stat = item.stat()
                folder = item.is_dir()
                kind = "Folder" if folder else (item.suffix.upper().lstrip(".") + " file" if item.suffix else "File")
                size = "" if folder else format_size(stat.st_size)
                modified = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
                self.tree.insert("", "end", iid=str(item), text=("📁  " if folder else "📄  ") + item.name, values=(kind, size, modified))
            except OSError:
                continue
        self.status.config(text=f"{len(items)} items   •   {self.current}")

    def selected_path(self):
        selection = self.tree.selection()
        return Path(selection[0]) if selection else None

    def open_selected(self):
        path = self.selected_path()
        if not path:
            return
        if path.is_dir():
            self.navigate(path)
        else:
            try:
                launch_windows_target(path)
            except Exception as error:
                messagebox.showerror("Open file", str(error), parent=self.window)

    def new_folder(self):
        name = simpledialog.askstring("New folder", "Folder name:", parent=self.window)
        if name and Path(name).name == name:
            try:
                (self.current / name).mkdir()
                self.refresh()
            except OSError as error:
                messagebox.showerror("File Explorer", str(error), parent=self.window)

    def new_file(self):
        name = simpledialog.askstring("New file", "File name:", initialvalue="New Text Document.txt", parent=self.window)
        if name and Path(name).name == name:
            try:
                (self.current / name).write_text("", encoding="utf-8")
                self.refresh()
            except OSError as error:
                messagebox.showerror("File Explorer", str(error), parent=self.window)

    def copy(self):
        self.clipboard_path = self.selected_path()
        if self.clipboard_path:
            self.status.config(text=f"Copied: {self.clipboard_path.name}")

    def paste(self):
        source = self.clipboard_path
        if not source or not source.exists():
            return
        destination = self.current / source.name
        if destination.exists():
            messagebox.showerror("File Explorer", "An item with that name already exists.", parent=self.window)
            return
        try:
            shutil.copytree(source, destination) if source.is_dir() else shutil.copy2(source, destination)
            self.refresh()
        except OSError as error:
            messagebox.showerror("File Explorer", str(error), parent=self.window)

    def rename(self):
        path = self.selected_path()
        if not path:
            return
        name = simpledialog.askstring("Rename", "New name:", initialvalue=path.name, parent=self.window)
        if name and Path(name).name == name:
            try:
                path.rename(path.with_name(name))
                self.refresh()
            except OSError as error:
                messagebox.showerror("File Explorer", str(error), parent=self.window)

    def delete(self):
        path = self.selected_path()
        if not path or not messagebox.askyesno("Delete", f"Move {path.name} to Recycle Bin?", parent=self.window):
            return
        destination = self.home / "Recycle Bin" / path.name
        if destination.exists():
            destination = destination.with_name(f"{path.stem}_{datetime.now():%Y%m%d_%H%M%S}{path.suffix}")
        try:
            shutil.move(str(path), str(destination))
            self.refresh()
        except OSError as error:
            messagebox.showerror("File Explorer", str(error), parent=self.window)

    def back(self):
        if self.current != self.home:
            self.navigate(self.current.parent)

    def up(self):
        self.back()


class CameraApp:
    def __init__(self, parent, home):
        import cv2
        from PIL import Image, ImageTk
        self.cv2, self.Image, self.ImageTk = cv2, Image, ImageTk
        self.home = Path(home)
        self.camera_folder = self.home / "Pictures" / "Camera"
        self.camera_folder.mkdir(parents=True, exist_ok=True)
        self.window = tk.Toplevel(parent)
        self.window.title("Camera")
        self.window.geometry("1000x720")
        self.window.configure(bg="#0b1220")
        register_window(self.window, "Camera")
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.capture = None
        self.running = False
        self.current_frame = None
        self.photo = None
        tk.Label(self.window, text="CAMERA", font=("Segoe UI", 20, "bold"), bg="#0b1220", fg="white").pack(pady=12)
        self.preview = tk.Label(self.window, text="Starting camera…", bg="#030712", fg="white", font=("Segoe UI", 13))
        self.preview.pack(fill="both", expand=True, padx=20, pady=8)
        controls = tk.Frame(self.window, bg="#0b1220")
        controls.pack(fill="x", padx=20, pady=12)
        self.capture_button = tk.Button(controls, text="●  TAKE PHOTO", command=self.take_photo, bg="#dc2626", fg="white", relief="flat", padx=25, pady=13)
        self.capture_button.pack(side="left")
        tk.Button(controls, text="OPEN PICTURES", command=lambda: FileExplorer(parent, home, Path(home)/"Pictures"), bg="#263449", fg="white", relief="flat", padx=18, pady=13).pack(side="left", padx=10)
        self.status = tk.Label(self.window, text="Initializing camera", bg="#0b1220", fg="#94a3b8")
        self.status.pack(pady=8)
        self.start_camera()

    def start_camera(self):
        try:
            self.capture = self.cv2.VideoCapture(0, self.cv2.CAP_DSHOW)
            if not self.capture.isOpened():
                self.capture.release()
                self.capture = self.cv2.VideoCapture(0)
            if not self.capture.isOpened():
                self.preview.config(text="Camera unavailable\nCheck Windows camera permissions.")
                self.capture_button.config(state="disabled")
                self.status.config(text="No camera detected")
                return
            self.capture.set(self.cv2.CAP_PROP_FRAME_WIDTH, 1280)
            self.capture.set(self.cv2.CAP_PROP_FRAME_HEIGHT, 720)
            self.running = True
            self.update_frame()
        except Exception as error:
            self.preview.config(text=str(error))

    def update_frame(self):
        if not self.running or not self.capture:
            return
        ok, frame = self.capture.read()
        if ok:
            self.current_frame = frame.copy()
            rgb = self.cv2.cvtColor(frame, self.cv2.COLOR_BGR2RGB)
            image = self.Image.fromarray(rgb)
            image.thumbnail((max(300, self.preview.winfo_width()), max(200, self.preview.winfo_height())))
            self.photo = self.ImageTk.PhotoImage(image)
            self.preview.config(image=self.photo, text="")
        self.window.after(30, self.update_frame)

    def take_photo(self):
        if self.current_frame is None:
            messagebox.showwarning("Camera", "No camera frame is available.", parent=self.window)
            return
        filename = datetime.now().strftime("IMG_%Y%m%d_%H%M%S_%f.jpg")
        destination = self.camera_folder / filename
        try:
            if not self.cv2.imwrite(str(destination), self.current_frame):
                raise OSError("Photo could not be saved.")
            self.status.config(text=f"Saved to Pictures > Camera: {filename}")
        except Exception as error:
            messagebox.showerror("Camera", str(error), parent=self.window)

    def close(self):
        self.running = False
        if self.capture:
            self.capture.release()
        self.window.destroy()


class WindowsDesktop:
    def __init__(self, root):
        self.root = root
        self.root.title("Open window")
        self.root.configure(bg="#07152c", cursor="arrow")
        self.root.attributes("-fullscreen", True)
        self.wallpaper_image = None
        self.start_menu = None
        self.switcher = None
        self.apps = {
            "File Explorer": ("📁", self.open_explorer), "Camera": ("📷", self.open_camera),
            "Notepad": ("📝", self.open_notepad), "Calculator": ("🧮", self.open_CALCULATOR),
            "Photos": ("🖼️", self.open_photos), "Browser": ("🌐", self.open_browser),
            "Network": ("📶", self.open_network), "Settings": ("⚙️", self.open_settings),
            "Run App": ("🚀", self.run_application), "Games": ("🎮", self.open_games)
        }
        self.root.bind("<F11>", self.toggle_fullscreen)
        self.root.bind("<Escape>", self.leave_fullscreen)
        self.root.bind("<Alt_L>", self.show_switcher)
        self.root.bind("<Alt_R>", self.show_switcher)
        self.root.bind("<Alt-Tab>", self.show_switcher)
        self.root.bind("<Button-3>", self.desktop_menu)
        self.build()
        self.refresh_desktop()
        self.update_clock()
        self.root.after(500, self.refresh_task_apps)

    def toggle_fullscreen(self, event=None):
        self.root.attributes("-fullscreen", not bool(self.root.attributes("-fullscreen")))
        return "break"

    def leave_fullscreen(self, event=None):
        self.root.attributes("-fullscreen", False)
        return "break"

    def build(self):
        self.desktop = tk.Frame(self.root, bg="#07152c")
        self.desktop.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(self.desktop, bg="#07152c", highlightthickness=0)
        self.canvas.place(relwidth=1, relheight=1)
        self.draw_wallpaper()
        self.icon_area = tk.Frame(self.desktop, bg="#07152c")
        self.icon_area.place(x=14, y=14)
        self.taskbar = tk.Frame(self.root, bg="#111827", height=62)
        self.taskbar.pack(side="bottom", fill="x")
        self.taskbar.pack_propagate(False)
        tk.Button(self.taskbar, text="⊞", command=self.toggle_start, bg="#111827", fg="#60a5fa", font=("Segoe UI", 26), relief="flat", width=3).pack(side="left", padx=8)
        tk.Button(self.taskbar, text="⌕", command=self.toggle_start, bg="#111827", fg="white", font=("Segoe UI", 22), relief="flat", width=2).pack(side="left")
        self.task_apps = tk.Frame(self.taskbar, bg="#111827")
        self.task_apps.pack(side="left", fill="both", expand=True, padx=10)
        tk.Button(self.taskbar, text="▣", command=self.show_switcher, bg="#111827", fg="white", relief="flat", font=("Segoe UI", 16)).pack(side="right", padx=8)
        self.clock = tk.Label(self.taskbar, bg="#111827", fg="white", font=("Segoe UI", 9), justify="center")
        self.clock.pack(side="right", padx=15)

    def wallpaper_candidates(self):
        candidates = []
        if os.name == "nt":
            candidates.extend([Path(os.environ.get("WINDIR", "C:/Windows")) / "Web" / "Wallpaper" / "Windows" / "img0.jpg", Path(os.environ.get("WINDIR", "C:/Windows")) / "Web" / "Wallpaper" / "Windows" / "img19.jpg"])
            for folder in [Path(os.environ.get("WINDIR", "C:/Windows")) / "Web" / "Wallpaper", Path(os.environ.get("WINDIR", "C:/Windows")) / "Web" / "4K" / "Wallpaper"]:
                if folder.exists():
                    candidates.extend(folder.rglob("*.jpg"))
                    candidates.extend(folder.rglob("*.png"))
        return [p for p in candidates if p.is_file()]

    def draw_wallpaper(self):
        self.canvas.delete("all")
        width = max(self.root.winfo_screenwidth(), 1280)
        height = max(self.root.winfo_screenheight(), 800)
        selected = None
        settings = BROWSER_DATA / "desktop.json"
        try:
            saved = json.loads(settings.read_text(encoding="utf-8")).get("wallpaper")
            if saved and Path(saved).is_file():
                selected = Path(saved)
        except Exception:
            pass
        if selected is None:
            candidates = self.wallpaper_candidates()
            selected = candidates[0] if candidates else None
        if selected:
            try:
                from PIL import Image, ImageTk
                image = Image.open(selected).convert("RGB").resize((width, height), Image.Resampling.LANCZOS)
                self.wallpaper_image = ImageTk.PhotoImage(image)
                self.canvas.create_image(0, 0, image=self.wallpaper_image, anchor="nw")
                return
            except Exception:
                pass
        for i in range(120):
            t = i / 119
            color = f"#{int(4+8*t):02x}{int(16+38*t):02x}{int(43+75*t):02x}"
            self.canvas.create_rectangle(0, height*i/120, width, height*(i+1)/120+1, fill=color, outline=color)
        self.canvas.create_oval(width*.46, height*.08, width*1.16, height*1.18, fill="#123c70", outline="")
        self.canvas.create_oval(width*.55, height*.17, width*1.09, height*1.04, fill="#17518a", outline="")
        self.canvas.create_oval(width*.66, height*.27, width*1.02, height*.85, fill="#1d70a9", outline="")
        self.canvas.create_oval(width*.73, height*.34, width*.98, height*.74, fill="#278cc0", outline="")

    def refresh_desktop(self):
        for child in self.icon_area.winfo_children():
            child.destroy()
        for i, (name, (icon, command)) in enumerate(self.apps.items()):
            self.create_icon(name, icon, i, True, None)
        offset = len(self.apps)
        try:
            files = sorted(DESKTOP.iterdir(), key=lambda p: p.name.lower())
        except OSError:
            files = []
        for i, path in enumerate(files):
            self.create_icon(path.name, "📁" if path.is_dir() else "📄", offset+i, False, path)

    def create_icon(self, name, icon, index, is_app, path):
        row, col = divmod(index, 1)
        frame = tk.Frame(self.icon_area, bg="#07152c", width=105, height=92)
        frame.grid(row=row, column=col, padx=3, pady=3)
        frame.grid_propagate(False)
        button = tk.Button(frame, text=icon, font=("Segoe UI Emoji", 28), bg="#07152c", fg="white", activebackground="#31547e", relief="flat", command=lambda: self.launch_icon(name, is_app, path))
        button.pack(pady=(0, 0))
        label = tk.Label(frame, text=name[:20], bg="#07152c", fg="white", font=("Segoe UI", 8), wraplength=98)
        label.pack()
        for widget in (frame, label):
            widget.bind("<Double-Button-1>", lambda e, n=name, a=is_app, p=path: self.launch_icon(n, a, p))

    def launch_icon(self, name, is_app, path):
        if is_app:
            self.apps[name][1]()
        elif path:
            self.open_explorer(path) if path.is_dir() else launch_windows_target(path)

    def desktop_menu(self, event):
        menu = tk.Menu(self.root, tearoff=False)
        menu.add_command(label="Refresh", command=self.refresh_desktop)
        menu.add_command(label="New folder", command=lambda: self.new_desktop_item(True))
        menu.add_command(label="New text document", command=lambda: self.new_desktop_item(False))
        menu.add_separator()
        menu.add_command(label="Personalize", command=self.open_settings)
        menu.tk_popup(event.x_root, event.y_root)

    def new_desktop_item(self, folder):
        name = simpledialog.askstring("New item", "Name:", parent=self.root)
        if not name or Path(name).name != name:
            return
        try:
            if folder:
                (DESKTOP / name).mkdir()
            else:
                target = DESKTOP / (name if Path(name).suffix else name + ".txt")
                target.write_text("", encoding="utf-8")
            self.refresh_desktop()
        except OSError as error:
            messagebox.showerror("Desktop", str(error))

    def open_explorer(self, path=None):
        FileExplorer(self.root, HOME, path or HOME)

    def open_camera(self):
        try:
            CameraApp(self.root, HOME)
        except Exception as error:
            messagebox.showerror("Camera", f"Unable to start camera:\n{error}")

    def open_browser(self):
        try:
            subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--browser"], cwd=str(BASE))
        except Exception as error:
            messagebox.showerror("Browser", str(error))

    def open_CALCULATOR(self):
        try:
            subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--CALCULATOR"], cwd=str(BASE))
        except Exception as error:
            messagebox.showerror("CALCULATOR", str(error))

    def open_notepad(self, path=None):
        win = tk.Toplevel(self.root)
        win.title("Notepad")
        win.geometry("900x650")
        register_window(win, "Notepad")
        editor = tk.Text(win, wrap="word", font=("Consolas", 12), undo=True, padx=14, pady=14)
        editor.pack(fill="both", expand=True)
        current = {"path": Path(path) if path else None}
        if current["path"]:
            try:
                editor.insert("1.0", current["path"].read_text(encoding="utf-8", errors="replace"))
            except OSError as error:
                messagebox.showerror("Notepad", str(error), parent=win)
        def save_as():
            target = filedialog.asksaveasfilename(parent=win, initialdir=str(HOME/"Documents"), defaultextension=".txt")
            if target:
                current["path"] = Path(target)
                save()
        def save():
            if not current["path"]:
                save_as()
                return
            try:
                current["path"].parent.mkdir(parents=True, exist_ok=True)
                current["path"].write_text(editor.get("1.0", "end-1c"), encoding="utf-8")
                win.title(current["path"].name + " - Notepad")
            except OSError as error:
                messagebox.showerror("Notepad", str(error), parent=win)
        bar = tk.Frame(win, bg="#e8eef7")
        bar.pack(fill="x", before=editor)
        tk.Button(bar, text="Save", command=save).pack(side="left", padx=4, pady=4)
        tk.Button(bar, text="Save as", command=save_as).pack(side="left", padx=4, pady=4)
        win.bind("<Control-s>", lambda e: save())

    def open_photos(self):
        win = tk.Toplevel(self.root)
        win.title("Photos")
        win.geometry("1050x700")
        win.configure(bg="#111827")
        register_window(win, "Photos")
        folder = HOME / "Pictures"
        listing = tk.Listbox(win, width=42, bg="#1f2937", fg="white", selectbackground=ACCENT)
        listing.pack(side="left", fill="y", padx=10, pady=10)
        preview = tk.Label(win, text="Choose a photo", bg="#0b1220", fg="white")
        preview.pack(side="left", fill="both", expand=True, padx=10, pady=10)
        images = [p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS]
        refs = {"photo": None}
        for path in images:
            listing.insert("end", str(path.relative_to(folder)))
        def show(event=None):
            selection = listing.curselection()
            if not selection:
                return
            try:
                from PIL import Image, ImageTk
                image = Image.open(images[selection[0]])
                image.thumbnail((850, 600))
                refs["photo"] = ImageTk.PhotoImage(image.copy())
                preview.config(image=refs["photo"], text="")
            except Exception as error:
                messagebox.showerror("Photos", str(error), parent=win)
        listing.bind("<<ListboxSelect>>", show)
        if not images:
            listing.insert("end", "No pictures yet. Open Camera to take one.")

    def open_settings(self):
        win = tk.Toplevel(self.root)
        win.title("Settings")
        win.geometry("760x600")
        win.configure(bg="#f3f6fb")
        register_window(win, "Settings")
        tk.Label(win, text="open window's Settings", font=("Segoe UI", 25, "bold"), bg="#f3f6fb", fg="#142238").pack(anchor="w", padx=28, pady=22)
        tk.Label(win, text=f"Your files are stored in:\n{HOME}", justify="left", bg="#f3f6fb", fg="#475569").pack(anchor="w", padx=28, pady=8)
        section = tk.LabelFrame(win, text="Personalization", bg="#f3f6fb", padx=18, pady=15)
        section.pack(fill="x", padx=25, pady=15)
        tk.Button(section, text="Choose wallpaper image", command=self.choose_wallpaper, bg=ACCENT, fg="white", relief="flat", padx=16, pady=10).pack(anchor="w", pady=5)
        tk.Button(section, text="Use default open window's wallpaper", command=self.reset_wallpaper, padx=16, pady=9).pack(anchor="w", pady=5)
        tk.Button(win, text="Open open window's UserData", command=lambda: self.open_explorer(HOME), padx=16, pady=9).pack(anchor="w", padx=28, pady=6)
        tk.Button(win, text="Open open window's Settings", command=lambda: subprocess.Popen("start ms-settings:", shell=True) if os.name == "nt" else None, padx=16, pady=9).pack(anchor="w", padx=28, pady=6)

    def choose_wallpaper(self):
        path = filedialog.askopenfilename(filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp *.webp")])
        if not path:
            return
        try:
            data = {"wallpaper": path}
            (BROWSER_DATA / "desktop.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
            self.draw_wallpaper()
        except Exception as error:
            messagebox.showerror("Wallpaper", str(error))

    def reset_wallpaper(self):
        try:
            (BROWSER_DATA / "desktop.json").unlink(missing_ok=True)
            self.draw_wallpaper()
        except OSError as error:
            messagebox.showerror("Wallpaper", str(error))

    def open_network(self):
        win = tk.Toplevel(self.root)
        win.title("Network")
        win.geometry("800x600")
        register_window(win, "Network")
        output = tk.Text(win, font=("Consolas", 10), bg="#0b1220", fg="#dbeafe", insertbackground="white")
        output.pack(fill="both", expand=True, padx=8, pady=8)
        def refresh():
            output.delete("1.0", "end")
            output.insert("end", f"Hostname: {socket.gethostname()}\n")
            try:
                output.insert("end", f"Local IP: {socket.gethostbyname(socket.gethostname())}\n\n")
            except OSError:
                output.insert("end", "Local IP unavailable\n\n")
            if os.name == "nt":
                for command in (["ipconfig"], ["netsh", "wlan", "show", "interfaces"]):
                    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")
                    output.insert("end", result.stdout + "\n")
        tk.Button(win, text="Refresh", command=refresh).pack(pady=5)
        refresh()

    def run_application(self):
        win = tk.Toplevel(self.root)
        win.title("Run application")
        win.geometry("650x330")
        register_window(win, "Run application")
        win.configure(bg="#f3f6fb")
        tk.Label(win, text="Run an application, file, folder or URL", font=("Segoe UI", 16, "bold"), bg="#f3f6fb").pack(pady=20)
        value = tk.StringVar()
        entry = tk.Entry(win, textvariable=value, font=("Segoe UI", 12))
        entry.pack(fill="x", padx=24, ipady=10)
        entry.focus_set()
        def browse():
            path = filedialog.askopenfilename(parent=win, filetypes=[("Applications", "*.exe *.bat *.cmd *.msc"), ("All files", "*.*")])
            if path:
                value.set(path)
        def run():
            target = value.get().strip()
            if not target:
                return
            try:
                if target.lower().startswith(("http://", "https://")):
                    launch_windows_target(target)
                elif os.name == "nt" and target.lower().startswith(("ms-settings:", "shell:")):
                    os.startfile(target)
                elif Path(target).exists():
                    launch_windows_target(Path(target))
                else:
                    subprocess.Popen(target, shell=True, cwd=str(HOME))
                win.destroy()
            except Exception as error:
                messagebox.showerror("Run application", str(error), parent=win)
        buttons = tk.Frame(win, bg="#f3f6fb")
        buttons.pack(pady=22)
        tk.Button(buttons, text="Browse", command=browse, padx=15, pady=8).pack(side="left", padx=5)
        tk.Button(buttons, text="Run", command=run, bg=ACCENT, fg="white", padx=20, pady=8).pack(side="left", padx=5)
        entry.bind("<Return>", lambda e: run())

    def open_games(self):
        win = tk.Toplevel(self.root)
        win.title("Games")
        win.geometry("850x650")
        win.configure(bg="#101827")
        register_window(win, "Games")
        tk.Label(win, text="GAME CENTER", font=("Segoe UI", 25, "bold"), bg="#101827", fg="white").pack(pady=18)
        tk.Label(win, text="Play built-in classics or open your installed games.", bg="#101827", fg=MUTED).pack(pady=4)
        grid = tk.Frame(win, bg="#101827")
        grid.pack(fill="both", expand=True, padx=25, pady=20)
        games = [("🐍 Snake", self.play_snake), ("🧱 Tetris", self.play_tetris), ("Roblox", lambda: self.launch_game("Roblox", "https://www.roblox.com/")), ("Minecraft", lambda: launch_windows_target("https://www.minecraft.net/")), ("Steam", lambda: launch_windows_target("https://store.steampowered.com/")), ("Epic Games", lambda: launch_windows_target("https://store.epicgames.com/")), ("Xbox", lambda: launch_windows_target("https://www.xbox.com/")), ("itch.io", lambda: launch_windows_target("https://itch.io/"))]
        for i, (name, command) in enumerate(games):
            tk.Button(grid, text=name, command=command, font=("Segoe UI", 13, "bold"), bg="#1e314b", fg="white", activebackground="#31547e", relief="flat", width=20, height=3).grid(row=i//2, column=i%2, padx=10, pady=10, sticky="nsew")
        for col in range(2):
            grid.columnconfigure(col, weight=1)
        tk.Button(win, text="Run installed game or launcher", command=self.run_application, bg=ACCENT, fg="white", padx=18, pady=10).pack(pady=15)

    def launch_game(self, name, url):
        if os.name == "nt":
            candidates = [Path(os.environ.get("LOCALAPPDATA", "")) / "Roblox" / "Versions"] if name == "Roblox" else []
            for folder in candidates:
                if folder.exists():
                    players = list(folder.glob("version-*/RobloxPlayerLauncher.exe")) + list(folder.glob("version-*/RobloxPlayerBeta.exe"))
                    if players:
                        subprocess.Popen([str(players[-1])])
                        return
        launch_windows_target(url)

    def play_snake(self):
        win = tk.Toplevel(self.root)
        win.title("Snake")
        win.geometry("520x590")
        win.configure(bg="#0b1220")
        register_window(win, "Snake")
        cell, cols, rows = 20, 24, 24
        canvas = tk.Canvas(win, width=cols*cell, height=rows*cell, bg="#07111f", highlightthickness=0)
        canvas.pack(pady=12)
        score_label = tk.Label(win, text="SCORE  0", bg="#0b1220", fg="white", font=("Segoe UI", 13, "bold"))
        score_label.pack()
        state = {"snake": [(8, 10), (7, 10), (6, 10)], "direction": (1, 0), "food": (15, 10), "score": 0, "alive": True, "after": None}
        def direction(dx, dy):
            if (dx, dy) != (-state["direction"][0], -state["direction"][1]):
                state["direction"] = (dx, dy)
        win.bind("<Up>", lambda e: direction(0, -1))
        win.bind("<Down>", lambda e: direction(0, 1))
        win.bind("<Left>", lambda e: direction(-1, 0))
        win.bind("<Right>", lambda e: direction(1, 0))
        def tick():
            if not state["alive"]:
                return
            snake = state["snake"]
            dx, dy = state["direction"]
            head = (snake[0][0]+dx, snake[0][1]+dy)
            if head[0] < 0 or head[0] >= cols or head[1] < 0 or head[1] >= rows or head in snake[:-1]:
                state["alive"] = False
                canvas.create_text(cols*cell/2, rows*cell/2, text="GAME OVER  •  press R", fill="white", font=("Segoe UI", 18, "bold"))
                return
            snake.insert(0, head)
            if head == state["food"]:
                state["score"] += 10
                state["food"] = (int(__import__("random").randrange(cols)), int(__import__("random").randrange(rows)))
                score_label.config(text=f"SCORE  {state['score']}")
            else:
                snake.pop()
            canvas.delete("all")
            fx, fy = state["food"]
            canvas.create_oval(fx*cell+3, fy*cell+3, (fx+1)*cell-3, (fy+1)*cell-3, fill="#fb7185", outline="")
            for i, (x, y) in enumerate(snake):
                canvas.create_rectangle(x*cell+1, y*cell+1, (x+1)*cell-1, (y+1)*cell-1, fill="#34d399" if i == 0 else "#168b73", outline="")
            state["after"] = win.after(105, tick)
        def restart(event=None):
            if state["after"]:
                win.after_cancel(state["after"])
            state.update({"snake": [(8, 10), (7, 10), (6, 10)], "direction": (1, 0), "food": (15, 10), "score": 0, "alive": True})
            score_label.config(text="SCORE  0")
            tick()
        win.bind("r", restart)
        tick()

    def play_tetris(self):
        win = tk.Toplevel(self.root)
        win.title("Tetris")
        win.geometry("460x610")
        win.configure(bg="#0b1220")
        register_window(win, "Tetris")
        cw, ch, cell = 10, 20, 25
        canvas = tk.Canvas(win, width=cw*cell, height=ch*cell, bg="#07111f", highlightthickness=0)
        canvas.pack(pady=12)
        score_label = tk.Label(win, text="SCORE  0", bg="#0b1220", fg="white", font=("Segoe UI", 13, "bold"))
        score_label.pack()
        import random
        shapes = [[(0,0),(1,0),(0,1),(1,1)], [(0,0),(1,0),(2,0),(3,0)], [(0,0),(0,1),(1,1),(2,1)], [(2,0),(0,1),(1,1),(2,1)], [(1,0),(2,0),(0,1),(1,1)], [(1,0),(0,1),(1,1),(2,1)], [(0,0),(1,0),(1,1),(2,1)]]
        colors = ["#facc15", "#22d3ee", "#a78bfa", "#60a5fa", "#34d399", "#fb923c", "#fb7185"]
        state = {"board": [[None for _ in range(cw)] for _ in range(ch)], "shape": None, "x": 3, "y": 0, "color": "", "score": 0, "alive": True, "after": None}
        def spawn():
            idx = random.randrange(len(shapes))
            state["shape"], state["color"], state["x"], state["y"] = shapes[idx], colors[idx], 3, 0
            if collision(state["x"], state["y"], state["shape"]):
                state["alive"] = False
                canvas.create_text(cw*cell/2, ch*cell/2, text="GAME OVER", fill="white", font=("Segoe UI", 20, "bold"))
        def collision(x, y, shape):
            for sx, sy in shape:
                nx, ny = x+sx, y+sy
                if nx < 0 or nx >= cw or ny >= ch or (ny >= 0 and state["board"][ny][nx] is not None):
                    return True
            return False
        def draw():
            canvas.delete("all")
            for y in range(ch):
                for x in range(cw):
                    color = state["board"][y][x]
                    if color:
                        canvas.create_rectangle(x*cell+1,y*cell+1,(x+1)*cell-1,(y+1)*cell-1,fill=color,outline="")
            if state["shape"]:
                for sx, sy in state["shape"]:
                    x, y = state["x"]+sx, state["y"]+sy
                    if y >= 0:
                        canvas.create_rectangle(x*cell+1,y*cell+1,(x+1)*cell-1,(y+1)*cell-1,fill=state["color"],outline="")
        def lock():
            for sx, sy in state["shape"]:
                x, y = state["x"]+sx, state["y"]+sy
                if y >= 0:
                    state["board"][y][x] = state["color"]
            full = [row for row in state["board"] if all(row)]
            if full:
                state["score"] += len(full)*100
                state["board"] = [[None for _ in range(cw)] for _ in full] + [row for row in state["board"] if not all(row)]
                score_label.config(text=f"SCORE  {state['score']}")
            spawn()
        def tick():
            if not state["alive"]:
                return
            if not collision(state["x"], state["y"]+1, state["shape"]):
                state["y"] += 1
            else:
                lock()
            draw()
            if state["alive"]:
                state["after"] = win.after(max(90, 500-state["score"]//5), tick)
        def key(event):
            if not state["alive"]:
                return
            if event.keysym == "Left" and not collision(state["x"]-1,state["y"],state["shape"]): state["x"] -= 1
            elif event.keysym == "Right" and not collision(state["x"]+1,state["y"],state["shape"]): state["x"] += 1
            elif event.keysym == "Down" and not collision(state["x"],state["y"]+1,state["shape"]): state["y"] += 1
            elif event.keysym == "Up":
                rotated = [(3-y,x) for x,y in state["shape"]]
                minx, miny = min(x for x,y in rotated), min(y for x,y in rotated)
                rotated = [(x-minx,y-miny) for x,y in rotated]
                if not collision(state["x"],state["y"],rotated): state["shape"] = rotated
            draw()
        win.bind("<Key>", key)
        spawn()
        draw()
        tick()

    def show_switcher(self, event=None):
        if self.switcher and _exists(self.switcher):
            self.switcher.lift()
            return "break"
        windows = [(w, title) for w, title in MANAGED_WINDOWS if _exists(w)]
        if not windows:
            return "break"
        switch = tk.Toplevel(self.root)
        self.switcher = switch
        switch.title("Task Switcher")
        switch.geometry("650x440")
        switch.configure(bg="#111827")
        switch.attributes("-topmost", True)
        register_window(switch, "Task Switcher")
        tk.Label(switch, text="OPEN APPLICATIONS", font=("Segoe UI", 19, "bold"), bg="#111827", fg="white").pack(pady=15)
        listing = tk.Listbox(switch, font=("Segoe UI", 13), bg="#1f2937", fg="white", selectbackground=ACCENT, relief="flat")
        listing.pack(fill="both", expand=True, padx=20, pady=10)
        for window, title in windows:
            listing.insert("end", "  " + title)
        def selected():
            selection = listing.curselection()
            return windows[selection[0]] if selection else None
        def activate():
            item = selected()
            if item:
                try:
                    item[0].deiconify()
                    item[0].lift()
                    item[0].focus_force()
                except tk.TclError:
                    pass
                switch.destroy()
        def close_selected():
            item = selected()
            if item:
                try:
                    item[0].destroy()
                except tk.TclError:
                    pass
                switch.destroy()
                self.switcher = None
                self.show_switcher()
        buttons = tk.Frame(switch, bg="#111827")
        buttons.pack(pady=12)
        tk.Button(buttons, text="Switch to app", command=activate, bg=ACCENT, fg="white", padx=15, pady=9).pack(side="left", padx=5)
        tk.Button(buttons, text="Close app", command=close_selected, bg="#dc2626", fg="white", padx=15, pady=9).pack(side="left", padx=5)
        listing.bind("<Double-Button-1>", lambda e: activate())
        listing.selection_set(0)
        switch.bind("<Escape>", lambda e: switch.destroy())
        return "break"

    def refresh_task_apps(self):
        if not _exists(self.root):
            return
        for child in self.task_apps.winfo_children():
            child.destroy()
        live = [(w, title) for w, title in MANAGED_WINDOWS if _exists(w) and title != "Task Switcher"]
        for window, title in live[-8:]:
            tk.Button(self.task_apps, text=title[:16], command=lambda w=window: self.activate_window(w), bg="#26364d", fg="white", relief="flat", padx=9, pady=7).pack(side="left", padx=3, pady=7)
        self.root.after(1200, self.refresh_task_apps)

    def activate_window(self, window):
        try:
            window.deiconify()
            window.lift()
            window.focus_force()
        except tk.TclError:
            pass

    def toggle_start(self):
        if self.start_menu and _exists(self.start_menu):
            self.start_menu.destroy()
            self.start_menu = None
            return
        panel = tk.Frame(self.root, bg="#172438", highlightbackground="#53657e", highlightthickness=1)
        self.start_menu = panel
        panel.place(relx=.5, rely=1, anchor="sw", x=-350, y=-62, width=700, height=620)
        search = tk.Entry(panel, font=("Segoe UI", 12), bg="#2a3c54", fg="white", insertbackground="white", relief="flat")
        search.pack(fill="x", padx=28, pady=22, ipady=11)
        search.insert(0, "Search apps and settings")
        tk.Label(panel, text="PINNED", bg="#172438", fg="white", font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=30, pady=8)
        grid = tk.Frame(panel, bg="#172438")
        grid.pack(fill="both", expand=True, padx=20)
        def populate(query=""):
            for child in grid.winfo_children():
                child.destroy()
            matches = [(name, data) for name, data in self.apps.items() if query.lower() in name.lower()]
            for i, (name, (icon, command)) in enumerate(matches):
                tk.Button(grid, text=f"{icon}\n{name}", command=lambda c=command: self.start_app(c), bg="#172438", fg="white", activebackground="#334b69", relief="flat", font=("Segoe UI", 10), width=17, height=3).grid(row=i//3, column=i%3, padx=8, pady=6, sticky="nsew")
        populate()
        search.bind("<KeyRelease>", lambda e: populate("" if search.get() == "Search apps and settings" else search.get()))
        footer = tk.Frame(panel, bg="#172438")
        footer.pack(side="bottom", fill="x", padx=20, pady=15)
        tk.Label(footer, text="OPEN WINDOWS  •  Local desktop", bg="#172438", fg=MUTED).pack(side="left")
        tk.Button(footer, text="⏻ Power", command=self.shutdown, bg="#2a3c54", fg="white", relief="flat", padx=15, pady=9).pack(side="right")

    def start_app(self, command):
        if self.start_menu and _exists(self.start_menu):
            self.start_menu.destroy()
            self.start_menu = None
        command()

    def update_clock(self):
        self.clock.config(text=datetime.now().strftime("%I:%M %p\n%a, %d %b %Y"))
        self.root.after(1000, self.update_clock)

    def shutdown(self):
        if messagebox.askyesno("Open windows", "Shut down this desktop?"):
            self.root.destroy()


def browser_main():
    from PyQt6.QtCore import QUrl
    from PyQt6.QtGui import QAction, QKeySequence
    from PyQt6.QtWidgets import QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton, QTabWidget, QListWidget, QDialog, QLabel
    from PyQt6.QtWebEngineWidgets import QWebEngineView
    from PyQt6.QtWebEngineCore import QWebEngineProfile
    def read_json(path, default):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return default
    class Browser(QMainWindow):
        def __init__(self):
            super().__init__()
            self.setWindowTitle("Giggle chrome")
            self.resize(1450, 920)
            self.setStyleSheet("QMainWindow{background:#101827} QWidget{color:white;font-family:'Segoe UI'} QLineEdit{background:#263449;border:1px solid #475569;border-radius:9px;padding:11px;color:white;font-size:14px} QPushButton{background:#263449;border:0;border-radius:8px;padding:10px 14px;color:white} QPushButton:hover{background:#385477} QTabWidget::pane{border:0;background:white} QTabBar::tab{background:#1c293b;padding:12px 18px;margin:3px;border-radius:7px} QTabBar::tab:selected{background:#2563eb}")
            self.bookmarks_file = BROWSER_DATA / "bookmarks.json"
            self.history_file = BROWSER_DATA / "history.json"
            self.bookmarks = read_json(self.bookmarks_file, [])
            self.history = read_json(self.history_file, [])
            central = QWidget()
            layout = QVBoxLayout(central)
            bar = QHBoxLayout()
            for label, callback in [("←", self.back), ("→", self.forward), ("↻", self.reload), ("⌂", self.home)]:
                button = QPushButton(label)
                button.clicked.connect(callback)
                bar.addWidget(button)
            self.address = QLineEdit()
            self.address.setPlaceholderText("Search Google or enter a website")
            self.address.returnPressed.connect(self.go)
            bar.addWidget(self.address, 1)
            for label, callback in [("Go", self.go), ("☆", self.bookmark), ("+ Tab", self.new_tab), ("History", self.show_history), ("Downloads", self.show_downloads)]:
                button = QPushButton(label)
                button.clicked.connect(callback)
                bar.addWidget(button)
            layout.addLayout(bar)
            self.tabs = QTabWidget()
            self.tabs.setTabsClosable(True)
            self.tabs.setMovable(True)
            self.tabs.tabCloseRequested.connect(self.close_tab)
            self.tabs.currentChanged.connect(self.update_address)
            layout.addWidget(self.tabs)
            self.setCentralWidget(central)
            self.profile = QWebEngineProfile.defaultProfile()
            self.profile.downloadRequested.connect(self.download_requested)
            for key, callback in [("Ctrl+T", self.new_tab), ("Ctrl+W", lambda: self.close_tab(self.tabs.currentIndex())), ("Ctrl+L", self.address.setFocus), ("Ctrl+R", self.reload), ("Alt+Left", self.back), ("Alt+Right", self.forward)]:
                action = QAction(self)
                action.setShortcut(QKeySequence(key))
                action.triggered.connect(callback)
                self.addAction(action)
            self.new_tab("https://www.google.com")
            menu = self.menuBar().addMenu("Bookmarks")
            self.bookmark_menu = menu
            self.refresh_bookmarks()
        def current(self):
            return self.tabs.currentWidget()
        def new_tab(self, url="https://www.google.com"):
            view = QWebEngineView()
            index = self.tabs.addTab(view, "New tab")
            self.tabs.setCurrentIndex(index)
            view.titleChanged.connect(lambda title, v=view: self.rename_tab(v, title))
            view.urlChanged.connect(lambda value, v=view: self.sync_url(v, value))
            view.loadFinished.connect(lambda ok, v=view: self.save_history(v, ok))
            view.setUrl(QUrl(url))
        def rename_tab(self, view, title):
            index = self.tabs.indexOf(view)
            if index >= 0:
                self.tabs.setTabText(index, (title or "New tab")[:25])
        def sync_url(self, view, url):
            if view == self.current():
                self.address.setText(url.toString())
        def update_address(self, index):
            if self.current():
                self.address.setText(self.current().url().toString())
        def go(self):
            value = self.address.text().strip()
            if not value:
                return
            if "://" not in value:
                value = "https://" + value if "." in value.split("/")[0] else "https://www.google.com/search?q=" + quote(value)
            self.current().setUrl(QUrl(value))
        def navigate(self, url):
            if self.current():
                self.current().setUrl(QUrl(url))
        def home(self): self.navigate("https://www.google.com")
        def back(self):
            if self.current(): self.current().back()
        def forward(self):
            if self.current(): self.current().forward()
        def reload(self):
            if self.current(): self.current().reload()
        def close_tab(self, index):
            if self.tabs.count() == 1:
                self.new_tab()
            widget = self.tabs.widget(index)
            self.tabs.removeTab(index)
            if widget: widget.deleteLater()
        def bookmark(self):
            url = self.current().url().toString()
            if url and url not in self.bookmarks:
                self.bookmarks.append(url)
                self.bookmarks_file.write_text(json.dumps(self.bookmarks, indent=2), encoding="utf-8")
                self.refresh_bookmarks()
        def refresh_bookmarks(self):
            self.bookmark_menu.clear()
            for item in self.bookmarks:
                action = self.bookmark_menu.addAction(item[:70])
                action.triggered.connect(lambda checked=False, u=item: self.navigate(u))
        def save_history(self, view, success):
            if success:
                url = view.url().toString()
                if url.startswith(("http://", "https://")):
                    self.history.append({"url": url, "title": view.title(), "time": datetime.now().isoformat(timespec="seconds")})
                    self.history = self.history[-2000:]
                    self.history_file.write_text(json.dumps(self.history, indent=2), encoding="utf-8")
        def download_requested(self, download):
            name = Path(download.downloadFileName()).name or "download"
            destination = DOWNLOADS / name
            n = 1
            while destination.exists():
                destination = DOWNLOADS / f"{Path(name).stem}_{n}{Path(name).suffix}"
                n += 1
            download.setDownloadDirectory(str(DOWNLOADS))
            download.setDownloadFileName(destination.name)
            download.accept()
        def show_history(self):
            dialog = QDialog(self)
            dialog.setWindowTitle("Browsing history")
            dialog.resize(760, 500)
            layout = QVBoxLayout(dialog)
            listing = QListWidget()
            for item in reversed(self.history):
                if isinstance(item, str):
                    url, title = item, item
                else:
                    url, title = item.get("url", ""), item.get("title") or item.get("url", "")
                listing.addItem(title + "   —   " + url)
            layout.addWidget(listing)
            listing.itemDoubleClicked.connect(lambda item: (self.navigate(item.text().split("   —   ", 1)[-1]), dialog.accept()))
            dialog.exec()
        def show_downloads(self):
            dialog = QDialog(self)
            dialog.setWindowTitle("Downloads")
            dialog.resize(600, 420)
            layout = QVBoxLayout(dialog)
            layout.addWidget(QLabel(str(DOWNLOADS)))
            listing = QListWidget()
            for item in sorted(DOWNLOADS.iterdir()): listing.addItem(item.name)
            layout.addWidget(listing)
            listing.itemDoubleClicked.connect(lambda item: launch_windows_target(DOWNLOADS / item.text()))
            dialog.exec()
    app = QApplication(sys.argv)
    browser = Browser()
    browser.show()
    sys.exit(app.exec())



class Symbolic:
    def __init__(self, text, digits=None):
        self.text = str(text)
        self.digits = digits

    def __str__(self):
        return self.text

    def __repr__(self):
        return self.text


def integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def is_symbolic(value):
    return isinstance(value, Symbolic)


def bit_estimate(value):
    if not integer(value):
        return None
    if value == 0:
        return 1
    return abs(value).bit_length()


def digit_estimate_from_bits(bits):
    if bits is None:
        return None
    return max(1, int((bits - 1) * 0.3010299956639812) + 1)


def checked(value):
    if integer(value) and value.bit_length() > MAX_BITS:
        return Symbolic(f"Integer({digit_estimate_from_bits(value.bit_length()):,} digits)")
    return value


def as_decimal(value):
    if is_symbolic(value):
        raise ValueError("This operation cannot expand a symbolic number.")
    return Decimal(str(value))


def superscript(value):
    return str(value).translate(str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹"))


def scientific(value, precision=12):
    if value == 0:
        return "0"

    sign = "−" if value < 0 else ""
    digits = str(abs(value))
    exponent = len(digits) - 1
    mantissa = digits[:precision]

    if len(mantissa) > 1:
        mantissa = mantissa[0] + "." + mantissa[1:]

    return f"{sign}{mantissa} × 10{superscript(exponent)}"


def format_value(value, mode="Scientific", precision=15, commas=True):
    if is_symbolic(value):
        return value.text

    precision = max(1, min(MAX_PRECISION, int(precision)))

    if integer(value):
        if mode == "Integer":
            return str(value)

        if mode == "Standard":
            return f"{value:,}" if commas else str(value)

        if value == 0:
            return "0"

        digits = str(abs(value))
        exponent = len(digits) - 1

        if mode == "Compact" and exponent < 33:
            suffixes = {
                3: "K", 6: "M", 9: "B", 12: "T",
                15: "Qa", 18: "Qi", 21: "Sx",
                24: "Sp", 27: "Oc", 30: "No"
            }
            group = (exponent // 3) * 3
            if group in suffixes:
                mantissa = Decimal(value).scaleb(-group)
                return f"{format(mantissa, f'.{precision}g')} {suffixes[group]}"

        if mode == "Engineering":
            exponent = (exponent // 3) * 3
            mantissa = Decimal(value).scaleb(-exponent)
            return f"{format(mantissa, f'.{precision}g')} × 10{superscript(exponent)}"

        return scientific(value, precision)

    value = Decimal(value)

    if value.is_nan():
        return "Undefined"

    if value.is_infinite():
        return "−∞" if value.is_signed() else "∞"

    if value == 0:
        return "0"

    exponent = value.copy_abs().adjusted()

    if mode == "Standard" and -6 <= exponent <= 1000:
        text = format(value, "f")
        if "." in text:
            text = text.rstrip("0").rstrip(".")
        if commas:
            left, dot, right = text.partition(".")
            try:
                left = f"{int(left):,}"
            except ValueError:
                pass
            text = left + (dot + right if dot else "")
        return text

    if mode == "Integer":
        return str(int(value))

    if mode == "Engineering":
        eng = (exponent // 3) * 3
        mantissa = value.scaleb(-eng)
        return f"{format(mantissa, f'.{precision}g')} × 10{superscript(eng)}"

    return f"{format(value.scaleb(-exponent), f'.{precision}g')} × 10{superscript(exponent)}"


def symbolic_binary(a, op, b):
    symbols = {
        "+": "+",
        "-": "−",
        "*": "×",
        "/": "÷",
        "%": "mod",
        "^": "^"
    }
    return Symbolic(f"({a}) {symbols.get(op, op)} ({b})")


def power(a, b):
    if is_symbolic(a) or is_symbolic(b):
        return symbolic_binary(a, "^", b)

    if integer(a) and integer(b):
        if b < 0:
            if a == 0:
                raise ZeroDivisionError("Zero cannot have a negative exponent.")
            return Decimal(a) ** b

        if b == 0:
            return 1

        if a in (0, 1, -1):
            return a ** b

        estimated_bits = abs(a).bit_length() * b

        if estimated_bits > MAX_BITS:
            estimated_digits = digit_estimate_from_bits(estimated_bits)
            return Symbolic(
                f"{a}^{b}",
                estimated_digits
            )

        return checked(a ** b)

    with localcontext() as ctx:
        ctx.prec = MAX_PRECISION
        return Decimal(str(a)) ** Decimal(str(b))


def tetration(base, height):
    if not integer(base) or not integer(height):
        raise ValueError("Tetration requires integer base and height.")

    if height < 1 or height > MAX_TOWER_HEIGHT:
        raise ValueError("Invalid tetration height.")

    if base < 0:
        raise ValueError("Tetration base must be non-negative.")

    if height == 1:
        return base

    if base == 0:
        return 0 if height % 2 else 1

    if base == 1:
        return 1

    result = base

    for level in range(height - 1):
        if not integer(result):
            return Symbolic(f"{base} ↑↑ {height}")

        estimated_bits = max(1, result) * base.bit_length()

        if estimated_bits > MAX_BITS:
            return Symbolic(f"{base} ↑↑ {height}")

        result = base ** result

    return checked(result)


def hyperoperation(base, height, arrows):
    if not integer(base) or not integer(height):
        raise ValueError("Hyperoperations require integer inputs.")

    if height < 1 or height > MAX_TOWER_HEIGHT:
        raise ValueError("Invalid hyperoperation height.")

    if arrows < 1:
        raise ValueError("Invalid arrow count.")

    if height == 1:
        return base

    if arrows == 1:
        return power(base, height)

    if base == 0:
        return 0

    if base == 1:
        return 1

    if arrows == 2:
        return tetration(base, height)

    if arrows == 3 and height == 2:
        return tetration(base, base)

    if arrows == 3:
        return Symbolic(f"{base} ↑↑↑ {height}")

    return Symbolic(f"{base} {'↑' * arrows} {height}")


def factorial(x):
    if not integer(x) or x < 0:
        raise ValueError("Factorial requires a non-negative integer.")

    if x > MAX_FACTORIAL:
        return Symbolic(f"{x}!")

    estimated_bits = max(1, int(x * math.log2(max(2, x))))

    if estimated_bits > MAX_BITS:
        return Symbolic(f"{x}!")

    return checked(math.factorial(x))


def gcd(a, b):
    return math.gcd(int(a), int(b))


def lcm(a, b):
    return math.lcm(int(a), int(b))


def ncr(n, r):
    if not integer(n) or not integer(r) or n < 0 or r < 0 or r > n:
        raise ValueError("Invalid combination arguments.")

    r = min(r, n - r)

    if r > 100000:
        return Symbolic(f"C({n},{r})")

    return checked(math.comb(n, r))


def npr(n, r):
    if not integer(n) or not integer(r) or n < 0 or r < 0 or r > n:
        raise ValueError("Invalid permutation arguments.")

    if r > 100000:
        return Symbolic(f"P({n},{r})")

    return checked(math.perm(n, r))


TOKEN = re.compile(
    r"\s*(?:(\d+(?:\.\d*)?|\.\d+)([eE][+-]?\d+)?|"
    r"([A-Za-z_][A-Za-z_0-9]*)|"
    r"(\^+|\*\*|<=|>=|==|!=|[+\-*/%^(),!<>]))"
)


class Parser:
    def __init__(self, source, variables=None, answer=0):
        self.variables = variables or {}
        self.answer = answer
        self.tokens = []
        pos = 0

        while pos < len(source):
            match = TOKEN.match(source, pos)

            if not match:
                raise ValueError(f"Invalid input near: {source[pos:pos+20]}")

            number, exp, name, op = match.groups()

            if number is not None:
                raw = number + (exp or "")
                value = int(raw) if "." not in raw and "e" not in raw.lower() else Decimal(raw)
                self.tokens.append(("number", value))
            elif name:
                self.tokens.append(("name", name.lower()))
            else:
                self.tokens.append(("op", op))

            pos = match.end()

        self.tokens.append(("end", None))
        self.i = 0

    def peek(self):
        return self.tokens[self.i]

    def take(self):
        token = self.peek()
        self.i += 1
        return token

    def expect(self, op):
        if self.peek() != ("op", op):
            raise ValueError(f"Expected {op}")
        self.take()

    def parse(self):
        result = self.expression(0)

        if self.peek()[0] != "end":
            raise ValueError("Unexpected extra input.")

        return result

    def expression(self, minimum):
        kind, value = self.take()

        if kind == "number":
            left = value

        elif kind == "name":
            if self.peek() == ("op", "("):
                self.take()
                args = []

                if self.peek() != ("op", ")"):
                    while True:
                        args.append(self.expression(0))
                        if self.peek() != ("op", ","):
                            break
                        self.take()

                self.expect(")")
                left = self.call(value, args)

            else:
                constants = {
                    "pi": PI,
                    "e": E,
                    "tau": PI * 2,
                    "ans": self.answer,
                    "inf": Decimal("Infinity")
                }

                if value in constants:
                    left = constants[value]
                elif value in self.variables:
                    left = self.variables[value]
                else:
                    raise ValueError(f"Unknown variable: {value}")

        elif kind == "op" and value in ("+", "-"):
            left = self.expression(29)
            if value == "-":
                left = Symbolic("-" + left.text) if is_symbolic(left) else -left

        elif kind == "op" and value == "(":
            left = self.expression(0)
            self.expect(")")

        else:
            raise ValueError("Invalid expression.")

        while True:
            kind, op = self.peek()

            if kind != "op":
                break

            if op == "!":
                if 55 < minimum:
                    break
                self.take()
                left = factorial(left)
                continue

            if op.startswith("^"):
                arrows = len(op)
                lbp = 30 if arrows == 1 else 40 + arrows
                rbp = lbp
                operator_name = op

            else:
                binding = {
                    "+": (10, 11),
                    "-": (10, 11),
                    "*": (20, 21),
                    "/": (20, 21),
                    "%": (20, 21),
                    "**": (30, 30)
                }

                if op not in binding:
                    break

                lbp, rbp = binding[op]
                operator_name = op

            if lbp < minimum:
                break

            self.take()
            right = self.expression(rbp)

            if operator_name == "**":
                left = power(left, right)
            elif operator_name.startswith("^"):
                left = hyperoperation(left, right, len(operator_name))
            else:
                left = self.binary(operator_name, left, right)

        return left

    def binary(self, op, a, b):
        if is_symbolic(a) or is_symbolic(b):
            return symbolic_binary(a, op, b)

        if op == "+":
            return checked(a + b)

        if op == "-":
            return checked(a - b)

        if op == "*":
            if integer(a) and integer(b):
                if a and b and a.bit_length() + b.bit_length() > MAX_BITS + 1:
                    return Symbolic(f"({a}) × ({b})")
            return checked(a * b)

        if op == "/":
            if b == 0:
                raise ZeroDivisionError("Division by zero.")
            return Decimal(str(a)) / Decimal(str(b))

        if op == "%":
            if b == 0:
                raise ZeroDivisionError("Modulo by zero.")
            return a % b

        raise ValueError("Unsupported operator.")

    def call(self, name, args):
        if name not in FUNCTIONS:
            raise ValueError(f"Unknown function: {name}")

        return FUNCTIONS[name](*args)


def unary_decimal(function):
    def wrapped(x):
        if is_symbolic(x):
            return Symbolic(f"{function.__name__}({x})")
        return function(as_decimal(x))
    return wrapped


def fn_sqrt(x):
    x = as_decimal(x)
    if x < 0:
        raise ValueError("Square root requires non-negative input.")
    return x.sqrt()


def fn_cbrt(x):
    x = as_decimal(x)
    if x < 0:
        return -(abs(x) ** (Decimal(1) / 3))
    return x ** (Decimal(1) / 3)


def fn_log(x):
    x = as_decimal(x)
    if x <= 0:
        raise ValueError("Log requires positive input.")
    return x.log10()


def fn_ln(x):
    x = as_decimal(x)
    if x <= 0:
        raise ValueError("Ln requires positive input.")
    return x.ln()


def fn_exp(x):
    return as_decimal(x).exp()


def fn_sin(x):
    return Decimal(str(math.sin(float(x))))


def fn_cos(x):
    return Decimal(str(math.cos(float(x))))


def fn_tan(x):
    return Decimal(str(math.tan(float(x))))


def fn_asin(x):
    return Decimal(str(math.asin(float(x))))


def fn_acos(x):
    return Decimal(str(math.acos(float(x))))


def fn_atan(x):
    return Decimal(str(math.atan(float(x))))


def fn_sinh(x):
    return Decimal(str(math.sinh(float(x))))


def fn_cosh(x):
    return Decimal(str(math.cosh(float(x))))


def fn_tanh(x):
    return Decimal(str(math.tanh(float(x))))


def fn_abs(x):
    if is_symbolic(x):
        return Symbolic(f"abs({x})")
    return abs(x)


def fn_floor(x):
    return math.floor(x)


def fn_ceil(x):
    return math.ceil(x)


def fn_round(x):
    return round(x)


def fn_min(*args):
    if any(is_symbolic(x) for x in args):
        return Symbolic("min(" + ", ".join(map(str, args)) + ")")
    return min(args)


def fn_max(*args):
    if any(is_symbolic(x) for x in args):
        return Symbolic("max(" + ", ".join(map(str, args)) + ")")
    return max(args)


def fn_sum(*args):
    result = 0
    for value in args:
        if is_symbolic(result) or is_symbolic(value):
            result = symbolic_binary(result, "+", value)
        else:
            result = checked(result + value)
    return result


def fn_avg(*args):
    if not args:
        raise ValueError("Average needs values.")
    return fn_sum(*args) / len(args)


def fn_gcd(a, b):
    return gcd(a, b)


def fn_lcm(a, b):
    return lcm(a, b)


def fn_ncr(n, r):
    return ncr(n, r)


def fn_npr(n, r):
    return npr(n, r)


def fn_mod(a, b):
    if is_symbolic(a) or is_symbolic(b):
        return symbolic_binary(a, "%", b)
    return a % b


def fn_pow(a, b):
    return power(a, b)


def fn_root(x, n):
    if is_symbolic(x) or is_symbolic(n):
        return Symbolic(f"root({x},{n})")
    if n == 0:
        raise ValueError("Root degree cannot be zero.")
    if x < 0 and integer(n) and n % 2:
        return -(abs(Decimal(x)) ** (Decimal(1) / Decimal(n)))
    return Decimal(x) ** (Decimal(1) / Decimal(n))


def fn_hypot(a, b):
    if is_symbolic(a) or is_symbolic(b):
        return Symbolic(f"hypot({a},{b})")
    return Decimal(str(math.hypot(float(a), float(b))))


def fn_logbase(x, base):
    if is_symbolic(x) or is_symbolic(base):
        return Symbolic(f"logbase({x},{base})")
    if x <= 0 or base <= 0 or base == 1:
        raise ValueError("Invalid logarithm.")
    return Decimal(str(math.log(float(x), float(base))))


def fn_deg(x):
    return Decimal(str(math.degrees(float(x))))


def fn_rad(x):
    return Decimal(str(math.radians(float(x))))


def fn_sign(x):
    if is_symbolic(x):
        return Symbolic(f"sign({x})")
    return (x > 0) - (x < 0)


def fn_fact(x):
    return factorial(x)


FUNCTIONS = {
    "sqrt": fn_sqrt,
    "cbrt": fn_cbrt,
    "log": fn_log,
    "log10": fn_log,
    "ln": fn_ln,
    "exp": fn_exp,
    "sin": fn_sin,
    "cos": fn_cos,
    "tan": fn_tan,
    "asin": fn_asin,
    "acos": fn_acos,
    "atan": fn_atan,
    "sinh": fn_sinh,
    "cosh": fn_cosh,
    "tanh": fn_tanh,
    "abs": fn_abs,
    "floor": fn_floor,
    "ceil": fn_ceil,
    "round": fn_round,
    "min": fn_min,
    "max": fn_max,
    "sum": fn_sum,
    "avg": fn_avg,
    "gcd": fn_gcd,
    "lcm": fn_lcm,
    "ncr": fn_ncr,
    "npr": fn_npr,
    "mod": fn_mod,
    "pow": fn_pow,
    "root": fn_root,
    "hypot": fn_hypot,
    "logbase": fn_logbase,
    "deg": fn_deg,
    "rad": fn_rad,
    "sign": fn_sign,
    "fact": fn_fact
}


def evaluate(source, variables=None, answer=0):
    return Parser(source, variables, answer).parse()


class CALCULATOR:
    def __init__(self, root):
        self.root = root
        self.root.title("CALCULATOR | Advanced Number Engine")
        self.root.geometry("790x900")
        self.root.minsize(650, 760)
        self.root.configure(bg=BG)

        self.expression = tk.StringVar()
        self.result = tk.StringVar(value="0")
        self.status = tk.StringVar(value="READY")

        self.mode = tk.StringVar(value="Scientific")
        self.precision = tk.IntVar(value=15)
        self.commas = tk.BooleanVar(value=True)

        self.variables = {}
        self.variable_sources = {}
        self.history = []
        self.answer = 0
        self.memory = 0
        self.just_calculated = False

        self.build()

        self.root.bind("<Return>", lambda e: self.calculate())
        self.root.bind("<KP_Enter>", lambda e: self.calculate())
        self.root.bind("<Escape>", lambda e: self.clear())
        self.root.bind("<Control-h>", lambda e: self.show_history())

    def build(self):
        shell = tk.Frame(self.root, bg=BG)
        shell.pack(fill="both", expand=True, padx=20, pady=16)

        header = tk.Frame(shell, bg=BG)
        header.pack(fill="x", pady=(0, 15))

        tk.Label(
            header, text="Ω", bg=ACCENT, fg="white",
            font=(FONT, 25, "bold"), width=2, pady=3
        ).pack(side="left")

        brand = tk.Frame(header, bg=BG)
        brand.pack(side="left", padx=12)

        tk.Label(
            brand, text="CALCULATOR", bg=BG, fg=TEXT,
            font=(FONT, 21, "bold")
        ).pack(anchor="w")

        tk.Label(
            brand, text="UNBOUNDED SYMBOLIC NUMBER ENGINE",
            bg=BG, fg=CYAN, font=(FONT, 8, "bold")
        ).pack(anchor="w")

        tk.Button(
            header, text="VARIABLES  ◈",
            command=self.variable_manager,
            bg=KEY_ALT, fg=CYAN, activebackground=KEY,
            relief="flat", bd=0, font=(FONT, 9, "bold"),
            padx=16, pady=12
        ).pack(side="right")

        display = tk.Frame(
            shell, bg=DISPLAY,
            highlightbackground=BORDER, highlightthickness=1
        )
        display.pack(fill="x", pady=(0, 12))

        tk.Label(
            display, text="EXPRESSION",
            bg=DISPLAY, fg=MUTED,
            font=(FONT, 8, "bold")
        ).pack(anchor="w", padx=16, pady=(13, 0))

        self.entry = tk.Entry(
            display, textvariable=self.expression,
            bg=DISPLAY, fg=TEXT, insertbackground=CYAN,
            selectbackground=ACCENT, relief="flat",
            font=(FONT, 22), justify="right"
        )
        self.entry.pack(fill="x", padx=16, pady=12, ipady=8)

        tk.Frame(display, bg=BORDER, height=1).pack(fill="x", padx=12)

        row = tk.Frame(display, bg=DISPLAY)
        row.pack(fill="x", padx=16, pady=(10, 2))

        tk.Label(
            row, text="=", bg=DISPLAY, fg=GREEN,
            font=(FONT, 20, "bold")
        ).pack(side="left")

        self.result_label = tk.Label(
            row, textvariable=self.result,
            bg=DISPLAY, fg=GREEN,
            font=(FONT, 19, "bold"),
            justify="right", anchor="e",
            wraplength=650
        )
        self.result_label.pack(side="right", fill="x", expand=True)

        tk.Label(
            display, textvariable=self.status,
            bg=DISPLAY, fg=MUTED,
            font=(FONT, 8)
        ).pack(anchor="w", padx=16, pady=(5, 13))

        controls = tk.Frame(shell, bg=BG)
        controls.pack(fill="x", pady=(0, 9))

        ttk.Style().configure(
            "CALCULATOR.TCombobox",
            fieldbackground=KEY_ALT,
            background=KEY_ALT,
            foreground=TEXT
        )

        self.mode_box = ttk.Combobox(
            controls, textvariable=self.mode,
            values=["Scientific", "Standard", "Engineering", "Compact", "Integer"],
            state="readonly", font=(FONT, 9), width=17
        )
        self.mode_box.pack(side="left", fill="x", expand=True)
        self.mode_box.bind("<<ComboboxSelected>>", lambda e: self.refresh())

        tk.Button(
            controls, text="FORMAT ⚙",
            command=self.settings,
            bg=KEY_ALT, fg=CYAN,
            relief="flat", bd=0,
            font=(FONT, 9, "bold"), padx=15, pady=9
        ).pack(side="left", padx=6)

        tk.Button(
            controls, text="HISTORY",
            command=self.show_history,
            bg=KEY_ALT, fg=MUTED,
            relief="flat", bd=0,
            font=(FONT, 9, "bold"), padx=15, pady=9
        ).pack(side="left")

        memory = tk.Frame(shell, bg=BG)
        memory.pack(fill="x", pady=(0, 8))

        for label, action in [
            ("MC", self.memory_clear),
            ("MR", self.memory_recall),
            ("M+", self.memory_add),
            ("M−", self.memory_subtract),
            ("⌫", self.backspace),
            ("AC", self.clear)
        ]:
            tk.Button(
                memory, text=label, command=action,
                bg=KEY_ALT, fg=CYAN if label == "AC" else MUTED,
                activebackground=KEY, relief="flat", bd=0,
                font=(FONT, 9, "bold"), pady=9
            ).pack(side="left", expand=True, fill="x", padx=2)

        keypad = tk.Frame(shell, bg=BG)
        keypad.pack(fill="both", expand=True)

        rows = [
            [("(", "("), (")", ")"), ("%", "%"), ("π", "pi"), ("e", "e"), ("÷", "/")],
            [("sin", "sin("), ("cos", "cos("), ("tan", "tan("), ("√", "sqrt("), ("ln", "ln("), ("log", "log(")],
            [("7", "7"), ("8", "8"), ("9", "9"), ("×", "*"), ("xʸ", "^"), ("↑↑", "^^")],
            [("4", "4"), ("5", "5"), ("6", "6"), ("−", "-"), ("↑↑↑", "^^^"), ("↑↑↑↑", "^^^^")],
            [("1", "1"), ("2", "2"), ("3", "3"), ("+", "+"), ("ANS", "ans"), ("b", "b")],
            [("±", "sign("), ("0", "0"), (".", "."), ("=", "equals"), ("!", "!"), ("fact", "fact(")]
        ]

        for r, row in enumerate(rows):
            keypad.grid_rowconfigure(r, weight=1, uniform="r")
            for c, (label, value) in enumerate(row):
                keypad.grid_columnconfigure(c, weight=1, uniform="c")
                special = value in ("equals", "^^", "^^^", "^^^^")
                color = ACCENT if value == "equals" else KEY_ALT if special else KEY

                tk.Button(
                    keypad, text=label,
                    command=lambda v=value: self.press(v),
                    bg=color, fg="white" if special else TEXT,
                    activebackground=ACCENT_HOVER if value == "equals" else KEY_ALT,
                    activeforeground="white",
                    relief="flat", bd=0,
                    font=(FONT, 12, "bold"),
                    cursor="hand2", takefocus=False
                ).grid(
                    row=r, column=c, sticky="nsew",
                    padx=3, pady=3, ipady=10
                )

        functions = tk.LabelFrame(
            shell, text="  ADVANCED FUNCTIONS  ",
            bg=BG, fg=CYAN,
            font=(FONT, 8, "bold"),
            highlightbackground=BORDER,
            highlightthickness=1,
            bd=0
        )
        functions.pack(fill="x", pady=(10, 0))

        function_rows = [
            ["asin(", "acos(", "atan(", "sinh(", "cosh(", "tanh("],
            ["cbrt(", "abs(", "exp(", "floor(", "ceil(", "round("],
            ["gcd(", "lcm(", "ncr(", "npr(", "hypot(", "logbase("],
            ["min(", "max(", "sum(", "avg(", "root(", "mod("],
            ["pow(", "fact(", "^^^^^", "^^^^^^", "^^^^^^^", "^^^^"]
        ]

        for r, row in enumerate(function_rows):
            for c, label in enumerate(row):
                tk.Button(
                    functions, text=label,
                    command=lambda v=label: self.insert(v),
                    bg=KEY_ALT, fg=MUTED,
                    activebackground=KEY,
                    relief="flat", bd=0,
                    font=(FONT, 8, "bold")
                ).grid(
                    row=r, column=c, sticky="ew",
                    padx=3, pady=3, ipady=5
                )
                functions.grid_columnconfigure(c, weight=1)

        tk.Label(
            shell,
            text="CALCULATOR 3.0  ·  SYMBOLIC HYPEROPERATIONS  ·  ARBITRARY MAGNITUDE",
            bg=BG, fg="#647891",
            font=(FONT, 8, "bold")
        ).pack(pady=(10, 0))

        self.entry.focus_set()

    def insert(self, value):
        if self.just_calculated and value not in (
            "+", "-", "*", "/", "%", "^", "^^", "^^^"
        ):
            self.expression.set("")

        self.just_calculated = False
        self.entry.insert(tk.INSERT, value)
        self.entry.focus_set()

    def press(self, value):
        if value == "equals":
            self.calculate()
        elif value == "sign":
            self.insert("-")
        else:
            self.insert(value)

    def clear(self):
        self.expression.set("")
        self.result.set("0")
        self.status.set("READY")
        self.result_label.configure(fg=GREEN)
        self.just_calculated = False
        self.entry.focus_set()

    def backspace(self):
        try:
            pos = self.entry.index(tk.INSERT)
            text = self.expression.get()
            if pos > 0:
                self.expression.set(text[:pos - 1] + text[pos:])
                self.entry.icursor(pos - 1)
        except tk.TclError:
            pass
        self.entry.focus_set()

    def calculate(self):
        source = self.expression.get().strip()
        if not source:
            return

        try:
            assignment = re.fullmatch(
                r"\s*([a-zA-Z_][a-zA-Z_0-9]*)\s*=\s*(.+)",
                source
            )

            if assignment:
                name = assignment.group(1).lower()
                expression = assignment.group(2)

                if name in ("pi", "e", "tau", "ans", "inf") or name in FUNCTIONS:
                    raise ValueError("That variable name is reserved.")

                value = evaluate(expression, self.variables, self.answer)

                self.variables[name] = value
                self.variable_sources[name] = expression

                self.answer = value
                self.result.set(format_value(
                    value, self.mode.get(), self.precision.get(), self.commas.get()
                ))
                self.status.set(f"VARIABLE {name.upper()} SAVED")
            else:
                value = evaluate(source, self.variables, self.answer)
                self.answer = value

                self.result.set(format_value(
                    value, self.mode.get(), self.precision.get(), self.commas.get()
                ))

                if is_symbolic(value):
                    self.status.set("SYMBOLIC RESULT · EXACT STRUCTURE PRESERVED")
                elif integer(value):
                    self.status.set(
                        f"EXACT INTEGER · {len(str(abs(value))):,} DIGITS"
                    )
                else:
                    self.status.set("DECIMAL RESULT")

            self.result_label.configure(fg=GREEN)
            self.history.insert(0, (source, self.result.get()))
            self.history = self.history[:200]
            self.just_calculated = True

        except Exception as error:
            self.result.set(str(error)[:150])
            self.result_label.configure(fg=RED)
            self.status.set("CALCULATION ERROR")
            self.root.bell()
            self.just_calculated = False

    def refresh(self):
        if self.just_calculated:
            self.result.set(format_value(
                self.answer, self.mode.get(),
                self.precision.get(), self.commas.get()
            ))

    def variable_manager(self):
        win = tk.Toplevel(self.root)
        win.title("CALCULATOR · Custom Variables")
        win.geometry("620x600")
        win.minsize(520, 480)
        win.configure(bg=BG)
        win.transient(self.root)

        tk.Label(
            win, text="CUSTOM NUMBER VARIABLES",
            bg=BG, fg=CYAN,
            font=(FONT, 15, "bold")
        ).pack(anchor="w", padx=20, pady=(18, 4))

        tk.Label(
            win,
            text="Save expressions as reusable variables. Example: b = 100^100",
            bg=BG, fg=MUTED,
            font=(FONT, 9)
        ).pack(anchor="w", padx=20, pady=(0, 15))

        editor = tk.Frame(win, bg=PANEL)
        editor.pack(fill="x", padx=18, pady=5)

        tk.Label(
            editor, text="VARIABLE NAME",
            bg=PANEL, fg=MUTED,
            font=(FONT, 8, "bold")
        ).grid(row=0, column=0, sticky="w", padx=12, pady=(12, 3))

        tk.Label(
            editor, text="VALUE / EXPRESSION",
            bg=PANEL, fg=MUTED,
            font=(FONT, 8, "bold")
        ).grid(row=0, column=1, sticky="w", padx=12, pady=(12, 3))

        name_var = tk.StringVar()
        value_var = tk.StringVar()

        name_entry = tk.Entry(
            editor, textvariable=name_var,
            bg=DISPLAY, fg=TEXT, insertbackground=CYAN,
            relief="flat", font=(FONT, 12)
        )
        name_entry.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 12), ipady=7)

        value_entry = tk.Entry(
            editor, textvariable=value_var,
            bg=DISPLAY, fg=TEXT, insertbackground=CYAN,
            relief="flat", font=(FONT, 12)
        )
        value_entry.grid(row=1, column=1, sticky="ew", padx=12, pady=(0, 12), ipady=7)

        editor.grid_columnconfigure(0, weight=1)
        editor.grid_columnconfigure(1, weight=3)

        list_frame = tk.Frame(win, bg=PANEL)
        list_frame.pack(fill="both", expand=True, padx=18, pady=12)

        tk.Label(
            list_frame, text="SAVED VARIABLES",
            bg=PANEL, fg=CYAN,
            font=(FONT, 9, "bold")
        ).pack(anchor="w", padx=12, pady=10)

        listbox = tk.Listbox(
            list_frame, bg=DISPLAY, fg=TEXT,
            selectbackground=ACCENT,
            selectforeground="white",
            relief="flat", bd=0,
            font=(FONT, 10), height=12
        )
        listbox.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        names = []

        def refresh_list():
            listbox.delete(0, tk.END)
            names.clear()

            for name in sorted(self.variable_sources):
                names.append(name)
                source = self.variable_sources[name]
                value = self.variables.get(name, "")
                listbox.insert(tk.END, f"{name} = {source}  →  {value}")

        def save_variable():
            name = name_var.get().strip().lower()
            source = value_var.get().strip()

            if not re.fullmatch(r"[a-z_][a-z0-9_]*", name):
                messagebox.showerror(
                    "Invalid name",
                    "Use letters, numbers and underscores.",
                    parent=win
                )
                return

            if name in ("pi", "e", "tau", "ans", "inf") or name in FUNCTIONS:
                messagebox.showerror(
                    "Reserved name",
                    "That name is reserved.",
                    parent=win
                )
                return

            if not source:
                messagebox.showerror(
                    "Missing value",
                    "Enter a number or expression.",
                    parent=win
                )
                return

            try:
                available = dict(self.variables)
                available.pop(name, None)

                value = evaluate(source, available, self.answer)

                self.variables[name] = value
                self.variable_sources[name] = source

                refresh_list()
                name_var.set("")
                value_var.set("")
                self.status.set(f"VARIABLE {name.upper()} SAVED")

            except Exception as error:
                messagebox.showerror("Invalid expression", str(error), parent=win)

        def delete_variable():
            selection = listbox.curselection()
            if not selection:
                return

            name = names[selection[0]]
            self.variables.pop(name, None)
            self.variable_sources.pop(name, None)
            refresh_list()

        def load_variable(event=None):
            selection = listbox.curselection()
            if not selection:
                return

            name = names[selection[0]]
            name_var.set(name)
            value_var.set(self.variable_sources[name])

        listbox.bind("<<ListboxSelect>>", load_variable)

        buttons = tk.Frame(win, bg=BG)
        buttons.pack(fill="x", padx=18, pady=(0, 15))

        tk.Button(
            buttons, text="SAVE / UPDATE",
            command=save_variable,
            bg=ACCENT, fg="white",
            activebackground=ACCENT_HOVER,
            relief="flat", bd=0,
            font=(FONT, 9, "bold"), padx=15, pady=10
        ).pack(side="left", expand=True, fill="x", padx=3)

        tk.Button(
            buttons, text="DELETE",
            command=delete_variable,
            bg=KEY_ALT, fg=RED,
            relief="flat", bd=0,
            font=(FONT, 9, "bold"), padx=15, pady=10
        ).pack(side="left", expand=True, fill="x", padx=3)

        tk.Button(
            buttons, text="CLOSE",
            command=win.destroy,
            bg=KEY_ALT, fg=TEXT,
            relief="flat", bd=0,
            font=(FONT, 9, "bold"), padx=15, pady=10
        ).pack(side="left", expand=True, fill="x", padx=3)

        refresh_list()
        name_entry.focus_set()

    def settings(self):
        win = tk.Toplevel(self.root)
        win.title("CALCULATOR · Formatting")
        win.geometry("390x400")
        win.configure(bg=BG)
        win.transient(self.root)

        tk.Label(
            win, text="DISPLAY FORMATTING",
            bg=BG, fg=CYAN,
            font=(FONT, 13, "bold")
        ).pack(anchor="w", padx=20, pady=(20, 15))

        tk.Label(
            win, text="Significant displayed digits",
            bg=BG, fg=TEXT,
            font=(FONT, 9)
        ).pack(anchor="w", padx=20)

        tk.Scale(
            win, from_=1, to=150,
            variable=self.precision,
            orient="horizontal",
            bg=BG, fg=TEXT,
            troughcolor=KEY,
            highlightthickness=0,
            activebackground=ACCENT,
            command=lambda value: self.refresh()
        ).pack(fill="x", padx=18, pady=10)

        tk.Checkbutton(
            win, text="Use thousands separators",
            variable=self.commas,
            command=self.refresh,
            bg=BG, fg=TEXT,
            selectcolor=PANEL,
            activebackground=BG,
            activeforeground=CYAN,
            font=(FONT, 9)
        ).pack(anchor="w", padx=20, pady=10)

        tk.Label(
            win,
            text="Exact integer results are expanded only within the engine's resource limit.\nLarger values retain their symbolic mathematical form.",
            bg=BG, fg=MUTED,
            font=(FONT, 9), justify="left",
            wraplength=340
        ).pack(anchor="w", padx=20, pady=15)

        tk.Button(
            win, text="DONE",
            command=win.destroy,
            bg=ACCENT, fg="white",
            relief="flat", bd=0,
            font=(FONT, 9, "bold"),
            padx=25, pady=9
        ).pack(anchor="e", padx=20, pady=15)

    def show_history(self):
        win = tk.Toplevel(self.root)
        win.title("CALCULATOR · History")
        win.geometry("580x580")
        win.configure(bg=BG)

        tk.Label(
            win, text="CALCULATION HISTORY",
            bg=BG, fg=CYAN,
            font=(FONT, 13, "bold")
        ).pack(anchor="w", padx=18, pady=15)

        frame = tk.Frame(win, bg=PANEL)
        frame.pack(fill="both", expand=True, padx=15, pady=(0, 15))

        canvas = tk.Canvas(frame, bg=PANEL, highlightthickness=0)
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=canvas.yview)
        content = tk.Frame(canvas, bg=PANEL)

        content.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )

        canvas.create_window((0, 0), window=content, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        if not self.history:
            tk.Label(
                content, text="No calculations yet.",
                bg=PANEL, fg=MUTED,
                font=(FONT, 10)
            ).pack(pady=30)

        for expression, result in self.history:
            item = tk.Frame(content, bg=KEY)
            item.pack(fill="x", padx=8, pady=5)

            tk.Label(
                item, text=expression,
                bg=KEY, fg=MUTED,
                font=(FONT, 9), anchor="w"
            ).pack(fill="x", padx=10, pady=(8, 2))

            tk.Label(
                item, text=result,
                bg=KEY, fg=GREEN,
                font=(FONT, 10, "bold"),
                anchor="e", justify="right",
                wraplength=480
            ).pack(fill="x", padx=10, pady=(2, 8))

    def memory_clear(self):
        self.memory = 0
        self.status.set("MEMORY CLEARED")

    def memory_recall(self):
        if is_symbolic(self.memory):
            self.insert(f"({self.memory.text})")
        else:
            self.insert(str(self.memory))

    def memory_add(self):
        try:
            value = evaluate(
                self.expression.get() or "ans",
                self.variables,
                self.answer
            )
            self.memory = self.binary_memory(self.memory, value, "+")
            self.status.set("MEMORY UPDATED")
        except Exception as error:
            self.status.set(str(error)[:60])

    def memory_subtract(self):
        try:
            value = evaluate(
                self.expression.get() or "ans",
                self.variables,
                self.answer
            )
            self.memory = self.binary_memory(self.memory, value, "-")
            self.status.set("MEMORY UPDATED")
        except Exception as error:
            self.status.set(str(error)[:60])

    def binary_memory(self, a, b, op):
        if is_symbolic(a) or is_symbolic(b):
            return symbolic_binary(a, op, b)
        return checked(a + b if op == "+" else a - b)




def CALCULATOR_main():
    root = tk.Tk()
    CALCULATOR(root)
    root.mainloop()


if __name__ == "__main__":
    if "--browser" in sys.argv:
        browser_main()
    elif "--CALCULATOR" in sys.argv:
        CALCULATOR_main()
    else:
        root = tk.Tk()
        app = WindowsDesktop(root)
        root.mainloop()
