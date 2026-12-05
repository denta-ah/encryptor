#!/usr/bin/env python3
"""Encrypt/Decrypt GUI (Tkinter) - AES-256-GCM.

Format file sama dengan skrip Node "encrypt-recursive.js" / "decrypt-recursive.js":
  "ENC1" | salt (16) | iv (12) | tag (16) | ciphertext
  kunci = PBKDF2-HMAC-SHA256(password, salt, 200000 iterasi, 32 byte)
Jadi file .enc dari skrip lama bisa dibuka di sini, dan sebaliknya.

Pasang dulu:  pip install cryptography
"""

import hashlib
import os
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

try:
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
except ImportError:
    raise SystemExit("Pustaka 'cryptography' belum terpasang. Jalankan:  pip install cryptography")

ITER = 200_000
MAGIC = b"ENC1"
HEADER = 48  # 4 + 16 + 12 + 16
CHUNK = 1024 * 1024
SELF_NAMES = {"encrypt-recursive.js", "decrypt-recursive.js", "encryptall.bat", "decryptall.bat",
              Path(__file__).name.lower()}


class Cancelled(Exception):
    pass


class BadPassword(Exception):
    pass


# ---------------------------------------------------------------------------
# Enkripsi / dekripsi (streaming, aman untuk file besar)
# ---------------------------------------------------------------------------
def derive_key(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITER, 32)


def encrypt_file(src, dst, password, cancel, on_bytes):
    salt, iv = os.urandom(16), os.urandom(12)
    encryptor = Cipher(algorithms.AES(derive_key(password, salt)), modes.GCM(iv)).encryptor()
    tmp = dst.with_name(dst.name + ".part")
    try:
        with open(src, "rb") as source, open(tmp, "wb") as out:
            out.write(MAGIC + salt + iv + b"\0" * 16)  # tag diisi setelah selesai
            while chunk := source.read(CHUNK):
                if cancel.is_set():
                    raise Cancelled()
                out.write(encryptor.update(chunk))
                on_bytes(len(chunk))
            encryptor.finalize()
            out.seek(32)
            out.write(encryptor.tag)
        os.replace(tmp, dst)
    finally:
        tmp.unlink(missing_ok=True)


def decrypt_file(src, dst, password, cancel, on_bytes):
    tmp = dst.with_name(dst.name + ".part")
    try:
        with open(src, "rb") as source:
            header = source.read(HEADER)
            if len(header) < HEADER or header[:4] != MAGIC:
                raise ValueError("Bukan file terenkripsi yang valid")
            salt, iv, tag = header[4:20], header[20:32], header[32:48]
            decryptor = Cipher(algorithms.AES(derive_key(password, salt)), modes.GCM(iv, tag)).decryptor()
            with open(tmp, "wb") as out:
                while chunk := source.read(CHUNK):
                    if cancel.is_set():
                        raise Cancelled()
                    out.write(decryptor.update(chunk))
                    on_bytes(len(chunk))
                try:
                    decryptor.finalize()
                except InvalidTag:
                    raise BadPassword("Password salah atau file rusak") from None
        os.replace(tmp, dst)  # hasil baru dipakai setelah lolos verifikasi
    finally:
        tmp.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Menyusun daftar pekerjaan
# ---------------------------------------------------------------------------
def is_skipped(path, encrypt):
    name = path.name.lower()
    if encrypt:
        return path.suffix.lower() == ".enc" or name in SELF_NAMES or name.endswith(".part")
    return path.suffix.lower() != ".enc"


def collect_jobs(targets, encrypt, dest_root, skipped):
    """targets: daftar Path file/folder. Hasil: daftar (sumber, tujuan).

    dest_root None = hasil di samping file asli; selain itu = folder tujuan
    dengan struktur folder sumber dipertahankan.
    """
    seen, used, jobs = set(), set(), []

    def add(path, base):
        key = os.path.normcase(os.path.abspath(path))
        if key in seen:
            return
        seen.add(key)
        if is_skipped(path, encrypt):
            skipped.append(path)
            return
        name = path.name + ".enc" if encrypt else path.name[:-4]
        if dest_root is None:
            dst = path.with_name(name)
        else:
            dst = dest_root / path.parent.relative_to(base) / name
        # Dua sumber berbeda ke satu tujuan: beri nomor agar tidak saling timpa
        counter, final = 2, dst
        while os.path.normcase(str(final)) in used:
            stem = dst.name[:-4] if encrypt else dst.name
            ext = ".enc" if encrypt else ""
            final = dst.with_name(f"{Path(stem).stem} ({counter}){Path(stem).suffix}{ext}")
            counter += 1
        used.add(os.path.normcase(str(final)))
        jobs.append((path, final))

    for target in targets:
        if target.is_symlink():
            skipped.append(target)
        elif target.is_dir():
            for folder, _dirs, files in os.walk(target):
                for file in sorted(files):
                    path = Path(folder, file)
                    if path.is_file() and not path.is_symlink():
                        add(path, target.parent)
        elif target.is_file():
            add(target, target.parent)
    return jobs


