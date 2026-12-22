#!/usr/bin/env python3
"""NETSORA AI Windows desktop launcher for the local network Agent."""
from __future__ import annotations
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox
from urllib.request import urlopen
import webbrowser

DASHBOARD = "https://alifathalrahman38.github.io/NETSORA-AI/"
HEALTH = "http://127.0.0.1:8765/health"
BG = "#061326"
PANEL = "#0a203b"
EDGE = "#17456d"
CYAN = "#25bfff"
GREEN = "#21d99a"
TEXT = "#eaf5ff"
MUTED = "#91abc6"

class NetsoraDesktop:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("NETSORA AI | Smart Network Management")
        self.root.geometry("900x620")
        self.root.minsize(760, 520)
        self.root.configure(bg=BG)
        self.agent = None
        self.closing = False
        self._build()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.refresh_status()

    def _label(self, parent, text, size=11, color=TEXT, bold=False):
        return tk.Label(parent, text=text, bg=parent.cget("bg"), fg=color,
                        font=("Segoe UI", size, "bold" if bold else "normal"))

    def _build(self):
        top = tk.Frame(self.root, bg="#071a32", height=82, highlightbackground=EDGE, highlightthickness=1)
        top.pack(fill="x", padx=16, pady=(16, 12))
        top.pack_propagate(False)
        mark = tk.Label(top, text="N", bg="#075b99", fg="white", font=("Segoe UI", 27, "bold"), width=3)
        mark.pack(side="left", padx=16, pady=12)
        title = tk.Frame(top, bg=top.cget("bg")); title.pack(side="left", pady=13)
        self._label(title, "NETSORA AI", 22, TEXT, True).pack(anchor="w")
        self._label(title, "SMART NETWORK MANAGEMENT", 9, MUTED).pack(anchor="w")
        self.status = tk.Label(top, text="● جارٍ التحقق من المحرك", bg=top.cget("bg"), fg="#ffc45e",
                               font=("Segoe UI", 11, "bold"))
        self.status.pack(side="right", padx=22)

        intro = tk.Frame(self.root, bg=BG); intro.pack(fill="x", padx=22, pady=(8, 12))
        self._label(intro, "مركز عمليات الشبكة", 20, TEXT, True).pack(anchor="e")
        self._label(intro, "إدارة ومراقبة الشبكة من لوحة NETSORA AI الموحدة", 10, MUTED).pack(anchor="e", pady=(5,0))

        cards = tk.Frame(self.root, bg=BG); cards.pack(fill="x", padx=16, pady=8)
        self.agent_card = self._card(cards, "محرك الاكتشاف", "NETSORA Local Agent", "يفحص الشبكة المحلية ويجمع بيانات الأجهزة")
        self.agent_card.pack(side="left", fill="both", expand=True, padx=6)
        self.map_card = self._card(cards, "لوحة التحكم", "خريطة الشبكة والأجهزة", "الأصول والتحليلات والتنبيهات")
        self.map_card.pack(side="left", fill="both", expand=True, padx=6)
        self.security_card = self._card(cards, "الاتصال الآمن", "Localhost فقط", "لا يتم فتح منفذ للإنترنت")
        self.security_card.pack(side="left", fill="both", expand=True, padx=6)

        actions = tk.Frame(self.root, bg=PANEL, highlightbackground=EDGE, highlightthickness=1)
        actions.pack(fill="x", padx=22, pady=16)
        self._label(actions, "البدء السريع", 14, TEXT, True).pack(anchor="e", padx=18, pady=(16,8))
        row = tk.Frame(actions, bg=PANEL); row.pack(fill="x", padx=16, pady=(0,16))
        self._button(row, "تشغيل محرك الشبكة", self.start_agent, GREEN, "#04251f").pack(side="right", padx=5)
        self._button(row, "فتح لوحة التحكم", self.open_dashboard, CYAN, "#05243a").pack(side="right", padx=5)
        self._button(row, "تحديث الحالة", self.refresh_status, "#183b5d", TEXT).pack(side="right", padx=5)

        foot = tk.Frame(self.root, bg=BG); foot.pack(fill="x", padx=24, pady=8)
        self._label(foot, "NETSORA AI  •  Windows Desktop", 9, MUTED).pack(side="left")
        self._label(foot, "المحرك يعمل على هذا الكمبيوتر فقط", 9, MUTED).pack(side="right")

    def _card(self, parent, heading, value, note):
        frame = tk.Frame(parent, bg=PANEL, highlightbackground=EDGE, highlightthickness=1, padx=15, pady=16)
        self._label(frame, heading, 10, MUTED).pack(anchor="e")
        self._label(frame, value, 14, TEXT, True).pack(anchor="e", pady=(10,5))
        self._label(frame, note, 9, MUTED).pack(anchor="e")
        return frame

    def _button(self, parent, text, command, bg, fg):
        return tk.Button(parent, text=text, command=command, bg=bg, fg=fg, activebackground=bg,
                         activeforeground=fg, relief="flat", bd=0, padx=17, pady=11,
                         font=("Segoe UI", 10, "bold"), cursor="hand2")

    def _agent_path(self):
        base = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
        return base / "NETSORA-Agent.exe"

    def start_agent(self):
        if self._healthy():
            self.refresh_status()
            return
        exe = self._agent_path()
        if not exe.exists():
            messagebox.showerror("NETSORA AI", "لم يتم العثور على NETSORA-Agent.exe. فك ضغط الحزمة كاملة ثم أعد المحاولة.")
            return
        try:
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            self.agent = subprocess.Popen([str(exe)], cwd=str(exe.parent), creationflags=flags,
                                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.status.config(text="● جارٍ تشغيل المحرك", fg="#ffc45e")
            self._poll_agent_start(0)
        except OSError as exc:
            messagebox.showerror("NETSORA AI", f"تعذر تشغيل المحرك: {exc}")

    def _poll_agent_start(self, attempt: int):
        """Wait for the packaged Agent to finish starting before declaring failure."""
        if self.closing:
            return
        if self._healthy():
            self.status.config(text="● المحرك متصل", fg=GREEN)
            return
        if self.agent is not None and self.agent.poll() is not None:
            self.status.config(text="● تعذر تشغيل المحرك", fg="#ff7185")
            messagebox.showerror(
                "NETSORA AI",
                "توقف محرك الشبكة أثناء بدء التشغيل. أعد تنزيل حزمة Windows كاملة "
                "وافحص سجل Windows إذا تكررت المشكلة."
            )
            return
        if attempt >= 30:
            self.status.config(text="● لم يستجب المحرك", fg="#ff7185")
            messagebox.showwarning(
                "NETSORA AI",
                "لم يظهر رد من المحرك خلال 15 ثانية. تحقق من أن المنفذ المحلي "
                "8765 غير مستخدم، ثم اضغط تحديث الحالة."
            )
            return
        self.root.after(500, lambda: self._poll_agent_start(attempt + 1))

    def _healthy(self):
        try:
            with urlopen(HEALTH, timeout=1.2) as response:
                data = json.loads(response.read().decode("utf-8"))
                return response.status == 200 and data.get("status") == "ready"
        except Exception:
            return False

    def refresh_status(self):
        def check():
            ok = self._healthy()
            if not self.closing:
                self.root.after(0, lambda: self.status.config(
                    text="● المحرك متصل" if ok else "● المحرك غير متصل",
                    fg=GREEN if ok else "#ffb454"))
        threading.Thread(target=check, daemon=True).start()

    def open_dashboard(self):
        webbrowser.open(DASHBOARD)

    def close(self):
        self.closing = True
        # Do not terminate an Agent that may have been started separately.
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    NetsoraDesktop(root)
    root.mainloop()
