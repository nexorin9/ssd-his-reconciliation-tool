# SSD-HIS 对账工具

SPD 耗材入库与 HIS 计费跨系统批号对账工具，支持批号模糊匹配、异常分类与台账导出。

## 功能特性

- **双通道数据解析**：SPD 入库 CSV + HIS 计费 CSV 独立解析
- **批号模糊匹配**：支持批号缺失时的规格+时间窗口双重推断降级
- **异常分类 DSL**：批号缺失/数量差异/规格不符/时间断层四种类型
- **台账持久化**：SQLite 存储异常记录，支持历史查询与导出
- **CLI 交互**：reconcile/dashboard/ledger 三大命令
- **Go API 服务**：RESTful 接口支持对账触发与看板查询

## 技术栈

- Python 3.11+（数据解析、规则引擎、CLI）
- Go 1.21+（模糊匹配引擎、REST API）
- SQLite（台账持久化）
- Pydantic（数据验证）
- rapidfuzz（字符串相似度）

## 安装

### Python 依赖

```bash
pip install -r requirements.txt
```

### Go 依赖

```bash
go mod download
```

### 编译 Go 服务

```bash
go build -o ssd-reconciler ./src/api/
```

## 使用方法

### CLI 对账

```bash
python -m src.cli reconcile --spd data/spd_sample.csv --his data/his_sample.csv
```

### 看板查询

```bash
python -m src.cli dashboard
```

### 台账导出

```bash
python -m src.cli ledger --output anomalies.csv
```

### API 服务

```bash
./ssd-reconciler
# POST http://127.0.0.1:8080/reconcile
# GET  http://127.0.0.1:8080/dashboard
# GET  http://127.0.0.1:8080/ledger
```

## 目录结构

```
ssd-his-reconciliation-tool/
├── data/           # 样例 CSV 数据
├── src/
│   ├── data/       # 数据解析模块
│   ├── engine/     # 匹配引擎与异常分类
│   ├── output/     # 台账生成与看板
│   └── api/        # Go REST API 服务
├── tests/          # 单元测试
├── .gitignore
├── requirements.txt
├── go.mod
└── README.md
```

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