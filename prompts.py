from __future__ import annotations

from typing import Any, Dict, List
import random

from ai_bridge import _call_moonshot_json


WORLD_THEMES: List[str] = [
    "武侠·江湖恩仇",
    "修仙·飞升之路",
    "仙侠·仙魔大战",
    "克苏鲁·深海低语",
    "中土魔幻·指环远征",
    "西部牛仔·荒野枪火",
    "大航海·无尽之海",
    "废土·核尘余生",
    "蒸汽朋克·齿轮之城",
    "赛博朋克·霓虹迷雾",
    "二次元校园·日常与非日常",
    "三国乱世·谋臣武将",
    "埃及神话·法老诅咒",
    "希腊神话·诸神黄昏前夜",
    "北欧神话·诸界世界树",
    "现代都市·灵异档案",
    "黑色侦探·罪与灰烬",
    "时间旅行·平行世界",
    "太空歌剧·星际帝国",
    "机甲战争·钢铁咆哮",
    "妖怪物语·百鬼夜行",
    "忍者世界·暗影行动",
    "魔法学院·试炼之塔",
    "霍格沃茨平行分院",
    "海贼冒险·伟大航路",
    "盗墓探险·古墓迷城",
    "鬼屋惊魂·午夜直播",
    "异世界转生·勇者兼职",
    "魂系黑暗奇幻·篝火残灰",
    "武侠·朝堂权谋",
    "修真家族·灵田与洞府",
    "东方幻想乡·结界缝隙",
    "赛博佛系·数字轮回",
    "朋克童话·歪曲王国",
    "古罗马竞技场·血与沙",
    "维多利亚伦敦·雾都秘闻",
    "上古蛮荒·图腾之战",
    "妖都夜行·都市传说",
    "AI 觉醒·机器反叛",
    "虚拟偶像·数据演唱会",
    "二次元偶像·选秀修罗场",
    "星际开拓·边境殖民地",
    "中世纪骑士团·圣杯远征",
    "封神演义·诸神封榜",
    "西游变体·天宫重启",
    "九州幻想·诸部并立",
    "霓虹忍村·赛博手里剑",
    "高楼困兽·塔楼逃脱",
    "迷宫都市·地下城冒险",
    "童话反转·猎人和女巫",
]


def generate_initial_character(name: str, job: str) -> Dict[str, Any]:
    """
    根据现实职业生成带梗的初始角色。
    要求：
    - 恶搞或升华现实职业（程序员、外卖员、老师等）
    - 返回完整的 5 槽位装备、基础属性、技能与金币
    - 所有字符串内容（名字、描述、技能名等）必须是简体中文
    """
    prompt = f"""
你正在为一个“元宇宙打工人 RPG”设计主角初始状态。
玩家在现实世界中的身份是："{job}"，名字是："{name}"。

请你对这个现实职业进行有趣的恶搞或诗意的升华，但不要恶意攻击，只要轻松幽默或带点中二就好。

【语言要求】
- 所有字符串内容（包括名字、职业描述、物品名称、物品描述、技能名称、技能描述等）必须全部使用**简体中文**。

你需要返回一个 JSON 对象，结构必须如下（字段名完全一致）：
{{
  "name": "字符串，玩家在游戏中的名字（可直接使用上面的名字，或在此基础上略作修饰）",
  "real_world_job": "字符串，玩家的现实职业描述（你理解后的版本，简体中文）",
  "stats": {{
    "hp": 整数，当前生命值,
    "max_hp": 整数，最大生命值,
    "mp": 整数，当前魔力值,
    "max_mp": 整数，最大魔力值,
    "atk": 整数，基础攻击力（不要低于 10，主手武器加成后要让玩家感觉明显变强）,
    "def": 整数，基础防御力,
    "level": 1,
    "xp": 0,
    "max_xp": 100
  }},
  "equipment": {{
    "head":  物品Item 或 null,
    "body":  物品Item 或 null,
    "main_hand": 物品Item 或 null,
    "off_hand":  物品Item 或 null,
    "accessory": 物品Item 或 null
  }},
  "inventory": [物品Item, ...],
  "skills": [
    {{
      "name": "字符串，技能名称（可以是职业梗，必须为简体中文）",
      "desc": "字符串，技能效果或中二描述（简体中文）",
      "power": 数字，作为伤害倍数（例如 1.5 表示 150% 攻击力）,
      "cost_mp": 整数，消耗的 MP 点数
    }}
  ],
  "gold": 整数，初始金币数量（建议 50 ~ 150 之间）
}}

其中 物品Item 必须严格遵守以下结构，且所有字符串必须为简体中文，数值字段不得为空：
{{
  "name": "物品名称，建议和现实职业强相关并带一点梗",
  "type": "weapon" / "armor" / "material" / "trinket" 等字符串类别,
  "stats": {{
    "atk": 整数（可为 0，但主手武器推荐至少 +10）,
    "def": 整数（可为 0）,
    "hp_max": 整数（可为 0，用于提升生命上限）
  }},
  "desc": "物品的背景或吐槽说明（简体中文）"
}}

设计建议（不是必须，但请尽量参考）：
- 如果职业是“程序员”，可以给出类似“机械键盘（攻击力+10）”“脱发药水（防御力+5）”之类的装备。
- 如果职业是“外卖员”，可以给出“风暴保温箱”“永不迷路的导航头盔”等。
- 五个装备槽位都尽量填满，个别槽位可以留空（null），但整体要有明显的职业味道。
- 数值不要太夸张，但也不要全部是 0。

注意：
- 只返回一个 JSON 对象，不要在外面包裹其他字段或多余文字。
- 所有字符串务必使用简体中文，不要输出英文句子或其他语言。
    """.strip()

    result = _call_moonshot_json(prompt)
    if not isinstance(result, Dict):
        raise ValueError("generate_initial_character: 模型返回的不是 JSON 对象。")

    # 兜底：保证关键字段存在
    result.setdefault("name", name)
    result.setdefault("real_world_job", job)
    stats = result.setdefault(
        "stats",
        {
            "hp": 100,
            "max_hp": 100,
            "mp": 50,
            "max_mp": 50,
            "atk": 10,
            "def": 5,
            "level": 1,
            "xp": 0,
            "max_xp": 100,
        },
    )
    stats.setdefault("level", 1)
    stats.setdefault("xp", 0)
    stats.setdefault("max_xp", 100)

    result.setdefault(
        "equipment",
        {"head": None, "body": None, "main_hand": None, "off_hand": None, "accessory": None},
    )
    result.setdefault("inventory", [])
    result.setdefault("skills", [])
    result.setdefault("gold", 100)
    return result


