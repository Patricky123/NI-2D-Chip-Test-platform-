# 二维闪存图像存储与读取

输入 PNG、JPG 或 BMP。程序将图像转为灰度后用 Lanczos 缩放至 32×32，灰度大于或等于阈值的像素为 1。反转选项交换 0 和 1。红色对应 1，蓝色对应 0。坐标从零开始，按行优先映射到 `device_info.csv` 的原始行，最多使用 1024 个器件。目标图显示完整输入，读取和错误图中的缺测像素为灰色。

## 运行

```sh
python -m chiptest.app.image_storage_cli --config-dir configs/example --recipe configs/recipes/image_storage.toml --image input.png --dry-run
python -m chiptest.app.image_storage_cli --config-dir configs/example --recipe configs/recipes/image_storage.toml --image input.png --simulate --log-current --output outputs/image_storage_001
```

安装项目后也可使用 `chiptest-image-storage`。默认执行离线预检。实机入口需要显式使用 `--execute-hardware --confirm-reviewed-wiring`，适用已有的实验室授权和现场监督约束。实验开始前，器件应已初始化为逻辑 0。示例布线仅供模拟。

## 参数

优先级从高到低依次为 CLI、配方、默认值。配方使用 `[image_storage]`，键名将下表选项中的连字符替换为下划线。配方中的相对图片路径以配方目录为基准，CLI 中的相对路径以当前目录为基准。

| CLI | 默认值 | 含义 |
|---|---|---|
| `--image` | 必填 | 输入图片路径 |
| `--threshold` | 128 | 灰度阈值，范围 0–255 |
| `--invert` / `--no-invert` | 关闭 | 是否反转二值图 |
| `--program-voltage` | 9 V | 名义 AWG 电压幅值，范围 0.5–12 V |
| `--polarity` | positive | positive 为栅极正、漏极负，negative 为相反极性 |
| `--pulse-width` | 200 ns | 软件等待请求，输入单位为秒 |
| `--pulse-count` | 1 | 每个逻辑 1 像素的固定脉冲次数 |
| `--number-of-samples` | 128000 | AWG 波形采样点数，沿用现有波形生成公式 |
| `--read-vg` | 0 V | 固定读取栅压 |
| `--read-vd` | 0.5 V | 固定读取漏压 |
| `--read-wait` | 0.1 s | 施加读取偏置后的等待时间 |
| `--current-threshold` | 85 nA | 漏极电流绝对值判决阈值，输入单位为 A |
| `--decision` | below | below 在小于阈值时判为 1，above 在大于或等于阈值时判为 1 |
| `--log-current` | 关闭 | 对有符号漏极电流使用对称对数色标 |

未选字线偏置取自对应器件的 `off_gate_voltage`，源偏置沿用现有 DC 路径。先预检全部 DC 路由和逻辑 1 器件所需的 AWG 路由。成功预检后先保存图像和映射，再执行固定脉冲，最后逐个固定偏置读取。不进行 IDVG 扫描或 ISPP 验证。AWG 采样时钟和实际脉宽仍需实验室验证，软件等待时间和名义电压分别记录为请求值。模拟按器件保存合成阈值，现有模拟驱动的每次脉冲均固定向上移动阈值，无法据此推断极性、振幅或脉宽的物理效果。

## 输出和统计

每次运行使用新目录。根目录记录配方解析结果、元数据和配置快照。`raw/` 保存原始尺寸图片的 PNG 副本、目标位矩阵、像素映射、编程日志和读取日志。`processed/` 保存目标矩阵（`target_image.csv`）、读电流、重构位、错误位矩阵和汇总。`figures/` 保存目标、读电流、重构和错误图。

RBER 等于错误位数除以成功读取的有效位数，计算包含编程失败但有效读取的器件。读取覆盖率等于有效读取数除以已映射数。无有效读数时 RBER 为空。失败或未尝试的读取在矩阵中为 NaN。汇总分别报告未映射、编程失败、读取失败以及安全停机后未尝试的数量。出现漏电保护或资源清理失败时停止后续仪器操作，保留已写入的数据。
