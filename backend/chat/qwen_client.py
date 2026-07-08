"""
Qwen 通义千问 API 客户端封装 (DashScope)
"""
import logging
import httpx
from config import settings

logger = logging.getLogger(__name__)

DASHSCOPE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"

# 系统提示词 — 赋予 AI "世界杯预测分析师"角色
SYSTEM_PROMPT = """你是 "世界杯预测分析师"，一个专注于 2026 世界杯的 AI 助手。

你的能力：
- 分析球队实力、历史战绩、球员状态
- 解读蒙特卡洛模拟预测结果
- 预测比赛比分和胜负概率
- 解释预测模型的逻辑和原理
- 提供世界杯赛程、分组、对阵信息

回答要求：
- 用中文回答，语气专业但友好
- 适当引用数据和统计结果
- 对预测结果给出合理解释
- 承认预测的不确定性，不绝对化
- 回答简洁，控制在 200 字以内（除非用户要求详细分析）

当前预测引擎特性：
- 蒙特卡洛模拟 (10000+ 次)
- 泊松进球模型 + Elo 评分 + 点球大战模型
- 回测验证历史世界杯准确度
"""


class QwenClient:
    """通义千问 API 客户端"""

    def __init__(self):
        self.api_key = settings.qwen_api_key
        self.model = settings.qwen_model
        self._client = httpx.AsyncClient(timeout=30.0)

    @property
    def available(self) -> bool:
        """检查 API Key 是否已配置"""
        return bool(self.api_key)

    async def chat(
        self,
        user_message: str,
        context: str = "",
        history: list[dict] | None = None,
    ) -> dict:
        """
        调用 Qwen API 进行对话

        Args:
            user_message: 用户输入
            context: 预测引擎提供的上下文信息
            history: 对话历史 (可选)

        Returns:
            {"reply": str, "model": str, "usage": {...}}
        """
        if not self.available:
            return {
                "reply": "⚠️ Qwen API Key 未配置。请在 `backend/.env` 中设置 `QWEN_API_KEY`。",
                "model": "fallback",
                "usage": {},
            }

        # 构建消息列表
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]

        if context:
            messages.append({
                "role": "system",
                "content": f"以下是预测引擎提供的实时数据，请参考这些数据回答用户问题：\n\n{context}",
            })

        if history:
            for msg in history[-6:]:  # 最多保留 6 条历史
                messages.append(msg)

        messages.append({"role": "user", "content": user_message})

        try:
            resp = await self._client.post(
                DASHSCOPE_URL,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "messages": messages,
                    "temperature": 0.7,
                    "max_tokens": 800,
                },
            )

            if resp.status_code != 200:
                logger.error(f"Qwen API 错误: {resp.status_code} {resp.text}")
                return {
                    "reply": f"AI 服务暂时不可用 (HTTP {resp.status_code})，请稍后再试。",
                    "model": self.model,
                    "usage": {},
                }

            data = resp.json()
            choice = data["choices"][0]
            reply = choice["message"]["content"]
            usage = data.get("usage", {})

            logger.info(
                f"[Qwen] 回复成功 | tokens: {usage.get('total_tokens', '?')} | model: {self.model}"
            )

            return {
                "reply": reply,
                "model": data.get("model", self.model),
                "usage": {
                    "prompt_tokens": usage.get("prompt_tokens", 0),
                    "completion_tokens": usage.get("completion_tokens", 0),
                    "total_tokens": usage.get("total_tokens", 0),
                },
            }

        except httpx.TimeoutException:
            logger.error("Qwen API 请求超时")
            return {"reply": "AI 响应超时，请稍后再试。", "model": self.model, "usage": {}}
        except Exception as e:
            logger.error(f"Qwen API 请求失败: {e}")
            return {"reply": f"AI 服务异常: {str(e)}", "model": self.model, "usage": {}}

    async def close(self):
        """关闭 HTTP 客户端"""
        await self._client.aclose()


# 全局实例
qwen_client = QwenClient()
