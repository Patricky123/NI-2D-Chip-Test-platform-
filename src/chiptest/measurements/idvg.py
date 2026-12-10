from __future__ import annotations
import os


class IDVGMeasurement:
    """V0.1 compatibility implementation migrated from the original script."""

    def pre_ispp_dualsweep_test(self, start_vg=-2, stop_vg=2, num_points=101, vd=1, *, sweep_mode="dual", settling_time=None):
        """ISPP编程前执行IDVG双扫测试"""
        try:
            print(f"\n器件{self.device_id} - 开始初始IDVG扫描")
            if not self.configure_switch_for_measurement():
                print(f"器件{self.device_id} - 开关配置失败，取消IDVG测试")
                return False
            sweep = self.dualsweep_idvg if sweep_mode == "dual" else self.sweep_idvg
            timing = {} if settling_time is None else {"settling_time": settling_time}
            idvg_data = sweep(
                start_vg=start_vg, stop_vg=stop_vg, num_points=num_points, vd=vd,
                cycle=0, filename_suffix="pre_ispp", save_dir=self.pre_ispp_test_dir, **timing,
            )
            if idvg_data is None:
                print(f"器件{self.device_id} - IDVG扫描未完成，不标记为成功")
                return False

            # 提取并保存初始阈值
            self.pre_ispp_dualsweep_data = idvg_data
            initial_vt = self.extract_threshold_voltage(self.pre_ispp_dualsweep_data)
            if initial_vt:
                vt_filename = os.path.join(self.pre_ispp_test_dir, "initial_threshold_voltage.txt")
                with open(vt_filename, 'w', encoding='utf-8') as f:
                    f.write(f"器件{self.device_id} - ISPP前初始阈值电压: {initial_vt:.6f}V\n")
                    f.write(f"测量时间: {self.get_current_time()}\n")
                    f.write(f"目标电流: {self.target_current:.2e}A\n")
                print(f"初始阈值保存至: {vt_filename}")
            print("初始IDVG扫描测试完成")
            return True
        except Exception as e:
            print(f"器件{self.device_id} - 初始IDVG扫描失败: {str(e)}")
            return False

