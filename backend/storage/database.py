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


# 全局数据库实例
db = Database()
