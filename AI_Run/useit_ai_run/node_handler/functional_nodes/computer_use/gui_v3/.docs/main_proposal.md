我的目标是在目前的ai run 模型的基础上，用最小修改，实现一个能进行online test的benchmark。我在d:\develop\Useit-New\AI  
  _Run\useit_ai_run\node_handler\functional_nodes\computer_use\gui_v3\benchmark这个文件夹下已经构建了一个结构，大致是d  
  :\develop\Useit-New\AI_Run\useit_ai_run\node_handler\functional_nodes\computer_use\gui_v3\handler_v2.py               
  当这个判定为benchmark后，会根据model名称自动导向对应的d:\develop\Useit-New\AI_Run\useit_ai_run\node_handler\function  
  al_nodes\computer_use\gui_v3\benchmark\mm_agent\uitars15 这个agent。 其中，大概的形式是在尽可能不动这种agent          
  file的基础上，做好前处理（适配其输入），和后处理（将其vlm的输出适配到我们自己的local engine）


  screenshot.png (压缩后, img_w × img_h)
        ↓  发给 UITars 模型
UITars 输出 <point>x y</point>  (0-1000 归一化)
        ↓  parse_action_to_structure_output(factor=1000, img_h, img_w, "uitars")
           UITars 分支: float_num = coord / 1000  →  0-1 相对值
           (img_h/img_w 传入正确，qwen25vl 会用到，uitars 当前不影响解析但参数正确)
        ↓  _box_to_screen_px(rel, screen_w, screen_h)
           x_px = rel_x × screen_w
           y_px = rel_y × screen_h
        ↓  UnifiedPlannerOutput  CoordinateSystem.SCREEN_PIXEL