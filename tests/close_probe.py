"""断开连接行为探针: 正常断开 vs 异常断开, handler 里的 async for 各自怎么结束.

跑法: .venv/bin/python tests/close_probe.py
"""

import asyncio

from picows import WSFrame, WSListener, WSMsgType, WSTransport, ws_connect
from picows.websockets import (
    ConnectionClosed,
    ConnectionClosedError,
    ConnectionClosedOK,
    ServerConnection,
    connect,
    serve,
)

PORT = 8799
results: list[str] = []


async def handler(ws: ServerConnection):
    tag = "?"
    try:
        async for message in ws:  # 正常关闭时: 静默 return, 不抛
            tag = message if isinstance(message, str) else "<bytes>"
            await ws.send(message)
        results.append(
            f"{tag:<12} | async-for 正常结束 | state={ws.state.name} "
            f"code={ws.close_code} reason={ws.close_reason!r}"
        )
    except ConnectionClosedOK as exc:
        results.append(f"{tag:<12} | ConnectionClosedOK 冒出 (意外): {exc}")
    except ConnectionClosedError as exc:
        rcvd = None if exc.rcvd is None else exc.rcvd.code
        sent = None if exc.sent is None else exc.sent.code
        results.append(
            f"{tag:<12} | ConnectionClosedError: rcvd={rcvd} sent={sent} "
            f"| code={ws.close_code} state={ws.state.name}"
        )
    except ConnectionClosed as exc:
        results.append(f"{tag:<12} | ConnectionClosed(基类): {type(exc).__name__}")
    except Exception as exc:
        results.append(f"{tag:<12} | 其它异常 {type(exc).__name__}: {exc}")


# ---------- clients ----------


async def client_close(code: int):
    async with connect(f"ws://localhost:{PORT}") as ws:
        await ws.send(f"close{code}")
        await ws.recv()
        await ws.close(code)


class _L(WSListener):
    def on_ws_frame(self, transport: WSTransport, frame: WSFrame) -> None:
        pass


async def client_abort():
    """不发 close frame, 直接断 TCP"""
    transport, _ = await ws_connect(_L, f"ws://localhost:{PORT}")
    transport.send(WSMsgType.TEXT, b"tcp-abort", True, False)
    await asyncio.sleep(0.3)
    transport.disconnect(False)
    await asyncio.sleep(0.2)


async def client_bad_utf8():
    """发一个 rsv1=0 的非法 utf-8 文本帧"""
    transport, _ = await ws_connect(_L, f"ws://localhost:{PORT}")
    transport.send(WSMsgType.TEXT, b"badutf8", True, False)
    await asyncio.sleep(0.3)
    transport.send(WSMsgType.TEXT, b"\xff\xfe\xfd", True, False)
    await asyncio.sleep(0.4)
    transport.disconnect(False)
    await asyncio.sleep(0.2)


async def client_server_return_watch():
    """handler 自己 return, 看客户端收到什么"""
    async with connect(f"ws://localhost:{PORT}") as ws:
        await ws.send("srv-return")
        try:
            print("client got:", repr(await ws.recv()), "| state:", ws.state.name)
        except ConnectionClosed as exc:
            print(f"client got: {type(exc).__name__} {exc}")


async def main():
    async with serve(handler, "localhost", PORT):
        await client_close(1000)
        await client_close(1001)
        await client_close(1011)
        await client_close(4000)
        await client_abort()
        await client_bad_utf8()
        await asyncio.sleep(0.3)
    print("\n".join(results))
    print("--- 上面 1011 / 4000 是不是正常关闭? 看客户端 lib 判定 ---")


if __name__ == "__main__":
    asyncio.run(main())
