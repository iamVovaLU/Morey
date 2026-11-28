import msgpack

data = [1, 2, 3, {"name": "Alice"}]

# 序列化：将 Python 对象转为字节
packed_data = msgpack.packb(data)
print(packed_data)  # 输出二进制字节，如 b'\x93\x01\x02\x03...'

# 反序列化：将字节还原为 Python 对象
unpacked_data = msgpack.unpackb(packed_data)
print(unpacked_data)  # 输出: [1, 2, 3, {'name': 'Alice'}]