from __future__ import annotations
import os
import numpy as np

from chiptest.parameters.defaults import DUAL_SETTLING_TIME, SINGLE_SETTLING_TIME


class SweepOperations:
    """V0.1 compatibility implementation migrated from the original script."""

    def sweep_idvg(self, start_vg=-5, stop_vg=5, num_points=101, vd=1, cycle=0, save_dir=None, *,
                   settling_time=SINGLE_SETTLING_TIME, filename_suffix=""):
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
                self.wait(settling_time)
                id_meas = drain_session.channels[drain_dcp["channel"]].measure(self.drivers.nidcpower.MeasurementTypes.CURRENT)
                ig_meas = gate_session.channels[gate_dcp["channel"]].measure(self.drivers.nidcpower.MeasurementTypes.CURRENT)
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
            suffix = f"_{filename_suffix}" if filename_suffix else ""
            idvg_filename = os.path.join(save_dir, f"idvg_cycle_{cycle}{suffix}.csv")
            self.save_idvg_data(idvg_data, idvg_filename)
            plot_filename = os.path.join(save_dir, f"idvg_cycle_{cycle}{suffix}.png")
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

    def dualsweep_idvg(self, start_vg=-2, stop_vg=2, num_points=50, vd=0.1, cycle=0, filename_suffix="", save_dir=None, *,
                       settling_time=DUAL_SETTLING_TIME):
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
            self.wait(DUAL_SETTLING_TIME)

            # 扫描栅压并测量
            for vg in vg_values:
                gate_session.channels[gate_dcp["channel"]].voltage_level = vg
                self.wait(settling_time)
                id_meas = drain_session.channels[drain_dcp["channel"]].measure(self.drivers.nidcpower.MeasurementTypes.CURRENT)
                ig_meas = gate_session.channels[gate_dcp["channel"]].measure(self.drivers.nidcpower.MeasurementTypes.CURRENT)
                ig_off1_meas = off_gate_dcp_session1.channels[off_gate_dcp_config1["channel"]].measure(self.drivers.nidcpower.MeasurementTypes.CURRENT)
                ig_off2_meas = off_gate_dcp_session2.channels[off_gate_dcp_config2["channel"]].measure(self.drivers.nidcpower.MeasurementTypes.CURRENT)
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