def generate_world_script(theme: str | None) -> List[Dict[str, Any]]:
    """
    高消耗 Prompt：一次性生成完整的线性副本结构。
    返回值为 JSON 列表，每个元素是一个 ScriptNode。
    """
    # 如果主题为空或仅是空白，则随机选择一个世界风格
    if theme is None or not str(theme).strip():
        theme = random.choice(WORLD_THEMES)

    prompt = f"""
你是一个 Metaverse RPG 的关卡设计 AI，需要为一个“元宇宙文字冒险”生成一个线性副本剧本。

当前世界风格主题为："{theme}"。

【语言要求】
- 所有字符串内容（包含环境描述、剧情文本、怪物名称、怪物描述、物品名称与描述、玩家可见选项文字等）必须全部为简体中文。

请一次性设计一个包含 5-10 个节点的线性冒险关卡（不能有分支结构），并严格按照下面要求返回 **JSON 列表**：

基础要求：
- 必须包含：1 个入口节点、3-4 个普通事件（战斗/剧情/解谜穿插）、1 个精英怪节点、1 个宝箱节点、1 个最终 BOSS 节点。
- 整体故事氛围要连贯，让玩家感觉像在阅读一篇有起承转合的短篇小说。
- 不要在描述中出现“节点1/10”之类的字样，玩家不应感知到关卡长度，只能从气氛中隐约感到深入。

每个节点的 JSON 结构：
{{
  "id": 整数，从 0 开始依次递增,
  "type": "story" | "combat" | "loot" | "boss",
  "environment": "当前场景的环境与氛围描写（简体中文，例如废弃的服务器机房、被污染的数据海岸等）",
  "hidden_event": "这一关真正的关键事件，用一句话概括，例如遇到什么、发现什么、被谁盯上等（简体中文）",
  "story": {{
    "text": "玩家在这一节点会看到的小说式描写文本，注意要承接上文，保持连贯（简体中文）",
    "choices": [
      "玩家可见的交互选项1，用第二人称、简洁直接的句式（简体中文）",
      "玩家可见的交互选项2（简体中文）",
      "（可选）交互选项3（简体中文）"
    ]
  }},
  "enemy": {{
    "name": "仅在 type 为 combat/boss 时必填，敌人或 BOSS 名称（简体中文）",
    "hp": 80,
    "atk": 12,
    "def": 3,
    "level": 1,
    "desc": "敌人的造型、来历与威胁感描述（简体中文）"
  }} 或 null,
  "loot": [
    Item, ... // 仅在 type 为 loot / combat / boss 时出现，可为空数组
  ]
}}

全局约束：
- 入口节点 type 必须是 "story"。
- 精英怪节点 type 为 "combat"，并在描述中体现其危险程度和特殊能力。
- 宝箱节点 type 为 "loot"，重点在氛围与奖励的惊喜感。
- 最终 BOSS 节点 type 必须为 "boss"。
- 其他普通事件可以在 "story" 和 "combat" 之间自由组合。

请只返回一个 JSON 列表，不要额外包裹字段；所有字符串必须是简体中文。
    """.strip()

    result = _call_moonshot_json(prompt)
    # _call_moonshot_json 如果顶层是列表，会包装到 {"data": list}
    if isinstance(result, dict) and "data" in result:
        return result["data"]  # type: ignore[return-value]
    if isinstance(result, list):
        return result  # pragma: no cover
    raise ValueError("generate_world_script: 模型返回格式不符合预期（不是列表）。")


