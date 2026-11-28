"""Linux 启动器：选择型号与模式，调用 simulator.py 管理模拟器生命周期。

等价于 Windows 版的 Launch.cmd + Launcher.ps1，但使用纯 Python（Tkinter 可选）。
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SIM = ROOT / 'tools' / 'simulator.py'


def catalog():
    return json.loads((ROOT / 'models/models.json').read_text('utf8'))


def run_sim(args):
    """调用 simulator.py 并透传输出。"""
    cmd = [sys.executable, '-B', str(SIM)] + args
    return subprocess.call(cmd, cwd=str(ROOT))


def interactive():
    """命令行交互选择型号与模式。"""
    models = catalog()
    print('=' * 52)
    print('  小米手环 QEMU 模拟器 (Linux)')
    print('=' * 52)
    ids = list(models)
    for i, mid in enumerate(ids, 1):
        cfg = models[mid]
        print(f'  {i}. {cfg["name"]}  [{mid}] · 固件 {cfg["firmware"]} · {cfg["display"][0]}x{cfg["display"][1]}')
    print('  0. 退出')
    try:
        choice = input('\n选择型号 [1]: ').strip() or '1'
        idx = int(choice)
        if idx == 0:
            return 0
        model = ids[idx - 1]
    except (ValueError, IndexError):
        print('无效选择')
        return 2

    print('\n运行模式:')
    print('  1. 离线 · 屏幕和触摸（不占用蓝牙）')
    print('  2. 蓝牙 · 原始 HCI 直连（需 Intel 控制器）')
    mode_choice = input('选择模式 [1]: ').strip() or '1'
    mode = 'bluetooth' if mode_choice == '2' else 'offline'

    rotation = 0
    if models[model].get('rotation'):
        r = input('显示方向 0/90/180/270 [0]: ').strip() or '0'
        rotation = int(r) if r in ('0', '90', '180', '270') else 0

    print(f'\n正在启动 {models[model]["name"]}（{mode}）…')
    print('提示：关闭时按 Ctrl+C，或在另一个终端执行 stop 命令。')
    cmd = ['start', '--model', model, '--mode', mode]
    if rotation:
        cmd += ['--rotation', str(rotation)]
    return run_sim(cmd)


def gui():
    """Tkinter 图形启动器（若可用）。"""
    try:
        import tkinter as tk
        from tkinter import ttk
    except ImportError:
        print('Tkinter 不可用，回退到命令行模式。', file=sys.stderr)
        return interactive()

    models = catalog()
    root = tk.Tk()
    root.title('小米手环 QEMU 模拟器')
    root.geometry('560x420')
    result = {'code': 0}

    ttk.Label(root, text='小米手环模拟器', font=('', 18, 'bold')).pack(pady=(18, 4))
    ttk.Label(root, text='选择型号后启动；两种型号的存档各自独立。').pack(pady=(0, 14))

    frame = ttk.Frame(root, padding=12)
    frame.pack(fill='both', expand=True)

    ttk.Label(frame, text='型号:').grid(row=0, column=0, sticky='w', pady=6)
    model_var = tk.StringVar()
    model_combo = ttk.Combobox(frame, textvariable=model_var, state='readonly', width=28)
    model_combo['values'] = [f'{c["name"]} ({m})' for m, c in models.items()]
    model_combo.current(0)
    model_combo.grid(row=0, column=1, sticky='w', pady=6)

    ttk.Label(frame, text='模式:').grid(row=1, column=0, sticky='w', pady=6)
    mode_var = tk.StringVar(value='离线')
    ttk.Combobox(frame, textvariable=mode_var, state='readonly', width=28,
                 values=['离线', '蓝牙（原始 HCI）']).grid(row=1, column=1, sticky='w', pady=6)

    status = tk.StringVar(value='就绪')
    ttk.Label(frame, textvariable=status, foreground='#555').grid(row=2, column=0, columnspan=2, sticky='w', pady=8)

    def selected_id():
        text = model_var.get()
        return text.split('(')[-1].rstrip(')')

    def do_start():
        model = selected_id()
        mode = 'bluetooth' if '蓝牙' in mode_var.get() else 'offline'
        cmd = ['start', '--model', model, '--mode', mode]
        status.set(f'正在启动 {model}…')
        root.update_idletasks()
        code = run_sim(cmd)
        status.set(f'已结束（退出码 {code}）' if code == 0 else f'运行失败，请查看 userdata/{model}/startup.log')

    def open_sensors():
        run_sim(['sensors', '--model', selected_id()])

    def do_stop():
        run_sim(['stop', '--model', selected_id()])
        status.set('已请求停止')

    ttk.Button(frame, text='启动所选型号', command=do_start).grid(row=3, column=0, pady=14, sticky='ew')
    ttk.Button(frame, text='停止所选型号', command=do_stop).grid(row=3, column=1, pady=14, sticky='ew')
    ttk.Button(frame, text='传感器控制面板', command=open_sensors).grid(row=4, column=0, pady=4, sticky='ew')
    ttk.Button(frame, text='退出', command=root.destroy).grid(row=4, column=1, pady=4, sticky='ew')

    root.mainloop()
    return result['code']


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--gui', action='store_true', help='使用 Tkinter 图形界面')
    p.add_argument('--model', help='直接启动指定型号（跳过选择）')
    p.add_argument('--mode', choices=('offline', 'bluetooth'), default='offline')
    p.add_argument('--rotation', type=int, choices=(0, 90, 180, 270), default=0)
    p.add_argument('action', nargs='?', default=None,
                   help='可选：start/stop/status/check，直接透传给 simulator')
    args = p.parse_args()

    if args.action:
        return run_sim([args.action, '--model', args.model or list(catalog())[0],
                        '--mode', args.mode])
    if args.model:
        cmd = ['start', '--model', args.model, '--mode', args.mode]
        if args.rotation:
            cmd += ['--rotation', str(args.rotation)]
        return run_sim(cmd)
    if args.gui:
        return gui()
    return interactive()


if __name__ == '__main__':
    sys.exit(main())
