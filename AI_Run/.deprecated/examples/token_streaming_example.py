"""
Token 级别流式输出示例

展示如何在现有架构基础上实现 GPT 式的逐 token 流式输出
"""

import os
import sys
import json
import time
import asyncio
from typing import AsyncGenerator, Dict, Any, List, Optional

# 添加项目路径
sys.path.insert(0, '/home/ubuntu/workspace/gxw/useit-new/AI_Run')

from openai import AsyncOpenAI
from langchain_core.messages import HumanMessage, SystemMessage


class TokenStreamingPlanner:
    """
    支持 Token 级别流式输出的 Planner 示例
    """
    
    def __init__(
        self,
        model: str = "gpt-4o-mini",
        api_keys: Optional[Dict] = None,
        token_buffer_size: int = 3,  # 批处理大小
        flush_interval: float = 0.05,  # 刷新间隔 (秒)
    ):
        self.model = model
        self.api_keys = api_keys or {}
        self.client = AsyncOpenAI(
            api_key=self.api_keys.get('openai_api_key', os.getenv('OPENAI_API_KEY'))
        )
        
        # Token 缓冲配置
        self.token_buffer_size = token_buffer_size
        self.flush_interval = flush_interval
        self.reset_buffer()
    
    def reset_buffer(self):
        """重置 token 缓冲区"""
        self.token_buffer = []
        self.last_flush_time = time.time()
    
    async def should_flush(self) -> bool:
        """判断是否应该刷新缓冲区"""
        return (
            len(self.token_buffer) >= self.token_buffer_size or
            (time.time() - self.last_flush_time) >= self.flush_interval
        )
    
    async def flush_buffer(self) -> Optional[Dict[str, Any]]:
        """刷新 token 缓冲区"""
        if not self.token_buffer:
            return None
        
        event = {
            "type": "planner_token_batch",
            "content": "".join(self.token_buffer),
            "token_count": len(self.token_buffer),
            "timestamp": time.time()
        }
        
        self.token_buffer = []
        self.last_flush_time = time.time()
        return event
    
    async def plan_with_token_streaming(
        self,
        query: str,
        context: str = "",
        mode: str = "token"  # "token", "batch", "adaptive"
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        支持不同粒度的流式规划
        
        Args:
            query: 规划查询
            context: 上下文信息
            mode: 输出模式
                - "token": 逐个 token 输出
                - "batch": 批量 token 输出  
                - "adaptive": 自适应输出 (重要内容立即输出，普通内容批量输出)
        """
        
        yield {
            "type": "status",
            "content": f"Starting {mode} streaming planning for: {query[:50]}..."
        }
        
        # 构建消息
        system_prompt = """你是一个GUI自动化规划专家。请分析给定的任务并制定详细的执行计划。
        
请按照以下格式思考和分析:
1. 首先分析当前情况
2. 确定需要完成的具体步骤
3. 制定详细的执行计划
4. 预测可能遇到的问题
"""
        
        user_prompt = f"""
任务: {query}

上下文信息:
{context}

请提供详细的分析和执行计划。
"""
        
        try:
            # 调用 OpenAI API 的流式接口
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                stream=True,
                stream_options={"include_usage": True}
            )
            
            self.reset_buffer()
            total_tokens = 0
            
            yield {
                "type": "planner_start",
                "content": {
                    "model": self.model,
                    "mode": mode,
                    "query": query
                }
            }
            
            async for chunk in response:
                if chunk.choices and chunk.choices[0].delta.content:
                    token_content = chunk.choices[0].delta.content
                    total_tokens += 1
                    
                    if mode == "token":
                        # 逐个 token 立即输出
                        yield {
                            "type": "planner_token",
                            "content": token_content,
                            "token_index": total_tokens,
                            "timestamp": time.time()
                        }
                    
                    elif mode == "batch":
                        # 批量输出
                        self.token_buffer.append(token_content)
                        
                        if await self.should_flush():
                            batch_event = await self.flush_buffer()
                            if batch_event:
                                yield batch_event
                    
                    elif mode == "adaptive":
                        # 自适应输出 - 根据内容重要性决定输出频率
                        self.token_buffer.append(token_content)
                        
                        # 检查是否包含重要关键词 (立即输出)
                        current_text = "".join(self.token_buffer).lower()
                        important_keywords = ["步骤", "点击", "输入", "检查", "确认", "完成"]
                        
                        should_immediate_flush = any(keyword in current_text for keyword in important_keywords)
                        
                        if should_immediate_flush or await self.should_flush():
                            batch_event = await self.flush_buffer()
                            if batch_event:
                                # 标记为重要内容
                                if should_immediate_flush:
                                    batch_event["priority"] = "high"
                                yield batch_event
                
                # 处理使用统计
                elif chunk.usage:
                    yield {
                        "type": "token_usage",
                        "content": {
                            "prompt_tokens": chunk.usage.prompt_tokens,
                            "completion_tokens": chunk.usage.completion_tokens,
                            "total_tokens": chunk.usage.total_tokens,
                            "model": self.model
                        }
                    }
            
            # 刷新剩余的缓冲区
            if mode in ["batch", "adaptive"]:
                final_batch = await self.flush_buffer()
                if final_batch:
                    yield final_batch
            
            # 输出完成事件
            yield {
                "type": "planner_complete",
                "content": {
                    "total_tokens_streamed": total_tokens,
                    "mode": mode,
                    "model": self.model,
                    "query": query
                }
            }
            
        except Exception as e:
            yield {
                "type": "error",
                "content": f"Token streaming 错误: {str(e)}"
            }


async def demo_token_streaming():
    """演示不同模式的 token streaming"""
    
    print("🚀 Token 级别流式输出演示")
    print("=" * 60)
    
    # 初始化 planner
    planner = TokenStreamingPlanner(
        model="gpt-4o-mini",
        token_buffer_size=5,
        flush_interval=0.1
    )
    
    # 测试查询
    test_query = "请帮我自动化登录到银行网站，包括输入用户名、密码，并完成二次验证"
    test_context = "当前看到登录页面，有用户名输入框、密码输入框和登录按钮"
    
    # 测试不同的输出模式
    modes = [
        ("token", "🔤 逐个 Token 输出模式"),
        ("batch", "📦 批量 Token 输出模式"), 
        ("adaptive", "🧠 自适应输出模式")
    ]
    
    for mode, description in modes:
        print(f"\n{'='*40}")
        print(f"{description}")
        print(f"{'='*40}")
        
        event_count = 0
        token_count = 0
        start_time = time.time()
        
        try:
            async for event in planner.plan_with_token_streaming(
                query=test_query,
                context=test_context,
                mode=mode
            ):
                event_count += 1
                event_type = event.get("type", "unknown")
                
                if event_type == "planner_token":
                    token_count += 1
                    content = event.get("content", "")
                    print(f"Token {token_count:3d}: '{content}'", end="", flush=True)
                    
                elif event_type == "planner_token_batch":
                    batch_content = event.get("content", "")
                    batch_size = event.get("token_count", 0)
                    priority = event.get("priority", "normal")
                    priority_marker = "⚡" if priority == "high" else "📦"
                    print(f"{priority_marker} Batch({batch_size}): '{batch_content}'", flush=True)
                    token_count += batch_size
                    
                elif event_type == "status":
                    print(f"\n📊 状态: {event.get('content', '')}")
                    
                elif event_type == "planner_start":
                    content = event.get("content", {})
                    print(f"🎬 开始规划 - 模式: {content.get('mode')}, 模型: {content.get('model')}")
                    
                elif event_type == "planner_complete":
                    content = event.get("content", {})
                    total_tokens = content.get("total_tokens_streamed", 0)
                    print(f"\n✅ 规划完成 - 总 tokens: {total_tokens}")
                    
                elif event_type == "token_usage":
                    usage = event.get("content", {})
                    print(f"\n💰 Token 使用: {usage}")
                    
                elif event_type == "error":
                    print(f"\n❌ 错误: {event.get('content', '')}")
                    break
                
                # 防止输出过长
                if event_count >= 200:
                    print(f"\n⚠️  已达到最大事件显示限制 ({event_count})")
                    break
                    
        except Exception as e:
            print(f"\n💥 演示异常: {e}")
        
        end_time = time.time()
        duration = end_time - start_time
        
        print(f"\n📈 统计信息:")
        print(f"   总事件数: {event_count}")
        print(f"   Token 数: {token_count}")
        print(f"   耗时: {duration:.2f} 秒")
        if token_count > 0 and duration > 0:
            print(f"   Token 频率: {token_count/duration:.1f} tokens/秒")
        
        print(f"\n{'='*40}")


async def demo_fastapi_integration():
    """演示如何在 FastAPI 中集成 token streaming"""
    
    print("\n🌐 FastAPI 集成示例")
    print("=" * 60)
    
    # 模拟 FastAPI 流式端点的实现
    async def mock_fastapi_token_stream():
        """模拟 FastAPI 的 SSE 流式端点"""
        
        planner = TokenStreamingPlanner()
        
        # 模拟请求参数
        query = "点击页面上的提交按钮"
        context = "当前页面有一个蓝色的提交按钮"
        
        print("🔄 模拟 FastAPI SSE 输出:")
        print("HTTP/1.1 200 OK")
        print("Content-Type: text/event-stream")
        print("Cache-Control: no-cache")
        print("Connection: keep-alive")
        print("")
        
        try:
            async for event in planner.plan_with_token_streaming(
                query=query,
                context=context,
                mode="batch"  # 适合网络传输的批量模式
            ):
                # 格式化为 SSE 格式
                sse_data = f"data: {json.dumps(event, ensure_ascii=False)}"
                print(sse_data)
                print("")  # SSE 要求的空行
                
                # 模拟网络延迟
                await asyncio.sleep(0.01)
                
        except Exception as e:
            error_event = {
                "type": "error",
                "content": str(e)
            }
            print(f"data: {json.dumps(error_event)}")
            print("")
        
        # SSE 结束标记
        print("data: {\"type\": \"done\"}")
        print("")
    
    await mock_fastapi_token_stream()


async def main():
    """主函数"""
    print("🧪 Token Streaming 综合演示")
    print("=" * 60)
    
    try:
        # 1. 基础 token streaming 演示
        await demo_token_streaming()
        
        # 2. FastAPI 集成演示
        await demo_fastapi_integration()
        
        print("\n🎉 演示完成!")
        print("\n💡 总结:")
        print("   ✅ 现有架构完全支持 token-level streaming")
        print("   ✅ 可以灵活选择输出粒度 (token/batch/adaptive)")
        print("   ✅ 适合不同的用户体验需求")
        print("   ✅ 易于集成到现有的 FastAPI 架构中")
        
        print("\n🚀 下一步:")
        print("   1. 在 base_langchain_planner.py 中添加 token streaming 方法")
        print("   2. 在 app_async_langchain.py 中添加新的端点")
        print("   3. 更新前端代码支持 token-level 显示")
        
    except KeyboardInterrupt:
        print("\n⚠️  演示被用户中断")
    except Exception as e:
        print(f"\n💥 演示过程中发生错误: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    # 运行演示
    asyncio.run(main())