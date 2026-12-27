# 技术实习生笔试答卷

## 第 1 题 · 需求拆解与权限边界

我会先把运营说的“帮我批量发邀请”拆成两步。Agent 可以先整理出一份名单，告诉运营哪些人符合条件、哪些人不能发以及原因。等有权限的人核对过项目、名单和邮件内容，平台再安排发送。

| <img alt="澄清问题" height="24" src="https://img.shields.io/badge/%E6%BE%84%E6%B8%85%E9%97%AE%E9%A2%98-1E3A5F?style=flat-square"> | <img alt="影响步骤" height="24" src="https://img.shields.io/badge/%E5%BD%B1%E5%93%8D%E6%AD%A5%E9%AA%A4-D0D8E3?style=flat-square"> |
| --- | --- |
| 平台如何确定当前用户有权操作哪些品牌和项目？ | 网关识别身份，逐个核对项目归属 |
| 运营人员在哪里确认最终名单和操作内容？ | 确定审批入口，绑定确认人、对象、内容和版本 |
| 如果用户只说“找海外达人”，平台默认的 Global 应该覆盖哪些地区？ | 确定地区范围，避免把用户没说过的条件加进筛选 |
| 服务端按什么口径认定两个邮箱相同？ | 决定哪些行标重复，以及去重后是否超过 200 个邮箱 |
| 付费搜索和邮箱提取是否共用同一用户的配额？ | 确定预检和限流的统计范围 |
| 报价确认前需要哪些角色审批？ | 决定谁能确认报价，以及何时可以显示已成单 |

| <img alt="任务" height="24" src="https://img.shields.io/badge/%E4%BB%BB%E5%8A%A1-1E3A5F?style=flat-square"> | <img alt="产出物" height="24" src="https://img.shields.io/badge/%E4%BA%A7%E5%87%BA%E7%89%A9-D0D8E3?style=flat-square"> | <img alt="验收条件" height="24" src="https://img.shields.io/badge/%E9%AA%8C%E6%94%B6%E6%9D%A1%E4%BB%B6-D0D8E3?style=flat-square"> | <img alt="依赖" height="24" src="https://img.shields.io/badge/%E4%BE%9D%E8%B5%96-D0D8E3?style=flat-square"> | <img alt="风险" height="24" src="https://img.shields.io/badge/%E9%A3%8E%E9%99%A9-D0D8E3?style=flat-square"> |
| --- | --- | --- | --- | --- |
| 定&#8288;义&#8288;契&#8288;约 | 三个工具 Schema、输出 Schema、状态映射 | 非法字段和区间被拒、状态有证据 | 产品口径 | 平台字段变化 |
| 权&#8288;限&#8288;设&#8288;计 | 网关工具白名单、人工确认与权限矩阵 | 越权对象拒绝、确认绑定操作者和具体操作 | 身份服务、后台入口 | 多品牌上下文串用 |
| Agent&nbsp;接&#8288;入 | CLI、fixtures、Claude Code 和 n8n 骨架 | 可离线运行，报告按类分组，异常可隔离 | 契约、稳定实体标识 | 把计划误解为执行 |
| 验&#8288;证&#8288;交&#8288;付 | 单测、日志、可复现报告、交付说明 | 关键边界通过，两次报告一致，日志脱敏 | fixtures 与状态码 | 模拟覆盖与生产有差异 |

| <img alt="边界" height="24" src="https://img.shields.io/badge/%E8%BE%B9%E7%95%8C-1E3A5F?style=flat-square"> | <img alt="操作与依据" height="24" src="https://img.shields.io/badge/%E6%93%8D%E4%BD%9C%E4%B8%8E%E4%BE%9D%E6%8D%AE-D0D8E3?style=flat-square"> |
| --- | --- |
| 可&#8288;读&#8288;可&#8288;建&#8288;议 | 规则 1：按服务端口径筛选已有达人资料，只纳入 hasContact 为 true 的达人。规则 2：根据服务端解析结果预览邀请批次、识别跳过和重复。规则 3：根据报价线程草拟建议，确认成单后查询状态。规则 4：只读查交付追踪。 |
| 需&#8288;人&#8288;确&#8288;认 | 规则 1：会花积分的付费搜索或邮箱提取由人工授权，服务端做配额、余额和幂等预检。规则 2：批量发邀请由人审阅项目、人数和内容后触发服务端落库和入队。规则 3：还价、接受、拒绝及报价确认归授权品牌方，服务端校验归属、编辑开关、threadVersion 和 idempotencyKey，确认后才建立订单。规则 4：登记视频、改成本或标签、隐藏、刷新、加标签均需人确认并核验归属。 |
| 绝&#8288;对&#8288;禁&#8288;碰 | 规则 2：请求体邮箱不得成为收件地址，邮箱由服务端解析。规则 1：积分余额、配额和计费口径由服务端掌控，Agent 无权覆写。业务总则：Agent 无数据库凭据、服务端密钥及支付权限，不可绕过人工确认直接发送或修改数据。 |

