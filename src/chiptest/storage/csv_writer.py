from __future__ import annotations
import csv
import os


class CSVStorage:
    """V0.1 compatibility implementation migrated from the original script."""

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

