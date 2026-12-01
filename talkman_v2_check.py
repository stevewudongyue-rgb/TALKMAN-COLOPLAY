"""Packaged V2 smoke check: temporary data, no USB, OS targets, mic or models."""
import json
from pathlib import Path
import tempfile
import traceback


def check(report_path):
    from talkman_app import TalkManApp
    from talkman_coloplay_v2 import V2Session
    from talkman_version import FULL_VERSION, V2_PREVIEW
    report={'version':FULL_VERSION,'passed':False,'checks':[]}
    app=None
    try:
        with tempfile.TemporaryDirectory(prefix='talkman-v2-check-') as tmp:
            root=Path(tmp)
            (root/'interface.json').write_text('{"free_mode":false}',encoding='utf-8')
            try:
                app=TalkManApp(root,desktop_services=False)
                app.withdraw()
                app.update_idletasks()
                assert V2_PREVIEW and FULL_VERSION=='0.2.0.1'
                assert app.coloplay.usb_bridge is None and app.coloplay.server is None
                report['checks'].append('独立二代版本；无硬件或模型连接')
                session=V2Session(app.coloplay,'offline')
                session.enabled=True
                app.coloplay.local_session=session
                app.set_text('二代离线自检')
                state=session.display_state()
                assert state['phase']=='idle' and state['build']==1
                assert '二代离线自检' not in json.dumps(state,ensure_ascii=False)
                report['checks'].append('实际桌面状态与二代序列化；不传正文')
                app.open_settings('coloplay')
                app.update_idletasks()
                assert app.coloplay.paused()
                app._close_settings(app.settings_window)
                report['checks'].append('二代设置页打开和关闭')
                report['passed']=True
            finally:
                if app is not None:
                    app.close_app()
    except Exception:
        report['error']=traceback.format_exc()
    Path(report_path).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    return 0 if report['passed'] else 1
