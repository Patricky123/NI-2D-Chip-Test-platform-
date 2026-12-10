from __future__ import annotations
from typing import Any


class PulseOperations:
    """V0.1 compatibility implementation migrated from the original script."""

    def generate_program_pulse(self, gate_session: Any, drain_session: Any, gate_channel, drain_channel, is_same_resource):
        """生成编程脉冲（针对具体通道启用输出）"""
        try:
            print(f"生成脉冲（请求的软件等待 {self.program_pulse_width}s）")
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
                    self.wait(self.program_pulse_width)  # 软件等待，不代表实际脉宽
            else:
                # 不同资源：分别调用initiate()
                drain_session.start_trigger_type = self.drivers.nifgen.StartTriggerType.SOFTWARE_EDGE
                gate_session.start_trigger_type = self.drivers.nifgen.StartTriggerType.DIGITAL_EDGE
                gate_session.digital_edge_start_trigger_edge = self.drivers.nifgen.StartTriggerDigitalEdgeEdge.RISING
                #print('/' + self.instrument_config["waveform"]["drain"]["resource"] + '/' + self.instrument_config["waveform"]["drain"]["channel"] + '/StartTrigger')
                gate_session.digital_edge_start_trigger_source = '/' + self.instrument_config["waveform"]["drain"]["resource"] + '/' + self.instrument_config["waveform"]["drain"]["channel"] + '/StartTrigger'
                with gate_session.initiate():
                    with drain_session.initiate():
                        drain_session.send_software_edge_trigger(self.drivers.nifgen.Trigger.START)
                        self.wait(self.program_pulse_width)  # 软件等待，不代表实际脉宽

            gate_session.abort()
            if not is_same_resource:
                drain_session.abort()
            # 关闭输出（同样针对通道）
            gate_session.channels[gate_channel].output_enabled = False
            drain_session.channels[drain_channel].output_enabled = False
            gnd_session.output_enabled = True
            self.wait(0.001)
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

