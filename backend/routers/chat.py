"""
AI 对话 API 路由 — 基于 Qwen 通义千问
"""
import logging
from fastapi import APIRouter, Query, Depends
from pydantic import BaseModel
from chat import qwen_client
from middleware import rate_limit
from prediction.engine import engine

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["AI对话"])

# 对话端点限流: 每分钟 10 次
_chat_limiter = rate_limit(10, 60)


class ChatRequest(BaseModel):
    message: str
    history: list[dict] | None = None


def _build_context(message: str) -> str:
    """根据用户问题智能构建上下文"""
    parts = []

    # 始终包含预测引擎状态
    if engine._loaded:
        parts.append(f"预测引擎已加载: {len(engine.team_strength)} 支球队 Elo 评分")

    # 关键词触发: 如果用户提到某支球队，尝试获取该队概率
    msg_lower = message.lower()
    team_keywords = [
        "brazil", "argentina", "france", "germany", "spain", "england",
        "italy", "portugal", "netherlands", "belgium", "croatia", "uruguay",
        "mexico", "japan", "korea", "usa", "morocco",
    ]
    mentioned_teams = [t for t in team_keywords if t in msg_lower]

    if mentioned_teams and engine._loaded:
        try:
            result = engine.predict_match(
                mentioned_teams[0],
                mentioned_teams[1] if len(mentioned_teams) > 1 else "brazil",
                n_simulations=2000,
            )
            parts.append(f"相关比赛预测: {result['team_a']['name']} vs {result['team_b']['name']}")
            parts.append(f"预测比分: {result['predicted_score']}")
            parts.append(f"胜负概率: {result['team_a']['name']} {result['win_prob']['team_a']}%, "
                        f"平 {result['win_prob']['draw']}%, "
                        f"{result['team_b']['name']} {result['win_prob']['team_b']}%")
        except Exception:
            pass

    # 模型特征
    parts.append("预测模型: 蒙特卡洛模拟 + 泊松进球 + Elo评分(时间衰减) + 点球大战")

    return "\n".join(parts)


@router.post("/send", summary="AI 对话", dependencies=[Depends(_chat_limiter)])
async def chat_send(req: ChatRequest):
    """
    与 AI 世界杯分析师对话

    输入自然语言问题，AI 会结合预测引擎数据回答
    """
    if not req.message.strip():
        return {"success": False, "error": "消息不能为空"}

    context = _build_context(req.message)

    result = await qwen_client.chat(
        user_message=req.message.strip(),
        context=context,
        history=req.history,
    )

    return {
        "success": True,
        "data": {
            "reply": result["reply"],
            "model": result["model"],
            "usage": result["usage"],
        },
    }


@router.get("/status", summary="AI 对话状态")
async def chat_status():
    """检查 Qwen API 是否可用"""
    return {
        "success": True,
        "data": {
            "available": qwen_client.available,
            "model": qwen_client.model,
            "provider": "通义千问 (DashScope)",
        },
    }


@router.get("/suggestions", summary="推荐问题")
async def chat_suggestions():
    """返回推荐的对话问题"""
    return {
        "success": True,
        "data": [
            "2026 世界杯谁最有可能夺冠？",
            "Brazil 和 Argentina 哪队更强？",
            "解释一下蒙特卡洛模拟是怎么预测的",
            "小组赛哪些队伍出线概率最高？",
            "中国有机会参加 2026 世界杯吗？",
            "预测一下决赛的对阵和比分",
        ],
    }
