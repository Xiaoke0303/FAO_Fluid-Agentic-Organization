#!/usr/bin/env bash
# tests/test-correction-ledger.sh
# Correction Ledger 通用纠错闭环验收测试（隔离环境）
#
# 覆盖（对应 2026-10-09 迭代验收清单）：
#   T1/T10 语音转写失败案例完整生命周期（登记→评估→修正→双节点加载/验证→关闭）
#   T2  写入失败不宣称登记成功（NotADirectory 陷阱；权限位对 root 无效，故不用 chmod）
#   T3  重复事件关联，不重复创建修正
#   T4  缺证据 / 非法状态跳转被拒绝
#   T5  修正已保存但节点未加载 → 拒绝关闭
#   T6  节点加载但行为验证失败 → 拒绝关闭并转 blocked
#   T7  多节点仅部分生效 → 整体拒绝关闭，原因指向未验证节点
#   T8  评估无需结构修正 → 有理由+人工确认才结案
#   T9  ledger 数据损坏 → 明确暴露，不假完成
#   T11 非语音案例（通用性）：文件写入故障快路径
#
# 性质：模拟验证。真实语音通道与节点行为验证属部署验收，不在本测试范围。

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LEDGER_BIN="$REPO_ROOT/scripts/correction-ledger.py"

ISOLATE_DIR=$(mktemp -d /tmp/fao-ledger-test.XXXXXXXX)
L="$ISOLATE_DIR/ledger.json"
trap 'rm -rf "$ISOLATE_DIR"' EXIT

FAILURES=0
PASS=0

run() { # run <name> <expect_exit> <expect_substring> <cmd...>
    local name="$1" expect_exit="$2" pattern="$3"
    shift 3
    set +e
    OUT=$("$@" 2>&1)
    STATUS=$?
    set -e
    if [[ $STATUS -eq "$expect_exit" && "$OUT" == *"$pattern"* ]]; then
        echo "PASS: $name"; PASS=$((PASS + 1))
    else
        echo "FAIL: $name (exit=$STATUS expect=$expect_exit, out=$OUT)"; FAILURES=$((FAILURES + 1))
    fi
}

py() { python3 "$LEDGER_BIN" --ledger "$L" "$@"; }

echo "隔离环境: $ISOLATE_DIR"
echo ""

echo "=== T1/T10: 语音转写失败案例贯穿完整闭环 ==="
ID1=$(py register --node smallke --kind stt-failure \
  --summary "语音消息转写失败：模型收到空文本，未按指令操作但无事件记录（2026-10-09 小克报告）" \
  --evidence "memory/changelog.md#2026-10-09" --evidence "archive:error-writeback-gap-20261009.md" \
  --by kimi-claw)
[[ "$ID1" == COR-* ]] && { echo "PASS: T1a 登记返回事件 ID $ID1"; PASS=$((PASS + 1)); } || { echo "FAIL: T1a ($ID1)"; FAILURES=$((FAILURES + 1)); }

run "T1b 评估=结构修正，声明双适用节点" 0 "evaluated" \
  py evaluate "$ID1" --root-cause "常驻注入入口未接入纠错协议（AGENTS.md 零引用、无注入清单）" \
  --uncertainty "语音通道层转写失败时给模型的输入不可见" \
  --decision fix --reason "节点嫁接模板需接入纠错段；通用组件入仓" \
  --scope "全部 OpenClaw 类节点" --responsible kimi-claw \
  --nodes kimi-claw smallke --by kimi-claw

run "T1c 修正已保存（版本标识）" 0 "fix_saved" \
  py fix "$ID1" --ref "commit-pending:AGENTS.md-correction-section" --by kimi-claw

run "T1d 节点1加载登记" 0 "loaded" \
  py node-load "$ID1" --node kimi-claw --evidence "session-2026-10-09:AGENTS.md-section-visible" --by kimi-claw
run "T1e 节点2加载登记（自动转 pending_verify）" 0 "loaded" \
  py node-load "$ID1" --node smallke --evidence "session-pending:smallke-merge" --by smallke-admin

