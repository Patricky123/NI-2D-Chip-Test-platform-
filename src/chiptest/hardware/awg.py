from __future__ import annotations
from typing import Any, List


class AWGSessions:
    """V0.1 compatibility implementation migrated from the original script."""

    def _get_waveform_session(self, waveform_resource: str, channels: List[str]) -> Any:
        """获取波形发生器会话（缓存复用，支持多波形发生器）"""
        key = f"{waveform_resource}:{','.join(channels)}"
        if key not in self.waveform_sessions:
            try:
                session = self.drivers.nifgen.Session(
                    waveform_resource,
                    channel_name=','.join(channels)
                )
                self.waveform_sessions[key] = session
                print(f"器件{self.device_id} - 连接波形发生器: {waveform_resource}（通道{','.join(channels)}）")
            except Exception as e:
                raise RuntimeError(f"波形发生器{waveform_resource}连接失败: {str(e)}")
        return self.waveform_sessions[key]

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
            gate_session.channels[waveform_gate["channel"]].output_mode = self.drivers.nifgen.OutputMode.ARB
            gate_waveform = gate_session.create_waveform(waveform_data_array=gate_wave)
            gate_session.channels[waveform_gate["channel"]].configure_arb_waveform(
                waveform_handle=gate_waveform, gain=gate_voltage / 2, offset=0
            )
            gnd_session = self._get_dcpower_session('PXIe-4163')
            gnd_session.channels[19].abort()
            gnd_session.channels[19].source_mode = self.drivers.nidcpower.SourceMode.SINGLE_POINT
            gnd_session.channels[19].voltage_level = 0.1
            gnd_session.channels[19].current_limit = 1e-5
            gnd_session.channels[19].current_limit_range = 1e-5
            gnd_session.channels[19].voltage_limit = 10.0
            # gate_session.abort()
            gnd_session.channels[19].initiate()
            # 配置漏极波形
            drain_session.channels[waveform_drain["channel"]].output_mode = self.drivers.nifgen.OutputMode.ARB
            drain_waveform = drain_session.create_waveform(waveform_data_array=drain_wave)
            drain_session.channels[waveform_drain["channel"]].configure_arb_waveform(
                waveform_handle=drain_waveform, gain=drain_voltage / 2, offset=0
            )

            print(f"波形配置完成: 栅极{actual_gate_v}V, 漏极{actual_drain_v}V")
            return actual_gate_v, actual_drain_v, gate_session, drain_session, gate_channel, drain_channel, is_same_resource
        except Exception as e:
            print(f"波形配置失败: {str(e)}")
            return None, None, None, None, None, None, None  # 同步增加返回值