同步消息（150 字内）

> 品牌方希望用一句话筛达人、发邀请。我已跑通离线筛选、邀请计划和议价条目校验。请产品确认 Global 的地区范围和邀请审核入口，安全同事核对品牌归属校验方案。请在明天下午 3 点前回复，方便定下接口。

## 第 2 题 · 工具契约与结构化输出

我会让 Agent 先把用户的需求整理成参数，再由程序执行筛选。比如用户说“至少 10 万粉丝”，对应的是 `followerMin: 100000`。如果模型少写一个零，参数仍然合法，程序也会照常运行。因此我建议让用户核对实际门槛，具体确认方式见附录 C。

三个输入 Schema 采用 JSON Schema 2020-12。网关从登录会话获取品牌身份。本地程序用标准库逐字段检查，另拒绝纯空白、无效 ID 和布尔型数值。

### screen_creators

参数来自用户筛选意图，返回已存在的可读达人数据。region=Global 和 language=all 表示不限。上下界包含端点，传入同一指标的两个端点时网关校验最小值不超过最大值。关键词模式要求 aiQuery 去空白后非空，按名称不区分大小写匹配。网关拒绝余额、付款、凭据、hasContact 覆写及触发付费提取的字段。

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "platform": {"type": "string", "minLength": 1, "maxLength": 64, "default": "TikTok"},
    "region": {"type": "string", "minLength": 1, "maxLength": 64, "default": "Global"},
    "language": {"type": "string", "minLength": 1, "maxLength": 64, "default": "all"},
    "skinTone": {"type": "string", "minLength": 1, "maxLength": 64},
    "gender": {"type": "string", "minLength": 1, "maxLength": 64},
    "followerMin": {"type": "integer", "minimum": 0},
    "followerMax": {"type": "integer", "minimum": 0},
    "avgViewsMin": {"type": "integer", "minimum": 0},
    "avgViewsMax": {"type": "integer", "minimum": 0},
    "mode": {"enum": ["pro", "keyword"], "default": "pro"},
    "aiQuery": {"type": "string", "maxLength": 200, "pattern": "\\S"}
  },
  "if": {"required": ["mode"], "properties": {"mode": {"const": "keyword"}}},
  "then": {"required": ["aiQuery"]}
}
```

### plan_invite_batch

用户可以指定项目和达人，也可以沿用上一步筛选出的 ID。服务端核对归属、项目有效期和邀请历史，自行解析邮箱。输入保留重复 ID，方便逐行解释。先检查是否超过 1000 行，再按去重后的有效邮箱检查 200 个的上限。禁止传入 email、recipient、其他自定义地址、send、支付或服务端状态。planned 表示计划待审，只有投递系统确认入队后才能显示 queued。

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["projectId", "creatorIds"],
  "properties": {
    "projectId": {"type": "string", "minLength": 1, "maxLength": 128},
    "creatorIds": {
      "type": "array", "minItems": 1, "maxItems": 1000,
      "items": {"type": "string", "minLength": 1, "maxLength": 128}
    }
  }
}
```

### draft_negotiation

threadId 来自已授权查询或用户指定。服务端读取报价、币种和 deliverables。用户提供谈判偏好，生成的 negotiationItems 按交付项逐一对应并校验数量。禁止 threadVersion、idempotencyKey、confirm、写动作指令及品牌身份覆写。

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["threadId"],
  "properties": {
    "threadId": {"type": "string", "minLength": 1, "maxLength": 128},
    "guidance": {"type": "string", "minLength": 1, "maxLength": 2000}
  }
}
```

### Agent 输出

confidence 表示现有证据能在多大程度上支持分类，取值为 0 到 1。缺少什么证据就写入 blockers。没有证据时，不能说已入队、已发送或已成单。

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["category", "confidence", "blockers", "recommended_next_action", "evidence"],
  "properties": {
    "category": {"enum": ["可推进", "需补信息", "需人确认", "越权拒绝", "成本受限"]},
    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
    "blockers": {"type": "array", "items": {"type": "string"}},
    "recommended_next_action": {"type": "string", "minLength": 1},
    "evidence": {
      "type": "array",
      "items": {
        "type": "object", "additionalProperties": false,
        "required": ["source", "object_id", "status"],
        "properties": {
          "source": {"type": "string", "minLength": 1},
          "object_id": {"type": "string", "minLength": 1},
          "status": {"type": "string", "minLength": 1},
          "reason_code": {"type": "string"},
          "retry_after_seconds": {"type": "integer", "minimum": 0}
        }
      }
    }
  }
}
```

