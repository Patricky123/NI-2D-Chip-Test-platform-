import csv
import ast
import nidcpower
import niswitch
import nifgen  # 需1.4.8版本
import numpy as np
import matplotlib.pyplot as plt
import os
from time import sleep

import sys
from datetime import datetime
from typing import Dict, List, Tuple, Optional


class ArrayTester:
    """阵列测试参数管理器：解析配置文件，为每个器件生成动态测试参数"""

    def __init__(self, device_file: str, port_switch_file: str, instrument_switch_file: str):
        """初始化，读取配置文件"""
        self.device_file = device_file
        self.device_info_list: List[Dict] = self._read_device_info(device_file)
        self.port_switch_map: Dict[Tuple[str, int], Dict] = self._read_port_switch(port_switch_file)
        self.instrument_switch_map: Dict[Tuple[str, str], Dict] = self._read_instrument_switch(instrument_switch_file)

    def _read_device_info(self, file_path: str) -> List[Dict]:
        """读取器件信息文件：包含器件ID、端口编号、连接仪器等"""
        device_list = []
        with open(file_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                device_list.append({
                    "device_id": int(row["device_id"]),
                    "SL": int(row["SL"]),  # 源线编号
                    "BL": int(row["BL"]),  # 位线编号
                    "WL": int(row["WL"]),  # 字线编号（当前被测）
                    "all_WL": ast.literal_eval(row["all_WL"]),  # 阵列所有字线列表（如[0,1,2,...,31]）
                    # 源极直接接GND（开关矩阵:GND）
                    "source_channel": row["source_channel"],  # 如"PXI1Slot2:GND"
                    # 漏极/栅极源表通道（源表资源:通道号）
                    "drain_dcpower_channel": row["drain_dcpower_channel"],
                    "gate_dcpower_channel": row["gate_dcpower_channel"],
                    # 两个开关矩阵的关断栅压源表通道
                    "off_gate_dcpower_channel1": row["off_gate_dcpower_channel1"],  # 开关矩阵1的关断源表
                    "off_gate_dcpower_channel2": row["off_gate_dcpower_channel2"],  # 开关矩阵2的关断源表
                    # 波形发生器通道配置
                    "waveform_source": row["waveform_source"],  # 源极波形（接GND，如"PXI1Slot2:GND"）
                    "waveform_gate": row["waveform_gate"],  # 栅极波形（波形发生器:通道号）
                    "waveform_drain": row["waveform_drain"],  # 漏极波形（波形发生器:通道号）
                    "off_gate_voltage": float(row["off_gate_voltage"])  # 关断字线的栅压（如-5V）#
                })
        return device_list

    def _read_port_switch(self, file_path: str) -> Dict[Tuple[str, int], Dict]:
        """读取端口-开关映射文件：SL/BL/WL对应的开关资源和输出通道"""
        port_map = {}
        with open(file_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                port_type = row["port_type"]  # 端口类型：SL/BL/WL
                port_num = int(row["port_number"])  # 端口编号（如SL0的编号为0）
                port_map[(port_type, port_num)] = {
                    "switch_resource": row["switch_resource"],  # 开关资源名（如"PXI1Slot2"）
                    "output_channel": row["output_channel"]  # 开关到器件的输出通道（如"c50"）
                }
        return port_map

    def _read_instrument_switch(self, file_path: str) -> Dict[Tuple[str, str], Dict]:
        """使用(仪器通道, 开关矩阵)作联合键，保留同一通道通往多个矩阵的线路。"""
        instrument_map = {}
        with open(file_path, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for row_num, row in enumerate(reader, start=2):
                channel = row["channel"].strip()
                switch_res = row["switch_resource"].strip()
                input_ch = row["input_channel"].strip()
                key = (channel, switch_res)
                if key in instrument_map:
                    raise ValueError(
                        f"instrument_switch_map.csv第{row_num}行重复定义了线路: {key}"
                    )
                instrument_map[key] = {
                    "switch_resource": switch_res,
                    "input_channel": input_ch
                }
        return instrument_map

    def _instrument_at(self, channel: str, switch_res: str, required: bool = True):
        """只查询指定矩阵上的通道，不跨矩阵借用r*/b*r*名称。"""
        result = self.instrument_switch_map.get((channel, switch_res))
        if result is None and required:
            raise ValueError(
                f"缺少物理接线: {channel} -> {switch_res}; "
                "请检查instrument_switch_map.csv与实际接线，不能仅通过改CSV伪造线路。"
            )
        return result

    def get_device_test_config(self, device_id: int) -> Dict:
        """为指定器件生成完整测试配置（供DeviceTester使用）"""
        # 获取当前器件基础信息
        current_device = next(d for d in self.device_info_list if d["device_id"] == device_id)
        SL, BL, WL = current_device["SL"], current_device["BL"], current_device["WL"]
        all_WL = current_device["all_WL"]
        off_WL_list = [wl for wl in all_WL if wl != WL]  # 关断字线列表（排除当前被测WL）

        # 解析被测端口的开关映射
        sl_switch_info = self.port_switch_map[("SL", SL)]
        bl_switch_info = self.port_switch_map[("BL", BL)]
        wl_switch_info = self.port_switch_map[("WL", WL)]

        # DC测量：仪器输入必须属于器件端口所在的同一开关矩阵。
        source_info = self._instrument_at(current_device["source_channel"],
                                          sl_switch_info["switch_resource"])
        drain_info = self._instrument_at(current_device["drain_dcpower_channel"],
                                         bl_switch_info["switch_resource"])
        gate_info = self._instrument_at(current_device["gate_dcpower_channel"],
                                        wl_switch_info["switch_resource"])

        # 脉冲测量的两路信号单独核对。不存在的物理线路标为None，
        # 允许先做DC IDVG，但在切换到脉冲模式时明确报错。
        waveform_source_info = self._instrument_at(current_device["waveform_source"],
                                                    sl_switch_info["switch_resource"])
        waveform_gate_info = self._instrument_at(current_device["waveform_gate"],
                                                  wl_switch_info["switch_resource"], required=False)
        waveform_drain_info = self._instrument_at(current_device["waveform_drain"],
                                                   bl_switch_info["switch_resource"], required=False)

        # 未选WL关断：仅允许使用当前开关矩阵中真实存在的off-gate源表线路。
        off_wl_switch_groups = {}
        off_gate_candidates = [current_device["off_gate_dcpower_channel1"],
                               current_device["off_gate_dcpower_channel2"]]
        for wl in off_WL_list:
            wl_switch = self.port_switch_map[("WL", wl)]
            switch_res = wl_switch["switch_resource"]
            candidates = [(ch, self._instrument_at(ch, switch_res, required=False))
                          for ch in off_gate_candidates]
            candidates = [(ch, info) for ch, info in candidates if info is not None]
            if not candidates:
                raise ValueError(
                    f"关断WL{wl}位于{switch_res}，但ch2/ch3没有到该矩阵的接线；"
                    "必须先核对硬件，不能静默跳过关断WL。"
                )
            off_gate_channel, off_info = candidates[0]
            group = off_wl_switch_groups.setdefault(
                switch_res, {"output_channels": [],
                             "off_gate_channel": off_gate_channel,
                             "input_channel": off_info["input_channel"]}
            )
            group["output_channels"].append(wl_switch["output_channel"])

        # 组装完整配置
        return {
            "device_id": device_id,
            "off_gate_voltage": current_device["off_gate_voltage"],
            "test_port_config": {  # 被测端口（SL/BL/WL）的开关配置
                "SL": {
                    "switch_resource": sl_switch_info["switch_resource"],
                    "output_channel": sl_switch_info["output_channel"],
                    "input_channel": source_info["input_channel"]  # 源极接GND的输入通道
                },
                "BL": {
                    "switch_resource": bl_switch_info["switch_resource"],
                    "output_channel": bl_switch_info["output_channel"],
                    "dcpower_input_channel": drain_info["input_channel"],
                    "waveform_drain_input": (waveform_drain_info["input_channel"] if waveform_drain_info else None)
                },
                "WL": {
                    "switch_resource": wl_switch_info["switch_resource"],
                    "output_channel": wl_switch_info["output_channel"],
                    "dcpower_input_channel": gate_info["input_channel"],
                    "waveform_gate_input": (waveform_gate_info["input_channel"] if waveform_gate_info else None),  # 栅极波形输入
                }
            },
            "off_wl_config": off_wl_switch_groups,  # 关断WL的开关配置（按资源分组+对应关断源表）
            "instrument_config": {
            "drain_dcpower": {
                "resource": current_device["drain_dcpower_channel"].split(":")[0],
                # 提取通道号并去除"ch"前缀（如"ch1"→"1"）
                "channel": current_device["drain_dcpower_channel"].split(":")[1].replace("ch", "")
            },
            "gate_dcpower": {
                "resource": current_device["gate_dcpower_channel"].split(":")[0],
                "channel": current_device["gate_dcpower_channel"].split(":")[1].replace("ch", "")
            },
            "off_gate_dcpower1": {
                "resource": current_device["off_gate_dcpower_channel1"].split(":")[0],
                "channel": current_device["off_gate_dcpower_channel1"].split(":")[1].replace("ch", "")
            },
            "off_gate_dcpower2": {
                "resource": current_device["off_gate_dcpower_channel2"].split(":")[0],
                "channel": current_device["off_gate_dcpower_channel2"].split(":")[1].replace("ch", "")
            },
            "waveform": {
                "source": {
                    "switch_resource": waveform_source_info["switch_resource"],
                    "input_channel": waveform_source_info["input_channel"]
                },
                "gate": {
                    "resource": current_device["waveform_gate"].split(":")[0],
                    "channel": current_device["waveform_gate"].split(":")[1].replace("ch", "")
                },
                "drain": {
                    "resource": current_device["waveform_drain"].split(":")[0],
                    "channel": current_device["waveform_drain"].split(":")[1].replace("ch", "")
                }
            }
        }
    }

    def get_all_device_ids(self) -> List[int]:
        """获取所有待测器件ID列表"""
        return [d["device_id"] for d in self.device_info_list]


class DeviceTester:
    """器件测试器：接收ArrayTester的动态参数，执行IDVG双扫和ISPP多态编程"""

    def __init__(self, array_device_config: Dict, base_data_dir: str = "array_device_data"):
        """初始化：从ArrayTester传入的配置中提取参数"""
        self.array_config = array_device_config
        self.device_id = self.array_config["device_id"]
        self.base_data_dir = base_data_dir

        # 从配置中提取核心参数
        self.test_port_config = self.array_config["test_port_config"]
        self.off_wl_config = self.array_config["off_wl_config"]
        self.instrument_config = self.array_config["instrument_config"]
        self.off_gate_voltage = self.array_config["off_gate_voltage"]

        # 资源会话管理（多开关/多源表/多波形发生器）
        self.switch_sessions: Dict[str, niswitch.Session] = {}  # {开关资源: 会话}
        self.dcpower_sessions: Dict[str, nidcpower.Session] = {}  # {源表资源: 会话}
        self.waveform_sessions: Dict[str, nifgen.Session] = {}  # {波形发生器资源: 会话}

        # 数据目录初始化（含器件ID）
        self.single_device_ispp_dir = os.path.join(self.base_data_dir, f"device_{self.device_id}_ispp")
        self.pre_ispp_test_dir = os.path.join(self.single_device_ispp_dir, "pre_ispp_test")
        os.makedirs(self.pre_ispp_test_dir, exist_ok=True)

        # ISPP测试参数（可根据需求调整）
        self.target_current = 1e-7  # 阈值提取的目标电流
        self.gate_current_limit = 1e-5  # 栅极电流异常阈值
        self.base_voltage = 9.0  # 基础编程电压（提高阈值用）
        self.fixed_reduction_voltage = 6.0  # 固定降低阈值电压
        self.vt_shift_compliance = 0.05  # 阈值达标容差（V）
        self.program_pulse_width = 2e-7  # 脉冲宽度（秒）
        self.program_duty_cycle = 0.5  # 占空比
        self.max_program_cycles = 1  # 最大编程周期
        self.NUMBER_OF_SAMPLES = 128000  # 波形采样数
        self.POSITIVE_WAVE = [1 if x < (self.NUMBER_OF_SAMPLES / 1000) else 0 for x in range(self.NUMBER_OF_SAMPLES)]
        self.NEGATIVE_WAVE = [-1 if x < (self.NUMBER_OF_SAMPLES / 1000) else 0 for x in range(self.NUMBER_OF_SAMPLES)]

        # 数据存储
        self.all_data = {}
        self.pre_ispp_dualsweep_data = None
        self.current_target_vt = None
        self.target_data_dir = None

    def init_target_data(self, target_vt):
        """初始化当前目标态的数据目录和存储结构"""
        self.current_target_vt = target_vt
        target_key = f"target_{target_vt:.1f}V"
        self.target_data_dir = os.path.join(self.single_device_ispp_dir, f"target_{target_vt:.1f}V")
        os.makedirs(self.target_data_dir, exist_ok=True)

        if target_key not in self.all_data:
            self.all_data[target_key] = {
                'idvg_data': [],  # (周期, IDVG数据)
                'pulse_threshold_data': []  # (周期, 栅压, 源漏压, 电压和, 阈值)
            }
        print(f"器件{self.device_id} - 目标态{target_vt}V数据目录: {self.target_data_dir}")

    def _get_switch_session(self, switch_resource: str) -> niswitch.Session:
        """获取开关会话（缓存复用，支持多开关）"""
        if switch_resource not in self.switch_sessions:
            try:
                session = niswitch.Session(switch_resource)
                self.switch_sessions[switch_resource] = session
                print(f"器件{self.device_id} - 连接开关: {switch_resource}")
            except Exception as e:
                raise RuntimeError(f"开关{switch_resource}连接失败: {str(e)}")
        return self.switch_sessions[switch_resource]

    def _get_dcpower_session(self, dcpower_resource: str) -> nidcpower.Session:
        """获取源表会话（缓存复用，支持多源表）"""
        if dcpower_resource not in self.dcpower_sessions:
            try:
                session = nidcpower.Session(dcpower_resource)
                self.dcpower_sessions[dcpower_resource] = session
                print(f"器件{self.device_id} - 连接源表: {dcpower_resource}")
            except Exception as e:
                raise RuntimeError(f"源表{dcpower_resource}连接失败: {str(e)}")
        return self.dcpower_sessions[dcpower_resource]

    def _get_waveform_session(self, waveform_resource: str, channels: List[str]) -> nifgen.Session:
        """获取波形发生器会话（缓存复用，支持多波形发生器）"""
        key = f"{waveform_resource}:{','.join(channels)}"
        if key not in self.waveform_sessions:
            try:
                session = nifgen.Session(
                    waveform_resource,
                    channel_name=','.join(channels)
                )
                self.waveform_sessions[key] = session
                print(f"器件{self.device_id} - 连接波形发生器: {waveform_resource}（通道{','.join(channels)}）")
            except Exception as e:
                raise RuntimeError(f"波形发生器{waveform_resource}连接失败: {str(e)}")
        return self.waveform_sessions[key]

    def configure_off_WL(self):
        """配置所有关断WL：按开关矩阵连接对应的关断源表并施加电压"""
        print(f"器件{self.device_id} - 配置关断WL（共{len(self.off_wl_config)}个开关资源）")

        # 为每个开关矩阵配置关断WL
        for switch_res, config in self.off_wl_config.items():
            switch_session = self._get_switch_session(switch_res)
            switch_session.disconnect_all()
            for wl_ch in config["output_channels"]:
                switch_session.connect(
                    config["input_channel"],  # 关断源表到开关的输入通道
                    wl_ch  # 开关到关断WL的输出通道
                )
                #print(switch_session.get_path(config["input_channel"],wl_ch))
            print(
                f"开关矩阵{switch_res} - 关断WL配置完成（电压：{self.off_gate_voltage}V，数量：{len(config['output_channels'])}）")



    def configure_switch_for_measurement(self):
        """配置开关为测量模式（源极接GND，漏极/栅极接源表）
        返回：True-配置成功，False-配置失败
        """
        try:
            print(f"器件{self.device_id} - 配置测量模式开关")
            sl_config = self.test_port_config["SL"]
            bl_config = self.test_port_config["BL"]
            wl_config = self.test_port_config["WL"]

            # 1. 验证开关矩阵资源是否存在（避免空配置）
            if not all([sl_config.get("switch_resource"),
                       bl_config.get("switch_resource"),
                       wl_config.get("switch_resource")]):
                raise ValueError("测量模式开关配置缺失（switch_resource为空）")

            # 打印用于实际connect()的三条路线，便于现场排查。
            for label, route, input_key in [
                ("SL", sl_config, "input_channel"),
                ("BL", bl_config, "dcpower_input_channel"),
                ("WL", wl_config, "dcpower_input_channel"),
            ]:
                print(f"器件{self.device_id} - {label}路由: "
                      f"{route['switch_resource']} "
                      f"{route[input_key]} -> {route['output_channel']}")

            # 2. 获取开关会话（若连接失败会触发异常）
            try:
                sl_switch = self._get_switch_session(sl_config["switch_resource"])
                bl_switch = self._get_switch_session(bl_config["switch_resource"])
                wl_switch = self._get_switch_session(wl_config["switch_resource"])
            except Exception as e:
                raise RuntimeError(f"开关矩阵连接失败: {str(e)}")

            # 3. 执行开关操作（断开所有连接→建立新连接）
            try:
                # 断开所有现有连接（避免残留连接干扰）
                sl_switch.disconnect_all()
                bl_switch.disconnect_all()
                wl_switch.disconnect_all()
                self.configure_off_WL()

                # 建立测量模式连接
                sl_switch.connect(
                    sl_config["input_channel"],  # ,源极接GND的输入通道'r5',#
                    sl_config["output_channel"]  # 源极到器件的输出通道'c50'#
                )
                #print(sl_switch.get_path(sl_config["input_channel"], sl_config["output_channel"]))
                bl_switch.connect(
                    bl_config["dcpower_input_channel"],  # 漏极接源表的输入通道'r4',#
                    bl_config["output_channel"]          # 漏极到器件的输出通道'c58'#
                )
                #print(bl_switch.get_path(bl_config["dcpower_input_channel"],bl_config["output_channel"]))
                wl_switch.connect(
                    wl_config["dcpower_input_channel"],  # 栅极接源表的输入通道'r3',#
                    wl_config["output_channel"]          # 栅极到器件的输出通道'c48'#
                )
                #print(wl_switch.get_path(wl_config["dcpower_input_channel"],wl_config["output_channel"] ))
            except Exception as e:
                raise RuntimeError(f"开关矩阵连接配置失败: {str(e)}")
            #print(wl_switch.get_path('r5','c30'))
            #print(niswitch.Session('2532_16_32').get_path('r1', 'c5'))
            # 4. 配置漏极/栅极源表参数（确保源表状态正常）
                #             # 获取当前开关矩阵对应的关断源表
            off_gate_dcp_config1 = self.instrument_config["off_gate_dcpower1"]
            off_gate_dcp_config2 = self.instrument_config["off_gate_dcpower2"]
                # off_gate_dcp_session.output_enabled = True
            drain_dcp = self.instrument_config["drain_dcpower"]
            gate_dcp = self.instrument_config["gate_dcpower"]
            print(off_gate_dcp_config1,off_gate_dcp_config2,drain_dcp,gate_dcp)
            try:
                # 配置关断源表参数
                off_gate_dcp_session1 = self._get_dcpower_session(off_gate_dcp_config1["resource"])
                off_gate_dcp_session1.channels[off_gate_dcp_config1["channel"]].abort()
                off_gate_dcp_session1.channels[off_gate_dcp_config1["channel"]].source_mode = nidcpower.SourceMode.SINGLE_POINT
                off_gate_dcp_session1.channels[off_gate_dcp_config1["channel"]].voltage_level = self.off_gate_voltage
                off_gate_dcp_session1.channels[off_gate_dcp_config1["channel"]].current_limit = 1e-6
                off_gate_dcp_session1.channels[off_gate_dcp_config1["channel"]].current_limit_range = 1e-6

                off_gate_dcp_session1.channels[off_gate_dcp_config1["channel"]].initiate()

                off_gate_dcp_session2 = self._get_dcpower_session(off_gate_dcp_config2["resource"])
                off_gate_dcp_session2.channels[off_gate_dcp_config2["channel"]].abort()
                off_gate_dcp_session2.channels[off_gate_dcp_config2["channel"]].source_mode = nidcpower.SourceMode.SINGLE_POINT
                off_gate_dcp_session2.channels[off_gate_dcp_config2["channel"]].voltage_level = self.off_gate_voltage
                off_gate_dcp_session2.channels[off_gate_dcp_config2["channel"]].current_limit = 1e-6
                off_gate_dcp_session2.channels[off_gate_dcp_config2["channel"]].current_limit_range = 1e-6

                off_gate_dcp_session2.channels[off_gate_dcp_config2["channel"]].initiate()
                # 漏极源表配置
                drain_session = self._get_dcpower_session(drain_dcp["resource"])
                drain_session.channels[drain_dcp["channel"]].abort()  # 终止可能的运行状态
                drain_session.channels[drain_dcp["channel"]].source_mode = nidcpower.SourceMode.SINGLE_POINT
                drain_session.channels[drain_dcp["channel"]].voltage_level = 0.0
                drain_session.channels[drain_dcp["channel"]].current_limit = 1e-4
                drain_session.channels[drain_dcp["channel"]].current_limit_range = 1e-4
                drain_session.channels[drain_dcp["channel"]].voltage_limit = 10.0
                #drain_session.abort()
                drain_session.channels[drain_dcp["channel"]].initiate()
                #专门为4_32阵列设计的源表启动，用于充当SL
                gnd_session = self._get_dcpower_session('PXIe-4163')
                gnd_session.channels[19].abort()
                gnd_session.channels[19].source_mode = nidcpower.SourceMode.SINGLE_POINT
                gnd_session.channels[19].voltage_level = 0.1
                gnd_session.channels[19].current_limit = 1e-4
                gnd_session.channels[19].current_limit_range = 1e-4
                gnd_session.channels[19].voltage_limit = 10.0
                # gate_session.abort()
                gnd_session.channels[19].initiate()
                # 栅极源表配置
                gate_session = self._get_dcpower_session(gate_dcp["resource"])
                gate_session.channels[gate_dcp["channel"]].abort()  # 终止可能的运行状态
                gate_session.channels[gate_dcp["channel"]].source_mode = nidcpower.SourceMode.SINGLE_POINT
                gate_session.channels[gate_dcp["channel"]].voltage_level = 0.0
                gate_session.channels[gate_dcp["channel"]].current_limit = 1e-6
                gate_session.channels[gate_dcp["channel"]].current_limit_range = 1e-6
                gate_session.channels[gate_dcp["channel"]].voltage_limit = 10.0
                #gate_session.abort()
                gate_session.channels[gate_dcp["channel"]].initiate()
            except Exception as e:
                raise RuntimeError(f"源表配置失败: {str(e)}")

            sleep(0.5)
            print(f"器件{self.device_id} - 测量模式配置成功")
            return True

        except Exception as e:
            print(f"器件{self.device_id} - 测量模式配置失败: {str(e)}")
            # 失败时尝试断开所有开关连接，避免影响后续操作
            self._safe_disconnect_switches()
            return False

    def configure_switch_for_programming(self):
        """配置开关为编程模式（源极接GND，栅极/漏极接波形发生器）
        返回：True-配置成功，False-配置失败
        """
        try:
            print(f"器件{self.device_id} - 配置编程模式开关")
            sl_config = self.test_port_config["SL"]
            bl_config = self.test_port_config["BL"]
            wl_config = self.test_port_config["WL"]
            waveform_source_config = self.instrument_config["waveform"]["source"]

            # 编程需要栅极与漏极各有独立的AWG信号路径。
            if not wl_config.get("waveform_gate_input") or not bl_config.get("waveform_drain_input"):
                print(f"器件{self.device_id} - 编程模式不可用: "
                      f"WL波形行={wl_config.get('waveform_gate_input')}, "
                      f"BL波形行={bl_config.get('waveform_drain_input')}。"
                      "请核实物理接线后再编程。")
                return False
            if (wl_config["switch_resource"] == bl_config["switch_resource"] and
                    wl_config["waveform_gate_input"] == bl_config["waveform_drain_input"]):
                print(f"器件{self.device_id} - 编程模式不可用: "
                      "WL与BL在同一矩阵内共用AWG输入行，无法施加两路独立脉冲。")
                return False

            # 1. 验证开关矩阵资源是否存在
            if not all([sl_config.get("switch_resource"),
                        bl_config.get("switch_resource"),
                        wl_config.get("switch_resource"),
                        waveform_source_config.get("switch_resource")]):
                raise ValueError("编程模式开关配置缺失（switch_resource为空）")

            # 2. 获取开关会话（若连接失败会触发异常）
            try:
                sl_switch = self._get_switch_session(sl_config["switch_resource"])
                bl_switch = self._get_switch_session(bl_config["switch_resource"])
                wl_switch = self._get_switch_session(wl_config["switch_resource"])
            except Exception as e:
                raise RuntimeError(f"开关矩阵连接失败: {str(e)}")

            # 3. 执行开关操作（断开所有连接→建立新连接）
            try:
                # 断开所有现有连接
                sl_switch.disconnect_all()
                bl_switch.disconnect_all()
                wl_switch.disconnect_all()

                # 建立编程模式连接
                sl_switch.connect(
                    waveform_source_config["input_channel"],  # 源极接GND的输入通道
                    sl_config["output_channel"]  # 源极到器件的输出通道
                )
                bl_switch.connect(
                    bl_config["waveform_drain_input"],  # 漏极接波形发生器的输入通道（BL所在矩阵）
                    bl_config["output_channel"]  # 漏极到器件的输出通道
                )
                wl_switch.connect(
                    wl_config["waveform_gate_input"],  # 栅极接波形发生器的输入通道
                    wl_config["output_channel"]  # 栅极到器件的输出通道
                )
            except Exception as e:
                raise RuntimeError(f"开关矩阵连接配置失败: {str(e)}")

            print(f"器件{self.device_id} - 编程模式配置成功")
            return True

        except Exception as e:
            print(f"器件{self.device_id} - 编程模式配置失败: {str(e)}")
            # 失败时尝试断开所有开关连接
            self._safe_disconnect_switches()
            return False

    def _safe_disconnect_switches(self):
        """安全断开所有开关连接（用于配置失败后的清理）"""
        try:
            for switch_res, session in self.switch_sessions.items():
                session.disconnect_all()
            print(f"器件{self.device_id} - 开关连接已安全断开")
        except Exception as e:
            print(f"器件{self.device_id} - 开关断开失败: {str(e)}")

    def connect_all_instruments(self):
        """连接所有仪器（含关断WL配置）"""
        try:
            self.configure_off_WL()  # 配置关断WL

            # 连接漏极/栅极源表
            drain_dcp = self.instrument_config["drain_dcpower"]
            gate_dcp = self.instrument_config["gate_dcpower"]
            self._get_dcpower_session(drain_dcp["resource"])
            self._get_dcpower_session(gate_dcp["resource"])

            # 连接两个关断源表
            off1_dcp = self.instrument_config["off_gate_dcpower1"]
            off2_dcp = self.instrument_config["off_gate_dcpower2"]
            self._get_dcpower_session(off1_dcp["resource"])
            self._get_dcpower_session(off2_dcp["resource"])

            # 连接波形发生器（栅极和漏极）
            waveform_gate = self.instrument_config["waveform"]["gate"]
            waveform_drain = self.instrument_config["waveform"]["drain"]
            if waveform_gate["resource"] == waveform_drain["resource"]:
                # 同一波形发生器的不同通道
                self._get_waveform_session(
                    waveform_gate["resource"],
                    [waveform_gate["channel"], waveform_drain["channel"]]
                )
            else:
                # 不同波形发生器
                self._get_waveform_session(waveform_gate["resource"], [waveform_gate["channel"]])
                self._get_waveform_session(waveform_drain["resource"], [waveform_drain["channel"]])

            print(f"器件{self.device_id} - 所有仪器连接完成")
            return True
        except Exception as e:
            print(f"器件{self.device_id} - 仪器连接失败: {str(e)}")
            self.close_all_instruments()
            return False

    def check_gate_current(self, gate_current):
        """检查栅极电流是否异常，异常则终止程序"""
        if abs(gate_current) > self.gate_current_limit:
            error_msg = f"器件{self.device_id} - 栅极电流异常: {gate_current:.2e}A（超过阈值{self.gate_current_limit:.2e}A）"
            print(error_msg)
            self.close_all_instruments()
            raise RuntimeError(error_msg)  # 抛出异常


    def get_current_time(self):
        """返回当前时间字符串"""
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def extract_threshold_voltage(self, idvg_data):
        """从IDVG数据中提取阈值电压（恒定电流法）"""
        if not idvg_data:
            print(f"器件{self.device_id} - 无IDVG数据提取阈值")
            return None
        try:
            # 双扫数据取正向部分
            if idvg_data['sweep_type'] == 'dual':
                ids = idvg_data['id'][:idvg_data['forward_points']]
                vgs = idvg_data['vg'][:idvg_data['forward_points']]
            else:
                ids = idvg_data['id']
                vgs = idvg_data['vg']

            # 找到最接近目标电流的点并插值
            target_idx = np.argmin(np.abs(ids - self.target_current))
            if target_idx in [0, len(ids) - 1]:
                return vgs[target_idx]
            vg1, vg2 = vgs[target_idx - 1], vgs[target_idx]
            id1, id2 = ids[target_idx - 1], ids[target_idx]
            vt = vg1 + (self.target_current - id1) * (vg2 - vg1) / (id2 - id1)
            print(f"器件{self.device_id} - 周期{idvg_data['cycle']} 阈值电压: {vt:.4f}V")
            return vt
        except Exception as e:
            print(f"器件{self.device_id} - 阈值提取失败: {str(e)}")
            return None

    def sweep_idvg(self, start_vg=-5, stop_vg=5, num_points=101, vd=1, cycle=0, save_dir=None):
        """单方向扫描IDVG曲线"""
        off_gate_dcp_config1 = self.instrument_config["off_gate_dcpower1"]
        off_gate_dcp_config2 = self.instrument_config["off_gate_dcpower2"]
        drain_dcp = self.instrument_config["drain_dcpower"]
        gate_dcp = self.instrument_config["gate_dcpower"]
        off_gate_dcp_session1 = self._get_dcpower_session(off_gate_dcp_config1["resource"])
        off_gate_dcp_session2 = self._get_dcpower_session(off_gate_dcp_config2["resource"])
        drain_session = self._get_dcpower_session(drain_dcp["resource"])
        gate_session = self._get_dcpower_session(gate_dcp["resource"])
        gnd_session = self._get_dcpower_session('PXIe-4163')

        # 支持传入自定义目录
        save_dir = save_dir if save_dir else self.target_data_dir
        if not save_dir:
            print(f"器件{self.device_id} - 未指定保存目录")
            return None

        try:
            vg_values = np.linspace(start_vg, stop_vg, num_points)
            id_values, ig_values = [], []
            print(f"器件{self.device_id} - IDVG单扫（周期{cycle}）: Vg[{start_vg},{stop_vg}]V, Vd={vd}V")

            # 初始化源表输出（源极已接GND）
            drain_session.output_enabled = True
            gate_session.output_enabled = True
            off_gate_dcp_session1.output_enabled = True
            off_gate_dcp_session2.output_enabled = True
            gnd_session.output_enabled = True
            gnd_session.channels[19].voltage_level = 0.1
            off_gate_dcp_session1.channels[off_gate_dcp_config1["channel"]].voltage_level = self.off_gate_voltage
            off_gate_dcp_session2.channels[off_gate_dcp_config2["channel"]].voltage_level = self.off_gate_voltage
            drain_session.channels[drain_dcp["channel"]].voltage_level = vd

            # 扫描栅压并测量
            for vg in vg_values:
                gate_session.channels[gate_dcp["channel"]].voltage_level = vg
                sleep(0.01)
                id_meas = drain_session.channels[drain_dcp["channel"]].measure(nidcpower.MeasurementTypes.CURRENT)
                ig_meas = gate_session.channels[gate_dcp["channel"]].measure(nidcpower.MeasurementTypes.CURRENT)
                id_values.append(id_meas)
                ig_values.append(ig_meas)
                self.check_gate_current(ig_meas)
                print(f"Vg={vg:.2f}V, Id={id_meas:.6e}A, Ig={ig_meas:.6e}A", end='\r')

            # 关闭输出并整理数据
            drain_session.output_enabled = False
            gate_session.output_enabled = False
            off_gate_dcp_session1.output_enabled = False
            off_gate_dcp_session2.output_enabled = False
            gnd_session.output_enabled = False
            print("\nIDVG单扫完成")

            idvg_data = {
                'vg': vg_values, 'id': np.array(id_values), 'ig': np.array(ig_values),
                'vd': vd, 'sweep_type': 'single', 'cycle': cycle, 'target_vt': self.current_target_vt
            }

            # 保存数据和图像到指定目录
            idvg_filename = os.path.join(save_dir, f"idvg_cycle_{cycle}.csv")
            self.save_idvg_data(idvg_data, idvg_filename)
            plot_filename = os.path.join(save_dir, f"idvg_cycle_{cycle}.png")
            self.plot_idvg_curve(idvg_data, plot_filename)

            # 存储到全局数据（编程前的 current_target_vt 可能为空，需加保护）
            if self.current_target_vt is not None:
                target_key = f"target_{self.current_target_vt:.1f}V"
                if target_key in self.all_data:
                    self.all_data[target_key]['idvg_data'].append((cycle, idvg_data))
            return idvg_data
        except Exception as e:
            print(f"器件{self.device_id} - IDVG单扫失败: {str(e)}")
            return None

    def dualsweep_idvg(self, start_vg=-2, stop_vg=2, num_points=50, vd=0.1, cycle=0, filename_suffix="", save_dir=None):
        """双方向扫描IDVG曲线（正向+反向）"""
        off_gate_dcp_config1 = self.instrument_config["off_gate_dcpower1"]
        off_gate_dcp_config2 = self.instrument_config["off_gate_dcpower2"]
        drain_dcp = self.instrument_config["drain_dcpower"]
        gate_dcp = self.instrument_config["gate_dcpower"]
        off_gate_dcp_session1 = self._get_dcpower_session(off_gate_dcp_config1["resource"])
        off_gate_dcp_session2 = self._get_dcpower_session(off_gate_dcp_config2["resource"])
        drain_session = self._get_dcpower_session(drain_dcp["resource"])
        gate_session = self._get_dcpower_session(gate_dcp["resource"])
        gnd_session = self._get_dcpower_session('PXIe-4163')
        save_dir = save_dir if save_dir else self.target_data_dir
        if not save_dir:
            print(f"器件{self.device_id} - 未指定保存目录")
            return None

        try:
            # 生成正向和反向扫描电压
            vg_forward = np.linspace(start_vg, stop_vg, num_points)
            vg_backward = np.linspace(stop_vg, start_vg, num_points)
            vg_values = np.concatenate((vg_forward, vg_backward))
            id_values, ig_values, ig_off1_values, ig_off2_values = [], [], [], []
            print(f"器件{self.device_id} - IDVG双扫（周期{cycle}）: Vg[{start_vg}→{stop_vg}→{start_vg}]V, Vd={vd}V")

            # 初始化源表输出（源极已接GND）
            drain_session.output_enabled = True
            gate_session.output_enabled = True
            off_gate_dcp_session1.output_enabled = True
            off_gate_dcp_session2.output_enabled = True
            gnd_session.output_enabled = True
            gnd_session.channels[19].voltage_level = 0.1
            off_gate_dcp_session1.channels[off_gate_dcp_config1["channel"]].voltage_level = self.off_gate_voltage
            off_gate_dcp_session2.channels[off_gate_dcp_config2["channel"]].voltage_level = self.off_gate_voltage
            drain_session.channels[drain_dcp["channel"]].voltage_level = vd
            sleep(0.1)

            # 扫描栅压并测量
            for vg in vg_values:
                gate_session.channels[gate_dcp["channel"]].voltage_level = vg
                sleep(0.1)
                id_meas = drain_session.channels[drain_dcp["channel"]].measure(nidcpower.MeasurementTypes.CURRENT)
                ig_meas = gate_session.channels[gate_dcp["channel"]].measure(nidcpower.MeasurementTypes.CURRENT)
                ig_off1_meas = off_gate_dcp_session1.channels[off_gate_dcp_config1["channel"]].measure(nidcpower.MeasurementTypes.CURRENT)
                ig_off2_meas = off_gate_dcp_session2.channels[off_gate_dcp_config2["channel"]].measure(nidcpower.MeasurementTypes.CURRENT)
                id_values.append(id_meas)
                ig_values.append(ig_meas)
                ig_off1_values.append(ig_off1_meas)
                ig_off2_values.append(ig_off2_meas)
                self.check_gate_current(ig_meas)
                print(f"Vg={vg:.2f}V, Id={id_meas:.6e}A, Ig={ig_meas:.6e}A", end='\r')

            # 关闭输出并整理数据
            drain_session.output_enabled = False
            gate_session.output_enabled = False
            off_gate_dcp_session1.output_enabled = False
            off_gate_dcp_session2.output_enabled = False
            gnd_session.output_enabled = False
            #gate_session.abort()
            #drain_session.abort()
            print("\nIDVG双扫完成")

            idvg_data = {
                'vg': vg_values, 'id': np.array(id_values), 'ig': np.array(ig_values), 'ig_off1': np.array(ig_off1_values), 'ig_off2': np.array(ig_off2_values),
                'vd': vd, 'sweep_type': 'dual', 'forward_points': num_points,
                'cycle': cycle, 'target_vt': self.current_target_vt if self.current_target_vt else 'pre_ispp'
            }

            # 保存数据和图像
            suffix = f"_{filename_suffix}" if filename_suffix else ""
            idvg_filename = os.path.join(save_dir, f"idvg_dual_cycle_{cycle}{suffix}.csv")
            self.save_idvg_data(idvg_data, idvg_filename)
            plot_filename = os.path.join(save_dir, f"idvg_dual_cycle_{cycle}{suffix}.png")
            self.plot_idvg_curve(idvg_data, plot_filename)

            # 存储数据
            if not self.current_target_vt:
                self.pre_ispp_dualsweep_data = idvg_data
            else:
                target_key = f"target_{self.current_target_vt:.1f}V"
                if target_key in self.all_data:
                    self.all_data[target_key]['idvg_data'].append((cycle, idvg_data))
            return idvg_data
        except Exception as e:
            print(f"器件{self.device_id} - IDVG双扫失败: {str(e)}")
            return None

    def pre_ispp_dualsweep_test(self, start_vg=-2, stop_vg=2, num_points=101, vd=1):
        """ISPP编程前执行IDVG双扫测试"""
        try:
            print(f"\n器件{self.device_id} - 开始ISPP前IDVG双扫测试")
            if not self.configure_switch_for_measurement():
                print(f"器件{self.device_id} - 开关配置失败，取消IDVG测试")
                return False
            idvg_data = self.dualsweep_idvg(
                start_vg=start_vg, stop_vg=stop_vg, num_points=num_points, vd=vd,
                cycle=0, filename_suffix="pre_ispp", save_dir=self.pre_ispp_test_dir
            )
            if idvg_data is None:
                print(f"器件{self.device_id} - IDVG扫描未完成，不标记为成功")
                return False

            # 提取并保存初始阈值
            if self.pre_ispp_dualsweep_data:
                initial_vt = self.extract_threshold_voltage(self.pre_ispp_dualsweep_data)
                if initial_vt:
                    vt_filename = os.path.join(self.pre_ispp_test_dir, "initial_threshold_voltage.txt")
                    with open(vt_filename, 'w', encoding='utf-8') as f:
                        f.write(f"器件{self.device_id} - ISPP前初始阈值电压: {initial_vt:.6f}V\n")
                        f.write(f"测量时间: {self.get_current_time()}\n")
                        f.write(f"目标电流: {self.target_current:.2e}A\n")
                    print(f"初始阈值保存至: {vt_filename}")
            print("ISPP前双扫测试完成")
            return True
        except Exception as e:
            print(f"器件{self.device_id} - ISPP前双扫失败: {str(e)}")
            return False

    def configure_waveform_generator(self, increase_threshold):
        """配置波形发生器（栅极和漏极通道）"""
        waveform_gate = self.instrument_config["waveform"]["gate"]
        waveform_drain = self.instrument_config["waveform"]["drain"]
        is_same_resource = waveform_gate["resource"] == waveform_drain["resource"]
        gate_channel = waveform_gate["channel"]  # 获取栅极通道号
        drain_channel = waveform_drain["channel"]  # 获取漏极通道号
        print('is_same_resource',is_same_resource)
        try:
            if increase_threshold:  # 提高阈值：栅极正压，漏极负压
                gate_voltage = self.base_voltage
                drain_voltage = self.base_voltage
                gate_wave = self.POSITIVE_WAVE
                drain_wave = self.NEGATIVE_WAVE
                actual_gate_v = gate_voltage
                actual_drain_v = -drain_voltage
            else:  # 降低阈值：栅极负压，漏极正压
                gate_voltage = self.fixed_reduction_voltage
                drain_voltage = self.fixed_reduction_voltage
                gate_wave = self.NEGATIVE_WAVE
                drain_wave = self.POSITIVE_WAVE
                actual_gate_v = -gate_voltage
                actual_drain_v = drain_voltage

            # 获取波形会话（同一或不同资源）
            if is_same_resource:
                session = self._get_waveform_session(
                    waveform_gate["resource"],
                    [waveform_gate["channel"], waveform_drain["channel"]]
                )
                gate_session = session
                drain_session = session
            else:
                gate_session = self._get_waveform_session(waveform_gate["resource"], [waveform_gate["channel"]])
                drain_session = self._get_waveform_session(waveform_drain["resource"], [waveform_drain["channel"]])


            # 配置栅极波形
            gate_session.channels[waveform_gate["channel"]].output_mode = nifgen.OutputMode.ARB
            gate_waveform = gate_session.create_waveform(waveform_data_array=gate_wave)
            gate_session.channels[waveform_gate["channel"]].configure_arb_waveform(
                waveform_handle=gate_waveform, gain=gate_voltage / 2, offset=0
            )
            gnd_session = self._get_dcpower_session('PXIe-4163')
            gnd_session.channels[19].abort()
            gnd_session.channels[19].source_mode = nidcpower.SourceMode.SINGLE_POINT
            gnd_session.channels[19].voltage_level = 0.1
            gnd_session.channels[19].current_limit = 1e-5
            gnd_session.channels[19].current_limit_range = 1e-5
            gnd_session.channels[19].voltage_limit = 10.0
            # gate_session.abort()
            gnd_session.channels[19].initiate()
            # 配置漏极波形
            drain_session.channels[waveform_drain["channel"]].output_mode = nifgen.OutputMode.ARB
            drain_waveform = drain_session.create_waveform(waveform_data_array=drain_wave)
            drain_session.channels[waveform_drain["channel"]].configure_arb_waveform(
                waveform_handle=drain_waveform, gain=drain_voltage / 2, offset=0
            )

            print(f"波形配置完成: 栅极{actual_gate_v}V, 漏极{actual_drain_v}V")
            return actual_gate_v, actual_drain_v, gate_session, drain_session, gate_channel, drain_channel, is_same_resource
        except Exception as e:
            print(f"波形配置失败: {str(e)}")
            return None, None, None, None, None, None, None  # 同步增加返回值

    def generate_program_pulse(self, gate_session: nifgen.Session, drain_session: nifgen.Session, gate_channel, drain_channel, is_same_resource):
        """生成编程脉冲（针对具体通道启用输出）"""
        try:
            print(f"生成脉冲（宽度{self.program_pulse_width}s）")
            # 针对栅极通道启用输出（即使会话相同，也只操作当前通道）
            gate_session.channels[gate_channel].output_enabled = True
            # 针对漏极通道启用输出
            drain_session.channels[drain_channel].output_enabled = True
            # 触发脉冲（同时启动两个通道）
            gnd_session = self._get_dcpower_session('PXIe-4163')
            gnd_session.output_enabled = True
            gnd_session.channels[19].voltage_level = 0.1
            if is_same_resource:
                # 同一资源：仅调用一次initiate()，同时启动两个通道
                with gate_session.initiate():
                    sleep(self.program_pulse_width)  # 等待脉冲宽度
            else:
                # 不同资源：分别调用initiate()
                drain_session.start_trigger_type = nifgen.StartTriggerType.SOFTWARE_EDGE
                gate_session.start_trigger_type = nifgen.StartTriggerType.DIGITAL_EDGE
                gate_session.digital_edge_start_trigger_edge = nifgen.StartTriggerDigitalEdgeEdge.RISING
                #print('/' + self.instrument_config["waveform"]["drain"]["resource"] + '/' + self.instrument_config["waveform"]["drain"]["channel"] + '/StartTrigger')
                gate_session.digital_edge_start_trigger_source = '/' + self.instrument_config["waveform"]["drain"]["resource"] + '/' + self.instrument_config["waveform"]["drain"]["channel"] + '/StartTrigger'
                with gate_session.initiate():
                    with drain_session.initiate():
                        drain_session.send_software_edge_trigger(nifgen.Trigger.START)
                        sleep(self.program_pulse_width)  # 等待脉冲宽度

            gate_session.abort()
            if not is_same_resource:
                drain_session.abort()
            # 关闭输出（同样针对通道）
            gate_session.channels[gate_channel].output_enabled = False
            drain_session.channels[drain_channel].output_enabled = False
            gnd_session.output_enabled = True
            sleep(0.001)
            return True
        except Exception as e:
            print(f"脉冲生成失败: {str(e)}")
            # 异常时确保输出关闭
            gate_session.abort()
            if not is_same_resource:
                drain_session.abort()
            gate_session.channels[gate_channel].output_enabled = False
            drain_session.channels[drain_channel].output_enabled = False
            return False

    def adjust_pulse_voltages(self, current_vt, target_vt):
        """根据当前阈值与目标阈值的差值调整脉冲电压"""
        vt_diff = current_vt - target_vt
        if vt_diff < 0:  # 当前阈值低于目标，需提高
            adjustment = abs(vt_diff)
            self.base_voltage += 0.2
            self.base_voltage = np.clip(self.base_voltage, 0.5, 12.0)  # 限制电压范围
            print(f"调整脉冲正栅电压: {self.base_voltage:.2f}V")
        else:  # 当前阈值高于目标，需降低（固定电压）
            self.fixed_reduction_voltage += 0.2
            print(f"调整脉冲负栅电压: -{self.fixed_reduction_voltage:.2f}V）")

    def save_pulse_threshold_data(self, cycle, gate_voltage, drain_voltage, current_vt):
        """保存编程脉冲与阈值数据"""
        if not self.current_target_vt:
            print(f"器件{self.device_id} - 未指定目标态")
            return False
        try:
            voltage_sum = abs(gate_voltage) + abs(drain_voltage)  # 电压绝对值之和
            pulse_data = {
                'cycle': cycle, 'gate_voltage(V)': gate_voltage, 'drain_voltage(V)': drain_voltage,
                'voltage_sum(V)': voltage_sum, 'threshold_voltage(V)': current_vt,
                'target_vt(V)': self.current_target_vt
            }

            # 存储到全局数据
            target_key = f"target_{self.current_target_vt:.1f}V"
            if target_key in self.all_data:
                self.all_data[target_key]['pulse_threshold_data'].append(
                    (cycle, gate_voltage, drain_voltage, voltage_sum, current_vt)
                )

            # 保存到CSV
            data_filename = os.path.join(self.target_data_dir, f"ispp_results_target_{self.current_target_vt:.1f}V.csv")
            file_exists = os.path.isfile(data_filename)
            with open(data_filename, 'a', newline='', encoding='utf-8') as f:
                fieldnames = ['cycle', 'gate_voltage(V)', 'drain_voltage(V)', 'voltage_sum(V)', 'threshold_voltage(V)',
                              'target_vt(V)']
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                if not file_exists:
                    writer.writeheader()
                writer.writerow(pulse_data)
            print(f"脉冲数据（周期{cycle}）保存至: {data_filename}")
            return True
        except Exception as e:
            print(f"脉冲数据保存失败: {str(e)}")
            return False

    def plot_pulse_threshold_curve(self):
        """绘制阈值电压随编程电压和的演变曲线"""
        if not self.current_target_vt:
            print(f"器件{self.device_id} - 未指定目标态")
            return False
        target_key = f"target_{self.current_target_vt:.1f}V"
        if target_key not in self.all_data or not self.all_data[target_key]['pulse_threshold_data']:
            print(f"无脉冲-阈值数据")
            return False

        try:
            pulse_data = self.all_data[target_key]['pulse_threshold_data']
            voltage_sums = [item[3] for item in pulse_data]
            thresholds = [item[4] for item in pulse_data]
            cycles = [item[0] for item in pulse_data]

            fig, ax1 = plt.subplots(figsize=(12, 7))
            # 阈值电压曲线
            ax1.set_xlabel('Sum of Absolute Voltages (V)', fontsize=12)
            ax1.set_ylabel('Threshold Voltage (V)', color='tab:blue', fontsize=12)
            ax1.plot(voltage_sums, thresholds, 'o-', color='tab:blue', linewidth=2, label='Threshold Voltage')
            ax1.axhline(y=self.current_target_vt, color='tab:blue', linestyle='--',
                        label=f'Target: {self.current_target_vt:.1f}V')
            ax1.tick_params(axis='y', labelcolor='tab:blue')
            ax1.legend(loc='upper left')

            # 周期标注
            ax2 = ax1.twinx()
            ax2.set_ylabel('Programming Cycle', color='gray', fontsize=10)
            ax2.plot(voltage_sums, cycles, 'x-', color='gray', alpha=0.5, label='Cycle Number')
            ax2.tick_params(axis='y', labelcolor='gray')
            ax2.legend(loc='upper right')

            plt.title(f'Device {self.device_id} - Threshold Evolution (Target: {self.current_target_vt:.1f}V)',
                      fontsize=14)
            ax1.grid(True, alpha=0.3)
            plot_filename = os.path.join(self.target_data_dir, f"ispp_threshold_evolution.png")
            plt.tight_layout()
            plt.savefig(plot_filename, dpi=100)
            plt.close()
            print(f"阈值演变曲线保存至: {plot_filename}")
            return True
        except Exception as e:
            print(f"阈值曲线绘制失败: {str(e)}")
            return False

    def save_idvg_data(self, idvg_data, filename):
        """保存IDVG数据到CSV"""
        try:
            with open(filename, 'w', newline='', encoding='utf-8') as f:
                fieldnames = ['Vg(V)', 'Id(A)', 'Ig(A)', 'Vd(V)', 'Ig_off1','Ig_off2','Sweep_Direction']
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()

                if idvg_data['sweep_type'] == 'dual':
                    forward_points = idvg_data['forward_points']
                    for i, (vg, id_val, ig_val,ig_off1,ig_off2) in enumerate(zip(idvg_data['vg'], idvg_data['id'], idvg_data['ig'],idvg_data['ig_off1'],idvg_data['ig_off2'])):
                        direction = 'Forward' if i < forward_points else 'Backward'
                        writer.writerow({
                            'Vg(V)': round(vg, 6), 'Id(A)': round(id_val, 12), 'Ig(A)': round(ig_val, 12),
                            'Vd(V)': idvg_data['vd'], 'Ig_off1':round(ig_off1, 12),'Ig_off2':round(ig_off2, 12),'Sweep_Direction': direction
                        })
                else:
                    for vg, id_val, ig_val in zip(idvg_data['vg'], idvg_data['id'], idvg_data['ig']):
                        writer.writerow({
                            'Vg(V)': round(vg, 6), 'Id(A)': round(id_val, 12), 'Ig(A)': round(ig_val, 12),
                            'Vd(V)': idvg_data['vd'], 'Sweep_Direction': 'Single'
                        })
            print(f"IDVG数据保存至: {filename}")
            return True
        except Exception as e:
            print(f"IDVG数据保存失败: {str(e)}")
            return False

    def plot_idvg_curve(self, idvg_data, filename):
        """绘制IDVG曲线（漏极电流+栅极电流双Y轴）"""
        try:
            fig, ax1 = plt.subplots(figsize=(12, 7))
            # 漏极电流（左Y轴）
            ax1.set_xlabel('Gate Voltage (V)', fontsize=12)
            ax1.set_ylabel('Drain Current (A)', color='tab:blue', fontsize=12)
            if idvg_data['sweep_type'] == 'dual':
                forward_points = idvg_data['forward_points']
                ax1.semilogy(idvg_data['vg'][:forward_points], np.abs(idvg_data['id'][:forward_points]), 'b-',
                             linewidth=2, label='Forward Sweep (Id)')
                ax1.semilogy(idvg_data['vg'][forward_points:], np.abs(idvg_data['id'][forward_points:]), 'r--',
                             linewidth=2, label='Backward Sweep (Id)')
            else:
                ax1.semilogy(idvg_data['vg'], np.abs(idvg_data['id']), 'b-', linewidth=2, label='Drain Current (Id)')
            ax1.tick_params(axis='y', labelcolor='tab:blue')
            ax1.legend(loc='upper left')

            # 栅极电流（右Y轴）
            ax2 = ax1.twinx()
            ax2.set_ylabel('Gate Current (A)', color='tab:green', fontsize=12)
            ax2.semilogy(idvg_data['vg'], np.abs(idvg_data['ig']), 'g-.', linewidth=2, label='Gate Current (Ig)')
            ax2.axhline(y=self.gate_current_limit, color='red', linestyle='--',
                        label=f'Ig Limit: {self.gate_current_limit:.2e}A')
            ax2.tick_params(axis='y', labelcolor='tab:green')
            ax2.legend(loc='upper right')

            # 标注阈值电压
            vt = self.extract_threshold_voltage(idvg_data)
            if vt:
                ax1.axvline(x=vt, color='purple', linestyle='-.', linewidth=2, label=f'Threshold: {vt:.4f}V')
                ax1.legend(loc='upper left')

            # 标题和保存
            sweep_type = 'Dual-Sweep' if idvg_data['sweep_type'] == 'dual' else 'Single-Sweep'
            target_vt_str = f"{idvg_data['target_vt']:.1f}V" if isinstance(idvg_data['target_vt'], float) else str(
                idvg_data['target_vt'])
            plt.title(
                f'Device {self.device_id} - IDVG ({sweep_type}) - Cycle {idvg_data["cycle"]}, Target Vt: {target_vt_str}',
                fontsize=14)
            ax1.grid(True, alpha=0.3)
            plt.tight_layout()
            plt.savefig(filename, dpi=100)
            plt.close()
            print(f"IDVG曲线保存至: {filename}")
            return True
        except Exception as e:
            print(f"IDVG曲线绘制失败: {str(e)}")
            return False

    def ispp_programming_single_target(self, target_vt, start_vg=-2, stop_vg=2, vd=1, use_dual_sweep=False):
        """执行单个目标态的ISPP编程"""
        self.init_target_data(target_vt)
        if not self.switch_sessions or not self.dcpower_sessions or not self.waveform_sessions:
            print(f"器件{self.device_id} - 仪器未连接")
            return None

        try:
            vt_history, cycle_history = [], []
            current_cycle = 0
            # 初始测量（未编程）
            if not self.configure_switch_for_measurement():
                print(f"器件{self.device_id} - 测量模式配置失败，终止ISPP")
                return None

            # 将编程前的测试强制保存到 pre_ispp_test 目录，避免和编程后混淆
            if use_dual_sweep:
                idvg_data = self.dualsweep_idvg(
                    start_vg, stop_vg, vd=vd, cycle=current_cycle,
                    filename_suffix="pre_ispp", save_dir=self.pre_ispp_test_dir
                )
            else:
                idvg_data = self.sweep_idvg(
                    start_vg, stop_vg, vd=vd, cycle=current_cycle,
                    save_dir=self.pre_ispp_test_dir
                )

            if not idvg_data:
                print("初始IDVG扫描失败")
                return None

            current_vt = self.extract_threshold_voltage(idvg_data)
            if not current_vt:
                print("无法提取初始阈值")
                return None
            vt_history.append(current_vt)
            cycle_history.append(current_cycle)
            print(f"初始状态（周期{current_cycle}）: Vt={current_vt:.4f}V, 目标={target_vt:.4f}V")

            # 检查是否已达标
            if abs(current_vt - target_vt) < self.vt_shift_compliance:
                print("初始状态已达标")
                self.plot_pulse_threshold_curve()
                return {
                    'device_id': self.device_id, 'target_vt': target_vt,
                    'cycle': cycle_history, 'vt': vt_history, 'success': True, 'data_dir': self.target_data_dir
                }

            # 调整初始脉冲电压
            self.adjust_pulse_voltages(current_vt, target_vt)

            # 编程循环
            for cycle in range(1, self.max_program_cycles + 1):
                current_cycle = cycle
                print(f"\n编程周期 {current_cycle}/{self.max_program_cycles}")
                increase_threshold = current_vt < target_vt

                # 编程模式配置与脉冲生成
                if not self.configure_switch_for_programming():
                    print("编程模式配置失败，终止当前周期")
                    break
                actual_gate_v, actual_drain_v, gate_session, drain_session, gate_channel, drain_channel, is_same_resource  = self.configure_waveform_generator(
                    increase_threshold)
                if not actual_gate_v or not actual_drain_v or not gate_session or not drain_session :
                    break
                if not self.generate_program_pulse(gate_session, drain_session, gate_channel, drain_channel, is_same_resource):
                    break

                # 测量模式配置与IDVG扫描
                if not self.configure_switch_for_measurement():
                    print("测量模式配置失败，终止当前周期")
                    break
                if use_dual_sweep:
                    idvg_data = self.dualsweep_idvg(start_vg, stop_vg, vd=vd, cycle=current_cycle)
                else:
                    idvg_data = self.sweep_idvg(start_vg, stop_vg, vd=vd, cycle=current_cycle)
                if not idvg_data:
                    break

                # 阈值提取与保存
                current_vt = self.extract_threshold_voltage(idvg_data)
                if not current_vt:
                    break
                vt_history.append(current_vt)
                cycle_history.append(current_cycle)
                print(f"周期{current_cycle} 结果: Vt={current_vt:.4f}V")
                self.save_pulse_threshold_data(current_cycle, actual_gate_v, actual_drain_v, current_vt)

                # 检查是否达标
                if abs(current_vt - target_vt) < self.vt_shift_compliance:
                    print(f"周期{current_cycle} 达标")
                    self.plot_pulse_threshold_curve()
                    return {
                        'device_id': self.device_id, 'target_vt': target_vt,
                        'cycle': cycle_history, 'vt': vt_history, 'success': True, 'data_dir': self.target_data_dir
                    }

                # 调整下一次脉冲电压
                self.adjust_pulse_voltages(current_vt, target_vt)

            # 最大周期未达标
            print("最大周期未达标")
            self.plot_pulse_threshold_curve()
            return {
                'device_id': self.device_id, 'target_vt': target_vt,
                'cycle': cycle_history, 'vt': vt_history, 'success': False, 'data_dir': self.target_data_dir
            }
        except Exception as e:
            print(f"ISPP编程失败: {str(e)}")
            self.plot_pulse_threshold_curve()
            return {
                'device_id': self.device_id, 'target_vt': target_vt,
                'cycle': cycle_history if 'cycle_history' in locals() else [],
                'vt': vt_history if 'vt_history' in locals() else [],
                'success': False, 'data_dir': self.target_data_dir
            }

    def ispp_programming_multi_targets(self, target_vts, start_vg=-2, stop_vg=2, vd=1, use_dual_sweep=False):
        """执行多个目标态的ISPP编程（连续编程，不重置器件）"""
        all_results = []
        self.multi_target_dir = os.path.join(self.single_device_ispp_dir, "multi_target_summary")
        os.makedirs(self.multi_target_dir, exist_ok=True)
        print(f"多目标态汇总目录: {self.multi_target_dir}")

        for i, target_vt in enumerate(target_vts):
            print(f"\n" + "=" * 60)
            print(f"编程第{i + 1}/{len(target_vts)}个目标态: {target_vt}V")
            print("=" * 60)
            result = self.ispp_programming_single_target(
                target_vt=target_vt, start_vg=start_vg, stop_vg=stop_vg, vd=vd, use_dual_sweep=use_dual_sweep
            )
            if result:
                all_results.append(result)
                print(f"目标态{target_vt}V 完成: {result['data_dir']}")
            else:
                print(f"目标态{target_vt}V 失败")

        # 生成多目标态汇总报告
        self.generate_multi_target_summary(all_results, target_vts)
        return all_results

    def generate_multi_target_summary(self, all_results, target_vts):
        """生成多目标态编程汇总报告"""
        if not all_results:
            print("无多目标态数据")
            return False
        try:
            self.plot_multi_target_final_idvg(target_vts)  # 最终IDVG对比图
            self.plot_multi_target_vt_evolution(all_results)  # 阈值演变对比图

            # 汇总CSV
            summary_filename = os.path.join(self.multi_target_dir, "multi_target_summary.csv")
            with open(summary_filename, 'w', newline='', encoding='utf-8') as f:
                fieldnames = ['device_id', 'target_vt(V)', 'final_vt(V)', 'total_cycles', 'max_voltage_sum(V)',
                              'success', 'data_directory']
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                for result in all_results:
                    final_vt = result['vt'][-1] if result['vt'] else 'N/A'
                    target_key = f"target_{result['target_vt']:.1f}V"
                    max_voltage_sum = max([item[3] for item in self.all_data[target_key]['pulse_threshold_data']]) if (
                                target_key in self.all_data and self.all_data[target_key][
                            'pulse_threshold_data']) else 0
                    writer.writerow({
                        'device_id': self.device_id,
                        'target_vt(V)': result['target_vt'],
                        'final_vt(V)': round(final_vt, 6) if isinstance(final_vt, float) else 'N/A',
                        'total_cycles': len(result['cycle']),
                        'max_voltage_sum(V)': round(max_voltage_sum, 6) if max_voltage_sum else 'N/A',
                        'success': 'Yes' if result['success'] else 'No',
                        'data_directory': result['data_dir']
                    })
            print(f"汇总报告保存至: {self.multi_target_dir}")
            return True
        except Exception as e:
            print(f"汇总报告生成失败: {str(e)}")
            return False

    def plot_multi_target_final_idvg(self, target_vts):
        """绘制所有目标态的最终IDVG曲线对比图"""
        fig, ax1 = plt.subplots(figsize=(14, 8))
        ax1.set_xlabel('Gate Voltage (V)', fontsize=12)
        ax1.set_ylabel('Drain Current (A)', color='tab:blue', fontsize=12)
        ax1.tick_params(axis='y', labelcolor='tab:blue')

        ax2 = ax1.twinx()
        ax2.set_ylabel('Gate Current (A)', color='tab:green', fontsize=12)
        ax2.tick_params(axis='y', labelcolor='tab:green')
        ax2.axhline(y=self.gate_current_limit, color='red', linestyle='--',
                    label=f'Ig Limit: {self.gate_current_limit:.2e}A')

        colors = ['tab:blue', 'tab:red', 'tab:green', 'tab:purple', 'tab:orange']
        for idx, target_vt in enumerate(target_vts):
            target_key = f"target_{target_vt:.1f}V"
            if target_key not in self.all_data or not self.all_data[target_key]['idvg_data']:
                continue
            last_cycle, last_idvg = self.all_data[target_key]['idvg_data'][-1]
            color = colors[idx % len(colors)]

            # 绘制漏极电流
            if last_idvg['sweep_type'] == 'dual':
                forward_points = last_idvg['forward_points']
                ax1.semilogy(last_idvg['vg'][:forward_points], np.abs(last_idvg['id'][:forward_points]), color=color,
                             linewidth=2, label=f'Target {target_vt}V (Forward)')
                ax1.semilogy(last_idvg['vg'][forward_points:], np.abs(last_idvg['id'][forward_points:]), color=color,
                             linestyle='--', linewidth=2, label=f'Target {target_vt}V (Backward)')
            else:
                ax1.semilogy(last_idvg['vg'], np.abs(last_idvg['id']), color=color, linewidth=2,
                             label=f'Target {target_vt}V')

            # 绘制栅极电流
            ax2.semilogy(last_idvg['vg'], np.abs(last_idvg['ig']), color=color, linestyle='-.', linewidth=1.5)

            # 标注阈值
            final_vt = self.extract_threshold_voltage(last_idvg)
            if final_vt:
                ax1.axvline(x=final_vt, color=color, linestyle='-.', linewidth=2,
                            label=f'Target {target_vt}V - Final Vt: {final_vt:.4f}V')

        plt.title(f'Device {self.device_id} - Final IDVG Comparison', fontsize=16)
        ax1.legend(loc='upper left', bbox_to_anchor=(0, 1), ncol=2)
        ax2.legend(loc='upper right')
        ax1.grid(True, alpha=0.3)
        plot_filename = os.path.join(self.multi_target_dir, "final_idvg_comparison.png")
        plt.tight_layout()
        plt.savefig(plot_filename, dpi=100)
        plt.close()
        print(f"IDVG对比图保存至: {plot_filename}")

    def plot_multi_target_vt_evolution(self, all_results):
        """绘制所有目标态的阈值演变对比图"""
        plt.figure(figsize=(14, 8))
        colors = ['tab:blue', 'tab:red', 'tab:green', 'tab:purple', 'tab:orange']
        for idx, result in enumerate(all_results):
            target_vt = result['target_vt']
            target_key = f"target_{target_vt:.1f}V"
            if target_key not in self.all_data or not self.all_data[target_key]['pulse_threshold_data']:
                continue
            pulse_data = self.all_data[target_key]['pulse_threshold_data']
            voltage_sums = [item[3] for item in pulse_data]
            thresholds = [item[4] for item in pulse_data]
            color = colors[idx % len(colors)]

            plt.plot(voltage_sums, thresholds, 'o-', color=color, linewidth=2,
                     label=f'Target {target_vt}V (Success: {"Yes" if result["success"] else "No"})')
            plt.axhline(y=target_vt, color=color, linestyle='--', alpha=0.7, label=f'Target Vt: {target_vt}V')

        plt.xlabel('Sum of Absolute Voltages (V)', fontsize=12)
        plt.ylabel('Threshold Voltage (V)', fontsize=12)
        plt.title(f'Device {self.device_id} - Threshold Evolution Comparison', fontsize=16)
        plt.grid(True, alpha=0.3)
        plt.legend(loc='best')
        plot_filename = os.path.join(self.multi_target_dir, "threshold_evolution_comparison.png")
        plt.tight_layout()
        plt.savefig(plot_filename, dpi=300)
        plt.close()
        print(f"阈值演变对比图保存至: {plot_filename}")

    def close_all_instruments(self):
        """关闭所有仪器会话"""
        # 关闭开关
        for switch_res, session in self.switch_sessions.items():
            try:
                session.disconnect_all()
                session.close()
                print(f"关闭开关: {switch_res}")
            except Exception as e:
                print(f"关闭开关{switch_res}失败: {str(e)}")
        self.switch_sessions.clear()

        # 关闭源表
        for dcpower_res, session in self.dcpower_sessions.items():
            try:
                session.output_enabled = False
                session.abort()
                session.close()
                print(f"关闭源表: {dcpower_res}")
            except Exception as e:
                print(f"关闭源表{dcpower_res}失败: {str(e)}")
        self.dcpower_sessions.clear()

        # 关闭波形发生器
        for key, session in self.waveform_sessions.items():
            try:
                session.output_enabled = False
                session.close()
                print(f"关闭波形发生器: {key.split(':')[0]}")
            except Exception as e:
                print(f"关闭波形发生器{key}失败: {str(e)}")
        self.waveform_sessions.clear()

        print(f"器件{self.device_id} - 所有仪器已关闭")


def main():
    # 配置文件路径（需修改为实际路径）
    DEVICE_FILE = "device_info.csv"  # 器件信息文件
    PORT_SWITCH_FILE = "port_switch_map.csv"  # 端口-开关映射文件
    INSTRUMENT_SWITCH_FILE = "instrument_switch_map.csv"  # 仪器-开关映射文件

    # 目标阈值列表（可根据需求调整）
    target_vts = [1]  # 单位：V

    try:
        # 初始化阵列测试器

        array_tester = ArrayTester(DEVICE_FILE, PORT_SWITCH_FILE, INSTRUMENT_SWITCH_FILE)
        all_device_ids = array_tester.get_all_device_ids()
        print(f"阵列测试初始化完成，待测器件ID: {all_device_ids}")

        # 逐个测试器件
        for device_id in all_device_ids:
            print(f"\n" + "=" * 80)
            print(f"===== 开始测试器件 {device_id} =====")
            print("=" * 80)

            # 获取当前器件配置
            device_config = array_tester.get_device_test_config(device_id)
            if not device_config:
                print(f"器件{device_id} - 配置获取失败，跳过")
                continue
            try:
                # 初始化器件测试器并执行测试
                tester = DeviceTester(
                    array_device_config=device_config,
                    base_data_dir=r"C:\Users\Fudan-NI\PycharmProjects\PythonProject\1kb_sc\sb\array_device_data_another2"
                )
                if not tester.connect_all_instruments():
                    continue

                # ISPP前双扫测试
                if not tester.pre_ispp_dualsweep_test(start_vg=-4, stop_vg=4, num_points=51, vd=0.5):
                    print(f"器件{device_id} - ISPP前测试失败，关闭仪器并跳过")
                    tester.close_all_instruments()
                    continue
                if tester.pre_ispp_dualsweep_data:
                    data = tester.pre_ispp_dualsweep_data

                    # 双扫数据的前 num_points 个点是正向扫描（-4V -> 4V）
                    # 最后一个点（索引为 forward_points - 1）刚好就是 4V
                    forward_points = data['forward_points']
                    id_at_4v = data['id'][forward_points - 1]

                    print(f"器件{device_id} - 判断：Vg=4.00V 时，正向扫描 Id={id_at_4v:.2e} A")

                    # 如果 4V 时的电流绝对值小于 100nA (100e-9 A)
                    if abs(id_at_4v) < 100e-9:
                        print(f"器件{device_id} - 警告：4V时电流低于100nA，判定为异常，不进行编程！")

                        # 关闭仪器
                        tester.close_all_instruments()

                        # 重命名文件夹为 device_id_异常
                        old_dir = tester.single_device_ispp_dir
                        new_dir = os.path.join(tester.base_data_dir, f"device_{device_id}_异常")

                        # 保护已有数据：如果异常文件夹已经存在，就加个时间戳后缀，绝不删除原数据
                        if os.path.exists(new_dir):
                            time_str = datetime.now().strftime("%Y%m%d_%H%M%S")
                            new_dir = os.path.join(tester.base_data_dir, f"device_{device_id}_异常_{time_str}")

                        try:
                            os.rename(old_dir, new_dir)
                            print(f"文件夹已成功重命名为: {new_dir}")
                        except Exception as e:
                            print(f"重命名文件夹失败: {str(e)}")

                        continue  # 直接跳过当前器件的后续编程，进入下一个器件
                # 注意：当前脚本仅运行ISPP之前的IDVG；原版ISPP调用被注释掉。
                # 完成AWG到BL/WL的硬件接线检查后，才能考虑启用下面的调用：
                    tester.ispp_programming_multi_targets(
                     target_vts=[1],  # 目标阈值
                        start_vg=-2, stop_vg=2,  # 小窗口范围
                        vd=0.5,
                        use_dual_sweep=False  # 必须是 False，代表小窗口用单扫
                    )


                # 完成测试，关闭仪器
                tester.close_all_instruments()
                print(f"器件{device_id} - 测试完成")
            except RuntimeError as e:
                print(f"器件{device_id}测试出现漏电，跳过该器件: {e}")
                continue  # 继续下一个器件
            except RuntimeError as e:
                if "栅极电流异常" in str(e):  # 识别栅极漏电异常
                    print(f"器件{device_id}发生栅极漏电，开始处理同BL器件的all_WL...")

                    # 1. 获取当前漏电器件的BL和WL
                    current_device = next(d for d in array_tester.device_info_list if d["device_id"] == device_id)
                    target_bl = current_device["BL"]  # 漏电器件的BL编号
                    leaky_wl = current_device["WL"]  # 漏电的WL编号

                    # 2. 读取device_info.csv并修改同BL器件的all_WL
                    with open(DEVICE_FILE, 'r', encoding='utf-8') as f:
                        reader = csv.DictReader(f)
                        rows = list(reader)  # 读取所有行
                        fieldnames = reader.fieldnames  # 保留原始字段顺序

                    # 遍历所有行，修改同BL器件的all_WL
                    for row in rows:
                        if int(row["BL"]) == target_bl:  # 找到同BL的器件
                            all_wl = ast.literal_eval(row["all_WL"])  # 将字符串列表转为Python列表
                            if leaky_wl in all_wl:
                                all_wl.remove(leaky_wl)  # 移除漏电的WL
                                row["all_WL"] = str(all_wl)  # 转回字符串格式

                    # 3. 覆盖写入原文件，保存修改
                    with open(DEVICE_FILE, 'w', newline='', encoding='utf-8') as f:
                        writer = csv.DictWriter(f, fieldnames=fieldnames)
                        writer.writeheader()
                        writer.writerows(rows)
                    print(f"已更新device_info.csv：同BL={target_bl}的器件中，移除了漏电WL={leaky_wl}")

                    # 4. 重新加载array_tester的device_info_list，使用更新后的数据
                    array_tester.device_info_list = array_tester._read_device_info(array_tester.device_file)
                    print("已重新加载器件配置，后续测试将使用更新后的all_WL")

                print(f"器件{device_id}测试终止，跳过该器件: {e}")
                continue  # 继续下一个器件

    except Exception as e:
        print(f"测试流程异常: {str(e)}")


if __name__ == "__main__":
    main()