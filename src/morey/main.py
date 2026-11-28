"""
morey.main | 入口
"""

def main() -> None:
    from morey.config import load as config_load
    config_load()
    from morey.config import Config

    from morey.websocket.core import run
    import uvloop
    uvloop.run(
        run(
            host=Config.Server.host or "localhost",
            port=Config.Server.port or 12130
        )
    )
