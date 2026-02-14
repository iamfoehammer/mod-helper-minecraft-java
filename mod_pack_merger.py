"""
Minecraft Mod Pack Merger
Compares server pack mods with client instance mods, identifies differences,
and creates a customized mod folder based on user selections.
"""

import os
import re
import shutil
import logging
import datetime
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from typing import Optional


# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------

LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(
    LOG_DIR,
    f"merger_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.log",
)
logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger("ModPackMerger")


# ---------------------------------------------------------------------------
# Mod categorisation keywords
# ---------------------------------------------------------------------------

CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "Performance Mods": [
        "sodium", "lithium", "phosphor", "starlight", "ferritecore",
        "lazydfu", "entityculling", "smoothboot", "clumps",
        "modernfix", "embeddium", "rubidium", "canary", "radium",
        "ksyxis", "memoryleakfix", "let-me-despawn", "badoptimizations",
        "noisium", "threadtweak", "immediatelyfast", "exordium",
        "saturn", "krypton", "c2me", "chunksending", "dashloader",
        "enhanced_block_entities", "betterfps", "optifine", "optifabric",
        "iris", "oculus", "indium",
    ],
    "Client-Side Enhancements": [
        "jei", "rei", "emi", "journeymap", "xaero", "minimap",
        "worldmap", "inventory", "tooltip", "jade", "wthit", "hwyla",
        "torohealth", "appleskin", "shulkerbox", "neat", "blur",
        "dynamic-fps", "resourcify", "modmenu", "configured",
        "controlling", "searchables", "betterf3", "fancymenu",
        "craftpresence", "screenshot", "smoothswapping", "mouse",
        "chat", "soundphysics", "presencefootsteps", "lambdynamic",
        "continuity", "connectedness",
    ],
    "Storage & Utilities": [
        "storage", "drawer", "chest", "backpack", "bag", "crate",
        "barrel", "sack", "vault", "coffer", "pouch", "bundle",
        "sophisticated", "ironchest", "iron-chest",
    ],
    "Adventure & Content Mods": [
        "biome", "dungeon", "structure", "dimension", "mob", "boss",
        "quest", "rpg", "adventure", "exploration", "village",
        "combat", "weapon", "armor", "loot", "treasure",
    ],
    "Fun / Cosmetic Additions": [
        "skin", "cape", "emote", "cosmetic", "hat", "particle",
        "shader", "resourcepack", "texture", "animation", "model",
        "ears", "figura", "customizable",
    ],
}


# ---------------------------------------------------------------------------
# ModFile — represents a single mod jar
# ---------------------------------------------------------------------------

class ModFile:
    """Represents a .jar mod file with parsing and normalisation logic."""

    # Common version/build patterns to strip when normalising
    _VERSION_RE = re.compile(
        r"[-_+]"                          # separator
        r"(?:"
        r"(?:mc)?\d+\.\d+(?:\.\d+)?"     # mc version like 1.20.1
        r"|v?\d+\.\d+(?:\.\d+)*(?:[-+].*)?"  # mod version
        r"|forge|fabric|neoforge|quilt"
        r"|release|beta|alpha|snapshot|dev|build"
        r")",
        re.IGNORECASE,
    )

    def __init__(self, file_path: str) -> None:
        self.file_path: str = file_path
        self.filename: str = os.path.basename(file_path)
        self.is_disabled: bool = self.filename.endswith(".disabled")
        self.name: str = self._extract_mod_name()
        self.normalized_name: str = self._normalize_name()
        self.category: str = self._categorize()
        self.size: int = os.path.getsize(file_path)

    # ---- internal helpers ------------------------------------------------

    def _extract_mod_name(self) -> str:
        name = self.filename
        # Strip extensions
        for ext in (".jar.disabled", ".disabled", ".jar"):
            if name.lower().endswith(ext):
                name = name[: -len(ext)]
                break
        return name

    def _normalize_name(self) -> str:
        n = self.name.lower()
        # Remove everything after first version-like segment
        n = self._VERSION_RE.split(n)[0]
        # Strip non-alphanum
        n = re.sub(r"[^a-z0-9]", "", n)
        return n

    def _categorize(self) -> str:
        lower = self.name.lower()
        for category, keywords in CATEGORY_KEYWORDS.items():
            if any(kw in lower for kw in keywords):
                return category
        return "Other / Uncategorized"

    def __repr__(self) -> str:
        return f"ModFile({self.filename})"


# ---------------------------------------------------------------------------
# Comparison engine
# ---------------------------------------------------------------------------

