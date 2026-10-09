# 纠错写回协议

> 错误在被纠正后，正式转成未来判断约束的协议。承接"纠错"与"写回"元动作。

---

## 文档定位

- 本文是**纠错写回协议**
- 不是 failure report
- 不是 memory index
- 不是 judgment card

回答的是：一次错误在被纠正后，如何正式转成未来判断约束。

---

## 两层结构

**触发写回评估**：来自四联骨架的失败信号 → 进入评估流程，判断错误性质。

**正式沉淀写回**：评估后判定为结构性约束缺口 → 写入后续约束，改变以后判断。

**核心原则**：触发写回评估，不等于必然沉淀为约束更新。

---

## 一、为什么需要 correction writeback

**failure protocol 只能暴露错误，不能自动形成未来约束的原因**：
- Failure Protocol 是事后报告格式，回答"发生了什么"
- 它不回答"下次如何避免"
- 暴露不等于修正，修正不等于写回

**memory index 不应直接吸收未经分型的错误的原因**：
- Memory Index 是信息索引主干，需要保持结构清晰
- 未经分型的错误直接写入会造成噪音
- 需要协议层先处理、先分型、再决定写入位置

**需要一个位于 failure 与 memory/judgment 之间的协议接口**：
- Failure 暴露错误
- Correction Writeback 处理错误（分型、修正、决定写回位置）
- Memory / Judgment 承接错误后果（长期存储或判断接口更新）

---

## 二、correction writeback 解决什么问题

| 问题 | 说明 |
|------|------|
| **错误如何分类** | 对错误进行分型，便于后续处理 |
| **修正后的稳定表达如何形成** | 把纠正转化为可复用的正确表述 |
| **纠错结果写到哪里** | 决定进入 memory-index、judgment-cards、term-map 还是 incubation |
| **下次遇到类似问题时如何优先检索** | 设定检索优先级，确保纠错结果被优先参考 |
| **哪些纠错只能进入孵化区** | 高风险或未充分确认的纠错，先进入待验证区 |

---

## 三、correction writeback 不解决什么问题

- **不替代 failure protocol**：Failure 是暴露，Correction 是处理，两者分工不同
- **不替代 memory index**：Memory Index 是存储，Correction Writeback 是决定"存到哪里、怎么存"
- **不替代 judgment card**：Judgment Card 是判断接口，Correction Writeback 可以修改它，但不等于它
- **不替代 truth contract**：Truth Contract 约束真实性，Correction Writeback 服从它
- **不替代人工复核本身**：Correction Writeback 记录纠错结果，但高风险纠错仍需人工确认

---

## 四、触发写回评估的条件

**来自 OPERATING-RULES 的失败信号**：
- 漂移信号触发（轻微/中度/严重）
- 伪完成识别触发
- 任务成本超限触发回退
- 运行时回查发现角色越权

**来自 ROLE-CONTRACT 的升级记录**：
- 静态收口资格为"不能收口需升级"，且升级后暴露边界定义不足

**来自 TRUTH-CONTRACT 的标记冲突**：
- `[unverified]` 被错误标记为 `[verified]`
- `[not_completed]` 被错误声明为完成

**不触发写回评估（只记录）**：
- 偶发工具调用失败
- 环境误归因（已纠正且不会重复）
- 风格偏好类纠错

**关键**：不是所有错误都值得正式写回。局部失误只记录，结构性缺口才沉淀。

---

## 五、纠错写回的最小流程

1. **错误识别**  
   明确识别出错误的存在，与 Failure Protocol 对接，获取错误基本信息。

2. **错误分型**  
   按既定类型对错误分类（事实、判断、术语、边界等），分型决定后续处理路径。

3. **修正表达形成**  
   将纠正转化为稳定、可复用的正确表述，形成写回内容的正文。

4. **写入位置判定**  
   根据错误类型和风险等级，决定写入 memory-index、judgment-cards、term-map 或 incubation。

5. **检索优先级设定**  
   设定该纠错结果在未来检索中的优先级，影响是否优先展示。

6. **后续复核状态**  
   标记该纠错结果是否已验证、待复核或已废弃，支持后续追踪。

---

## 六、责任主体

ROLE-CONTRACT 提供收口资格；CORRECTION-WRITEBACK 负责把可沉淀的错误写成后续约束。

发现错误的主体 ≠ 负责沉淀的主体。查询 ROLE-CONTRACT 的静态收口资格：