run "T1f 节点1行为验证 pass" 0 "verify=pass" \
  py node-verify "$ID1" --node kimi-claw --result pass --evidence "probe:low-confidence-input-blocked-session" --by kimi-claw
run "T1g 节点2行为验证 pass" 0 "verify=pass" \
  py node-verify "$ID1" --node smallke --result pass --evidence "probe:smallke-acceptance-record" --by smallke-admin

run "T1h 关闭（双节点已加载已验证）" 0 "closed" \
  py close "$ID1" --by smallke-admin --reason "语音案例验收完成"

SHOW=$(py show "$ID1")
echo "$SHOW" | grep -q '"state": "closed"' && echo "$SHOW" | grep -q '"closed_by": "smallke-admin"' \
  && echo "$SHOW" | grep -q '"ref": "commit-pending:AGENTS.md-correction-section"' \
  && { echo "PASS: T10 语音案例字段链完整（closed+closed_by+fix.ref+nodes）"; PASS=$((PASS + 1)); } \
  || { echo "FAIL: T10 (show 字段不完整)"; FAILURES=$((FAILURES + 1)); }

echo ""
echo "=== T2: 写入失败不宣称登记成功 ==="
echo "（root 环境权限位无效，改用 NotADirectory 陷阱制造真实 IO 失败）"
BAD="$ISOLATE_DIR/afile"; echo x > "$BAD"
set +e
OUT=$(python3 "$LEDGER_BIN" --ledger "$BAD/sub/ledger.json" register --node n1 --kind x \
  --summary "写入失败测试" --evidence "ref" --by tester 2>&1); ST=$?
set -e
if [[ $ST -eq 3 && "$OUT" == *"登记未生效"* && ! -e "$BAD/sub/ledger.json" ]]; then
    echo "PASS: T2 写入失败 exit=3 明确报错且无半写文件"; PASS=$((PASS + 1))
else
    echo "FAIL: T2 (exit=$ST out=$OUT)"; FAILURES=$((FAILURES + 1))
fi

echo ""
echo "=== T3: 重复事件关联 ==="
ID3=$(py register --node n1 --kind file-write-error --summary "同一目标写入失败 2 次" --evidence "ref1" --by tester)
OUT=$(py register --node n2 --kind file-write-error --summary "同一目标写入失败 2 次" --evidence "ref2" --by tester)
[[ "$OUT" == "$ID3 linked occurrences=2" ]] && { echo "PASS: T3a 重复指纹关联同一事件"; PASS=$((PASS + 1)); } || { echo "FAIL: T3a ($OUT)"; FAILURES=$((FAILURES + 1)); }
COUNT=$(py list | grep -c "file-write-error")
[[ "$COUNT" == "1" ]] && { echo "PASS: T3b 未重复创建修正（1 个事件）"; PASS=$((PASS + 1)); } || { echo "FAIL: T3b (count=$COUNT)"; FAILURES=$((FAILURES + 1)); }

echo ""
echo "=== T4: 缺证据 / 非法状态跳转 ==="
run "T4a register 无证据被拒（组件层校验）" 1 "至少需要一条 --evidence" \
  py register --node n1 --kind x --summary "无证据" --by tester
run "T4b 已关闭事件不能再评估" 2 "非法状态转换" \
  py evaluate "$ID1" --root-cause x --decision no-fix --reason y --confirm-by h --by tester
run "T4c registered 直接 close 被拒" 2 "关闭被拒绝" \
  py close "$ID3" --by tester

echo ""
echo "=== T5: 修正已保存但节点未加载 → 拒绝关闭 ==="
ID5=$(py register --node n1 --kind config-drift --summary "配置漂移案例" --evidence "ref" --by tester)
py evaluate "$ID5" --root-cause drift --decision fix --reason need-fix --nodes n1 n2 --by tester >/dev/null
py fix "$ID5" --ref cfg-v2 --by tester >/dev/null
run "T5 close 拒绝（状态 pending_load：修正已保存但节点未加载）" 2 "关闭被拒绝" \
  py close "$ID5" --by tester