def human(size):
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024


# ---------------------------------------------------------------------------
# Tampilan
# ---------------------------------------------------------------------------
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Encrypt / Decrypt GUI")
        self.geometry("820x700")
        self.minsize(720, 620)

        self.events = queue.Queue()
        self.cancel = threading.Event()
        self.busy = False
        self.targets = []  # Path

        self.mode_var = tk.StringVar(value="encrypt")
        self.where_var = tk.StringVar(value="same")
        self.folder_var = tk.StringVar()
        self.delete_var = tk.BooleanVar(value=False)
        self.exists_var = tk.StringVar(value="Timpa")
        self.pw_var = tk.StringVar()
        self.pw2_var = tk.StringVar()
        self.show_var = tk.BooleanVar(value=False)
        self.status_var = tk.StringVar(value="Siap.")

        self.build_ui()
        self.on_mode()
        self.on_where()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(100, self.poll_events)

    def build_ui(self):
        root = ttk.Frame(self, padding=12)
        root.pack(fill="both", expand=True)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(2, weight=2)
        root.rowconfigure(9, weight=1)

        mode = ttk.Frame(root)
        mode.grid(row=0, column=0, sticky="w", pady=(0, 8))
        ttk.Label(mode, text="Mode:").pack(side="left")
        ttk.Radiobutton(mode, text="Enkripsi", value="encrypt", variable=self.mode_var,
                        command=self.on_mode).pack(side="left", padx=(8, 12))
        ttk.Radiobutton(mode, text="Dekripsi", value="decrypt", variable=self.mode_var,
                        command=self.on_mode).pack(side="left")

        pick = ttk.Frame(root)
        pick.grid(row=1, column=0, sticky="ew")
        self.add_files_button = ttk.Button(pick, text="Tambah File...", command=self.add_files)
        self.add_folder_button = ttk.Button(pick, text="Tambah Folder...", command=self.add_folder)
        self.remove_button = ttk.Button(pick, text="Hapus Terpilih", command=self.remove_selected)
        self.clear_button = ttk.Button(pick, text="Kosongkan", command=self.clear_targets)
        self.add_files_button.pack(side="left", padx=(0, 8))
        self.add_folder_button.pack(side="left")
        self.clear_button.pack(side="right")
        self.remove_button.pack(side="right", padx=8)

        table = ttk.Frame(root)
        table.grid(row=2, column=0, sticky="nsew", pady=8)
        table.columnconfigure(0, weight=1)
        table.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(table, columns=("kind", "path"), show="headings", selectmode="extended")
        self.tree.heading("kind", text="Jenis")
        self.tree.heading("path", text="Lokasi")
        self.tree.column("kind", width=70, stretch=False)
        self.tree.column("path", width=600)
        scroll = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")

        out = ttk.LabelFrame(root, text="Lokasi hasil", padding=8)
        out.grid(row=3, column=0, sticky="ew")
        out.columnconfigure(1, weight=1)
        ttk.Radiobutton(out, text="Di tempat file asli berada", value="same", variable=self.where_var,
                        command=self.on_where).grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Radiobutton(out, text="Folder lain:", value="custom", variable=self.where_var,
                        command=self.on_where).grid(row=1, column=0, sticky="w", pady=(4, 0))
        self.folder_entry = ttk.Entry(out, textvariable=self.folder_var)
        self.folder_entry.grid(row=1, column=1, sticky="ew", padx=8, pady=(4, 0))
        self.folder_button = ttk.Button(out, text="Pilih...", command=self.choose_folder)
        self.folder_button.grid(row=1, column=2, pady=(4, 0))

        opts = ttk.Frame(root)
        opts.grid(row=4, column=0, sticky="ew", pady=8)
        self.delete_check = ttk.Checkbutton(opts, variable=self.delete_var)
        self.delete_check.pack(side="left")
        ttk.Label(opts, text="Jika hasil sudah ada:").pack(side="left", padx=(24, 6))
        ttk.Combobox(opts, textvariable=self.exists_var, values=["Timpa", "Lewati"],
                     state="readonly", width=8).pack(side="left")

        pw = ttk.Frame(root)
        pw.grid(row=5, column=0, sticky="ew")
        pw.columnconfigure(1, weight=1)
        ttk.Label(pw, text="Password:").grid(row=0, column=0, sticky="w")
        self.pw_entry = ttk.Entry(pw, textvariable=self.pw_var, show="*")
        self.pw_entry.grid(row=0, column=1, sticky="ew", padx=8)
        self.pw2_label = ttk.Label(pw, text="Ulangi password:")
        self.pw2_entry = ttk.Entry(pw, textvariable=self.pw2_var, show="*")
        self.pw2_label.grid(row=1, column=0, sticky="w", pady=(6, 0))
        self.pw2_entry.grid(row=1, column=1, sticky="ew", padx=8, pady=(6, 0))
        ttk.Checkbutton(pw, text="Tampilkan password", variable=self.show_var,
                        command=self.on_show).grid(row=0, column=2, sticky="w")

        buttons = ttk.Frame(root)
        buttons.grid(row=6, column=0, sticky="ew", pady=8)
        self.start_button = ttk.Button(buttons, command=self.start)
        self.stop_button = ttk.Button(buttons, text="Stop", command=self.stop, state="disabled")
        self.start_button.pack(side="left", padx=(0, 8))
        self.stop_button.pack(side="left")

        self.progress = ttk.Progressbar(root, maximum=100)
        self.progress.grid(row=7, column=0, sticky="ew")
        ttk.Label(root, textvariable=self.status_var).grid(row=8, column=0, sticky="w", pady=(4, 6))

        log_frame = ttk.Frame(root)
        log_frame.grid(row=9, column=0, sticky="nsew")
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        self.log_box = tk.Text(log_frame, height=7, wrap="word", state="disabled")
        log_scroll = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_box.yview)
        self.log_box.configure(yscrollcommand=log_scroll.set)
        self.log_box.grid(row=0, column=0, sticky="nsew")
        log_scroll.grid(row=0, column=1, sticky="ns")

    # ----- pengaturan tampilan
    @property
    def encrypting(self):
        return self.mode_var.get() == "encrypt"

    def on_mode(self):
        if self.encrypting:
            self.start_button.configure(text="Mulai Enkripsi")
            self.delete_check.configure(text="Hapus file asli setelah dienkripsi")
            self.pw2_label.grid()
            self.pw2_entry.grid()
        else:
            self.start_button.configure(text="Mulai Dekripsi")
            self.delete_check.configure(text="Hapus file .enc setelah didekripsi")
            self.pw2_label.grid_remove()
            self.pw2_entry.grid_remove()
        self.delete_var.set(False)

    def on_where(self):
        state = "normal" if self.where_var.get() == "custom" else "disabled"
        self.folder_entry.configure(state=state)
        self.folder_button.configure(state=state)

    def on_show(self):
        char = "" if self.show_var.get() else "*"
        self.pw_entry.configure(show=char)
        self.pw2_entry.configure(show=char)

    # ----- daftar target
    def add_target(self, path):
        path = Path(path)
        if path in self.targets:
            return
        self.targets.append(path)
        self.tree.insert("", "end", iid=str(path),
                         values=("Folder" if path.is_dir() else "File", str(path)))

    def add_files(self):
        types = [("File .enc", "*.enc"), ("Semua file", "*.*")] if not self.encrypting else [("Semua file", "*.*")]
        for name in filedialog.askopenfilenames(title="Pilih satu atau beberapa file", filetypes=types):
            self.add_target(name)

    def add_folder(self):
        folder = filedialog.askdirectory(title="Pilih folder (termasuk isi sub-foldernya)")
        if folder:
            self.add_target(folder)

    def remove_selected(self):
        for row in self.tree.selection():
            path = Path(row)
            if path in self.targets:
                self.targets.remove(path)
            self.tree.delete(row)

    def clear_targets(self):
        self.targets.clear()
        self.tree.delete(*self.tree.get_children())

    def choose_folder(self):
        folder = filedialog.askdirectory(title="Pilih folder tujuan")
        if folder:
            self.folder_var.set(folder)

    # ----- komunikasi thread -> GUI
    def emit(self, kind, *data):
        self.events.put((kind, data))

    def log(self, message):
        self.emit("log", message)

    def poll_events(self):
        try:
            for _ in range(300):
                kind, data = self.events.get_nowait()
                if kind == "log":
                    self.log_box.configure(state="normal")
                    self.log_box.insert("end", data[0] + "\n")
                    self.log_box.see("end")
                    self.log_box.configure(state="disabled")
                elif kind == "progress":
                    self.progress["value"] = data[0]
                    self.status_var.set(data[1])
                elif kind == "done":
                    self.set_busy(False)
                    self.status_var.set(data[0])
        except queue.Empty:
            pass
        self.after(100, self.poll_events)

    def set_busy(self, busy):
        self.busy = busy
        state = "disabled" if busy else "normal"
        for widget in (self.add_files_button, self.add_folder_button, self.remove_button,
                       self.clear_button, self.start_button):
            widget.configure(state=state)
        self.stop_button.configure(state="normal" if busy else "disabled")

    # ----- proses
    def start(self):
        if self.busy:
            return
        if not self.targets:
            messagebox.showinfo("Info", "Tambahkan file atau folder terlebih dahulu.")
            return
        password = self.pw_var.get()
        if not password:
            messagebox.showerror("Password", "Password tidak boleh kosong.")
            return
        if self.encrypting:
            if password != self.pw2_var.get():
                messagebox.showerror("Password", "Kedua password tidak sama.")
                return
            if len(password) < 8 and not messagebox.askyesno(
                    "Password pendek", "Password kurang dari 8 karakter dan mudah ditebak. Tetap lanjut?"):
                return
        dest_root = None
        if self.where_var.get() == "custom":
            folder = self.folder_var.get().strip()
            if not folder:
                messagebox.showerror("Lokasi hasil", "Pilih folder tujuan.")
                return
            dest_root = Path(folder)
        delete = self.delete_var.get()
        if delete and not messagebox.askyesno(
                "Konfirmasi hapus",
                "File asli akan DIHAPUS PERMANEN setelah berhasil diproses.\n"
                + ("Jika password Anda hilang, datanya tidak bisa dipulihkan.\n" if self.encrypting else "")
                + "\nLanjutkan?"):
            return

        self.cancel.clear()
        self.set_busy(True)
        self.progress["value"] = 0
        self.status_var.set("Menyiapkan...")
        args = (list(self.targets), self.encrypting, dest_root, delete,
                self.exists_var.get() == "Lewati", password)
        threading.Thread(target=self.worker, args=args, daemon=True).start()

    def worker(self, targets, encrypting, dest_root, delete, skip_existing, password):
        verb, past = ("Enkripsi", "Dienkripsi") if encrypting else ("Dekripsi", "Didekripsi")
        skipped = []
        try:
            jobs = collect_jobs(targets, encrypting, dest_root, skipped)
        except OSError as error:
            self.log(f"Gagal membaca daftar file: {error}")
            self.emit("done", "Gagal.")
            return
        for path in skipped:
            self.log(f"Dilewati: {path}")
        if not jobs:
            self.emit("done", "Tidak ada file yang bisa diproses.")
            return

        sizes = []
        for src, _ in jobs:
            try:
                sizes.append(src.stat().st_size)
            except OSError:
                sizes.append(0)
        total = max(sum(sizes), 1)
        state = {"done": 0, "name": "", "index": 0}

        def on_bytes(count):
            state["done"] += count
            self.emit("progress", min(state["done"] * 100 / total, 100),
                      f"[{state['index']}/{len(jobs)}] {state['name']}  ({human(state['done'])} / {human(total)})")

        ok = failed = existing = 0
        self.log(f"{verb}: {len(jobs)} file.")
        for index, ((src, dst), size) in enumerate(zip(jobs, sizes), 1):
            if self.cancel.is_set():
                break
            state.update(name=src.name, index=index)
            on_bytes(0)
            try:
                if skip_existing and dst.exists():
                    existing += 1
                    state["done"] += size
                    self.log(f"Dilewati (hasil sudah ada): {dst}")
                    continue
                dst.parent.mkdir(parents=True, exist_ok=True)
                if os.path.normcase(os.path.abspath(src)) == os.path.normcase(os.path.abspath(dst)):
                    raise ValueError("sumber dan tujuan sama")
                (encrypt_file if encrypting else decrypt_file)(src, dst, password, self.cancel, on_bytes)
                note = ""
                if delete:
                    src.unlink()
                    note = " (asli dihapus)" if encrypting else " (.enc dihapus)"
                ok += 1
                self.log(f"{past}: {dst}{note}")
            except Cancelled:
                break
            except BadPassword as error:
                failed += 1
                self.log(f"GAGAL {src}: {error}")
            except Exception as error:
                failed += 1
                self.log(f"GAGAL {src}: {error}")

        parts = [f"{ok} berhasil"]
        if failed:
            parts.append(f"{failed} gagal")
        if existing:
            parts.append(f"{existing} dilewati")
        if skipped:
            parts.append(f"{len(skipped)} diabaikan")
        if self.cancel.is_set():
            self.emit("done", "Dihentikan. " + ", ".join(parts) + ".")
        else:
            self.emit("progress", 100, "")
            self.emit("done", "Selesai: " + ", ".join(parts) + ".")

    def stop(self):
        self.cancel.set()
        self.stop_button.configure(state="disabled")
        self.status_var.set("Menghentikan...")

    def on_close(self):
        if self.busy and not messagebox.askokcancel("Keluar", "Proses masih berjalan. Tetap keluar?"):
            return
        self.cancel.set()
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
