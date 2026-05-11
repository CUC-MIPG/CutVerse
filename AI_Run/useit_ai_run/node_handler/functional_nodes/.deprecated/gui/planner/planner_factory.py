"""
统一的 Planner 工厂函数
提供一致的接口来创建不同类型的 Planner 实例，支持 LangChain 和传统版本的自动切换
"""

from typing import Dict, Optional, Union, Any
import os

from .base_langchain_planner import PlannerConfig


class PlannerFactory:
    """
    Planner 工厂类
    提供统一的接口来创建不同类型的 Planner 实例
    """
    
    @staticmethod
    def create_teachmode_planner(
        model: str,
        max_tokens: int = 8192,
        temperature: float = 0.0,
        api_keys: Optional[Dict] = None,
        screen_max_side_length: Optional[int] = 1024,
        streaming: bool = True,
        use_langchain: Optional[bool] = None,
        **kwargs
    ):
        """
        创建 TeachModePlanner 实例
        
        Args:
            model: LLM 模型名称
            max_tokens: 最大 token 数
            temperature: 温度参数
            api_keys: API 密钥字典
            screen_max_side_length: 截图最大边长
            streaming: 是否启用流式输出
            use_langchain: 是否使用 LangChain 版本。如果为 None，则从环境变量读取
            **kwargs: 其他参数
            
        Returns:
            TeachModePlanner 实例
        """
        should_use_langchain = use_langchain if use_langchain is not None else PlannerConfig.should_use_langchain()
        
        if should_use_langchain:
            from .teachmode_planner_langchain import TeachModePlannerLangChain
            return TeachModePlannerLangChain(
                model=model,
                max_tokens=max_tokens,
                temperature=temperature,
                api_keys=api_keys,
                screen_max_side_length=screen_max_side_length,
                streaming=streaming,
                **kwargs
            )
        else:
            from .teachmode_planner import TeachModePlanner
            # 过滤掉 LangChain 特有的参数
            legacy_kwargs = {k: v for k, v in kwargs.items() if k not in ['streaming']}
            return TeachModePlanner(
                model=model,
                max_tokens=max_tokens,
                temperature=temperature,
                api_keys=api_keys,
                screen_max_side_length=screen_max_side_length,
                **legacy_kwargs
            )
    
    @staticmethod
    def create_flowlogic_planner(
        model: str,
        max_tokens: int = 8192,
        temperature: float = 0.0,
        api_keys: Optional[Dict] = None,
        screen_max_side_length: Optional[int] = 1024,
        streaming: bool = True,
        use_langchain: Optional[bool] = None,
        **kwargs
    ):
        """
        创建 FlowLogicPlanner 实例
        
        Args:
            model: LLM 模型名称
            max_tokens: 最大 token 数
            temperature: 温度参数
            api_keys: API 密钥字典
            screen_max_side_length: 截图最大边长
            streaming: 是否启用流式输出
            use_langchain: 是否使用 LangChain 版本。如果为 None，则从环境变量读取
            **kwargs: 其他参数
            
        Returns:
            FlowLogicPlanner 实例
        """
        should_use_langchain = use_langchain if use_langchain is not None else PlannerConfig.should_use_langchain()
        
        if should_use_langchain:
            from .flowlogic_planner_langchain import FlowLogicPlannerLangChain
            return FlowLogicPlannerLangChain(
                model=model,
                max_tokens=max_tokens,
                temperature=temperature,
                api_keys=api_keys,
                screen_max_side_length=screen_max_side_length,
                streaming=streaming,
                **kwargs
            )
        else:
            from .flowlogic_planner import FlowLogicPlanner
            # 过滤掉 LangChain 特有的参数
            legacy_kwargs = {k: v for k, v in kwargs.items() if k not in ['streaming']}
            return FlowLogicPlanner(
                model=model,
                max_tokens=max_tokens,
                temperature=temperature,
                api_keys=api_keys,
                screen_max_side_length=screen_max_side_length,
                **legacy_kwargs
            )
    
    @staticmethod
    def create_real_purpose_generator(
        model: str,
        api_keys: Optional[Dict] = None,
        max_tokens: int = 500,
        temperature: float = 0.1,
        streaming: bool = True,
        use_langchain: Optional[bool] = None,
        **kwargs
    ):
        """
        创建 RealPurposeGenerator 实例
        
        Args:
            model: LLM 模型名称
            api_keys: API 密钥字典
            max_tokens: 最大 token 数
            temperature: 温度参数
            streaming: 是否启用流式输出
            use_langchain: 是否使用 LangChain 版本。如果为 None，则从环境变量读取
            **kwargs: 其他参数
            
        Returns:
            RealPurposeGenerator 实例
        """
        should_use_langchain = use_langchain if use_langchain is not None else PlannerConfig.should_use_langchain()
        
        if should_use_langchain:
            from .real_purpose_generator_langchain import RealPurposeGeneratorLangChain
            return RealPurposeGeneratorLangChain(
                model=model,
                api_keys=api_keys,
                max_tokens=max_tokens,
                temperature=temperature,
                streaming=streaming,
                **kwargs
            )
        else:
            from .real_purpose_generator import RealPurposeGenerator
            # 过滤掉 LangChain 特有的参数
            legacy_kwargs = {k: v for k, v in kwargs.items() if k not in ['streaming']}
            return RealPurposeGenerator(
                model=model,
                api_keys=api_keys,
                **legacy_kwargs
            )
    
    @staticmethod
    def create_functional_tool_planner(
        model: str,
        max_tokens: int = 8192,
        temperature: float = 0.0,
        api_keys: Optional[Dict] = None,
        screen_max_side_length: Optional[int] = 1024,
        streaming: bool = True,
        use_langchain: Optional[bool] = None,
        **kwargs
    ):
        """
        创建 FunctionalToolPlanner 实例
        
        Args:
            model: LLM 模型名称
            max_tokens: 最大 token 数
            temperature: 温度参数
            api_keys: API 密钥字典
            screen_max_side_length: 截图最大边长
            streaming: 是否启用流式输出
            use_langchain: 是否使用 LangChain 版本。如果为 None，则从环境变量读取
            **kwargs: 其他参数
            
        Returns:
            FunctionalToolPlanner 实例
        """
        should_use_langchain = use_langchain if use_langchain is not None else PlannerConfig.should_use_langchain()
        
        if should_use_langchain:
            # 目前 FunctionalToolPlanner 还没有 LangChain 版本，使用原始版本
            # TODO: 实现 FunctionalToolPlannerLangChain
            from .tool_planner import FunctionalToolPlanner
            legacy_kwargs = {k: v for k, v in kwargs.items() if k not in ['streaming']}
            return FunctionalToolPlanner(
                model=model,
                max_tokens=max_tokens,
                temperature=temperature,
                api_keys=api_keys,
                screen_max_side_length=screen_max_side_length,
                **legacy_kwargs
            )
        else:
            from .tool_planner import FunctionalToolPlanner
            # 过滤掉 LangChain 特有的参数
            legacy_kwargs = {k: v for k, v in kwargs.items() if k not in ['streaming']}
            return FunctionalToolPlanner(
                model=model,
                max_tokens=max_tokens,
                temperature=temperature,
                api_keys=api_keys,
                screen_max_side_length=screen_max_side_length,
                **legacy_kwargs
            )
    
    @staticmethod
    def create_planner(
        planner_type: str,
        model: str,
        **kwargs
    ):
        """
        通用的 Planner 创建方法
        
        Args:
            planner_type: Planner 类型 ('teachmode', 'flowlogic', 'real_purpose', 'functional_tool')
            model: LLM 模型名称
            **kwargs: 传递给具体 Planner 的参数
            
        Returns:
            指定类型的 Planner 实例
            
        Raises:
            ValueError: 如果 planner_type 不被支持
        """
        planner_type = planner_type.lower()
        
        if planner_type in ['teachmode', 'teach_mode', 'teach-mode']:
            return PlannerFactory.create_teachmode_planner(model=model, **kwargs)
        elif planner_type in ['teachmode_langchain', 'teachmode-langchain', 'langchain-teachmode']:
            return PlannerFactory.create_teachmode_planner(model=model, use_langchain=True, **kwargs)
        elif planner_type in ['flowlogic', 'flow_logic', 'flow-logic']:
            return PlannerFactory.create_flowlogic_planner(model=model, **kwargs)
        elif planner_type in ['real_purpose', 'real-purpose', 'realpurpose']:
            return PlannerFactory.create_real_purpose_generator(model=model, **kwargs)
        elif planner_type in ['functional_tool', 'functional-tool', 'functionaltool', 'tool']:
            return PlannerFactory.create_functional_tool_planner(model=model, **kwargs)
        else:
            raise ValueError(
                f"不支持的 planner 类型: {planner_type}. "
                f"支持的类型: 'teachmode', 'teachmode_langchain', 'flowlogic', 'real_purpose', 'functional_tool'"
            )
    
    @staticmethod
    def get_available_planner_types() -> list:
        """
        获取所有可用的 Planner 类型
        
        Returns:
            可用 Planner 类型列表
        """
        return ['teachmode', 'teachmode_langchain', 'flowlogic', 'real_purpose', 'functional_tool']
    
    @staticmethod
    def get_planner_info(planner_type: str) -> Dict[str, Any]:
        """
        获取指定 Planner 类型的信息
        
        Args:
            planner_type: Planner 类型
            
        Returns:
            包含 Planner 信息的字典
        """
        planner_info = {
            'teachmode': {
                'name': 'TeachModePlanner',
                'description': '教学模式规划器，用于生成GUI里程碑的执行计划',
                'langchain_available': True,
                'streaming_support': True,
                'screenshot_support': True
            },
            'flowlogic': {
                'name': 'FlowLogicPlanner',
                'description': '流程逻辑规划器，用于分析和规划流程逻辑',
                'langchain_available': True,
                'streaming_support': True,
                'screenshot_support': True
            },
            'real_purpose': {
                'name': 'RealPurposeGenerator',
                'description': '真实目的生成器，用于生成上下文感知的里程碑目的',
                'langchain_available': True,
                'streaming_support': True,
                'screenshot_support': False
            },
            'functional_tool': {
                'name': 'FunctionalToolPlanner',
                'description': '功能工具规划器，用于MCP工具节点规划',
                'langchain_available': False,
                'streaming_support': False,
                'screenshot_support': True
            }
        }
        
        return planner_info.get(planner_type.lower(), {})


