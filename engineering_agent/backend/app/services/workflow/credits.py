"""
Credits - Token Usage 积分扣费模块

职责：
- 根据 token_usage 数据计算应扣积分（仅 key_source=="official" 的部分）
- 通过 Supabase REST API 扣除用户积分并记录交易

数据流（逐 step 扣费）：
  executor.py 每收到 _internal_step_token_usage
    → 从 current_step 取当前 step 的增量
    → calculate_credits_from_step() 计算本 step 应扣积分
    → deduct_credits() 写入 Supabase
"""

import os
import uuid
import math
import logging
from typing import Dict, Optional

import requests

logger = logging.getLogger(__name__)

# ===== 模型费率表（Credits / 1K tokens）=====
# input / output 分开计价；未匹配的模型使用 _default
MODEL_RATES: Dict[str, Dict[str, float]] = {
    # OpenAI
    "gpt-4":            {"input": 10, "output": 10},
    "gpt-4o":           {"input": 8,  "output": 8},
    "gpt-4o-mini":      {"input": 2,  "output": 2},
    "gpt-4.1":          {"input": 8,  "output": 8},
    "gpt-4.1-mini":     {"input": 2,  "output": 2},
    "gpt-4.1-nano":     {"input": 1,  "output": 1},
    "gpt-3.5":          {"input": 1,  "output": 1},
    "gpt-3.5-turbo":    {"input": 1,  "output": 1},
    # Claude
    "claude":           {"input": 8,  "output": 8},
    "claude-sonnet":    {"input": 8,  "output": 8},
    "claude-haiku":     {"input": 2,  "output": 2},
    # Gemini
    "gemini":           {"input": 5,  "output": 5},
    "gemini-2.5-flash": {"input": 2,  "output": 2},
    "gemini-2.5-pro":   {"input": 5,  "output": 5},
    # 默认
    "_default":         {"input": 5,  "output": 5},
}


# ---------------------------------------------------------------------------
# 内部工具
# ---------------------------------------------------------------------------

def _strip_env(v: str) -> str:
    s = str(v).strip()
    if (s.startswith('"') and s.endswith('"')) or (s.startswith("'") and s.endswith("'")):
        s = s[1:-1].strip()
    return s


def _env(names: list[str]) -> str:
    for n in names:
        v = os.getenv(n)
        if v and str(v).strip():
            return _strip_env(v)
    raise RuntimeError(f"Missing env var: {names}")


def _supabase_url() -> str:
    return _env(["SUPABASE_URL", "SUPABASE_PROJECT_URL", "SUPABASE_PORJECT_URL"]).rstrip("/")


def _service_key() -> str:
    return _env(["SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_SERVICE_KEY"])


def _match_rate(model_name: str) -> Dict[str, float]:
    """根据模型名匹配费率（前缀匹配）"""
    model_lower = model_name.lower()
    # 精确匹配
    if model_lower in MODEL_RATES:
        return MODEL_RATES[model_lower]
    # 前缀匹配（从长到短）
    for key in sorted(MODEL_RATES.keys(), key=len, reverse=True):
        if key != "_default" and model_lower.startswith(key):
            return MODEL_RATES[key]
    return MODEL_RATES["_default"]


# ---------------------------------------------------------------------------
# 公开接口
# ---------------------------------------------------------------------------

def _calculate_credits(usage_by_model: list, label: str = "") -> int:
    """
    通用计费：根据 usage_by_model 列表计算应扣积分。

    只对 key_source == "official" 的条目计费。
    返回值 >= 0，向上取整到整数。
    """
    total_credits = 0.0

    for entry in usage_by_model:
        if entry.get("key_source") != "official":
            print(f"[CREDITS] ⏭️  跳过 model={entry.get('model')}, key_source={entry.get('key_source')} (用户自有key)")
            continue

        model = entry.get("model", "unknown")
        rate = _match_rate(model)
        input_tokens = entry.get("input_tokens", 0)
        output_tokens = entry.get("output_tokens", 0)

        credits = (input_tokens / 1000.0) * rate["input"] + \
                  (output_tokens / 1000.0) * rate["output"]
        total_credits += credits
        print(f"[CREDITS] 📊 {label}model={model}, in={input_tokens}, out={output_tokens}, rate={rate['input']}/{rate['output']}, credits={credits:.2f}")

    result = math.ceil(total_credits)
    if result > 0:
        print(f"[CREDITS] 🧮 {label}应扣积分: {result} (原始: {total_credits:.2f})")
    else:
        print(f"[CREDITS] 🧮 {label}无需扣费 (无 official key 调用)")
    return result


