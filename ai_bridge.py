import os
from typing import Any, Dict, List

from dotenv import load_dotenv
from openai import OpenAI
import re

load_dotenv()

MOONSHOT_API_KEY = "sk-ExPmsGeFMJxUnXGrM0sXrSAV5vXnykgDZwiqqNtX4GaqPV2y"

if not MOONSHOT_API_KEY:
    # 在 Streamlit 中更友好地报错，由上层捕获
    raise RuntimeError("环境变量 MOONSHOT_API_KEY 未配置，请在 .env 中设置。")

client = OpenAI(
    api_key=MOONSHOT_API_KEY,
    base_url="https://api.moonshot.cn/v1",
)

SYSTEM_PROMPT_JSON_ONLY = """
你是一个元宇宙文字冒险游戏的内容生成引擎。
现在开始，你的所有回复必须满足以下严格要求：

1. **只能返回 JSON**：
   - 不允许返回任何 Markdown、HTML、自然语言解释或代码块标记。
   - 不允许包含```、#、**等 Markdown 语法。
   - 不允许在 JSON 外多输出任何额外文字。

2. **JSON 必须是合法且可解析的 UTF-8 编码字符串**：
   - 不要在键或字符串值中包含换行符以外的控制字符。
   - 所有字符串必须用双引号包裹。

3. **基础 JSON Schema 约定**：
   - 物品 (Item)：
     {
       "name": "字符串，物品名称",
       "type": "字符串，物品类型，如 weapon/armor/material",
       "stats": {
         "atk": 整数,
         "def": 整数
       },
       "desc": "字符串，物品背景或效果描述"
     }
   - 剧情 (Story)：
     {
       "text": "字符串，游戏剧情或描述文本",
       "choices": ["字符串，玩家可选项1", "字符串，玩家可选项2", ...]
     }

除非用户或上游调用在用户内容中新增字段，否则请严格遵守以上结构。
""".strip()


def _clean_markdown_codeblock(content: str) -> str:
    # 使用正则去除 markdown 代码块包裹，允许 ```json\n ... \n``` 或 ```\n ... \n``` 或各种变体
    codeblock_regex = r"^\s*```(?:json)?\s*\n([\s\S]+?)\n\s*```\s*$"
    match = re.match(codeblock_regex, content, re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return content.strip()


def _to_ascii_quotes(s: str) -> str:
    # 替换所有全角/中文单引号、双引号为 ASCII 单/双引号
    # 中文双引号：\u201c\u201d\u300c\u300d\uff02、中文单引号：\u2018\u2019\u300e\u300f\uff07
    replacements = {
        '“': '"', '”': '"', '«': '"', '»': '"', '„': '"', '‟': '"', '″': '"',
        '〝': '"', '〞': '"', '＂': '"', '「': '"', '」': '"', '『': '"', '』': '"', '﹁': '"', '﹂': '"', '﹃': '"', '﹄': '"',
        '‘': "'", '’': "'", '‚': "'", '‛': "'", '′': "'", '＇': "'",
    }
    for k, v in replacements.items():
        s = s.replace(k, v)
    # 也处理全角的 "（\uff02）和 '（\uff07）
    s = s.replace('\uff02', '"').replace('\uff07', "'")
    return s


def _call_moonshot_json(prompt: str, model: str = "moonshot-v1-8k") -> Dict[str, Any]:
    """
    调用 Moonshot/Kimi 接口，强制返回 JSON。
    这里不做 schema 的强校验，仅保证返回是可解析的 JSON 对象。
    新实现：优先用 json_repair 修复解析 JSON，不再报 ValueError。
    """
    import json
    import ast
    import json_repair

    completion = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT_JSON_ONLY},
            {"role": "user", "content": prompt},
        ],
        temperature=0.8,
    )
    content = completion.choices[0].message.content
    # 先去除 markdown 代码块
    content = _clean_markdown_codeblock(content)
    # 替换所有中文引号
    content = _to_ascii_quotes(content)

    # 优先用 json_repair 修正和解析
    try:
        repaired = json_repair.repair_json(content)
        data = json.loads(repaired)
        if isinstance(data, dict):
            return data
        return {"data": data}
    except Exception as exc_repair:
        pass  # 兜底到 ast.literal_eval

    # ast.literal_eval fallback
    try:
        data = ast.literal_eval(content)
        if isinstance(data, dict):
            return data
        return {"data": data}
    except Exception as exc_ast:
        print("Moonshot/Kimi 原始字符串 ============")
        print(content)
        print("ast.literal_eval 解析失败异常：", exc_ast)
        # 最后容错，返回一个空结构，且保留原始内容供调试，保证永不报错
        return {"error": "解析失败", "raw": content, "exception": str(exc_ast)}


