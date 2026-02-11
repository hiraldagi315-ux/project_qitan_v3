from __future__ import annotations

from typing import Any, Dict, List
import random

import streamlit as st

from game_state import GameState
from prompts import (
    WORLD_THEMES,
    generate_initial_character,
    generate_world_script,
    resolve_action,
    generate_work_event,
    generate_forged_item,
)


def _init_session_state() -> None:
    if "game_state" not in st.session_state:
        st.session_state.game_state: GameState | None = None
    if "game_phase" not in st.session_state:
        # LOGIN | HUB | ADVENTURE
        st.session_state.game_phase = "LOGIN"
    if "last_resolution_story" not in st.session_state:
        # 最近一次 resolve_action 返回的结果描写，用于在节点之间衔接
        st.session_state.last_resolution_story = ""


def _normalize_player_equipment(player: Dict[str, Any]) -> None:
    """
    将 AI 返回的装备结构收敛成固定的 5 槽位。
    """
    raw = player.get("equipment") or {}
    if not isinstance(raw, dict):
        raw = {}
    new_eq: Dict[str, Any] = {
        "head": raw.get("head"),
        "body": raw.get("body"),
        "main_hand": raw.get("main_hand") or raw.get("off_hand") or raw.get("accessory1") or raw.get("accessory2"),
        "off_hand": raw.get("off_hand"),
        "accessory": raw.get("accessory1") or raw.get("accessory2"),
    }
    # 确保 key 存在
    for k in ["head", "body", "main_hand", "off_hand", "accessory"]:
        new_eq.setdefault(k, None)
    player["equipment"] = new_eq


def _start_new_adventure() -> None:
    """
    从 Hub 进入一个全新子世界：随机主题 + 生成剧本。
    """
    gs: GameState | None = st.session_state.get("game_state")
    if gs is None or not gs.player:
        return

    theme = random.choice(WORLD_THEMES)

    script = generate_world_script(theme)

    gs.current_script = script
    gs.current_node_index = 0
    gs.world_theme = theme
    gs.in_battle = False
    gs.current_enemy = None
    gs.battle_log.clear()

    st.session_state.last_resolution_story = ""
    st.session_state.game_phase = "ADVENTURE"


