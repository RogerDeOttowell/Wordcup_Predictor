"""API路由模块"""
from routers.teams import router as teams_router
from routers.matches import router as matches_router
from routers.players import router as players_router
from routers.groups import router as groups_router
from routers.collector import router as collector_router
from routers.analysis import router as analysis_router
from routers.prediction import router as prediction_router
from routers.chat import router as chat_router
from routers.live import router as live_router

all_routers = [teams_router, matches_router, players_router, groups_router, collector_router, analysis_router, prediction_router, chat_router, live_router]
