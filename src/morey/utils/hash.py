import aiofiles
import xxhash

async def async_hash(file_path: str, chunk_size: int = 1024**2) -> str:
    """
    异步读取文件并计算与返回 xxh3_64 哈希值

    [TODO] 顺带一提这是个蠢办法,因为正确做法是协议个同步的函数后扔到线程池去进行XXHASH
    只是我还没用到这个功能所以我还没打算改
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