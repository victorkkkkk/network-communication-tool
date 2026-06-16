# 网络通信工具 — 模块架构文档

## 整体架构

```
┌─────────────────────────────────────────────────┐
│                  tcp_chat.py (GUI)              │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────┐│
│  │  ServerTab   │ │  ClientTab   │ │  UDPTab  ││
│  │  (服务器面板) │ │  (客户端面板) │ │(UDP面板) ││
│  └──────┬───────┘ └──────┬───────┘ └────┬─────┘│
│         │                │               │      │
│    queue.Queue      queue.Queue     queue.Queue │
│    (线程安全队列)    (线程安全队列)  (线程安全队列)│
│         │                │               │      │
│    after()轮询       after()轮询     after()轮询│
└─────────┼────────────────┼───────────────┼──────┘
          │                │               │
          ▼                ▼               ▼
┌─────────────┐  ┌─────────────┐  ┌─────────────┐
│  server.py  │  │  client.py  │  │  原生 socket │
│  TCPServer  │  │  TCPClient  │  │  (UDP直连)   │
└──────┬──────┘  └──────┬──────┘  └─────────────┘
       │                │
       ▼                ▼
   TCP Socket      TCP Socket
   (端口监听)       (连接服务器)
```

---

## 模块 1：server.py — TCP 服务端

### 职责
监听端口，接受客户端连接，接收消息并广播给其他客户端。

### 核心类：`TCPServer`

```
TCPServer
├── 公共 API
│   ├── start(host, port)      → 启动服务器
│   ├── stop()                 → 停止服务器
│   ├── get_client_list()      → 获取在线客户端列表
│   ├── is_running / host / port (属性)
│   └── 7个回调函数 (见下表)
│
├── 内部线程
│   ├── _accept_loop()         → 循环接受连接 (daemon线程)
│   └── _handle_client()...    → 每客户端一个接收线程
│
├── 协议处理
│   ├── _process_message()     → 解析 MSG|content
│   └── _broadcast_raw()       → 广播给其他客户端
│
└── 生命周期
    └── _remove_client()       → 清理断开客户端
```

### 回调函数

| 回调 | 触发时机 | 参数 |
|------|----------|------|
| `on_log` | 任何日志事件 | `msg: str` |
| `on_client_joined` | 客户端连接 | `addr: str, nickname: str` |
| `on_client_left` | 客户端断开 | `addr: str, nickname: str` |
| `on_message` | 收到消息 | `nickname: str, message: str` |
| `on_client_list_changed` | 在线列表变化 | `client_list: list` |
| `on_server_started` | 服务器启动 | `host, port` |
| `on_server_stopped` | 服务器停止 | 无 |

### 关键实现细节

```
客户端连接流程:
  socket.accept()
    → 接收昵称 (client_sock.recv)
    → 登记到 _clients 字典
    → 启动接收线程 _handle_client()
    → 广播 JOIN|nickname 给其他客户端
    → 通知 GUI 刷新在线列表

消息处理流程:
  接收线程 recv → 按 \n 分割 → _process_message()
    → MSG类型: 广播给其他客户端
    → PING类型: 忽略
    → 其他类型: 作为普通消息广播

断开流程:
  recv返回空 或 异常
    → _remove_client()
    → 从 _clients 删除
    → 广播 LEAVE|nickname
    → 通知 GUI 刷新在线列表
```

---

## 模块 2：client.py — TCP 客户端

### 职责
连接服务器，发送消息，接收并解析服务端转发的消息。

### 核心类：`TCPClient`

```
TCPClient
├── 公共 API
│   ├── connect(host, port, nickname) → 连接服务器
│   ├── disconnect()                   → 断开连接
│   ├── send(message)                  → 发送消息
│   ├── is_connected / nickname (属性)
│   └── 6个回调函数
│
├── 内部线程
│   └── _recv_loop()         → 接收消息循环 (daemon线程)
│
├── 协议处理
│   ├── send()               → 发送 MSG|content\n
│   └── _process_message()   → 解析服务端消息
│
└── 回调函数
    ├── on_log
    ├── on_connected
    ├── on_disconnected
    ├── on_message        → (nickname, message)
    ├── on_user_joined    → (nickname)
    └── on_user_left      → (nickname)
```

