# ChipTest Platform

**Chip-Level Electrical Characterization and Memory Test Platform** · V0.1

面向二维半导体存储芯片的电学表征、阵列寻址、存储功能及可靠性测试平台。本版本由原始 `array test.py` 重构而来，是结构化迁移版本，不是已完成硬件验收的正式测试软件。

## 已实现

- 兼容原始三份 CSV：器件地址、端口到矩阵、仪器到矩阵；按矩阵查询真实映射，支持未选 WL 配置及编程路径校验。
- NI-DCPower、NI-SWITCH、NI-FGEN 控制逻辑，会话缓存、脉冲与触发、IDVG 单扫/双扫、单/多目标 ISPP、阈值提取、CSV 和图谱输出。
- 新增离线路由预检、模拟驱动、批量运行记录、配置快照和退出清理。
- 保留原文件 `legacy/array test.py`，只用于比对；**不要直接运行旧脚本**。

## 安装（Windows PowerShell）

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m pytest
```

如果激活被 PowerShell 策略阻止，可直接使用 `.venv\Scripts\python.exe` 替代 `python`。使用 Python 3.10+；NI 实验主机的 Python 和驱动版本需单独确认。真实仪器可选依赖 `python -m pip install -e ".[ni]"`，原程序注明 nifgen 1.4.8；未在本次环境验证 vendor runtime 或依赖组合，不要擅自升级实验机。

## Quick start（均不接真实仪器）

```powershell
# 仅解析和打印物理路径计划；不导入 NI 驱动
python -m chiptest --config-dir configs/example --programming
# 模拟 IDVG 与筛选
python -m chiptest --config-dir configs/example --simulate --output outputs/sim_dc_001
# 模拟单目标 ISPP（输出目录必须为新目录）
python -m chiptest --config-dir configs/example --simulate --programming --device 0 --target 1.0 --output outputs/sim_ispp_001
```

`configs/example/` 是人为构造的两单元模拟配置，不是真实接线或真实测量数据。模拟驱动仅用于验证软件调用流程，不模拟物理器件行为、波形时序或硬件安全。每次运行写入 `metadata.json`（含 simulated 标识）、`config_snapshot/`、`run_summary.csv` 以及兼容旧格式的器件目录。不要将模拟数据用于论文实验结论。

## 真实硬件：尚未验收

先阅读 [实机核对清单](docs/hardware_wiring.md) 和 [已知问题](docs/known_issues.md)。将原有三份 CSV 放到 `configs/hardware/`（Git 忽略），核实接线和电压限值，先执行离线预检。CLI 默认只验证路径；真实执行需要 `--execute-hardware`、`--confirm-reviewed-wiring` 和显式 `--device`；ISPP 另外要求 `--programming`。这些标志只是操作授权，不是硬件互锁。未经实验人员审核不得执行真实测试；本版本尤其未验证切换顺序、源极偏置、AWG 时序与未选 WL 编程偏置。没有实机验收前不要把它替代原来已验证的测试环境。

## 目录与文档

见 [PROJECT_TREE.md](PROJECT_TREE.md) 完整文件树、[architecture](docs/architecture.md)、[迁移索引](docs/migration_map.csv)、[数据规范](docs/data_schema.md)、[测试方法](docs/test_methods.md)、[roadmap](docs/roadmap.md) 和 [验证结果](docs/validation.md)。`AGENTS.md` 是 Codex 长期约束，`CONTRIBUTING.md` 是开发流程。

## GitHub & Codex

新建 **Private** 空仓库；检查未发表数据、接线与旧脚本中的本地路径是否允许上传。没有授权的文件不要提交。然后在项目根目录执行：

```bash
git init
git add .
git status
git diff --cached --stat
git commit -m "Initial modular ChipTest platform"
git branch -M main
git remote add origin https://github.com/YOUR-NAME/chip-test-platform.git
git push -u origin main
```

在 Codex 连接该仓库（仅授权此仓库），要求先读 `AGENTS.md`、`docs/architecture.md`、`docs/known_issues.md`、`docs/roadmap.md`，再运行离线测试。在独立 feature 分支工作，通过 PR 和 CI 后合并。不要授权 Codex 实机操作。

未提供授权许可证；此交付不替用户决定开源许可或知识产权归属。建议私有保存，待机构确认后再选择许可证。
