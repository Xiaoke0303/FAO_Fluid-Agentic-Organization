#!/usr/bin/env python3
# scripts/correction-ledger.py
# FAO Correction Ledger — 通用错误事件登记与纠错闭环状态机
#
# 职责（框架对应：framework/continuity/CORRECTION-WRITEBACK.md）：
#   登记错误事件、校验状态转换、保存证据引用、管理多节点加载/验证、
#   执行关闭条件。结构校验由本组件保证；证据内容真实性与节点自报身份
#   不由本组件保证（见 --help 信任边界）。
#
# 性质：通用工程组件，与具体节点/通道解耦。零第三方依赖（Python3 标准库）。
#
# 信任边界（诚实声明）：
#   - who/by 字段为调用方自报身份，本组件不做认证；
#   - evidence 为引用（路径/URL/行号），本组件不验证引用目标内容；
#   - node-verify 的 verified 声明是节点自证，人类审核仍按
#     RUNTIME-CONFORMANCE-PROTOCOL L4/L5 要求执行；
#   - 本组件不执行行为约束（如不猜测指令、2 次熔断），那些由
#     FAILURE-PROTOCOL / 节点注入层执行；本组件只记录其状态证据。
#
# 退出码：0 成功；1 参数/校验错误；2 状态/关闭条件冲突；3 数据或 IO 错误。

import argparse
import datetime
import fcntl
import hashlib
import json
import os
import re
import sys
import tempfile

LEDGER_DIR = ".fao-corrections"
LEDGER_FILE = "ledger.json"
MAX_SUMMARY = 200
SCHEMA_VERSION = 1

# 合法状态转换表：(from, to) -> 所需条件（在代码中逐项校验）
STATES = [
    "registered", "evaluating", "pending_fix", "pending_load",
    "pending_verify", "blocked", "closed",
]

TRANSITIONS = {
    ("registered", "evaluating"),
    ("pending_fix", "pending_load"),
    ("pending_load", "pending_verify"),
    ("blocked", "evaluating"),
}


def utcnow():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fail(code, msg):
    print(f"[ledger-error] {msg}", file=sys.stderr)
    sys.exit(code)


class Ledger:
    """单文件 ledger，flock 保护，tmp+replace 原子写。"""

    def __init__(self, ledger_path):
        self.ledger_path = ledger_path
        try:
            os.makedirs(os.path.dirname(ledger_path) or ".", exist_ok=True)
        except OSError as e:
            fail(3, f"ledger 目录初始化失败：{e}。登记未生效，不产生假完成。")

    def _load(self, fh):
        content = fh.read().strip()
        if not content:
            return {"schema": SCHEMA_VERSION, "seq": 0, "events": []}
        try:
            data = json.loads(content)
        except json.JSONDecodeError:
            fail(3, f"ledger 数据损坏（JSON 解析失败）：{self.ledger_path}。不自动修复，请人工核对。")
        if not isinstance(data, dict) or "events" not in data:
            fail(3, "ledger 结构非法：缺少 events 字段。")
        return data

    def mutate(self, fn):
        """在排他锁内执行 读-改-写。锁用独立 .lock 文件（其路径不被 replace 替换）；
        数据在锁内按路径重新读取，避免 os.replace 换 inode 后读到旧文件（并发丢记录）。
        fn(data) 返回 None 表示无变更。"""
        lock_path = self.ledger_path + ".lock"
        try:
            with open(lock_path, "a") as lock_fh:
                fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
                if os.path.exists(self.ledger_path):
                    with open(self.ledger_path) as df:
                        data = self._load(df)
                else:
                    data = {"schema": SCHEMA_VERSION, "seq": 0, "events": []}
                result = fn(data)
                if result is None:
                    fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)
                    return None
                fd, tmp_path = tempfile.mkstemp(dir=os.path.dirname(self.ledger_path) or ".", suffix=".tmp")
                try:
                    with os.fdopen(fd, "w") as tmp:
                        json.dump(data, tmp, ensure_ascii=False, indent=1)
                        tmp.flush()
                        os.fsync(tmp.fileno())
                    os.replace(tmp_path, self.ledger_path)
                except BaseException:
                    try:
                        os.unlink(tmp_path)
                    except OSError:
                        pass
                    raise
                fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)
                return result
        except SystemExit:
            raise
        except PermissionError as e:
            fail(3, f"写入失败（权限）：{e}。登记未生效，不产生假完成。")
        except OSError as e:
            fail(3, f"IO 错误：{e}。登记未生效，不产生假完成。")

    def read(self):
        if not os.path.exists(self.ledger_path):
            return {"schema": SCHEMA_VERSION, "seq": 0, "events": []}
        with open(self.ledger_path) as fh:
            fcntl.flock(fh.fileno(), fcntl.LOCK_SH)
            data = self._load(fh)
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
            return data


