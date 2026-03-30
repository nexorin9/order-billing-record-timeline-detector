# 医嘱计费病历时间线断点检测工具

自动对齐医嘱系统、计费系统、病历记录的时间轴，检测「计费但无医嘱」「医嘱但无执行记录」等可疑断点，生成 HTML 可视化报告，帮助医院自查虚增服务量风险。

## 项目简介

本工具针对医院信息化系统中医嘱、计费、病历三个子系统的数据对齐问题，通过时间线重建和断点检测算法，自动发现潜在的数据不一致问题。适用于：

- 医院信息科日常数据质量监控
- 医保对账前的自查环节
- 等级评审/飞行检查前的数据合规性自检
- 科主任日常运营管理数据核查

## 功能特性

- **多数据源加载**：支持 CSV、Excel、JSON 格式的医嘱、计费、病历数据
- **时间线重建**：按患者维度重建医嘱→计费→病历的完整事件时间轴
- **断点检测**：支持 4 种断点类型检测
  - 计费但无对应医嘱
  - 医嘱但无计费执行记录
  - 医嘱执行后无病历记录
  - 时间顺序矛盾（如计费时间早于医嘱时间）
- **可视化报告**：生成独立 HTML 报告，包含统计卡片、断点分布图、患者时间线、断点详情表（支持按优先级排序和高亮显示）
- **LLM 辅助归因**：支持配置 API Key 进行智能断点原因分析（可选）
- **CLI 交互界面**：一条命令即可完成全流程分析
- **配置灵活**：支持 YAML 配置文件和命令行参数自定义

## 技术栈

- Python 3.10+
- pandas：数据处理
- openpyxl：Excel 文件支持
- python-dateutil：日期时间解析
- Jinja2：HTML 报告模板
- pytest：单元测试

## 安装方式

```bash
# 克隆项目
git clone <repo_url>
cd order-billing-record-timeline-detector

# 创建虚拟环境（推荐）
python -m venv venv
source venv/bin/activate  # Linux/Mac
venv\Scripts\activate     # Windows

# 安装依赖
pip install -r requirements.txt

# 安装为可执行包（可选）
pip install -e .
```

## 快速开始

### 准备数据

确保您有三个数据文件：

1. **医嘱记录** (`orders_sample.csv`)
   - 必填字段：`patient_id`, `order_id`, `order_time`, `item_name`, `item_code`, `status`, `department`
2. **计费记录** (`billing_sample.csv`)
   - 必填字段：`patient_id`, `billing_id`, `billing_time`, `item_name`, `item_code`, `quantity`, `unit_price`, `order_id_ref`, `total_price`
3. **病历记录** (`medical_records_sample.csv`)
   - 必填字段：`patient_id`, `record_id`, `record_time`, `record_type`, `content`, `author_department`

详细字段说明请参考 `data/` 目录下的示例文件。

### 运行分析

```bash
# 使用示例数据运行
python main.py \
  --orders data/orders_sample.csv \
  --billing data/billing_sample.csv \
  --records data/medical_records_sample.csv \
  --output output/report.html

# 指定医院名称
python main.py \
  --orders data/orders_sample.csv \
  --billing data/billing_sample.csv \
  --records data/medical_records_sample.csv \
  --output output/report.html \
  --hospital-name "XX省人民医院"

# 启用 LLM 归因（需配置 API Key）
python main.py \
  --orders data/orders_sample.csv \
  --billing data/billing_sample.csv \
  --records data/medical_records_sample.csv \
  --output output/report.html \
  --llm-enable
```

### 查看报告

报告文件 `output/report.html` 可直接在浏览器中打开，包含：

- **统计摘要卡片**：总患者数、总事件数、断点总数、断点类型分布
- **断点分布图**：Chart.js 饼图展示各类断点占比
- **患者时间线**：每个有断点的患者的可视化时间轴
- **断点详情表**：可排序、可筛选的断点列表，含优先级标注

## 优先级说明

每个断点会根据以下因素计算优先级分数（0-100分，分数越高越需要优先关注）：

| 因素 | 说明 |
|------|------|
| 断点类型 | 无医嘱计费（40分）> 时间矛盾（35分）> 无执行医嘱（25分）> 无病历记录（20分） |
| 置信度 | 置信度 × 30 分 |
| 涉及金额 | 高金额（≥5000元）+30分，中等金额（≥1000元）+20分，低金额（>0）+10分 |

**优先级等级**：
- **紧急（≥80分）**：红色标记，需要立即关注
- **高（60-80分）**：红色标记，建议优先处理
- **中（40-60分）**：橙色标记
- **低（<40分）**：蓝色标记

### 多格式导出

工具支持导出多种格式的报告：

```bash
# 导出 HTML 报告（默认）
python main.py --orders data/orders_sample.csv --billing data/billing_sample.csv --records data/medical_records_sample.csv --output output/report.html --export-format html

# 导出 JSON 格式（结构化数据，方便后续处理）
python main.py --orders data/orders_sample.csv --billing data/billing_sample.csv --records data/medical_records_sample.csv --output output/report.html --export-format json

# 导出 Excel 格式（多 Sheet，含统计摘要、断点详情、患者时间线）
python main.py --orders data/orders_sample.csv --billing data/billing_sample.csv --records data/medical_records_sample.csv --output output/report.html --export-format xlsx

# 导出全部格式（HTML + JSON + Excel）
python main.py --orders data/orders_sample.csv --billing data/billing_sample.csv --records data/medical_records_sample.csv --output output/report.html --export-format all
```

