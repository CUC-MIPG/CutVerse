"""
导出 AutoCAD 图纸中的所有图形元素
获取详细的几何信息用于复刻图纸
"""
from autocad_controller import AutoCADController
import json
import math


class DrawingElementsExporter:
    """图形元素导出器"""
    
    def __init__(self):
        self.cad = AutoCADController()
        self.elements = []
        
    def connect(self):
        """连接到 AutoCAD"""
        return self.cad.connect()
    
    def export_all_elements(self, layer_filter=None):
        """
        导出所有图形元素
        
        Args:
            layer_filter: 图层过滤器，如果指定则只导出该图层的元素
        
        Returns:
            list: 所有元素的详细信息列表
        """
        self.elements = []
        
        print(f"\n开始导出图形元素...")
        total = self.cad.model_space.Count
        print(f"模型空间中共有 {total} 个实体")
        
        count = 0
        for entity in self.cad.model_space:
            try:
                # 图层过滤
                if layer_filter and entity.Layer != layer_filter:
                    continue
                
                # 根据实体类型提取信息
                element_info = self._extract_entity_info(entity)
                
                if element_info:
                    self.elements.append(element_info)
                    count += 1
                    
                    # 进度显示
                    if count % 100 == 0:
                        print(f"  已处理 {count} 个实体...")
                        
            except Exception as e:
                print(f"  ⚠️ 处理实体时出错: {e}")
                continue
        
        print(f"✅ 成功导出 {len(self.elements)} 个图形元素")
        return self.elements
    
    def _extract_entity_info(self, entity):
        """提取单个实体的详细信息"""
        try:
            entity_type = entity.ObjectName
            
            # 通用属性
            base_info = {
                'type': entity_type,
                'layer': entity.Layer,
                'color': entity.Color,
                'linetype': entity.Linetype if hasattr(entity, 'Linetype') else 'ByLayer',
            }
            
            # 根据类型提取特定信息
            if entity_type == 'AcDbLine':
                return self._extract_line(entity, base_info)
            
            elif entity_type == 'AcDbCircle':
                return self._extract_circle(entity, base_info)
            
            elif entity_type == 'AcDbArc':
                return self._extract_arc(entity, base_info)
            
            elif entity_type in ['AcDbPolyline', 'AcDbLWPolyline', 'AcDb2dPolyline', 'AcDb3dPolyline']:
                return self._extract_polyline(entity, base_info)
            
            elif entity_type == 'AcDbText':
                return self._extract_text(entity, base_info)
            
            elif entity_type == 'AcDbMText':
                return self._extract_mtext(entity, base_info)
            
            elif entity_type == 'AcDbBlockReference':
                return self._extract_block(entity, base_info)
            
            elif entity_type == 'AcDbEllipse':
                return self._extract_ellipse(entity, base_info)
            
            elif entity_type == 'AcDbSpline':
                return self._extract_spline(entity, base_info)
            
            elif entity_type == 'AcDbHatch':
                return self._extract_hatch(entity, base_info)
            
            elif 'Dimension' in entity_type:
                return self._extract_dimension(entity, base_info)
            
            else:
                # 未知类型，记录基本信息
                base_info['geometry'] = 'unknown'
                return base_info
                
        except Exception as e:
            print(f"  ⚠️ 提取实体信息失败 ({entity_type}): {e}")
            return None
    
    def _extract_line(self, entity, base_info):
        """提取直线信息"""
        start = entity.StartPoint
        end = entity.EndPoint
        
        base_info['geometry'] = {
            'start_point': [start[0], start[1], start[2]],
            'end_point': [end[0], end[1], end[2]],
            'length': entity.Length,
        }
        base_info['type_name'] = '直线'
        return base_info
    
    def _extract_circle(self, entity, base_info):
        """提取圆信息"""
        center = entity.Center
        
        base_info['geometry'] = {
            'center': [center[0], center[1], center[2]],
            'radius': entity.Radius,
            'diameter': entity.Diameter,
            'circumference': entity.Circumference,
        }
        base_info['type_name'] = '圆'
        return base_info
    
    def _extract_arc(self, entity, base_info):
        """提取圆弧信息"""
        center = entity.Center
        
        base_info['geometry'] = {
            'center': [center[0], center[1], center[2]],
            'radius': entity.Radius,
            'start_angle_rad': entity.StartAngle,
            'end_angle_rad': entity.EndAngle,
            'start_angle_deg': math.degrees(entity.StartAngle),
            'end_angle_deg': math.degrees(entity.EndAngle),
            'length': entity.ArcLength if hasattr(entity, 'ArcLength') else None,
        }
        base_info['type_name'] = '圆弧'
        return base_info
    
    def _extract_polyline(self, entity, base_info):
        """提取多段线信息"""
        try:
            # 获取顶点坐标
            vertices = []
            coords = entity.Coordinates
            
            # 坐标数组是平铺的 [x1, y1, x2, y2, ...]
            for i in range(0, len(coords), 2):
                vertices.append([coords[i], coords[i+1]])
            
            base_info['geometry'] = {
                'vertices': vertices,
                'closed': entity.Closed if hasattr(entity, 'Closed') else False,
                'length': entity.Length if hasattr(entity, 'Length') else None,
            }
            base_info['type_name'] = '多段线'
            return base_info
            
        except Exception as e:
            print(f"  ⚠️ 提取多段线失败: {e}")
            return None
    
    def _extract_text(self, entity, base_info):
        """提取文字信息"""
        position = entity.InsertionPoint
        
        base_info['geometry'] = {
            'text': entity.TextString,
            'position': [position[0], position[1], position[2]],
            'height': entity.Height,
            'rotation_deg': math.degrees(entity.Rotation) if hasattr(entity, 'Rotation') else 0,
            'alignment': entity.Alignment if hasattr(entity, 'Alignment') else 0,
        }
        base_info['type_name'] = '文字'
        return base_info
    
    def _extract_mtext(self, entity, base_info):
        """提取多行文字信息"""
        position = entity.InsertionPoint
        
        base_info['geometry'] = {
            'text': entity.TextString,
            'position': [position[0], position[1], position[2]],
            'height': entity.Height,
            'width': entity.Width if hasattr(entity, 'Width') else None,
            'rotation_deg': math.degrees(entity.Rotation) if hasattr(entity, 'Rotation') else 0,
        }
        base_info['type_name'] = '多行文字'
        return base_info
    
    def _extract_block(self, entity, base_info):
        """提取块参照信息"""
        position = entity.InsertionPoint
        
        base_info['geometry'] = {
            'name': entity.Name,
            'position': [position[0], position[1], position[2]],
            'scale_x': entity.XScaleFactor if hasattr(entity, 'XScaleFactor') else 1,
            'scale_y': entity.YScaleFactor if hasattr(entity, 'YScaleFactor') else 1,
            'scale_z': entity.ZScaleFactor if hasattr(entity, 'ZScaleFactor') else 1,
            'rotation_deg': math.degrees(entity.Rotation) if hasattr(entity, 'Rotation') else 0,
        }
        base_info['type_name'] = '块参照'
        return base_info
    
    def _extract_ellipse(self, entity, base_info):
        """提取椭圆信息"""
        center = entity.Center
        
        base_info['geometry'] = {
            'center': [center[0], center[1], center[2]],
            'major_radius': entity.MajorRadius if hasattr(entity, 'MajorRadius') else None,
            'minor_radius': entity.MinorRadius if hasattr(entity, 'MinorRadius') else None,
        }
        base_info['type_name'] = '椭圆'
        return base_info
    
    def _extract_spline(self, entity, base_info):
        """提取样条曲线信息"""
        try:
            control_points = []
            # 样条曲线比较复杂，这里只获取基本信息
            base_info['geometry'] = {
                'degree': entity.Degree if hasattr(entity, 'Degree') else None,
                'control_points_count': entity.NumberOfControlPoints if hasattr(entity, 'NumberOfControlPoints') else 0,
            }
            base_info['type_name'] = '样条曲线'
            return base_info
        except:
            return None
    
    def _extract_hatch(self, entity, base_info):
        """提取填充信息"""
        base_info['geometry'] = {
            'pattern_name': entity.PatternName if hasattr(entity, 'PatternName') else 'SOLID',
            'pattern_type': entity.PatternType if hasattr(entity, 'PatternType') else 0,
        }
        base_info['type_name'] = '填充'
        return base_info
    
    def _extract_dimension(self, entity, base_info):
        """提取标注信息"""
        try:
            base_info['geometry'] = {
                'measurement': entity.Measurement if hasattr(entity, 'Measurement') else None,
                'text_override': entity.TextOverride if hasattr(entity, 'TextOverride') else '',
            }
            base_info['type_name'] = '标注'
            return base_info
        except:
            return None
    
    def save_to_json(self, filename='drawing_elements.json'):
        """保存到 JSON 文件"""
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(self.elements, f, ensure_ascii=False, indent=2)
            print(f"\n✅ 数据已保存到: {filename}")
            return True
        except Exception as e:
            print(f"\n❌ 保存失败: {e}")
            return False
    
    def save_to_python(self, filename='drawing_elements.py'):
        """保存为 Python 代码格式（方便直接使用）"""
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write("# AutoCAD 图纸元素数据\n")
                f.write("# 自动生成的文件\n\n")
                f.write("drawing_elements = ")
                
                # 使用 pprint 格式化输出
                import pprint
                f.write(pprint.pformat(self.elements, width=100))
                
            print(f"✅ Python 代码已保存到: {filename}")
            return True
        except Exception as e:
            print(f"❌ 保存失败: {e}")
            return False
    
    def print_summary(self):
        """打印导出摘要"""
        if not self.elements:
            print("\n没有导出任何元素")
            return
        
        print("\n" + "=" * 70)
        print("导出摘要")
        print("=" * 70)
        
        # 按类型统计
        type_count = {}
        for elem in self.elements:
            type_name = elem.get('type_name', elem['type'])
            type_count[type_name] = type_count.get(type_name, 0) + 1
        
        print(f"\n总计导出: {len(self.elements)} 个元素")
        print("\n元素类型分布:")
        for type_name, count in sorted(type_count.items(), key=lambda x: x[1], reverse=True):
            percentage = (count / len(self.elements) * 100)
            print(f"  {type_name:<12} : {count:>6} 个  ({percentage:>5.1f}%)")
        
        # 按图层统计
        layer_count = {}
        for elem in self.elements:
            layer = elem.get('layer', 'Unknown')
            layer_count[layer] = layer_count.get(layer, 0) + 1
        
        print(f"\n图层分布:")
        for layer, count in sorted(layer_count.items(), key=lambda x: x[1], reverse=True)[:10]:
            percentage = (count / len(self.elements) * 100)
            print(f"  {layer:<20} : {count:>6} 个  ({percentage:>5.1f}%)")
        
        if len(layer_count) > 10:
            print(f"  ... 还有 {len(layer_count) - 10} 个图层")
        
        print("=" * 70)
    
    def print_sample_elements(self, n=5):
        """打印前 n 个元素的详细信息（示例）"""
        if not self.elements:
            return
        
        print("\n" + "=" * 70)
        print(f"示例元素 (前 {min(n, len(self.elements))} 个)")
        print("=" * 70)
        
        for i, elem in enumerate(self.elements[:n]):
            print(f"\n[{i+1}] {elem.get('type_name', elem['type'])}")
            print(f"  图层: {elem['layer']}")
            print(f"  颜色: {elem['color']}")
            
            if 'geometry' in elem and isinstance(elem['geometry'], dict):
                print(f"  几何信息:")
                for key, value in elem['geometry'].items():
                    if isinstance(value, list) and len(value) > 0:
                        if isinstance(value[0], list):
                            print(f"    {key}: {len(value)} 个点")
                        else:
                            print(f"    {key}: [{value[0]:.2f}, {value[1]:.2f}, ...]")
                    elif isinstance(value, (int, float)):
                        print(f"    {key}: {value:.2f}")
                    else:
                        print(f"    {key}: {value}")
        
        print("=" * 70)