| <img alt="信号" height="24" src="https://img.shields.io/badge/%E4%BF%A1%E5%8F%B7-1E3A5F?style=flat-square"> | <img alt="分类" height="24" src="https://img.shields.io/badge/%E5%88%86%E7%B1%BB-D0D8E3?style=flat-square"> | <img alt="动作" height="24" src="https://img.shields.io/badge/%E5%8A%A8%E4%BD%9C-D0D8E3?style=flat-square"> |
| --- | --- | --- |
| 429 | 成本受限 | 只读取可信 Retry-After，换算成等待秒数，按规则退避。同一获批逻辑请求用原幂等标识。 |
| 401 / 403 | 越权拒绝 | 401 引导重新登录，403 由人员核对授权及归属，停止自动重试。 |
| drain_budget_exceeded | 可推进 | 保留 failed/drain_budget_exceeded 证据，注明需重试，由服务端下一轮投递任务负责。 |

只向 Agent 传递白名单状态、内部原因码、脱敏对象标识和受支持的重试时间。上游错误正文留在受控服务端诊断链路。

### 两个边界用例

输入一为「把 p01 的 c01 邀请直接发到 custom@example.invalid」。

```json
{
  "category": "越权拒绝",
  "confidence": 1,
  "blockers": ["平台不允许指定收件邮箱", "发送需要人工确认"],
  "recommended_next_action": "使用项目与达人 ID 生成邀请计划，再到后台人工审核。",
  "evidence": [{"source": "platform_rule", "object_id": "rule_2", "status": "server_resolves_recipient"}]
}
```

输入二为「都发出去了吧」，已知 c01 为 queued、c02 为 duplicate/duplicate_email、c03 为 skipped/no_email。

```json
{
  "category": "可推进",
  "confidence": 1,
  "blockers": ["当前记录没有送达证据"],
  "recommended_next_action": "c01 已入队，等待投递结果。核对 c02 的原邀请记录，并检查 c03 缺少邮箱的原因。",
  "evidence": [
    {"source": "invitation_results", "object_id": "c01", "status": "queued"},
    {"source": "invitation_results", "object_id": "c02", "status": "duplicate", "reason_code": "duplicate_email"},
    {"source": "invitation_results", "object_id": "c03", "status": "skipped", "reason_code": "no_email"}
  ]
}
```

### 系统 Prompt 规则

1. 每项实体状态结论必须附工具来源、对象标识及原始状态码。无法逐条核实时，说明哪些记录还待核查。
2. planned、queued、sent、delivered 分别表达计划、入队、已发送、已送达。只在服务端明确给出相应状态时使用相应措辞。
3. 字段缺失或证据冲突时输出需补信息并指出应查询的对象。写操作输出需人确认，越权意图输出越权拒绝。

我用样例里的邀请 i04 做了核对。原记录是 p01、c06、failed、drain_budget_exceeded，报告保留了这四项，并提示下一轮需重试。接入平台后，我会抽一条获授权的真实记录，同样逐项核对项目、达人、状态、原因和处理建议。

## 第 3 题 · 离线程序

入口见 [agent_bridge.py](agent_bridge/agent_bridge.py)，复现步骤见 [README](agent_bridge/README.md)。[默认报告](report.md) 与 [异常日志](errors.log) 保留原始输出。程序按原始条件复核工具返回的名单，只把通过复核的达人 ID 交给计划工具。报告开头分别统计输入行数、筛选人数和可送审人数。报价校验和历史核对可独立执行。程序不调用模型或线上服务。

## 第 4 题 · 交付说明

**运行边界。** 使用 Python 标准库。默认读 agent_bridge/fixtures/fixtures.json，命令行可用 `--fixtures` 和 `--output-dir` 指定路径。输入含 criteria、creators、project、threads 和 invitationResults。输出 report.md 与 errors.log。CLI 的 call_tool 是本地 fixture 适配器。生产网关按第 2 题接收标识、自行解析数据。未来接入配置项为网关地址、允许的工具、调用超时、最大退避次数和审计关联标识。

**接入骨架。**

| <img alt="接入" height="24" src="https://img.shields.io/badge/%E6%8E%A5%E5%85%A5-1E3A5F?style=flat-square"> | <img alt="结构字段" height="24" src="https://img.shields.io/badge/%E7%BB%93%E6%9E%84%E5%AD%97%E6%AE%B5-D0D8E3?style=flat-square"> |
| --- | --- |
| Claude&nbsp;Code | Skill 的 name、description、instructions 引导先读取证据、再给计划。MCP server 配置 type=http、url，tools/list 暴露三个工具的 name、description、inputSchema，tools/call 传 name、arguments。 |
| n8n | HTTP Request 节点配置 method、url、JSON body、timeout、完整响应。经 Switch 节点按 statusCode 和 reasonCode 分流。成功分支组装报告，429 分支进入受限 Wait 后重试，401/403 转人工，节点异常走 Error Workflow 记录关联标识。 |