def get_event(data, event_id):
    for ev in data["events"]:
        if ev["id"] == event_id:
            return ev
    fail(1, f"事件不存在：{event_id}")


def check_transition(ev, to_state):
    frm = ev["state"]
    if frm == to_state:
        fail(2, f"事件已处于 {to_state}，无需转换。")
    if (frm, to_state) in TRANSITIONS:
        return
    if to_state == "blocked" and frm != "closed":
        return
    fail(2, f"非法状态转换：{frm} -> {to_state}（合法路径见 TRANSITIONS）。")


def push_history(ev, to_state, by, reason):
    ev["history"].append({"at": utcnow(), "from": ev["state"], "to": to_state, "by": by, "reason": reason})
    ev["state"] = to_state


def fingerprint_of(kind, summary):
    norm = re.sub(r"\s+", " ", summary.strip().lower())
    return hashlib.sha256(f"{kind}|{norm}".encode()).hexdigest()[:16]


def cmd_register(args, ledger):
    if len(args.summary) > MAX_SUMMARY:
        fail(1, f"summary 超过 {MAX_SUMMARY} 字符上限（存摘要，不存原文）。")
    if not args.evidence:
        fail(1, "register 至少需要一条 --evidence 引用。")

    fp = args.fingerprint or fingerprint_of(args.kind, args.summary)

    def mut(data):
        for ev in data["events"]:
            if ev["fingerprint"] == fp and ev["state"] != "closed":
                ev["occurrences"] = ev.get("occurrences", 1) + 1
                ev["history"].append({"at": utcnow(), "from": ev["state"], "to": ev["state"],
                                      "by": args.by, "reason": f"重复发生，关联计数 → {ev['occurrences']}"})
                return ("linked", ev)
        data["seq"] += 1
        event_id = f"COR-{data['seq']:04d}"
        prior = [ev["id"] for ev in data["events"] if ev["fingerprint"] == fp]
        data["events"].append({
            "id": event_id, "registered_at": utcnow(), "node": args.node,
            "kind": args.kind, "summary": args.summary,
            "evidence": args.evidence, "fingerprint": fp,
            "occurrences": 1, "links": prior,
            "state": "registered",
            "history": [{"at": utcnow(), "from": None, "to": "registered", "by": args.by, "reason": "登记"}],
            "evaluation": {}, "fix": {}, "nodes": {},
            "closed_at": None, "closed_by": None,
        })
        return ("created", data["events"][-1])

    result = ledger.mutate(mut)
    status, ev = result
    if status == "linked":
        print(f"{ev['id']} linked occurrences={ev['occurrences']}")
    else:
        print(ev["id"])


def cmd_evaluate(args, ledger):
    def mut(data):
        ev = get_event(data, args.id)
        check_transition(ev, "evaluating")
        if not args.root_cause:
            fail(1, "evaluate 必须提供 --root-cause。")
        ev["evaluation"] = {
            "root_cause": args.root_cause,
            "uncertainties": args.uncertainty or [],
            "decision": args.decision,
            "decision_reason": args.reason or "",
            "scope": args.scope or "",
            "responsible": args.responsible or "",
        }
        push_history(ev, "evaluating", args.by, "评估完成，决策=" + args.decision)
        if args.decision == "fix":
            if not args.nodes:
                fail(1, "decision=fix 必须声明适用节点 --nodes（至少一个）。")
            for n in args.nodes:
                ev["nodes"][n] = {"loaded": False, "loaded_at": None, "loaded_evidence": None,
                                  "verified": False, "verified_at": None, "verified_evidence": None,
                                  "verify_result": None, "verified_by": None,
                                  "human_review": "none", "human_review_by": None,
                                  "human_review_evidence": None, "human_reviewed_at": None}
            ev["state"] = "pending_fix"
            ev["history"].append({"at": utcnow(), "from": "evaluating", "to": "pending_fix",
                                  "by": args.by, "reason": "决策=结构修正，待修正保存"})
        else:  # no-fix
            if not args.reason:
                fail(1, "decision=no-fix 必须提供 --reason（评估理由）。")
            if not args.confirm_by:
                fail(1, "decision=no-fix 必须由人工确认 --confirm-by（程序不自动批准无修正结案）。")
            ev["evaluation"]["no_fix_reason"] = args.reason
            ev["evaluation"]["confirmed_by"] = args.confirm_by
            ev["state"] = "closed"
            ev["closed_at"] = utcnow()
            ev["closed_by"] = args.confirm_by
            ev["history"].append({"at": utcnow(), "from": "evaluating", "to": "closed",
                                  "by": args.confirm_by, "reason": "评估无需结构修正，人工确认结案"})
        return ev

    ledger.mutate(mut)
    print(f"{args.id} evaluated decision={args.decision}")


