"""
TCP / UDP 网络通信 GUI 应用
- Server 标签页: 启动服务器、查看日志与在线客户端
- Client 标签页: 连接服务器、收发消息
- UDP 标签页: 对等通信演示
"""

import socket
import threading
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import queue

from server import TCPServer
from client import TCPClient


# ──────────────────────────────────────────
# 配色方案
# ──────────────────────────────────────────
COLORS = {
    "bg": "#1e1e2e",
    "fg": "#cdd6f4",
    "input_bg": "#313244",
    "input_fg": "#cdd6f4",
    "accent": "#89b4fa",
    "accent2": "#a6e3a1",
    "danger": "#f38ba8",
    "warning": "#fab387",
    "border": "#45475a",
    "log_bg": "#181825",
    "list_bg": "#181825",
    "btn_bg": "#45475a",
    "btn_fg": "#cdd6f4",
    "btn_active_bg": "#585b70",
    "tab_bg": "#1e1e2e",
    "tab_active": "#313244",
}


def apply_theme(root):
    """应用深色主题"""
    style = ttk.Style(root)
    style.theme_use("clam")

    style.configure("TNotebook", background=COLORS["bg"], borderwidth=0)
    style.configure("TNotebook.Tab",
                    background=COLORS["tab_bg"],
                    foreground=COLORS["fg"],
                    padding=[18, 8],
                    borderwidth=0)
    style.map("TNotebook.Tab",
              background=[("selected", COLORS["tab_active"])],
              foreground=[("selected", COLORS["accent"])])

    style.configure("TFrame", background=COLORS["bg"])
    style.configure("TLabelframe", background=COLORS["bg"],
                    foreground=COLORS["fg"], borderwidth=1)
    style.configure("TLabelframe.Label", background=COLORS["bg"],
                    foreground=COLORS["accent"])

    root.configure(bg=COLORS["bg"])


