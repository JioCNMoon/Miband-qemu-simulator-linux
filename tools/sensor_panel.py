"""传感器控制面板（Linux 版，Tkinter）。

等价 Windows 版 SensorWindow.ps1，通过文件队列与运行中的模拟器交互：
 - 只读：轮询 artifacts/**/sensor-status.json 展示传感器状态
 - 写入：向会话的 sensor-requests 投递请求（旋转/传感器/亮度等）
"""
import argparse
import json
import time
import uuid
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def find_session(model):
    """查找最近的活跃会话目录。"""
    root = ROOT / 'models' / model
    parents = ('offline-sessions', 'raw-bluetooth-sessions') if model == 'band11' \
        else ('sessions', 'verification')
    best = None
    for parent in parents:
        for p in (root / 'artifacts' / parent).glob('*/sensor-status.json'):
            try:
                s = json.loads(p.read_text('utf8'))
                if s.get('connected') and 0 <= time.time() - s['updated_at'] < 8:
                    key = s['updated_at']
                    if best is None or key > best[0]:
                        best = (key, p.parent, s)
            except (OSError, ValueError, KeyError):
                continue
    return (best[1], best[2]) if best else (None, None)


def send_request(session_dir, request):
    """向会话投递控制请求并等待应答。"""
    if session_dir is None:
        return {'ok': False, 'error': '没有运行中的会话'}
    name = uuid.uuid4().hex + '.json'
    req_dir = session_dir / 'sensor-requests'
    reply = session_dir / 'sensor-replies' / name
    req_dir.mkdir(parents=True, exist_ok=True)
    (session_dir / 'sensor-replies').mkdir(parents=True, exist_ok=True)
    (req_dir / name).write_text(json.dumps(dict(request, expires_at=time.time() + 6)), encoding='utf8')
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        if reply.exists():
            try:
                return json.loads(reply.read_text('utf8'))
            finally:
                reply.unlink(missing_ok=True)
        time.sleep(0.05)
    return {'ok': False, 'error': '控制请求超时'}


def gui(model, tools=False):
    try:
        import tkinter as tk
        from tkinter import ttk, scrolledtext
    except ImportError:
        # 无 GUI 环境时，输出最近会话状态（纯文本回退）
        folder, state = find_session(model)
        if not state:
            print(f'没有找到 {model} 的运行会话。')
            return 0
        print(json.dumps(state, ensure_ascii=False, indent=2))
        return 0

    root = tk.Tk()
    root.title(f'Sensor Panel - {model}')
    root.geometry('640x520')

    top = ttk.Frame(root, padding=10)
    top.pack(fill='x')
    ttk.Label(top, text=f'传感器控制面板 · {model}', font=('', 14, 'bold')).pack(side='left')
    conn = tk.StringVar(value='未连接')
    lbl = ttk.Label(top, textvariable=conn, foreground='#888')
    lbl.pack(side='right')

    text = scrolledtext.ScrolledText(root, wrap='word', height=16)
    text.pack(fill='both', expand=True, padx=10, pady=6)

    ctrl = ttk.Frame(root, padding=10)
    ctrl.pack(fill='x')
    status = tk.StringVar(value='')

    def do_rotation(angle):
        r = send_request(folder_holder[0], {'operation': 'rotation', 'value': angle})
        status.set(str(r))

    folder_holder = [None]
    if tools:
        for i, angle in enumerate((0, 90, 180, 270)):
            ttk.Button(ctrl, text=f'旋转 {angle}°',
                       command=lambda a=angle: do_rotation(a)).grid(row=0, column=i, padx=3)

    ttk.Label(ctrl, textvariable=status, foreground='#555').grid(row=1, column=0, columnspan=4, pady=(8, 0), sticky='w')

    def refresh():
        folder, state = find_session(model)
        folder_holder[0] = folder
        if not state:
            conn.set('未连接')
            lbl.configure(foreground='#888')
            text.delete('1.0', 'end')
            text.insert('end', '等待模拟器会话启动…\n（先启动对应型号的模拟器）')
        else:
            conn.set('已连接')
            lbl.configure(foreground='#0a0')
            st = state.get('state', {})
            view = {k: st.get(k) for k in st if k in
                    ('panel', 'accel', 'gyro', 'ambient', 'battery', 'charger',
                     'heart_rate', 'spo2', 'temperature', 'nfc')}
            if not view:
                view = st
            text.delete('1.0', 'end')
            text.insert('end', json.dumps(view, ensure_ascii=False, indent=2))
        root.after(500, refresh)

    refresh()
    root.mainloop()
    return 0


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--model', required=True, choices=('band11', 'band10pro'))
    p.add_argument('--tools', action='store_true', help='显示控制按钮（DID/旋转工具）')
    args = p.parse_args()
    return gui(args.model, args.tools)


if __name__ == '__main__':
    sys.exit(main())
