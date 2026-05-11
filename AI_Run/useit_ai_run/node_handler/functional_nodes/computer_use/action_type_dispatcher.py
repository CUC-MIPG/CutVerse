"""
Computer Use Action Type 分发器

根据节点的 action_type 字段分发到不同的处理器：
- gui: 通用 GUI 操作（使用 OAI Operator / Claude Computer Use 等）
- autocad: AutoCAD 专用操作
- excel: Excel 专用操作  
- word: Word 专用操作

节点数据格式示例：
{
    "data": {
        "type": "computer-use",
        "action_type": "gui",  # 或 "autocad", "excel", "word"
        "model": "openai-computer-use-preview",
        ...
    }
}
"""

from typing import Dict, Any, Optional, AsyncGenerator, List
from enum import Enum

from useit_ai_run.utils.logger_utils import LoggerUtils

logger = LoggerUtils(component_name="ActionTypeDispatcher")


class ActionType(Enum):
    """支持的 action_type 类型"""
    GUI = "gui"
    AUTOCAD = "autocad"
    EXCEL = "excel"
    WORD = "word"
    
    @classmethod
    def from_string(cls, value: str) -> "ActionType":
        """从字符串转换为 ActionType，默认返回 GUI"""
        if not value:
            return cls.GUI
        
        value_lower = value.lower().strip()
        for action_type in cls:
            if action_type.value == value_lower:
                return action_type
        
        logger.logger.warning(f"Unknown action_type '{value}', falling back to 'gui'")
        return cls.GUI


def get_action_type_from_node(current_node_dict: Dict[str, Any]) -> ActionType:
    """
    从节点字典中提取 action_type

    Args:
        current_node_dict: 节点配置字典

    Returns:
        ActionType 枚举值
    """
    data = current_node_dict.get("data", {})
    action_type_str = data.get("action_type", "gui")
    return ActionType.from_string(action_type_str)


def get_model_from_node(current_node_dict: Dict[str, Any]) -> str:
    """
    从节点字典中提取 model 配置

    Args:
        current_node_dict: 节点配置字典

    Returns:
        模型名称字符串
    """
    data = current_node_dict.get("data", {})
    model = data.get("model", "openai-computer-use-preview")
    
    # 模型名称映射（兼容不同的命名方式）
    model_mapping = {
        "openai-computer-use-preview": "oai-operator",
        "oai-operator": "oai-operator",
        "claude-computer-use": "claude-computer-use",
        "claude": "claude-computer-use",
        "uia-ocr-llm": "uia-ocr-llm",
        "ui-tars": "ui-tars",
    }
    
    return model_mapping.get(model.lower(), "oai-operator")


