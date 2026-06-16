"""
TCP 服务端核心模块
- 多客户端连接管理
- 消息接收与广播
- 回调机制通知上层 (GUI)
"""

import socket
import threading
import time


class TCPServer:
    """TCP 聊天服务器 — 支持多客户端并发连接"""

    def __init__(self):
        self._host = "0.0.0.0"
        self._port = 0
        self._socket = None
        self._running = False
        self._accept_thread = None

        # 客户端列表: {client_socket: {"addr": ..., "nickname": ..., "thread": ...}}
        self._clients = {}
        self._clients_lock = threading.Lock()

        # 回调函数
        self.on_log = None          # 日志回调: (message: str) -> None
        self.on_client_joined = None   # (addr, nickname: str) -> None
        self.on_client_left = None     # (addr, nickname: str) -> None
        self.on_message = None         # (nickname: str, message: str) -> None
        self.on_client_list_changed = None  # (client_list: list) -> None
        self.on_server_started = None  # (host, port) -> None
        self.on_server_stopped = None  # () -> None

    # ---------- 公共 API ----------

    def start(self, host: str, port: int):
        """启动服务器"""
        if self._running:
            self._log("⚠ 服务器已在运行中")
            return False

        self._host = host
        self._port = port

        try:
            self._socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self._socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self._socket.bind((self._host, self._port))
            self._socket.listen(50)
            self._socket.settimeout(1.0)  # accept 超时，便于优雅退出
        except OSError as e:
            self._log(f"❌ 启动失败: {e}")
            return False

        self._running = True
        self._accept_thread = threading.Thread(target=self._accept_loop, daemon=True)
        self._accept_thread.start()

        self._log(f"✅ 服务器已启动 → {self._host}:{self._port}")
        if self.on_server_started:
            self.on_server_started(self._host, self._port)
        return True

    def stop(self):
        """停止服务器"""
        if not self._running:
            return

        self._running = False

        # 断开所有客户端
        with self._clients_lock:
            for sock in list(self._clients.keys()):
                try:
                    sock.close()
                except OSError:
                    pass
            self._clients.clear()

        # 关闭服务端 socket
        if self._socket:
            try:
                self._socket.close()
            except OSError:
                pass
            self._socket = None

        self._log("🛑 服务器已停止")
        if self.on_server_stopped:
            self.on_server_stopped()
        self._notify_client_list()

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def host(self) -> str:
        return self._host

    @property
    def port(self) -> int:
        return self._port

    def get_client_list(self) -> list:
        """返回在线客户端信息列表"""
        with self._clients_lock:
            return [
                {"addr": f"{info['addr'][0]}:{info['addr'][1]}",
                 "nickname": info["nickname"]}
                for info in self._clients.values()
            ]

    # ---------- 内部实现 ----------

    def _accept_loop(self):
        """接受连接的主循环"""
        while self._running:
            try:
                client_sock, addr = self._socket.accept()
            except socket.timeout:
                continue
            except OSError:
                break

            # 接收客户端昵称（第一行消息）
            client_sock.settimeout(5.0)
            try:
                data = client_sock.recv(1024)
                if not data:
                    client_sock.close()
                    continue
                nickname = data.decode("utf-8").strip()
                if not nickname:
                    nickname = f"User_{addr[1]}"
            except (socket.timeout, OSError):
                client_sock.close()
                continue

            client_sock.settimeout(None)  # 恢复阻塞模式

            # 登记客户端
            recv_thread = threading.Thread(
                target=self._handle_client,
                args=(client_sock, addr, nickname),
                daemon=True,
            )

            with self._clients_lock:
                self._clients[client_sock] = {
                    "addr": addr,
                    "nickname": nickname,
                    "thread": recv_thread,
                }

            recv_thread.start()

            # 通知其他客户端
            self._broadcast_raw(f"JOIN|{nickname}\n", exclude=client_sock)

            self._log(f"🔗 {nickname} ({addr[0]}:{addr[1]}) 已连接")
            if self.on_client_joined:
                self.on_client_joined(f"{addr[0]}:{addr[1]}", nickname)
            self._notify_client_list()

    def _handle_client(self, sock: socket.socket, addr, nickname: str):
        """处理单个客户端的消息接收"""
        buffer = b""
        while self._running:
            try:
                data = sock.recv(4096)
                if not data:
                    break
                buffer += data

                # 按换行符分割消息
                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n", 1)
                    self._process_message(sock, addr, nickname, line.decode("utf-8"))
            except OSError:
                break

        self._remove_client(sock, addr, nickname)

    def _process_message(self, sock: socket.socket, addr, nickname: str, raw: str):
        """解析并处理一条消息"""
        raw = raw.strip()
        if not raw:
            return

        parts = raw.split("|", 1)
        msg_type = parts[0] if parts else ""

        if msg_type == "MSG":
            content = parts[1] if len(parts) > 1 else ""
            self._log(f"💬 {nickname}: {content}")
            if self.on_message:
                self.on_message(nickname, content)
            # 广播给其他客户端
            self._broadcast_raw(f"MSG|{nickname}|{content}\n", exclude=sock)

        elif msg_type == "PING":
            # 心跳 — 直接忽略
            pass
        else:
            # 未知类型，当作普通消息处理
            self._log(f"💬 {nickname}: {raw}")
            if self.on_message:
                self.on_message(nickname, raw)
            self._broadcast_raw(f"MSG|{nickname}|{raw}\n", exclude=sock)

    def _remove_client(self, sock: socket.socket, addr, nickname: str):
        """移除断开的客户端"""
        with self._clients_lock:
            if sock in self._clients:
                del self._clients[sock]

        try:
            sock.close()
        except OSError:
            pass

        self._log(f"🔌 {nickname} ({addr[0]}:{addr[1]}) 已断开")
        if self.on_client_left:
            self.on_client_left(f"{addr[0]}:{addr[1]}", nickname)
        self._notify_client_list()

        # 通知其他客户端
        self._broadcast_raw(f"LEAVE|{nickname}\n", exclude=None)

    def _broadcast_raw(self, data: str, exclude=None):
        """向所有客户端（除 exclude）广播数据"""
        encoded = data.encode("utf-8")
        with self._clients_lock:
            for sock in list(self._clients.keys()):
                if sock is exclude:
                    continue
                try:
                    sock.sendall(encoded)
                except OSError:
                    pass

    def _notify_client_list(self):
        """通知上层 GUI 刷新在线列表"""
        if self.on_client_list_changed:
            self.on_client_list_changed(self.get_client_list())

    def _log(self, msg: str):
        """内部日志"""
        timestamp = time.strftime("%H:%M:%S")
        full_msg = f"[{timestamp}] {msg}"
        if self.on_log:
            self.on_log(full_msg)
