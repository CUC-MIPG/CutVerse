"""
测试函数：验证 Local Engine 能否正确获取 Excel 数据

用途：
1. 测试 Step 1 输出的参数是否能正确传递给 Local Engine
2. 验证 Local Engine 的 ExcelController._get_snapshot() 是否正常工作
3. 检查返回的 SheetContent 数据是否有效

使用方法：
    python test_local_engine.py
"""

import asyncio
import httpx
import json
import logging
from typing import Dict, Any

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def test_excel_snapshot(
    file_path: str,
    sheet_name: str,
    table_range: str = None,
    max_rows: int = 800,
    include_formulas: bool = True,
    include_formats: bool = False,
    local_engine_url: str = "http://localhost:8324"
):
    """
    测试 Local Engine 的 Excel 快照获取功能

    Args:
        file_path: Excel 文件路径（或 "ACTIVE_WORKBOOK"）
        sheet_name: 工作表名称
        table_range: 表格范围（可选）
        max_rows: 最大行数
        include_formulas: 是否包含公式
        include_formats: 是否包含格式
        local_engine_url: Local Engine 地址

    Returns:
        Dict: 包含测试结果的字典
    """
    logger.info("=" * 60)
    logger.info("开始测试 Local Engine Excel 快照获取")
    logger.info("=" * 60)

    # 构造 cua_request 参数（使用 AI Run 格式）
    # 注意：AI Run 使用 specific_sheet，Local Engine 使用 sheet_name
    # Router 会自动进行参数映射
    params = {
        "file_path": file_path,
        "specific_sheet": sheet_name,  # AI Run 格式使用 specific_sheet
        "snapshot_type": "full",
        "max_rows": max_rows,
        "include_formulas": include_formulas,
        "include_formats": include_formats
    }

    if table_range:
        params["table_range"] = table_range

    logger.info(f"请求参数:")
    logger.info(json.dumps(params, indent=2, ensure_ascii=False))

    # 调用 Local Engine 的 CUA Request endpoint
    # 这是 AI Run 调用的标准端点
    url = f"{local_engine_url}/execute_cua_request"

    # 构造完整的 cua_request
    cua_request = {
        "type": "cua_request",
        "requestId": f"test_req_{id(params)}",
        "requestType": "excel_snapshot",
        "params": params,
        "timeout": 60
    }

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            logger.info(f"\n发送请求到: {url}")
            logger.info(f"cua_request:")
            logger.info(json.dumps(cua_request, indent=2, ensure_ascii=False))

            response = await client.post(
                url,
                json=cua_request
            )

            response.raise_for_status()
            result = response.json()

            logger.info(f"\n✅ 请求成功!")
            logger.info("=" * 60)

            # 验证返回数据
            if "error" in result and result["error"]:
                logger.error(f"❌ Local Engine 返回错误: {result['error']}")
                return {
                    "success": False,
                    "error": result["error"],
                    "params": params
                }

            # 提取 data 字段
            data = result.get("data", {})

            # 验证必要字段
            dimensions = data.get("dimensions", {})
            rows = dimensions.get("rows", 0)
            cols = dimensions.get("cols", 0)

            logger.info(f"📊 Sheet 维度: {rows} 行 × {cols} 列")

            # 检查数据是否有效
            if rows == 0 or cols == 0:
                logger.error("❌ 返回的 Sheet 维度为 0，数据获取失败！")
                return {
                    "success": False,
                    "error": "Sheet dimensions are zero",
                    "result": result,
                    "params": params
                }

            # 显示数据样本
            sheet_data = data.get("data", [])
            logger.info(f"\n📝 数据样本 (前 5 条):")
            for i, cell in enumerate(sheet_data[:5]):
                logger.info(f"  Cell {i+1}: {cell}")

            logger.info(f"\n总共读取了 {len(sheet_data)} 个单元格")

            # 显示合并单元格信息
            merged_cells = data.get("merged_cells", [])
            if merged_cells:
                logger.info(f"\n🔗 合并单元格: {len(merged_cells)} 个")
                for mc in merged_cells[:3]:
                    logger.info(f"  {mc}")

            logger.info("\n" + "=" * 60)
            logger.info("✅ 测试通过！Local Engine 能够正确获取 Excel 数据")
            logger.info("=" * 60)

            return {
                "success": True,
                "dimensions": dimensions,
                "data_count": len(sheet_data),
                "merged_cells_count": len(merged_cells),
                "sample_data": sheet_data[:10],
                "params": params
            }

    except httpx.HTTPError as e:
        logger.error(f"❌ HTTP 请求失败: {e}")
        logger.error(f"请检查 Local Engine 是否在 {local_engine_url} 运行")
        return {
            "success": False,
            "error": f"HTTP Error: {str(e)}",
            "params": params
        }
    except Exception as e:
        logger.error(f"❌ 测试失败: {e}", exc_info=True)
        return {
            "success": False,
            "error": str(e),
            "params": params
        }


