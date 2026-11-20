import aiofiles
import xxhash

async def async_hash(file_path: str, chunk_size: int = 1024**2) -> str:
    """
    异步读取文件并计算与返回 xxh3_64 哈希值
    """
    hasher:xxhash.xxh3_64 = xxhash.xxh3_64()
    async with aiofiles.open(file_path, mode='rb') as f:
        while True:
            chunk = await f.read(chunk_size)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest()

if __name__ == "__main__":
    ...