"""Offline Agent Bridge. The CLI reads trusted fixtures and never performs business writes."""
import argparse
from collections import defaultdict
from datetime import datetime
from functools import partial
import json
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
DEFAULT_INPUT = HERE / "fixtures" / "fixtures.json"
CATEGORIES = ("可推进", "需补信息", "需人确认", "越权拒绝", "成本受限")
DEFAULTS = {"platform": "TikTok", "region": "Global", "language": "all", "mode": "pro"}
METRICS = ("follower", "avgViews")
FACETS = ("platform", "region", "language", "skinTone", "gender")
BOUNDS = tuple(key + suffix for key in METRICS for suffix in ("Min", "Max"))
ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,127}")
EMAIL = re.compile(r"[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+")
TIMESTAMP = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)")
HISTORY = {
    "available": "历史完整", "empty": "已查无记录", "missing": "历史字段缺失",
    "not_provided": "来源尚未提供", "unavailable": "历史暂不可用",
    "stale": "历史已过期", "inconsistent": "历史记录冲突",
}
ACTIONS = {
    "queued": "等待投递结果", "sent": "按服务端记录追踪",
    "skipped": "检查跳过原因", "duplicate": "核对原记录，避免重复发信",
    "failed": "原因待核查，请人工复核",
}
REASONS = {
    "skipped": ("no_email", "project_expired"),
    "duplicate": ("duplicate_email", "duplicate_in_request", "already_queued_or_sent"),
    "failed": ("drain_budget_exceeded",),
}
PLAN_REASONS = {
    "planned": ("eligible",), "pending": ("history_unverified",),
    "skipped": REASONS["skipped"], "duplicate": REASONS["duplicate"],
    "failed": ("missing_field", "invalid_id", "unknown_creator"),
}


class ToolError(Exception):
    def __init__(self, status, retry_after=None):
        super().__init__("tool error")
        self.status = status
        self.retry_after = retry_after


class Invalid(ValueError):
    """Problems contain only field names and codes defined by the bridge."""
    def __init__(self, problems):
        super().__init__("invalid fields")
        self.problems = problems


class Limit(ValueError):
    def __init__(self, code, count, maximum):
        super().__init__(code)
        self.code, self.count, self.maximum = code, count, maximum


def valid_id(value):
    return isinstance(value, str) and ID.fullmatch(value) is not None


def display_id(value):
    # Only synthetic short numeric identifiers may be printed verbatim.
    return value if re.fullmatch(r"[cpti][0-9]{1,8}", value) else "标识已隐藏"


def check_fields(row, rules, required=(), *, strict=False):
    """Collect all field problems. Never echo unknown keys or input values."""
    if not isinstance(row, dict):
        return {"record": "INVALID_TYPE"}
    problems = {}
    if strict and row.keys() - rules.keys():
        problems["parameters"] = "FORBIDDEN_FIELD"
    for key, rule in rules.items():
        if key not in row:
            if key in required:
                problems[key] = "MISSING_FIELD"
            continue
        value = row[key]
        if value is None:
            problems[key] = "NULL_VALUE"
        elif isinstance(value, str) and not value.strip():
            problems[key] = "BLANK_VALUE"
        elif rule in (list, bool, int):
            if type(value) is not rule:
                problems[key] = "INVALID_TYPE"
            elif rule is int and value < 0:
                problems[key] = "OUT_OF_RANGE"
        elif not isinstance(value, str):
            problems[key] = "INVALID_TYPE"
        elif isinstance(rule, int):
            if len(value) > rule:
                problems[key] = "INVALID_LENGTH"
        elif rule == "id":
            if len(value) > 128:
                problems[key] = "INVALID_LENGTH"
            elif not valid_id(value):
                problems[key] = "INVALID_FORMAT"
        elif value not in rule:
            problems[key] = "INVALID_CHOICE"
    return problems


def check_creator_id(row, problems, profile):
    if profile == "sample" and "creatorId" not in problems:
        value = row["creatorId"]
        if len(value) != 3:
            problems["creatorId"] = "INVALID_LENGTH"
        elif not re.fullmatch(r"c[0-9]{2}", value):
            problems["creatorId"] = "INVALID_FORMAT"