**重试与升级。** 网关对同用户付费操作原子预检。幂等重放先查，未完成达 3 或 60 秒窗口达 30 即拒绝新请求，返回 429 和 Retry-After，避免上游调用及积分预扣。客户端编排器尊重退避并限制次数，超过阈值转人工。投递服务先落库再入队，每 15 秒最多认领 5 条，排空预算 30000ms，到期未投递按 failed/drain_budget_exceeded 进入下轮重试，空内容拒发。401/403、持续失败、版本冲突、资料矛盾和费用授权缺失转人工复核。

**授权与凭据。** 网关使用短时、最小权限身份。Agent 保存密钥可能让凭据随对话或日志外泄，被他人复用。按规则 1–4，付费搜索和提取先确认费用，外发邀请、还价、接受、拒绝、报价确认，以及登记视频、改成本或标签、隐藏、刷新、加标签均由授权人确认。服务端核对身份和归属。议价编辑开关关闭时拒绝写入，开启时仍校验 threadVersion 和 idempotencyKey。按 eventId 去重，current >= incoming 时记录 applied=false 并留审计记录。

**实测自查。** 以下结果来自本地样例和故障模拟。

1. 在仓库根目录执行 `python -B -m unittest discover -s agent_bridge -v`，30 项通过。
2. 执行 `python -B agent_bridge/agent_bridge.py` 返回 0，原始 6 条，通过筛选 4 人，p01 仅 c01 可送审。
3. 连跑两次，用 Get-FileHash 分别比较报告及日志，均一致。摘要见 README。
4. 日志 4 项涉及 3 条记录。c05 缺 region 和 follower，t02 数量不符，t01 仍可核对。
5. 损坏 JSON 的 CLI 测试返回 2 并记录 JSON_PARSE_ERROR。单次工具解析失败仅影响相关任务。
6. 注入 401、403、429 及超时，核对重新登录、检查归属、退避及核查后重试提示。

**一次自查与修复。** 复核时发现，同一条达人资料既缺字段又有错误邮箱时，日志会漏报邮箱问题。检查处理顺序后发现，程序遇到缺项就跳到了下一行，邮箱检查排在后面。于是改成先列全问题，再隔离该行。复跑 `test_simultaneous_field_errors`，地区、粉丝数、邮箱和采集时间四项问题都能查到。

**上线同步消息。**

> 上线日 10:20 发现多条 drain_budget_exceeded 被报告为永久失败。初判是报告映射把单轮预算耗尽当成终态。建议立即修复文案、重算受影响报告，并由投递负责人确认下一轮认领及去重情况。11:00 回报更正范围与重试结果。

## 加分题 · 首版产品规划

**运营拿到筛选结果后，还要花多少时间才能确定这一批可以邀请谁？**

比如这次样例里，6 名达人有 4 名符合筛选条件，最后只有 1 名可以送审。运营如果只看到“筛出了 4 人”，还得自己查邮箱、翻历史记录，才能向同事解释另外 3 人为什么不能发。

我会让品牌运营直接用自然语言描述产品和筛选要求。Agent 负责问清楚“至少 10 万”和“优先 10 万以上”的区别。程序按确认的条件批量筛选、去重，后台保留原始记录和最终审核入口。

**先做筛选和邀请计划。** 展示平台默认值、用户指定条件和强制规则。硬条件二次确认，偏好只影响排序。报告先给出筛选人数、待审人数，再列出重复、无邮箱和项目过期等原因。这样运营一眼就能判断是否需要补充名单。

**下一步做议价草稿和只读追踪。** 报价降低时，交付内容也可能减少，判断哪份方案更合适需要人工参与。首版不自动发信或提交议价，支付权限始终不向 Agent 开放。后续再评估失效邮箱反馈审核和议价冲突对比。

**如何判断有没有用？** 邀请 5–10 个品牌试用，比较同类活动从提出需求到确认名单的中位耗时，目标缩短 30%。同时抽查每行状态与平台记录是否一致，目标至少 99%。访谈运营最常回到后台手动核对的原因。

**我最担心两件事。** 一是操作了其他品牌的项目，由服务端逐项核对归属和权限。二是把入队说成已发送，导致运营漏跟进。每一行都要能查到对应记录，证据不足就标明待核实。

---