def resolve_action(node_data: Dict[str, Any], player_choice: str) -> Dict[str, Any]:
    """
    当玩家在某个节点做出选择时，由 AI 判定结果。

    输入：
      - node_data: 当前 ScriptNode 的完整 JSON 数据
      - player_choice: 玩家点击的具体选项文本

    输出：
    一个 JSON 对象：
    {
      "story": Story,   // 本次选择的结果描写（必填）
      "effects": {      // 对玩家数值和物品的影响（可选）
        "hp_delta": -5,           // 生命值变化，可为负
        "mp_delta": 10,           // MP 变化
        "items_gained": [Item],   // 获得的物品列表
        "items_lost": [Item],     // 失去的物品列表
        "note": "可选的人类可读说明，方便前端调试，也可以为空字符串"
      }
    }

    其中：
      - Story 结构必须遵守 ai_bridge 中定义的 Story 约定：
        { "text": "...", "choices": ["...", ...] }
      - effects 字段可以为空对象，但必须存在（这样前端逻辑更简单）。
      - 所有 text、物品名称与描述等字符串必须为简体中文。
    """
    import json

    node_json = json.dumps(node_data, ensure_ascii=False)

    prompt = f"""
你正在为一个 Metaverse RPG 的线性副本执行“选择结果判定”。

下面是当前节点的完整 JSON（ScriptNode）：
{node_json}

玩家在本节点做出的实际选择是：
"{player_choice}"

请你根据节点类型（type）和节点中提供的信息，设计一个合情合理的结果：
1. 以小说叙事的方式描述这一选择带来的后果（可以有一定长度，保持沉浸感，使用简体中文第二人称）。
2. 给出清晰的数值与物品影响（如果确实什么都没发生，也要返回 effects，只是里面各字段为 0 或空）。

请严格返回下面结构的 JSON 对象：
{{
  "story": {{
    "text": "这一选择的结果描写，承接当前场景与玩家行为，使用第二人称（简体中文）",
    "choices": []  // 本次结果不再提供新的交互选项，由系统推进到下一节点，所以这里必须是空数组
  }},
  "effects": {{
    "hp_delta": 整数，可以为 0 或负数或正数,
    "mp_delta": 整数，可以为 0 或负数或正数,
    "items_gained": [Item, ...], // 如果没有就返回空数组
    "items_lost": [Item, ...],   // 如果没有就返回空数组
    "note": "字符串，简短说明影响，例如“你轻微擦伤，损失了一点生命值”，也可以是空字符串（简体中文）"
  }}
}}

特别注意：
- 不要在 text 里出现“节点 3/7”之类的字眼。
- 玩家不会看到 JSON 结构，只会看到 text 内容。
- 所有字符串必须为简体中文。
    """.strip()

    result = _call_moonshot_json(prompt)
    if not isinstance(result, dict):
        raise ValueError("resolve_action: 模型返回的不是 JSON 对象。")
    # 做一点宽松校验，防止上游忘记带字段
    result.setdefault("story", {"text": "", "choices": []})
    result.setdefault(
        "effects",
        {"hp_delta": 0, "mp_delta": 0, "items_gained": [], "items_lost": [], "note": ""},
    )
    return result