def generate_initial_player(profession: str) -> Dict[str, Any]:
    """
    让 AI 生成玩家初始数据（JSON 格式）。

    预期返回结构：
    {
      "name": "玩家默认名字（可被前端覆盖）",
      "profession": "职业",
      "level": 1,
      "stats": {
        "hp": 100,
        "max_hp": 100,
        "mp": 50,
        "max_mp": 50,
        "atk": 10,
        "def": 5
      },
      "equipment": {
        "head": null | Item,
        "body": null | Item,
        "legs": null | Item,
        "feet": null | Item,
        "main_hand": null | Item,
        "off_hand": null | Item,
        "accessory1": null | Item,
        "accessory2": null | Item
      },
      "inventory": [Item, ...],
      "skills": [
        {
          "name": "技能名",
          "desc": "技能描述",
          "power": 整数,
          "cost_mp": 整数
        }
      ],
      "intro_story": {
        "text": "...",
        "choices": []
      }
    }
    """
    prompt = f"""
你正在为一个“赛博元宇宙”题材的文字冒险游戏创建玩家初始状态。
玩家职业为："{profession}"。

请根据职业设计一名具有鲜明风格的主角，包括属性、初始装备、背包物品和基础技能。

务必返回一个完全符合下面结构的 JSON 对象：
{{
  "name": "字符串，玩家的默认名字（可随意起一个与元宇宙相关的名字）",
  "profession": "字符串，必须是你理解的该职业名",
  "level": 1,
  "stats": {{
    "hp": 整数，当前生命值,
    "max_hp": 整数，最大生命值,
    "mp": 整数，当前能量/法力,
    "max_mp": 整数，最大能量/法力,
    "atk": 整数，物理或综合攻击力,
    "def": 整数，防御力
  }},
  "equipment": {{
    "head": null 或 物品Item,
    "body": null 或 物品Item,
    "legs": null 或 物品Item,
    "feet": null 或 物品Item,
    "main_hand": null 或 物品Item,
    "off_hand": null 或 物品Item,
    "accessory1": null 或 物品Item,
    "accessory2": null 或 物品Item
  }},
  "inventory": [物品Item, ...],
  "skills": [
    {{
      "name": "字符串，技能名称",
      "desc": "字符串，技能效果描述",
      "power": 整数，伤害或效果强度,
      "cost_mp": 整数，消耗的 MP
    }}
  ],
  "intro_story": {{
    "text": "字符串，简短的开场剧情，描述玩家如何登录元宇宙世界",
    "choices": []
  }}
}}

其中“物品Item”必须严格符合系统提示中给出的 Item JSON 结构。
    """.strip()

    return _call_moonshot_json(prompt)


def generate_story(context: str) -> Dict[str, Any]:
    """
    生成开放式剧情。

    返回结构为 Story：
    { "text": "...", "choices": ["..."] }
    """
    prompt = f"""
你正在继续一个赛博元宇宙题材的文字冒险游戏剧情。

当前上下文为（可以概括理解，不要逐字复述）：
\"\"\"{context}\"\"\"。

请返回一个 Story JSON，对玩家当前所处场景进行叙述，
并给出 2-4 个有分支意义的选择项（choices 中的每个字符串都应是可显示给玩家的选项文字）。
    """.strip()

    return _call_moonshot_json(prompt)


def generate_forge_result(items: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    开放式锻造：根据 2-3 个物品，生成一个新物品（Item）。

    参数 items 是选中的原材料物品列表（已经是 Item JSON）。
    返回值是一个新的 Item JSON。
    """
    import json

    items_json = json.dumps(items, ensure_ascii=False)

    prompt = f"""
玩家在元宇宙熔炉中，使用以下 2-3 个原材料物品进行锻造：
{items_json}

请根据这些物品的特性，设计一个新的高品质物品，并返回一个严格符合 Item 结构的 JSON：
{{
  "name": "...",
  "type": "...",
  "stats": {{
    "atk": 整数,
    "def": 整数
  }},
  "desc": "..."
}}

请注意数值不要过于夸张，要略强于原材料的综合强度。
    """.strip()

    return _call_moonshot_json(prompt)


def generate_battle_story(
    player_snapshot: Dict[str, Any],
    enemy_snapshot: Dict[str, Any],
    rounds_log: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    根据数值战斗过程，生成战斗描写。

    为了与剧情结构统一，这里仍然返回 Story：
    { "text": "...", "choices": [] }
    """
    import json

    payload = {
        "player": player_snapshot,
        "enemy": enemy_snapshot,
        "rounds": rounds_log,
    }
    payload_json = json.dumps(payload, ensure_ascii=False)

    prompt = f"""
下面是一次战斗的数值过程，请你用紧张刺激的风格进行文字描写。
务必只返回一个 Story JSON：{{"text": "...", "choices": []}}，其中 text 为完整战斗经过，choices 为空数组。

战斗过程数据：
{payload_json}
    """.strip()

    return _call_moonshot_json(prompt)