# ──────────────────────────────────────────
# Server Tab
# ──────────────────────────────────────────
class ServerTab(tk.Frame):
    """服务端控制面板"""

    def __init__(self, parent):
        super().__init__(parent, bg=COLORS["bg"])
        self._server = TCPServer()
        self._message_queue = queue.Queue()

        # 绑定回调
        self._server.on_log = self._on_log
        self._server.on_client_joined = self._on_client_event
        self._server.on_client_left = self._on_client_event
        self._server.on_message = self._on_client_message
        self._server.on_server_started = self._on_started
        self._server.on_server_stopped = self._on_stopped
        self._server.on_client_list_changed = self._on_client_list_changed

        self._build_ui()
        self._poll_queue()

    def _build_ui(self):
        # ── 顶部：配置区 ──
        config_frame = tk.Frame(self, bg=COLORS["bg"])
        config_frame.pack(fill=tk.X, padx=10, pady=(10, 5))

        tk.Label(config_frame, text="主机:", bg=COLORS["bg"], fg=COLORS["fg"],
                 font=("Microsoft YaHei", 10)).pack(side=tk.LEFT)
        self._host_var = tk.StringVar(value="0.0.0.0")
        self._host_entry = tk.Entry(config_frame, textvariable=self._host_var,
                                    width=14, bg=COLORS["input_bg"],
                                    fg=COLORS["input_fg"],
                                    insertbackground=COLORS["fg"],
                                    relief=tk.FLAT, font=("Consolas", 10))
        self._host_entry.pack(side=tk.LEFT, padx=(4, 12))

        tk.Label(config_frame, text="端口:", bg=COLORS["bg"], fg=COLORS["fg"],
                 font=("Microsoft YaHei", 10)).pack(side=tk.LEFT)
        self._port_var = tk.StringVar(value="8888")
        vcmd = (self.register(lambda p: p == "" or p.isdigit()), "%P")
        self._port_entry = tk.Entry(config_frame, textvariable=self._port_var,
                                    width=8, bg=COLORS["input_bg"],
                                    fg=COLORS["input_fg"],
                                    insertbackground=COLORS["fg"],
                                    relief=tk.FLAT, font=("Consolas", 10),
                                    validate="key", validatecommand=vcmd)
        self._port_entry.pack(side=tk.LEFT, padx=(4, 12))

        self._start_btn = tk.Button(config_frame, text="▶ 启动服务器",
                                    command=self._toggle_server,
                                    bg=COLORS["accent2"], fg="#1e1e2e",
                                    activebackground=COLORS["accent2"],
                                    relief=tk.FLAT, padx=14, pady=3,
                                    font=("Microsoft YaHei", 10, "bold"),
                                    cursor="hand2")
        self._start_btn.pack(side=tk.LEFT, padx=(4, 10))

        self._status_label = tk.Label(config_frame, text="● 已停止",
                                      bg=COLORS["bg"], fg=COLORS["danger"],
                                      font=("Microsoft YaHei", 10))
        self._status_label.pack(side=tk.LEFT)

        # ── 主内容：左右分栏 ──
        main_paned = tk.PanedWindow(self, orient=tk.HORIZONTAL,
                                    bg=COLORS["border"], sashwidth=3)
        main_paned.pack(fill=tk.BOTH, expand=True, padx=10, pady=(5, 10))

        # 左侧：日志
        log_frame = tk.LabelFrame(main_paned, text=" 服务器日志 ",
                                  bg=COLORS["bg"], fg=COLORS["accent"],
                                  font=("Microsoft YaHei", 10))
        self._log_area = scrolledtext.ScrolledText(
            log_frame, wrap=tk.WORD, state=tk.DISABLED,
            bg=COLORS["log_bg"], fg=COLORS["fg"],
            insertbackground=COLORS["fg"],
            relief=tk.FLAT, font=("Consolas", 9),
            selectbackground=COLORS["accent"])
        self._log_area.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)
        main_paned.add(log_frame, width=400)

        # 配置日志颜色标签
        self._log_area.tag_configure("info", foreground=COLORS["fg"])
        self._log_area.tag_configure("success", foreground=COLORS["accent2"])
        self._log_area.tag_configure("error", foreground=COLORS["danger"])
        self._log_area.tag_configure("join", foreground=COLORS["accent"])
        self._log_area.tag_configure("leave", foreground=COLORS["warning"])
        self._log_area.tag_configure("message", foreground="#cba6f7")

        # 右侧：在线客户端列表
        client_frame = tk.LabelFrame(main_paned, text=" 在线客户端 ",
                                     bg=COLORS["bg"], fg=COLORS["accent"],
                                     font=("Microsoft YaHei", 10))
        self._client_list = tk.Listbox(client_frame,
                                       bg=COLORS["list_bg"], fg=COLORS["fg"],
                                       selectbackground=COLORS["accent"],
                                       selectforeground="#1e1e2e",
                                       relief=tk.FLAT,
                                       font=("Consolas", 10))
        self._client_list.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)
        main_paned.add(client_frame, width=200)

    # ── 回调 ──

    def _on_log(self, msg: str):
        self._message_queue.put(("log", msg))

    def _on_client_event(self, addr: str, nickname: str):
        # 用 log 回调处理
        pass

    def _on_client_message(self, nickname: str, message: str):
        pass  # 日志已在回调中

    def _on_started(self, host, port):
        self._message_queue.put(("started", (host, port)))

    def _on_stopped(self):
        self._message_queue.put(("stopped", None))

    def _on_client_list_changed(self, client_list: list):
        self._message_queue.put(("client_list", client_list))

    def _poll_queue(self):
        """定时轮询消息队列，更新 UI（线程安全）"""
        try:
            while True:
                msg_type, data = self._message_queue.get_nowait()

                if msg_type == "log":
                    self._append_log(data)
                elif msg_type == "started":
                    host, port = data
                    self._status_label.config(text=f"● 运行中  {host}:{port}",
                                              fg=COLORS["accent2"])
                    self._start_btn.config(text="⏹ 停止服务器", bg=COLORS["danger"])
                    self._host_entry.config(state=tk.DISABLED)
                    self._port_entry.config(state=tk.DISABLED)
                elif msg_type == "stopped":
                    self._status_label.config(text="● 已停止", fg=COLORS["danger"])
                    self._start_btn.config(text="▶ 启动服务器",
                                           bg=COLORS["accent2"])
                    self._host_entry.config(state=tk.NORMAL)
                    self._port_entry.config(state=tk.NORMAL)
                    self._client_list.delete(0, tk.END)
                elif msg_type == "client_list":
                    self._client_list.delete(0, tk.END)
                    for c in data:
                        self._client_list.insert(tk.END,
                                                 f"  {c['nickname']}  ({c['addr']})")
        except queue.Empty:
            pass
        self.after(100, self._poll_queue)

    def _append_log(self, msg: str):
        """追加日志（自动滚到底部）"""
        self._log_area.config(state=tk.NORMAL)

        # 根据内容选择颜色标签
        if "✅" in msg or "启动" in msg:
            tag = "success"
        elif "❌" in msg or "失败" in msg:
            tag = "error"
        elif "🔗" in msg or "加入" in msg:
            tag = "join"
        elif "🔌" in msg or "断开" in msg or "离开" in msg:
            tag = "leave"
        elif "💬" in msg:
            tag = "message"
        else:
            tag = "info"

        self._log_area.insert(tk.END, msg + "\n", tag)
        self._log_area.see(tk.END)
        self._log_area.config(state=tk.DISABLED)

    def _toggle_server(self):
        """启动 / 停止服务器"""
        if self._server.is_running:
            self._server.stop()
        else:
            host = self._host_var.get().strip()
            try:
                port = int(self._port_var.get().strip())
            except ValueError:
                messagebox.showwarning("输入错误", "端口号必须是数字")
                return
            self._server.start(host, port)

    def cleanup(self):
        """清理资源"""
        if self._server.is_running:
            self._server.stop()