def check_metadata(row, problems, fields):
    if "dataSource" in row:
        problems.update(check_fields(row, {"dataSource": 64}))
    dates = {}
    for key in fields:
        if key not in row:
            continue
        issue = check_fields(row, {key: 40})
        if issue:
            problems.update(issue)
            continue
        value = row[key]
        try:
            if not TIMESTAMP.fullmatch(value):
                raise ValueError
            dates[key] = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            problems[key] = "INVALID_TIME"
    last = None
    for key, stamp in dates.items():
        if last is not None and stamp < last:
            problems[key] = "TIME_ORDER"
        last = stamp
    return dates


def validate_tool(name, params):
    if name == "screen_creators":
        rules = {key: 64 for key in FACETS}
        rules.update({key: int for key in BOUNDS})
        rules.update(mode=("pro", "keyword"), aiQuery=200)
        required = ("aiQuery",) if isinstance(params, dict) and params.get("mode") == "keyword" else ()
        issues = check_fields(params, rules, required, strict=True)
        if isinstance(params, dict):
            for key in METRICS:
                low, high = key + "Min", key + "Max"
                if low in params and high in params and low not in issues and high not in issues:
                    if params[low] > params[high]:
                        issues[low + "/" + high] = "INVERTED_RANGE"
    elif name == "plan_invite_batch":
        rules = {"projectId": "id", "creatorIds": list}
        issues = check_fields(params, rules, rules, strict=True)
        if "creatorIds" not in issues and isinstance(params, dict):
            ids = params["creatorIds"]
            if len(ids) > 1000:
                raise Limit("input_limit_exceeded", len(ids), 1000)
            if not ids or not all(valid_id(item) for item in ids):
                issues["creatorIds"] = "INVALID_LIST"
    elif name == "draft_negotiation":
        issues = check_fields(params, {"threadId": "id", "guidance": 2000}, ("threadId",), strict=True)
    else:
        raise Invalid({"tool": "UNKNOWN_TOOL"})
    if issues:
        raise Invalid(issues)


def creator_issues(row, criteria, profile):
    required = {"creatorId", "hasContact", "platform"}
    wildcards = {"region": "Global", "language": "all"}
    for key in FACETS:
        if key in criteria and criteria[key] != wildcards.get(key):
            required.add(key)
    for key in METRICS:
        if key + "Min" in criteria or key + "Max" in criteria:
            required.add(key)
    if criteria.get("mode") == "keyword":
        required.add("name")
    rules = {key: 64 for key in FACETS}
    rules.update(creatorId="id", name=200, follower=int, avgViews=int, hasContact=bool)
    issues = check_fields(row, rules, required)
    check_creator_id(row, issues, profile)
    check_metadata(row, issues, ("createdAt", "updatedAt", "collectedAt"))
    return issues


def filter_creators(creators, criteria):
    validate_tool("screen_creators", criteria)
    options = DEFAULTS | criteria

    def matches(row):
        if not isinstance(row, dict) or row.get("hasContact") is not True:
            return False
        if creator_issues(row, options, "generic"):
            return False
        for key in FACETS:
            if key not in options:
                continue
            if (key == "region" and options[key] == "Global") or (key == "language" and options[key] == "all"):
                continue
            if row[key] != options[key]:
                return False
        for key in METRICS:
            if key + "Min" in options and row[key] < options[key + "Min"]:
                return False
            if key + "Max" in options and row[key] > options[key + "Max"]:
                return False
        return options["mode"] != "keyword" or options["aiQuery"].strip().casefold() in row["name"].casefold()

    return sorted((row for row in creators if matches(row)), key=lambda row: row["creatorId"])