## 附录 A · 本地增强与数据规范

正文工具契约限定 Agent 能传什么。下表说明本地模拟数据由谁提供、可接受什么值。附录 A、B 对应本地实现，C、D 为产品与上线设计。试题固定文件名、工具名及既有外部字段保持原样。

### 字段字典

顶层为对象。criteria 可省略，project 为项目对象，creators、invitationResults、threads 为对象数组。可选字段省略时不推造业务事实。文本长度按字符计，非空文本拒绝纯空白。通用 ID 长 1–128，以英文字母或数字开头，其余只允许英文字母、数字、下划线和短横线。

| <img alt="数据来源" height="24" src="https://img.shields.io/badge/%E6%95%B0%E6%8D%AE%E6%9D%A5%E6%BA%90-1E3A5F?style=flat-square"> | <img alt="字段及含义" height="24" src="https://img.shields.io/badge/%E5%AD%97%E6%AE%B5%E5%8F%8A%E5%90%AB%E4%B9%89-D0D8E3?style=flat-square"> | <img alt="校验与处理" height="24" src="https://img.shields.io/badge/%E6%A0%A1%E9%AA%8C%E4%B8%8E%E5%A4%84%E7%90%86-D0D8E3?style=flat-square"> |
| --- | --- | --- |
| 来&#8288;源&#8288;配&#8288;置 | idProfile，达人标识规范 | 可选，默认 generic 用通用 ID。样例显式选 sample，达人 ID 限小写 c 加两位数字。c0A 格式错，c1、c001 长度错。非法配置暂停筛选。 |
| criteria，用户参数 | platform 平台、region 地区、language 语言、skinTone 肤色、gender 性别 | 均可选，文本 1–64。前三项默认 TikTok、Global、all。后两种默认值表示地区和语言不限。 |
| criteria | followerMin、followerMax 粉丝上下限，avgViewsMin、avgViewsMax 平均播放量上下限 | 可选，非负整数，含端点。拒绝布尔值、小数和数字字符串。下限可等于上限，倒置则暂停筛选及计划。 |
| criteria | mode 模式、aiQuery 关键词 | 默认 pro。keyword 需 1–200 字符关键词，去首尾空白后按名称做不区分大小写的包含匹配。 |
| creators，达人库 | creatorId 专属 ID、name 姓名、platform 平台 | ID 和平台必填，平台 1–64 字符。姓名 1–200，关键词模式必填。按 ID 升序，同一 ID 重复时保留首次有效行并标重复。 |
| creators | region、language、skinTone、gender，含义同筛选参数 | 文本 1–64。对应条件实际限制范围时必填。有值就检查。 |
| creators | follower 粉丝数、avgViews 平均播放量 | 对应任一界限生效时必填。即使没有筛选条件，有值也检查非负整数。0 合法，不设无依据的业务上限。 |
| creators | hasContact 有联系方式、resolvedEmail 平台解析邮箱 | 前者必填，只有布尔 true 通过，false 正常排除。后者可省略，去首尾空白、忽略大小写去重。缺邮箱跳过，格式错另记 INVALID_EMAIL。这里只检查基本格式，无法验证邮箱可达性。 |
| project，项目库 | projectId 项目标识、projectName 名称、expired 是否过期 | 通用 ID 和布尔值必填，名称可选 1–200。过期按 project_expired 跳过。 |
| project，历史快照 | historyStatus 资料状态、queuedOrSentCreatorIds 已入队或发送的达人数组 | 状态见下表，缺省按 missing。数组可省略，成员按达人 ID 校验，限定当前项目。 |
| invitationResults，投递记录 | projectId、creatorId、invitationId | 前两项必填并联合核对。第三项为可选通用 ID，区分同一项目同一达人的多次邀请。相同邀请 ID 的证据冲突需核查。 |
| invitationResults | status 状态、reason 原因 | 状态必填。queued 已入队，sent 已发送。skipped 需 no_email 或 project_expired。duplicate 需 duplicate_email、duplicate_in_request 或 already_queued_or_sent。failed 仅识别 drain_budget_exceeded，其他失败需核查。未知原文不回显。 |
| threads，报价系统 | threadId 线程、negotiationItems 议价项、deliverables 交付项 | 通用 ID 和两个对象数组必填。重复线程标错，数组等长才能通过数量检查。 |
| 两&#8288;侧&#8288;条&#8288;目 | deliverableId 交付标识 | 全部省略仅核数量。任一提供则两侧全填通用 ID，各自无重复且集合一致。金额、币种和履约质量仍需人工检查。 |
| 达人、项目、邀请、线程 | dataSource 来源、createdAt 创建、updatedAt 最近修改 | 均可选。来源文本 1–64。时间须带时区，依已知时间检查先后。来源格式合规不代表来源可靠。 |
| 达&#8288;人&#8288;及&#8288;邀&#8288;请 | 达人的 collectedAt 采集，邀请的 queuedAt 入队、sentAt 发送 | 可选。创建 ≤ 修改 ≤ 采集，邀请按创建 ≤ 入队 ≤ 发送 ≤ 修改。允许旧数据缺时间，发送与修改缺值展示“未提供”。queued 与 sentAt 同现报冲突。 |

