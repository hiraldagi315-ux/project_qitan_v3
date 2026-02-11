from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class GameState:
    """
    管理一次线性副本探索过程的核心状态。
    """

    player: Dict[str, Any]
    current_script: List[Dict[str, Any]]
    current_node_index: int = 0

    # 战斗相关
    in_battle: bool = False
    current_enemy: Optional[Dict[str, Any]] = None
    battle_log: List[str] = field(default_factory=list)

    # 其他信息
    world_theme: str = ""

    def get_current_node(self) -> Optional[Dict[str, Any]]:
        if 0 <= self.current_node_index < len(self.current_script):
            return self.current_script[self.current_node_index]
        return None

    def advance_node(self) -> None:
        """
        进入下一个节点，同时清理战斗状态。
        """
        self.current_node_index += 1
        self.in_battle = False
        self.current_enemy = None
        self.battle_log.clear()

    def is_finished(self) -> bool:
        """
        是否已经走完所有节点，或玩家死亡。
        """
        if self.player is None:
            return True
        stats = self.player.get("stats", {})
        hp = stats.get("hp", 0)
        return self.current_node_index >= len(self.current_script) or hp <= 0

    # ---------------------
    # 战斗相关逻辑
    # ---------------------
    def start_battle(self, enemy_data: Dict[str, Any]) -> None:
        """
        根据当前节点的敌人数据初始化战斗。

        预期 enemy_data 结构：
        {
          "name": "...",
          "hp": 80,
          "atk": 12,
          "def": 3,
          "desc": "..."
        }
        """
        self.in_battle = True
        # 拷贝一份，避免直接修改脚本原始数据
        self.current_enemy = {
            "name": enemy_data.get("name", "未知敌人"),
            "hp": enemy_data.get("hp", 50),
            "max_hp": enemy_data.get("hp", 50),
            "atk": enemy_data.get("atk", 10),
            "def": enemy_data.get("def", 0),
            "desc": enemy_data.get("desc", ""),
        }
        self.battle_log.clear()

    def _player_attack_power(self, use_skill: bool = False) -> int:
        stats = self.player.get("stats", {})
        base_atk = int(stats.get("atk", 10))

        # 如果使用技能，则取第一个技能，做一点简单的数值放大
        if use_skill:
            skills = self.player.get("skills") or []
            if not skills:
                return base_atk
            skill = skills[0]
            power = int(skill.get("power", base_atk * 2))
            return max(power, base_atk + 5)

        return base_atk

    def _enemy_attack_power(self) -> int:
        if not self.current_enemy:
            return 0
        return int(self.current_enemy.get("atk", 8))

    def perform_attack(self, use_skill: bool = False) -> None:
        """
        进行一回合战斗：玩家先手 -> 敌人反击。
        只做简单的线性数值计算，重点是文字体验，由上层配合 AI 描述。
        """
        if not self.in_battle or not self.current_enemy:
            return

        player_stats = self.player.setdefault("stats", {})
        enemy = self.current_enemy

        # ---------- 玩家攻击 ----------
        player_power = self._player_attack_power(use_skill=use_skill)
        enemy_def = int(enemy.get("def", 0))
        dmg_to_enemy = max(1, player_power - max(0, enemy_def))
        enemy["hp"] = max(0, int(enemy.get("hp", 0)) - dmg_to_enemy)

        if use_skill:
            # 简单扣一点 MP
            mp = int(player_stats.get("mp", 0))
            player_stats["mp"] = max(0, mp - 10)

        self.battle_log.append(
            f"你{"发动技能" if use_skill else "发起攻击"}，对 {enemy.get('name', '敌人')} 造成 {dmg_to_enemy} 点伤害。"
        )

        # 敌人死亡则战斗结束
        if enemy["hp"] <= 0:
            self.battle_log.append(f"{enemy.get('name', '敌人')} 倒下了。")
            self.in_battle = False
            return

        # ---------- 敌人反击 ----------
        dmg_to_player = max(1, self._enemy_attack_power() - int(player_stats.get("def", 0)))
        hp = int(player_stats.get("hp", 0))
        player_stats["hp"] = max(0, hp - dmg_to_player)
        self.battle_log.append(
            f"{enemy.get('name', '敌人')} 反击，对你造成 {dmg_to_player} 点伤害。"
        )

    # ---------------------
    # 奖励与背包
    # ---------------------
    def add_items_to_inventory(self, items: List[Dict[str, Any]]) -> None:
        if not items:
            return
        inventory = self.player.setdefault("inventory", [])
        inventory.extend(items)

    def apply_effects(self, effects: Dict[str, Any]) -> None:
        """
        将 resolve_action 返回的数值效果应用到玩家身上。

        预期 effects 结构示例：
        {
          "hp_delta": -5,
          "mp_delta": 10,
          "items_gained": [Item, ...],
          "items_lost": [Item, ...],
          "note": "可选说明"
        }
        """
        if not effects:
            return

        stats = self.player.setdefault("stats", {})

        hp_delta = int(effects.get("hp_delta", 0))
        mp_delta = int(effects.get("mp_delta", 0))

        if hp_delta:
            hp = int(stats.get("hp", 0)) + hp_delta
            max_hp = int(stats.get("max_hp", hp))
            stats["hp"] = max(0, min(hp, max_hp))

        if mp_delta:
            mp = int(stats.get("mp", 0)) + mp_delta
            max_mp = int(stats.get("max_mp", mp))
            stats["mp"] = max(0, min(mp, max_mp))

        items_gained = effects.get("items_gained") or []
        if items_gained:
            self.add_items_to_inventory(items_gained)

        # items_lost 简化处理：按名字移除第一件同名物品
        items_lost = effects.get("items_lost") or []
        if items_lost:
            inv = self.player.setdefault("inventory", [])
            names_to_remove = {it.get("name") for it in items_lost if it.get("name")}
            if names_to_remove:
                new_inv = []
                for it in inv:
                    if it.get("name") in names_to_remove:
                        names_to_remove.remove(it.get("name"))
                        continue
                    new_inv.append(it)
                self.player["inventory"] = new_inv

