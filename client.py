"""
TCP 客户端核心模块
- 连接/断开服务器
- 发送/接收消息
- 回调机制通知上层 (GUI)
"""

import socket
import threading
import time


class TCPClient:
    """TCP 聊天客户端"""

    def __init__(self):
        self._socket = None
        self._connected = False
        self._recv_thread = None
        self._nickname = ""

        # 回调函数
        self.on_log = None              # (msg: str) -> None
        self.on_connected = None        # () -> None
        self.on_disconnected = None     # () -> None
        self.on_message = None          # (nickname: str, message: str) -> None
        self.on_user_joined = None      # (nickname: str) -> None
        self.on_user_left = None        # (nickname: str) -> None

    # ---------- 公共 API ----------

    def connect(self, host: str, port: int, nickname: str) -> bool:
        """连接到服务器"""
        if self._connected:
            self._log("⚠ 已经连接到服务器")
            return False

        self._nickname = nickname

        try:
            self._socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self._socket.settimeout(5.0)
            self._socket.connect((host, port))
        except (OSError, socket.timeout) as e:
            self._log(f"❌ 连接失败: {e}")
            self._socket = None
            return False

        # 发送昵称
        try:
            self._socket.sendall(nickname.encode("utf-8"))
        except OSError:
            self._socket.close()
            self._socket = None
            return False

        self._socket.settimeout(None)
        self._connected = True

        # 启动接收线程
        self._recv_thread = threading.Thread(target=self._recv_loop, daemon=True)
        self._recv_thread.start()

        self._log(f"✅ 已连接到 {host}:{port}")
        if self.on_connected:
            self.on_connected()
        return True

    def disconnect(self):
        """断开连接"""
        if not self._connected:
            return

        self._connected = False

        if self._socket:
            try:
                self._socket.close()
            except OSError:
                pass
            self._socket = None

        self._log("🔌 已断开连接")
        if self.on_disconnected:
            self.on_disconnected()

    def send(self, message: str) -> bool:
        """发送消息"""
        if not self._connected or not self._socket:
            self._log("⚠ 未连接到服务器")
            return False

        data = f"MSG|{message}\n".encode("utf-8")
        try:
            self._socket.sendall(data)
            return True
        except OSError as e:
            self._log(f"❌ 发送失败: {e}")
            self.disconnect()
            return False

    @property
    def is_connected(self) -> bool:
        return self._connected

    @property
    def nickname(self) -> str:
        return self._nickname

    # ---------- 内部实现 ----------

    def _recv_loop(self):
        """接收消息循环"""
        buffer = b""
        while self._connected:
            try:
                data = self._socket.recv(4096)
                if not data:
                    break
                buffer += data

                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n", 1)
                    self._process_message(line.decode("utf-8"))
            except OSError:
                break

        if self._connected:
            self.disconnect()

    def _process_message(self, raw: str):
        """解析服务端发来的消息"""
        raw = raw.strip()
        if not raw:
            return

        parts = raw.split("|", 2)
        msg_type = parts[0] if parts else ""

        if msg_type == "MSG":
            nickname = parts[1] if len(parts) > 1 else "???"
            content = parts[2] if len(parts) > 2 else ""
            self._log(f"💬 {nickname}: {content}")
            if self.on_message:
                self.on_message(nickname, content)

        elif msg_type == "JOIN":
            nickname = parts[1] if len(parts) > 1 else "???"
            self._log(f"🔗 {nickname} 加入了聊天室")
            if self.on_user_joined:
                self.on_user_joined(nickname)

        elif msg_type == "LEAVE":
            nickname = parts[1] if len(parts) > 1 else "???"
            self._log(f"🔌 {nickname} 离开了聊天室")
            if self.on_user_left:
                self.on_user_left(nickname)

    def _log(self, msg: str):
        """内部日志"""
        timestamp = time.strftime("%H:%M:%S")
        full_msg = f"[{timestamp}] {msg}"
        if self.on_log:
            self.on_log(full_msg)