# 便捷函数，用于向后兼容
def create_teachmode_planner(*args, **kwargs):
    """创建 TeachModePlanner 的便捷函数"""
    return PlannerFactory.create_teachmode_planner(*args, **kwargs)


def create_flowlogic_planner(*args, **kwargs):
    """创建 FlowLogicPlanner 的便捷函数"""
    return PlannerFactory.create_flowlogic_planner(*args, **kwargs)


def create_real_purpose_generator(*args, **kwargs):
    """创建 RealPurposeGenerator 的便捷函数"""
    return PlannerFactory.create_real_purpose_generator(*args, **kwargs)


def create_functional_tool_planner(*args, **kwargs):
    """创建 FunctionalToolPlanner 的便捷函数"""
    return PlannerFactory.create_functional_tool_planner(*args, **kwargs)


# 配置检查函数
def check_planner_config():
    """
    检查当前的 Planner 配置
    
    Returns:
        包含配置信息的字典
    """
    return {
        'planner_mode': PlannerConfig.get_planner_mode(),
        'use_langchain': PlannerConfig.should_use_langchain(),
        'available_types': PlannerFactory.get_available_planner_types(),
        'environment_variable': os.getenv('PLANNER_MODE', 'not_set')
    }


if __name__ == "__main__":
    # 测试工厂函数
    print("=" * 60)
    print("测试 Planner 工厂函数")
    print("=" * 60)
    
    # 检查配置
    config = check_planner_config()
    print(f"当前配置: {config}")
    
    # 测试创建不同类型的 Planner
    try:
        # 创建 TeachModePlanner
        teachmode_planner = PlannerFactory.create_teachmode_planner(
            model="gpt-4o-mini",
            streaming=True
        )
        print(f"✅ TeachModePlanner 创建成功: {type(teachmode_planner).__name__}")
        
        # 创建 FlowLogicPlanner
        flowlogic_planner = PlannerFactory.create_flowlogic_planner(
            model="gpt-4o-mini",
            streaming=True
        )
        print(f"✅ FlowLogicPlanner 创建成功: {type(flowlogic_planner).__name__}")
        
        # 创建 RealPurposeGenerator
        purpose_generator = PlannerFactory.create_real_purpose_generator(
            model="gpt-4o-mini",
            streaming=True
        )
        print(f"✅ RealPurposeGenerator 创建成功: {type(purpose_generator).__name__}")
        
        # 通用创建方法测试
        planner = PlannerFactory.create_planner(
            planner_type="teachmode",
            model="gpt-4o-mini",
            streaming=True
        )
        print(f"✅ 通用创建方法成功: {type(planner).__name__}")
        
        # 获取 Planner 信息
        for planner_type in PlannerFactory.get_available_planner_types():
            info = PlannerFactory.get_planner_info(planner_type)
            print(f"📋 {planner_type}: {info.get('name', 'Unknown')} - {info.get('description', 'No description')}")
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
    
    print("\nPlanner 工厂函数已创建完成！")