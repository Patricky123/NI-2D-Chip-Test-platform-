from __future__ import annotations
import os
import numpy as np

from chiptest.parameters.defaults import ISPP_DEFAULTS, VERIFY_DUAL_POINTS
from chiptest.parameters.validator import POSITIVE_PULSE_MIN, POSITIVE_PULSE_MAX


class ISPPMeasurement:
    """V0.1 compatibility implementation migrated from the original script."""

    def adjust_pulse_voltages(self, current_vt, target_vt):
        """根据当前阈值与目标阈值的差值调整脉冲电压"""
        vt_diff = current_vt - target_vt
        if vt_diff < 0:  # 当前阈值低于目标，需提高
            self.base_voltage += self.voltage_step
            self.base_voltage = np.clip(self.base_voltage, POSITIVE_PULSE_MIN, POSITIVE_PULSE_MAX)  # 限制电压范围
            print(f"调整脉冲正栅电压: {self.base_voltage:.2f}V")
        else:  # 当前阈值高于目标，需降低（固定电压）
            self.fixed_reduction_voltage += self.voltage_step
            print(f"调整脉冲负栅电压: -{self.fixed_reduction_voltage:.2f}V）")

    def ispp_programming_single_target(self, target_vt, start_vg=-2, stop_vg=2, vd=1, use_dual_sweep=False, *, num_points=None):
        """执行单个目标态的ISPP编程"""
        if num_points is None:
            num_points = VERIFY_DUAL_POINTS if use_dual_sweep else ISPP_DEFAULTS.verify_points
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
                    start_vg, stop_vg, num_points=num_points, vd=vd, cycle=current_cycle,
                    filename_suffix="pre_ispp", save_dir=self.pre_ispp_test_dir
                )
            else:
                idvg_data = self.sweep_idvg(
                    start_vg, stop_vg, num_points=num_points, vd=vd, cycle=current_cycle,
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
                    idvg_data = self.dualsweep_idvg(start_vg, stop_vg, num_points=num_points, vd=vd, cycle=current_cycle)
                else:
                    idvg_data = self.sweep_idvg(start_vg, stop_vg, num_points=num_points, vd=vd, cycle=current_cycle)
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

    def ispp_programming_multi_targets(self, target_vts, start_vg=-2, stop_vg=2, vd=1, use_dual_sweep=False, *, num_points=None):
        """执行多个目标态的ISPP编程（连续编程，不重置器件）"""
        all_results = []
        self.multi_target_dir = os.path.join(self.single_device_ispp_dir, "multi_target_summary")
        os.makedirs(self.multi_target_dir, exist_ok=True)
        print(f"多目标态汇总目录: {self.multi_target_dir}")

        for i, target_vt in enumerate(target_vts):
            if self.safety_fault or self.cleanup_errors:
                break
            print(f"\n" + "=" * 60)
            print(f"编程第{i + 1}/{len(target_vts)}个目标态: {target_vt}V")
            print("=" * 60)
            result = self.ispp_programming_single_target(
                target_vt=target_vt, start_vg=start_vg, stop_vg=stop_vg, vd=vd,
                use_dual_sweep=use_dual_sweep, num_points=num_points,
            )
            if result:
                all_results.append(result)
                print(f"目标态{target_vt}V 完成: {result['data_dir']}")
            else:
                print(f"目标态{target_vt}V 失败")

        # 生成多目标态汇总报告
        self.generate_multi_target_summary(all_results, target_vts)
        return all_results

