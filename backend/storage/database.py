"""
世界杯预测Agent - 数据库存储层
基于 aiosqlite 实现异步 SQLite 操作
"""
import aiosqlite
import json
from pathlib import Path
from typing import Optional
from config import DB_PATH, DATA_DIR


class Database:
    """SQLite 异步数据库管理器"""

    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        DATA_DIR.mkdir(parents=True, exist_ok=True)

    async def connect(self):
        """建立连接并初始化表"""
        self.conn = await aiosqlite.connect(str(self.db_path))
        self.conn.row_factory = aiosqlite.Row
        # WAL 模式: 提升并发读写性能
        await self.conn.execute("PRAGMA journal_mode=WAL")
        await self.conn.execute("PRAGMA synchronous=NORMAL")
        await self.conn.execute("PRAGMA cache_size=-64000")  # 64MB 缓存
        await self._create_tables()

    async def close(self):
        """关闭连接"""
        if self.conn:
            await self.conn.close()

    async def _create_tables(self):
        """创建所有数据表"""
        await self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS teams (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                name_cn TEXT DEFAULT '',
                fifa_code TEXT DEFAULT '',
                confederation TEXT DEFAULT '',
                fifa_ranking INTEGER,
                elo_rating REAL,
                group_name TEXT,
                coach TEXT DEFAULT '',
                founded INTEGER,
                world_cup_appearances INTEGER DEFAULT 0,
                world_cup_titles INTEGER DEFAULT 0,
                best_result TEXT DEFAULT '',
                last_appearance INTEGER,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS players (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                name_cn TEXT DEFAULT '',
                team TEXT NOT NULL,
                position TEXT DEFAULT '',
                club TEXT DEFAULT '',
                age INTEGER,
                caps INTEGER DEFAULT 0,
                goals INTEGER DEFAULT 0,
                market_value TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS historical_matches (
                id TEXT PRIMARY KEY,
                year INTEGER NOT NULL,
                stage TEXT NOT NULL,
                date TEXT DEFAULT '',
                home_team TEXT NOT NULL,
                away_team TEXT NOT NULL,
                home_score INTEGER,
                away_score INTEGER,
                home_pen INTEGER,
                away_pen INTEGER,
                venue TEXT DEFAULT '',
                city TEXT DEFAULT '',
                attendance INTEGER,
                competition TEXT DEFAULT 'worldcup'
            );

            CREATE TABLE IF NOT EXISTS world_cup_editions (
                year INTEGER PRIMARY KEY,
                host TEXT DEFAULT '',
                champion TEXT DEFAULT '',
                runner_up TEXT DEFAULT '',
                third TEXT DEFAULT '',
                fourth TEXT DEFAULT '',
                goals_scored INTEGER DEFAULT 0,
                matches_played INTEGER DEFAULT 0,
                top_scorer TEXT DEFAULT '',
                top_scorer_goals INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS groups_2026 (
                id TEXT PRIMARY KEY,
                group_name TEXT NOT NULL,
                teams TEXT NOT NULL,
                matches TEXT DEFAULT '[]'
            );

            CREATE TABLE IF NOT EXISTS match_schedule (
                match_id TEXT PRIMARY KEY,
                stage TEXT NOT NULL,
                match_number INTEGER,
                team_a TEXT DEFAULT '',
                team_b TEXT DEFAULT '',
                date TEXT DEFAULT '',
                venue TEXT DEFAULT '',
                city TEXT DEFAULT '',
                group_name TEXT
            );

            CREATE TABLE IF NOT EXISTS collection_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                collector TEXT NOT NULL,
                status TEXT DEFAULT 'pending',
                records_count INTEGER DEFAULT 0,
                message TEXT DEFAULT '',
                started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                finished_at TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS live_results (
                id TEXT PRIMARY KEY,
                group_name TEXT DEFAULT '',
                stage TEXT NOT NULL DEFAULT 'Group',
                match_number INTEGER,
                home_team TEXT NOT NULL,
                away_team TEXT NOT NULL,
                home_score INTEGER,
                away_score INTEGER,
                home_pen INTEGER,
                away_pen INTEGER,
                played_at TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE INDEX IF NOT EXISTS idx_matches_year ON historical_matches(year);
            CREATE INDEX IF NOT EXISTS idx_matches_team ON historical_matches(home_team);
            CREATE INDEX IF NOT EXISTS idx_players_team ON players(team);
            CREATE INDEX IF NOT EXISTS idx_teams_ranking ON teams(fifa_ranking);
        """)

        # 迁移: 添加 competition 字段（已存在的表）
        try:
            await self.conn.execute(
                "ALTER TABLE historical_matches ADD COLUMN competition TEXT DEFAULT 'worldcup'"
            )
            await self.conn.commit()
        except Exception:
            pass  # 字段已存在则跳过
        await self.conn.commit()

    # ==================== 通用插入方法 ====================

    async def insert_team(self, team: dict) -> None:
        """插入或更新球队"""
        await self.conn.execute("""
            INSERT OR REPLACE INTO teams
            (id, name, name_cn, fifa_code, confederation, fifa_ranking,
             elo_rating, group_name, coach, founded,
             world_cup_appearances, world_cup_titles, best_result, last_appearance)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            team.get("id", team["name"]),
            team["name"],
            team.get("name_cn", ""),
            team.get("fifa_code", ""),
            team.get("confederation", ""),
            team.get("fifa_ranking"),
            team.get("elo_rating"),
            team.get("group"),
            team.get("coach", ""),
            team.get("founded"),
            team.get("world_cup_appearances", 0),
            team.get("world_cup_titles", 0),
            team.get("best_result", ""),
            team.get("last_appearance"),
        ))
        await self.conn.commit()

    async def insert_match(self, match: dict) -> None:
        """插入历史比赛记录"""
        await self.conn.execute("""
            INSERT OR REPLACE INTO historical_matches
            (id, year, stage, date, home_team, away_team,
             home_score, away_score, home_pen, away_pen,
             venue, city, attendance, competition)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            match.get("id", f"{match['year']}_{match['home_team']}_{match['away_team']}"),
            match["year"],
            match["stage"],
            match.get("date", ""),
            match["home_team"],
            match["away_team"],
            match.get("home_score"),
            match.get("away_score"),
            match.get("home_pen"),
            match.get("away_pen"),
            match.get("venue", ""),
            match.get("city", ""),
            match.get("attendance"),
            match.get("competition", "worldcup"),
        ))
        await self.conn.commit()

    async def insert_player(self, player: dict) -> None:
        """插入或更新球员"""
        await self.conn.execute("""
            INSERT OR REPLACE INTO players
            (id, name, name_cn, team, position, club, age, caps, goals, market_value)
            VALUES (?,?,?,?,?,?,?,?,?,?)
        """, (
            player.get("id", f"{player['team']}_{player['name']}"),
            player["name"],
            player.get("name_cn", ""),
            player["team"],
            player.get("position", ""),
            player.get("club", ""),
            player.get("age"),
            player.get("caps", 0),
            player.get("goals", 0),
            player.get("market_value"),
        ))
        await self.conn.commit()

    async def insert_group(self, group: dict) -> None:
        """插入2026小组信息"""
        await self.conn.execute("""
            INSERT OR REPLACE INTO groups_2026
            (id, group_name, teams, matches)
            VALUES (?,?,?,?)
        """, (
            group.get("group_name", ""),
            group.get("group_name", ""),
            json.dumps(group.get("teams", []), ensure_ascii=False),
            json.dumps(group.get("matches", []), ensure_ascii=False),
        ))
        await self.conn.commit()

    async def insert_edition(self, edition: dict) -> None:
        """插入世界杯届次信息"""
        await self.conn.execute("""
            INSERT OR REPLACE INTO world_cup_editions
            (year, host, champion, runner_up, third, fourth,
             goals_scored, matches_played, top_scorer, top_scorer_goals)
            VALUES (?,?,?,?,?,?,?,?,?,?)
        """, (
            edition["year"],
            edition.get("host", ""),
            edition.get("champion", ""),
            edition.get("runner_up", ""),
            edition.get("third", ""),
            edition.get("fourth", ""),
            edition.get("goals_scored", 0),
            edition.get("matches_played", 0),
            edition.get("top_scorer", ""),
            edition.get("top_scorer_goals", 0),
        ))
        await self.conn.commit()

    # ==================== 批量写入方法 ====================

    async def insert_many_matches(self, matches: list[dict]) -> int:
        """批量插入比赛记录（单次 commit，性能提升 5-10x）"""
        if not matches:
            return 0
        rows = [
            (
                m.get("id", f"{m['year']}_{m['home_team']}_{m['away_team']}"),
                m["year"],
                m["stage"],
                m.get("date", ""),
                m["home_team"],
                m["away_team"],
                m.get("home_score"),
                m.get("away_score"),
                m.get("home_pen"),
                m.get("away_pen"),
                m.get("venue", ""),
                m.get("city", ""),
                m.get("attendance"),
                m.get("competition", "worldcup"),
            )
            for m in matches
        ]
        await self.conn.executemany(
            "INSERT OR REPLACE INTO historical_matches "
            "(id, year, stage, date, home_team, away_team, "
            "home_score, away_score, home_pen, away_pen, "
            "venue, city, attendance, competition) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            rows,
        )
        await self.conn.commit()
        return len(rows)

    async def insert_many_teams(self, teams: list[dict]) -> int:
        """批量插入球队记录"""
        if not teams:
            return 0
        rows = [
            (
                t.get("id", t["name"]),
                t["name"],
                t.get("name_cn", ""),
                t.get("fifa_code", ""),
                t.get("confederation", ""),
                t.get("fifa_ranking"),
                t.get("elo_rating"),
                t.get("group"),
                t.get("coach", ""),
                t.get("founded"),
                t.get("world_cup_appearances", 0),
                t.get("world_cup_titles", 0),
                t.get("best_result", ""),
                t.get("last_appearance"),
            )
            for t in teams
        ]
        await self.conn.executemany(
            "INSERT OR REPLACE INTO teams "
            "(id, name, name_cn, fifa_code, confederation, fifa_ranking, "
            "elo_rating, group_name, coach, founded, "
            "world_cup_appearances, world_cup_titles, best_result, last_appearance) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            rows,
        )
        await self.conn.commit()
        return len(rows)

    async def insert_many_players(self, players: list[dict]) -> int:
        """批量插入球员记录"""
        if not players:
            return 0
        rows = [
            (
                p.get("id", f"{p['team']}_{p['name']}"),
                p["name"],
                p.get("name_cn", ""),
                p["team"],
                p.get("position", ""),
                p.get("club", ""),
                p.get("age"),
                p.get("caps", 0),
                p.get("goals", 0),
                p.get("market_value"),
            )
            for p in players
        ]
        await self.conn.executemany(
            "INSERT OR REPLACE INTO players "
            "(id, name, name_cn, team, position, club, age, caps, goals, market_value) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            rows,
        )
        await self.conn.commit()
        return len(rows)

    async def insert_many_editions(self, editions: list[dict]) -> int:
        """批量插入届次信息"""
        if not editions:
            return 0
        rows = [
            (
                e["year"],
                e.get("host", ""),
                e.get("champion", ""),
                e.get("runner_up", ""),
                e.get("third", ""),
                e.get("fourth", ""),
                e.get("goals_scored", 0),
                e.get("matches_played", 0),
                e.get("top_scorer", ""),
                e.get("top_scorer_goals", 0),
            )
            for e in editions
        ]
        await self.conn.executemany(
            "INSERT OR REPLACE INTO world_cup_editions "
            "(year, host, champion, runner_up, third, fourth, "
            "goals_scored, matches_played, top_scorer, top_scorer_goals) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            rows,
        )
        await self.conn.commit()
        return len(rows)

    # ==================== 查询方法 ====================

    async def get_all_teams(self) -> list[dict]:
        """获取所有球队"""
        async with self.conn.execute("SELECT * FROM teams ORDER BY fifa_ranking") as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

    async def get_team(self, name: str) -> Optional[dict]:
        """按名称获取球队"""
        async with self.conn.execute("SELECT * FROM teams WHERE name=? OR name_cn=?", (name, name)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None

    async def get_matches_by_year(self, year: int) -> list[dict]:
        """获取某届世界杯所有比赛"""
        async with self.conn.execute(
            "SELECT * FROM historical_matches WHERE year=? ORDER BY date", (year,)
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

    async def get_team_matches(self, team_name: str, year: Optional[int] = None) -> list[dict]:
        """获取某队所有比赛"""
        if year:
            sql = "SELECT * FROM historical_matches WHERE year=? AND (home_team=? OR away_team=?) ORDER BY date"
            params = (year, team_name, team_name)
        else:
            sql = "SELECT * FROM historical_matches WHERE home_team=? OR away_team=? ORDER BY year, date"
            params = (team_name, team_name)
        async with self.conn.execute(sql, params) as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

    async def get_head_to_head(self, team_a: str, team_b: str) -> dict:
        """
        获取两队历史交锋统计 + 比赛记录
        使用 SQL 聚合胜负关系，避免 Python 层遍历
        """
        # 统计胜负关系（以 team_a 视角）
        stats_sql = """
            WITH matchups AS (
                SELECT
                    CASE WHEN home_team=? THEN home_score ELSE away_score END AS goals_a,
                    CASE WHEN home_team=? THEN away_score ELSE home_score END AS goals_b
                FROM historical_matches
                WHERE (
                    (home_team=? AND away_team=?)
                    OR (home_team=? AND away_team=?)
                ) AND home_score IS NOT NULL
            )
            SELECT
                COUNT(*) AS total,
                COALESCE(SUM(CASE WHEN goals_a > goals_b THEN 1 ELSE 0 END), 0) AS wins_a,
                COALESCE(SUM(CASE WHEN goals_a < goals_b THEN 1 ELSE 0 END), 0) AS wins_b,
                COALESCE(SUM(CASE WHEN goals_a = goals_b THEN 1 ELSE 0 END), 0) AS draws
            FROM matchups
        """
        async with self.conn.execute(
            stats_sql, (team_a, team_a, team_a, team_b, team_b, team_a)
        ) as cursor:
            stats = dict(await cursor.fetchone())

        # 获取比赛明细
        records_sql = """
            SELECT * FROM historical_matches
            WHERE (
                (home_team=? AND away_team=?)
                OR (home_team=? AND away_team=?)
            ) AND home_score IS NOT NULL
            ORDER BY date DESC
        """
        async with self.conn.execute(
            records_sql, (team_a, team_b, team_b, team_a)
        ) as cursor:
            records = [dict(row) for row in await cursor.fetchall()]

        return {
            "matches": stats["total"],
            f"{team_a}_wins": stats["wins_a"],
            f"{team_b}_wins": stats["wins_b"],
            "draws": stats["draws"],
            "records": records,
        }

    async def get_players_by_team(self, team: str) -> list[dict]:
        """获取某队所有球员"""
        async with self.conn.execute(
            "SELECT * FROM players WHERE team=? ORDER BY position", (team,)
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

    async def get_groups_2026(self) -> list[dict]:
        """获取2026世界杯所有小组"""
        async with self.conn.execute("SELECT * FROM groups_2026 ORDER BY group_name") as cursor:
            rows = await cursor.fetchall()
            result = []
            for row in rows:
                d = dict(row)
                d["teams"] = json.loads(d["teams"])
                d["matches"] = json.loads(d["matches"])
                result.append(d)
            return result

    async def get_editions(self) -> list[dict]:
        """获取所有世界杯届次"""
        async with self.conn.execute("SELECT * FROM world_cup_editions ORDER BY year") as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

    async def get_statistics(self) -> dict:
        """获取数据库统计信息"""
        stats = {}
        for table in ["teams", "players", "historical_matches", "world_cup_editions", "groups_2026"]:
            async with self.conn.execute(f"SELECT COUNT(*) FROM {table}") as cursor:
                row = await cursor.fetchone()
                stats[table] = row[0]
        return stats

    # ==================== 分析统计方法 ====================

    async def get_team_win_rates(self, year: Optional[int] = None, min_matches: int = 1) -> list[dict]:
        """
        统计所有球队的胜率（胜/平/负/进球/失球/净胜球/胜率）
        使用 SQL GROUP BY 聚合，避免 Python 层遍历
        """
        year_filter = "WHERE year=? AND home_score IS NOT NULL" if year else "WHERE home_score IS NOT NULL"
        params = (year, year) if year else ()  # year_filter 在 UNION ALL 中出现两次

        # UNION ALL 将主/客队拆为统一视角，再 GROUP BY 聚合
        sql = f"""
            SELECT
                team, played, wins, draws, losses,
                goals_for, goals_against, pen_wins, pen_losses,
                goals_for - goals_against AS goal_diff,
                ROUND(CASE WHEN played > 0 THEN wins * 100.0 / played ELSE 0 END, 1) AS win_rate,
                ROUND(CASE WHEN played > 0 THEN draws * 100.0 / played ELSE 0 END, 1) AS draw_rate,
                ROUND(CASE WHEN played > 0 THEN losses * 100.0 / played ELSE 0 END, 1) AS loss_rate,
                ROUND(CASE WHEN played > 0 THEN goals_for * 1.0 / played ELSE 0 END, 2) AS avg_goals_for,
                ROUND(CASE WHEN played > 0 THEN goals_against * 1.0 / played ELSE 0 END, 2) AS avg_goals_against
            FROM (
                SELECT
                    team,
                    COUNT(*) AS played,
                    SUM(CASE WHEN gf > ga THEN 1
                             WHEN gf = ga AND pen_w = 1 THEN 1
                             ELSE 0 END) AS wins,
                    COUNT(*) - SUM(CASE WHEN gf > ga THEN 1
                             WHEN gf = ga AND pen_w = 1 THEN 1
                             ELSE 0 END)
                             - SUM(CASE WHEN gf < ga THEN 1
                             WHEN gf = ga AND pen_l = 1 THEN 1
                             ELSE 0 END) AS draws,
                    SUM(CASE WHEN gf < ga THEN 1
                             WHEN gf = ga AND pen_l = 1 THEN 1
                             ELSE 0 END) AS losses,
                    SUM(gf) AS goals_for,
                    SUM(ga) AS goals_against,
                    SUM(CASE WHEN pen_w = 1 THEN 1 ELSE 0 END) AS pen_wins,
                    SUM(CASE WHEN pen_l = 1 THEN 1 ELSE 0 END) AS pen_losses
                FROM (
                    SELECT home_team AS team, home_score AS gf, away_score AS ga,
                           CASE WHEN home_score = away_score AND home_pen IS NOT NULL AND away_pen IS NOT NULL
                                AND home_pen > away_pen THEN 1 END AS pen_w,
                           CASE WHEN home_score = away_score AND home_pen IS NOT NULL AND away_pen IS NOT NULL
                                AND away_pen > home_pen THEN 1 END AS pen_l
                    FROM historical_matches {year_filter}
                    UNION ALL
                    SELECT away_team AS team, away_score AS gf, home_score AS ga,
                           CASE WHEN away_score = home_score AND home_pen IS NOT NULL AND away_pen IS NOT NULL
                                AND away_pen > home_pen THEN 1 END AS pen_w,
                           CASE WHEN away_score = home_score AND home_pen IS NOT NULL AND away_pen IS NOT NULL
                                AND home_pen > away_pen THEN 1 END AS pen_l
                    FROM historical_matches {year_filter}
                )
                GROUP BY team
                HAVING COUNT(*) >= ?
            )
            ORDER BY win_rate DESC, goal_diff DESC, wins DESC
        """
        async with self.conn.execute(sql, (*params, min_matches)) as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

    # ── 球队统计 SQL 聚合（CTE 复用） ──────────────────────────

    _TEAM_STATS_CTE = """
        WITH team_matches AS (
            SELECT year, stage, date,
                   CASE WHEN home_team=? THEN home_score ELSE away_score END AS gf,
                   CASE WHEN home_team=? THEN away_score ELSE home_score END AS ga,
                   CASE WHEN home_team=? THEN home_pen ELSE away_pen END AS mp,
                   CASE WHEN home_team=? THEN away_pen ELSE home_pen END AS op
            FROM historical_matches
            WHERE (home_team=? OR away_team=?) AND home_score IS NOT NULL
        ),
        enriched AS (
            SELECT year, stage,
                   CASE WHEN gf > ga THEN 1
                        WHEN gf = ga AND mp IS NOT NULL AND op IS NOT NULL AND mp > op THEN 1
                        ELSE 0 END AS is_win,
                   CASE WHEN gf < ga THEN 1
                        WHEN gf = ga AND mp IS NOT NULL AND op IS NOT NULL AND mp < op THEN 1
                        ELSE 0 END AS is_loss,
                   gf, ga,
                   CASE WHEN mp IS NOT NULL AND op IS NOT NULL AND mp > op THEN 1 ELSE 0 END AS is_pen_win,
                   CASE WHEN mp IS NOT NULL AND op IS NOT NULL AND mp < op THEN 1 ELSE 0 END AS is_pen_loss
            FROM team_matches
        )
    """

    def _team_stats_params(self, team_name: str) -> tuple:
        """CTE 参数：4个用于 CASE，2个用于 WHERE，共6个"""
        return (team_name,) * 6

    async def _agg_team_stats(self, group_col: str, label: str = "") -> list[dict]:
        """
        通用球队统计聚合（SQL）
        group_col: SQL GROUP BY 列名（空字符串=不分组）
        label:     分组列别名
        """
        if group_col:
            select = f"{group_col} AS {label}, "
            group = f"GROUP BY {group_col}"
            order = f"ORDER BY {group_col}"
        else:
            select = ""
            group = ""
            order = ""

        sql = f"""
            {self._TEAM_STATS_CTE}
            SELECT
                {select}
                COUNT(*) AS played,
                SUM(is_win) AS wins,
                COUNT(*) - SUM(is_win) - SUM(is_loss) AS draws,
                SUM(is_loss) AS losses,
                SUM(gf) AS goals_for,
                SUM(ga) AS goals_against,
                SUM(gf) - SUM(ga) AS goal_diff,
                SUM(is_pen_win) AS pen_wins,
                SUM(is_pen_loss) AS pen_losses,
                ROUND(CASE WHEN COUNT(*) > 0 THEN SUM(is_win) * 100.0 / COUNT(*) ELSE 0 END, 1) AS win_rate,
                ROUND(CASE WHEN COUNT(*) > 0 THEN SUM(gf) * 1.0 / COUNT(*) ELSE 0 END, 2) AS avg_goals_for,
                ROUND(CASE WHEN COUNT(*) > 0 THEN SUM(ga) * 1.0 / COUNT(*) ELSE 0 END, 2) AS avg_goals_against
            FROM enriched
            {group}
            {order}
        """
        async with self.conn.execute(sql, self._team_stats_params(self._current_team)) as cursor:
            return [dict(row) for row in await cursor.fetchall()]

    async def get_team_detail_stats(self, team_name: str) -> Optional[dict]:
        """
        获取单个球队的详细统计（总胜率 + 各届分年统计 + 淘汰赛表现）
        全部使用 SQL 聚合，避免 Python 层遍历
        """
        self._current_team = team_name
        params = self._team_stats_params(team_name)

        # 先检查是否有数据
        check_sql = "SELECT 1 FROM historical_matches WHERE (home_team=? OR away_team=?) AND home_score IS NOT NULL LIMIT 1"
        async with self.conn.execute(check_sql, (team_name, team_name)) as cursor:
            if not await cursor.fetchone():
                return None

        # 1. 总体统计
        overall_rows = await self._agg_team_stats("")
        overall = overall_rows[0] if overall_rows else {}

        # 2. 按年份统计
        yearly = await self._agg_team_stats("year", "year")

        # 3. 按阶段统计（保持赛制顺序）
        stage_order = {"Group": 0, "R16": 1, "QF": 2, "SF": 3, "3rdPlace": 4, "Final": 5}
        stages = await self._agg_team_stats("stage", "stage")
        stages.sort(key=lambda s: stage_order.get(s.get("stage", ""), 99))

        return {
            "team": team_name,
            "overall": overall,
            "yearly": yearly,
            "by_stage": stages,
        }

    async def log_collection(self, collector: str, status: str, count: int = 0, message: str = ""):
        """记录采集日志"""
        await self.conn.execute("""
            INSERT INTO collection_log (collector, status, records_count, message, finished_at)
            VALUES (?, ?, ?, ?, CASE WHEN ? != 'running' THEN CURRENT_TIMESTAMP ELSE NULL END)
        """, (collector, status, count, message, status))
        await self.conn.commit()

    # ==================== 赛中实时结果 ====================

    async def save_live_result(
        self, result_id: str, group_name: str, stage: str,
        home_team: str, away_team: str,
        home_score: int, away_score: int,
        home_pen: int = None, away_pen: int = None,
        match_number: int = None, played_at: str = "",
    ):
        """保存或更新赛中比赛结果"""
        await self.conn.execute("""
            INSERT INTO live_results (id, group_name, stage, match_number,
                home_team, away_team, home_score, away_score, home_pen, away_pen, played_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                group_name=excluded.group_name, stage=excluded.stage,
                match_number=excluded.match_number,
                home_team=excluded.home_team, away_team=excluded.away_team,
                home_score=excluded.home_score, away_score=excluded.away_score,
                home_pen=excluded.home_pen, away_pen=excluded.away_pen,
                played_at=excluded.played_at
        """, (result_id, group_name, stage, match_number,
              home_team, away_team, home_score, away_score,
              home_pen, away_pen, played_at))
        await self.conn.commit()

    async def get_live_results(self, as_of_date: str = "") -> list[dict]:
        """获取赛中结果，可选按日期过滤（as_of_date='2026-06-15' 只返回该日及之前的结果）"""
        if as_of_date:
            sql = "SELECT * FROM live_results WHERE played_at != '' AND played_at <= ? ORDER BY played_at, created_at"
            params = (as_of_date,)
        else:
            sql = "SELECT * FROM live_results ORDER BY created_at"
            params = ()
        async with self.conn.execute(sql, params) as cursor:
            columns = [d[0] for d in cursor.description]
            rows = await cursor.fetchall()
        return [dict(zip(columns, row)) for row in rows]

    async def delete_live_result(self, result_id: str) -> bool:
        """删除单条赛中结果"""
        cursor = await self.conn.execute(
            "DELETE FROM live_results WHERE id = ?", (result_id,)
        )
        await self.conn.commit()
        return cursor.rowcount > 0

    async def get_group_standings(self, group_name: str, as_of_date: str = "") -> list[dict]:
        """根据 live_results 计算小组实时积分表，可选按日期过滤"""
        if as_of_date:
            sql = "SELECT * FROM live_results WHERE group_name = ? AND stage = 'Group' AND played_at != '' AND played_at <= ?"
            params = (group_name, as_of_date)
        else:
            sql = "SELECT * FROM live_results WHERE group_name = ? AND stage = 'Group'"
            params = (group_name,)
        async with self.conn.execute(sql, params) as cursor:
            columns = [d[0] for d in cursor.description]
            rows = await cursor.fetchall()

        results = [dict(zip(columns, row)) for row in rows]

        # 收集该组所有球队
        teams = set()
        for r in results:
            teams.add(r["home_team"])
            teams.add(r["away_team"])

        # 初始化积分表
        table = {t: {"played": 0, "w": 0, "d": 0, "l": 0, "gf": 0, "ga": 0, "gd": 0, "points": 0}
                 for t in teams}

        for r in results:
            ht, at = r["home_team"], r["away_team"]
            hs, as_ = r["home_score"], r["away_score"]
            if hs is None or as_ is None:
                continue

            table[ht]["played"] += 1
            table[at]["played"] += 1
            table[ht]["gf"] += hs
            table[ht]["ga"] += as_
            table[ht]["gd"] += hs - as_
            table[at]["gf"] += as_
            table[at]["ga"] += hs
            table[at]["gd"] += as_ - hs

            if hs > as_:
                table[ht]["w"] += 1
                table[ht]["points"] += 3
                table[at]["l"] += 1
            elif hs < as_:
                table[at]["w"] += 1
                table[at]["points"] += 3
                table[ht]["l"] += 1
            else:
                table[ht]["d"] += 1
                table[ht]["points"] += 1
                table[at]["d"] += 1
                table[at]["points"] += 1

        # 排序: 积分 -> 净胜球 -> 进球
        rankings = sorted(
            [{"team": t, **stats} for t, stats in table.items()],
            key=lambda x: (x["points"], x["gd"], x["gf"]),
            reverse=True
        )
        return rankings


# 全局数据库实例
db = Database()
