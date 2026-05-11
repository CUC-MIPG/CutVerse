"""
ExportNode 测试脚本
"""

import asyncio
import os
from pathlib import Path

from app.services.nodes.export_node import ExportNode, ExportNodeConfig

async def test_export_node():
    print("=" * 60)
    print("ExportNode 测试")
    print("=" * 60)
    
    # 1. 准备测试数据
    # 获取一张真实存在的图片用于测试
    import shutil
    test_img_dir = Path("test_images")
    test_img_dir.mkdir(exist_ok=True)
    # 创建一个简单的红色测试图片
    from PIL import Image
    img = Image.new('RGB', (100, 100), color = 'red')
    img.save(test_img_dir / "test.png")
    img_path = str(test_img_dir / "test.png").replace("\\", "/")

    test_md = f"""# 渠道比选报告 (测试版)

## 1. 列表图片测试 (关键)
这里模拟 RAG 生成的那种格式：

- **图片展示**：
- ![{img_path}]({img_path})
* ![{img_path}]({img_path})

## 2. 混合内容测试
这里有一段文字，中间插了一张图 ![{img_path}]({img_path})，看看效果。

## 3. 普通图片测试
![独立图片]({img_path})

## 4. 附件协议测试
(注：需要确保 backend/app/.cache 存在图片才能测试 attachment 协议，这里跳过)
"""
    
    # 2. 创建节点
    config = ExportNodeConfig(
        output_dir="test_exports",
        filename_template="test_report_{timestamp}.docx",
        image_width_inches=2.0  # 测试小一点的图片
    )
    node = ExportNode(config)
    
    print(f"输出目录: {node.output_dir}")
    
    # 3. 执行导出
    print("\n[开始导出...]")
    async for event in node.run(test_md):
        print(event)
        
    print("\n✅ 测试完成")

if __name__ == "__main__":
    asyncio.run(test_export_node())

