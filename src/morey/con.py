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

"""
在Windows上不可用以及文件句柄问题,但并未打算修复

事实上con.py这个文件名会出现问题
在Windows下con作为文件名会出现很大问题
这导致我试图在Windows运行和解压我在Linux下开发的该项目出现了问题
其次还有文件编码问题比如配置文件在Windows下得到异常配置值
-
但是我不愿意修改这个问题
因为适配Windows对我来说是困难的我不知道除了这几个问题外还有多少问题
加上因为依赖uvloop该项目最好是运行在Linux下,因为该项目本身就是一个服务项目
他本就应该跑在Linux之上
-
但是归根结底还是我太懒了
因为这些都有相对的解决办法
写回退 写可选依赖 写容错+去违规字符 改文件名
或许我偶尔无聊会改好的
"""