def cmd_fix(args, ledger):
    def mut(data):
        ev = get_event(data, args.id)
        check_transition(ev, "pending_load")
        if not args.ref:
            fail(1, "fix 必须提供 --ref（修正版本或可核查标识，如 commit SHA / 文件路径）。")
        if ev.get("fix", {}).get("ref"):
            fail(2, "fix.ref 已存在且不可变更：旧加载/验证记录与旧版本绑定。修正版本变化须按新事件关联（register --fingerprint 复用指纹），不得覆盖。")
        ev["fix"] = {"ref": args.ref, "applied_at": utcnow(), "by": args.by}
        push_history(ev, "pending_load", args.by, f"修正已保存 ref={args.ref}")
        return ev

    ledger.mutate(mut)
    print(f"{args.id} fix_saved ref={args.ref}")


def cmd_add_node(args, ledger):
    """扩大适用范围：新增适用节点。新节点 loaded/verified 从 false 起算；
    若在 pending_verify 态加入，状态回落 pending_load，强制重新走加载+验证+审核。"""
    def mut(data):
        ev = get_event(data, args.id)
        if ev["state"] == "closed":
            fail(2, "已关闭事件不能追加节点（新适用范围 = 新事件或先 resume 再评估）。")
        if args.node in ev["nodes"]:
            fail(1, f"节点 {args.node} 已在适用列表。")
        ev["nodes"][args.node] = {"loaded": False, "loaded_at": None, "loaded_evidence": None,
                                  "verified": False, "verified_at": None, "verified_evidence": None,
                                  "verify_result": None, "verified_by": None,
                                  "human_review": "none", "human_review_by": None,
                                  "human_review_evidence": None, "human_reviewed_at": None}
        if ev["state"] == "pending_verify":
            ev["state"] = "pending_load"
            ev["history"].append({"at": utcnow(), "from": "pending_verify", "to": "pending_load",
                                  "by": args.by, "reason": f"新增适用节点 {args.node}，状态回落，须重新检查该节点加载/验证/审核"})
        else:
            ev["history"].append({"at": utcnow(), "from": ev["state"], "to": ev["state"],
                                  "by": args.by, "reason": f"新增适用节点 {args.node}（自 pending_fix/pending_load 起算）"})
        return ev

    ledger.mutate(mut)
    print(f"{args.id} node_added={args.node}")


def cmd_node_load(args, ledger):
    def mut(data):
        ev = get_event(data, args.id)
        st = ev["state"]
        if st not in ("pending_load", "pending_verify", "blocked"):
            fail(2, f"当前状态 {st} 不允许登记节点加载（应为 pending_load）。")
        if args.node not in ev["nodes"]:
            fail(1, f"节点 {args.node} 不在适用节点列表。")
        ev["nodes"][args.node].update({"loaded": True, "loaded_at": utcnow(),
                                       "loaded_evidence": args.evidence, "loaded_by": args.by})
        if all(n["loaded"] for n in ev["nodes"].values()) and st == "pending_load":
            ev["state"] = "pending_verify"
            ev["history"].append({"at": utcnow(), "from": "pending_load", "to": "pending_verify",
                                  "by": args.by, "reason": "全部适用节点已登记加载"})
        return ev

    ledger.mutate(mut)
    print(f"{args.id} node={args.node} loaded")


def cmd_node_verify(args, ledger):
    def mut(data):
        ev = get_event(data, args.id)
        st = ev["state"]
        if st != "pending_verify":
            fail(2, f"当前状态 {st} 不允许行为验证登记（应为 pending_verify）。")
        if args.node not in ev["nodes"]:
            fail(1, f"节点 {args.node} 不在适用节点列表。")
        if not ev["nodes"][args.node]["loaded"]:
            fail(2, f"节点 {args.node} 未登记加载，不能登记验证。")
        n = ev["nodes"][args.node]
        n.update({"verified": args.result == "pass", "verified_at": utcnow(),
                  "verified_evidence": args.evidence, "verify_result": args.result,
                  "verified_by": args.by,
                  "human_review": "none", "human_review_by": None,
                  "human_review_evidence": None, "human_reviewed_at": None})
        if args.result == "fail":
            ev["state"] = "blocked"
            ev["history"].append({"at": utcnow(), "from": "pending_verify", "to": "blocked",
                                  "by": args.by, "reason": f"节点 {args.node} 行为验证失败（自证）"})
        return ev

    ledger.mutate(mut)
    print(f"{args.id} node={args.node} verify={args.result}")


