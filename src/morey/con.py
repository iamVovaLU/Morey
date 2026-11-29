"""
morey.con | 上下文
用于存放一些一些比如根路径等东西`
需要被多个包引用但每个包不好算得东西
"""

from pathlib import Path

class Paths:
    # ----------文件----------
    config: Path = Path(__file__).resolve().parent / Path("config.toml")
    # ----------文件夹----------
    default: Path = Path(__file__).resolve().parent / "default"
    plugins: Path = Path(__file__).resolve().parent / "plugins"

if __name__ == "__main__":
    print(Paths.plugins)