def calculate_credits_from_step(token_usage: dict) -> int:
    """
    根据 token_usage.current_step 计算 **本 step** 应扣积分。
    这是 executor 每个 step 应调用的接口。
    """
    current_step = token_usage.get("current_step") or {}
    usage_by_model = current_step.get("usage_by_model") or []
    step_number = current_step.get("step_number", "?")
    return _calculate_credits(usage_by_model, label=f"step#{step_number} ")


def calculate_credits_from_usage(token_usage: dict) -> int:
    """
    根据 token_usage（累计）计算整个 workflow 应扣积分。
    仅用于兜底/审计，正常路径应使用 calculate_credits_from_step 逐 step 扣。
    """
    usage_by_model = token_usage.get("usage_by_model") or []
    return _calculate_credits(usage_by_model, label="total ")


def get_balance(user_id: str) -> float:
    """查询用户当前积分余额"""
    url = _supabase_url()
    key = _service_key()
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }

    resp = requests.get(
        f"{url}/rest/v1/profiles?id=eq.{user_id}&select=credits_balance",
        headers=headers,
        timeout=10,
    )
    if resp.status_code != 200:
        logger.error(f"[Credits] 查询余额失败: status={resp.status_code}, body={resp.text}")
        return 0.0

    rows = resp.json()
    if rows:
        return float(rows[0].get("credits_balance", 0) or 0)
    return 0.0


def deduct_credits(
    user_id: str,
    amount: float,
    description: str,
    reference_id: Optional[str] = None,
) -> Optional[float]:
    """
    扣除用户积分并记录交易。

    Returns:
        扣除后的新余额，失败返回 None。
    """
    if amount <= 0:
        print(f"[CREDITS] ⏭️  amount={amount}, 跳过扣费")
        return None

    url = _supabase_url()
    key = _service_key()
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "Prefer": "return=representation",
    }

    try:
        # 1. 获取当前余额
        current_balance = get_balance(user_id)

        # 2. 余额不足 → 仍然扣到 0（不中断工作流，但记录警告）
        if current_balance < amount:
            print(f"[CREDITS] ⚠️  余额不足: balance={current_balance}, required={amount}, user={user_id[:8]}...")

        new_balance = max(current_balance - amount, 0)

        # 3. 更新余额
        print(f"[CREDITS] 💳 扣费中: user={user_id[:8]}..., amount=-{amount}, balance={current_balance}→{new_balance}")
        resp = requests.patch(
            f"{url}/rest/v1/profiles?id=eq.{user_id}",
            json={"credits_balance": new_balance},
            headers=headers,
            timeout=10,
        )
        if resp.status_code not in (200, 204):
            print(f"[CREDITS] ❌ 更新余额失败: {resp.status_code} {resp.text}")
            return None

        # 4. 记录交易
        tx = {
            "id": str(uuid.uuid4()),
            "user_id": user_id,
            "amount": -amount,  # 负数表示扣除
            "type": "usage",
            "description": description,
        }
        if reference_id:
            tx["reference_id"] = reference_id

        resp = requests.post(
            f"{url}/rest/v1/credit_transactions",
            json=tx,
            headers=headers,
            timeout=10,
        )
        if resp.status_code not in (200, 201):
            print(f"[CREDITS] ⚠️  记录交易失败（积分已扣）: {resp.status_code} {resp.text}")

        print(f"[CREDITS] ✅ 扣费完成: user={user_id[:8]}..., -{amount} credits, 余额={new_balance}, desc=\"{description}\"")
        return new_balance

    except Exception as e:
        print(f"[CREDITS] ❌ 扣费异常: {e}")
        logger.error(f"[Credits] 扣费异常: {e}", exc_info=True)
        return None
