import requests
import base64
import json
import os
from PIL import Image
import io
import matplotlib.pyplot as plt
import numpy as np

class IconMatcherClient:
    """图标匹配客户端，用于调用图标匹配服务器API"""
    
    def __init__(self, server_url="http://54.186.99.156:5100"):
        """
        初始化客户端
        
        Args:
            server_url: 服务器URL，默认为http://54.186.99.156:5100
        """
        self.server_url = server_url.rstrip('/')
        self.rgba_threshold = 0.91
        self.edge_threshold = 0.7
    
    def _encode_image(self, image_path_or_obj):
        """
        将图像编码为Base64字符串
        
        Args:
            image_path_or_obj: 图像路径或PIL.Image对象
            
        Returns:
            base64_str: Base64编码的图像字符串
        """
        if isinstance(image_path_or_obj, str):
            with open(image_path_or_obj, 'rb') as f:
                return base64.b64encode(f.read()).decode('utf-8')
        elif isinstance(image_path_or_obj, Image.Image):
            buffer = io.BytesIO()
            image_path_or_obj.save(buffer, format='PNG')
            return base64.b64encode(buffer.getvalue()).decode('utf-8')
        else:
            raise TypeError("image_path_or_obj必须是字符串路径或PIL.Image对象")
    
    def _decode_base64_image(self, base64_str):
        """
        将Base64字符串解码为PIL.Image对象
        
        Args:
            base64_str: Base64编码的图像字符串
            
        Returns:
            image: PIL.Image对象
        """
        image_data = base64.b64decode(base64_str)
        return Image.open(io.BytesIO(image_data))
    
    def health_check(self):
        """
        检查服务器是否正常运行
        
        Returns:
            bool: 服务器是否正常运行
        """
        try:
            response = requests.get(f"{self.server_url}/health")
            if response.status_code == 200:
                return True
            return False
        except Exception as e:
            print(f"健康检查失败: {str(e)}")
            return False
    
    def template_matching(self, image, templates_dir, edge_templates_dir=None, threshold=0.8, 
                          edge_threshold=0.7, scale=1.0, use_edge=True, iou_threshold=0.3,
                          visualize=False, save_visualization=None):
        """
        调用模板匹配API，支持CUDA和Edge两种匹配方法的融合
        
        Args:
            image: 图像路径或PIL.Image对象
            templates_dir: RGBA模板目录路径
            edge_templates_dir: 边缘模板目录路径，如果为None则不使用边缘匹配
            threshold: RGBA匹配阈值，默认为0.8
            edge_threshold: 边缘匹配阈值，默认为0.7
            scale: 缩放比例，默认为1.0
            use_edge: 是否使用边缘检测匹配，默认为True
            iou_threshold: NMS融合的IoU阈值，默认为0.3
            visualize: 是否返回可视化结果，默认为False
            save_visualization: 可视化结果保存路径，如果为None则不保存
            
        Returns:
            dict: 匹配结果
        """
        # 编码图像
        image_base64 = self._encode_image(image) # 使用调整后的 image 对象
        
        # 准备请求数据
        data = {
            "image": image_base64,
            "templates_dir": templates_dir,
            "threshold": threshold,
            "scale": scale,
            "visualize": visualize,
            "use_edge": use_edge,
            "iou_threshold": iou_threshold
        }
        
        # 添加边缘模板目录（如果指定）
        if edge_templates_dir:
            data["edge_templates_dir"] = edge_templates_dir
            data["edge_threshold"] = edge_threshold
        
        # 发送请求
        response = requests.post(f"{self.server_url}/template_matching", json=data)
        
        # 检查响应
        if response.status_code != 200:
            print(f"请求失败: {response.text}")
            return None
        
        # 解析响应
        result = response.json()
        
        # 处理可视化结果
        if visualize and 'visualization' in result:
            vis_image = self._decode_base64_image(result['visualization'])
            
            # 保存可视化结果
            if save_visualization:
                vis_image.save(save_visualization)
            
            # 将可视化图像添加到结果中
            result['visualization_image'] = vis_image
        
        return result
    
    def match_icon_at_coords(self, image, coords, templates_dir, edge_templates_dir=None, 
                             crop_size=512, threshold=0.89, edge_threshold=0.7, 
                             scale=1.0, use_edge=True, visualize: bool = False):
        """
        调用根据坐标匹配图标API，支持CUDA和Edge两种匹配方法的融合
        
        Args:
            image: 图像路径或PIL.Image对象
            coords: 坐标列表，格式为[{"x": x1, "y": y1}, ...]
            templates_dir: RGBA模板目录路径
            edge_templates_dir: 边缘模板目录路径，如果为None则不使用边缘匹配
            crop_size: 裁剪区域大小，默认为512
            threshold: RGBA匹配阈值，默认为0.89
            edge_threshold: 边缘匹配阈值，默认为0.7
            scale: 缩放比例，默认为1.0
            use_edge: 是否使用边缘检测匹配，默认为True
            visualize: 是否请求服务器生成可视化图像，默认为False
            
        Returns:
            dict: 匹配结果 (可能包含 'visualization' 键，如果 visualize=True)
        """
        
        # 加载图像对象
        if isinstance(image, str):
            img = Image.open(image)
        elif isinstance(image, Image.Image):
            img = image
        else:
            raise TypeError("image必须是字符串路径或PIL.Image对象")

        original_width, original_height = img.size
        scale_factor = 1.0

        # 调整图像大小
        if original_width != 1920:
            scale_factor = original_width / 1920.0 # 计算缩放比例
            new_height = int(original_height / scale_factor)
            img = img.resize((1920, new_height), Image.Resampling.LANCZOS)
            # 同样缩放坐标
            scaled_coords = [{"x": int(coord["x"] / scale_factor), "y": int(coord["y"] / scale_factor)} for coord in coords]
        else:
            scaled_coords = coords # 如果未缩放，则使用原始坐标

        # 编码图像
        image_base64 = self._encode_image(img)
        
        # 准备请求数据
        data = {
            "image": image_base64,
            "coords": scaled_coords, # 使用缩放后的坐标
            "templates_dir": templates_dir,
            "crop_size": crop_size,
            "threshold": threshold,
            "scale": scale,
            "use_edge": use_edge,
            "visualize": visualize
        }
        
        # 添加边缘模板目录（如果指定）
        if edge_templates_dir:
            data["edge_templates_dir"] = edge_templates_dir
            data["edge_threshold"] = edge_threshold
        
        # 发送请求
        response = requests.post(f"{self.server_url}/match_icon_at_coords", json=data)
        
        # 检查响应
        if response.status_code != 200:
            print(f"请求失败: {response.text}")
            return None
        
        # 解析响应
        result = response.json()

        # 如果图像被缩放过，将结果坐标和尺寸转换回原始尺寸
        if scale_factor != 1.0 and result and result.get('found', False) and 'position' in result and 'size' in result:
            # 确保 position 和 size 是列表或元组
            if isinstance(result['position'], (list, tuple)) and len(result['position']) == 2:
                 result['position'][0] = int(result['position'][0] * scale_factor)
                 result['position'][1] = int(result['position'][1] * scale_factor)
            if isinstance(result['size'], (list, tuple)) and len(result['size']) == 2:
                 result['size'][0] = int(result['size'][0] * scale_factor)
                 result['size'][1] = int(result['size'][1] * scale_factor)
        # test
        print("###########################################################################")
        print(f"result: {result}", "scale_factor: ", scale_factor, "data['templates_dir']: ", data['templates_dir'], "data['edge_templates_dir']: ", data['edge_templates_dir'])
        print("###########################################################################")
        return result
    
    def match_with_template(self, image, templates, software_name=None, mode="rgba", 
                            threshold=0.8, visualize=False, save_visualization=None, 
                            group_rgba_threshold=0.91, group_edge_threshold=0.7):
        """
        使用直接提供的模板进行匹配，无需服务器端文件
        
        Args:
            image: 图像路径或PIL.Image对象
            templates: 模板列表，每个模板是一个字典，包含'name'和'image'字段
                      {'name': '模板名称', 'image': 模板路径或PIL.Image对象}
            mode: 匹配模式，可选"rgba"或"edge"
            threshold: 匹配阈值，默认为"edge"0.7，"rgba"0.9
            visualize: 是否返回可视化结果，默认为False
            save_visualization: 可视化结果保存路径，如果为None则不保存
            
        Returns:
            dict: 匹配结果
        """
        # 编码图像
        image_base64 = self._encode_image(image)
        
        # 编码所有模板
        encoded_templates = []
        for template in templates:
            template_name = template['name']
            icon_name = template['name']
            template_image = template['image']
            template_base64 = self._encode_image(template_image)
            
            encoded_templates.append({
                'name': template_name,
                'image': template_base64
            })
        print("###########################################################################")
        print(f"icon_name: {icon_name}")
        print("###########################################################################")
        # 准备请求数据
        data = {
            "icon_name": icon_name,
            "software_name": software_name,
            "image": image_base64,
            "templates": encoded_templates,
            "mode": mode,
            "threshold": threshold,
            "visualize": visualize,
            "group_rgba_threshold": group_rgba_threshold,
            "group_edge_threshold": group_edge_threshold
        }
        
        # 发送请求
        response = requests.post(f"{self.server_url}/match_with_template", json=data)
        
        # 检查响应
        if response.status_code != 200:
            print(f"请求失败: {response.text}")
            return None
        
        # 解析响应
        result = response.json()

        # print(f"icon matching server result: {result}")
        
        # 处理可视化结果
        if visualize and 'visualization' in result:
            vis_image = self._decode_base64_image(result['visualization'])
            
            # 保存可视化结果
            if save_visualization:
                vis_image.save(save_visualization)
            
            # 将可视化图像添加到结果中
            result['visualization_image'] = vis_image
        
        return result
    
    def display_matches(self, image, matches, figsize=(15, 10)):
        """
        显示匹配结果
        
        Args:
            image: 图像路径或PIL.Image对象
            matches: 匹配结果列表
            figsize: 图像大小，默认为(15, 10)
        """
        # 加载图像
        if isinstance(image, str):
            img = Image.open(image)
        elif isinstance(image, Image.Image):
            img = image
        else:
            raise TypeError("image必须是字符串路径或PIL.Image对象")
        
        # 转换为numpy数组
        img_np = np.array(img)
        
        # 创建matplotlib图像
        plt.figure(figsize=figsize)
        plt.imshow(img_np)
        
        # 为不同方法设置不同颜色
        colors = {
            'cuda': 'red',
            'rgba': 'red',
            'edge': 'green',
            'unknown': 'blue'
        }
        
        # 绘制匹配结果
        for match in matches:
            x, y = match['position']
            width, height = match['size']
            template_name = match['template']
            score = match['score']
            method = match.get('method', 'unknown')
            
            # 获取颜色
            color = colors.get(method, 'blue')
            
            # 绘制矩形框
            plt.gca().add_patch(plt.Rectangle((x, y), width, height, 
                                             fill=False, edgecolor=color, linewidth=2))
            
            # 添加标签
            plt.text(x, y-10, f"{template_name}: {score:.2f} ({method})", 
                    color='white', backgroundcolor=color, fontsize=8)
        
        plt.title(f"匹配到 {len(matches)} 个图标")
        plt.axis('off')
        plt.tight_layout()
        plt.show()