def plan_invite_batch(creators, project):
    """Trusted records only. A provisional row is never eligible for approval."""
    if len(creators) > 1000:
        raise Limit("input_limit_exceeded", len(creators), 1000)
    seen_ids, seen_emails, valid_emails = set(), set(), set()
    blocked = set(project.get("queuedOrSentCreatorIds", []))
    uncertain = set(project.get("uncertainIds", []))
    history = project.get("historyStatus", "available" if "queuedOrSentCreatorIds" in project else "missing")
    rows = []
    for creator in creators:
        creator_id = creator.get("creatorId") if isinstance(creator, dict) else None
        if not valid_id(creator_id):
            reason = "missing_field" if creator_id is None else "invalid_id"
            rows.append({"status": "failed", "reason": reason})
            continue
        if creator_id in seen_ids:
            status, reason = "duplicate", "duplicate_in_request"
        else:
            seen_ids.add(creator_id)
            email = creator.get("resolvedEmail")
            email = email.strip().casefold() if isinstance(email, str) else ""
            if EMAIL.fullmatch(email):
                valid_emails.add(email)
            if project["expired"]:
                status, reason = "skipped", "project_expired"
            elif not EMAIL.fullmatch(email):
                status, reason = "skipped", "no_email"
            elif creator_id in blocked:
                status, reason = "duplicate", "already_queued_or_sent"
            elif email in seen_emails:
                status, reason = "duplicate", "duplicate_email"
            else:
                seen_emails.add(email)
                if history not in ("available", "empty") or creator_id in uncertain:
                    status, reason = "pending", "history_unverified"
                else:
                    status, reason = "planned", "eligible"
        rows.append({"creatorId": creator_id, "status": status, "reason": reason})
    if len(valid_emails) > 200:
        raise Limit("batch_limit_exceeded", len(valid_emails), 200)
    return rows


def negotiation_issues(items, deliverables):
    problems = {}
    lists = {"negotiationItems": items, "deliverables": deliverables}
    id_sets = {}
    for key, values in lists.items():
        if not isinstance(values, list) or not all(isinstance(item, dict) for item in values):
            problems[key] = "INVALID_TYPE"
    if problems:
        return problems
    if len(items) != len(deliverables):
        problems["negotiationItems"] = "COUNT_MISMATCH"
    if any("deliverableId" in item for values in lists.values() for item in values):
        for key, values in lists.items():
            ids = [item.get("deliverableId") for item in values]
            if not all(valid_id(value) for value in ids):
                problems[key + ".deliverableId"] = "INVALID_OR_MISSING_ID"
            elif len(set(ids)) != len(ids):
                problems[key + ".deliverableId"] = "DUPLICATE_ID"
            else:
                id_sets[key] = set(ids)
        if len(id_sets) == 2 and id_sets["negotiationItems"] != id_sets["deliverables"]:
            problems["negotiationItems.deliverableId"] = "ID_MISMATCH"
    return problems


def check_negotiation_items(items, deliverables):
    return not negotiation_issues(items, deliverables)


def call_tool(tool_name, params, *, source=None):
    """Local adapter. HTTPS replacement sends only the validated public parameters."""
    validate_tool(tool_name, params)
    if source is None:
        source = Workflow(json.loads(DEFAULT_INPUT.read_text(encoding="utf-8-sig")))
    if source.profile not in ("sample", "generic"):
        raise Invalid({"idProfile": "INVALID_CHOICE"})
    if tool_name == "screen_creators":
        return [row["creatorId"] for row in filter_creators(source.creators.values(), params)]
    if tool_name == "plan_invite_batch":
        if source.profile == "sample" and any(not re.fullmatch(r"c[0-9]{2}", key) for key in params["creatorIds"]):
            raise Invalid({"creatorIds": "INVALID_FORMAT"})
        if not source.project or params["projectId"] != source.project["projectId"]:
            raise ToolError(403)
        rows = [source.creators.get(key, {"creatorId": key}) for key in params["creatorIds"]]
        results = plan_invite_batch(rows, source.project)
        for result in results:
            if result["creatorId"] not in source.creators:
                result.update(status="failed", reason="unknown_creator")
        return results
    thread = source.threads.get(params["threadId"])
    if thread is None:
        raise ToolError(403)
    return check_negotiation_items(thread["negotiationItems"], thread["deliverables"])


class ReportGroups(defaultdict):
    """Keep counts independent of wording and category membership."""
    def __init__(self, creators):
        super().__init__(list)
        self.raw = len(creators) if isinstance(creators, list) else None
        self.screened = self.ready = None

    def summary(self):
        def count(value, unit="人"):
            return "未完成" if value is None else f"{value} {unit}"
        return (f"原始达人 {count(self.raw, '条')} → 通过筛选 {count(self.screened)}"
                f" → 可送审 {count(self.ready)}")


