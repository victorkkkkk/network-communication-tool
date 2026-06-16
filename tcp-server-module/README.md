# TCP Server Module

Python 多客户端 TCP 服务端模块，支持并发连接、消息广播、回调通知。

## 特性

- 多客户端并发连接（每个客户端独立线程）
- 消息广播（支持排除指定客户端）
- 7 个回调钩子，无缝对接 GUI 或日志系统
- 线程安全（Lock 保护共享状态）
- 优雅启停（`accept` 超时机制）
- 简单文本协议（`MSG|nickname|content\n` / `JOIN|nickname\n` / `LEAVE|nickname\n`）

## 快速开始

```python
from server import TCPServer

# 1. 创建服务器
server = TCPServer()

# 2. 绑定回调
server.on_log = lambda msg: print(msg)
server.on_message = lambda nick, msg: print(f"{nick}: {msg}")

# 3. 启动
server.start("0.0.0.0", 8888)

# 4. 停止
server.stop()
```

## API

### `TCPServer`

| 方法 | 说明 |
|------|------|
| `start(host, port)` | 启动服务器，返回 `bool` |
| `stop()` | 停止服务器，断开所有客户端 |
| `get_client_list()` | 返回在线客户端列表 `[{addr, nickname}, ...]` |

| 属性 | 类型 | 说明 |
|------|------|------|
| `is_running` | `bool` | 是否运行中 |
| `host` | `str` | 监听地址 |
| `port` | `int` | 监听端口 |

### 回调函数

| 回调 | 签名 | 触发时机 |
|------|------|----------|
| `on_log` | `(msg: str)` | 任何日志 |
| `on_message` | `(nickname: str, message: str)` | 收到消息 |
| `on_client_joined` | `(addr: str, nickname: str)` | 客户端连接 |
| `on_client_left` | `(addr: str, nickname: str)` | 客户端断开 |
| `on_client_list_changed` | `(client_list: list)` | 在线列表变化 |
| `on_server_started` | `(host, port)` | 服务器启动 |
| `on_server_stopped` | `()` | 服务器停止 |

## 协议

| 类型 | 格式 | 方向 |
|------|------|------|
| 消息 | `MSG\|content\n` | 客户端→服务端 |
| 广播 | `MSG\|nickname\|content\n` | 服务端→客户端 |
| 加入 | `JOIN\|nickname\n` | 服务端→客户端 |
| 离开 | `LEAVE\|nickname\n` | 服务端→客户端 |

## 依赖

仅使用 Python 标准库：`socket`, `threading`, `time`。零外部依赖。

## 许可证

MIT
