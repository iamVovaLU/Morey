"""
morey.errors | 自定义错误类
"""

class MoreyError(Exception):
    """Morey(这个项目)所有的自定义报错的基类"""

class UnknownError(MoreyError):
    """
    不合理的错误,意料之外
    该报错的用途为汇报本不该出现的错误以及定位位置
    """

class ConfigError(MoreyError):
    """不合理的配置项"""

# ---- Client
class ClientError(MoreyError):
    """因客户端(的行为)产生的报错"""

class FormatError(ClientError):
    """
    格式错误
    如客户端试图发送文本或不可解析的MSGPACK二进制数据
    """

class TimeoutError(ClientError):
    """
    超时
    不在规定时间内向服务器发送如 登录注册 ... 信息
    或者一些其他的
    """

class IdentityError(ClientError):
    """
    客户端登录时的信息是错误的
    """
#
class TOTPCodeError(IdentityError):
    """
    TOTPCode信息错误或过期
    """
class UserIDError(IdentityError):
    """
    不存在的UserUUID
    查无此人 :/
    """

class MaliciousClientError(ClientError):
    """
    恶意客户端

    包括不限于
        - 非人般的速度
        - 便秘般的庞大数据
        - ...
    """
