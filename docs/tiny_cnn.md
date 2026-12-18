# 1-Kbit Tiny Binary CNN

本应用存储 340 个二值权重，占用 680 个差分单元。芯片负责权重存储和固定偏置读电流。主机通过 `(I_plus - I_minus) / I_ref` 重建权重，再按各层 fan-in 的平方根归一化并执行 NumPy 卷积、BN、激活、池化和分类。输入为 32×32，Conv1 和 Conv2 的 dilation 与 padding 分别为 3 和 2。FC 接收 16 个输入。计算在主机执行。

## 模型转换与离线验证

将附件解压，令 `MODEL` 指向 `tiny_binary_cnn/improved`。保留该目录的模型 CSV、目标矩阵和 `summary.json`。使用 PyTorch 的机器转换一次，之后在 NI 电脑使用转换得到的 NPZ 和原始 CSV 即可运行 NumPy 推理。

```sh
MODEL=/path/to/tiny_binary_cnn/improved
python -m chiptest.app.tiny_cnn_cli export --model-dir "$MODEL" --output digital.npz
python -m chiptest.app.tiny_cnn_cli evaluate --model-dir "$MODEL" --digital digital.npz --source simulated --output outputs/cnn_eval_001
python -m chiptest.app.tiny_cnn_cli infer --model-dir "$MODEL" --digital digital.npz --source ideal --image digit.png --output outputs/cnn_one_001
```

单张图片转为 32×32 灰度并归一化至 [0, 1]，输入使用亮字暗底。测试集默认读取 improved 的 `test_examples.npz`，也可传入包含 `images`（N×1×32×32）及 `labels` 的 NPZ。附件中默认测试集为 360 张 UCI Optical Digits。模拟模式默认使用附件的 improved 电流矩阵，也接受 `--currents` 指定其他模拟结果。

## 路由、编程和读取

`--mapping` 接受包含 `row_1based,col_1based,device_id` 的 CSV。若已核对 `device_info.csv` 原始行顺序与 32×32 逻辑地址一致，使用 `--row-order`。默认读 680 个权重单元，`read --full-array` 要求完整 1024 个地址。所有地址、器件、DC 路由及适用脉冲路由在操作前预检。

```sh
python -m chiptest.app.tiny_cnn_cli plan --model-dir "$MODEL" --config-dir /path/to/config --mapping physical.csv --output outputs/cnn_plan_001
```

`program` 和 `read` 需要显式选择 `--simulate` 或 `--hardware`。实机模式另外要求 `--confirm-reviewed-wiring --confirm-reviewed-parameters`，应由实验室完成布线、脉冲、读取偏置、保护与初始化审核后使用。配方使用 `[tiny_cnn]`，优先级为 CLI > Recipe > 默认。CLI 参数名用连字符替换配方键的下划线。参数样例见 `configs/recipes/tiny_cnn.toml`。

编程必填 `initial_state`、`state_threshold`、`high_polarity`、`low_polarity`。先固定偏置逐单元确认全部初始为所声明的 H 或 L。漏极电流 ≥ 判决阈值为 H。通过后，仅改变需要变更的单元。H/L 的固定脉冲分别取审核后的 `high_voltage`、`low_voltage` 及显式极性。`positive` 和 `negative` 对应现有 AWG 的栅极正、漏极负及相反极性路径。软件等待请求 `pulse_width` 不控制 AWG 采样时钟。实际波形、脉宽、H/L 可分性和自定义物理参数仍需验证。

编程结束后以独立 `read` 调用采集电流。每个单元记录 `read_repeats` 次漏极及栅极电流，全部成功才对漏极电流取均值。未读取或重复采集中失败的位置在矩阵中是 NaN。漏电保护或清理失败后停止仪器操作。模拟编程输出 `simulated_state.json`，可通过 `read --simulate --simulated-state PATH` 将器件状态传入独立读取调用。

## 实测推理与结果

```sh
python -m chiptest.app.tiny_cnn_cli evaluate --model-dir "$MODEL" --digital digital.npz --source measured --currents outputs/cnn_read_001/current_matrix.csv --output outputs/cnn_measured_eval_001
```

measured 模式检查硬件读取元数据和矩阵 SHA-256，要求全部差分位置获得有限电流。用户可采用训练包中的 `reference_current_A`，或同时传入独立校准得到的 `--reference-current` 与 `--reference-record`。运行保存来源、参数、配置副本、器件日志及当前矩阵。推理输出包含 CSV 概率、准确率与混淆矩阵（评估时）、理论与有效权重及偏差、阵列电流分区和首个输入的卷积特征图。

启用附件回归测试时设置 `CHIPTEST_CNN_IMPROVED="$MODEL"` 并安装 CPU PyTorch。无附件时基础单元测试仍覆盖 NumPy 路径、配方与实测来源校验。
