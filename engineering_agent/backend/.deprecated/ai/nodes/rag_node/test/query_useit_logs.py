#!/usr/bin/env python3
"""
UseIt AI 运行日志 RAG 查询工具

用法:
    python3 query_useit_logs.py --question "你的问题" --top_k 5
    
或者作为模块使用:
    from query_useit_logs import query_useit_logs
    result = query_useit_logs(question="你的问题", top_k=5)
"""

import json
import sys
import argparse
from pathlib import Path
from typing import Optional, Dict, Any, Tuple
import requests
import re


# 默认配置
DEFAULT_RAG_API_HOST = "127.0.0.1"
DEFAULT_RAG_API_PORT = 8001  # FastAPI 后端端口
DEFAULT_INDEXING_HOST = "127.0.0.1"
DEFAULT_INDEXING_PORT = 8755
DEFAULT_TOP_K = 5

def infer_ids_from_path(path: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    """仅用于展示：从文件路径推断 task_id / operation_id
    
    按照约定规则：
    - task_id 和 operation_id 都是文件路径的上两级目录名
    - 例如：/path/to/useit_ai_run_logs/test/step06/file.json -> task_id=test, operation_id=test
    - 例如：/path/to/useit_ai_run_logs/0fb5673f-93b6-4478-8ee1-3b32af3c42be/step01/file.png -> task_id=0fb5673f-93b6-4478-8ee1-3b32af3c42be
    
    Args:
        path: 文件路径（可以是 image_file_path, _physical_path, path, file_path 等）
    
    Returns:
        (task_id, operation_id) 元组，如果无法推断则返回 (None, None)
    """
    if not path:
        return None, None
    
    # 统一路径分隔符
    normalized_path = str(path).replace("\\", "/")
    parts = [p for p in normalized_path.split("/") if p]  # 移除空字符串
    
    # 需要至少3个部分（文件名、step目录、task_id目录）
    if len(parts) < 3:
        return None, None
    
    # 🔑 按照"上两级目录"的规则：跳过文件名（最后一级）和 step 目录（倒数第二级）
    # 提取倒数第三级目录（上两级目录）
    task_id = parts[-3].strip()
    
    if task_id:
        return task_id, task_id
    
    return None, None


def infer_step_from_path(path: Optional[str]) -> Optional[int]:
    """从文件路径推断 step 编号
    
    按照约定规则：
    - step 编号在路径的倒数第二级目录中，格式为 stepXX 或 stepXX
    - 例如：/path/to/test/step05/file.png -> step=5
    - 例如：/path/to/test/step01/file.json -> step=1
    
    Args:
        path: 文件路径（可以是 image_file_path, _physical_path, path, file_path 等）
    
    Returns:
        step 编号（整数），如果无法推断则返回 None
    """
    if not path:
        return None
    
    # 统一路径分隔符
    normalized_path = str(path).replace("\\", "/")
    parts = [p for p in normalized_path.split("/") if p]  # 移除空字符串
    
    # 需要至少2个部分（文件名、step目录）
    if len(parts) < 2:
        return None
    
    # 提取倒数第二级目录（step 目录）
    step_dir = parts[-2].strip().lower()
    
    # 检查是否是 step 格式（stepXX 或 stepXX）
    if step_dir.startswith("step"):
        try:
            # 提取 step 后面的数字
            step_num = int(step_dir[4:])  # "step05" -> "05" -> 5
            return step_num
        except (ValueError, IndexError):
            return None
    
    return None


# 默认提示模板
DEFAULT_PROMPT_TEMPLATE = """你是一个专业的 UseIt AI 运行日志分析助手。请根据以下上下文信息回答问题。

重要提示：
1. 上下文信息中可能包含 JSON 格式的数据，请仔细解析其中的 operation_id、step、action、observation、reasoning 等字段
2. **截图路径提取（重要）**：
   - **必须从元数据（metadata）中提取截图路径**，不要仅依赖上下文文本内容
   - 在 metadata 中查找以下字段名来获取截图路径：
     * `image_file_path`：单个截图文件路径
     * `image_paths`：截图路径列表（可能是数组或字符串）
     * `screenshots`：截图路径列表
     * `_physical_path`：如果路径以 `.png`、`.jpg`、`.jpeg` 结尾，也是截图路径
   - 如果 metadata 中有多个截图路径，请全部提取并在回答中提及
   - 截图路径是重要的证据信息，必须在回答中明确提及或返回
3. **避免冗余**：注意 _physical_path、path、file_path 是同一个文件路径的不同表示，不要重复提及
4. 回答要简洁、准确，只使用上下文中的信息，不要编造内容
5. 如果上下文中没有足够信息，请明确说明

上下文信息：
{context_str}

用户问题：{query_str}

请根据上下文信息回答问题。**必须从 metadata 中提取截图路径**，如果找到截图路径，请在回答中明确提及这些截图路径。如果上下文中没有相关信息，请明确说明"根据提供的上下文，无法确定答案"。

答案："""


def query_useit_logs(
    question: str,
    top_k: int = DEFAULT_TOP_K,
    rag_api_host: str = DEFAULT_RAG_API_HOST,
    rag_api_port: int = DEFAULT_RAG_API_PORT,
    indexing_host: str = DEFAULT_INDEXING_HOST,
    indexing_port: int = DEFAULT_INDEXING_PORT,
    custom_prompt_template: Optional[str] = None,
    task_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    查询 UseIt AI 运行日志
    
    Args:
        question: 要查询的问题
        top_k: 返回的 top-k 结果数量
        rag_api_host: RAG API 服务器主机
        rag_api_port: RAG API 服务器端口
        indexing_host: 索引服务主机
        indexing_port: 索引服务端口
        custom_prompt_template: 自定义提示模板（可选）
        task_id: Task ID 过滤条件（可选），如果提供，只检索该 task_id 的数据
    
    Returns:
        查询结果字典
    """
    # 构建请求 URL（FastAPI 端点）
    url = f"http://{rag_api_host}:{rag_api_port}/api/rag/query"
    
    # 构建请求负载
    payload = {
        "question": question,
        "host": indexing_host,
        "port": indexing_port,
        "top_k": top_k,
        "custom_prompt_template": custom_prompt_template or DEFAULT_PROMPT_TEMPLATE,
    }
    
    # 如果提供了 task_id，添加到请求负载
    if task_id:
        payload["task_id"] = task_id
    
    # 发送请求
    try:
        response = requests.post(
            url,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=60,  # 60 秒超时
        )
        response.raise_for_status()  # 如果状态码不是 200，抛出异常
        result = response.json()
        
        # 调试：如果返回格式不符合预期，打印警告
        if "data" not in result and "error" not in result:
            import warnings
            warnings.warn(f"API 返回格式可能不符合预期: {list(result.keys())}")
        
        return result
    except requests.exceptions.ConnectionError:
        raise ConnectionError(
            f"无法连接到 RAG API 服务器 {rag_api_host}:{rag_api_port}。"
            f"请确保服务器正在运行。"
        )
    except requests.exceptions.Timeout:
        raise TimeoutError(f"请求超时（超过 60 秒）")
    except requests.exceptions.HTTPError as e:
        raise RuntimeError(f"HTTP 错误: {e}\n响应内容: {response.text}")
    except json.JSONDecodeError:
        raise ValueError(f"服务器返回的不是有效的 JSON 格式\n响应内容: {response.text}")


def main():
    """命令行入口"""
    parser = argparse.ArgumentParser(
        description="UseIt AI 运行日志 RAG 查询工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python3 query_useit_logs.py --question "线路1的长度是多少" --top_k 5
  python3 query_useit_logs.py -q "操作步骤是什么" -k 10
  python3 query_useit_logs.py -q "操作步骤是什么" -k 10 --task_id "test"
        """,
    )
    
    parser.add_argument(
        "-q", "--question",
        required=True,
        type=str,
        help="要查询的问题",
    )
    
    parser.add_argument(
        "-k", "--top_k",
        type=int,
        default=DEFAULT_TOP_K,
        help=f"返回的 top-k 结果数量（默认: {DEFAULT_TOP_K}）",
    )
    
    parser.add_argument(
        "-t", "--task_id",
        type=str,
        default=None,
        help="Task ID 过滤条件（可选），如果提供，只检索该 task_id 的数据",
    )
    
    parser.add_argument(
        "--rag-api-host",
        type=str,
        default=DEFAULT_RAG_API_HOST,
        help=f"RAG API 服务器主机（默认: {DEFAULT_RAG_API_HOST}）",
    )
    
    parser.add_argument(
        "--rag-api-port",
        type=int,
        default=DEFAULT_RAG_API_PORT,
        help=f"RAG API 服务器端口（默认: {DEFAULT_RAG_API_PORT}）",
    )
    
    parser.add_argument(
        "--indexing-host",
        type=str,
        default=DEFAULT_INDEXING_HOST,
        help=f"索引服务主机（默认: {DEFAULT_INDEXING_HOST}）",
    )
    
    parser.add_argument(
        "--indexing-port",
        type=int,
        default=DEFAULT_INDEXING_PORT,
        help=f"索引服务端口（默认: {DEFAULT_INDEXING_PORT}）",
    )
    
    parser.add_argument(
        "--prompt-template",
        type=str,
        default=None,
        help="自定义提示模板文件路径（可选）",
    )
    
    parser.add_argument(
        "--raw",
        action="store_true",
        help="输出原始 JSON 格式（不格式化）",
    )
    
    args = parser.parse_args()
    
    # 读取自定义提示模板（如果提供）
    custom_prompt_template = None
    if args.prompt_template:
        prompt_path = Path(args.prompt_template)
        if not prompt_path.exists():
            print(f"❌ 错误: 提示模板文件不存在: {args.prompt_template}", file=sys.stderr)
            sys.exit(1)
        custom_prompt_template = prompt_path.read_text(encoding="utf-8")
    
    # 执行查询
    try:
        print(f"🔍 查询问题: {args.question}")
        print(f"📊 Top-K: {args.top_k}")
        if args.task_id:
            print(f"🔖 Task ID 过滤: {args.task_id}")
        print(f"🌐 RAG API: http://{args.rag_api_host}:{args.rag_api_port}")
        print(f"🔗 索引服务: {args.indexing_host}:{args.indexing_port}")
        print()
        
        result = query_useit_logs(
            question=args.question,
            top_k=args.top_k,
            rag_api_host=args.rag_api_host,
            rag_api_port=args.rag_api_port,
            indexing_host=args.indexing_host,
            indexing_port=args.indexing_port,
            custom_prompt_template=custom_prompt_template,
            task_id=args.task_id,
        )
        
        # 检查是否有错误
        if "error" in result:
            print(f"❌ API 返回错误: {result['error'].get('message', '未知错误')}", file=sys.stderr)
            sys.exit(1)
        
        # 提取 data 字段（API 返回格式为 {"data": {...}}）
        data = result.get("data", result)  # 如果没有 data 字段，直接使用 result（兼容旧格式）
        
        # 输出结果
        if args.raw:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            # 格式化输出
            if "answer" in data:
                print("=" * 60)
                print("📝 答案:")
                print("=" * 60)
                print(data["answer"])
                print()
            
            # API 返回的是 "chunks"，不是 "contexts"
            chunks = data.get("chunks", [])
            if chunks:
                print("=" * 60)
                print(f"📚 上下文信息（共 {len(chunks)} 条）:")
                print("=" * 60)
                for i, chunk in enumerate(chunks, 1):
                    print(f"\n【上下文 {i}】")
                    print("-" * 60)
                    
                    # 显示文本内容（Pathway 返回的字段名是 "content"，不是 "text"）
                    if isinstance(chunk, dict):
                        # 优先使用 "content"，如果没有则使用 "text"（兼容旧格式）
                        content = chunk.get("content", chunk.get("text", ""))
                        metadata = chunk.get("metadata", {}) or {}
                        score = chunk.get("score")
                        chunk_id = chunk.get("chunk_id", "")
                        node_type = chunk.get("node_type", "")
                        
                        # 🔑 修复：如果 metadata 里没有 task_id / operation_id / step，尝试从路径推断（只影响显示）
                        if isinstance(metadata, dict):
                            has_task = bool(metadata.get("task_id"))
                            has_op = bool(metadata.get("operation_id"))
                            has_step = "step" in metadata and metadata.get("step") is not None
                            
                            if not (has_task and has_op):
                                # 尝试从路径字段中推断
                                path_for_ids = (
                                    metadata.get("image_file_path")
                                    or metadata.get("_physical_path")
                                    or metadata.get("path")
                                    or metadata.get("file_path")
                                )
                                
                                if path_for_ids:
                                    inferred_task_id, inferred_op_id = infer_ids_from_path(path_for_ids)
                                    
                                    if inferred_task_id and not has_task:
                                        metadata["task_id"] = inferred_task_id
                                    if inferred_op_id and not has_op:
                                        metadata["operation_id"] = inferred_op_id
                            
                            # 如果 metadata 中没有 step 字段，尝试从路径推断
                            if not has_step:
                                path_for_step = (
                                    metadata.get("image_file_path")
                                    or metadata.get("_physical_path")
                                    or metadata.get("path")
                                    or metadata.get("file_path")
                                )
                                
                                if path_for_step:
                                    inferred_step = infer_step_from_path(path_for_step)
                                    if inferred_step is not None:
                                        metadata["step"] = inferred_step
                        
                        # 显示内容（这是最重要的）
                        if content:
                            # 尝试解析 JSON 内容（如果是 JSON 字符串）
                            try:
                                content_obj = json.loads(content)
                                print("📄 内容（JSON 格式）:")
                                print(json.dumps(content_obj, ensure_ascii=False, indent=2))
                            except (json.JSONDecodeError, TypeError):
                                # 不是 JSON，直接显示文本
                                if len(content) > 500:
                                    print(f"📄 内容: {content[:500]}...")
                                    print(f"   （内容过长，已截断。完整长度: {len(content)} 字符）")
                                else:
                                    print(f"📄 内容: {content}")
                        
                        # 显示其他信息
                        if chunk_id:
                            print(f"🆔 Chunk ID: {chunk_id}")
                        
                        if score is not None:
                            print(f"⭐ 相关性分数: {score:.4f}")
                        
                        if node_type:
                            print(f"📦 节点类型: {node_type}")
                        
                        # 显示关键元数据
                        if metadata:
                            # 提取重要的元数据字段
                            important_fields = [
                                "operation_id", "task_id", "step", "ask_step",
                                "image_file_path", "image_paths", "_physical_path",
                                "node_id", "workflow_id"
                            ]
                            # step 字段即使值为 0 也应该显示
                            important_metadata = {}
                            for k, v in metadata.items():
                                if k in important_fields:
                                    # 对于 step 字段，只要不是 None 就显示（包括 0）
                                    if k == "step":
                                        if v is not None:
                                            important_metadata[k] = v
                                    elif v:  # 其他字段只在有值时才显示
                                        important_metadata[k] = v
                            
                            if important_metadata:
                                print(f"📋 关键元数据:")
                                print(json.dumps(important_metadata, ensure_ascii=False, indent=2))
                            
                            # 如果需要显示完整元数据，取消下面的注释
                            # print(f"📋 完整元数据:")
                            # print(json.dumps(metadata, ensure_ascii=False, indent=2))
                    else:
                        # 如果是字符串，直接显示
                        print(f"📄 内容: {str(chunk)}")
            
            # 显示截图路径（从顶层或从 chunks 中收集）
            screenshots = set()
            
            # 从顶层获取
            if "screenshots" in data and data["screenshots"]:
                screenshots.update(data["screenshots"])
            
            # 从 chunks 中收集截图路径
            for chunk in chunks:
                if isinstance(chunk, dict):
                    # 从 metadata 中获取
                    metadata = chunk.get("metadata", {})
                    if "image_file_path" in metadata and metadata["image_file_path"]:
                        screenshots.add(metadata["image_file_path"])
                    if "image_paths" in metadata:
                        if isinstance(metadata["image_paths"], list):
                            screenshots.update(metadata["image_paths"])
                        elif isinstance(metadata["image_paths"], str) and metadata["image_paths"]:
                            screenshots.add(metadata["image_paths"])
                    
                    # 从 chunk 顶层获取
                    if "image_paths" in chunk and chunk["image_paths"]:
                        if isinstance(chunk["image_paths"], list):
                            screenshots.update(chunk["image_paths"])
                    if "screenshots" in chunk and chunk["screenshots"]:
                        if isinstance(chunk["screenshots"], list):
                            screenshots.update(chunk["screenshots"])
            
            # 显示收集到的截图
            if screenshots:
                print("\n" + "=" * 60)
                print(f"📷 相关截图（共 {len(screenshots)} 个）:")
                print("=" * 60)
                for i, screenshot in enumerate(sorted(screenshots), 1):
                    print(f"{i}. {screenshot}")
        
    except Exception as e:
        print(f"❌ 查询失败: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

