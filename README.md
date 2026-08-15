# 八马茶艺师｜通用 Skill 包

这是从 First Sip v2.1 后端能力抽象出的**提示词优先、平台无关**版本。

目标是：即使没有原 FastAPI 服务，一个普通支持系统提示词/技能文件的智能体也能完成大部分 AI 茶艺师体验；如果宿主还支持 Python、长期记忆、地图、浏览器或交易工具，则逐级增强。

## 目录

```text
八马茶艺师/
├── SKILL.md                         # 核心技能提示词；优先读取
├── SYSTEM_PROMPT.md                 # 不支持 Skill 机制时的单文件注入版
├── manifest.json                    # 机器可读元数据
├── manifest.txt                     # 文件清单
├── references/
│   ├── tea_catalog.json             # 三款 Demo 茶档案
│   ├── brewing_rules.json           # 冲泡 / 调泡规则
│   ├── persona_model.json           # 八维画像与人格模型（P3）
│   ├── language_bridge.md           # 用户语言 ↔ 茶语解释指南
│   ├── tool_adapter_guide.md        # 外部能力接入方式
│   └── portability_contract.md      # 各能力缺失时如何降级
├── scripts/
│   ├── tea_master_engine.py         # 纯标准库确定性引擎
│   └── validate_skill.py            # 包完整性 / 数据一致性自检
└── examples/
    ├── events.sample.json
    ├── conversations.md
    └── host_integration_prompt.md
```

## 最低兼容用法

任何智能体只要能读取文本：

1. 将 `SKILL.md` 作为 system/developer 级提示词加载。
2. 将 `references/` 作为知识附件或可检索文件提供给模型。
3. 开始对话。

此模式不需要 Python、不需要数据库、不需要 FastAPI。

## 如果平台不认识 SKILL.md

直接使用 `SYSTEM_PROMPT.md`。它会告诉智能体读取同目录 references；如果平台只能接受一个文本提示词，也可以只加载它，核心行为仍可运行，但茶品数据的细节召回会比完整包弱。

## 可选：有 Python 时

```bash
python scripts/validate_skill.py
```

预期输出：

```text
OK - skill package validation passed
```

然后可调用：

```bash
python scripts/tea_master_engine.py identify --text "牛一12800"
python scripts/tea_master_engine.py context --tea "white-tea-2010"
python scripts/tea_master_engine.py next-brew --tea "white-tea-2010" --brew-no 1 --form compressed_tea
```

脚本无第三方依赖。

## 能力边界

本 Skill 能直接完成：

- 文字识茶；有 Vision 时可辅助图片识茶
- 茶品档案解释
- 冲泡基线和分泡陪伴
- 用户自然语言反馈理解
- 专业茶语 ↔ 大众语言 ↔ 用户个人语言桥梁
- 单变量下一泡调整
- 当前会话偏好记忆
- 八维画像 / 茶人格（可定性或脚本计算）
- 三款 Demo 茶的个性化“下一杯”排序

需要宿主额外能力才能完整实现：

- 跨会话长期记忆
- 真实倒计时后台提醒
- 实时价格 / 库存 / 官方购买链接
- 实时附近门店
- 真正的门店预约

缺失时 `SKILL.md` 已定义安全降级，不会伪造成功。

## 数据可信度

- 赛珍珠11111 的 3123 规则当前标记 `field_confirmed`。
- 牛一12800大红袍的 5512 与 2010年白牡丹老白茶的单品泡法保留 Demo 可用值，但仍是 `needs_bama_expert_confirmation`。
- `persona_model.json` 是 First Sip 产品模型参数，不是茶学或心理学事实。
- 价格、库存、购买深链未核验时必须保持空缺。

## 推荐的宿主接入方式

优先级从低到高：

1. **Prompt-only**：SKILL.md + references
2. **Prompt + Code**：再开放 scripts
3. **Prompt + Memory**：增加持久偏好存储，但先取得用户同意
4. **Prompt + Web/Map/Commerce**：接实时门店、商品
5. **Prompt + Action**：接真正预约/购买动作

这意味着同一个 Skill 可以从比赛 Demo 一直升级到真实产品，而不必重写人格与核心对话逻辑。