class ModComparison:
    """Compares two sets of ModFiles and produces categorised results."""

    def __init__(
        self,
        server_mods: list[ModFile],
        client_mods: list[ModFile],
    ) -> None:
        self.server_mods = sorted(server_mods, key=lambda m: m.name.lower())
        self.client_mods = sorted(client_mods, key=lambda m: m.name.lower())
        self.server_only: list[ModFile] = []
        self.client_only: list[ModFile] = []
        self.common: list[tuple[ModFile, ModFile]] = []
        self._compare()

    def _compare(self) -> None:
        server_map = {m.normalized_name: m for m in self.server_mods}
        client_map = {m.normalized_name: m for m in self.client_mods}

        server_keys = set(server_map.keys())
        client_keys = set(client_map.keys())

        for key in sorted(server_keys - client_keys):
            self.server_only.append(server_map[key])
        for key in sorted(client_keys - server_keys):
            self.client_only.append(client_map[key])
        for key in sorted(server_keys & client_keys):
            self.common.append((server_map[key], client_map[key]))

        log.info(
            "Comparison: %d server-only, %d client-only, %d common",
            len(self.server_only),
            len(self.client_only),
            len(self.common),
        )

    def client_only_by_category(self) -> dict[str, list[ModFile]]:
        cats: dict[str, list[ModFile]] = {}
        for mod in self.client_only:
            cats.setdefault(mod.category, []).append(mod)
        # Sort categories with "Other" last
        ordered: dict[str, list[ModFile]] = {}
        for cat in sorted(cats.keys(), key=lambda c: (c.startswith("Other"), c)):
            ordered[cat] = sorted(cats[cat], key=lambda m: m.name.lower())
        return ordered


# ---------------------------------------------------------------------------
# File-system helpers
# ---------------------------------------------------------------------------

def scan_mods_folder(folder: str) -> list[ModFile]:
    """Scan a folder for .jar (and .jar.disabled) files and return ModFile list."""
    mods: list[ModFile] = []
    if not os.path.isdir(folder):
        return mods
    for entry in os.listdir(folder):
        lower = entry.lower()
        if lower.endswith(".jar") or lower.endswith(".jar.disabled"):
            full = os.path.join(folder, entry)
            if os.path.isfile(full):
                try:
                    mods.append(ModFile(full))
                except Exception as exc:
                    log.warning("Skipping file %s: %s", entry, exc)
    return mods


def check_disk_space(dest: str, needed_bytes: int) -> bool:
    """Return True if there is enough free space at *dest*."""
    try:
        usage = shutil.disk_usage(dest)
        return usage.free > needed_bytes * 1.1  # 10 % margin
    except Exception:
        return True  # optimistic fallback


def safe_copy(src: str, dest: str) -> str:
    """Copy *src* to *dest*, handling name conflicts by appending a suffix."""
    if os.path.exists(dest):
        base, ext = os.path.splitext(dest)
        counter = 1
        while os.path.exists(f"{base}_{counter}{ext}"):
            counter += 1
        dest = f"{base}_{counter}{ext}"
    shutil.copy2(src, dest)
    return dest


# ---------------------------------------------------------------------------
# Application (tkinter)
# ---------------------------------------------------------------------------

