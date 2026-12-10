# 实验参数手册

ChipTest 的参数按 **CLI 显式参数 > TOML 配方 > 程序默认值** 解析。Python 3.10 使用自动安装的 `tomli`，Python 3.11 及以后使用标准库 `tomllib`。配方支持 `[idvg]` 和 `[ispp]` 两个表，所有键均可省略。出现 `[ispp]` 或指定 `--programming` 时启用 ISPP。每次 ISPP 仍先执行初始 IDVG 和筛选。参数名、类型和数值错误会在运行前报告，配方中被 CLI 覆盖的键也须合法。

## IDVG

| CLI | TOML `[idvg]` | 默认值 | 用途 |
|---|---|---|---|
| `--vg-start` | `vg_start` | −4 V | 正向扫描起点 |
| `--vg-stop` | `vg_stop` | 4 V | 正向扫描终点，须与起点不同 |
| `--vd` | `vd` | 0.5 V | 初始扫描和 ISPP 验证的漏极设定电压 |
| `--points` | `points` | 51 | 每个方向的采样点数，整数且至少为 2 |
| `--sweep-mode` | `sweep_mode` | `dual` | `single` 只扫描一次，`dual` 扫描两次并在回扫时重复终点 |
| `--settling-time` | `settling_time` | 双扫 0.1 s，单扫 0.01 s | 初始 IDVG 每点的软件等待时间，允许 0。双扫另有原有的 0.1 s 扫描前等待 |
| `--target-current` | `target_current` | 100 nA | 初始和验证扫描的恒流法阈值提取目标，输入正数，单位 A |
| `--screening-current` | `screening_current` | 100 nA | 正向末点漏电流读数绝对值的下限，输入非负数，单位 A |

允许升序或降序扫描。筛选比较 `vg_stop` 处的读数。双扫的阈值提取使用正向数据，单扫使用整段数据。模拟跳过实际等待。

## ISPP

| CLI | TOML `[ispp]` | 默认值 | 用途 |
|---|---|---|---|
| `--target` | `target` | `[1.0]` V | 目标阈值，可重复传入 CLI；覆盖时替换整组。配方接受单个数字或数组 |
| `--base-voltage` | `base_voltage` | 9 V | 升高阈值时的初始名义电压，范围 0.5–12 V |
| `--reduction-voltage` | `reduction_voltage` | 6 V | 降低阈值时的初始名义电压幅值，输入正数 |
| `--voltage-step` | `voltage_step` | 0.2 V | 每次调整的正步长。原流程在首个脉冲前就调整一次 |
| `--vt-tolerance` | `vt_tolerance` | 0.05 V | 达标所需的阈值绝对偏差上限，按原逻辑使用严格小于 |
| `--pulse-width` | `pulse_width` | 200 ns | 传给脉冲流程的软件等待请求，输入正数，单位 s |
| `--max-cycles` | `max_cycles` | 1 | 每个目标的最多编程周期数，整数且至少为 1 |
| `--verify-vg-start` | `verify_vg_start` | −2 V | 验证扫描起点 |
| `--verify-vg-stop` | `verify_vg_stop` | 2 V | 验证扫描终点，须与起点不同 |
| `--verify-points` | `verify_points` | 101 | 验证扫描点数，整数且至少为 2 |

验证扫沿用单扫和每点 0.01 s 的默认等待。目标必须有限且非零，保留一位小数后须互异，以确保目标输出目录唯一。多个目标按输入顺序连续执行。名义电压和模拟 CSV 记录用于验证调用流程。模拟驱动每次脉冲都向上移动阈值，幅度固定，无法验证真实的脉冲极性、振幅或器件响应。

`pulse_width` 未配置 AWG 采样率或波形长度。实际脉宽与波形、采样时钟、触发及仪器响应有关，需在实验室另行测量确认。配方和普通 CLI 参数无法覆盖接线、漏电保护、SMU 限流和已有的正向脉冲钳位。由于自定义物理条件尚未完成实机验收，硬件入口只接受既有测量设置及原有的 `--target` 目标选择；其他自定义设置可用于预检和模拟。

## 预览与运行

```sh
python -m chiptest --config-dir configs/example --recipe configs/recipes/ispp.toml --verify-points 85 --dry-run
python -m chiptest --config-dir configs/example --recipe configs/recipes/idvg.toml --points 21 --simulate --output outputs/idvg_recipe_001
python -m chiptest --config-dir configs/example --recipe configs/recipes/ispp.toml --target 1.5 --max-cycles 2 --simulate --device 0 --output outputs/ispp_recipe_001
```

`--dry-run` 输出最终参数和选定器件的路由，即使同时指定 `--simulate` 也不会创建输出目录或加载测量驱动。执行测量时，终端先打印最终参数，然后在全新输出目录写入 `resolved_parameters.toml` 和 `metadata.json`。后者的 `resolved_parameters` 字段与 TOML 参数快照一致。ISPP 快照另含派生的 `verify_vd`、`verify_sweep_mode` 和 `verify_settling_time`，这些字段供追溯，编写输入配方时请使用上表中的键。