### 关键实现细节

```
连接流程:
  socket.connect()
    → 发送昵称
    → 启动接收线程
    → 回调 on_connected

发送流程:
  send("hello")
    → 编码为 MSG|hello\n
    → socket.sendall()

接收流程:
  _recv_loop() → recv → 按 \n 分割 → _process_message()
    → MSG|nickname|content → on_message(nickname, content)
    → JOIN|nickname        → on_user_joined(nickname)
    → LEAVE|nickname       → on_user_left(nickname)
```

---

## 模块 3：tcp_chat.py — GUI 主程序

### 职责
提供图形界面，整合服务端、客户端、UDP 三个功能面板。

### 类结构

```
TCPChatApp (主窗口)
├── ServerTab (服务端面板)
│   ├── 配置区: 主机/端口 → 启动/停止按钮
│   ├── 日志区: ScrolledText + 颜色标签
│   ├── 客户端列表: Listbox
│   └── 消息队列: queue.Queue → after(100ms) 轮询
│
├── ClientTab (客户端面板)
│   ├── 配置区: 昵称/服务器/端口 → 连接/断开按钮
│   ├── 消息区: 聊天记录
│   ├── 输入区: Entry + 发送按钮
│   └── 消息队列: queue.Queue → after(100ms) 轮询
│
└── UDPTab (UDP 面板)
    ├── 配置区: 本地端口/目标地址/目标端口
    ├── 消息区: 收发记录
    ├── 输入区: Entry + 发送按钮
    └── 消息队列: queue.Queue → after(100ms) 轮询
```

### 线程安全机制

```
网络线程 (server.py / client.py / UDP)
    │
    │ 回调函数 (在子线程中执行)
    ▼
queue.Queue.put(msg)     ← 原子操作，线程安全
    │
    │ .after(100ms, poll) 主线程定时读取
    ▼
_poll_queue() → 更新 UI   ← 仅在 tkinter 主线程执行
```

---

## 通信协议

### 协议格式（文本协议，`\n` 分隔）

| 类型 | 格式 | 方向 | 说明 |
|------|------|------|------|
| 发送消息 | `MSG\|content\n` | 客户端→服务端 | 不含昵称 |
| 广播消息 | `MSG\|nickname\|content\n` | 服务端→客户端 | 含昵称 |
| 用户加入 | `JOIN\|nickname\n` | 服务端→客户端 | 新用户通知 |
| 用户离开 | `LEAVE\|nickname\n` | 服务端→客户端 | 断连通知 |

### 示例

```
客户端A发:   MSG|你好\n
服务端广播:  MSG|Alice|你好\n      (发给B)
服务端广播:  JOIN|Bob\n            (A连上时发给所有人)

客户端B收:   MSG|Alice|你好        → 显示 "Alice: 你好"
客户端B收:   JOIN|Bob              → 显示 "Bob 加入了聊天室"
```

---

## 数据流总结

```
        ┌──────────────────────────────────────────┐
        │                 server.py                │
        │                                         │
  A ───→│ accept → 登记 → 广播 JOIN               │
        │   ↓                                     │
        │ recv ←── A发 "MSG|hello\n"              │
        │   ↓                                     │
        │ 解析 → 广播 "MSG|A|hello\n" ──→ B,C,D  │
        │                                         │
  B ───→│ 断开 → 移除 → 广播 LEAVE ──→ A,C,D     │
        └──────────────────────────────────────────┘

        ┌─────────────────┐
        │   client.py     │
        │                 │
  用户输入 "hello"        │
        ↓                │
  send("hello")          │
  → socket 发送          │
  "MSG|hello\n"          │
        │                │
  接收线程 recv          │
  ← "MSG|B|hi\n"        │
        ↓                │
  on_message("B","hi")   │
  → GUI 显示 "B: hi"    │
        └─────────────────┘
```

---

## 依赖关系

```
tcp_chat.py ──→ server.py  ──→ socket, threading, time
            ──→ client.py  ──→ socket, threading, time
            ──→ tkinter, queue
            ──→ socket (UDP 原生)

全部使用 Python 标准库，零外部依赖。
```