echo ""
echo "=== T6: 加载但行为验证失败 → blocked，拒绝关闭 ==="
py node-load "$ID5" --node n1 --evidence load-ev --by tester >/dev/null
py node-load "$ID5" --node n2 --evidence load-ev2 --by tester >/dev/null
run "T6a 验证 fail 自动转 blocked" 0 "verify=fail" \
  py node-verify "$ID5" --node n1 --result fail --evidence "probe:behavior-unchanged" --by tester
run "T6b blocked 状态拒绝 close" 2 "关闭被拒绝" \
  py close "$ID5" --by tester

echo ""
echo "=== T7: 多节点仅部分生效 → 拒绝关闭 ==="
ID7=$(py register --node n1 --kind retry-loop --summary "诊断重复循环" --evidence "ref" --by tester)
py evaluate "$ID7" --root-cause loop --decision fix --reason need-fix --nodes n1 n2 --by tester >/dev/null
py fix "$ID7" --ref loopfix-v1 --by tester >/dev/null
py node-load "$ID7" --node n1 --evidence ev1 --by tester >/dev/null
py node-load "$ID7" --node n2 --evidence ev2 --by tester >/dev/null
py node-verify "$ID7" --node n1 --result pass --evidence evp1 --by tester >/dev/null
set +e
OUT=$(py close "$ID7" --by tester 2>&1); ST=$?
set -e
[[ $ST -eq 2 && "$OUT" == *"n2"* && "$OUT" == *"关闭被拒绝"* ]] \
  && { echo "PASS: T7 仅部分节点生效时拒绝关闭，原因指向未验证节点 n2"; PASS=$((PASS + 1)); } \
  || { echo "FAIL: T7 (exit=$ST out=$OUT)"; FAILURES=$((FAILURES + 1)); }

echo ""
echo "=== T8: 无需结构修正结案（理由+人工确认）==="
ID8=$(py register --node n1 --kind transient-glitch --summary "一次性偶发抖动" --evidence "ref" --by tester)
run "T8a no-fix 无确认者被拒" 1 "confirm-by" \
  py evaluate "$ID8" --root-cause transient --decision no-fix --reason "偶发，不重复" --by tester
run "T8b no-fix 有理由+人工确认 → closed" 0 "evaluated" \
  py evaluate "$ID8" --root-cause transient --decision no-fix --reason "偶发，不重复" --confirm-by human-audit --by tester

echo ""
echo "=== T9: ledger 数据损坏 → 明确暴露 ==="
echo "{broken json" > "$L"
run "T9 损坏数据 exit=3" 3 "数据损坏" \
  py list

echo ""
echo "=== T11: 非语音案例通用性（file-write-error 快路径）==="
L2="$ISOLATE_DIR/ledger2.json"
py2() { python3 "$LEDGER_BIN" --ledger "$L2" "$@"; }
ID11=$(py2 register --node kimi-claw --kind file-write-error \
  --summary "配置写入半次中断风险：要求原子写" --evidence "spec:correction-ledger#atomic" --by tester)
py2 evaluate "$ID11" --root-cause "写入非原子" --decision fix --reason "组件已实现 tmp+replace" --nodes kimi-claw --by tester >/dev/null
py2 fix "$ID11" --ref "scripts/correction-ledger.py" --by tester >/dev/null
py2 node-load "$ID11" --node kimi-claw --evidence "import-ok" --by tester >/dev/null
py2 node-verify "$ID11" --node kimi-claw --result pass --evidence "tests:T2-atomic-write" --by tester >/dev/null
run "T11 非语音案例完整走通并关闭" 0 "closed" \
  py2 close "$ID11" --by tester

echo ""
echo "=== 汇总 ==="
echo "PASS=$PASS FAILURES=$FAILURES"
if [[ $FAILURES -gt 0 ]]; then exit 1; fi
echo "RESULT: ALL LEDGER TESTS PASSED"