class App(tk.Tk):
    """Main application window — drives the wizard-style flow."""

    ACCENT = "#2d7d46"
    BG = "#1e1e2e"
    FG = "#cdd6f4"
    CARD_BG = "#313244"
    ENTRY_BG = "#45475a"
    BUTTON_BG = "#2d7d46"
    BUTTON_FG = "#ffffff"
    BUTTON_HOVER = "#3a9a58"
    DANGER = "#f38ba8"
    WARN = "#f9e2af"
    SUCCESS = "#a6e3a1"

    WIDTH = 960
    HEIGHT = 700

    def __init__(self) -> None:
        super().__init__()
        self.title("Minecraft Mod Pack Merger")
        self.geometry(f"{self.WIDTH}x{self.HEIGHT}")
        self.minsize(800, 600)
        self.configure(bg=self.BG)
        self.resizable(True, True)

        # State
        self.server_path: Optional[str] = None
        self.client_path: Optional[str] = None
        self.comparison: Optional[ModComparison] = None
        self.check_vars: dict[str, tk.BooleanVar] = {}

        # Styles
        self._setup_styles()

        # Container for pages
        self.container = tk.Frame(self, bg=self.BG)
        self.container.pack(fill="both", expand=True)

        self._show_welcome()

    # ---- Styles ----------------------------------------------------------

    def _setup_styles(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")

        style.configure("TFrame", background=self.BG)
        style.configure("Card.TFrame", background=self.CARD_BG)
        style.configure(
            "TLabel", background=self.BG, foreground=self.FG,
            font=("Segoe UI", 10),
        )
        style.configure(
            "Header.TLabel", font=("Segoe UI", 22, "bold"),
            foreground=self.SUCCESS, background=self.BG,
        )
        style.configure(
            "SubHeader.TLabel", font=("Segoe UI", 14),
            foreground=self.FG, background=self.BG,
        )
        style.configure(
            "Card.TLabel", background=self.CARD_BG, foreground=self.FG,
            font=("Segoe UI", 10),
        )
        style.configure(
            "CardHeader.TLabel", background=self.CARD_BG,
            foreground=self.SUCCESS, font=("Segoe UI", 12, "bold"),
        )
        style.configure(
            "Accent.TButton", font=("Segoe UI", 11, "bold"),
            foreground=self.BUTTON_FG, background=self.BUTTON_BG,
            padding=(20, 10),
        )
        style.map(
            "Accent.TButton",
            background=[("active", self.BUTTON_HOVER)],
        )
        style.configure(
            "Secondary.TButton", font=("Segoe UI", 10),
            padding=(14, 8),
        )
        style.configure(
            "TCheckbutton", background=self.CARD_BG, foreground=self.FG,
            font=("Segoe UI", 10),
        )
        style.map(
            "TCheckbutton",
            background=[("active", self.CARD_BG)],
        )
        style.configure(
            "Horizontal.TProgressbar",
            troughcolor=self.ENTRY_BG,
            background=self.ACCENT,
            thickness=18,
        )

    # ---- Page helpers ----------------------------------------------------

    def _clear(self) -> None:
        for child in self.container.winfo_children():
            child.destroy()

    def _make_page(self) -> tk.Frame:
        self._clear()
        page = tk.Frame(self.container, bg=self.BG)
        page.pack(fill="both", expand=True, padx=40, pady=30)
        return page

    # ---- Phase 1 screens -------------------------------------------------

    def _show_welcome(self) -> None:
        page = self._make_page()

        ttk.Label(page, text="Minecraft Mod Pack Merger", style="Header.TLabel").pack(
            pady=(40, 10)
        )
        ttk.Label(
            page,
            text=(
                "This tool compares your server pack mods with your client\n"
                "instance mods, shows the differences, and lets you create\n"
                "a merged mod folder with exactly the mods you want."
            ),
            style="SubHeader.TLabel",
            justify="center",
        ).pack(pady=(0, 30))

        # Quick-start steps
        steps_frame = tk.Frame(page, bg=self.CARD_BG, padx=20, pady=15)
        steps_frame.pack(pady=10, fill="x")
        steps = [
            "1.  Point the tool at your downloaded server pack folder.",
            "2.  Point the tool at your CurseForge client mods folder.",
            "3.  Review the comparison and pick which extra mods to keep.",
            "4.  Generate a merged mod folder ready to use!",
        ]
        for s in steps:
            ttk.Label(steps_frame, text=s, style="Card.TLabel").pack(
                anchor="w", pady=2
            )

        ttk.Button(
            page, text="Continue", style="Accent.TButton",
            command=self._ask_server_pack,
        ).pack(pady=30)

    # ---- Server pack -----------------------------------------------------

    def _ask_server_pack(self) -> None:
        page = self._make_page()
        ttk.Label(
            page,
            text="Server Pack Setup",
            style="Header.TLabel",
        ).pack(pady=(30, 10))
        ttk.Label(
            page,
            text=(
                "Have you downloaded the server pack from CurseForge\n"
                "and extracted it to a folder on your computer?"
            ),
            style="SubHeader.TLabel",
            justify="center",
        ).pack(pady=(0, 20))

        btn_frame = tk.Frame(page, bg=self.BG)
        btn_frame.pack(pady=10)
        ttk.Button(
            btn_frame, text="Yes — select folder", style="Accent.TButton",
            command=self._select_server_folder,
        ).pack(side="left", padx=10)
        ttk.Button(
            btn_frame, text="No — I need instructions", style="Secondary.TButton",
            command=self._show_server_instructions,
        ).pack(side="left", padx=10)

    def _show_server_instructions(self) -> None:
        page = self._make_page()
        ttk.Label(page, text="How to get the server pack", style="Header.TLabel").pack(
            pady=(30, 10)
        )
        instructions = (
            "1. Open CurseForge and go to the modpack page.\n"
            "2. Click the 'Files' tab and find the Server Pack download.\n"
            "3. Download the server pack .zip file.\n"
            "4. Extract the .zip to a folder on your computer.\n"
            "5. Come back here and click 'Continue' below."
        )
        info_frame = tk.Frame(page, bg=self.CARD_BG, padx=20, pady=15)
        info_frame.pack(pady=10, fill="x")
        ttk.Label(info_frame, text=instructions, style="Card.TLabel", justify="left").pack(
            anchor="w"
        )

        btn_frame = tk.Frame(page, bg=self.BG)
        btn_frame.pack(pady=20)
        ttk.Button(
            btn_frame, text="Continue", style="Accent.TButton",
            command=self._ask_server_pack,
        ).pack(side="left", padx=10)
        ttk.Button(
            btn_frame, text="Exit", style="Secondary.TButton",
            command=self.destroy,
        ).pack(side="left", padx=10)

    def _select_server_folder(self) -> None:
        folder = filedialog.askdirectory(title="Select server pack folder")
        if not folder:
            return
        mods_dir = os.path.join(folder, "mods")
        if not os.path.isdir(mods_dir):
            # Maybe the user selected the mods folder itself
            if any(f.lower().endswith(".jar") for f in os.listdir(folder)):
                mods_dir = folder
                folder = os.path.dirname(folder)
            else:
                messagebox.showerror(
                    "Invalid Folder",
                    "The selected folder does not contain a 'mods' subfolder.\n"
                    "Please select the root of the extracted server pack.",
                )
                return
        self.server_path = mods_dir
        log.info("Server mods path: %s", self.server_path)
        self._ask_client_instance()

    # ---- Client instance -------------------------------------------------

    def _ask_client_instance(self) -> None:
        page = self._make_page()
        ttk.Label(
            page, text="Client Instance Setup", style="Header.TLabel",
        ).pack(pady=(30, 10))
        ttk.Label(
            page,
            text=(
                "Have you located your CurseForge client instance mods folder?\n"
                "(Usually under  ...\\curseforge\\minecraft\\Instances\\<pack>\\mods)"
            ),
            style="SubHeader.TLabel",
            justify="center",
        ).pack(pady=(0, 20))

        btn_frame = tk.Frame(page, bg=self.BG)
        btn_frame.pack(pady=10)
        ttk.Button(
            btn_frame, text="Yes — select folder", style="Accent.TButton",
            command=self._select_client_folder,
        ).pack(side="left", padx=10)
        ttk.Button(
            btn_frame, text="No — show me how", style="Secondary.TButton",
            command=self._show_client_instructions,
        ).pack(side="left", padx=10)

    def _show_client_instructions(self) -> None:
        page = self._make_page()
        ttk.Label(
            page, text="Finding your client mods folder", style="Header.TLabel",
        ).pack(pady=(30, 10))
        instructions = (
            "1. Open the CurseForge launcher.\n"
            "2. Right-click your mod-pack instance and choose 'Open Folder'.\n"
            "3. Inside the instance folder, find the 'mods' subfolder.\n"
            "4. Copy the full path or come back here to browse to it."
        )
        info_frame = tk.Frame(page, bg=self.CARD_BG, padx=20, pady=15)
        info_frame.pack(pady=10, fill="x")
        ttk.Label(info_frame, text=instructions, style="Card.TLabel", justify="left").pack(
            anchor="w"
        )

        btn_frame = tk.Frame(page, bg=self.BG)
        btn_frame.pack(pady=20)
        ttk.Button(
            btn_frame, text="Continue", style="Accent.TButton",
            command=self._ask_client_instance,
        ).pack(side="left", padx=10)

    def _select_client_folder(self) -> None:
        folder = filedialog.askdirectory(title="Select client instance mods folder")
        if not folder:
            return
        has_jars = any(
            f.lower().endswith(".jar") or f.lower().endswith(".jar.disabled")
            for f in os.listdir(folder)
        )
        if not has_jars:
            # Check for mods subfolder
            mods_sub = os.path.join(folder, "mods")
            if os.path.isdir(mods_sub):
                folder = mods_sub
            else:
                messagebox.showerror(
                    "Invalid Folder",
                    "No .jar files found in the selected folder.\n"
                    "Make sure you selected the mods folder.",
                )
                return
        self.client_path = folder
        log.info("Client mods path: %s", self.client_path)
        self._run_analysis()

    # ---- Phase 2: Analysis -----------------------------------------------

    def _run_analysis(self) -> None:
        page = self._make_page()
        ttk.Label(page, text="Analyzing Mods...", style="Header.TLabel").pack(
            pady=(60, 20)
        )
        self._progress_label = ttk.Label(page, text="Scanning server pack...", style="SubHeader.TLabel")
        self._progress_label.pack(pady=(0, 15))
        self._progress = ttk.Progressbar(
            page, orient="horizontal", mode="indeterminate", length=400,
            style="Horizontal.TProgressbar",
        )
        self._progress.pack(pady=10)
        self._progress.start(15)

        # Run in background thread
        threading.Thread(target=self._do_analysis, daemon=True).start()

    def _do_analysis(self) -> None:
        try:
            server_mods = scan_mods_folder(self.server_path)
            self._set_progress_text("Scanning client instance...")
            client_mods = scan_mods_folder(self.client_path)
            self._set_progress_text("Comparing mod lists...")
            self.comparison = ModComparison(server_mods, client_mods)
            self.after(0, self._show_results)
        except Exception as exc:
            log.exception("Analysis failed")
            self.after(0, lambda: messagebox.showerror("Error", str(exc)))

    def _set_progress_text(self, text: str) -> None:
        self.after(0, lambda: self._progress_label.configure(text=text))

    # ---- Phase 3: Results ------------------------------------------------

    def _show_results(self) -> None:
        comp = self.comparison
        page = self._make_page()

        # Title bar
        title_frame = tk.Frame(page, bg=self.BG)
        title_frame.pack(fill="x")
        ttk.Label(title_frame, text="Mod Comparison Results", style="Header.TLabel").pack(
            side="left"
        )

        # Summary line
        summary = (
            f"Server: {len(comp.server_mods)} mods  |  "
            f"Client: {len(comp.client_mods)} mods  |  "
            f"Common: {len(comp.common)}  |  "
            f"Client-only: {len(comp.client_only)}"
        )
        ttk.Label(page, text=summary, style="SubHeader.TLabel").pack(
            anchor="w", pady=(5, 10)
        )

        # ---- Search / filter row
        filter_frame = tk.Frame(page, bg=self.BG)
        filter_frame.pack(fill="x", pady=(0, 5))

        ttk.Label(filter_frame, text="Search:", style="TLabel").pack(side="left")
        self._search_var = tk.StringVar()
        self._search_var.trace_add("write", lambda *_: self._apply_filter())
        search_entry = tk.Entry(
            filter_frame, textvariable=self._search_var,
            bg=self.ENTRY_BG, fg=self.FG, insertbackground=self.FG,
            font=("Segoe UI", 10), relief="flat", width=25,
        )
        search_entry.pack(side="left", padx=(5, 15))

        ttk.Button(
            filter_frame, text="Select All", style="Secondary.TButton",
            command=self._select_all,
        ).pack(side="left", padx=3)
        ttk.Button(
            filter_frame, text="Deselect All", style="Secondary.TButton",
            command=self._deselect_all,
        ).pack(side="left", padx=3)

        # ---- Two-pane area
        panes = tk.PanedWindow(
            page, orient="horizontal", bg=self.BG,
            sashwidth=6, sashrelief="flat",
        )
        panes.pack(fill="both", expand=True, pady=5)

        # Left: server mods (read-only)
        left_card = tk.Frame(panes, bg=self.CARD_BG, padx=10, pady=10)
        panes.add(left_card, width=self.WIDTH // 2 - 30)

        ttk.Label(
            left_card,
            text=f"Server Pack Mods ({len(comp.server_mods)})",
            style="CardHeader.TLabel",
        ).pack(anchor="w", pady=(0, 5))

        left_scroll = tk.Frame(left_card, bg=self.CARD_BG)
        left_scroll.pack(fill="both", expand=True)
        left_canvas = tk.Canvas(left_scroll, bg=self.CARD_BG, highlightthickness=0)
        left_sb = ttk.Scrollbar(left_scroll, orient="vertical", command=left_canvas.yview)
        left_inner = tk.Frame(left_canvas, bg=self.CARD_BG)
        left_inner.bind(
            "<Configure>",
            lambda e: left_canvas.configure(scrollregion=left_canvas.bbox("all")),
        )
        left_canvas.create_window((0, 0), window=left_inner, anchor="nw")
        left_canvas.configure(yscrollcommand=left_sb.set)
        left_canvas.pack(side="left", fill="both", expand=True)
        left_sb.pack(side="right", fill="y")

        for mod in comp.server_mods:
            ttk.Label(left_inner, text=mod.name, style="Card.TLabel").pack(
                anchor="w", pady=1
            )
        # Mousewheel scrolling
        self._bind_mousewheel(left_canvas)

        # Right: client-only mods (checkboxes, categorised)
        right_card = tk.Frame(panes, bg=self.CARD_BG, padx=10, pady=10)
        panes.add(right_card, width=self.WIDTH // 2 - 30)

        ttk.Label(
            right_card,
            text=f"Client-Only Mods ({len(comp.client_only)})",
            style="CardHeader.TLabel",
        ).pack(anchor="w", pady=(0, 5))

        right_scroll = tk.Frame(right_card, bg=self.CARD_BG)
        right_scroll.pack(fill="both", expand=True)
        right_canvas = tk.Canvas(right_scroll, bg=self.CARD_BG, highlightthickness=0)
        right_sb = ttk.Scrollbar(right_scroll, orient="vertical", command=right_canvas.yview)
        self._right_inner = tk.Frame(right_canvas, bg=self.CARD_BG)
        self._right_inner.bind(
            "<Configure>",
            lambda e: right_canvas.configure(scrollregion=right_canvas.bbox("all")),
        )
        right_canvas.create_window((0, 0), window=self._right_inner, anchor="nw")
        right_canvas.configure(yscrollcommand=right_sb.set)
        right_canvas.pack(side="left", fill="both", expand=True)
        right_sb.pack(side="right", fill="y")
        self._bind_mousewheel(right_canvas)

        self.check_vars.clear()
        self._cb_widgets: list[tuple[ttk.Checkbutton, str, str]] = []  # widget, name, category

        by_cat = comp.client_only_by_category()
        for cat, mods in by_cat.items():
            lbl = ttk.Label(
                self._right_inner, text=f"  {cat}", style="CardHeader.TLabel",
            )
            lbl.pack(anchor="w", pady=(8, 2))
            for mod in mods:
                var = tk.BooleanVar(value=True)
                self.check_vars[mod.filename] = var
                cb = ttk.Checkbutton(
                    self._right_inner, text=mod.name, variable=var,
                    style="TCheckbutton",
                )
                cb.pack(anchor="w", padx=(15, 0), pady=1)
                self._cb_widgets.append((cb, mod.name, cat))

        # ---- Action buttons
        btn_frame = tk.Frame(page, bg=self.BG)
        btn_frame.pack(fill="x", pady=(10, 0))

        ttk.Button(
            btn_frame, text="Create Merged Mod Pack", style="Accent.TButton",
            command=self._begin_merge,
        ).pack(side="left", padx=5)
        ttk.Button(
            btn_frame, text="Save Comparison Report", style="Secondary.TButton",
            command=self._save_report,
        ).pack(side="left", padx=5)
        ttk.Button(
            btn_frame, text="Cancel", style="Secondary.TButton",
            command=self.destroy,
        ).pack(side="right", padx=5)

    # ---- Filter / select helpers -----------------------------------------

    def _apply_filter(self) -> None:
        term = self._search_var.get().lower()
        for cb, name, _cat in self._cb_widgets:
            if term in name.lower():
                cb.pack(anchor="w", padx=(15, 0), pady=1)
            else:
                cb.pack_forget()

    def _select_all(self) -> None:
        for var in self.check_vars.values():
            var.set(True)

    def _deselect_all(self) -> None:
        for var in self.check_vars.values():
            var.set(False)

    # ---- Mousewheel helper -----------------------------------------------

    def _bind_mousewheel(self, canvas: tk.Canvas) -> None:
        def _on_mousewheel(event: tk.Event) -> None:
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        canvas.bind_all_orig = canvas.bind  # avoid lint issues
        canvas.bind("<Enter>", lambda _: canvas.bind_all("<MouseWheel>", _on_mousewheel))
        canvas.bind("<Leave>", lambda _: canvas.unbind_all("<MouseWheel>"))

    # ---- Save report -----------------------------------------------------

    def _save_report(self) -> None:
        comp = self.comparison
        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt")],
            title="Save comparison report",
            initialfile="comparison_report.txt",
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write("=" * 60 + "\n")
                f.write("Minecraft Mod Pack Merger — Comparison Report\n")
                f.write(f"Generated: {datetime.datetime.now().isoformat()}\n")
                f.write("=" * 60 + "\n\n")

                f.write(f"Server pack mods folder: {self.server_path}\n")
                f.write(f"Client instance mods folder: {self.client_path}\n\n")

                f.write(f"--- Server Pack Mods ({len(comp.server_mods)}) ---\n")
                for m in comp.server_mods:
                    f.write(f"  {m.filename}\n")

                f.write(f"\n--- Client-Only Mods ({len(comp.client_only)}) ---\n")
                by_cat = comp.client_only_by_category()
                for cat, mods in by_cat.items():
                    f.write(f"\n  [{cat}]\n")
                    for m in mods:
                        f.write(f"    {m.filename}\n")

                f.write(f"\n--- Common Mods ({len(comp.common)}) ---\n")
                for sm, cm in comp.common:
                    f.write(f"  {sm.filename}  <->  {cm.filename}\n")

            messagebox.showinfo("Report Saved", f"Report saved to:\n{path}")
            log.info("Report saved to %s", path)
        except Exception as exc:
            log.exception("Failed to save report")
            messagebox.showerror("Error", f"Could not save report:\n{exc}")

    # ---- Phase 4: Merge --------------------------------------------------

    def _begin_merge(self) -> None:
        selected = [
            fn for fn, var in self.check_vars.items() if var.get()
        ]
        if not selected and self.comparison.client_only:
            if not messagebox.askyesno(
                "No mods selected",
                "You haven't selected any client-only mods.\n"
                "Continue with server mods only?",
            ):
                return

        # Ask for output location
        default_out = os.path.join(
            os.path.dirname(self.server_path), "Merged_ModPack"
        )
        out_dir = filedialog.askdirectory(
            title="Choose output location for merged mod pack",
            initialdir=os.path.dirname(self.server_path),
        )
        if not out_dir:
            return

        merged_mods_dir = os.path.join(out_dir, "mods")
        os.makedirs(merged_mods_dir, exist_ok=True)

        # Disk space check
        needed = sum(m.size for m in self.comparison.server_mods)
        for mod in self.comparison.client_only:
            if mod.filename in selected:
                needed += mod.size
        if not check_disk_space(out_dir, needed):
            messagebox.showerror(
                "Insufficient Space",
                "Not enough disk space for the merged mod pack.",
            )
            return

        self._merge_output = out_dir
        self._merge_selected = selected
        self._show_merge_progress(merged_mods_dir)

    def _show_merge_progress(self, merged_mods_dir: str) -> None:
        page = self._make_page()
        ttk.Label(page, text="Creating Merged Mod Pack...", style="Header.TLabel").pack(
            pady=(60, 20)
        )
        self._merge_status = ttk.Label(page, text="Copying server mods...", style="SubHeader.TLabel")
        self._merge_status.pack(pady=(0, 15))
        self._merge_progress = ttk.Progressbar(
            page, orient="horizontal", mode="determinate", length=500,
            style="Horizontal.TProgressbar",
        )
        self._merge_progress.pack(pady=10)

        threading.Thread(
            target=self._do_merge, args=(merged_mods_dir,), daemon=True,
        ).start()

    def _do_merge(self, merged_mods_dir: str) -> None:
        comp = self.comparison
        selected = self._merge_selected
        total = len(comp.server_mods) + len(selected)
        copied_server = 0
        copied_client = 0
        errors: list[str] = []

        self.after(0, lambda: self._merge_progress.configure(maximum=total))

        # Copy server mods
        for i, mod in enumerate(comp.server_mods):
            try:
                dest = os.path.join(merged_mods_dir, mod.filename)
                safe_copy(mod.file_path, dest)
                copied_server += 1
            except Exception as exc:
                errors.append(f"Server mod {mod.filename}: {exc}")
                log.error("Failed to copy %s: %s", mod.filename, exc)
            self.after(0, lambda v=i + 1: self._merge_progress.configure(value=v))
            self.after(
                0,
                lambda n=mod.name: self._merge_status.configure(
                    text=f"Copying server mod: {n}"
                ),
            )

        # Copy selected client mods
        for j, mod in enumerate(comp.client_only):
            if mod.filename not in selected:
                continue
            try:
                dest = os.path.join(merged_mods_dir, mod.filename)
                safe_copy(mod.file_path, dest)
                copied_client += 1
            except Exception as exc:
                errors.append(f"Client mod {mod.filename}: {exc}")
                log.error("Failed to copy %s: %s", mod.filename, exc)
            self.after(
                0,
                lambda v=len(comp.server_mods) + j + 1: self._merge_progress.configure(
                    value=v
                ),
            )
            self.after(
                0,
                lambda n=mod.name: self._merge_status.configure(
                    text=f"Copying client mod: {n}"
                ),
            )

        # Write manifest
        manifest_path = os.path.join(self._merge_output, "merge_manifest.txt")
        self._write_manifest(manifest_path, copied_server, copied_client, errors)

        # Write comparison report automatically
        report_path = os.path.join(self._merge_output, "comparison_report.txt")
        self._write_auto_report(report_path)

        # Write log copy
        log_dest = os.path.join(self._merge_output, "creation_log.txt")
        try:
            shutil.copy2(LOG_FILE, log_dest)
        except Exception:
            pass

        self.after(
            0,
            lambda: self._show_complete(copied_server, copied_client, errors),
        )

    def _write_manifest(
        self, path: str, server_count: int, client_count: int, errors: list[str],
    ) -> None:
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write("=" * 60 + "\n")
                f.write("Merge Manifest\n")
                f.write(f"Created: {datetime.datetime.now().isoformat()}\n")
                f.write("=" * 60 + "\n\n")
                f.write(f"Server mods copied: {server_count}\n")
                f.write(f"Client mods added:  {client_count}\n")
                f.write(f"Total mods:         {server_count + client_count}\n\n")

                f.write("--- Server Mods ---\n")
                for m in self.comparison.server_mods:
                    f.write(f"  {m.filename}\n")

                f.write("\n--- Added Client Mods ---\n")
                for m in self.comparison.client_only:
                    if m.filename in self._merge_selected:
                        f.write(f"  {m.filename}\n")

                if errors:
                    f.write("\n--- Errors ---\n")
                    for e in errors:
                        f.write(f"  {e}\n")
        except Exception as exc:
            log.error("Failed to write manifest: %s", exc)

    def _write_auto_report(self, path: str) -> None:
        comp = self.comparison
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write("=" * 60 + "\n")
                f.write("Comparison Report\n")
                f.write(f"Generated: {datetime.datetime.now().isoformat()}\n")
                f.write("=" * 60 + "\n\n")
                f.write(f"Server mods: {len(comp.server_mods)}\n")
                f.write(f"Client mods: {len(comp.client_mods)}\n")
                f.write(f"Common: {len(comp.common)}\n")
                f.write(f"Client-only: {len(comp.client_only)}\n")
        except Exception:
            pass

    # ---- Completion screen -----------------------------------------------

    def _show_complete(
        self, server_count: int, client_count: int, errors: list[str],
    ) -> None:
        page = self._make_page()

        if errors:
            ttk.Label(
                page, text="Merge Completed with Warnings", style="Header.TLabel",
            ).pack(pady=(40, 10))
        else:
            ttk.Label(
                page, text="Merge Completed Successfully!", style="Header.TLabel",
            ).pack(pady=(40, 10))

        stats_frame = tk.Frame(page, bg=self.CARD_BG, padx=20, pady=15)
        stats_frame.pack(pady=15, fill="x")
        stats = [
            f"Server pack mods copied:   {server_count}",
            f"Client mods added:         {client_count}",
            f"Total mods:                {server_count + client_count}",
            f"Output location:           {self._merge_output}",
        ]
        for s in stats:
            ttk.Label(stats_frame, text=s, style="Card.TLabel").pack(
                anchor="w", pady=2
            )

        if errors:
            err_frame = tk.Frame(page, bg=self.CARD_BG, padx=20, pady=10)
            err_frame.pack(pady=5, fill="x")
            ttk.Label(
                err_frame,
                text=f"Warnings ({len(errors)}):",
                style="CardHeader.TLabel",
            ).pack(anchor="w")
            for e in errors[:10]:
                ttk.Label(err_frame, text=f"  - {e}", style="Card.TLabel").pack(
                    anchor="w"
                )

        btn_frame = tk.Frame(page, bg=self.BG)
        btn_frame.pack(pady=20)
        ttk.Button(
            btn_frame, text="Open Output Folder", style="Accent.TButton",
            command=lambda: os.startfile(self._merge_output),
        ).pack(side="left", padx=5)
        ttk.Button(
            btn_frame, text="Start Over", style="Secondary.TButton",
            command=self._reset,
        ).pack(side="left", padx=5)
        ttk.Button(
            btn_frame, text="Exit", style="Secondary.TButton",
            command=self.destroy,
        ).pack(side="left", padx=5)

    def _reset(self) -> None:
        self.server_path = None
        self.client_path = None
        self.comparison = None
        self.check_vars.clear()
        self._show_welcome()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    log.info("Application started")
    app = App()
    app.mainloop()
    log.info("Application closed")


if __name__ == "__main__":
    main()
