from __future__ import annotations
from typing import Dict


class RouteResolver:
    """V0.1 compatibility implementation migrated from the original script."""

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