**导出格式说明**：

| 格式 | 说明 | 适用场景 |
|------|------|----------|
| `html` | 可视化报告，包含统计卡片、饼图、时间线、详情表 | 人工查阅、汇报展示 |
| `json` | 结构化 JSON 数据，包含完整报告信息 | 数据对接、程序处理、二次分析 |
| `xlsx` | 多 Sheet Excel 文件，含摘要、断点详情、患者时间线 | 数据分析、打印存档 |
| `all` | 同时导出上述三种格式 | 全面备份、多方使用 |

## 配置说明

### 配置文件

复制 `config.example.yaml` 为 `config.yaml`，修改相应配置：

```yaml
# 列名映射（根据实际数据调整）
column_mapping:
  orders:
    patient_id: patient_id
    order_time: order_time
    # ...
  billing:
    # ...
  medical_records:
    # ...

# 断点检测参数
detection:
  confidence_threshold: 0.8

# 时间格式
time_formats:
  - "%Y-%m-%d %H:%M:%S"
  - "%Y/%m/%d %H:%M"
  - "%Y-%m-%d"
```

### 命令行参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--orders` | 医嘱数据文件路径 | 必填 |
| `--billing` | 计费数据文件路径 | 必填 |
| `--records` | 病历数据文件路径 | 必填 |
| `--output` | 输出报告路径 | 必填 |
| `--format` | 数据文件格式 | `csv` |
| `--hospital-name` | 医院名称（显示在报告中） | `默认医院` |
| `--llm-enable` | 启用 LLM 归因 | `False` |
| `--config` | 配置文件路径 | `config.yaml` |
| `--verbose` | 输出详细日志 | `False` |
| `--quiet` | 静默模式（关闭进度输出） | `False` |

## 数据格式

### CSV 格式示例

**医嘱记录 (orders_sample.csv)**:
```csv
patient_id,order_id,order_time,item_name,item_code,status,department
P001,ORD001,2024-01-15 09:00:00,血常规检查,85025,已执行,检验科
P001,ORD002,2024-01-15 10:00:00,CT头部平扫,210300001,已执行,放射科
```

**计费记录 (billing_sample.csv)**:
```csv
patient_id,billing_id,billing_time,item_name,item_code,quantity,unit_price,order_id_ref,total_price
P001,BIL001,2024-01-15 09:15:00,血常规检查,85025,1,25.00,ORD001,25.00
```

### JSON 格式

支持三种 JSON 结构：

**1. 组合格式（推荐）**：在一个 JSON 文件中包含所有数据

```json
{
  "orders": [
    {
      "patient_id": "P001",
      "order_id": "ORD001",
      "order_time": "2024-01-15 08:30:00",
      "order_type": "检查",
      "item_name": "血常规",
      "item_code": "LAB001",
      "status": "执行",
      "department": "检验科",
      "doctor_id": "D001",
      "department_code": "DEPT_LAB"
    }
  ],
  "billing": [
    {
      "patient_id": "P001",
      "billing_id": "BIL001",
      "billing_time": "2024-01-15 08:45:00",
      "item_name": "血常规",
      "item_code": "LAB001",
      "quantity": 1,
      "unit_price": 25.00,
      "total_price": 25.00,
      "order_id_ref": "ORD001",
      "department": "检验科",
      "operator_id": "OP001",
      "billing_type": "检查"
    }
  ],
  "medical_records": [
    {
      "patient_id": "P001",
      "record_id": "REC001",
      "record_time": "2024-01-15 08:25:00",
      "record_type": "入院记录",
      "content": "患者因发热咳嗽3天入院。",
      "author_department": "内科",
      "author_id": "D001",
      "record_status": "完成",
      "diagnosis": "急性上呼吸道感染"
    }
  ]
}
```

**2. 列表格式**：直接提供记录列表

```json
[
  {"patient_id": "P001", "order_id": "ORD001", "order_time": "2024-01-15 08:30:00", ...},
  {"patient_id": "P001", "order_id": "ORD002", "order_time": "2024-01-15 09:00:00", ...}
]
```

**3. 独立文件格式**：分别为医嘱、计费、病历创建独立的 JSON 文件

```bash
# 使用 JSON 文件
python main.py \
  --orders data/orders.json \
  --billing data/billing.json \
  --records data/medical_records.json \
  --output output/report.html
```

完整示例请参考 `data/example_input.json`。

## 免责声明

本工具仅供辅助参考，检测结果需人工复核确认。医院信息化系统数据质量问题可能涉及多种原因，本工具不能替代专业的数据审计服务。使用者需自行承担使用本工具的风险和责任。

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
| SOL | `6Xuk373zc6x6XWcAAUqvbWW92zabJdCmN3CSwpsVM6sd` |