# ──────────────────────────────────────────
# Client Tab
# ──────────────────────────────────────────
class ClientTab(tk.Frame):
    """客户端聊天面板"""

    def __init__(self, parent):
        super().__init__(parent, bg=COLORS["bg"])
        self._client = TCPClient()
        self._message_queue = queue.Queue()

        # 绑定回调
        self._client.on_log = self._on_log
        self._client.on_connected = self._on_connected
        self._client.on_disconnected = self._on_disconnected
        self._client.on_message = self._on_msg
        self._client.on_user_joined = self._on_user_event
        self._client.on_user_left = self._on_user_event

        self._build_ui()
        self._poll_queue()

    def _build_ui(self):
        # ── 顶部：连接配置 ──
        config_frame = tk.Frame(self, bg=COLORS["bg"])
        config_frame.pack(fill=tk.X, padx=10, pady=(10, 5))

        # 昵称
        tk.Label(config_frame, text="昵称:", bg=COLORS["bg"], fg=COLORS["fg"],
                 font=("Microsoft YaHei", 10)).pack(side=tk.LEFT)
        self._nickname_var = tk.StringVar(value="User")
        self._nickname_entry = tk.Entry(config_frame,
                                        textvariable=self._nickname_var,
                                        width=10, bg=COLORS["input_bg"],
                                        fg=COLORS["input_fg"],
                                        insertbackground=COLORS["fg"],
                                        relief=tk.FLAT,
                                        font=("Microsoft YaHei", 10))
        self._nickname_entry.pack(side=tk.LEFT, padx=(4, 12))

        # 服务器地址
        tk.Label(config_frame, text="服务器:", bg=COLORS["bg"], fg=COLORS["fg"],
                 font=("Microsoft YaHei", 10)).pack(side=tk.LEFT)
        self._host_var = tk.StringVar(value="127.0.0.1")
        tk.Entry(config_frame, textvariable=self._host_var,
                 width=14, bg=COLORS["input_bg"], fg=COLORS["input_fg"],
                 insertbackground=COLORS["fg"],
                 relief=tk.FLAT, font=("Consolas", 10)).pack(
            side=tk.LEFT, padx=(4, 8))

        tk.Label(config_frame, text="端口:", bg=COLORS["bg"], fg=COLORS["fg"],
                 font=("Microsoft YaHei", 10)).pack(side=tk.LEFT)
        self._port_var = tk.StringVar(value="8888")
        vcmd = (self.register(lambda p: p == "" or p.isdigit()), "%P")
        tk.Entry(config_frame, textvariable=self._port_var,
                 width=8, bg=COLORS["input_bg"], fg=COLORS["input_fg"],
                 insertbackground=COLORS["fg"],
                 relief=tk.FLAT, font=("Consolas", 10),
                 validate="key", validatecommand=vcmd).pack(
            side=tk.LEFT, padx=(4, 12))

        # 连接按钮
        self._connect_btn = tk.Button(config_frame, text="🔗 连接",
                                      command=self._toggle_connect,
                                      bg=COLORS["accent"], fg="#1e1e2e",
                                      activebackground=COLORS["accent"],
                                      relief=tk.FLAT, padx=14, pady=3,
                                      font=("Microsoft YaHei", 10, "bold"),
                                      cursor="hand2")
        self._connect_btn.pack(side=tk.LEFT)

        self._conn_status = tk.Label(config_frame, text="● 未连接",
                                     bg=COLORS["bg"], fg=COLORS["danger"],
                                     font=("Microsoft YaHei", 10))
        self._conn_status.pack(side=tk.LEFT, padx=(10, 0))

        # ── 消息显示区 ──
        msg_frame = tk.LabelFrame(self, text=" 聊天消息 ",
                                  bg=COLORS["bg"], fg=COLORS["accent"],
                                  font=("Microsoft YaHei", 10))
        msg_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(5, 5))

        self._msg_area = scrolledtext.ScrolledText(
            msg_frame, wrap=tk.WORD, state=tk.DISABLED,
            bg=COLORS["log_bg"], fg=COLORS["fg"],
            insertbackground=COLORS["fg"],
            relief=tk.FLAT, font=("Consolas", 9),
            selectbackground=COLORS["accent"])
        self._msg_area.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

        # 颜色标签
        self._msg_area.tag_configure("me", foreground=COLORS["accent2"])
        self._msg_area.tag_configure("other", foreground="#cba6f7")
        self._msg_area.tag_configure("system", foreground=COLORS["warning"])
        self._msg_area.tag_configure("error", foreground=COLORS["danger"])
        self._msg_area.tag_configure("info", foreground=COLORS["fg"])
        self._msg_area.tag_configure("join", foreground=COLORS["accent"])
        self._msg_area.tag_configure("leave", foreground=COLORS["warning"])

        # ── 底部：消息输入 ──
        input_frame = tk.Frame(self, bg=COLORS["bg"])
        input_frame.pack(fill=tk.X, padx=10, pady=(0, 10))

        self._input_var = tk.StringVar()
        self._input_entry = tk.Entry(input_frame, textvariable=self._input_var,
                                     bg=COLORS["input_bg"],
                                     fg=COLORS["input_fg"],
                                     insertbackground=COLORS["fg"],
                                     relief=tk.FLAT,
                                     font=("Microsoft YaHei", 11))
        self._input_entry.pack(side=tk.LEFT, fill=tk.X, expand=True,
                               ipady=6, padx=(0, 8))
        self._input_entry.bind("<Return>", lambda e: self._send_message())

        self._send_btn = tk.Button(input_frame, text="发送 ✉",
                                   command=self._send_message,
                                   bg=COLORS["accent"], fg="#1e1e2e",
                                   activebackground=COLORS["accent"],
                                   relief=tk.FLAT, padx=20, pady=5,
                                   font=("Microsoft YaHei", 10, "bold"),
                                   cursor="hand2")
        self._send_btn.pack(side=tk.RIGHT)

    # ── 消息收发 ──

    def _send_message(self):
        text = self._input_var.get().strip()
        if not text:
            return
        if not self._client.is_connected:
            self._append_msg("⚠ 未连接到服务器，无法发送", "error")
            return

        if self._client.send(text):
            self._append_msg(f"我: {text}", "me")
            self._input_var.set("")

    def _toggle_connect(self):
        if self._client.is_connected:
            self._client.disconnect()
        else:
            host = self._host_var.get().strip()
            try:
                port = int(self._port_var.get().strip())
            except ValueError:
                messagebox.showwarning("输入错误", "端口号必须是数字")
                return
            nickname = self._nickname_var.get().strip()
            if not nickname:
                nickname = "Anonymous"
            self._client.connect(host, port, nickname)

    # ── 回调 ──

    def _on_log(self, msg: str):
        self._message_queue.put(("log", msg))

    def _on_connected(self):
        self._message_queue.put(("connected", None))

    def _on_disconnected(self):
        self._message_queue.put(("disconnected", None))

    def _on_msg(self, nickname: str, message: str):
        self._message_queue.put(("message", (nickname, message)))

    def _on_user_event(self, nickname: str):
        pass

    def _poll_queue(self):
        try:
            while True:
                msg_type, data = self._message_queue.get_nowait()

                if msg_type == "log":
                    self._append_msg(data, "info")
                elif msg_type == "connected":
                    self._conn_status.config(text="● 已连接", fg=COLORS["accent2"])
                    self._connect_btn.config(text="🔌 断开", bg=COLORS["danger"])
                    self._nickname_entry.config(state=tk.DISABLED)
                elif msg_type == "disconnected":
                    self._conn_status.config(text="● 未连接",
                                             fg=COLORS["danger"])
                    self._connect_btn.config(text="🔗 连接",
                                             bg=COLORS["accent"])
                    self._nickname_entry.config(state=tk.NORMAL)
                elif msg_type == "message":
                    nickname, message = data
                    if nickname != self._client.nickname:
                        self._append_msg(f"{nickname}: {message}", "other")
        except queue.Empty:
            pass
        self.after(100, self._poll_queue)

    def _append_msg(self, msg: str, tag: str = "info"):
        self._msg_area.config(state=tk.NORMAL)
        self._msg_area.insert(tk.END, msg + "\n", tag)
        self._msg_area.see(tk.END)
        self._msg_area.config(state=tk.DISABLED)

    def cleanup(self):
        if self._client.is_connected:
            self._client.disconnect()


