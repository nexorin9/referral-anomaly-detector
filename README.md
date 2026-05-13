# 医联体转诊异常行为图检测器

用图论建模医联体内真实转诊有向图，自动发现四类异常：

- **绕行异常**：患者绕开协议机构直接转诊到非邻居机构
- **截流异常**：机构应下转但未下转，入度正常但出度为0或显著偏低
- **回转黑洞**：患者从A机构转出后失踪，B机构未继续下转
- **高频往复**：同一患者在两家机构间反复转诊（30天内≥3次）

核心使用 NetworkX 做图分析，对口科室：医联体管理办公室、医务处。

## 功能特性

- 四类异常自动检测：绕行、截流、回转黑洞、高频往复
- 转诊有向图构建与统计（度分布、PageRank、转诊密度）
- 交互式 HTML 可视化（图谱、异常报告、机构详情）
- CLI 命令行工具，支持 CSV 批量导出
- 支持 YAML 配置文件灵活配置检测阈值

## 安装

```bash
pip install -r requirements.txt
```

## 快速开始

1. 准备 CSV 数据（institutions.csv 和 referrals.csv）
2. 导入数据：`python -m referral_anomaly_detector import -i data/institutions.csv -r data/referrals.csv`
3. 构建图谱：`python -m referral_anomaly_detector build-graph`
4. 异常检测：`python -m referral_anomaly_detector detect`
5. 生成报告：`python -m referral_anomaly_detector report`

## 命令行参考

### 全局选项

```bash
-v, --verbose          # 详细输出模式
-c, --config <path>    # 指定 YAML 配置文件路径
```

### import — 导入并标准化数据

```bash
python -m referral_anomaly_detector import \
    --institutions data/institutions.csv \
    --referrals data/referrals.csv \
    [--output-dir data] \
    [-v]
```

| 选项 | 必填 | 默认值 | 说明 |
|------|------|--------|------|
| `--institutions` | 是 | - | 机构信息 CSV 文件路径 |
| `--referrals` | 是 | - | 转诊记录 CSV 文件路径 |
| `--output-dir` | 否 | `data` | 标准化输出目录 |
| `-v` | 否 | false | 详细输出 |

**输出文件**：
- `data/normalized_institutions.json` — 标准化后的机构信息
- `data/normalized_referrals.json` — 标准化后的转诊记录

---

### build-graph — 构建转诊有向图

```bash
python -m referral_anomaly_detector build-graph \
    [--data-dir data] \
    [--graph-file data/referral_graph.gpickle] \
    [-v]
```

| 选项 | 必填 | 默认值 | 说明 |
|------|------|--------|------|
| `--data-dir` | 否 | `data` | 标准化数据目录（读取 normalized_*.json） |
| `--graph-file` | 否 | `data/referral_graph.gpickle` | 图文件输出路径 |
| `-v` | 否 | false | 详细输出 |

**输出文件**：
- `data/referral_graph.gpickle` — NetworkX 有向图序列化文件

---

### detect — 执行异常检测

```bash
python -m referral_anomaly_detector detect \
    [--data-dir data] \
    [--graph-file data/referral_graph.gpickle] \
    [--type all|bypass|blockage|blackhole|pingpong] \
    [--output anomalies.csv] \
    [-v]
```

| 选项 | 必填 | 默认值 | 说明 |
|------|------|--------|------|
| `--data-dir` | 否 | `data` | 标准化数据目录 |
| `--graph-file` | 否 | `data/referral_graph.gpickle` | 图文件路径 |
| `--type` | 否 | `all` | 异常类型过滤（`all` 或四类之一） |
| `--output` | 否 | - | CSV 导出路径（可选） |
| `-v` | 否 | false | 详细输出 |

**输出**：终端打印各类型异常数量统计，支持 `--output` 导出为 CSV。

---

### analyze-institution — 单机构深入分析

```bash
python -m referral_anomaly_detector analyze-institution \
    --institution-id <ID> \
    [--data-dir data] \
    [--graph-file data/referral_graph.gpickle] \
    [-v]
```

| 选项 | 必填 | 默认值 | 说明 |
|------|------|--------|------|
| `--institution-id` | 是 | - | 待分析机构 ID |
| `--data-dir` | 否 | `data` | 标准化数据目录 |
| `--graph-file` | 否 | `data/referral_graph.gpickle` | 图文件路径 |
| `-v` | 否 | false | 详细输出 |

**输出**：该机构的转入/转出统计、TOP 转入/转出机构、异常记录汇总。

---

### stats — 全网统计报告

```bash
python -m referral_anomaly_detector stats \
    [--data-dir data] \
    [--graph-file data/referral_graph.gpickle] \
    [-v]
```

| 选项 | 必填 | 默认值 | 说明 |
|------|------|--------|------|
| `--data-dir` | 否 | `data` | 标准化数据目录 |
| `--graph-file` | 否 | `data/referral_graph.gpickle` | 图文件路径 |
| `-v` | 否 | false | 详细输出 |

**输出**：机构总数、边数、总转诊次数、网络密度、度分布、TOP10 转出/转入机构、TOP10 PageRank 机构。

---

### report — 生成 HTML 可视化报告

```bash
python -m referral_anomaly_detector report \
    [--data-dir data] \
    [--graph-file data/referral_graph.gpickle] \
    [--output-dir output] \
    [--institution <ID>] \
    [--open] \
    [-v]
```