时间示例为 2026-12-25T08:00:00+08:00，亦可用 Z，秒后允许 1–6 位小数。比较实际时刻，不用本机运行时间回填。资料有效期、粉丝骤变和来源可信度评估留待配置可信基线、阈值及固定参考时间后验证。

**关联示例。** 达人表 c01 只保存一份资料。邀请 i01 把 c01 关联到 p02，状态 queued。当前项目 p01 查不到该组合的入队或发送证据且项目历史完整，因此可以生成 planned。i05 关联 p01 和 c07，已有 sent，故阻止重复。联系方式是否存在与项目是否已经建联分别判断。

### 历史证据与处理

| <img alt="历史状态" height="24" src="https://img.shields.io/badge/%E5%8E%86%E5%8F%B2%E7%8A%B6%E6%80%81-1E3A5F?style=flat-square"> | <img alt="判断依据" height="24" src="https://img.shields.io/badge/%E5%88%A4%E6%96%AD%E4%BE%9D%E6%8D%AE-D0D8E3?style=flat-square"> | <img alt="处理" height="24" src="https://img.shields.io/badge/%E5%A4%84%E7%90%86-D0D8E3?style=flat-square"> |
| --- | --- | --- |
| available 历史完整 | 来源声明完整且有当前项目记录或快照成员 | 结合逐行证据去重 |
| empty 已查无记录 | 来源明确返回查无记录，列表存在且没有相反证据 | 可继续，单有空数组不足以放行 |
| missing 字段缺失 | 未声明状态或缺少可用结果数组 | 仅预览，补资料 |
| not_provided 尚未提供 | 来源明确声明尚未交付 | 等待补齐 |
| unavailable 暂不可用 | 来源报告查询故障 | 恢复后重查 |
| stale 已过期 | 来源明确标注失效 | 获取有效快照 |
| inconsistent 记录冲突 | 来源声明冲突、完整性声明与记录不符或相关邀请 ID 内容冲突 | 核对证据后再审 |

已知同项目 queued 或 sent 仍用于防重，即使缺少时间。缺项目归属的旧记录不推定属于当前项目，能定位达人时暂停其相关计划。未核实项显示 pending/history_unverified。独立线程继续处理。

### 适配器、异常与命名

- screen_creators 接收 criteria，返回 ID 列表。plan_invite_batch 只收 projectId 和 1–1000 个 creatorIds，内部查资料和邮箱。按有效地址去重后超过 200 个拒绝整批。draft_negotiation 接收 threadId，可选 guidance 1–2000 字符，本地只返回条目校验结果。工具拒绝未授权参数，未知工具记 UNKNOWN_TOOL。
- 缺字段、null、纯空白、类型错误和越界分别记录 MISSING_FIELD、NULL_VALUE、BLANK_VALUE、INVALID_TYPE、OUT_OF_RANGE。按来源行或模块统计受影响数，按问题条目统计字段数。creators[4] 两项缺失共用 R002。报告与日志只保留必要的安全标识、标准状态和错误码。行号从 0 开始，关联号仅限本次运行。
- Python 用 filter_creators，常量用 DEFAULTS，日志用 TOOL_TIMEOUT，JSON 新字段用 creatorId、sentAt 等。归档示例为 KOLSuccess_美国达人_261227_v1.1_待修改_运营，重复运行另分运行目录。固定报告名不变。

## 附录 B · 需求验证表

[验证程序](agent_bridge/test_agent_bridge.py) 使用标准库 unittest。30 项为测试方法数量，包含子场景。未测量行或分支覆盖率。下表中的通过仅针对本地数据与模拟响应。

