from __future__ import annotations
import numpy as np
import matplotlib.pyplot as plt


class IDVGPlotting:
    """V0.1 compatibility implementation migrated from the original script."""

    def plot_idvg_curve(self, idvg_data, filename):
        """绘制IDVG曲线（漏极电流+栅极电流双Y轴）"""
        try:
            fig, ax1 = plt.subplots(figsize=(12, 7))
            # 漏极电流（左Y轴）
            ax1.set_xlabel('Gate Voltage (V)', fontsize=12)
            ax1.set_ylabel('Drain Current (A)', color='tab:blue', fontsize=12)
            if idvg_data['sweep_type'] == 'dual':
                forward_points = idvg_data['forward_points']
                ax1.semilogy(idvg_data['vg'][:forward_points], np.abs(idvg_data['id'][:forward_points]), 'b-',
                             linewidth=2, label='Forward Sweep (Id)')
                ax1.semilogy(idvg_data['vg'][forward_points:], np.abs(idvg_data['id'][forward_points:]), 'r--',
                             linewidth=2, label='Backward Sweep (Id)')
            else:
                ax1.semilogy(idvg_data['vg'], np.abs(idvg_data['id']), 'b-', linewidth=2, label='Drain Current (Id)')
            ax1.tick_params(axis='y', labelcolor='tab:blue')
            ax1.legend(loc='upper left')

            # 栅极电流（右Y轴）
            ax2 = ax1.twinx()
            ax2.set_ylabel('Gate Current (A)', color='tab:green', fontsize=12)
            ax2.semilogy(idvg_data['vg'], np.abs(idvg_data['ig']), 'g-.', linewidth=2, label='Gate Current (Ig)')
            ax2.axhline(y=self.gate_current_limit, color='red', linestyle='--',
                        label=f'Ig Limit: {self.gate_current_limit:.2e}A')
            ax2.tick_params(axis='y', labelcolor='tab:green')
            ax2.legend(loc='upper right')

            # 标注阈值电压
            vt = self.extract_threshold_voltage(idvg_data)
            if vt:
                ax1.axvline(x=vt, color='purple', linestyle='-.', linewidth=2, label=f'Threshold: {vt:.4f}V')
                ax1.legend(loc='upper left')

            # 标题和保存
            sweep_type = 'Dual-Sweep' if idvg_data['sweep_type'] == 'dual' else 'Single-Sweep'
            target_vt_str = f"{idvg_data['target_vt']:.1f}V" if isinstance(idvg_data['target_vt'], float) else str(
                idvg_data['target_vt'])
            plt.title(
                f'Device {self.device_id} - IDVG ({sweep_type}) - Cycle {idvg_data["cycle"]}, Target Vt: {target_vt_str}',
                fontsize=14)
            ax1.grid(True, alpha=0.3)
            plt.tight_layout()
            plt.savefig(filename, dpi=100)
            plt.close()
            print(f"IDVG曲线保存至: {filename}")
            return True
        except Exception as e:
            print(f"IDVG曲线绘制失败: {str(e)}")
            return False