| 选项 | 必填 | 默认值 | 说明 |
|------|------|--------|------|
| `--data-dir` | 否 | `data` | 标准化数据目录 |
| `--graph-file` | 否 | `data/referral_graph.gpickle` | 图文件路径 |
| `--output-dir` | 否 | `output` | HTML 报告输出目录 |
| `--institution` | 否 | - | 仅生成指定机构的详情页（可选） |
| `--open` | 否 | false | 生成后自动用浏览器打开 |
| `-v` | 否 | false | 详细输出 |

**输出文件**：
- `output/graph.html` — 交互式转诊关系网络图（PyVis）
- `output/anomaly_report.html` — 异常报告（含 ECharts 图表）
- `output/institutions/` — 各机构详情页（批量）
- `output/index.html` — 总览页面

## 配置文件

项目根目录的 `config.yaml` 用于配置全局参数。使用 `--config` 全局选项指定路径：

```bash
python -m referral_anomaly_detector --config config.yaml detect
```

### 配置项说明

#### normalization — 机构编码标准化

处理 HIS 编码与卫健委统一编码不一致的问题。

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `chars_to_remove` | list | `[" ", "　", "-", "_"]` | 需去除的字符（正则） |
| `char_replacements` | dict | `{"省":"", "市":"", "县":"", "区":""}` | 字符替换映射 |
| `case_insensitive` | bool | `true` | 是否忽略大小写 |

#### bypass — 绕行异常检测

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `max_level_gap` | int | `1` | 跨超过 N 级机构直接转诊视为绕行（1 = 跨2级，如省级→县级） |

#### blockage — 截流异常检测

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `expected_outdegree_ratio` | float | `0.3` | 期望出度占入度的比例 |
| `blockage_threshold` | float | `0.5` | 出度低于期望值的多少比例视为截流（0.0~1.0） |

#### blackhole — 回转黑洞检测

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `time_window_days` | int | `30` | 患者转出后多少天无下游记录视为"失踪" |
| `min_cycle_length` | int | `2` | 循环路径中涉及多少个机构时触发警告 |

#### pingpong — 高频往复检测

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `time_window_days` | int | `30` | 时间窗口（天） |
| `frequency_threshold` | int | `3` | 同一患者在两家机构间往复多少次触发告警 |

#### graph — 图分析参数

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `pagerank_damping_factor` | float | `0.85` | PageRank 阻尼系数 |
| `pagerank_max_iter` | int | `100` | PageRank 最大迭代次数 |
| `pagerank_tol` | float | `1.0e-6` | PageRank 收敛阈值 |

## 数据格式

### institutions.csv

| id | name | level | code |
|----|------|-------|------|
| 1 | 省人民医院 | 省级 | PROV001 |

- `id`：机构唯一标识
- `name`：机构名称
- `level`：机构级别（省级/市级/县级/基层）
- `code`：机构编码（支持混合格式，自动标准化）

### referrals.csv

| patient_id | date | source_id | target_id | direction |
|------------|------|-----------|-----------|-----------|
| P001 | 2024-01-15 | 1 | 2 | 上转 |

- `patient_id`：患者ID
- `date`：转诊日期
- `source_id`：转出机构ID
- `target_id`：转入机构ID
- `direction`：转诊方向（上转/下转）

## 四类异常说明

### 绕行异常（bypass）

**检测逻辑**：当患者从 A 机构转出时，绕过中间层级直接转诊到超出协议范围的机构。

**判定规则**：转出机构与转入机构的层级差超过 `bypass.max_level_gap + 1` 时触发。
例如：`max_level_gap=1`（默认）时，省级→县级直接转被视为绕行（跳过了市级）。

**典型场景**：
- 患者应先在市级医院就诊，却直接跳到省级
- 协议内应经过县级基层机构中转，却直达省级

**输出字段**：`patient_id`、`source_id`、`target_id`、`level_gap`

---

### 截流异常（blockage）

**检测逻辑**：机构入度（接收转入次数）正常，但出度（向下转诊次数）显著偏低。

**判定规则**：
1. 计算期望出度 = `入度 × expected_outdegree_ratio`（默认 0.3）
2. 若实际出度 < `期望出度 × (1 - blockage_threshold)`，则判定为截流

**典型场景**：
- 三级医院大量接收下级上转患者，但从不向下转诊
- 县级医院截留患者，阻碍分级诊疗流转

**输出字段**：`institution_id`、`in_degree`、`out_degree`、`expected_outdegree`、`blockage_score`

---

### 回转黑洞（blackhole）

**检测逻辑**：患者从 A 机构转出后，在时间窗口内既未继续向下转诊，也未回到原机构。

**判定规则**：
1. 用 `networkx.simple_cycles` 检测机构间循环路径
2. 结合患者粒度，按时间窗口（默认30天）过滤非真实黑洞的正常回转
3. 排除时间窗口内的正常多机构流转序列

**典型场景**：
- 患者转诊记录在某个机构中断（数据丢失）
- 机构接收患者后未做任何后续转诊记录

**输出字段**：`patient_id`、`institution_id`、`cycle_nodes`、`days_since_transfer`

---

### 高频往复（pingpong）

**检测逻辑**：同一患者在时间窗口内，在两家机构间反复转诊。

**判定规则**：
1. 按 `patient_id` 分组转诊记录
2. 在时间窗口（默认30天）内检测 A→B→A→B 交替模式
3. 往复次数 ≥ `frequency_threshold`（默认3次）时触发

**典型场景**：
- 患者在两家医院间来回折腾，浪费医疗资源
- 可能存在医托、套取医保等违规行为

**输出字段**：`patient_id`、`institution_a_id`、`institution_b_id`、`alternation_count`、`time_window_days`

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |