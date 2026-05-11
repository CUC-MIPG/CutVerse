import hashlib
import logging
import os
import re
from pathlib import Path
from typing import Optional, Tuple

from PIL import Image
from dotenv import load_dotenv

load_dotenv()

from app.llm.run_gpt import run_gpt

logger = logging.getLogger(__name__)

_PROMPT_TEMPLATE = """Please analyze the original image I provide and complete the following tasks:

1. Based on the requirement:

{requirements}

2. Identify the target region that satisfies the requirement and determine the minimum bounding rectangle (bbox) that tightly contains the target region.

3. Output the bbox coordinates strictly in the format:

   bbox: [xmin, ymin, xmax, ymax]

Notes:

- Only output the bbox coordinates. Do not provide additional explanations.

- The bbox should exclude unrelated areas as much as possible while fully containing the required region.

- If the target region is irregular, use the smallest bounding box that covers all relevant pixels.

The image resolution is {width}:{height}.
"""


def crop_image_ai(
    img_path: str,
    requirements: str = "",
    output_dir: Optional[str] = None,
) -> str:
    """暂时弃用，因为 GPT-5.1 无法正确识别图片中的卫星图区域。"""
    """使用 GPT-5.1 获取 bbox 并据此裁剪图片。"""
    req = (requirements or "").strip()
    if not req:
        return img_path

    resolved_path = _resolve_path(img_path)
    if not resolved_path or not resolved_path.exists():
        logger.warning("截图裁剪失败，文件不存在: %s", img_path)
        return img_path

    try:
        with Image.open(resolved_path) as img:
            width, height = img.size
    except Exception as exc:
        logger.warning("无法打开图片: %s, error: %s", img_path, exc)
        return img_path

    prompt = _PROMPT_TEMPLATE.format(requirements=req, width=width, height=height)
    bbox = _request_bbox(str(resolved_path), prompt)
    if not bbox:
        return img_path

    xmin, ymin, xmax, ymax = _sanitize_bbox(bbox, width, height)
    if xmin >= xmax or ymin >= ymax:
        logger.warning("无效 bbox: %s", bbox)
        return img_path

    try:
        with Image.open(resolved_path) as img:
            cropped = img.crop((xmin, ymin, xmax, ymax))
            output_dir_path = Path(output_dir) if output_dir else resolved_path.parent
            output_dir_path.mkdir(parents=True, exist_ok=True)

            digest = hashlib.md5(f"{resolved_path}-{bbox}".encode("utf-8")).hexdigest()[:8]
            output_path = output_dir_path / f"{resolved_path.stem}_crop_{digest}{resolved_path.suffix}"
            cropped.save(output_path)
            return str(output_path)
    except Exception as exc:
        logger.warning("截图裁剪失败: %s，error=%s", img_path, exc)
        return img_path


def crop_image(
    img_path: str,
    requirements: str = "",
    output_dir: Optional[str] = None,
) -> str:
    """
    使用固定 bbox 对图片进行裁剪（不调用 AI）。

    当前实现为示例逻辑：
    - 不解析 requirements，直接按固定比例裁剪中心区域。
    - 你可以根据需要，将 bbox 改为固定像素值或从配置中读取。
    """
    resolved_path = _resolve_path(img_path)
    if not resolved_path or not resolved_path.exists():
        logger.warning("固定裁剪失败，文件不存在: %s", img_path)
        return img_path
    try:
        with Image.open(resolved_path) as img:
            width, height = img.size

            # 定值大小 xmin = 355 ymin = 230 xmax = width-535 ymax = height - 155
            xmin = 355
            ymin = 230
            xmax = width - 535
            ymax = height - 155

            cropped = img.crop((xmin, ymin, xmax, ymax))

            output_dir_path = Path(output_dir) if output_dir else resolved_path.parent
            output_dir_path.mkdir(parents=True, exist_ok=True)

            digest = hashlib.md5(f"{resolved_path}-fixed-bbox".encode("utf-8")).hexdigest()[:8]
            output_path = output_dir_path / f"{resolved_path.stem}_crop_{digest}{resolved_path.suffix}"
            cropped.save(output_path)
            return str(output_path)
    except Exception as exc:
        logger.warning("固定裁剪失败: %s，error=%s", img_path, exc)
        return img_path


def _request_bbox(image_path: str, prompt: str) -> Optional[Tuple[float, float, float, float]]:
    """调用 GPT-5.1 获取 bbox。"""
    try:
        response = run_gpt(
            messages=[
                {"role": "user", "content": [prompt]},
                {"role": "user", "content": [image_path]},
            ],
            system="You are an expert vision assistant that only returns bbox coordinates.",
            llm="gpt-5.1",
            max_tokens=256,
        )
    except Exception as exc:
        logger.warning("调用 GPT-5.1 失败: %s", exc)
        return None

    if isinstance(response, tuple):
        text = response[0]
    else:
        text = response

    if not isinstance(text, str):
        logger.warning("GPT 返回内容异常: %s", text)
        return None

    match = re.search(r"bbox:\s*\[\s*([0-9.+-eE]+)\s*,\s*([0-9.+-eE]+)\s*,\s*([0-9.+-eE]+)\s*,\s*([0-9.+-eE]+)\s*\]", text)
    if not match:
        logger.warning("未解析到 bbox，原始响应: %s", text)
        return None

    try:
        return tuple(float(match.group(i)) for i in range(1, 5))  # type: ignore[return-value]
    except ValueError as exc:
        logger.warning("bbox 解析失败: %s, error=%s", text, exc)
        return None


def _sanitize_bbox(bbox: Tuple[float, float, float, float], width: int, height: int) -> Tuple[int, int, int, int]:
    """裁剪 bbox 到图片尺寸范围内。"""
    xmin, ymin, xmax, ymax = bbox
    xmin = max(0, min(int(round(xmin)), width))
    xmax = max(0, min(int(round(xmax)), width))
    ymin = max(0, min(int(round(ymin)), height))
    ymax = max(0, min(int(round(ymax)), height))
    return xmin, ymin, xmax, ymax


def _resolve_path(img_path: str) -> Optional[Path]:
    candidate = Path(img_path)
    if candidate.is_absolute():
        return candidate

    cwd_candidate = Path(os.getcwd()) / candidate
    if cwd_candidate.exists():
        return cwd_candidate
    return candidate if candidate.exists() else None

