"""
picows 握手前检查 + 路径路由 demo
=================================
规矩: 小辉只在 tests/ 里写代码, 不碰 src/morey/.

跑的姿势:
    .venv/bin/python tests/picows_handshake_demo.py

三个结论先说清楚 (picows 2.3.1 的 websockets 兼容层):

1. 握手前检查 = serve(..., process_request=fn)
   - fn(handshake_conn, request) 必须是**同步**函数. 返回 awaitable 会直接
     NotImplementedError("async process_request hooks aren't supported ...")
     -> 所以查库/验 TOTP 这类异步活不能在握手阶段干(见文件底部 require_auth)
   - 返回 None      -> 放行, 回 101
   - 返回 Response  -> 拒绝, 直接把这个响应发回去 (客户端抛 InvalidStatus)
   - handshake_conn 是 ServerHandshakeConnection: .request / .respond(code, text) / .username
   - 想把数据带进 handler: 写 handshake_conn.username, handler 里读 ws.username
     (server.py 里是 username=handshake_connection.username 传下去的, 官方通道就这一个)

2. 路径路由 = 自己写. compat 层的 route()/router() 直接 NotImplementedError
   - process_request 里用 request.path 做白名单, 不认识就 404
   - handler 里再用 ws.request.path 二次分发
   - request.path 是 origin-form 原始串(带 query), 形如 /ws/chat?x=1, 自己 urlsplit

3. 子协议: serve(subprotocols=[...], select_subprotocol=fn), fn 也是同步.
   想按路径给不同子协议, 就在 select_subprotocol 里看 conn.request.path.
"""

from __future__ import annotations

import asyncio
from urllib.parse import parse_qs, urlsplit

from loguru import logger
from picows.websockets import (
    InvalidStatus,
    Request,
    Response,
    ServerConnection,
    ServerHandshakeConnection,
    connect,
    serve,
)

HOST = "127.0.0.1"
PORT = 8766

# 假用户表. 真实项目里这里换 asyncpg 查询, 但那就只能放 require_auth() 里做
TOKENS: dict[str, str] = {"alice": "tok-alice", "bob": "tok-bob"}

ROUTES = ("/ws/echo", "/ws/chat")


def split_path(raw_path: str) -> tuple[str, dict[str, list[str]]]:
    """request.path 是 '/ws/chat?x=1' 这种原始串, 拆成 (路径, query)."""
    parts = urlsplit(raw_path)
    return parts.path, parse_qs(parts.query)


# ---------------------------------------------------------------- 握手前检查
def process_request(
    conn: ServerHandshakeConnection,
    request: Request,
) -> Response | None:
    """
    握手阶段的守门员 (必须同步!).

    这里是唯一能在 "还没升级成 WebSocket" 时拒绝别人的地方:
    回 404/401/403 都是正常 HTTP 响应, 客户端连接直接失败.
    """
    path, query = split_path(request.path)
    logger.info(
        "handshake <- {} path={} query={}", conn.request.headers.get("Host"), path, query
    )

    # (a) 路径白名单: 不认识的路径, 握手阶段就踢掉
    if path not in ROUTES:
        return conn.respond(404, f"unknown endpoint: {path}\n")

    # (b) 凭证检查: 自定义头名大小写不敏感 (CIMultiDict)
    if path == "/ws/chat":
        token = request.headers.get("X-Morey-Token")
        user = next((u for u, t in TOKENS.items() if t == token), None)
        if user is None:
            return conn.respond(401, "invalid or missing X-Morey-Token\n")
        # (c) 把认证结果带到 handler: 只能填 username 这一个字段
        conn.username = user

    return None  # None = 放行


# -------------------------------------------------------------------- handler
async def handler(ws: ServerConnection) -> None:
    path, query = split_path(ws.request.path)
    logger.info(
        "connected path={} query={} user={} peer={}",
        path,
        query,
        ws.username,
        ws.remote_address,
    )

    if path == "/ws/echo":
        async for message in ws:
            await ws.send(message)
        return

    if path == "/ws/chat":
        if ws.username is None:  # 理论上握手已经拦掉了, 兜底
            await ws.close(1008, "unauthenticated")
            return
        await ws.send(f"welcome, {ws.username}")
        async for message in ws:
            await ws.send(f"{ws.username}: {message}")
        return

    # process_request 已经挡过, 走到这儿说明路由表两边不一致
    await ws.close(1008, "unroutable")


# ------------------------------------- 需要异步校验时的正解: 先升级, 再验首帧
async def require_auth(ws: ServerConnection, timeout: float = 5.0) -> str | None:
    """
    握手阶段没法 await, 所以 "要查库/验 TOTP" 的鉴权只能这么写:
    接受连接 -> 首帧必须是一行凭证 -> 超时或不对就 close(1008).
    比握手期拒绝多花一个连接, 但能 await, 也能做限流/审计.
    """
    try:
        raw = await asyncio.wait_for(ws.recv(), timeout)
    except asyncio.TimeoutError:
        await ws.close(1008, "auth timeout")
        return None

    token = raw.decode() if isinstance(raw, (bytes, bytearray)) else raw
    # TODO(真实项目): user = await con.fetchrow("select ... where token=$1", token)
    user = next((u for u, t in TOKENS.items() if t == token.strip()), None)
    if user is None:
        await ws.close(1008, "bad token")
        return None
    return user


# ------------------------------------------------------------------ 自测脚本
async def _expect_reject(uri: str, code: int, headers: dict[str, str] | None = None) -> None:
    try:
        async with connect(uri, additional_headers=headers, proxy=None) as ws:
            await ws.recv()
        raise AssertionError(f"expected reject {code}, but connection opened: {uri}")
    except InvalidStatus as exc:
        assert exc.response.status_code == code, (uri, exc.response.status_code)
        logger.info("[ok] {} rejected with {} ({!r})", uri, code, exc.response.body[:40])


async def self_test() -> None:
    await asyncio.sleep(0.1)  # 等 server 起监听

    # 1) 未知路径 -> 404
    await _expect_reject(f"ws://{HOST}:{PORT}/ws/nope", 404)
    # 2) 已知路径但没凭证 -> 401
    await _expect_reject(f"ws://{HOST}:{PORT}/ws/chat", 401)
    # 3) 错凭证 -> 401
    await _expect_reject(
        f"ws://{HOST}:{PORT}/ws/chat", 401, {"X-Morey-Token": "nope"}
    )

    # 4) 匿名路径 + query 正常通
    async with connect(f"ws://{HOST}:{PORT}/ws/echo?room=42", proxy=None) as ws:
        await ws.send("ping")
        assert await ws.recv() == "ping"
        logger.info("[ok] /ws/echo?room=42 echo works")

    # 5) 带凭证 -> handler 里能读到 ws.username
    async with connect(
        f"ws://{HOST}:{PORT}/ws/chat", additional_headers={"X-Morey-Token": "tok-alice"}, proxy=None
    ) as ws:
        hello = await ws.recv()
        assert hello == "welcome, alice", hello
        await ws.send("hi")
        assert await ws.recv() == "alice: hi"
        logger.info("[ok] /ws/chat authenticated as alice, username propagated")

    logger.info("all checks passed")


async def main() -> None:
    async with serve(handler, HOST, PORT, process_request=process_request) as server:
        logger.info("listening on ws://{}:{}", HOST, PORT)
        try:
            await self_test()
        finally:
            server.close()


if __name__ == "__main__":
    asyncio.run(main())
