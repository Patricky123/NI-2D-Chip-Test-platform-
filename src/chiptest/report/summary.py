from __future__ import annotations
import csv
import os


class SummaryReport:
    """V0.1 compatibility implementation migrated from the original script."""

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