async def test_from_planning_output(
    planning_output_path: str = None,
    local_engine_url: str = "http://localhost:8324"
):
    """
    从 excel_param_planning_output.json 读取参数并测试

    Args:
        planning_output_path: 参数规划输出文件路径
        local_engine_url: Local Engine 地址
    """
    if not planning_output_path:
        # 默认路径
        planning_output_path = "D:/develop/Useit-New/AI_Run/logs/excel_param_planning_output.json"

    try:
        with open(planning_output_path, 'r', encoding='utf-8') as f:
            planning_output = json.load(f)

        logger.info(f"从文件读取参数: {planning_output_path}")

        # 提取参数
        file_path = planning_output.get("file_path", "ACTIVE_WORKBOOK")
        sheet_name = planning_output.get("sheet_name", "Sheet1")
        table_range = planning_output.get("table_range")

        logger.info(f"\n提取到的参数:")
        logger.info(f"  file_path: {file_path}")
        logger.info(f"  sheet_name: {sheet_name}")
        logger.info(f"  table_range: {table_range}")
        logger.info("")

        # 调用测试函数
        result = await test_excel_snapshot(
            file_path=file_path,
            sheet_name=sheet_name,
            table_range=table_range,
            local_engine_url=local_engine_url
        )

        # 保存测试结果
        output_path = planning_output_path.replace("_output.json", "_test_result.json")
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, ensure_ascii=False)

        logger.info(f"\n测试结果已保存到: {output_path}")

        return result

    except FileNotFoundError:
        logger.error(f"❌ 找不到文件: {planning_output_path}")
        logger.info("请先运行 Excel Node 生成参数规划输出")
        return {"success": False, "error": "Planning output file not found"}
    except json.JSONDecodeError as e:
        logger.error(f"❌ JSON 解析失败: {e}")
        return {"success": False, "error": "Invalid JSON format"}


async def test_with_custom_params():
    """使用自定义参数测试"""
    result = await test_excel_snapshot(
        file_path="ACTIVE_WORKBOOK",  # 或者使用真实路径，如 "C:\\data.xlsx"
        sheet_name="Sheet1",
        max_rows=100,
        include_formulas=True,
        include_formats=False
    )
    return result


