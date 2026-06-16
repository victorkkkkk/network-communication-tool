"""
TCP/UDP 通信功能全面测试
"""
import sys
import time
import threading
import socket
from server import TCPServer
from client import TCPClient

PASS = 0
FAIL = 0


def check(condition, name):
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f"  [PASS] {name}")
    else:
        FAIL += 1
        print(f"  [FAIL] {name}")
    return condition


# ==========================================
# 测试1: TCP 服务端 启动/停止
# ==========================================
def test_server_start_stop():
    print("\n=== 测试1: TCP 服务端 启动/停止 ===")
    s = TCPServer()

    # 初始状态
    check(s.is_running == False, "初始状态为停止")
    check(s.host == "0.0.0.0", "默认 host")
    check(s.port == 0, "默认 port")

    # 启动
    ok = s.start("127.0.0.1", 19991)
    check(ok == True, "启动服务器")
    time.sleep(0.2)
    check(s.is_running == True, "运行状态为 True")
    check(s.port == 19991, "端口设置正确")

    # 重复启动应失败
    ok2 = s.start("127.0.0.1", 19992)
    check(ok2 == False, "重复启动应返回 False")

    # 停止
    s.stop()
    time.sleep(0.2)
    check(s.is_running == False, "停止后状态为 False")


# ==========================================
# 测试2: 客户端 连接/断开
# ==========================================
def test_client_connect_disconnect():
    print("\n=== 测试2: 客户端 连接/断开 ===")
    s = TCPServer()
    s.start("127.0.0.1", 19992)
    time.sleep(0.1)

    c = TCPClient()

    # 初始状态
    check(c.is_connected == False, "客户端初始状态为断开")
    check(c.nickname == "", "昵称为空")

    # 连接
    ok = c.connect("127.0.0.1", 19992, "Tester")
    time.sleep(0.2)
    check(ok == True, "连接成功")
    check(c.is_connected == True, "已连接")
    check(c.nickname == "Tester", "昵称正确")

    # 重复连接
    ok2 = c.connect("127.0.0.1", 19992, "Tester2")
    check(ok2 == False, "重复连接应失败")

    # 断开
    c.disconnect()
    time.sleep(0.1)
    check(c.is_connected == False, "断开后状态为 False")

    s.stop()


# ==========================================
# 测试3: 多客户端连接
# ==========================================
def test_multi_client():
    print("\n=== 测试3: 多客户端连接 ===")
    s = TCPServer()
    s.start("127.0.0.1", 19993)
    time.sleep(0.1)

    clients = []
    for i in range(5):
        c = TCPClient()
        ok = c.connect("127.0.0.1", 19993, f"User_{i}")
        time.sleep(0.1)
        if ok:
            clients.append(c)

    time.sleep(0.3)
    online = s.get_client_list()
    check(len(online) == 5, f"5个客户端同时在线(实际{len(online)}个)")

    # 断开所有
    for c in clients:
        c.disconnect()
        time.sleep(0.05)
    time.sleep(0.3)

    online = s.get_client_list()
    check(len(online) == 0, f"全部断开后无在线客户端(剩余{len(online)}个)")

    s.stop()


# ==========================================
# 测试4: 消息收发
# ==========================================
def test_message_send_receive():
    print("\n=== 测试4: 消息收发 ===")
    s = TCPServer()
    s.start("127.0.0.1", 19994)
    time.sleep(0.1)

    # Alice 收到的消息
    alice_msgs = []
    bob_msgs = []

    alice = TCPClient()
    bob = TCPClient()

    alice.on_message = lambda nick, msg: alice_msgs.append((nick, msg))
    bob.on_message = lambda nick, msg: bob_msgs.append((nick, msg))

    alice.connect("127.0.0.1", 19994, "Alice")
    time.sleep(0.1)
    bob.connect("127.0.0.1", 19994, "Bob")
    time.sleep(0.2)

    # Alice 发消息
    alice.send("Hello Bob")
    time.sleep(0.3)

    # Bob 应该收到
    check(any(n == "Alice" and "Hello Bob" in m for n, m in bob_msgs),
          "Alice -> Bob 消息到达")

    # Alice 不会收到自己的消息
    check(len(alice_msgs) == 0,
          "发送者不会收到自己的消息")

    # Bob 回复
    bob.send("Hi Alice!")
    time.sleep(0.3)

    check(any(n == "Bob" and "Hi Alice" in m for n, m in alice_msgs),
          "Bob -> Alice 消息到达")

    # 中文消息
    bob.send("你好世界！")
    time.sleep(0.3)
    check(any("你好世界" in m for _, m in alice_msgs),
          "中文消息正常收发")

    alice.disconnect()
    bob.disconnect()
    time.sleep(0.2)
    s.stop()