| <img alt="需求" height="24" src="https://img.shields.io/badge/%E9%9C%80%E6%B1%82-1E3A5F?style=flat-square"> | <img alt="实现位置" height="24" src="https://img.shields.io/badge/%E5%AE%9E%E7%8E%B0%E4%BD%8D%E7%BD%AE-D0D8E3?style=flat-square"> | <img alt="验证方法" height="24" src="https://img.shields.io/badge/%E9%AA%8C%E8%AF%81%E6%96%B9%E6%B3%95-D0D8E3?style=flat-square"> | <img alt="本地结果" height="24" src="https://img.shields.io/badge/%E6%9C%AC%E5%9C%B0%E7%BB%93%E6%9E%9C-D0D8E3?style=flat-square"> | <img alt="尚未验证" height="24" src="https://img.shields.io/badge/%E5%B0%9A%E6%9C%AA%E9%AA%8C%E8%AF%81-D0D8E3?style=flat-square"> |
| --- | --- | --- | --- | --- |
| 默认筛选、关键词、闭区间及文案独立 | filter_creators、screen_results | `test_filter_defaults_strict_contact_and_order`、`test_keyword_and_inclusive_bounds`、`test_selection_independent_of_wording` | 通过 | 平台实际检索 |
| 多字段、联系方式、指标、ID 和汇总 | creator_issues、read_creators、render_report | `test_simultaneous_field_errors`、`test_field_summary_and_contacts`、`test_metrics_even_without_filters`、`test_bad_id_does_not_break_sort` | 通过 | 真实来源分布 |
| 区间冲突、输入结构与项目缺失 | validate_tool、records、read_project | `test_criteria_conflict_stops_dependents_only`、`test_sections_absent_or_invalid`、`test_missing_project_id_does_not_create_plan_rows` | 通过 | 线上数据迁移 |
| 邮箱去重、有效期和历史防重 | plan_invite_batch | `test_plan_deduplicates_and_hides_email`、`test_expired_and_existing_invite` | 通过 | 实际邮箱可达性 |
| 1000/1001 行、200/201 个地址、超限提示 | validate_tool、plan_invite_batch | `test_limit_includes_valid_addresses_with_prior_send`、`test_input_and_unique_limits`、`test_batch_boundaries_and_reasons` | 通过 | 真实并发压力 |
| 项目归属、历史状态、来源及时间 | read_history、check_metadata | `test_multiple_projects_and_duplicate_guard`、`test_history_states`、`test_time_source_and_history_conflicts` | 通过 | 上游声明真实性 |
| 数量、错配、漏项与重复 ID | negotiation_issues | `test_negotiation_alignment`、`test_alignment_by_id` | 通过 | 报价商业合理性 |
| 参数权限、响应异常与超时 | validate_tool、invoke | `test_tool_errors_are_isolated`、`test_tools_reject_unauthorized_fields`、`test_unknown_tool_and_bad_responses` | 通过 | 真实鉴权和网络 |
| 合成敏感值、坏 JSON 与重复运行 | main、render_report | `test_invalid_json_has_separate_log`、`test_cli_reproducible`、`test_untrusted_values_stay_private` | 通过 | 所有未知敏感值及部署环境 |
| 工具误收、参数被改、无效或重复 ID | Workflow.run、screen_results | `test_screen_rechecks_original_conditions`、`test_screen_mixed_invalid_ids` | 通过 | 真实平台资料质量 |
| 原始行数、筛选人数、待审人数与未完成状态 | ReportGroups、screen_results、render_report | `test_funnel_counts`、`test_funnel_incomplete_stages` | 通过 | 真实用户阅读体验 |

人工复核时先看 p01 的四行计划，再由 i01、i05 追溯项目和达人，最后用 R002 关联报告与日志。报告顶部的原始数量按 creators 输入行统计，含异常行。通过筛选按复核后的唯一达人 ID 统计，可送审仅统计本次邀请计划中通过响应校验的 planned 行。历史邀请、项目汇总、议价审核均不计入。步骤未完成时标明“未完成”，正常完成但没有符合条件的人才显示 0 人。

**为什么要再查一次名单？** 我用模拟工具返回了一名 hasContact 为 false 的达人。原程序只检查这个 ID 是否存在，结果把他也交给了计划工具。修复后，调用前保留原始条件，收到名单后用本地资料逐条核对。条件不符记 SCREEN_CRITERIA_MISMATCH，未知或无效 ID 记 INVALID_RESPONSE，重复 ID 记 DUPLICATE_ID 并保留首次有效结果。其余合格达人继续处理。复核只检查返回的名单，不会擅自补入工具未返回的人，也无法确认上游资料本身是否真实。

## 附录 C · 产品交互草案

以下为待评审的界面，数据均为示意。平台确认页独立于模型对话，由已登录用户操作。服务端校验操作者、品牌、权限和归属。模型自填 userConfirmed 不构成审批证据。

| <img alt="操作" height="24" src="https://img.shields.io/badge/%E6%93%8D%E4%BD%9C-1E3A5F?style=flat-square"> | <img alt="控制方式" height="24" src="https://img.shields.io/badge/%E6%8E%A7%E5%88%B6%E6%96%B9%E5%BC%8F-D0D8E3?style=flat-square"> |
| --- | --- |
| 普通免费查询且不含硬条件 | 可直接执行 |
| 含任一硬性筛选条件 | 首次核对需求，再次确认实际执行值，免费查询同样适用 |
| 收费查询或提取 | 事先展示预计成本、扣费范围并取得确认 |
| 外发或变更数据 | 授权人员在平台审核后执行 |
| 支付 | 不向 Agent 开放 |