def cmd_node_review(args, ledger):
    """人工审核：独立于节点自报验证的强制关闭条件。
    节点自报 verified=pass 只说明节点声称行为正确；人工审核通过才可关闭。
    身份字段自报、无认证（见脚本头信任边界）——本命令要求 --by 为人工审核者标识。"""
    def mut(data):
        ev = get_event(data, args.id)
        st = ev["state"]
        if st != "pending_verify":
            fail(2, f"当前状态 {st} 不允许人工审核登记（应为 pending_verify）。")
        if args.node not in ev["nodes"]:
            fail(1, f"节点 {args.node} 不在适用节点列表。")
        n = ev["nodes"][args.node]
        if not n["verified"]:
            fail(2, f"节点 {args.node} 尚无节点自报验证，人工审核无对象。")
        n.update({"human_review": args.result, "human_review_by": args.by,
                  "human_review_evidence": args.evidence, "human_reviewed_at": utcnow()})
        if args.result == "fail":
            ev["state"] = "blocked"
            ev["history"].append({"at": utcnow(), "from": "pending_verify", "to": "blocked",
                                  "by": args.by, "reason": f"节点 {args.node} 人工审核未通过"})
        return ev

    ledger.mutate(mut)
    print(f"{args.id} node={args.node} human_review={args.result}")


def cmd_close(args, ledger):
    def mut(data):
        ev = get_event(data, args.id)
        if ev["state"] == "closed":
            fail(2, f"{args.id} 已关闭，不得重复关闭。")
        if ev["state"] != "pending_verify":
            fail(2, f"关闭被拒绝：当前状态 {ev['state']}，关闭要求 pending_verify（修正已保存、全部节点已加载、待行为验证）。")
        if not ev.get("fix", {}).get("ref"):
            fail(2, "关闭被拒绝：缺少 fix.ref（修正版本标识）。")
        for node, n in ev["nodes"].items():
            if not n["loaded"]:
                fail(2, f"关闭被拒绝：节点 {node} 未登记加载（待加载 ≠ 已关闭）。")
            if not n["verified"]:
                fail(2, f"关闭被拒绝：节点 {node} 行为验证未通过（result={n['verify_result']}）。不允许多节点部分生效时关闭。")
            if not n["verified_evidence"]:
                fail(2, f"关闭被拒绝：节点 {node} 缺少验证证据引用。")
            if n.get("human_review") != "pass":
                fail(2, f"关闭被拒绝：节点 {node} 缺少人工审核通过记录（节点自报验证成功 ≠ 人工审核通过；须 node-review --result pass）。")
            if not n.get("human_review_evidence"):
                fail(2, f"关闭被拒绝：节点 {node} 缺少人工审核证据引用。")
        push_history(ev, "closed", args.by, args.reason or "全部适用节点已加载、已验证且经人工审核通过")
        ev["closed_at"] = utcnow()
        ev["closed_by"] = args.by
        return ev

    ledger.mutate(mut)
    print(f"{args.id} closed")


def cmd_block(args, ledger):
    def mut(data):
        ev = get_event(data, args.id)
        check_transition(ev, "blocked")
        push_history(ev, "blocked", args.by, args.reason or "受阻")
        return ev

    ledger.mutate(mut)
    print(f"{args.id} blocked")


def cmd_resume(args, ledger):
    def mut(data):
        ev = get_event(data, args.id)
        check_transition(ev, "evaluating")
        push_history(ev, "evaluating", args.by, args.reason or "解除受阻，重新评估")
        return ev

    ledger.mutate(mut)
    print(f"{args.id} resumed->evaluating")


def cmd_show(args, ledger):
    data = ledger.read()
    ev = get_event(data, args.id)
    print(json.dumps(ev, ensure_ascii=False, indent=2))


def cmd_list(args, ledger):
    data = ledger.read()
    for ev in data["events"]:
        if args.state and ev["state"] != args.state:
            continue
        nodes = ",".join(f"{k}:{'L' if v['loaded'] else '-'}{'V' if v['verified'] else '-'}"
                         for k, v in ev["nodes"].items()) or "-"
        print(f"{ev['id']} {ev['state']:<14} occ={ev['occurrences']} kind={ev['kind']:<18} nodes=[{nodes}] {ev['summary'][:60]}")


