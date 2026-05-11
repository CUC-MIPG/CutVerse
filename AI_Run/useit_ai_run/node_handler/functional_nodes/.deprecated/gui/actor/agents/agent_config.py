"""
Agent 配置管理模块
支持在不同 Agent 实现之间切换
"""

import os
from enum import Enum
from typing import Optional


class OAIOperatorMode(Enum):
    """OAI Operator Agent 模式"""
    LEGACY = "legacy"          # 原始版本（直接调用 OpenAI API）
    LANGCHAIN = "langchain"    # LangChain + LangGraph 版本


class AgentConfig:
    """Agent 配置管理类"""
    
    @staticmethod
    def get_oai_operator_mode() -> OAIOperatorMode:
        """
        获取 OAI Operator Agent 模式
        
        可通过环境变量 OAI_OPERATOR_MODE 设置：
        - legacy: 使用原始版本（直接调用 OpenAI Computer Use Preview API）
        - langchain: 使用 LangChain 版本
        
        默认: legacy（因为 LangChain 版本不支持 Computer Use Preview 的 display_width/height）
        """
        mode_str = os.getenv("OAI_OPERATOR_MODE", "legacy").lower()
        
        if mode_str == "langchain":
            return OAIOperatorMode.LANGCHAIN
        else:
            return OAIOperatorMode.LEGACY
    
    @staticmethod
    def create_oai_operator_agent(api_key: str, local_cua_model_url: str = "", logger = None):
        """
        根据配置创建 OAI Operator Agent 实例
        
        Args:
            api_key: OpenAI API Key
            local_cua_model_url: 本地 CUA 模型 URL (legacy 版本使用)
            logger: 日志记录器
            
        Returns:
            OAI Operator Agent 实例
        """
        mode = AgentConfig.get_oai_operator_mode()
        
        if mode == OAIOperatorMode.LEGACY:
            from .oai_operator_agent import OAIOperatorAgent as OAIOperatorAgentLegacy
            if logger:
                logger.logger.info("[AgentConfig] 使用 OAI Operator Agent (Legacy 版本)")
            return OAIOperatorAgentLegacy(
                api_key=api_key,
                local_cua_model_url=local_cua_model_url,
                logger=logger
            )
        else:
            from .oai_operator_agent_langchain import OAIOperatorAgentLangChain
            if logger:
                logger.logger.info("[AgentConfig] 使用 OAI Operator Agent (LangChain 版本)")
            return OAIOperatorAgentLangChain(
                api_key=api_key,
                local_cua_model_url=local_cua_model_url,
                logger=logger
            )
    
    @staticmethod
    def get_feature_comparison() -> dict:
        """获取不同版本的功能对比"""
        return {
            "legacy": {
                "name": "Legacy 版本",
                "description": "直接使用 OpenAI Computer Use API",
                "advantages": [
                    "直接访问最新的 Computer Use 功能",
                    "与 OpenAI 原生 API 完全兼容",
                    "性能开销较小"
                ],
                "disadvantages": [
                    "需要手动处理流式事件",
                    "代码复杂度较高",
                    "扩展性较差"
                ]
            },
            "langchain": {
                "name": "LangChain 版本",
                "description": "基于 LangChain + LangGraph 的现代化实现",
                "advantages": [
                    "使用标准的 LangChain 架构",
                    "更好的流式输出处理",
                    "易于扩展和维护",
                    "与其他 LangChain 组件兼容",
                    "更清晰的代码结构"
                ],
                "disadvantages": [
                    "额外的依赖开销",
                    "可能与最新的 OpenAI 功能有延迟"
                ]
            }
        }


# 便捷函数
def get_recommended_oai_operator_agent(api_key: str, logger = None):
    """
    获取推荐的 OAI Operator Agent 实例
    
    当前推荐: LangChain 版本
    """
    return AgentConfig.create_oai_operator_agent(api_key=api_key, logger=logger)


if __name__ == "__main__":
    # 打印配置信息
    print("=" * 60)
    print("OAI Operator Agent 配置信息")
    print("=" * 60)
    
    current_mode = AgentConfig.get_oai_operator_mode()
    print(f"当前模式: {current_mode.value}")
    
    comparison = AgentConfig.get_feature_comparison()
    for mode, info in comparison.items():
        print(f"\n{info['name']}:")
        print(f"  描述: {info['description']}")
        print("  优点:")
        for advantage in info['advantages']:
            print(f"    + {advantage}")
        print("  缺点:")
        for disadvantage in info['disadvantages']:
            print(f"    - {disadvantage}")
    
    print(f"\n💡 提示: 可通过设置环境变量 OAI_OPERATOR_MODE='legacy' 或 'langchain' 来切换版本")
    print(f"🔧 当前环境变量: OAI_OPERATOR_MODE={os.getenv('OAI_OPERATOR_MODE', '未设置（默认 langchain）')}")