| 收口资格 | 动作 |
|----------|------|
| **能独立收口** | 本节点可直接执行约束更新写回 |
| **需确认后收口** | 形成约束更新草案，提交确认主体验证后写回 |
| **不能收口需升级** | 升级给指定接手主体标识，由后者沉淀 |

**关键**：责任主体查询 ROLE-CONTRACT，写回动作由 CORRECTION-WRITEBACK 执行。资格和动作分开，不混为一谈。

---

## 七、错误分型建议

| 错误类型 | 说明 |
|----------|------|
| **事实错误** | 对客观事实的陈述错误，如数据、日期、名称错误 |
| **判断错误** | 基于事实的推理或判断错误，如分类错误、优先级误判 |
| **术语混淆** | 术语使用不当或概念混淆，需要澄清或统一 |
| **边界错误** | 越界或缩界，承担了不该承担的判断或回避了应承担的责任 |
| **顺序错误** | 执行步骤顺序不当，导致结果偏差 |
| **过度确认 / 伪完成** | 把未完成、未验证的状态表述为已完成、已确认 |
| **环境误归因** | 将节点能力不足错误归因于环境前提不满足，或反之 |

---

## 八、写入位置判定

> 写回对象决定"影响什么约束"，写入位置判定决定"写到哪里"。两者分工：约束接口定义影响目标，落盘路径定义存储位置。

| 写入位置 | 进入条件 |
|----------|----------|
| **`MEMORY-INDEX.md`** | 错误涉及长期信息更新，且已充分验证，可进入记忆主干 |
| **`MEMORY-INDEX.md`（摘要写回）** | 成本约束触发降级，写入核心摘要，附来源引用，内容摘要可供后续回查 |
| **`MEMORY-INDEX.md`（延后写回）** | 成本约束触发延后，标记延后写回，附触发原因、来源引用与原始内容摘要 |
| **`judgment-cards/`** | 错误涉及判断模式修正，形成新的或更新已有判断卡片 |
| **`TERM-MAP.md`** | 错误属于术语混淆，需要添加术语映射或澄清 |
| **changelog / correction log** | 所有纠错都应记录日志，作为审计轨迹 |
| **incubation / 待验证区** | 高风险或未充分确认的纠错，先进入孵化区，验证后再决定去向 |

摘要写回与延后写回不改变纠错本身的分型和修正表达，只改变写入 MEMORY-INDEX 的形式与时机。

**分流逻辑**：
- 判断接口（judgment-cards）和长期记忆主干（memory-index）需要充分验证后才能写入
- 不确定的纠错结果必须先进入 incubation，不得直接进入主干
- changelog 是所有纠错的必经记录点

---

## 九、检索优先级规则

**应当提高未来检索优先级**：
- 事实错误（直接影响正确性）
- 过度确认 / 伪完成（高风险）
- 边界错误（影响责任界定）

**只能保留低优先级记录**：
- 风格偏好类纠错
- 已验证为偶发的孤立错误
- 环境误归因（已纠正归因逻辑后）

**可以降级、废弃或被覆盖**：
- 已被新纠错覆盖的旧纠错
- 经过长期验证不再适用的纠错
- 标记为 deprecated 的判断卡片

---

## 十、影响范围声明

写回后必须显式声明影响范围，不得默默写入。

**直接影响**：本次写回直接更新了哪些约束接口或文件
- 例：`judgment-cards/` 新增判断接口；`OPERATING-RULES.md` 补入失败信号

**间接影响**：以后哪些任务、检查项、判断接口会因此改变
- 例：以后同类任务收敛前需额外验证某条件；以后角色匹配检查需覆盖新边界

**追溯接口**：后续如何验证这次写回是否真正生效
- 例：下次同类任务运行时，观察新约束是否阻止了相同错误
- 例：下次 PRE-FLIGHT 检查时，验证新增检查项是否被正确执行

**不写成追踪系统**：只声明影响与验证思路，不建立自动追踪机制。

---

## 十一、与其他文件的关系