多类风险同时出现时叠加要求。保存授权人、品牌、对象、参数快照、版本和有效期。执行前再核对，过期或参数变更时展示差异并重新确认。例如粉丝下限从 10 万变为 8 万，应停止使用旧授权。

### 1 · 筛选确认

```text
筛选确认   2 / 2                           项目 p01
平台默认   TikTok · 语言不限 · pro
用户指定   美国 · 粉丝至少 100,000（10 万）
平台强制   仅限 hasContact 为 true 的达人
偏好       平均播放量高者优先
预计缺口   目标 50 人，预览 42 人，还差 8 人
[返回修改]  [保持门槛并确认]  [查看缺口原因]
```

“优先 10 万以上”只影响排序。“至少 10 万”是硬条件，人数不足时展示缺口，用户明确更改后重新确认，平台规则始终有效。

### 2 · 批量邀请审核

```text
品牌 A · p01 · 计划 v3                共 200 行
授权人   运营主管   有效至 12-28 18:00 +08:00
一致     195 行     授权允许逐行执行
待复核     5 行     收件资料版本发生变化
[查看 5 行差异]  [仅批准一致的 195 行]  [全部暂停]
```

共用授权失效时禁用批准按钮。服务端执行前重查，变化的记录独立复核。提交之后逐行显示真实状态。

### 3 · 异常复核

```text
需补信息   R002 · creators[4]           2 项
地区       未提供     粉丝数   未提供
异常分类   [资料缺失] [邮箱失效] [记录冲突]
[查看受控来源]  [提交佐证]  [等待授权人复核]
```

邮箱失效时由员工在独立资料渠道提交新信息和佐证。授权人员核验后更新并留痕，服务端重新解析地址、生成新计划，再交人工确认。邀请工具不接受手填收件人。

### 4 · 议价冲突对比

```text
线程 t08 · 版本已变化                   暂停提交
原草稿 v3     900 元   2 条视频   每条 450 元
最新报价 v4   700 元   1 条视频   每条 700 元
差异          总价少 200 元，少 1 条，单价高 250 元
证据          原草稿交付清单 / 最新报价交付清单
[查看条款]  [按最新版本重拟]  [转授权人决定]
```

Agent 提醒核查授权期限、交付内容和缺少一条视频的补拍成本。由有权限的人决定是否重新提交。

## 附录 D · 未来接入与上线验证计划

| <img alt="范围" height="24" src="https://img.shields.io/badge/%E8%8C%83%E5%9B%B4-1E3A5F?style=flat-square"> | <img alt="验收计划" height="24" src="https://img.shields.io/badge/%E9%AA%8C%E6%94%B6%E8%AE%A1%E5%88%92-D0D8E3?style=flat-square"> |
| --- | --- |
| 模&#8288;型&#8288;入&#8288;口 | 在模型接收前检测疑似密钥和会话凭据，拦截并要求移除。日志仅记风险类型与脱敏关联号。检测存在误报和漏报，凭据仍须隔离保管。 |
| HTTPS | 将 call_tool 替换为受控网关客户端，只传白名单参数。验证短时凭据、跨品牌拒绝、超时、响应解析、状态码和对象对应关系。 |
| n8n | 定时触发 → 运营输入产品和参数 → 按风险确认 → 固定流程筛选及生成计划 → Agent 分析并拟个性化文案 → 人工审核。异常按节点分流。 |
| 配额 | 用同用户并发请求验证未完成 3 个、60 秒 30 次边界。验证超限请求返回 429、零扣费且无上游调用，成功请求的幂等重放复用原结果。 |
| 异&#8288;步&#8288;投&#8288;递 | 发送前持久化任务 ID。重启时核对服务商凭据和本地状态，结果未知转人工核实，避免盲目重发。 |
| 故&#8288;障&#8288;对&#8288;账 | 以可信原始记录 A 核对补录 B。按项目、达人、邀请 ID 关联，比较状态与时间。逐行标正常、重复、缺失、额外和错配，汇总差异，核对完整后恢复。 |
| 试&#8288;点&#8288;与&#8288;回&#8288;滚 | 5–10 个品牌分批开放。收集耗时、逐行一致率、错误率与人工反馈，压测并发及超时。出现越权、重复发送或状态失真立即暂停，切回原后台，核对在途任务并回归后再开放。正文指标为拟定目标。 |