class ActionTypeDispatcher:
    """
    Action Type 分发器
    
    根据节点的 action_type 分发到对应的处理器
    """
    
    def __init__(self):
        self._handlers = {}
        self._register_default_handlers()
    
    def _register_default_handlers(self):
        """注册默认处理器"""
        # GUI 处理器（默认）
        self._handlers[ActionType.GUI] = self._handle_gui
        
        # AutoCAD 处理器（待实现）
        self._handlers[ActionType.AUTOCAD] = self._handle_autocad
        
        # Excel 处理器（待实现）
        self._handlers[ActionType.EXCEL] = self._handle_excel
        
        # Word 处理器（待实现）
        self._handlers[ActionType.WORD] = self._handle_word
    
    def register_handler(self, action_type: ActionType, handler):
        """
        注册自定义处理器
        
        Args:
            action_type: ActionType 枚举值
            handler: 处理器函数
        """
        self._handlers[action_type] = handler
        logger.logger.info(f"Registered handler for action_type: {action_type.value}")
    
    def get_handler(self, action_type: ActionType):
        """
        获取指定 action_type 的处理器
        
        Args:
            action_type: ActionType 枚举值
            
        Returns:
            处理器函数
        """
        handler = self._handlers.get(action_type)
        if not handler:
            logger.logger.warning(f"No handler for action_type '{action_type.value}', using GUI handler")
            handler = self._handlers[ActionType.GUI]
        return handler
    
    async def dispatch(
        self,
        action_type: ActionType,
        **kwargs
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        分发到对应的处理器
        
        Args:
            action_type: ActionType 枚举值
            **kwargs: 传递给处理器的参数
            
        Yields:
            处理器返回的事件流
        """
        handler = self.get_handler(action_type)
        logger.logger.info(f"Dispatching to handler for action_type: {action_type.value}")
        
        async for event in handler(**kwargs):
            yield event
    
    # ==================== 处理器实现 ====================
    
    async def _handle_gui(self, **kwargs) -> AsyncGenerator[Dict[str, Any], None]:
        """
        GUI 通用处理器

        使用现有的 computer_use_node_inference_streaming 实现
        """
        # 导入放在这里避免循环导入
        from useit_ai_run.loop.node_inference.computer_use import computer_use_node_inference_streaming

        # 添加标志，防止递归调用 dispatcher（当 Excel/AutoCAD/Word handler fallback 到 GUI 时）
        kwargs['_skip_dispatcher'] = True

        async for event in computer_use_node_inference_streaming(**kwargs):
            yield event
    
    async def _handle_autocad(self, **kwargs) -> AsyncGenerator[Dict[str, Any], None]:
        """
        AutoCAD 专用处理器
        
        TODO: 实现 AutoCAD 专用的操作逻辑
        目前回退到 GUI 处理器
        """
        logger.logger.info("[ActionTypeDispatcher] AutoCAD handler - falling back to GUI handler")
        
        # 发送提示事件
        yield {
            "type": "status",
            "content": "Using AutoCAD action handler (currently using GUI fallback)"
        }
        
        # 回退到 GUI 处理器
        async for event in self._handle_gui(**kwargs):
            yield event
    
    async def _handle_excel(self, **kwargs) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Excel 专用处理器 - 支持 CUA 事件流
        
        使用 Excel CUA handler 处理 Excel 节点，支持：
        - 完整的 CUA 事件流 (cua_start, cua_delta, cua_update, cua_end)
        - 两阶段执行 (planning -> execution) 
        - Excel 特定的 metadata 结构
        """
        logger.logger.info("[ActionTypeDispatcher] Using Excel CUA handler")
        
        try:
            # 导入 Excel CUA handler
            from .excel.handler import excel_cua_node_inference_streaming
            
            # 发送状态提示
            yield {
                "type": "status", 
                "content": "Using Excel CUA action handler"
            }
            
            # 委托给 Excel CUA handler，支持新的 CUA 事件格式
            async for event in excel_cua_node_inference_streaming(**kwargs):
                yield event
                
        except ImportError as e:
            logger.logger.error(f"[ActionTypeDispatcher] Failed to import Excel CUA handler: {str(e)}")
            logger.logger.info("[ActionTypeDispatcher] Excel CUA handler not available, falling back to GUI handler")
            
            yield {
                "type": "status",
                "content": "Excel CUA handler not available, using GUI fallback"
            }
            
            async for event in self._handle_gui(**kwargs):
                yield event
                
        except Exception as e:
            logger.logger.error(f"[ActionTypeDispatcher] Excel handler error: {str(e)}")
            
            yield {
                "type": "status",
                "content": f"Excel handler error: {str(e)}, falling back to GUI"
            }
            
            async for event in self._handle_gui(**kwargs):
                yield event
    
    async def _handle_word(self, **kwargs) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Word 专用处理器
        
        TODO: 实现 Word 专用的操作逻辑
        目前回退到 GUI 处理器
        """
        logger.logger.info("[ActionTypeDispatcher] Word handler - falling back to GUI handler")
        
        yield {
            "type": "status",
            "content": "Using Word action handler (currently using GUI fallback)"
        }
        
        async for event in self._handle_gui(**kwargs):
            yield event


# 全局分发器实例
_dispatcher: Optional[ActionTypeDispatcher] = None


def get_dispatcher() -> ActionTypeDispatcher:
    """获取全局分发器实例（单例）"""
    global _dispatcher
    if _dispatcher is None:
        _dispatcher = ActionTypeDispatcher()
    return _dispatcher


# 便捷函数
async def dispatch_by_action_type(
    current_node_dict: Dict[str, Any],
    **kwargs
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    根据节点配置分发到对应的处理器

    Args:
        current_node_dict: 节点配置字典
        **kwargs: 传递给处理器的参数

    Yields:
        处理器返回的事件流
    """
    action_type = get_action_type_from_node(current_node_dict)
    dispatcher = get_dispatcher()

    logger.logger.info(f"[dispatch_by_action_type] node_id={current_node_dict.get('id', 'unknown')}, action_type={action_type.value}")

    # 从 kwargs 中移除 action_type 避免参数冲突（action_type 已从 current_node_dict 中提取）
    kwargs_filtered = {k: v for k, v in kwargs.items() if k != 'action_type'}

    async for event in dispatcher.dispatch(action_type=action_type, current_node_dict=current_node_dict, **kwargs_filtered):
        yield event