def generate_replication_code(elements, output_file='replicate_drawing.py'):
    """
    生成用于复刻图纸的 Python 代码
    
    Args:
        elements: 元素列表
        output_file: 输出文件名
    """
    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write('"""\n')
            f.write('自动生成的图纸复刻代码\n')
            f.write('使用 AutoCAD COM 接口复刻原图纸\n')
            f.write('"""\n\n')
            f.write('from autocad_controller import AutoCADController\n')
            f.write('import math\n\n\n')
            f.write('def replicate_drawing():\n')
            f.write('    """复刻图纸的所有元素"""\n')
            f.write('    \n')
            f.write('    # 连接到 AutoCAD\n')
            f.write('    cad = AutoCADController()\n')
            f.write('    if not cad.connect():\n')
            f.write('        print("无法连接到 AutoCAD")\n')
            f.write('        return\n')
            f.write('    \n')
            f.write(f'    print("开始复刻图纸，共 {len(elements)} 个元素...")\n')
            f.write('    \n')
            f.write('    count = 0\n')
            f.write('    \n')
            
            # 生成绘制代码
            for i, elem in enumerate(elements):
                f.write(f'    # 元素 {i+1}: {elem.get("type_name", elem["type"])}\n')
                
                # 设置图层
                f.write(f'    try:\n')
                f.write(f'        cad.set_active_layer("{elem["layer"]}")\n')
                f.write(f'    except:\n')
                f.write(f'        pass  # 图层不存在则使用当前图层\n')
                
                # 根据类型生成绘制代码
                geom = elem.get('geometry', {})
                
                if elem['type'] == 'AcDbLine' and isinstance(geom, dict):
                    start = geom['start_point']
                    end = geom['end_point']
                    f.write(f'    cad.draw_line(\n')
                    f.write(f'        ({start[0]}, {start[1]}, {start[2]}),\n')
                    f.write(f'        ({end[0]}, {end[1]}, {end[2]})\n')
                    f.write(f'    )\n')
                
                elif elem['type'] == 'AcDbCircle' and isinstance(geom, dict):
                    center = geom['center']
                    radius = geom['radius']
                    f.write(f'    cad.draw_circle(\n')
                    f.write(f'        ({center[0]}, {center[1]}, {center[2]}),\n')
                    f.write(f'        {radius}\n')
                    f.write(f'    )\n')
                
                elif elem['type'] == 'AcDbArc' and isinstance(geom, dict):
                    center = geom['center']
                    radius = geom['radius']
                    start_deg = geom['start_angle_deg']
                    end_deg = geom['end_angle_deg']
                    f.write(f'    cad.draw_arc(\n')
                    f.write(f'        ({center[0]}, {center[1]}, {center[2]}),\n')
                    f.write(f'        {radius},\n')
                    f.write(f'        {start_deg},\n')
                    f.write(f'        {end_deg}\n')
                    f.write(f'    )\n')
                
                elif elem['type'] == 'AcDbText' and isinstance(geom, dict):
                    pos = geom['position']
                    text = geom['text']
                    height = geom['height']
                    f.write(f'    cad.add_text(\n')
                    f.write(f'        "{text}",\n')
                    f.write(f'        ({pos[0]}, {pos[1]}, {pos[2]}),\n')
                    f.write(f'        {height}\n')
                    f.write(f'    )\n')
                
                else:
                    f.write(f'    # TODO: 暂不支持自动复刻 {elem["type"]}\n')
                    f.write(f'    pass\n')
                
                f.write(f'    count += 1\n')
                f.write(f'    if count % 100 == 0:\n')
                f.write(f'        print(f"已绘制 {{count}} 个元素...")\n')
                f.write(f'    \n')
            
            f.write('    print(f"\\n✅ 复刻完成！共绘制 {count} 个元素")\n')
            f.write('    cad.zoom_extents()\n')
            f.write('\n\n')
            f.write('if __name__ == "__main__":\n')
            f.write('    replicate_drawing()\n')
        
        print(f"\n✅ 复刻代码已生成: {output_file}")
        print(f"   运行 'python {output_file}' 即可在新图纸中复刻")
        return True
        
    except Exception as e:
        print(f"\n❌ 生成代码失败: {e}")
        return False


