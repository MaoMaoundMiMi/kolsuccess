# Agent Bridge 离线验证

用 Python 3.10+ 标准库读取合成数据，筛选达人、预览邀请计划、核对议价条目并解释历史结果。无需密钥。程序只写本地报告和日志，不发送邀请、不扣费、不修改平台数据。

## 在仓库根目录运行

```powershell
python -B -m unittest discover -s agent_bridge -v
python -B agent_bridge/agent_bridge.py
```

默认读取 agent_bridge/fixtures/fixtures.json，写入 agent_bridge/report.md 和 agent_bridge/errors.log。根目录同名文件为提交时的原样副本，运行时不会自动同步。退出码 0 表示完成处理，仍需核对异常。输入无法读取、JSON 损坏或顶层结构无效时返回 2。测试临时目录位于 agent_bridge 下，每次独立创建并清理。

同一输出目录再次运行会覆盖旧报告与日志。需要留档时指定新目录，例如

```powershell
python -B agent_bridge/agent_bridge.py --fixtures agent_bridge/fixtures/fixtures.json --output-dir "归档/KOLSuccess_美国达人_261227_v1/运行01"
```

下一次可改用 运行02。目录按项目、内容、日期 YYMMDD、版本、状态、负责人排列，省略不适用项。大改用 v2，小改用 v1.1，状态可用初稿、待修改、已确认。

## 为什么 6 名达人里只有 1 名可以送审？

先看报告开头的汇总，再核对明细。

```text
原始达人 6 条 → 通过筛选 4 人 → 可送审 1 人
```

原始数量含异常行。程序会按调用前的条件复核返回名单，隔离不符合条件和无效的记录，按 ID 去重。筛选或计划未完成时，相关指标显示“未完成”。

我先看 `creators` 里有多少人符合筛选条件，再看 `plan` 里有多少行是 `planned`。报告的“可推进”还包括历史记录、跳过原因和项目汇总，直接数这一栏会重复计算。

1. 默认 TikTok、Global、all、pro。样例指定 US、粉丝至少 1000。按 creatorId 升序得到 c01、c02、c03、c07。
2. p01 只有 c01 进入人工审核。其 queued 属于 p02。c02 邮箱重复，c03 无邮箱，c07 在 p01 已发送。邀请工具按输入行数和不同有效邮箱数分别限 1000 和 200，任一超限整批拒绝。
3. c06 的 failed/drain_budget_exceeded 表示本轮投递预算耗尽，需由服务端下一轮重试。t01 数量和交付项 ID 一致，报价仍待人核对。
4. 日志下标从 0 开始。R002 对应同一达人缺两项，故四个字段问题涉及三条记录。可推进栏包含可继续处理的历史和跳过结果，只有 planned 可送审。

## 本地实测摘录

在 PowerShell 中实测主程序和测试，核对了名单、异常原因和测试结果。以下保留生成提交副本时的输出摘录。测试耗时会随运行环境变化。

```text
Ran 30 tests in 0.359s

OK
report.md and errors.log written; 4 error(s)
report.md and errors.log written; 4 error(s)
```

两次默认输出的 SHA256 一致。

- report.md `A50EDC685EA3189C81F85A5D6557FDC9934CA21CB213DD9DB06EA8D823B15903`
- errors.log `8C0711399F158BA2F5BC3CBCB15D0ED4F2BD49C6C8BD26B3A42E75E0C79B4393`

```text
creators[3] INVALID_TYPE field=hasContact ref=R001
creators[4] MISSING_FIELD field=region ref=R002
creators[4] MISSING_FIELD field=follower ref=R002
threads[1] COUNT_MISMATCH field=negotiationItems ref=R003
```

## 接入边界

可替换 `call_tool(tool_name, params)`。本地按 ID 查样例，议价工具仅校验已有条目。真实 HTTPS 网关应注入身份、解析邮箱并授权。401、403、429 和超时通过测试模拟。字段字典、验证范围及后续设计见 [答卷附录](../answer.md)。