class Workflow:
    """Keep private fixture records, diagnostic labels and results local to one run."""

    def __init__(self, data):
        self.groups = ReportGroups(data.get("creators"))
        self.errors = []
        self.refs = {}
        self.creators = {}
        self.threads = {}
        self.labels = {}
        self.criteria = data.get("criteria", {})
        self.profile = data.get("idProfile", "generic")
        if self.profile not in ("sample", "generic"):
            self.reject("fixtures", {"idProfile": "INVALID_CHOICE"})
        self.project = self.read_project(data)
        self.read_history(data)
        self.read_creators(data)
        self.read_threads(data)

    def add(self, category, label, evidence, action):
        self.groups[category].append((label, evidence, action))

    def log(self, label, code):
        # Per-run row handles are shared by report and log, without printing raw IDs.
        ref = self.refs.setdefault(label, f"R{len(self.refs) + 1:03d}")
        self.errors.append(f"{label} {code} ref={ref}")

    def reject(self, label, problems, *, action="修正标明的字段后再核查", evidence=""):
        forbidden = any(code in ("UNKNOWN_TOOL", "FORBIDDEN_FIELD") for code in problems.values())
        category = "越权拒绝" if forbidden else "需补信息"
        details = []
        for field, code in problems.items():
            self.log(label, f"{code} field={field}")
            details.append(f"{field} / {code}")
        self.add(category, label, evidence + "、".join(details), action)

    def records(self, data, section):
        issues = check_fields(data, {section: list}, (section,))
        if issues:
            self.reject(section, issues)
            return
        for index, record in enumerate(data[section]):
            label = f"{section}[{index}]"
            if not isinstance(record, dict):
                self.reject(label, {"record": "INVALID_TYPE"})
                continue
            yield label, record

    def read_project(self, data):
        project = data.get("project")
        if not isinstance(project, dict):
            self.reject("project[0]", {"project": "INVALID_TYPE" if "project" in data else "MISSING_FIELD"})
            return None
        rules = {"projectId": "id", "projectName": 200, "expired": bool,
                 "historyStatus": HISTORY, "queuedOrSentCreatorIds": list}
        issues = check_fields(project, rules, ("projectId", "expired"))
        check_metadata(project, issues, ("createdAt", "updatedAt"))
        if "queuedOrSentCreatorIds" not in issues:
            for key in project.get("queuedOrSentCreatorIds", []):
                if not valid_id(key) or (self.profile == "sample" and not re.fullmatch(r"c[0-9]{2}", key)):
                    issues["queuedOrSentCreatorIds"] = "INVALID_ID"
        if issues:
            self.reject("project[0]", issues)
            return None
        return project.copy()

    def read_history(self, data):
        project = self.project or {}
        project_id = project.get("projectId")
        blocked = set(project.get("queuedOrSentCreatorIds", []))
        uncertain = set()
        history = project.get("historyStatus", "missing")
        results = data.get("invitationResults")
        if not isinstance(results, list):
            history = "missing"
        has_records = bool(blocked)
        known = {}
        for label, row in self.records(data, "invitationResults"):
            rules = {"creatorId": "id", "projectId": "id", "invitationId": "id", "status": ACTIONS}
            issues = check_fields(row, rules, ("creatorId", "projectId", "status"))
            check_creator_id(row, issues, self.profile)
            dates = check_metadata(row, issues, ("createdAt", "queuedAt", "sentAt", "updatedAt"))
            state = row.get("status")
            reason = row.get("reason")
            if "reason" in row and ("status" in issues or reason not in REASONS.get(state, ())):
                issues["reason"] = "UNKNOWN_REASON"
            if state in ("skipped", "duplicate") and "reason" not in row:
                issues["reason"] = "MISSING_FIELD"
            if "sentAt" in dates and state != "sent":
                issues["sentAt"] = "STATUS_CONFLICT"
            if "queuedAt" in dates and state in ("duplicate", "skipped"):
                issues["queuedAt"] = "STATUS_CONFLICT"
            cid = row.get("creatorId")
            pid = row.get("projectId")
            iid = row.get("invitationId")
            if valid_id(iid):
                signature = (pid, cid, state, reason, dates)
                if iid in known and known[iid] != signature:
                    issues["invitationId"] = "CONFLICTING_RECORD"
                    if known[iid][0] == project_id or pid == project_id:
                        history = "inconsistent"
                known[iid] = signature

            # A known send remains a duplicate even if its timestamp is missing or inconsistent.
            if pid == project_id or "projectId" in issues:
                if "creatorId" in issues:
                    history = "inconsistent"
                elif "projectId" in issues:
                    uncertain.add(cid)
                else:
                    has_records = True
                    if state in ("queued", "sent"):
                        blocked.add(cid)
                    if issues or state == "failed":
                        uncertain.add(cid)
            if issues:
                safe_state = state + " / " if "status" not in issues else ""
                self.reject(label, issues, evidence=safe_state, action="原因待核查，请核实归属、状态或时间")
                continue

            identity = f"{display_id(pid)} / {display_id(cid)}"
            if iid:
                identity += " / " + display_id(iid)
            evidence = f"{identity} / {state}"
            if reason:
                evidence += f" / {reason}"
            for key, title in (("sentAt", "发送"), ("updatedAt", "修改")):
                stamp = dates[key].isoformat() if key in dates else "未提供"
                evidence += f" / {title} {stamp}"
            if reason == "drain_budget_exceeded":
                self.add("可推进", label, evidence, "需重试，由服务端投递任务在下一轮处理")
            elif state == "failed":
                self.add("需补信息", label, evidence, ACTIONS[state])
            else:
                self.add("可推进", label, evidence, ACTIONS[state])

        if isinstance(results, list) and any(not isinstance(row, dict) for row in results):
            history = "inconsistent"
        if history == "empty" and has_records:
            history = "inconsistent"
        if history == "available" and not has_records:
            history = "inconsistent"
        if history not in ("available", "empty") and self.project:
            self.reject("project[0]", {"historyStatus": "HISTORY_" + history.upper()},
                        evidence=HISTORY[history] + " / ", action="仅可预览，先核实历史")
        project.update(historyStatus=history, queuedOrSentCreatorIds=blocked, uncertainIds=uncertain)

    def read_creators(self, data):
        try:
            validate_tool("screen_creators", self.criteria)
        except Invalid as exc:
            self.reject("criteria", exc.problems)
            self.criteria = None
        for label, row in self.records(data, "creators"):
            issues = creator_issues(row, self.criteria or {}, self.profile)
            if "resolvedEmail" in row:
                email = row["resolvedEmail"]
                if not isinstance(email, str) or not EMAIL.fullmatch(email.strip()):
                    issues["resolvedEmail"] = "INVALID_EMAIL"
            if issues:
                if set(issues) != {"resolvedEmail"}:
                    self.reject(label, issues)
                    continue
                self.reject(label, issues, action="核查资料，本行按 no_email 跳过")
            key = row["creatorId"]
            if key in self.creators:
                self.add("可推进", label, display_id(key) + " / duplicate / duplicate_in_request", "复核首次出现的达人")
                continue
            self.creators[key] = row
            self.labels[("creator", key)] = label

    def read_threads(self, data):
        rules = {"threadId": "id", "negotiationItems": list, "deliverables": list}
        for label, row in self.records(data, "threads"):
            issues = check_fields(row, rules, rules)
            check_metadata(row, issues, ("createdAt", "updatedAt"))
            if "threadId" not in issues and row["threadId"] in self.threads:
                issues["threadId"] = "DUPLICATE_ID"
            if "negotiationItems" not in issues and "deliverables" not in issues:
                issues.update(negotiation_issues(row["negotiationItems"], row["deliverables"]))
            if issues:
                self.reject(label, issues, action="核对交付项与议价项的数量和引用")
                continue
            self.threads[row["threadId"]] = row
            self.labels[("thread", row["threadId"])] = label

    def invoke(self, label, tool, name, params):
        try:
            validate_tool(name, params)
            value = tool(name, params)
            if value is None:
                raise ValueError("empty response")
            return value
        except ToolError as exc:
            code = exc.status if type(exc.status) is int and 100 <= exc.status <= 599 else 0
            self.log(label, f"HTTP_{code}")
            if code == 429:
                action = "按 Retry-After 退避后重试"
                if type(exc.retry_after) is int and 0 <= exc.retry_after <= 999999999:
                    action += f"（{exc.retry_after} 秒）"
                self.add("成本受限", label, "HTTP 429", action)
            elif code in (401, 403):
                action = "重新登录后再继续" if code == 401 else "核查品牌权限和项目归属"
                self.add("越权拒绝", label, f"HTTP {code}", action)
            else:
                self.add("需补信息", label, "工具调用失败", "人工核查服务状态")
        except Limit as exc:
            is_input = exc.code == "input_limit_exceeded"
            code = "INPUT_LIMIT_EXCEEDED" if is_input else "BATCH_LIMIT_EXCEEDED"
            unit = "输入行数" if is_input else "不同有效邮箱数"
            self.log(label, code)
            self.add("需补信息", label, f"{unit} {exc.count}，上限 {exc.maximum}", "整批拒绝，请拆批再审核")
        except Invalid as exc:
            self.reject(label, exc.problems, action="核对工具与参数，外发请先生成计划并人工确认")
        except (json.JSONDecodeError, UnicodeError):
            self.reject(label, {"response": "JSON_PARSE_ERROR"})
        except TimeoutError:
            self.reject(label, {"response": "TOOL_TIMEOUT"}, action="核查调用状态后再重试")
        except KeyError:
            self.reject(label, {"response": "MISSING_FIELD"})
        except (OSError, TypeError, ValueError, AttributeError):
            self.reject(label, {"response": "INVALID_RESPONSE"})
        return None

    def run(self, tool):
        if self.groups.raw is not None and self.criteria is not None and self.profile in ("generic", "sample"):
            selected = self.invoke("screen", tool, "screen_creators", self.criteria.copy())
            if selected is not None:
                self.screen_results(selected, tool)
        for key, thread in self.threads.items():
            label = self.labels[("thread", key)]
            aligned = self.invoke(label, tool, "draft_negotiation", {"threadId": key})
            if aligned is True:
                evidence = f"线程 {display_id(key)} / 数量一致"
                if thread["deliverables"] and "deliverableId" in thread["deliverables"][0]:
                    evidence += " / 交付项 ID 对齐"
                self.add("需人确认", label, evidence, "待人工核对报价与交付内容")
            elif aligned is not None:
                self.reject(label, {"negotiationItems": "ALIGNMENT_FAILED"})
        return self.groups, self.errors

    def screen_results(self, selected, tool):
        if not isinstance(selected, list):
            self.reject("screen", {"response": "INVALID_RESPONSE"})
            return
        eligible = {row["creatorId"] for row in filter_creators(self.creators.values(), self.criteria)}
        matches = set()
        for index, key in enumerate(selected):
            label = f"screen[{index}]"
            if not valid_id(key) or key not in self.creators:
                self.reject(label, {"creatorId": "INVALID_RESPONSE"})
            elif key in matches:
                self.reject(label, {"creatorId": "DUPLICATE_ID"}, action="已保留首次有效结果")
            elif key not in eligible:
                self.reject(label, {"creatorId": "SCREEN_CRITERIA_MISMATCH"},
                            evidence=self.labels[("creator", key)] + " / ",
                            action="工具结果与原筛选条件不符，已隔离，请核对来源")
            else:
                matches.add(key)
        selected = sorted(matches)
        self.groups.screened = len(selected)
        if not selected:
            self.groups.ready = 0
        for key in self.creators:
            label = self.labels[("creator", key)]
            if key in matches:
                self.add("可推进", label, display_id(key) + " / 符合筛选条件", "核对邀请计划")
            else:
                self.add("可推进", label, display_id(key) + " / 未入选", "本次排除")
        if not self.project or not selected:
            return
        pid = self.project["projectId"]
        rows = self.invoke("project[0]", tool, "plan_invite_batch", {"projectId": pid, "creatorIds": selected.copy()})
        if rows is None:
            return
        if not isinstance(rows, list) or len(rows) != len(selected):
            self.reject("project[0]", {"response": "ROW_COUNT_MISMATCH"})
            return
        self.groups.ready = 0
        for index, (key, row) in enumerate(zip(selected, rows)):
            label = f"plan[{index}]"
            if not isinstance(row, dict) or row.get("creatorId") != key:
                self.reject(label, {"creatorId": "ID_MISMATCH"})
                continue
            status, reason = row.get("status"), row.get("reason")
            if not isinstance(status, str) or reason not in PLAN_REASONS.get(status, ()):
                self.reject(label, {"response": "INVALID_RESPONSE"})
                continue
            evidence = f"{display_id(pid)} / {display_id(key)} / {status} / {reason}"
            if status == "planned":
                self.groups.ready += 1
                self.add("需人确认", label, evidence, "请人工审核邀请计划")
            elif status in ("pending", "failed"):
                self.add("需补信息", label, evidence, "仅预览，先核对历史归属和达人资料")
            else:
                self.add("可推进", label, evidence, "本行不发起邀请，核对原因")
        state = self.project["historyStatus"]
        summary = f"{display_id(pid)} / {HISTORY[state]} / 预览 {len(rows)} 行"
        if state in ("available", "empty"):
            self.add("可推进", "project[0]", summary, "仅对符合条件的行送审")