def main():
    p = argparse.ArgumentParser(description="FAO Correction Ledger — 错误事件登记与纠错闭环状态机（信任边界见脚本头注释）")
    p.add_argument("--ledger", default=os.path.join(LEDGER_DIR, LEDGER_FILE), help="ledger 文件路径（默认 .fao-corrections/ledger.json）")
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp, need_by=True):
        sp.add_argument("--by", required=need_by, help="操作者标识（自报，无认证）")

    r = sub.add_parser("register", help="登记错误事件（重复指纹自动关联）")
    r.add_argument("--node", required=True, help="来源节点标识")
    r.add_argument("--kind", required=True, help="错误类型（如 stt-failure / file-write-error）")
    r.add_argument("--summary", required=True, help=f"脱敏摘要（≤{MAX_SUMMARY} 字符，不存原文）")
    r.add_argument("--evidence", action="append", help="证据引用（路径/URL/行号，可多次；register 至少一条，缺省由组件拒绝）")
    r.add_argument("--fingerprint", help="可选显式指纹（默认由 kind+summary 规范化生成）")
    common(r)

    e = sub.add_parser("evaluate", help="根因评估与修正决策（结构修正→pending_fix；无需修正→人工确认结案）")
    e.add_argument("id")
    e.add_argument("--root-cause", required=True)
    e.add_argument("--uncertainty", action="append", help="不确定项（可多次）")
    e.add_argument("--decision", choices=["fix", "no-fix"], required=True)
    e.add_argument("--reason", help="决策理由 / no-fix 评估理由")
    e.add_argument("--scope", help="适用范围")
    e.add_argument("--responsible", help="责任节点")
    e.add_argument("--nodes", nargs="+", help="decision=fix 时必填：适用节点列表")
    e.add_argument("--confirm-by", help="decision=no-fix 时必填：人工确认者")
    common(e)

    f = sub.add_parser("fix", help="登记修正已保存（--ref 为版本/可核查标识）")
    f.add_argument("id")
    f.add_argument("--ref", required=True)
    common(f)

    nl = sub.add_parser("node-load", help="登记某节点已加载修正")
    nl.add_argument("id")
    nl.add_argument("--node", required=True)
    nl.add_argument("--evidence", required=True, help="加载证据引用（如 session 时间/注入清单回显）")
    common(nl)

    nv = sub.add_parser("node-verify", help="登记某节点行为验证结果（节点自证；fail 自动转 blocked；不替代人工审核）")
    nv.add_argument("id")
    nv.add_argument("--node", required=True)
    nv.add_argument("--result", choices=["pass", "fail"], required=True)
    nv.add_argument("--evidence", required=True, help="验证证据引用")
    common(nv)

    nrv = sub.add_parser("node-review", help="人工审核节点自报验证（关闭的必要条件；fail 自动转 blocked）")
    nrv.add_argument("id")
    nrv.add_argument("--node", required=True)
    nrv.add_argument("--result", choices=["pass", "fail"], required=True)
    nrv.add_argument("--evidence", required=True, help="审核证据引用（抽查记录/复核 transcript）")
    common(nrv)

    an = sub.add_parser("add-node", help="扩大适用范围：新增适用节点（若在 pending_verify 态，状态回落 pending_load 强制重查）")
    an.add_argument("id")
    an.add_argument("--node", required=True)
    common(an)

    c = sub.add_parser("close", help="关闭（拒绝条件见脚本头；多节点部分生效拒绝关闭）")
    c.add_argument("id")
    c.add_argument("--reason")
    common(c)

    b = sub.add_parser("block", help="标记受阻")
    b.add_argument("id")
    b.add_argument("--reason")
    common(b)

    rs = sub.add_parser("resume", help="解除受阻，回到 evaluating")
    rs.add_argument("id")
    rs.add_argument("--reason")
    common(rs)

    s = sub.add_parser("show", help="显示单个事件 JSON")
    s.add_argument("id")

    l = sub.add_parser("list", help="列出事件")
    l.add_argument("--state", choices=STATES)

    args = p.parse_args()
    ledger = Ledger(args.ledger)

    dispatch = {
        "register": cmd_register, "evaluate": cmd_evaluate, "fix": cmd_fix,
        "node-load": cmd_node_load, "node-verify": cmd_node_verify, "node-review": cmd_node_review,
        "add-node": cmd_add_node, "close": cmd_close,
        "block": cmd_block, "resume": cmd_resume, "show": cmd_show, "list": cmd_list,
    }
    dispatch[args.cmd](args, ledger)


if __name__ == "__main__":
    main()
