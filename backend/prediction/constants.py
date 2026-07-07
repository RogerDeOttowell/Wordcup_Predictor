"""
世界杯预测Agent - 预测常量与配置数据
包含 2026 世界杯分组、签表、东道主、洲际归属等静态数据
"""

# 2026世界杯小组分组
GROUPS_2026 = [
    {"name": "A", "teams": ["United States", "Morocco", "Scotland", "Burkina Faso"]},
    {"name": "B", "teams": ["Argentina", "Australia", "Denmark", "New Zealand"]},
    {"name": "C", "teams": ["Mexico", "Ecuador", "Venezuela", "Honduras"]},
    {"name": "D", "teams": ["France", "Colombia", "Paraguay", "New Caledonia"]},
    {"name": "E", "teams": ["Brazil", "Netherlands", "Palestine", "Costa Rica"]},
    {"name": "F", "teams": ["Spain", "Croatia", "Bolivia", "El Salvador"]},
    {"name": "G", "teams": ["Portugal", "Egypt", "Iran", "Uruguay"]},
    {"name": "H", "teams": ["Germany", "Curacao", "Ivory Coast", "Japan"]},
    {"name": "I", "teams": ["Italy", "Norway", "Ghana", "Haiti"]},
    {"name": "J", "teams": ["England", "Peru", "Albania", "Tunisia"]},
    {"name": "K", "teams": ["Belgium", "South Korea", "Cameroon", "Guatemala"]},
    {"name": "L", "teams": ["Chile", "Canada", "Switzerland", "Qatar"]},
]

# 小组赛对阵模板（4队循环，共6场）
GROUP_MATCH_PAIRS = [(0, 1), (2, 3), (0, 2), (1, 3), (0, 3), (1, 2)]

# 2026淘汰赛 R32 签表（32队，用小组别名索引）
# 每组前2名(24) + 8支最佳第3名 = 32强
R32_BRACKET_KEYS = [
    "A1", "C3", "E1", "D2",
    "B1", "F3", "G1", "I3",
    "D1", "A3", "F1", "B2",
    "E2", "K2", "H1", "J1",
    "C1", "G3", "I1", "L2",
    "G2", "B3", "J2", "E3",
    "F2", "A2", "H2", "K1",
    "D3", "L1", "C2", "I2",
]

# 2026世界杯东道主
HOSTS_2026 = {"United States", "Mexico", "Canada"}

# 各大洲足联归属
CONFEDERATION_MAP = {
    # UEFA (欧洲)
    "France": "UEFA", "Germany": "UEFA", "England": "UEFA", "Spain": "UEFA",
    "Portugal": "UEFA", "Netherlands": "UEFA", "Belgium": "UEFA", "Italy": "UEFA",
    "Croatia": "UEFA", "Denmark": "UEFA", "Switzerland": "UEFA", "Norway": "UEFA",
    "Scotland": "UEFA", "Albania": "UEFA",
    # CONMEBOL (南美)
    "Argentina": "CONMEBOL", "Brazil": "CONMEBOL", "Colombia": "CONMEBOL",
    "Uruguay": "CONMEBOL", "Chile": "CONMEBOL", "Ecuador": "CONMEBOL",
    "Paraguay": "CONMEBOL", "Venezuela": "CONMEBOL", "Peru": "CONMEBOL",
    "Bolivia": "CONMEBOL",
    # CONCACAF (中北美)
    "United States": "CONCACAF", "Mexico": "CONCACAF", "Canada": "CONCACAF",
    "Costa Rica": "CONCACAF", "Honduras": "CONCACAF", "El Salvador": "CONCACAF",
    "Guatemala": "CONCACAF", "Curacao": "CONCACAF", "Haiti": "CONCACAF",
    # CAF (非洲)
    "Morocco": "CAF", "Egypt": "CAF", "Tunisia": "CAF", "Cameroon": "CAF",
    "Ghana": "CAF", "Ivory Coast": "CAF", "Burkina Faso": "CAF",
    # AFC (亚洲)
    "Japan": "AFC", "South Korea": "AFC", "Iran": "AFC", "Australia": "AFC",
    "Palestine": "AFC", "Qatar": "AFC",
    # OFC (大洋洲)
    "New Zealand": "OFC", "New Caledonia": "OFC",
}

# 历届世界杯冠军（用于回测验证）
HISTORICAL_CHAMPIONS = {
    2022: "Argentina",
    2018: "France",
    2014: "Germany",
    2010: "Spain",
    2006: "Italy",
    2002: "Brazil",
    1998: "France",
    1994: "Brazil",
    1990: "Germany",
    1986: "Argentina",
    1982: "Italy",
    1978: "Argentina",
    1974: "Germany",
    1970: "Brazil",
    1966: "England",
    1962: "Brazil",
    1958: "Brazil",
    1954: "Germany",
    1950: "Uruguay",
    1938: "Italy",
    1934: "Italy",
    1930: "Uruguay",
}

# Elo 评分相关常量
ELO_INITIAL = 1500
ELO_DECAY_FACTOR = 0.95  # 每届未参赛球队Elo向均值回归5%
ELO_STAGE_K = {
    "Group": 20, "R16": 30, "QF": 40,
    "SF": 50, "Final": 60, "3rdPlace": 20,
    "Continental": 25, "Qualifier": 15, "Friendly": 10,
}
KNOCKOUT_STAGES = {"R16", "QF", "SF", "Final", "3rdPlace"}

# 配对矩阵权重
PAIR_STAGE_WEIGHTS = {
    "Group": 1.0, "R16": 1.1, "QF": 1.2,
    "SF": 1.3, "Final": 1.5, "3rdPlace": 1.0,
    "Continental": 0.8, "Qualifier": 0.5, "Friendly": 0.3,
}

# Poisson 进球模型
POISSON_BASE_LAM = 1.4      # 世界杯平均每队进球约1.4
POISSON_HOST_LAM = 1.08     # 东道主 λ 温和加成
POISSON_ELO_ADJ_CAP = 0.4   # Elo差值对 λ 的修正上限
