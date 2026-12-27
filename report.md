# Agent Bridge 运行报告

原始达人 6 条 → 通过筛选 4 人 → 可送审 1 人

原始按输入行计，筛选和送审按达人 ID 去重。仅 planned 计入可送审。

异常涉及 3 条记录或模块，字段问题 4 个，其他异常 0 个。详见 errors.log。

## 可推进

| 对象标识 | 分类 | 证据 | 建议下一步 |
| --- | --- | --- | --- |
| invitationResults[0] | 可推进 | p02 / c01 / i01 / queued / 发送 未提供 / 修改 2026-12-25T08:00:10+08:00 | 等待投递结果 |
| invitationResults[1] | 可推进 | p02 / c02 / i02 / duplicate / duplicate_email / 发送 未提供 / 修改 未提供 | 核对原记录，避免重复发信 |
| invitationResults[2] | 可推进 | p02 / c03 / i03 / skipped / no_email / 发送 未提供 / 修改 未提供 | 检查跳过原因 |
| invitationResults[3] | 可推进 | p01 / c06 / i04 / failed / drain_budget_exceeded / 发送 未提供 / 修改 未提供 | 需重试，由服务端投递任务在下一轮处理 |
| invitationResults[4] | 可推进 | p01 / c07 / i05 / sent / 发送 2026-12-24T08:11:00+00:00 / 修改 2026-12-24T08:11:30+00:00 | 按服务端记录追踪 |
| creators[0] | 可推进 | c02 / 符合筛选条件 | 核对邀请计划 |
| creators[1] | 可推进 | c01 / 符合筛选条件 | 核对邀请计划 |
| creators[2] | 可推进 | c03 / 符合筛选条件 | 核对邀请计划 |
| creators[5] | 可推进 | c07 / 符合筛选条件 | 核对邀请计划 |
| plan[1] | 可推进 | p01 / c02 / duplicate / duplicate_email | 本行不发起邀请，核对原因 |
| plan[2] | 可推进 | p01 / c03 / skipped / no_email | 本行不发起邀请，核对原因 |
| plan[3] | 可推进 | p01 / c07 / duplicate / already_queued_or_sent | 本行不发起邀请，核对原因 |
| project[0] | 可推进 | p01 / 历史完整 / 预览 4 行 | 仅对符合条件的行送审 |

## 需补信息

| 对象标识 | 分类 | 证据 | 建议下一步 |
| --- | --- | --- | --- |
| creators[3] / R001 | 需补信息 | hasContact / INVALID_TYPE | 修正标明的字段后再核查 |
| creators[4] / R002 | 需补信息 | region / MISSING_FIELD、follower / MISSING_FIELD | 修正标明的字段后再核查 |
| threads[1] / R003 | 需补信息 | negotiationItems / COUNT_MISMATCH | 核对交付项与议价项的数量和引用 |

## 需人确认

| 对象标识 | 分类 | 证据 | 建议下一步 |
| --- | --- | --- | --- |
| plan[0] | 需人确认 | p01 / c01 / planned / eligible | 请人工审核邀请计划 |
| threads[0] | 需人确认 | 线程 t01 / 数量一致 / 交付项 ID 对齐 | 待人工核对报价与交付内容 |

## 越权拒绝

| 对象标识 | 分类 | 证据 | 建议下一步 |
| --- | --- | --- | --- |

## 成本受限

| 对象标识 | 分类 | 证据 | 建议下一步 |
| --- | --- | --- | --- |
