"""Second-generation semantic input. No USB, model or OS access at import time.

Type 22 is reserved by TALKMAN for negotiated V2 events; type 19 stays V1.
One action is outstanding at a time. Acknowledgements are repeated in state,
so a lost reply cannot make record/confirm/send execute twice.
"""
from __future__ import annotations

import json
import secrets
import time

from talkman_airdata import packet
from talkman_coloplay_protocol import config_id

EVENT, DISPLAY = 22, 23
PROTOCOL = 'TM_TOUCH_2'
MODEL = 'coloplay-v2'
BUILD = 2
ACTIONS = frozenset(('record_start', 'command_start', 'record_stop', 'cancel',
    'review_start', 'review_accept', 'review_cancel', 'move_previous', 'move_next',
    'select_toggle', 'target_open', 'target_previous', 'target_next', 'target_pick',
    'target_commit', 'target_cancel', 'fill', 'send', 'send_cancel', 'backspace',
    'clear', 'undo', 'toggle', 'exit', 'input_previous', 'input_next', 'input_confirm'))


class V2Wire:
    """Owned by the USB worker, except ack reads/writes under the parent's lock."""
    def __init__(self, config):
        self.config = config
        self.session = secrets.token_hex(16)
        self.paired = False
        self.last_seq = 0
        self.ack = 0
        self.result = ''

    def hello_fields(self):
        return dict(touch_protocol=PROTOCOL, touch_session=self.session)

    def accept(self, frame, frames, stamps, now):
        if frame.kind != EVENT or frame.priority != 1 or frame.tag or frame.sub or len(frame.data) > 768:
            return None
        try:
            m = json.loads(frame.data.decode('utf-8'))
        except (ValueError, UnicodeError):
            return None
        if not isinstance(m, dict) or m.get('protocol') != PROTOCOL or type(m.get('v')) is not int or m['v'] != 2:
            return None
        if (m.get('session') != self.session or m.get('token') != self.config['token']
                or m.get('config') != config_id(self.config)):
            return None
        if m.get('kind') == 'hello':
            if m.get('model') != MODEL or m.get('screen') != [480, 480] or m.get('input') != 'touch+ring':
                return None
            if self.paired:
                return ('keep', None)
            self.paired = True
            return ('wake', None)
        if not self.paired:
            return None
        if m.get('kind') == 'keep':
            return ('keep', None)
        if m.get('kind') != 'action' or not isinstance(m.get('action'), str) or m.get('action') not in ACTIONS:
            return None
        seq, fid, steps = m.get('seq'), m.get('frame'), m.get('steps', 1)
        if (type(seq) is not int or not 1 <= seq <= 2147483647 or type(fid) is not int
                or type(steps) is not int or not 1 <= steps <= 8):
            return None
        if m['action'] == 'target_pick' and steps > 6:
            return None
        if seq <= self.last_seq:
            return ('keep', None)  # repeated state carries the previous ack
        if seq != self.last_seq + 1:
            return None
        self.last_seq = seq
        if fid not in frames or now - frames[fid] > 1.5:
            self.ack, self.result = seq, 'stale'
            return ('keep', None)
        return ('action', dict(seq=seq, action=m['action'], steps=steps, stamp=stamps.get(fid)))

    def display(self, state, fid):
        payload = dict(protocol=PROTOCOL, v=2, model=MODEL, session=self.session,
                       token=self.config['token'], config=config_id(self.config),
                       frame=fid, ack=self.ack, result=self.result, state=state)
        data = json.dumps(payload, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
        if len(data) > 4096:
            raise ValueError('二代状态超过 4096 字节')
        return packet(DISPLAY, data, seq=fid)


class V2Session:
    """Dispatch explicit V2 actions into existing, verified desktop transactions."""
    def __init__(self, controller, session_id=None):
        self.controller = controller
        self.session_id = session_id
        self.force_review = True
        self.device_build = BUILD
        self.source = 'usb'
        self.enabled = False
        self.turns = 0
        from talkman_coloplay_protocol import Intent
        self.lease = Intent()
        self.page = 'home'
        self.now = 0

    def reset(self, *, cancel_navigation=True, cancel_send=True):
        self.lease.cancel()
        self.turns = 0
        if cancel_navigation:
            self.controller.cancel_navigation()
        if cancel_send:
            self.controller.cancel_device_send()
        self.page = 'home'

    def drain_turns(self):
        pass  # explicit, bounded rotations are acknowledged one message at a time

    def stamp(self):
        c = self.controller
        candidates = c.target_candidates if c.target_candidates is not None else c.target_windows()
        preview = c.target_preview
        return dict(full=c.stamp(), stop=c.action_stamp('stop'), cancel=c.action_stamp('cancel'),
                    send=c.action_stamp('send'), targets=tuple(w.session_key() for w in candidates),
                    preview=preview.session_key() if preview else None)

    def perform(self, event):
        c, a = self.controller, self.controller.app
        action, displayed = event['action'], event['stamp']
        if not self.enabled or c.paused() or not isinstance(displayed, dict):
            return 'blocked'
        current = self.stamp()
        key = {'record_stop': 'stop', 'cancel': 'cancel', 'send': 'send'}.get(action, 'full')
        if displayed.get(key) != current[key]:
            return 'stale'
        if action.startswith('target_') and (displayed.get('targets') != current['targets']
                                            or displayed.get('preview') != current['preview']):
            return 'stale'
        phase = c.phase()[0]
        semantic = None
        if c.device_send_pending():
            semantic = {'send': 'send', 'send_cancel': 'cancel_send',
                        'record_start': 'record', 'command_start': 'rewrite'}.get(action)
        elif a.input_picker.active:
            semantic = {'input_previous': 'input_previous', 'input_next': 'input_next',
                        'input_confirm': 'input_confirm', 'cancel': 'input_cancel'}.get(action)
        elif phase in ('opening', 'recording'):
            semantic = {'record_stop': 'stop', 'cancel': 'cancel'}.get(action)
        elif phase == 'review':
            semantic = {'review_accept': 'confirm_review', 'review_cancel': 'cancel',
                        'move_previous': 'review_previous', 'move_next': 'review_next'}.get(action)
        elif phase == 'idle' and not c.cycling:
            if action == 'target_open':
                c.preview_target(0)
                self.page = 'targets'
                c.local_notice('转环预览 Agent，点屏幕中央确认选择')
                return 'ok'
            if action == 'target_cancel':
                c.cancel_navigation()
                self.page = 'home'
                return 'ok'
            if action == 'target_pick':
                windows = c.target_candidates or []
                index = max(0, c.snapshot()['target_index'] - 1)
                index = index // 6 * 6 + event['steps'] - 1
                if index >= len(windows) or c.target_scanning:
                    return 'blocked'
                c.target_preview = windows[index]
                c.target_due = time.monotonic()
                return 'ok'
            if action == 'undo':
                c.cancel_device_send(); c.cancel_navigation(); a.undo()
                return 'ok'
            semantic = dict(record_start='record', command_start='rewrite', review_start='ai',
                            move_previous='move_previous', move_next='move_next', select_toggle='select',
                            target_previous='target_previous', target_next='target_next',
                            target_commit='target_commit', backspace='delete', clear='clear', toggle='toggle').get(action)
            if action == 'fill' and c.semantic('fill') == 'fill':
                semantic = 'fill'
            if action == 'exit':
                self.enabled = False
                self.reset()
                c.set_active(False)
                return 'ok'
        elif phase in ('processing', 'permission') and action == 'cancel':
            semantic = 'cancel'
        if semantic is None:
            return 'blocked'
        if action.startswith('target_') and self.page != 'targets':
            return 'blocked'
        if action == 'target_commit' and (c.target_scanning or c.target_preview is None):
            return 'blocked'
        # Do not fall back from an expired send to rewrite, or from stop to start.
        c.execute(semantic, steps=event['steps'])
        if action == 'target_commit':
            self.page = 'home'
        if semantic in ('target_previous', 'target_next'):
            c.local_notice('转环预览 Agent，点屏幕中央确认选择')
        return 'ok'

    def display_state(self):
        c = self.controller
        state = c.snapshot()
        # Send no document, credentials, window titles, or input coordinates.
        keys = ('phase', 'title', 'target', 'can_fill', 'send_seconds', 'selecting',
                'selection_count', 'hidden', 'input_selecting', 'input_index', 'input_count',
                'input_error', 'input_loading', 'target_scanning', 'cycling', 'target_error')
        result = {k: state[k] for k in keys}
        result.update(ready=self.enabled, build=BUILD, page=self.page)
        if self.page == 'targets':
            windows = c.target_candidates if c.target_candidates is not None else c.target_windows()
            index = max(0, state['target_index'] - 1)
            start = index // 6 * 6
            def name(window):
                label = ''.join(ch for ch in str(window.app) if ch.isprintable())[:14]
                same = [w for w in windows if w.app == window.app]
                if len(same) > 1:
                    number = next(i+1 for i,w in enumerate(same) if w.session_key()==window.session_key())
                    label += f' ({number})'
                return label
            result.update(target_index=index+1 if windows else 0, target_count=len(windows), target_start=start,
                          target_names=[name(w) for w in windows[start:start+6]],
                          target_choice=state['target_choice'][:28])
        return result
