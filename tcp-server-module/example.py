"""
TCP Server 模块 — 独立运行示例
> python example.py
启动后可用 telnet 或 netcat 测试:
  telnet 127.0.0.1 8888
"""
from server import TCPServer


def main():
    server = TCPServer()

    # 绑定回调
    server.on_log = lambda msg: print(msg)
    server.on_client_joined = lambda addr, nick: print(f"[+] {nick} 已连接 ({addr})")
    server.on_client_left = lambda addr, nick: print(f"[-] {nick} 已断开 ({addr})")
    server.on_message = lambda nick, msg: print(f"[*] {nick}: {msg}")

    print("TCP 服务器启动在 0.0.0.0:8888")
    print("测试方式: telnet 127.0.0.1 8888")
    print("按 Ctrl+C 停止\n")

    server.start("0.0.0.0", 8888)

    try:
        while server.is_running:
            import time
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        server.stop()
        print("已停止。")


if __name__ == "__main__":
    main()
