import xxhash

def xxhash_sync(file_path: str, chunk_size: int = 1024**2) -> str:
    """
    同步分块读取文件并计算与最终返回 xxh3_64 哈希值
    """
    hasher:xxhash.xxh3_64 = xxhash.xxh3_64()
    with open(file_path, mode='rb') as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest()

if __name__ == "__main__":
    ...