# ──────────────────────────────────────────
# UDP Tab — 对等通信演示
# ──────────────────────────────────────────
class UDPTab(tk.Frame):
    """UDP 对等通信面板 — 演示无连接通信"""

    def __init__(self, parent):
        super().__init__(parent, bg=COLORS["bg"])
        self._socket = None
        self._running = False
        self._recv_thread = None
        self._message_queue = queue.Queue()

        self._build_ui()
        self._poll_queue()

    def _build_ui(self):
        # ── 说明 ──
        info = tk.Label(self,
                        text="UDP 是无连接协议，不需要建立连接即可发送数据。\n"
                             "在下方绑定本地端口，然后向目标地址发送消息。",
                        bg=COLORS["bg"], fg=COLORS["warning"],
                        font=("Microsoft YaHei", 9), justify=tk.LEFT)
        info.pack(fill=tk.X, padx=10, pady=(10, 5))

        # ── 配置 ──
        config_frame = tk.Frame(self, bg=COLORS["bg"])
        config_frame.pack(fill=tk.X, padx=10, pady=(0, 5))

        # 本地
        tk.Label(config_frame, text="本地端口:", bg=COLORS["bg"],
                 fg=COLORS["fg"],
                 font=("Microsoft YaHei", 10)).grid(row=0, column=0,
                                                    sticky=tk.W, pady=2)
        self._local_port_var = tk.StringVar(value="9999")
        vcmd = (self.register(lambda p: p == "" or p.isdigit()), "%P")
        tk.Entry(config_frame, textvariable=self._local_port_var, width=8,
                 bg=COLORS["input_bg"], fg=COLORS["input_fg"],
                 insertbackground=COLORS["fg"],
                 relief=tk.FLAT, font=("Consolas", 10),
                 validate="key", validatecommand=vcmd).grid(
            row=0, column=1, sticky=tk.W, padx=4, pady=2)

        self._bind_btn = tk.Button(config_frame, text="▶ 绑定",
                                   command=self._toggle_bind,
                                   bg=COLORS["accent2"], fg="#1e1e2e",
                                   activebackground=COLORS["accent2"],
                                   relief=tk.FLAT, padx=14, pady=2,
                                   font=("Microsoft YaHei", 10, "bold"),
                                   cursor="hand2")
        self._bind_btn.grid(row=0, column=2, padx=(10, 20), pady=2)

        self._bind_status = tk.Label(config_frame, text="● 未绑定",
                                     bg=COLORS["bg"], fg=COLORS["danger"],
                                     font=("Microsoft YaHei", 10))
        self._bind_status.grid(row=0, column=3, sticky=tk.W, pady=2)

        # 目标
        tk.Label(config_frame, text="目标地址:", bg=COLORS["bg"],
                 fg=COLORS["fg"],
                 font=("Microsoft YaHei", 10)).grid(row=1, column=0,
                                                    sticky=tk.W, pady=2)
        self._target_host_var = tk.StringVar(value="127.0.0.1")
        tk.Entry(config_frame, textvariable=self._target_host_var, width=16,
                 bg=COLORS["input_bg"], fg=COLORS["input_fg"],
                 insertbackground=COLORS["fg"],
                 relief=tk.FLAT, font=("Consolas", 10)).grid(
            row=1, column=1, sticky=tk.W, padx=4, pady=2)

        tk.Label(config_frame, text="端口:", bg=COLORS["bg"], fg=COLORS["fg"],
                 font=("Microsoft YaHei", 10)).grid(row=1, column=2,
                                                    sticky=tk.E, pady=2)
        self._target_port_var = tk.StringVar(value="9998")
        tk.Entry(config_frame, textvariable=self._target_port_var, width=8,
                 bg=COLORS["input_bg"], fg=COLORS["input_fg"],
                 insertbackground=COLORS["fg"],
                 relief=tk.FLAT, font=("Consolas", 10),
                 validate="key", validatecommand=vcmd).grid(
            row=1, column=3, sticky=tk.W, padx=4, pady=2)

        # ── 消息区域 ──
        msg_frame = tk.LabelFrame(self, text=" UDP 消息 ",
                                  bg=COLORS["bg"], fg=COLORS["accent"],
                                  font=("Microsoft YaHei", 10))
        msg_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(5, 5))

        self._msg_area = scrolledtext.ScrolledText(
            msg_frame, wrap=tk.WORD, state=tk.DISABLED,
            bg=COLORS["log_bg"], fg=COLORS["fg"],
            insertbackground=COLORS["fg"],
            relief=tk.FLAT, font=("Consolas", 9),
            height=12, selectbackground=COLORS["accent"])
        self._msg_area.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

        self._msg_area.tag_configure("sent", foreground=COLORS["accent2"])
        self._msg_area.tag_configure("recv", foreground="#cba6f7")
        self._msg_area.tag_configure("system", foreground=COLORS["warning"])
        self._msg_area.tag_configure("error", foreground=COLORS["danger"])
        self._msg_area.tag_configure("info", foreground=COLORS["fg"])

        # ── 输入区 ──
        input_frame = tk.Frame(self, bg=COLORS["bg"])
        input_frame.pack(fill=tk.X, padx=10, pady=(0, 10))

        self._input_var = tk.StringVar()
        self._input_entry = tk.Entry(input_frame, textvariable=self._input_var,
                                     bg=COLORS["input_bg"],
                                     fg=COLORS["input_fg"],
                                     insertbackground=COLORS["fg"],
                                     relief=tk.FLAT,
                                     font=("Microsoft YaHei", 11))
        self._input_entry.pack(side=tk.LEFT, fill=tk.X, expand=True,
                               ipady=6, padx=(0, 8))
        self._input_entry.bind("<Return>", lambda e: self._send_udp())

        tk.Button(input_frame, text="发送 ✉", command=self._send_udp,
                  bg=COLORS["accent"], fg="#1e1e2e",
                  activebackground=COLORS["accent"],
                  relief=tk.FLAT, padx=20, pady=5,
                  font=("Microsoft YaHei", 10, "bold"),
                  cursor="hand2").pack(side=tk.RIGHT)

    # ── UDP 逻辑 ──

    def _toggle_bind(self):
        if self._running:
            self._stop_bind()
        else:
            self._start_bind()

    def _start_bind(self):
        try:
            port = int(self._local_port_var.get().strip())
        except ValueError:
            messagebox.showwarning("输入错误", "端口号必须是数字")
            return

        try:
            self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self._socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self._socket.bind(("0.0.0.0", port))
            self._socket.settimeout(0.5)
        except OSError as e:
            self._append_msg(f"❌ 绑定失败: {e}", "error")
            self._socket = None
            return

        self._running = True
        self._recv_thread = threading.Thread(target=self._udp_recv_loop,
                                             daemon=True)
        self._recv_thread.start()

        self._bind_status.config(text=f"● 监听中 :{port}", fg=COLORS["accent2"])
        self._bind_btn.config(text="⏹ 停止", bg=COLORS["danger"])
        self._append_msg(f"✅ UDP 已绑定端口 {port}", "system")
        self._append_msg("提示: 与另一个 UDP 实例互相绑定对方的端口即可通信",
                         "info")

    def _stop_bind(self):
        self._running = False
        if self._socket:
            try:
                self._socket.close()
            except OSError:
                pass
            self._socket = None

        self._bind_status.config(text="● 未绑定", fg=COLORS["danger"])
        self._bind_btn.config(text="▶ 绑定", bg=COLORS["accent2"])
        self._append_msg("🛑 UDP 已停止", "system")

    def _udp_recv_loop(self):
        while self._running:
            try:
                data, addr = self._socket.recvfrom(4096)
                msg = data.decode("utf-8")
                self._message_queue.put(("recv", (addr, msg)))
            except socket.timeout:
                continue
            except OSError:
                break

    def _send_udp(self):
        text = self._input_var.get().strip()
        if not text:
            return
        if not self._running or not self._socket:
            self._append_msg("⚠ 请先绑定本地端口", "error")
            return

        try:
            target_port = int(self._target_port_var.get().strip())
        except ValueError:
            messagebox.showwarning("输入错误", "目标端口必须是数字")
            return

        target_host = self._target_host_var.get().strip()
        try:
            self._socket.sendto(text.encode("utf-8"), (target_host, target_port))
            self._append_msg(f"发送 → {target_host}:{target_port}: {text}", "sent")
            self._input_var.set("")
        except OSError as e:
            self._append_msg(f"❌ 发送失败: {e}", "error")

    def _poll_queue(self):
        try:
            while True:
                msg_type, data = self._message_queue.get_nowait()
                if msg_type == "recv":
                    addr, msg = data
                    self._append_msg(f"收到 ← {addr[0]}:{addr[1]}: {msg}",
                                     "recv")
        except queue.Empty:
            pass
        self.after(100, self._poll_queue)

    def _append_msg(self, msg: str, tag: str = "info"):
        self._msg_area.config(state=tk.NORMAL)
        self._msg_area.insert(tk.END, msg + "\n", tag)
        self._msg_area.see(tk.END)
        self._msg_area.config(state=tk.DISABLED)

    def cleanup(self):
        self._stop_bind()


