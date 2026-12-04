"""
morey.config | 配置管理以及读取
"""

from tomlkit.toml_document import TOMLDocument
from tomlkit.exceptions import NonExistentKey
#
import tomlkit
from loguru import logger
#
from morey.con import Paths
from morey.errors import ConfigError

class Config:
    """
    Config | 配置
    基于同目录下的config.toml文件
    """
    class Server:
        host:None|str = None
        port:None|int = None

def load():
    ok = False
    for _ in range(3):
        try:
            with open(Paths.config,"r",encoding='utf-8') as f:
                # doc: TOMLDocument = tomlkit.load(f)
                doc: TOMLDocument = tomlkit.loads(f.read()) # 防止编码问题(事实上我不知道这有何本质区别)
            # ---------------------------

            Config.Server.host = doc["server"]["host"]
            #
            if 0 < doc["server"]["port"] <=65535:
                Config.Server.port = doc["server"]["port"]
            else:
                raise ConfigError("The port must be between 0 and 65535...:/")
            
            # ---------------------------
            logger.opt(colors=True).info(
                "<green>[✔]</green> Config read successfully"
            )
            ok = True
            break
        except (FileNotFoundError,NonExistentKey):
            logger.opt(colors=True).warning(
                "\n"
                + "-"*10
                + "\n"
                + "<yellow>Failed to read config</yellow>\n"
                + "The config file does not exist or is corrupted.\n"
                + "Overriding default config and retrying\n"
                + "-"*10
            )
            with open(Paths.default / "config.toml","r",encoding='utf-8') as f:
                config: str = f.read()
            with open(Paths.config,"w",encoding='utf-8') as f:
                _ = f.write(config)
    if not ok:
        logger.opt(colors=True).error(
            "\n"
            + "-"*10
            + "\n"
            + "<red>Failed to read the config.</red>\n"
            + "This means that the program will use hard-coded configurations,\n"
            + "either in part or in their entirety.\n"
            + "\n"
            + "and 'src/morey/default/config.toml' is corrupted\n"
            + "or has been tampered with\n"
            + "\n"
            + "It is recommended that you manually update 'src/morey/default/config.toml'\n"
            + "by referring to the code in 'src/morey/config.py'.\n"
            + "-"*10
        )

if __name__ == "__main__":
    load()