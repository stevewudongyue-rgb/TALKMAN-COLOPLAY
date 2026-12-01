"""V2 instructions and connection controls; no V1 cartridge export/update."""
import tkinter as tk
from tkinter import ttk

HELP = ('二代首个测试候选：480 圆屏、单点触摸、外圈只能转动。\n\n'
        '录音：点录音开始，再点结束；指令：点指令说修改要求。\n'
        '转环：默认移动光标，点选区后转动选字，再点结束选区。\n'
        '目标：点目标进入列表，转环预览，点中央确认；返回不会切换。\n'
        'AI：电脑显示前后对照，转环滚动，屏幕选择采用或保留原文。\n'
        '填入：点中央填入；成功核对后，5 秒内再次点发送才会发送。\n'
        '工具：退格、撤销、清空确认、收起窗口、版本和退出。\n\n'
        '连接：官方 COLOPLAY Desktop 导入 TalkManV2.rom，启动卡带后连接 USB。'
        '首版只使用电脑麦克风，不使用 Wi-Fi。\n'
        '更新：从本项目 GitHub 二代候选下载新包，手动导入。不要安装一代 ROM。'
        '配置单独保存在 TalkMan-COLOPLAY-V2，后续同类升级保留。\n\n'
        'USB、触摸、转环方向和长期稳定性尚待二代成品验证。')


def connection_settings(controller):
    app = controller.app
    existing = getattr(app, 'coloplay_window', None)
    if existing and existing.winfo_exists():
        existing.lift()
        return
    win = tk.Toplevel(app)
    app.coloplay_window = win
    win.title('COLOPLAY II · USB 与操作指南')
    win.transient(app)
    win.attributes('-topmost', bool(app.topmost_var.get()))
    body = ttk.Frame(win, padding=24)
    body.pack(fill='both', expand=True)
    ttk.Label(body, text='TALKMAN COLOPLAY II · Preview 1').pack(anchor='w')
    ttk.Label(body, textvariable=controller.usb_status, wraplength=560).pack(anchor='w', pady=12)
    ttk.Label(body, text=HELP, wraplength=560, justify='left').pack(fill='x')
    buttons = ttk.Frame(body)
    buttons.pack(fill='x', pady=(16, 0))
    app.button(buttons, '连接 USB', lambda: controller.select_connection('usb')).pack(side='left')
    app.button(buttons, '断开 USB', controller.disconnect_usb, style='Ghost.TButton').pack(side='left', padx=12)

    def close():
        app.coloplay_window = None
        win.destroy()
    app.button(buttons, '完成', close, style='Ghost.TButton').pack(side='right')
    win.protocol('WM_DELETE_WINDOW', close)
    win.lift()