| 文件 | 接口 |
|------|------|
| `OPERATING-RULES.md` | 运行中的失败信号（漂移/伪完成/回退/成本超限）触发写回评估。OPERATING-RULES 提供信号，CORRECTION-WRITEBACK 评估并决定是否正式沉淀。 |
| `ROLE-CONTRACT.md` | ROLE-CONTRACT 提供静态收口资格。CORRECTION-WRITEBACK 查询该资格，决定谁能把错误沉淀成约束更新。资格和动作分开，互不替代。 |
| `TRUTH-CONTRACT.md` | 写回声明必须服从真实性约束。TRUTH-CONTRACT 规定表达与证据标准，CORRECTION-WRITEBACK 负责执行写回，不定义 truth 规则。 |
| `PRE-FLIGHT-SEQUENCE.md` | 写回后的约束更新，可能改变后续准入检查项。PRE-FLIGHT 接收被更新的检查内容，CORRECTION-WRITEBACK 不直接判准入，只负责把约束写回。 |
| `FAILURE-PROTOCOL.md` | Failure Protocol 暴露错误，是 CORRECTION-WRITEBACK 的输入源之一。前者暴露，后者评估与沉淀。 |
| `judgment-cards/README.md` | Judgment Cards 是约束更新可能写入的位置之一。CORRECTION-WRITEBACK 可以更新判断卡片，但不等于判断卡片本身。 |

---

## 十二、执行组件（通用纠错台账）

> 2026-10-09 新增。本节将上述协议对应到可执行组件 `scripts/correction-ledger.py`。

**组件职责**：错误事件登记与持久化、状态转换校验、重复事件关联、修正版本与适用节点关联、节点加载/验证登记、关闭条件强制执行、写入原子性。

**协议 ↔ 组件对应**：

| 协议环节（§五 最小流程） | 组件命令 | 谁触发 | 谁执行 | 谁判断 |
|---|---|---|---|---|
| 1 错误识别 | `register`（--node --kind --summary --evidence） | 节点（模型主动调用，或宿主钩子） | 组件（结构校验+指纹关联） | 组件 |
| 2 错误分型+根因 | `evaluate`（--root-cause --decision fix/no-fix） | 节点 + 人工确认点 | 组件（转换合法性） | **修正决策由人工判断点批准**；no-fix 结案必须 --confirm-by |
| 3-4 修正表达+保存 | `fix`（--ref 版本标识） | 节点 | 组件（pending_load 校验） | 人工（fix.ref 的代码审查） |
| 5 节点加载 | `node-load`（--node --evidence） | 各节点分别登记 | 组件 | 节点自证 + 人类抽查 |
| 6 验证 | `node-verify`（--result pass/fail） | 各节点分别登记 | 组件（fail 自动 blocked） | 节点自证 + 人类审核（L4/L5 要求） |
| 关闭条件 | `close` | 任意登记方 | 组件（拒绝条件见下） | 组件强制 |

**组件强制的关闭条件**（不满足即拒绝，不假关闭）：
- 状态必须为 pending_verify；
- fix.ref 存在且**不可变更**（fix 一次性；修正版本变化须开新事件并复用指纹关联，旧加载/验证记录不随版本迁移）；
- 全部适用节点 loaded 且 verified=pass（节点自证）且**human_review=pass（人工审核，独立记录：human_review_by + 审核证据引用）**——节点自报验证成功 ≠ 人工审核通过；
- 经 add-node 扩大适用范围时，状态回落 pending_load，新节点须重新走加载+验证+审核；
- no-fix 路径：evaluation.no_fix_reason + confirmed_by 缺一不可。

**状态词表**（沿用本节与现有术语，不另造）：registered（已登记）→ evaluating（待评估）→ pending_fix（待修正）→ pending_load（待加载）→ pending_verify（待验证）→ closed（已关闭）；blocked（受阻）为平行状态，可经 resume 回 evaluating。

**人工判断点**（程序不自动批准）：
1. 修正决策批准（进入 pending_fix 前的人类确认，由工作流约定执行）；
2. no-fix 结案确认（--confirm-by 强制）；
3. 行为验证证据审核（节点自报 verified 不构成 L4，按 RUNTIME-CONFORMANCE-PROTOCOL 升级）。

**信任边界**（组件不保证）：
- who/by 字段为自报身份，无认证（human_review_by 亦然——人工审核的效力依赖审核流程而非字段本身）；
- evidence 为引用，组件不验证引用目标内容；
- 组件不执行行为约束（如"不猜测指令""2 次熔断"），那些由 FAILURE-PROTOCOL 与节点注入层执行，组件只记录其状态证据；
- 节点自报 verified 后，L4/L5 仍需可回放证据+人类审核；
- **统一能力声明：台账组件校验记录、状态转换和证据关联；不能证明证据内容真实，不能保证所有错误被自动捕获。**

**存储与实例边界**：ledger 数据（.fao-corrections/）为节点实例数据，已入 .gitignore，不入仓；组件脚本与测试入仓。各节点各自维护本节点 ledger。

