from __future__ import annotations
import os
import numpy as np
import matplotlib.pyplot as plt


class ISPPPlotting:
    """V0.1 compatibility implementation migrated from the original script."""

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

