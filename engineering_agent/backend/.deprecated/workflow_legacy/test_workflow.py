"""
Workflow 系统测试脚本

演示如何使用 Workflow 调度系统
"""

import asyncio
import json
from pathlib import Path

from .models import (
    WorkflowConfig,
    WorkflowStep,
    StepType,
    StepInput,
    InputType,
    create_cua_then_rag_workflow,
)
from .executor import WorkflowExecutor
from .planner import WorkflowPlanner


async def test_create_workflow():
    """测试创建工作流"""
    print("=" * 60)
    print("测试 1: 创建工作流配置")
    print("=" * 60)
    
    # 方式1: 使用预定义的工厂函数
    workflow = create_cua_then_rag_workflow(task_id="test-task-123")
    print("\n[预定义工作流]")
    print(workflow.to_json())
    
    # 方式2: 手动创建
    custom_workflow = WorkflowConfig(
        name="自定义工作流",
        description="这是一个自定义的工作流示例",
        steps=[
            WorkflowStep(
                id="step_1",
                type=StepType.AGENT,
                name="CUAAgent",
                description="第一步：执行计算机操作",
                config={"provider": "openai", "model": "gpt-5.1"},
                input=StepInput(type=InputType.USER_INPUT),
                output_key="step_1_output",
            ),
            WorkflowStep(
                id="step_2",
                type=StepType.NODE,
                name="RAGNode",
                description="第二步：RAG 查询",
                config={"top_k": 10},
                input=StepInput(
                    type=InputType.COMBINED,
                    template="分析结果: {step_1_output}\n用户问题: {user_input}",
                ),
                output_key="step_2_output",
            ),
        ],
    )
    print("\n[自定义工作流]")
    print(custom_workflow.to_json())
    
    return workflow


async def test_load_from_json():
    """测试从 JSON 文件加载工作流"""
    print("\n" + "=" * 60)
    print("测试 2: 从 JSON 文件加载工作流")
    print("=" * 60)
    
    # 加载示例 JSON 文件
    example_path = Path(__file__).parent / "examples" / "cua_rag_workflow.json"
    
    if example_path.exists():
        with open(example_path, "r", encoding="utf-8") as f:
            json_str = f.read()
        
        workflow = WorkflowConfig.from_json(json_str)
        print(f"\n加载成功: {workflow.name}")
        print(f"步骤数量: {len(workflow.steps)}")
        for step in workflow.steps:
            print(f"  - {step.id}: {step.name} ({step.type.value})")
    else:
        print(f"示例文件不存在: {example_path}")


async def test_plan_workflow():
    """测试 AI 优化工作流"""
    print("\n" + "=" * 60)
    print("测试 3: AI 优化工作流")
    print("=" * 60)
    
    # 创建原始工作流
    workflow = create_cua_then_rag_workflow()
    print("\n[原始工作流]")
    print(f"名称: {workflow.name}")
    print(f"步骤: {[s.id for s in workflow.steps]}")
    
    # 创建优化器
    planner = WorkflowPlanner()
    
    # 优化工作流
    print("\n[开始优化...]")
    planned = await planner.plan(
        workflow,
        "我希望增加一个步骤，在 RAG 之后再用 CUA 把结果展示出来"
    )
    
    print("\n[优化后工作流]")
    print(f"名称: {planned.name}")
    print(f"步骤: {[s.id for s in planned.steps]}")
    print("\n完整配置:")
    print(planned.to_json())
    
    # 获取改进建议
    print("\n[改进建议]")
    suggestions = await planner.suggest_improvements(planned)
    for i, s in enumerate(suggestions, 1):
        print(f"  {i}. {s}")


async def test_create_from_description():
    """测试从自然语言描述创建工作流"""
    print("\n" + "=" * 60)
    print("测试 4: 从自然语言描述创建工作流")
    print("=" * 60)
    
    planner = WorkflowPlanner()
    
    description = """
    我需要一个工作流，用于自动化分析 AutoCAD 图纸：
    1. 首先使用 Computer Use Agent 打开 AutoCAD 并截取当前图纸
    2. 然后使用 RAG 检索相关的设计规范文档
    3. 最后生成一份分析报告
    """
    
    print(f"\n[描述]:\n{description}")
    print("\n[生成工作流...]")
    
    workflow = await planner.create_from_description(description)
    
    print("\n[生成的工作流]")
    print(workflow.to_json())


async def test_execute_workflow_mock():
    """测试执行工作流（模拟模式）"""
    print("\n" + "=" * 60)
    print("测试 5: 执行工作流（展示事件流）")
    print("=" * 60)
    
    # 创建工作流
    workflow = create_cua_then_rag_workflow(task_id="test-task")
    
    # 禁用所有步骤（模拟模式）
    for step in workflow.steps:
        step.enabled = False
    
    # 创建执行器
    executor = WorkflowExecutor()
    
    print(f"\n[工作流]: {workflow.name}")
    print("[注意]: 步骤已禁用，仅展示事件流结构")
    print("\n[开始执行...]")
    
    async for event in executor.execute(workflow, "测试用户输入"):
        event_type = event.get("type")
        content = event.get("content")
        
        if event_type == "workflow_start":
            print(f"\n🚀 工作流开始: {content['name']}")
            print(f"   总步骤数: {content['total_steps']}")
        elif event_type == "step_start":
            print(f"\n📍 步骤 {content['step_index']}: {content['step_name']}")
        elif event_type == "step_complete":
            print(f"   ✅ 步骤完成")
        elif event_type == "workflow_complete":
            print(f"\n🎉 工作流完成: {content['name']}")
        elif event_type == "token":
            print(content, end="", flush=True)
        elif event_type == "error":
            print(f"\n❌ 错误: {content}")


async def main():
    """运行所有测试"""
    print("\n" + "=" * 60)
    print("Workflow 系统测试")
    print("=" * 60)
    
    # 测试 1: 创建工作流
    await test_create_workflow()
    
    # 测试 2: 从 JSON 加载
    await test_load_from_json()
    
    # 测试 5: 执行工作流（模拟）
    await test_execute_workflow_mock()
    
    # 以下测试需要 API key，可选执行
    run_ai_tests = False  # 设为 True 运行 AI 相关测试
    
    if run_ai_tests:
        # 测试 3: AI 优化
        await test_plan_workflow()
        
        # 测试 4: 从描述创建
        await test_create_from_description()
    else:
        print("\n" + "=" * 60)
        print("跳过 AI 相关测试 (设置 run_ai_tests=True 启用)")
        print("=" * 60)
    
    print("\n✅ 所有测试完成!")


if __name__ == "__main__":
    asyncio.run(main())


