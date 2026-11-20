"""
TOTP 在握手阶段验证 - demo
==========================
规矩: 小辉只在 tests/ 里写代码, 不碰 src/morey/.
跑的姿势: .venv/bin/python tests/picows_totp_handshake_demo.py

你的思路是对的: 客户端把 username + totpCode 塞握手请求带上来, 服务端在
process_request 里验完再放行. 关键是**前提条件**:

  握手回调是同步的 -> 验 TOTP 时秘密必须是**同步就能拿到**的.
  generate_totp_code() 本身是纯同步(hashlib+hmac), 所以:
    ✅ 秘密在内存/Redis 里(启动时预热, 或登录时缓存) -> 整个 TOTP 校验
       可以 100% 放在握手阶段
    ❌ 秘密要 asyncpg 现查 -> 不能在握手阶段做(见上个 demo 的 require_auth)

凭证放哪:
  ✅ 请求头   X-Morey-User / X-Morey-Totp   -- 推荐, 不进访问日志
  🔸 路径/查询 /ws/chat/alice?code=123456   -- 能用(demo 里也实现了), 但
     nginx / 代理 / 浏览器历史都会把 URL 记下来, 等于泄漏一个 30 秒有效码

还必须处理的三件事(不然 TOTP 等于没上):
  1. 时钟漂移  -> 接受 current-1 / current / current+1 三个 step
  2. 重放攻击  -> 记录每个用户最近接受的 step, 同 step 复用直接拒
  3. 定时比较  -> hmac.compare_digest, 不用 ==
"""

from __future__ import annotations

import asyncio
import hmac
import time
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

from morey.utils.totp import generate_key, generate_totp_code

HOST = "127.0.0.1"
PORT = 8769

STEP = 30
WINDOW = 1  # 前后各容忍一个 step

# 生产环境里这就是 "内存缓存 / Redis": 启动时预热, 别在握手路径上查库
SECRETS: dict[str, str] = {"alice": generate_key(), "bob": generate_key(), "carol": generate_key()}
# 防重放: 每个用户最近一次被接受的 step
LAST_STEP: dict[str, int] = {}


def split_path(raw_path: str) -> tuple[str, dict[str, list[str]]]:
    parts = urlsplit(raw_path)
    return parts.path, parse_qs(parts.query)


def _code_for_step(secret: str, step_index: int) -> str:
    return generate_totp_code(secret, step=STEP, for_time=step_index * STEP)