async def test_with_real_data(local_engine_url: str = "http://localhost:8324"):
    """
    使用真实数据测试（来自 excel_data_request_input.json）

    测试数据:
    - file_path: D:\\develop\\Useit-New\\engineering_agent\\local_engine\\controllers\\excel\\preliminary_engineering_calculations\\test_space\\Final_test_1.xlsx
    - sheet_name: Sheet2
    - table_range: 1:235
    - max_rows: 800
    """
    logger.info("=" * 60)
    logger.info("使用真实数据测试 CUA Request")
    logger.info("=" * 60)

    # 构造完整的 cua_request（与 handler.py 中的格式完全一致）
    cua_request = {
        "type": "cua_request",
        "cuaId": "test_cua_001",
        "requestId": "test_request_001",
        "requestType": "excel_snapshot",
        "params": {
            "file_path": "D:\\develop\\Useit-New\\engineering_agent\\local_engine\\controllers\\excel\\preliminary_engineering_calculations\\test_space\\Final_test_1.xlsx",
            "sheet_name": "Sheet2",
            "snapshot_type": "full",
            "specific_sheet": "Sheet2",
            "include_formulas": True,
            "include_charts": False,
            "include_pivot_tables": False,
            "table_range": "1:235",
            "max_rows": 800
        },
        "timeout": 60,
        "description": "获取 Excel 文件 Final_test_1.xlsx 的工作表 Sheet2 数据"
    }

    url = f"{local_engine_url}/execute_cua_request"

    logger.info(f"发送 CUA Request 到: {url}")
    logger.info(f"\nCUA Request 内容:")
    logger.info(json.dumps(cua_request, indent=2, ensure_ascii=False))

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(url, json=cua_request)
            response.raise_for_status()
            result = response.json()

            logger.info(f"\n✅ CUA Request 成功!")
            logger.info("=" * 60)

            # 验证返回数据
            if result.get("success"):
                data = result.get("data", {})
                dimensions = data.get("dimensions", {})
                rows = dimensions.get("rows", 0)
                cols = dimensions.get("cols", 0)

                logger.info(f"📊 Sheet 维度: {rows} 行 × {cols} 列")

                if rows == 0 or cols == 0:
                    logger.error("❌ 返回的 Sheet 维度为 0，数据获取失败！")
                    return {
                        "success": False,
                        "error": "Sheet dimensions are zero",
                        "result": result
                    }

                sheet_data = data.get("data", [])
                logger.info(f"📝 总共读取了 {len(sheet_data)} 个单元格")

                # 显示数据样本
                logger.info(f"\n数据样本 (前 5 条):")
                for i, cell in enumerate(sheet_data[:5]):
                    logger.info(f"  Cell {i+1}: {cell}")

                # 显示合并单元格信息
                merged_cells = data.get("merged_cells", [])
                if merged_cells:
                    logger.info(f"\n🔗 合并单元格: {len(merged_cells)} 个")

                logger.info("\n" + "=" * 60)
                logger.info("✅ 测试通过！")
                logger.info("=" * 60)

                return {
                    "success": True,
                    "dimensions": dimensions,
                    "data_count": len(sheet_data),
                    "merged_cells_count": len(merged_cells),
                    "sample_data": sheet_data[:10],
                    "cua_request": cua_request
                }
            else:
                error = result.get("error", "Unknown error")
                logger.error(f"❌ Local Engine 返回错误: {error}")
                return {
                    "success": False,
                    "error": error,
                    "result": result
                }

    except httpx.HTTPError as e:
        logger.error(f"❌ HTTP 请求失败: {e}")
        logger.error(f"请检查 Local Engine 是否在 {local_engine_url} 运行")
        return {
            "success": False,
            "error": f"HTTP Error: {str(e)}"
        }
    except Exception as e:
        logger.error(f"❌ 测试失败: {e}", exc_info=True)
        return {
            "success": False,
            "error": str(e)
        }


async def test_direct_api(
    file_path: str,
    sheet_name: str,
    local_engine_url: str = "http://localhost:8324"
):
    """
    直接调用 Local Engine API 测试（不通过 cua_request 路由）

    用于测试 ExcelController._get_snapshot() 是否正常工作

    Args:
        file_path: Excel 文件路径
        sheet_name: 工作表名称
        local_engine_url: Local Engine 地址
    """
    logger.info("=" * 60)
    logger.info("直接 API 测试（不经过 cua_request 路由）")
    logger.info("=" * 60)

    # 直接调用 controller API
    url = f"{local_engine_url}/api/execute/excel"

    # 使用 Local Engine 格式（注意：这里用 sheet_name，不是 specific_sheet）
    request_data = {
        "action": "get_snapshot",
        "params": {
            "file_path": file_path,
            "sheet_name": sheet_name,  # Local Engine 格式
            "include_formulas": True,
            "include_formats": False,
            "max_rows": 100
        }
    }

    logger.info(f"请求 URL: {url}")
    logger.info(f"请求数据:")
    logger.info(json.dumps(request_data, indent=2, ensure_ascii=False))

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(url, json=request_data)
            response.raise_for_status()
            result = response.json()

            logger.info(f"\n✅ 直接 API 调用成功!")

            if result.get("success"):
                data = result.get("data", {})
                dimensions = data.get("dimensions", {})
                logger.info(f"📊 Sheet 维度: {dimensions.get('rows')} 行 × {dimensions.get('cols')} 列")
                logger.info(f"📝 数据单元格数: {len(data.get('data', []))}")
                return {"success": True, "result": result}
            else:
                logger.error(f"❌ API 返回错误: {result.get('error')}")
                return {"success": False, "error": result.get("error")}

    except Exception as e:
        logger.error(f"❌ 直接 API 调用失败: {e}", exc_info=True)
        return {"success": False, "error": str(e)}


