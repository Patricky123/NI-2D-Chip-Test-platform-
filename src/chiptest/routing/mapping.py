from __future__ import annotations
import csv
import ast
from typing import Dict, List, Tuple


class MappingLoader:
    """V0.1 compatibility implementation migrated from the original script."""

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