def main():
    """主函数"""
    print("=" * 70)
    print(" " * 15 + "AutoCAD 图纸元素导出工具")
    print("=" * 70)
    print("\n此工具将导出当前 AutoCAD 图纸中所有元素的详细信息")
    print("包括：直线、圆、圆弧、多段线、文字、块等")
    print("\n请确保：")
    print("  1. AutoCAD 已经打开")
    print("  2. 要导出的图纸已打开")
    print()
    
    input("按回车键开始...")
    
    # 创建导出器
    exporter = DrawingElementsExporter()
    
    # 连接到 AutoCAD
    if not exporter.connect():
        print("\n❌ 连接失败！")
        return
    
    print("\n✅ 连接成功！")
    
    # 询问是否过滤图层
    print("\n是否只导出特定图层？")
    choice = input("输入图层名称（直接回车表示导出所有图层）: ").strip()
    layer_filter = choice if choice else None
    
    # 导出所有元素
    elements = exporter.export_all_elements(layer_filter)
    
    if not elements:
        print("\n没有找到任何元素！")
        return
    
    # 打印摘要
    exporter.print_summary()
    
    # 打印示例
    exporter.print_sample_elements(5)
    
    # 保存选项
    print("\n" + "=" * 70)
    print("保存选项:")
    print("  1. 保存为 JSON 文件 (适合数据交换)")
    print("  2. 保存为 Python 文件 (适合程序使用)")
    print("  3. 生成复刻代码 (自动生成绘制代码)")
    print("  4. 全部保存")
    print("  0. 不保存")
    print("=" * 70)
    
    choice = input("\n请选择 [0-4]: ").strip()
    
    if choice == '1':
        filename = input("输入 JSON 文件名 (直接回车使用默认): ").strip()
        exporter.save_to_json(filename if filename else 'drawing_elements.json')
    
    elif choice == '2':
        filename = input("输入 Python 文件名 (直接回车使用默认): ").strip()
        exporter.save_to_python(filename if filename else 'drawing_elements.py')
    
    elif choice == '3':
        filename = input("输入复刻代码文件名 (直接回车使用默认): ").strip()
        generate_replication_code(elements, filename if filename else 'replicate_drawing.py')
    
    elif choice == '4':
        print("\n正在保存所有格式...")
        exporter.save_to_json('drawing_elements.json')
        exporter.save_to_python('drawing_elements.py')
        generate_replication_code(elements, 'replicate_drawing.py')
        print("\n✅ 所有文件已保存！")
    
    print("\n" + "=" * 70)
    print("完成！")
    print("=" * 70)


if __name__ == "__main__":
    main()

