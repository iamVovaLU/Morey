"""验证 src/morey/websocket/server.py 的 handler 在四种断开下的行为.

跑法: .venv/bin/python tests/verify_handler.py
重点看: 有没有冒出 picows 自己的 'connection handler failed' / Traceback
"""

import asyncio

from picows import WSFrame, WSListener, WSMsgType, WSTransport, ws_connect
from picows.websockets import connect, serve

from morey.websocket.server import handler

PORT = 8798


async def client_close(code: int):
    async with connect(f"ws://localhost:{PORT}") as ws:
        await ws.send(f"close{code}")
        await ws.recv()
        await ws.close(code)


class _L(WSListener):
    def on_ws_frame(self, transport: WSTransport, frame: WSFrame) -> None:
        pass


async def client_abort():
    transport, _ = await ws_connect(_L, f"ws://localhost:{PORT}")
    transport.send(WSMsgType.TEXT, b"tcp-abort", True, False)
    await asyncio.sleep(0.3)
    transport.disconnect(False)
    await asyncio.sleep(0.2)


async def client_bad_utf8():
    transport, _ = await ws_connect(_L, f"ws://localhost:{PORT}")
    transport.send(WSMsgType.TEXT, b"badutf8", True, False)
    await asyncio.sleep(0.3)
    transport.send(WSMsgType.TEXT, b"\xff\xfe\xfd", True, False)
    await asyncio.sleep(0.4)
    transport.disconnect(False)
    await asyncio.sleep(0.2)


async def run():
    print("\n=== 1. normal close 1000 ===", flush=True)
    await client_close(1000)
    print("\n=== 2. abnormal close 1011 ===", flush=True)
    await client_close(1011)
    print("\n=== 3. tcp abort ===", flush=True)
    await client_abort()
    print("\n=== 4. bad utf-8 ===", flush=True)
    await client_bad_utf8()
    await asyncio.sleep(0.3)
    print("\n=== done ===", flush=True)


async def main():
    async with serve(handler, "localhost", PORT):
        await run()


if __name__ == "__main__":
    asyncio.run(main())