def _render_sidebar(gs: GameState | None) -> None:
    # 登录阶段不展示侧边栏，避免打断创角沉浸感
    if st.session_state.get("game_phase") == "LOGIN":
        return

    with st.sidebar:
        st.title("元宇宙控制台")
        if not gs or not gs.player:
            st.info("请先完成登录，创建你的化身。")
            return

        player = gs.player
        eff_stats = gs.get_effective_stats()
        raw_stats = player.get("stats", {})

        name = player.get("name", "无名旅者")
        real_job = player.get("profession") or player.get("real_world_job") or "未知职业"

        st.subheader(name)
        st.caption(f"现实职业：{real_job}")

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("生命值", f"{eff_stats.get('hp', 0)}/{eff_stats.get('max_hp', 0)}")
        with col2:
            st.metric("魔力值", f"{eff_stats.get('mp', 0)}/{raw_stats.get('max_mp', 0)}")
        with col3:
            st.metric("金币", player.get("gold", 0))

        level = eff_stats.get("level", 1)
        xp = eff_stats.get("xp", 0)
        max_xp = eff_stats.get("max_xp", 100)
        st.text(f"等级：{level}  经验：{xp}/{max_xp}")

        base_atk = eff_stats.get("base_atk", eff_stats.get("atk", 0))
        bonus_atk = eff_stats.get("bonus_atk", 0)
        base_def = eff_stats.get("base_def", eff_stats.get("def", 0))
        bonus_def = eff_stats.get("bonus_def", 0)

        atk_line = f"攻击：{eff_stats.get('atk', 0)}"
        if bonus_atk:
            atk_line += f" (+{bonus_atk})"
        def_line = f"防御：{eff_stats.get('def', 0)}"
        if bonus_def:
            def_line += f" (+{bonus_def})"
        st.text(atk_line)
        st.text(def_line)

        # 装备槽展示
        st.markdown("### 装备")
        equip = player.get("equipment") or {}
        slot_defs = [
            ("head", "🪖 头部"),
            ("body", "🧥 身体"),
            ("main_hand", "🗡 主手"),
            ("off_hand", "🛡 副手"),
            ("accessory", "💍 饰品"),
        ]
        for key, label in slot_defs:
            item = equip.get(key)
            if item:
                iname = item.get("name", "未知装备")
                idesc = item.get("desc", "")
                istats = item.get("stats") or {}
                parts: List[str] = []
                atk_bonus = istats.get("atk")
                def_bonus = istats.get("def")
                hp_bonus = istats.get("hp_max") or istats.get("max_hp")
                if isinstance(atk_bonus, (int, float)) and atk_bonus:
                    parts.append(f"攻击+{int(atk_bonus)}")
                if isinstance(def_bonus, (int, float)) and def_bonus:
                    parts.append(f"防御+{int(def_bonus)}")
                if isinstance(hp_bonus, (int, float)) and hp_bonus:
                    parts.append(f"生命上限+{int(hp_bonus)}")
                core_attr = "，".join(parts) if parts else "无核心属性加成"
                st.markdown(
                    f"**{label}**  \n{iname}（{core_attr}）  \n<small>{idesc}</small>",
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(f"**{label}**  \n*Empty*")

        # 进度条提示“深入程度”，避免出现节点序号
        if gs.current_script:
            progress = min(1.0, gs.current_node_index / max(1, len(gs.current_script)))
            st.markdown("### 冒险深入程度")
            st.progress(progress)

        # 简易背包展示（可折叠）
        inventory: List[Dict[str, Any]] = player.get("inventory") or []
        if inventory:
            st.markdown("### 背包")
            with st.expander("打开背包", expanded=False):
                for idx, item in enumerate(inventory):
                    name_i = item.get("name", "未知物品")
                    itype = str(item.get("type", "item"))
                    stats2 = item.get("stats") or {}
                    parts: List[str] = []
                    atk = stats2.get("atk")
                    deff = stats2.get("def")
                    hp_bonus = stats2.get("hp_max") or stats2.get("max_hp")
                    if isinstance(atk, (int, float)) and atk:
                        parts.append(f"攻击+{int(atk)}")
                    if isinstance(deff, (int, float)) and deff:
                        parts.append(f"防御+{int(deff)}")
                    if isinstance(hp_bonus, (int, float)) and hp_bonus:
                        parts.append(f"生命上限+{int(hp_bonus)}")
                    stats_str = "，".join(parts) if parts else "无明显属性"

                    st.write(f"**{name_i}**（{itype}，{stats_str}）")
                    c1, c2 = st.columns(2)
                    with c1:
                        itype_lower = itype.lower()
                        is_equip = any(
                            key in itype_lower
                            for key in ["weapon", "armor", "accessory", "trinket", "helm", "head", "shield"]
                        )
                        if is_equip and st.button("⚔️ 装备", key=f"equip_{idx}"):
                            msg = gs.equip_item(idx)
                            try:
                                st.toast(msg)
                            except Exception:
                                st.success(msg)
                            st.rerun()
                    with c2:
                        if st.button("💰 出售", key=f"sell_{idx}"):
                            # 计算售价
                            value_base = 0
                            try:
                                atk_v = int(stats2.get("atk", 0) or 0)
                                def_v = int(stats2.get("def", 0) or 0)
                                hp_v = int((stats2.get("hp_max") or stats2.get("max_hp") or 0) or 0)
                                value_base = atk_v + def_v + hp_v
                            except (TypeError, ValueError):
                                value_base = 0
                            gold_gain = (value_base * 5) if value_base > 0 else 10

                            inventory.pop(idx)
                            current_gold = int(player.get("gold", 0))
                            player["gold"] = current_gold + gold_gain

                            info = f"出售了「{name_i}」，获得 {gold_gain} 金币。"
                            try:
                                st.toast(info)
                            except Exception:
                                st.success(info)
                            st.rerun()


def _render_login() -> None:
    st.title("登录元宇宙")
    st.markdown("在你真正踏入任何子世界之前，请先告诉我你是谁。")

    name = st.text_input("你的名字", value="")
    real_job = st.text_input("你的现实职业", placeholder="例如：程序员、外卖员、老师……")

    if st.button("进入元宇宙"):
        if not name.strip() or not real_job.strip():
            st.warning("请填写完整的名字和现实职业。")
            return

        with st.spinner("正在为你的现实身份生成初始装备与属性……"):
            # 让 AI 根据姓名和现实职业恶搞/升华生成完整角色
            player = generate_initial_character(name.strip(), real_job.strip())
            # 兜底：确保姓名与职业信息写入
            player["name"] = player.get("name") or name.strip()
            player["real_world_job"] = player.get("real_world_job") or real_job.strip()
            player["profession"] = player.get("profession") or real_job.strip()
            # 确保有 gold 字段
            if "gold" not in player:
                player["gold"] = 100
            _normalize_player_equipment(player)

            gs = GameState(
                player=player,
                current_script=[],
                current_node_index=0,
                world_theme="",
            )
            st.session_state.game_state = gs
            st.session_state.game_phase = "HUB"
            st.session_state.last_resolution_story = ""
            st.rerun()


def _render_hub() -> None:
    gs: GameState | None = st.session_state.get("game_state")
    if gs is None or not gs.player:
        st.session_state.game_phase = "LOGIN"
        st.rerun()
        return

    player = gs.player
    name = player.get("name", "无名旅者")
    real_job = player.get("profession") or player.get("real_world_job") or "未知职业"

    st.title("主世界 Hub")
    st.markdown(f"欢迎回来，**{name}**（{real_job}）。这里是所有子世界之间的中枢枢纽。")

    # 当前金币
    st.markdown(f"当前金币：**{player.get('gold', 0)}**")

    st.markdown("### 你想做什么？")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("🌌 前往子世界", use_container_width=True):
            with st.spinner("正在随机生成新的子世界剧本……"):
                _start_new_adventure()
                st.rerun()
    with col2:
        if st.button("⚒️ 锻造装备", use_container_width=True):
            st.info("锻造系统开发中，敬请期待。")

    col3, col4 = st.columns(2)
    with col3:
        st.markdown("### ✨ 强化装备")
        equip = player.get("equipment") or {}
        slot_defs = [
            ("head", "🪖 头部"),
            ("body", "🧥 身体"),
            ("main_hand", "🗡 主手"),
            ("off_hand", "🛡 副手"),
            ("accessory", "💍 饰品"),
        ]
        # 构建可选列表
        enhance_options = []
        for slot_key, label in slot_defs:
            item = equip.get(slot_key)
            if not item:
                continue
            iname = item.get("name", "未知装备")
            enhance_options.append((slot_key, f"{label} - {iname}"))

        if enhance_options:
            selected_label = st.selectbox(
                "选择要强化的装备",
                [opt[1] for opt in enhance_options],
                key="enhance_select",
            )
            selected_slot = next(
                (slot for slot, label in enhance_options if label == selected_label),
                None,
            )

            if st.button("强化 (50G)", use_container_width=True, key="enhance_button"):
                if not selected_slot:
                    st.warning("请先选择一件要强化的装备。")
                else:
                    gold = int(player.get("gold", 0))
                    if gold < 50:
                        st.warning("金币不足，无法进行强化。")
                    else:
                        import math
                        import random as _rand

                        item = equip.get(selected_slot)
                        player["gold"] = gold - 50
                        # 80% 成功
                        if _rand.random() <= 0.8 and item:
                            stats2 = item.setdefault("stats", {})
                            for key in ("atk", "def", "hp_max"):
                                try:
                                    val = int(stats2.get(key, 0) or 0)
                                except (TypeError, ValueError):
                                    val = 0
                                if val:
                                    stats2[key] = int(math.ceil(val * 1.2))
                            # 名字追加 (+1)、(+2)...
                            name_old = str(item.get("name", "强化装备"))
                            import re as _re

                            m = _re.search(r"\(\+(\d+)\)$", name_old)
                            if m:
                                n = int(m.group(1)) + 1
                                name_new = _re.sub(r"\(\+\d+\)$", f"(+{n})", name_old)
                            else:
                                name_new = f"{name_old}(+1)"
                            item["name"] = name_new

                            msg = f"强化成功！{name_new} 的属性提升了。"
                            try:
                                st.toast(msg)
                            except Exception:
                                st.success(msg)
                        else:
                            try:
                                st.toast("强化失败，铁匠手抖了。金币已扣除。")
                            except Exception:
                                st.warning("强化失败，铁匠手抖了。金币已扣除。")
                        st.rerun()
        else:
            st.info("当前没有可强化的已装备物品。")
    with col4:
        st.markdown("### ⚒️ 熔炉锻造")
        inventory: List[Dict[str, Any]] = player.get("inventory") or []
        if len(inventory) >= 2:
            options = list(range(len(inventory)))

            def _format_idx(i: int) -> str:
                it = inventory[i]
                nm = it.get("name", "未知物品")
                tp = it.get("type", "item")
                return f"{i}. {nm}（{tp}）"

            selected_indices: List[int] = st.multiselect(
                "选择 2 个素材进行熔炼",
                options,
                format_func=_format_idx,
                key="forge_select",
            )
            if st.button("🔥 开始熔炼", use_container_width=True, key="forge_button"):
                if len(selected_indices) != 2:
                    st.warning("请选择恰好 2 件素材进行熔炼。")
                else:
                    idx1, idx2 = sorted(selected_indices)
                    item1 = inventory[idx1]
                    item2 = inventory[idx2]
                    with st.spinner("熔炉正在咆哮，数据正在重组……"):
                        new_item = generate_forged_item(item1, item2)
                    # 先删除索引大的，再删索引小的，避免位移问题
                    for i in sorted(selected_indices, reverse=True):
                        inventory.pop(i)
                    inventory.append(new_item)
                    msg = f"熔炼成功！你获得了新的装备「{new_item.get('name', '未知装备')}」。"
                    try:
                        st.toast(msg)
                    except Exception:
                        st.success(msg)
                    st.rerun()
        else:
            st.info("背包中的物品不足两件，无法进行熔炼。")

        if st.button("💰 打工赚钱", use_container_width=True):
            with st.spinner("正在为你匹配一份打工任务……"):
                result = generate_work_event(player)

            story = (result.get("story") or {}).get("text", "")
            gold_delta = int(result.get("gold_delta", 0))
            material = result.get("material")

            # 更新金币
            current_gold = int(player.get("gold", 0))
            player["gold"] = max(0, current_gold + gold_delta)

            # 更新背包
            gained_text = ""
            if material:
                inv = player.setdefault("inventory", [])
                inv.append(material)
                gained_text = f" 并获得了一个素材：{material.get('name', '未知物品')}。"

            toast_text = story or "你完成了一次并不算轻松的打工。"
            if gold_delta:
                toast_text += f" 你获得了 {gold_delta} 金币。"
            toast_text += gained_text

            try:
                st.toast(toast_text)
            except Exception:
                # 低版本兼容：没有 toast 就退化为 info
                st.info(toast_text)
            st.rerun()

    # 休息功能
    st.markdown("### 调整状态")
    if st.button("🏨 旅馆休息（消耗 10 金币）", use_container_width=True):
        gold = int(player.get("gold", 0))
        if gold < 10:
            st.warning("金币不足，暂时无法入住旅馆。")
        else:
            stats = player.get("stats", {})
            player["gold"] = gold - 10
            stats["hp"] = stats.get("max_hp", stats.get("hp", 0))
            stats["mp"] = stats.get("max_mp", stats.get("mp", 0))
            try:
                st.toast("你在旅馆美美地睡了一觉，生命值与魔力值已经完全恢复。")
            except Exception:
                st.success("你在旅馆美美地睡了一觉，生命值与魔力值已经完全恢复。")
            st.rerun()


def _render_summary(gs: GameState) -> None:
    st.title("本次子世界的回响")
    player = gs.player
    stats = player.get("stats", {})

    if stats.get("hp", 0) <= 0:
        st.error("你的意识在这个子世界中被撕裂，当前化身已经无法继续前进。")
    else:
        st.success("你顺利从这一片子世界中登出，带回了属于自己的战利品与记忆。")

    st.markdown("### 最终状态")
    st.write(f"名称：**{player.get('name', '无名旅者')}**")
    st.write(f"现实职业：**{player.get('profession', '未知职业')}**")
    st.write(f"子世界风格：**{gs.world_theme or '未知世界'}**")

    st.write(f"生命值：{stats.get('hp', 0)}/{stats.get('max_hp', 0)}")
    st.write(f"能量值：{stats.get('mp', 0)}/{stats.get('max_mp', 0)}")

    inventory: List[Dict[str, Any]] = player.get("inventory") or []
    if inventory:
        st.markdown("### 你带回的物品")
        for item in inventory:
            st.write(f"- {item.get('name', '未知物品')}：{item.get('desc', '')}")
    else:
        st.info("你两手空空地从这个子世界中醒来，但或许下一次，会有所不同。")

    if st.button("返回 Hub"):
        # 保留玩家与背包，只清空当前子世界进度
        gs.current_script = []
        gs.current_node_index = 0
        gs.in_battle = False
        gs.current_enemy = None
        gs.battle_log.clear()
        st.session_state.last_resolution_story = ""
        st.session_state.game_phase = "HUB"
        st.rerun()


def _render_combat(gs: GameState, node: Dict[str, Any]) -> None:
    st.subheader("战斗界面")

    # 首次进入战斗时，根据节点里的 enemy 初始化
    # 只在 current_enemy 为空时初始化，避免敌人被打死后再次刷出导致“无限怪物”体验
    if gs.current_enemy is None:
        enemy_data = node.get("enemy") or {}
        gs.start_battle(enemy_data)

    enemy = gs.current_enemy or {}
    st.markdown(f"你正面对：**{enemy.get('name', '未知敌人')}**")
    if enemy.get("desc"):
        st.caption(enemy.get("desc"))

    cols = st.columns(3)
    with cols[0]:
        st.metric("敌人生命值", f"{enemy.get('hp', 0)}/{enemy.get('max_hp', 0)}")
    with cols[1]:
        st.metric("攻击", enemy.get("atk", 0))
    with cols[2]:
        st.metric("防御", enemy.get("def", 0))

    st.markdown("---")
    st.markdown("### 你的行动")
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("普通攻击", key=f"atk_{gs.current_node_index}"):
            gs.perform_attack(use_skill=False)
            st.rerun()
    with c2:
        skills: List[Dict[str, Any]] = gs.player.get("skills") or []
        if not skills:
            st.info("你暂时没有可以使用的主动技能。")
        else:
            st.markdown("**释放技能**")
            for idx, skill in enumerate(skills):
                s_name = skill.get("name", "未知技能")
                cost = int(skill.get("cost_mp", 0))
                desc = skill.get("desc", "")
                label = f"【{s_name}】(消耗 MP: {cost}) - {desc}"
                if st.button(label, key=f"skill_{gs.current_node_index}_{idx}"):
                    stats = gs.player.get("stats", {})
                    current_mp = int(stats.get("mp", 0))
                    if current_mp < cost:
                        st.warning("魔力不足，无法释放该技能。")
                    else:
                        gs.perform_skill_attack(skill)
                        st.rerun()
    with c3:
        if st.button("观察敌人", key=f"inspect_{gs.current_node_index}"):
            # 基于当前血量给出简单的文案，丰富操作维度而不改变数值
            hp = enemy.get("hp", 0)
            max_hp = enemy.get("max_hp", 1) or 1
            ratio = hp / max_hp
            if ratio > 0.7:
                desc = "对手仍然气势汹汹，几乎没有露出破绽。"
            elif ratio > 0.4:
                desc = "对手的动作略显迟缓，你嗅到了一丝机会的味道。"
            elif ratio > 0.1:
                desc = "对手满身数据裂痕，只要再多一击，也许就能终结这场战斗。"
            else:
                desc = "对手已经濒临崩溃，只剩下本能支撑着它的攻击。"
            gs.battle_log.append(desc)

    # 战斗日志
    if gs.battle_log:
        st.markdown("### 战斗记录")
        for line in gs.battle_log[-8:]:
            st.write(line)

    # 检查战斗结束与玩家生命状态
    player_hp = gs.player.get("stats", {}).get("hp", 0)
    if player_hp <= 0:
        st.error("你在这场战斗中倒下了。")
        gs.in_battle = False
        st.session_state.last_resolution_story = ""
        st.rerun()
        return

    enemy_hp = enemy.get("hp", 0)
    if enemy_hp <= 0:
        # 战斗胜利结算：经验与金币奖励 + 掉落
        loot = node.get("loot") or []
        enemy_level = int(enemy.get("level", 1))
        xp_gain = max(10, enemy_level * 20)
        gold_gain = max(5, enemy_level * 10)

        if st.button("继续前进", key=f"next_after_battle_{gs.current_node_index}"):
            # 经验奖励
            logs = gs.gain_xp(xp_gain)
            # 金币奖励
            player = gs.player
            current_gold = int(player.get("gold", 0))
            player["gold"] = current_gold + gold_gain

            # 掉落奖励
            if loot:
                gs.add_items_to_inventory(loot)

            # 结果反馈
            reward_msg = f"战斗胜利！获得 {gold_gain} 金币，{xp_gain} 点经验值。"
            level_up_msgs = [msg for msg in logs if "等级提升至" in msg]
            if level_up_msgs:
                reward_msg += " " + " ".join(level_up_msgs)

            try:
                st.toast(reward_msg)
            except Exception:
                st.success(reward_msg)

            gs.advance_node()
            st.session_state.last_resolution_story = ""
            st.rerun()


def _render_story_or_loot(gs: GameState, node: Dict[str, Any]) -> None:
    # 上一个节点动作的结果描写（如果有）
    last_story = st.session_state.get("last_resolution_story") or ""
    if last_story:
        st.markdown(last_story)
        st.markdown("---")

    story = node.get("story") or {}
    text = story.get("text", "")
    choices: List[str] = story.get("choices") or []

    # 当前节点的环境与事件作为背景提示
    env = node.get("environment", "")
    hidden_event = node.get("hidden_event", "")

    if env:
        st.caption(env)
    if hidden_event:
        st.caption(f"隐约之间，你感觉到：{hidden_event}")

    if text:
        st.markdown(text)

    if not choices:
        st.info("这个节点没有可交互选项，你决定顺势前行。")
        if st.button("继续前进", key=f"auto_next_{gs.current_node_index}"):
            gs.advance_node()
            st.session_state.last_resolution_story = ""
            st.rerun()
        return

    st.markdown("### 你的选择")
    for idx, choice in enumerate(choices):
        if st.button(choice, key=f"choice_{gs.current_node_index}_{idx}"):
            # 调用 AI 进行结果判定
            with st.spinner("时空在计算你的抉择……"):
                result = resolve_action(node, choice)
            story_obj = result.get("story") or {}
            effects = result.get("effects") or {}

            text2 = story_obj.get("text", "")
            st.session_state.last_resolution_story = text2
            # 应用数值变化与物品变化
            gs.apply_effects(effects)

            # 前进到下一节点
            gs.advance_node()
            st.rerun()


def _render_adventure() -> None:
    gs: GameState | None = st.session_state.get("game_state")
    if gs is None or not gs.player:
        st.session_state.game_phase = "LOGIN"
        st.rerun()
        return

    if not gs.current_script:
        st.info("当前没有正在进行的子世界。你可以回到 Hub 再开启一段新旅程。")
        if st.button("返回 Hub"):
            st.session_state.game_phase = "HUB"
            st.rerun()
        return

    if gs.is_finished():
        _render_summary(gs)
        return

    node = gs.get_current_node()
    if not node:
        _render_summary(gs)
        return

    # 不展示“节点 x/y”，仅用标题营造“逐步深入”的感觉
    st.title("子世界：沉浸式探索")

    node_type = (node.get("type") or "story").lower()
    if node_type in ("combat", "boss"):
        _render_combat(gs, node)
    else:
        _render_story_or_loot(gs, node)


def main() -> None:
    st.set_page_config(page_title="Metaverse RPG V2", page_icon="🛰", layout="wide")
    _init_session_state()

    gs: GameState | None = st.session_state.get("game_state")
    _render_sidebar(gs)

    phase = st.session_state.get("game_phase", "LOGIN")
    if phase == "LOGIN":
        _render_login()
    elif phase == "HUB":
        _render_hub()
    elif phase == "ADVENTURE":
        _render_adventure()
    else:
        _render_login()


if __name__ == "__main__":
    main()