# 使用示例
if __name__ == "__main__":
    # 创建客户端
    client = IconMatcherClient()
    
    # 检查服务器是否正常运行
    if not client.health_check():
        print("服务器未运行，请先启动服务器")
        exit(1)
    
    image_path = "/mnt/efs/test_icon.png"
    template1_path = "/mnt/efs/icon_template/star_rail/groups/star_raill_charactor/rgba/Black Swan.png"
    
    templates = [
        {'name': 'Black Swan', 'image': template1_path},
    ]
    import time
    # 使用RGBA模式
    time_start = time.time()
    rgba_result = client.match_with_template(
        image=image_path,
        templates=templates,
        software_name="star_rail",
        # mode="edge",
        mode="rgba",
        threshold=0.91,
        visualize=True,
        save_visualization="/home/ubuntu/workspace/oymy/teachmode_actor/icon_matcher_test.png"
    )
    time_end = time.time()
    print(f"RGBA模式匹配时间: {time_end - time_start} 秒")

    print(f"rgba_result: {rgba_result['matches']}")

    # # 使用Edge模式
    # time_start = time.time()
    # edge_result = client.match_with_template(
    #     image=image_path,
    #     templates=templates,
    #     mode="edge",
    #     threshold=0.7,
    #     visualize=True,
    #     save_visualization=os.path.join(os.path.dirname(image_path), "edge_match.png")
    # # )
    # time_end = time.time()
    # print(f"Edge模式匹配时间: {time_end - time_start} 秒")
    # 打印结果
    if rgba_result:
        print(f"RGBA模式找到 {rgba_result['count']} 个匹配")
    # if edge_result:
    #     print(f"Edge模式找到 {edge_result['count']} 个匹配") 