# ==========================================
# 测试5: 服务端关闭时客户端感知
# ==========================================
def test_server_shutdown_notify():
    print("\n=== 测试5: 服务端关闭 ===")
    s = TCPServer()
    s.start("127.0.0.1", 19995)
    time.sleep(0.1)

    disconnected = []
    c = TCPClient()
    c.on_disconnected = lambda: disconnected.append(True)
    c.connect("127.0.0.1", 19995, "User")
    time.sleep(0.1)

    # 关闭服务器
    s.stop()
    time.sleep(0.5)

    check(len(disconnected) >= 1, "服务端关闭后客户端感知断开")
    check(c.is_connected == False, "客户端标记为断开")

    c.disconnect()


# ==========================================
# 测试6: UDP 通信
# ==========================================
def test_udp():
    print("\n=== 测试6: UDP 通信 ===")
    import socket as sk

    # 创建两个 UDP socket
    sock_a = sk.socket(sk.AF_INET, sk.SOCK_DGRAM)
    sock_b = sk.socket(sk.AF_INET, sk.SOCK_DGRAM)
    sock_a.setsockopt(sk.SOL_SOCKET, sk.SO_REUSEADDR, 1)
    sock_b.setsockopt(sk.SOL_SOCKET, sk.SO_REUSEADDR, 1)

    sock_a.bind(("127.0.0.1", 29991))
    sock_b.bind(("127.0.0.1", 29992))
    sock_a.settimeout(2.0)
    sock_b.settimeout(2.0)

    # A -> B
    sock_a.sendto(b"UDP Hello from A", ("127.0.0.1", 29992))
    data, addr = sock_b.recvfrom(1024)
    check(data == b"UDP Hello from A", "UDP A -> B 发送成功")
    check(addr[1] == 29991, "UDP 收到来源端口正确")

    # B -> A
    sock_b.sendto(b"UDP Hello from B", ("127.0.0.1", 29991))
    data, addr = sock_a.recvfrom(1024)
    check(data == b"UDP Hello from B", "UDP B -> A 发送成功")

    # 中文
    sock_a.sendto("你好UDP".encode("utf-8"), ("127.0.0.1", 29992))
    data, _ = sock_b.recvfrom(1024)
    check(data.decode("utf-8") == "你好UDP", "UDP 中文消息正常")

    sock_a.close()
    sock_b.close()


# ==========================================
# 测试7: 回调机制
# ==========================================
def test_callbacks():
    print("\n=== 测试7: 回调机制 ===")
    s = TCPServer()

    results = {
        "log": [],
        "joined": [],
        "left": [],
        "started": False,
        "stopped": False,
        "client_list": [],
    }

    s.on_log = lambda m: results["log"].append(m)
    s.on_client_joined = lambda a, n: results["joined"].append((a, n))
    s.on_client_left = lambda a, n: results["left"].append((a, n))
    s.on_server_started = lambda h, p: results.update({"started": True})
    s.on_server_stopped = lambda: results.update({"stopped": True})
    s.on_client_list_changed = lambda l: results.update({"client_list": l})

    s.start("127.0.0.1", 19996)
    time.sleep(0.1)
    check(results["started"] == True, "on_server_started 回调")
    check(len(results["log"]) > 0, "on_log 回调触发")

    c = TCPClient()
    c.connect("127.0.0.1", 19996, "CallbackUser")
    time.sleep(0.3)
    check(any("CallbackUser" in x[1] for x in results["joined"]),
          "on_client_joined 回调")
    check(len(results["client_list"]) >= 1, "on_client_list_changed 回调")

    c.disconnect()
    time.sleep(0.3)
    check(any("CallbackUser" in x[1] for x in results["left"]),
          "on_client_left 回调")

    s.stop()
    time.sleep(0.1)
    check(results["stopped"] == True, "on_server_stopped 回调")


# ==========================================
# 测试8: 压力测试
# ==========================================
def test_stress():
    print("\n=== 测试8: 压力测试 ===")
    s = TCPServer()
    s.start("127.0.0.1", 19997)
    time.sleep(0.1)

    clients = []
    for i in range(20):
        c = TCPClient()
        ok = c.connect("127.0.0.1", 19997, f"Client_{i}")
        if ok:
            clients.append(c)
        time.sleep(0.03)

    time.sleep(0.5)
    online = s.get_client_list()
    check(len(online) == 20, f"20个客户端同时在线(实际{len(online)}个)")

    # 批量发消息
    for i, c in enumerate(clients):
        c.send(f"Message {i} from Client_{i}")
    time.sleep(0.5)

    # 断开所有
    for c in clients:
        c.disconnect()
    time.sleep(0.5)

    online = s.get_client_list()
    check(len(online) == 0, "全部断开后无残留连接")

    s.stop()


# ==========================================
# 运行所有测试
# ==========================================
if __name__ == "__main__":
    print("=" * 50)
    print("  TCP/UDP 网络通信 — 功能测试")
    print("=" * 50)

    test_server_start_stop()
    test_client_connect_disconnect()
    test_multi_client()
    test_message_send_receive()
    test_server_shutdown_notify()
    test_udp()
    test_callbacks()
    test_stress()

    print("\n" + "=" * 50)
    print(f"  测试结果: {PASS} 通过 / {FAIL} 失败 / {PASS + FAIL} 总计")
    print("=" * 50)

    if FAIL > 0:
        sys.exit(1)
