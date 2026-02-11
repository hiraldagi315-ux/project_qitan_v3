from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


EQUIP_SLOTS = ["head", "body", "main_hand", "off_hand", "accessory"]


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

    def __post_init__(self) -> None:
        """
        确保玩家的装备槽固定为 5 个 key，并初始化经验值/等级。
        """
        equip = self.player.setdefault("equipment", {})
        if not isinstance(equip, dict):
            equip = {}
        # 只关心 5 个固定槽位，其他字段忽略
        normalized: Dict[str, Any] = {}
        for key in EQUIP_SLOTS:
            normalized[key] = equip.get(key)
        self.player["equipment"] = normalized

        # 经验与等级
        stats = self.player.setdefault("stats", {})
        stats.setdefault("level", 1)
        stats.setdefault("xp", 0)
        stats.setdefault("max_xp", 100)

        # 基础属性：将当前 atk/def/max_hp 视为基础值
        base_atk = int(stats.get("base_atk", stats.get("atk", 10)))
        base_def = int(stats.get("base_def", stats.get("def", 5)))
        base_max_hp = int(stats.get("base_max_hp", stats.get("max_hp", stats.get("hp", 100))))
        stats["base_atk"] = base_atk
        stats["base_def"] = base_def
        stats["base_max_hp"] = base_max_hp

    # ---------------------
    # 装备加成与总属性
    # ---------------------
    def _get_equipment_bonus(self) -> Dict[str, int]:
        bonus = {"atk": 0, "def": 0, "max_hp": 0}
        equip = self.player.get("equipment") or {}
        if not isinstance(equip, dict):
            return bonus
        for item in equip.values():
            if not item:
                continue
            stats = item.get("stats") or {}
            try:
                bonus["atk"] += int(stats.get("atk", 0) or 0)
                bonus["def"] += int(stats.get("def", 0) or 0)
                # 支持 hp_max 或 max_hp 字段名
                hp_extra = stats.get("hp_max", stats.get("max_hp", 0)) or 0
                bonus["max_hp"] += int(hp_extra)
            except (TypeError, ValueError):
                continue
        return bonus

    @property
    def player_def(self) -> int:
        """包含装备加成在内的总防御力。"""
        eff = self.get_effective_stats()
        return int(eff.get("def", 0))

    def get_effective_stats(self) -> Dict[str, int]:
        """
        计算装备加成后的总属性，并返回一个包含基础值与加成的字典。
        不直接修改原始 stats，供 UI 与战斗逻辑调用。
        """
        stats = self.player.setdefault("stats", {})
        base_atk = int(stats.get("base_atk", stats.get("atk", 10)))
        base_def = int(stats.get("base_def", stats.get("def", 5)))
        base_max_hp = int(stats.get("base_max_hp", stats.get("max_hp", stats.get("hp", 100))))
        stats["base_atk"] = base_atk
        stats["base_def"] = base_def
        stats["base_max_hp"] = base_max_hp

        bonus = self._get_equipment_bonus()
        total_atk = base_atk + bonus["atk"]
        total_def = base_def + bonus["def"]
        total_max_hp = base_max_hp + bonus["max_hp"]

        # 当前生命值与魔力值
        hp = int(stats.get("hp", base_max_hp))
        mp = int(stats.get("mp", stats.get("max_mp", 50)))
        hp = max(0, min(hp, total_max_hp))

        return {
            "atk": total_atk,
            "def": total_def,
            "max_hp": total_max_hp,
            "hp": hp,
            "mp": mp,
            "base_atk": base_atk,
            "base_def": base_def,
            "base_max_hp": base_max_hp,
            "bonus_atk": bonus["atk"],
            "bonus_def": bonus["def"],
            "bonus_max_hp": bonus["max_hp"],
            "level": int(stats.get("level", 1)),
            "xp": int(stats.get("xp", 0)),
            "max_xp": int(stats.get("max_xp", 100)),
        }

    @property
    def player_def(self) -> int:
        """包含装备加成在内的总防御力。"""
        eff = self.get_effective_stats()
        return int(eff.get("def", 0))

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
    # 经验与升级
    # ---------------------
    def gain_xp(self, amount: int) -> List[str]:
        """
        获得经验值并处理升级。
        返回一个字符串列表，用于在前端展示升级提示。
        """
        logs: List[str] = []
        if amount <= 0:
            return logs

        stats = self.player.setdefault("stats", {})
        level = int(stats.get("level", 1))
        xp = int(stats.get("xp", 0))
        max_xp = int(stats.get("max_xp", 100))

        xp += amount
        logs.append(f"你获得了 {amount} 点经验值。")

        # 升级循环：可能一次获得大量经验连升多级
        while xp >= max_xp:
            xp -= max_xp
            level += 1

            # 提升基础属性 20%
            base_atk = int(stats.get("base_atk", stats.get("atk", 10)))
            base_def = int(stats.get("base_def", stats.get("def", 5)))
            base_max_hp = int(stats.get("base_max_hp", stats.get("max_hp", stats.get("hp", 100))))

            base_atk = max(1, int(base_atk * 1.2))
            base_def = max(0, int(base_def * 1.2))
            base_max_hp = max(1, int(base_max_hp * 1.2))

            stats["base_atk"] = base_atk
            stats["base_def"] = base_def
            stats["base_max_hp"] = base_max_hp

            # 状态回满到新的最大生命与魔力
            eff = self.get_effective_stats()
            stats["hp"] = eff["max_hp"]
            stats["mp"] = int(stats.get("max_mp", eff["mp"]))

            # 升级后经验需求翻倍，至少 100
            max_xp = max(100, max_xp * 2)

            logs.append(f"等级提升至 {level} 级！属性有所强化，生命值与魔力值已回满。")

        stats["level"] = level
        stats["xp"] = xp
        stats["max_xp"] = max_xp
        return logs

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
        eff = self.get_effective_stats()
        base_atk = int(eff.get("atk", 10))

        # 如果使用技能，则取第一个技能，做一点简单的数值放大
        if use_skill:
            # 这里保留一个简单的放大逻辑：技能攻击视为 1.5 倍普通攻击
            return max(1, int(base_atk * 1.5))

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

        action_desc = "发动技能" if use_skill else "发起攻击"
        self.battle_log.append(
            f"你{action_desc}，对 {enemy.get('name', '敌人')} 造成 {dmg_to_enemy} 点伤害。"
        )

        # 敌人死亡则战斗结束
        if enemy["hp"] <= 0:
            self.battle_log.append(f"{enemy.get('name', '敌人')} 倒下了。")
            self.in_battle = False
            return

        # ---------- 敌人反击 ----------
        dmg_to_player = max(1, self._enemy_attack_power() - self.player_def)
        hp = int(player_stats.get("hp", 0))
        player_stats["hp"] = max(0, hp - dmg_to_player)
        self.battle_log.append(
            f"{enemy.get('name', '敌人')} 反击，对你造成 {dmg_to_player} 点伤害。"
        )

    def perform_skill_attack(self, skill: Dict[str, Any]) -> None:
        """
        使用指定技能进行一次攻击：玩家先手 -> 敌人反击。
        技能消耗 MP，基础伤害 = ATK * power。
        """
        if not self.in_battle or not self.current_enemy:
            return

        player_stats = self.player.setdefault("stats", {})
        enemy = self.current_enemy

        cost_mp = int(skill.get("cost_mp", 0))
        current_mp = int(player_stats.get("mp", 0))
        if current_mp < cost_mp:
            # 由上层提前做检查，理论上不会走到这里
            self.battle_log.append("你尝试释放技能，但魔力不足，法阵在半空中崩散。")
            return

        # 扣除 MP
        player_stats["mp"] = max(0, current_mp - cost_mp)

        # 计算伤害：总攻击力 * 倍率
        eff = self.get_effective_stats()
        atk = int(eff.get("atk", 10))
        multiplier = float(skill.get("power", 1.5))
        dmg_to_enemy = max(1, int(atk * multiplier) - int(enemy.get("def", 0)))
        enemy["hp"] = max(0, int(enemy.get("hp", 0)) - dmg_to_enemy)

        skill_name = skill.get("name", "未知技能")
        self.battle_log.append(
            f"你释放技能「{skill_name}」，对 {enemy.get('name', '敌人')} 造成 {dmg_to_enemy} 点伤害。"
        )

        if enemy["hp"] <= 0:
            self.battle_log.append(f"{enemy.get('name', '敌人')} 被你的技能彻底击倒。")
            self.in_battle = False
            return

        # 敌人反击
        dmg_to_player = max(1, self._enemy_attack_power() - self.player_def)
        hp = int(player_stats.get("hp", 0))
        player_stats["hp"] = max(0, hp - dmg_to_player)
        self.battle_log.append(
            f"{enemy.get('name', '敌人')} 强撑着发起反击，对你造成 {dmg_to_player} 点伤害。"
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

        eff = self.get_effective_stats()
        max_hp = eff["max_hp"]
        max_mp = int(stats.get("max_mp", eff["mp"]))

        if hp_delta:
            hp = int(stats.get("hp", eff["hp"])) + hp_delta
            stats["hp"] = max(0, min(hp, max_hp))

        if mp_delta:
            mp = int(stats.get("mp", eff["mp"])) + mp_delta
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

    # ---------------------
    # 装备管理
    # ---------------------
    def equip_item(self, item_index: int) -> str:
        """
        将背包中的某个物品装备到对应槽位。
        简单规则：
        - type 包含 weapon -> main_hand
        - type 包含 head/helm -> head
        - type 包含 armor/body/chest -> body
        - type 包含 shield/off -> off_hand
        - type 包含 accessory/trinket/ring -> accessory
        其他类型默认归类为 accessory。
        """
        inventory = self.player.setdefault("inventory", [])
        if not (0 <= item_index < len(inventory)):
            return "指定的物品不存在。"

        item = inventory.pop(item_index)
        itype = str(item.get("type", "")).lower()

        slot = "accessory"
        if "weapon" in itype:
            slot = "main_hand"
        elif "head" in itype or "helm" in itype:
            slot = "head"
        elif "armor" in itype or "body" in itype or "chest" in itype:
            slot = "body"
        elif "shield" in itype or "off" in itype:
            slot = "off_hand"
        elif "accessory" in itype or "trinket" in itype or "ring" in itype:
            slot = "accessory"

        equip = self.player.setdefault("equipment", {})
        old_item = equip.get(slot)
        if old_item:
            inventory.append(old_item)
        equip[slot] = item

        name = item.get("name", "未知装备")
        return f"已装备「{name}」到 {slot} 槽位。"

    def unequip_item(self, slot_name: str) -> Optional[Dict[str, Any]]:
        """
        将指定槽位的装备卸下放回背包。
        """
        equip = self.player.setdefault("equipment", {})
        item = equip.get(slot_name)
        if not item:
            return None
        inventory = self.player.setdefault("inventory", [])
        inventory.append(item)
        equip[slot_name] = None
        return item