**部署与验收**（仓库内完整说明，不依赖仓库外材料）：

- 安装与依赖：Python 3.8+，零第三方依赖；组件随仓库到位于 `scripts/correction-ledger.py`。
- 实例数据路径：`.fao-corrections/ledger.json`（节点本地，gitignored；多节点各自维护，不共享）。
- CLI 调用示例：
  ```bash
  python3 scripts/correction-ledger.py register --node <节点标识> --kind stt-failure \
    --summary "脱敏摘要（≤200字符）" --evidence "路径#锚点" --by <操作者>
  python3 scripts/correction-ledger.py evaluate <ID> --root-cause "..." --decision fix \
    --reason "..." --nodes <n1> <n2> --by <操作者>
  python3 scripts/correction-ledger.py fix <ID> --ref <版本标识> --by <操作者>
  python3 scripts/correction-ledger.py node-load <ID> --node <n> --evidence "..." --by <操作者>
  python3 scripts/correction-ledger.py node-verify <ID> --node <n> --result pass --evidence "..." --by <操作者>
  python3 scripts/correction-ledger.py node-review <ID> --node <n> --result pass --evidence "..." --by <人工审核者>
  python3 scripts/correction-ledger.py close <ID> --by <操作者>
  python3 scripts/correction-ledger.py list --state pending_verify
  ```
- 节点接入：AGENTS.md（实例文件，节点本地）写入纠错接入段，引用本协议与本组件；模板中的节点标识/路径须实例化，合并而非覆盖本地专属段。
- 加载方式：AGENTS.md 修改后新 session 生效；ledger 组件为 CLI，无守护进程，调用即执行。
- 验收步骤（逐步执行并留证）：
  - A 组件能运行：`bash tests/test-correction-ledger.sh` 全过；
  - B 节点确实调用：`register` 一条探针事件 + `list` 回读；
  - C 修正改变行为：模拟低可信输入/连续失败场景，确认节点行为受约束，`node-verify`+`node-review` 登记证据后 `close`。
- 回滚：删除本节点 `.fao-corrections/` 数据，还原 AGENTS.md 备份；未验收事件保持未关闭状态，标注 `[not_completed]`，不宣称闭环已生效。

## 十三、建议模板

```markdown
# Correction Record

## 错误类型
- [ ] 事实错误
- [ ] 判断错误
- [ ] 术语混淆
- [ ] 边界错误
- [ ] 顺序错误
- [ ] 过度确认 / 伪完成
- [ ] 环境误归因

## 原错误表达
[错误时的原始表述]

## 修正表达
[纠正后的稳定表述]

## 约束更新声明（如进入正式沉淀）
写回不是记录发生了什么，而是声明以后怎么不再这样发生。

- **原约束**：[被修正的判断接口 / 检查项 / 规则 / 边界]
- **触发错误**：[错误简述，附失败信号来源]
- **新约束**：[修正后的判断接口 / 检查项 / 规则 / 边界]
- **验证标准**：[新约束生效的验收标准]
- **影响范围**：
  - **直接影响**：[直接更新的约束接口/文件]
  - **间接影响**：[以后哪些任务/检查项会改变]
  - **追溯接口**：[后续如何验证这次写回生效]

## 来源
- 纠正者：
- 纠正时间：
- 相关任务/会话：

## 写回位置
- [ ] MEMORY-INDEX.md
- [ ] judgment-cards/
- [ ] TERM-MAP.md
- [ ] incubation/（待验证）
- [x] changelog only（仅记录）

## 检索优先级
- [ ] high（优先展示）
- [x] normal（正常展示）
- [ ] low（仅日志保留）

## 状态
- [ ] pending（待复核）
- [x] verified（已验证）
- [ ] deprecated（已废弃）
```

---

## 十三、边界声明

- **correction writeback 是协议，不是真理仓库**：它规定如何处理纠错，不保证纠错内容永远正确
- **它只处理"已被纠正"的错误**：未纠正的错误由 Failure Protocol 处理，不进入本协议
- **它可以被后续新的纠错再次修订**：纠错结果不是终局，可以被新的纠错覆盖或废弃

---

*版本：v1.1*  
*更新说明：§十二 增加执行组件 correction-ledger.py 的协议对应、人工判断点、信任边界与存储边界（2026-10-09 工程迭代）。*  
*所属模块：Continuity / Correction*  
*承接元动作：纠错、写回*
