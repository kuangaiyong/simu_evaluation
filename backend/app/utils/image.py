"""
图片加载工具

支持从 URL 或本地路径加载图片，以及将 base64 图片保存到文件系统。
"""

import base64
import re
import uuid
from io import BytesIO
from pathlib import Path

import httpx
from PIL import Image

from app.core.config import get_settings


async def load_image(url_or_path: str) -> Image.Image:
    """
    加载图片，支持:
    - base64 Data URL（data:image/...;base64,...）
    - HTTP/HTTPS URL
    - 本地文件路径
    - 相对于 upload_dir 的路径
    """
    # base64 Data URL（前端 FileReader.readAsDataURL 产生的格式）
    if url_or_path.startswith("data:image/"):
        _, b64data = url_or_path.split(",", 1)
        return Image.open(BytesIO(base64.b64decode(b64data))).convert("RGB")

    if url_or_path.startswith(("http://", "https://")):
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(url_or_path)
            resp.raise_for_status()
            return Image.open(BytesIO(resp.content)).convert("RGB")

    # 本地路径
    path = Path(url_or_path)

    # /uploads/xxx.jpg 格式 → 映射到 upload_dir 下的实际文件
    if url_or_path.startswith("/uploads/"):
        filename = url_or_path.replace("/uploads/", "", 1)
        path = Path(get_settings().upload_dir) / filename
    elif not path.is_absolute():
        path = Path(get_settings().upload_dir) / url_or_path

    if not path.exists():
        raise FileNotFoundError(f"图片文件不存在: {path}")

    return Image.open(path).convert("RGB")


def save_base64_image(data_url: str) -> str:
    """
    将 base64 Data URL 保存为文件，返回相对于 upload_dir 的路径。

    如果输入不是 base64 Data URL，直接原样返回（URL 或已有路径）。
    """
    if not data_url.startswith("data:image/"):
        return data_url

    # 提取 MIME 类型 → 文件扩展名
    match = re.match(r"data:image/(\w+);base64,", data_url)
    ext = match.group(1) if match else "png"
    if ext == "jpeg":
        ext = "jpg"

    # 解码
    _, b64data = data_url.split(",", 1)
    image_bytes = base64.b64decode(b64data)

    # 保存到 upload_dir
    upload_dir = Path(get_settings().upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{uuid.uuid4().hex}.{ext}"
    filepath = upload_dir / filename
    filepath.write_bytes(image_bytes)

    # 返回相对路径（DB 存储用）
    return filename