def run_workflow(data, tool=None):
    source = Workflow(data)
    if tool is None:
        tool = partial(call_tool, source=source)
    return source.run(tool)


def render_report(groups, errors=()):
    lines = ["# Agent Bridge 运行报告", ""]
    if isinstance(groups, ReportGroups):
        lines.extend([groups.summary(), "", "原始按输入行计，筛选和送审按达人 ID 去重。仅 planned 计入可送审。", ""])
    refs = {}
    if errors:
        for line in errors:
            if " ref=" in line:
                refs[line.split()[0]] = line.rsplit(" ref=", 1)[1]
        affected = {line.split()[0] for line in errors}
        fields = sum(" field=" in line for line in errors)
        lines.extend([f"异常涉及 {len(affected)} 条记录或模块，字段问题 {fields} 个，"
                      f"其他异常 {len(errors) - fields} 个。详见 errors.log。", ""])
    # Keep each Chinese heading together on narrow Markdown tables.
    headings = ("对象标识", "分类", "证据", "建议下一步")
    header = "| " + " | ".join("&#8288;".join(title) for title in headings) + " |"
    for category in CATEGORIES:
        lines.extend([f"## {category}", "", header,
                      "| --- | --- | --- | --- |"])
        for label, evidence, action in groups.get(category, []):
            if label in refs:
                label += " / " + refs[label]
            cells = (label, category, evidence, action)
            escaped = [cell.replace("\n", " ").replace("\r", " ").replace("|", "\\|")
                       for cell in cells]
            lines.append("| " + " | ".join(escaped) + " |")
        lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixtures", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", type=Path, default=HERE)
    args = parser.parse_args()
    outputs = [args.output_dir / name for name in ("report.md", "errors.log")]
    if any(path.resolve() == args.fixtures.resolve() for path in outputs):
        parser.error("output would overwrite fixtures")
    try:
        data = json.loads(args.fixtures.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict):
            raise ValueError
    except (json.JSONDecodeError, UnicodeError):
        code = "JSON_PARSE_ERROR"
    except (OSError, ValueError):
        code = "INVALID_INPUT"
    else:
        code = None
    if code:
        groups = {"需补信息": [("fixtures", code, "输入文件不可用，请检查路径、编码和 JSON 结构")]}
        errors = [f"fixtures {code}"]
    else:
        groups, errors = run_workflow(data)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    outputs[0].write_text(render_report(groups, errors), encoding="utf-8", newline="\n")
    log = "".join(line + "\n" for line in errors)
    outputs[1].write_text(log, encoding="utf-8", newline="\n")
    print(f"report.md and errors.log written; {len(errors)} error(s)")
    return 2 if code else 0


if __name__ == "__main__":
    raise SystemExit(main())