# ──────────────────────────────────────────
# 主应用
# ──────────────────────────────────────────
class TCPChatApp:
    """主窗口 — 整合所有标签页"""

    def __init__(self):
        self._root = tk.Tk()
        self._root.title("网络通信工具 — TCP Server / Client / UDP")
        self._root.geometry("860x620")
        self._root.minsize(700, 500)

        apply_theme(self._root)

        # 标签页
        self._notebook = ttk.Notebook(self._root)
        self._notebook.pack(fill=tk.BOTH, expand=True)

        self._server_tab = ServerTab(self._notebook)
        self._client_tab = ClientTab(self._notebook)
        self._udp_tab = UDPTab(self._notebook)

        self._notebook.add(self._server_tab, text="  🖥  TCP 服务器  ")
        self._notebook.add(self._client_tab, text="  💬  TCP 客户端  ")
        self._notebook.add(self._udp_tab, text="  📡  UDP 通信  ")

        # 关闭窗口时清理
        self._root.protocol("WM_DELETE_WINDOW", self._on_close)

    def run(self):
        self._root.mainloop()

    def _on_close(self):
        self._server_tab.cleanup()
        self._client_tab.cleanup()
        self._udp_tab.cleanup()
        self._root.destroy()


if __name__ == "__main__":
    app = TCPChatApp()
    app.run()
