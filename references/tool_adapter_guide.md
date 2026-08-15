# 外部工具适配指南

本 Skill 不绑定 Coze、豆包、OpenAI、Claude、Gemini 或其他平台。宿主如果有工具，可按下面的语义接口映射。

## 1. Vision

语义能力：读取茶包装图片中的可见茶名、编号、茶类和包装文字。

输出建议：

```json
{
  "visible_text": ["赛珍珠", "11111"],
  "possible_category": "铁观音",
  "confidence": 0.9
}
```

然后再交给 Skill 的识茶逻辑确认，不要让 Vision 自己决定冲泡规则。

## 2. Persistent Memory

只存最小必要结构：

```json
{
  "type": "tea_preference_event",
  "source": "confirm",
  "dimension": "sweetness",
  "direction": "like",
  "intensity": 0.8,
  "semantic_confidence": 0.9,
  "user_phrase": "后面挺甜",
  "tea_sku": "szp-11111",
  "brew_no": 2,
  "recorded_at": "ISO-8601"
}
```

要求：

- 用户已同意持久化；
- 只追加，不让 LLM 直接覆盖“最终人格/向量”；
- 画像由事件重算。

## 3. Timer

如果平台支持定时/提醒：

- 第 N 泡开始后创建当前时长的单次提醒；
- 用户重新注水或修改时长时取消旧提醒；
- 提醒文案简短：“可以出汤了。”

如果平台不支持后台 timer，保持前台对话提示，不伪造提醒能力。

## 4. Commerce / Browser

实时核验字段：

- exact SKU / 商品名
- 规格
- 价格
- 库存
- 官方购买链接
- 查询时间

若来源不能明确对应目标 SKU，不要回填。

## 5. Map / Local Search

输入：city，或 lat+lng。

检索关键词：`八马茶业`。

输出至少包括：

- 门店名
- 地址
- 距离（如有）
- 营业时间（如有）
- 电话（如有）
- 来源 / 查询时间

## 6. Booking

只有工具返回明确成功状态和可追踪 booking id / confirmation 时才宣称预约成功。

## 7. Code

宿主有 Python 时，可以直接调用 `scripts/tea_master_engine.py`：

- identify
- context
- next-brew
- profile
- recommend

脚本负责确定性计算；自然语言解释仍由智能体完成。
