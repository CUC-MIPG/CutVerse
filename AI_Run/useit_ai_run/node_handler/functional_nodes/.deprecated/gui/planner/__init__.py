"""
Planners for flow-logic, GUI teach-mode, and functional tools.

This package provides both legacy and LangChain-based planner implementations with automatic version switching.

Usage:
    # Using the factory (recommended approach)
    from useit_ai_run.node_handler.functional_nodes.computer_use.gui.planner import PlannerFactory
    
    planner = PlannerFactory.create_teachmode_planner(
        model="gpt-4o-mini",
        streaming=True  # Automatically uses LangChain version if PLANNER_MODE=langchain
    )
    
    # Direct imports (legacy approach)
    from useit_ai_run.node_handler.functional_nodes.computer_use.gui.planner import (
        TeachModePlanner, FlowLogicPlanner, FunctionalToolPlanner, BaseLLMPlanner
    )
    
    # LangChain imports
    from useit_ai_run.node_handler.functional_nodes.computer_use.gui.planner import (
        TeachModePlannerLangChain, FlowLogicPlannerLangChain, RealPurposeGeneratorLangChain
    )

Environment Variables:
    PLANNER_MODE: 'legacy' or 'langchain' (default: 'langchain')
"""

# LangChain base classes and planners
from .base_langchain_planner import BaseLangChainPlanner, PlannerConfig
from .teachmode_planner_langchain import TeachModePlannerLangChain
from .flowlogic_planner_langchain import FlowLogicPlannerLangChain
from .real_purpose_generator_langchain import RealPurposeGeneratorLangChain

# Legacy files that still exist
from .base_llm_planner import BaseLLMPlanner
from .tool_planner import FunctionalToolPlanner

# Compatibility aliases: Legacy names point to LangChain versions
TeachModePlanner = TeachModePlannerLangChain
FlowLogicPlanner = FlowLogicPlannerLangChain
RealPurposeGenerator = RealPurposeGeneratorLangChain

# Factory and convenience functions
from .planner_factory import (
    PlannerFactory,
    create_teachmode_planner,
    create_flowlogic_planner,
    create_real_purpose_generator,
    create_functional_tool_planner,
    check_planner_config,
)

# Compatibility aliases for smooth migration
from .teachmode_planner_langchain import create_teachmode_planner as create_teachmode_planner_langchain
from .flowlogic_planner_langchain import create_flowlogic_planner as create_flowlogic_planner_langchain
from .real_purpose_generator_langchain import create_real_purpose_generator as create_real_purpose_generator_langchain

__all__ = [
    # Legacy classes
    "BaseLLMPlanner",
    "TeachModePlanner",
    "FlowLogicPlanner", 
    "FunctionalToolPlanner",
    "RealPurposeGenerator",
    
    # LangChain classes
    "BaseLangChainPlanner",
    "TeachModePlannerLangChain",
    "FlowLogicPlannerLangChain",
    "RealPurposeGeneratorLangChain",
    
    # Factory and configuration
    "PlannerFactory",
    "PlannerConfig",
    "check_planner_config",
    
    # Factory convenience functions
    "create_teachmode_planner",
    "create_flowlogic_planner", 
    "create_real_purpose_generator",
    "create_functional_tool_planner",
    
    # LangChain-specific factory functions
    "create_teachmode_planner_langchain",
    "create_flowlogic_planner_langchain",
    "create_real_purpose_generator_langchain",
]