if __name__ == "__main__":
    print("=" * 80)
    print("Excel Local Engine 测试工具")
    print("=" * 80)
    print("\n测试流程说明:")
    print("1. 构造 cua_request（与 handler.py 中格式完全一致）")
    print("2. 发送到 Local Engine 的 /execute_cua_request endpoint")
    print("3. 验证返回的 Excel 数据是否正确")
    print("\n注意事项:")
    print("- 确保 Local Engine 在 http://localhost:8324 运行")
    print("- 测试使用真实的 Excel 文件路径")
    print("=" * 80)

    # 测试模式 0: 使用真实数据测试（推荐）
    print("\n【模式 0】使用真实数据测试（推荐）")
    print("  → 使用硬编码的真实 cua_request 数据")
    print("  → file_path: Final_test_1.xlsx")
    print("  → sheet_name: Sheet2")
    print("  → table_range: 1:235")
    print("-" * 80)

    result0 = asyncio.run(test_with_real_data())

    if result0.get("success"):
        print("\n✅ 真实数据测试成功！")
        print(f"   维度: {result0.get('dimensions')}")
        print(f"   数据量: {result0.get('data_count')} 个单元格")
        print(f"   合并单元格: {result0.get('merged_cells_count')} 个")
    else:
        print("\n❌ 真实数据测试失败")
        print(f"   错误: {result0.get('error')}")

    # 测试模式 1: 从 planning output 读取参数（可选）
    print("\n" + "-" * 80)
    run_mode1 = input("\n是否运行【模式 1】从 planning output 读取参数测试？(y/n): ").strip().lower()

    if run_mode1 == 'y':
        print("\n【模式 1】从 excel_param_planning_output.json 读取参数测试")
        print("  → 模拟 AI Run 发送 cua_request 到 Local Engine")
        print("-" * 80)
        result1 = asyncio.run(test_from_planning_output())

        if result1.get("success"):
            print("\n✅ 测试成功！Local Engine 能够正确获取 Excel 数据")
            print(f"   维度: {result1.get('dimensions')}")
            print(f"   数据量: {result1.get('data_count')} 个单元格")
        else:
            print("\n❌ 测试失败")
            print(f"   错误: {result1.get('error')}")
    else:
        print("跳过模式 1 测试")

    # 测试模式 2: 直接 API 调用（可选）
    print("\n" + "-" * 80)
    run_mode2 = input("\n是否运行【模式 2】直接 API 测试？(y/n): ").strip().lower()

    if run_mode2 == 'y':
        print("\n【模式 2】直接 API 调用测试")
        print("  → 直接调用 /api/execute/excel endpoint")
        print("-" * 80)
        result2 = asyncio.run(test_direct_api(
            file_path="D:\\develop\\Useit-New\\engineering_agent\\local_engine\\controllers\\excel\\preliminary_engineering_calculations\\test_space\\Final_test_1.xlsx",
            sheet_name="Sheet2"
        ))
        if result2.get("success"):
            print("\n✅ 直接 API 测试成功！")
        else:
            print(f"\n❌ 直接 API 测试失败: {result2.get('error')}")
    else:
        print("跳过模式 2 测试")

    print("\n" + "=" * 80)
    print("测试完成")
    print("=" * 80)