def verify_totp(
    user: str,
    code: str,
    *,
    window: int = WINDOW,
    now: float | None = None,
) -> tuple[int | None, str]:
    """
    同步校验 TOTP. 返回 (命中的 step, 原因); 失败时 step 为 None.

    now 只给测试用, 真实调用不传.
    """
    secret = SECRETS.get(user)
    if secret is None:
        return None, "unknown user"

    code = code.strip()
    if len(code) != 6 or not code.isdigit():  # 先粗筛, 省得白跑 3 次 hmac
        return None, "malformed code"

    current = int((time.time() if now is None else now) // STEP)
    for delta in range(-window, window + 1):
        step_index = current + delta
        if hmac.compare_digest(_code_for_step(secret, step_index), code):
            if step_index <= LAST_STEP.get(user, -1):
                return None, "code already used"  # 重放
            LAST_STEP[user] = step_index
            return step_index, "ok"
    return None, "invalid code"


def _credentials(
    request: Request,
    path: str,
    query: dict[str, list[str]],
) -> tuple[str | None, str | None, str]:
    """支持两种带法, 返回 (user, code, 来源)."""
    user = request.headers.get("X-Morey-User")
    code = request.headers.get("X-Morey-Totp")
    if user and code:
        return user, code, "header"

    # 路径带法: /ws/chat/<user>?code=123456 (能用, 但会进日志)
    if path.startswith("/ws/chat/") and "code" in query:
        return path.rsplit("/", 1)[-1], query["code"][0], "path"
    return user, code, "none"


# ---------------------------------------------------------------- 握手前检查
def process_request(
    conn: ServerHandshakeConnection,
    request: Request,
) -> Response | None:
    path, query = split_path(request.path)

    if path != "/ws/chat" and not path.startswith("/ws/chat/"):
        return conn.respond(404, f"unknown endpoint: {path}\n")

    user, code, source = _credentials(request, path, query)
    if not user or not code:
        return conn.respond(401, "missing X-Morey-User / X-Morey-Totp\n")

    step_index, reason = verify_totp(user, code)
    if step_index is None:
        logger.warning("auth fail user={} via={} reason={}", user, source, reason)
        return conn.respond(401, f"{reason}\n")

    conn.username = user  # 唯一能带进 handler 的官方通道
    logger.info("auth ok user={} step={} via={}", user, step_index, source)
    return None


# -------------------------------------------------------------------- handler
async def handler(ws: ServerConnection) -> None:
    await ws.send(f"welcome, {ws.username}")
    async for message in ws:
        await ws.send(f"{ws.username}: {message}")


# ------------------------------------------------------------------ 自测脚本
async def expect_reject(uri: str, status: int, headers: dict[str, str] | None = None) -> str:
    try:
        async with connect(uri, additional_headers=headers, proxy=None) as ws:
            await ws.recv()
        raise AssertionError(f"expected {status} reject: {uri}")
    except InvalidStatus as exc:
        assert exc.response.status_code == status, (uri, exc.response.status_code)
        return f"[ok] {uri} -> {status}"


async def expect_ok(uri: str, headers: dict[str, str] | None, expect_user: str) -> str:
    async with connect(uri, additional_headers=headers, proxy=None) as ws:
        hello = await ws.recv()
        assert hello == f"welcome, {expect_user}", hello
        await ws.send("hi")
        assert await ws.recv() == f"{expect_user}: hi"
        return f"[ok] {uri} -> connected as {expect_user}"


async def self_test() -> None:
    await asyncio.sleep(0.1)

    def code(user: str, offset_steps: int = 0) -> str:
        now = time.time() + offset_steps * STEP
        return generate_totp_code(SECRETS[user], step=STEP, for_time=now)

    # 1) 不带凭证 -> 401
    logger.info(await expect_reject(f"ws://{HOST}:{PORT}/ws/chat", 401))
    # 2) 路径不对 -> 404
    logger.info(await expect_reject(f"ws://{HOST}:{PORT}/ws/nope", 404))
    # 3) 不存在的用户 -> 401
    logger.info(
        await expect_reject(
            f"ws://{HOST}:{PORT}/ws/chat", 401, {"X-Morey-User": "ghost", "X-Morey-Totp": "123456"}
        )
    )
    # 4) 错码 -> 401
    logger.info(
        await expect_reject(
            f"ws://{HOST}:{PORT}/ws/chat", 401, {"X-Morey-User": "alice", "X-Morey-Totp": "000000"}
        )
    )
    # 5) 正确码走 header -> 通
    alice_code = code("alice")
    logger.info(
        await expect_ok(
            f"ws://{HOST}:{PORT}/ws/chat",
            {"X-Morey-User": "alice", "X-Morey-Totp": alice_code},
            "alice",
        )
    )
    # 6) 同一个码重放 -> 401 (防重放生效)
    logger.info(
        await expect_reject(
            f"ws://{HOST}:{PORT}/ws/chat", 401, {"X-Morey-User": "alice", "X-Morey-Totp": alice_code}
        )
    )
    # 7) 走路径带法 -> 通 (bob)
    logger.info(
        await expect_ok(f"ws://{HOST}:{PORT}/ws/chat/bob?code={code('bob')}", None, "bob")
    )
    # 8) 时钟漂移: carol 用 "-1 step" 的旧码 -> 仍然通 (WINDOW=1)
    logger.info(
        await expect_ok(
            f"ws://{HOST}:{PORT}/ws/chat",
            {"X-Morey-User": "carol", "X-Morey-Totp": code("carol", -1)},
            "carol",
        )
    )
    # 9) 漂移太大: carol 用 "-3 step" 的码 -> 401
    logger.info(
        await expect_reject(
            f"ws://{HOST}:{PORT}/ws/chat",
            401,
            {"X-Morey-User": "carol", "X-Morey-Totp": code("carol", -3)},
        )
    )
    # 10) 格式不对直接拒
    logger.info(
        await expect_reject(
            f"ws://{HOST}:{PORT}/ws/chat", 401, {"X-Morey-User": "alice", "X-Morey-Totp": "12ab56"}
        )
    )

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