def generate_work_event(player: Dict[str, Any]) -> Dict[str, Any]:
    """
    在 Hub 打工赚钱用的轻量 Prompt。

    输入：玩家当前状态（至少包含 name / real_world_job / stats / gold）。
    输出：
    {
      "story": Story,        // 一段简短的打工经历描写
      "gold_delta": 50,      // 获得或失去的金币，通常为正
      "material": Item 或 null // 一件素材/垃圾装备
    }
    所有字符串必须为简体中文。
    """
    import json

    payload = json.dumps(player, ensure_ascii=False)
    prompt = f"""
你正在为一个“元宇宙打工人 RPG”设计一次轻量级的打工事件。

下面是玩家当前的 JSON 信息（可以大致理解，不要逐字复述）：
{payload}

请基于玩家的现实职业和当前状态，生成一次简短的打工经历。
要求：
- 风格可以轻松吐槽，也可以稍微温情或中二，但不要太长。
- 打工的内容要和现实职业或你对他的想象有关，比如程序员去帮人修电脑、外卖员接到了奇怪的订单等。
- 所有叙述与名称必须为简体中文。

请严格返回一个 JSON 对象：
{{
  "story": {{
    "text": "一小段文字，描述这次打工的经过与感受，使用第二人称（简体中文）",
    "choices": []  // 必须是空数组
  }},
  "gold_delta": 整数，通常为正数，表示本次打工获得的金币数量（建议 20~200 之间）,
  "material": 物品Item 或 null  // 一件素材/垃圾装备，例如“报废的显卡”“染发失败的头发样本”等，所有字符串为简体中文
}}

其中 物品Item 结构与系统提示中的 Item 一致，所有字符串为简体中文，并且：
- material.stats 字段必须存在，且至少包含整数字段 "atk"、"def"、"hp_max"（可为 0，但不能缺失，也不能用文字描述属性）。
如果你实在不想给物品，也可以把 material 设为 null。
    """.strip()

    result = _call_moonshot_json(prompt)
    if not isinstance(result, dict):
        raise ValueError("generate_work_event: 模型返回的不是 JSON 对象。")

    # 兜底字段
    story = result.get("story") or {"text": "", "choices": []}
    story.setdefault("choices", [])
    result["story"] = story
    result.setdefault("gold_delta", 0)
    result.setdefault("material", None)
    return result


def generate_forged_item(item1: Dict[str, Any], item2: Dict[str, Any]) -> Dict[str, Any]:
    """
    熔炉锻造：根据两件素材生成一件全新的高品质装备。

    要求：
    - 新装备名称为简体中文，带有两个素材的意象或梗。
    - 新装备 stats 约等于 (item1.stats + item2.stats) * 1.2（允许一定浮动，但必须是数值）。
    - 返回结构必须是一个合法的装备 Item JSON（含 stats）。
    """
    import json

    payload = json.dumps({"item1": item1, "item2": item2}, ensure_ascii=False)
    prompt = f"""
你是一个“元宇宙打工人 RPG”的熔炉 AI。

下面是两件素材装备的 JSON 信息：
{payload}

请你根据这两件素材的名称和描述，设计一件全新的高品质装备。

【数值规则】
- 先计算两件素材的总属性：sum_atk = item1.stats.atk + item2.stats.atk，sum_def 同理，sum_hp_max 同理（如果某项不存在或为 0，可以视为 0）。
- 新装备的属性大致等于上述总和乘以 1.2（略有浮动可以，但必须是正向提升）。
- 所有属性必须是整数，且放在 stats 字段中，格式固定为：
  "stats": {{"atk": 整数, "def": 整数, "hp_max": 整数}}

【返回格式】
只返回一个 JSON 对象，结构如下：
{{
  "name": "新装备名称（简体中文，名字中可以隐约看出两个素材的影子）",
  "type": "weapon" / "armor" / "accessory" / "trinket" 等字符串之一,
  "stats": {{
    "atk": 整数,
    "def": 整数,
    "hp_max": 整数
  }},
  "desc": "简体中文描述，说明这件装备是如何由这两件素材熔炼而成，以及它的梗或象征意义"
}}

注意：
- 不要返回数组或额外字段，只要上面这个 JSON 对象。
- 所有字符串必须是简体中文。
    """.strip()

    result = _call_moonshot_json(prompt)
    if not isinstance(result, dict):
        raise ValueError("generate_forged_item: 模型返回的不是 JSON 对象。")

    # 兜底：保证 stats 字段存在且为数值
    stats = result.setdefault("stats", {})
    for key in ("atk", "def", "hp_max"):
        try:
            stats[key] = int(stats.get(key, 0) or 0)
        except (TypeError, ValueError):
            stats[key] = 0
    return result

