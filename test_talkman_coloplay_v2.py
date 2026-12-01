"""Real V2 Lua and desktop semantics, fake firmware/USB. No native device access."""
from collections import deque
import json
from pathlib import Path
import unittest
from unittest.mock import MagicMock, patch

from lupa.lua54 import LuaRuntime, lua_type
from talkman_airdata import Frames, packet
from talkman_coloplay_protocol import validate_config
from talkman_coloplay_usb import hello_packet
from talkman_coloplay_v2 import V2Wire, V2Session, EVENT, DISPLAY, PROTOCOL, MODEL

ROOT=Path(__file__).parent/'cartridge-v2'


class Device:
    def __init__(self):
        self.lua=LuaRuntime(unpack_returned_tuples=True)
        self.rx=deque();self.sent=[];self.ready=True;self.depth=0
        g=self.lua.globals()
        def plain(v):
            if lua_type(v)!='table':return v
            values=dict(v.items())
            if values and set(values)==set(range(1,len(values)+1)):
                return [plain(values[i]) for i in range(1,len(values)+1)]
            return {k:plain(x) for k,x in values.items()}
        def decode(data):
            try:return self.lua.table_from(json.loads(data),recursive=True)
            except (ValueError,TypeError):return None
        g.encode=lambda v:json.dumps(plain(v),ensure_ascii=False)
        g.decode=decode
        g.airdata_ready=lambda:self.ready
        g.airdata_depth=lambda *_:self.depth
        g.airdata_get=lambda _:self.rx.popleft() if self.rx else None
        g.airdata_send=lambda kind,data,prio,tag,sub:self.sent.append(packet(kind,data.encode(),priority=prio)) or True
        self.lua.execute("package.preload.cjson_safe=function() return {encode=encode,decode=decode} end")
        self.lua.execute((ROOT/'transport.lua').read_text('utf-8'))
        self.link=g.TMV2Transport()
        self.actions=[]
        self.lua.execute((ROOT/'interaction.lua').read_text('utf-8'))
        self.ui=g.TMV2UI(lambda a,n:self.actions.append((a,n)) or True)

    def receive(self,data):
        for frame in Frames().feed(data):self.rx.append((frame.data.decode(),frame.kind))

    def step(self,t):self.link.step(self.link,t)

    def state(self,**kw):
        self.ui.state(self.ui,self.lua.table_from(dict(ready=True,phase='idle',page='home',can_fill=True,**kw),recursive=True),True,False,'')

    def touch(self,x,y,down,turn=0):self.ui.step(self.ui,x,y,down,turn)


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.config=validate_config({});self.wire=V2Wire(self.config);self.d=Device()
        self.stamp={'full':(1,2)}

    def connect(self):
        self.d.receive(hello_packet(self.config,self.wire));self.d.step(0)
        frame=Frames().feed(self.d.sent.pop())[0]
        self.assertEqual(self.wire.accept(frame,{}, {},0),('wake',None))
        self.d.receive(self.wire.display(dict(ready=True,phase='idle',page='home'),7));self.d.step(100)
        self.assertTrue(self.d.link.active)

    def action(self,a='record_start',t=120):
        self.assertTrue(self.d.link.action(self.d.link,a,1));self.d.step(t)
        return Frames().feed(self.d.sent[-1])[0]

    def test_negotiate_capabilities_and_new_types(self):
        self.connect();self.assertTrue(self.wire.paired)
        frame=self.action();self.assertEqual(frame.kind,EVENT)
        event=self.wire.accept(frame,{7:.1},{7:self.stamp},.12)
        self.assertEqual(event[0],'action');self.assertEqual(event[1]['stamp'],self.stamp)

    def test_old_host_never_enables_v2(self):
        self.d.receive(hello_packet(self.config));self.d.step(0)
        self.assertFalse(self.d.link.active);self.assertFalse(self.d.sent)

    def test_retry_same_sequence_executes_once(self):
        self.connect();frame=self.action()
        first=self.wire.accept(frame,{7:.1},{7:self.stamp},.12)
        self.assertEqual(first[0],'action')
        self.d.step(400);second=Frames().feed(self.d.sent[-1])[0]
        self.assertEqual(self.wire.accept(second,{7:.1},{7:self.stamp},.4),('keep',None))
        self.wire.ack=1;self.wire.result='ok'
        self.d.receive(self.wire.display(dict(ready=True,phase='recording'),8));self.d.step(450)
        self.assertIsNone(self.d.link.pending);self.assertEqual(self.d.link.result,'ok')

    def test_stale_action_acknowledged_but_not_dispatched(self):
        self.connect();frame=self.action()
        self.assertEqual(self.wire.accept(frame,{7:-2},{7:self.stamp},.12),('keep',None))
        self.assertEqual((self.wire.ack,self.wire.result),(1,'stale'))

    def test_wrong_session_model_and_duplicate_sequence_rejected(self):
        self.d.receive(hello_packet(self.config,self.wire));self.d.step(0)
        f=Frames().feed(self.d.sent[-1])[0];data=json.loads(f.data)
        for patch in ({'session':'0'*32},{'model':'coloplay-v1'},{'screen':[240,240]}, {'v':True}):
            bad=Frames().feed(packet(EVENT,json.dumps(data|patch).encode(),priority=1))[0]
            self.assertIsNone(self.wire.accept(bad,{}, {},0))
        self.assertFalse(self.wire.paired)

    def test_lease_expiry_stops_all_unsolicited_tx(self):
        self.connect();self.d.step(1700);before=len(self.d.sent)
        for t in range(1800,60000,100):self.d.step(t)
        self.assertFalse(self.d.link.active);self.assertEqual(len(self.d.sent),before)
        self.assertEqual(self.d.link.session,'')

    def test_queue_backpressure_and_bounded_retries(self):
        self.connect();self.d.depth=4;before=len(self.d.sent)
        self.d.link.action(self.d.link,'fill',1)
        for t in range(120,1400,20):self.d.step(t)
        self.assertEqual(len(self.d.sent),before);self.assertFalse(self.d.link.active)

    def test_unplug_and_stale_display_cannot_reconnect(self):
        self.connect();self.d.ready=False;self.d.step(120);self.d.ready=True
        self.d.receive(self.wire.display(dict(ready=True),8));self.d.step(200)
        self.assertFalse(self.d.link.active)

    def test_millisecond_wrap_preserves_short_lease(self):
        self.connect();self.d.link.received=2147483600
        self.d.step(-2147483600);self.assertTrue(self.d.link.active)

    def test_no_automatic_actions_or_microphone(self):
        self.connect()
        for t in (200,400,800):self.d.step(t)
        self.assertTrue(all(json.loads(Frames().feed(p)[0].data)['kind']!='action' for p in self.d.sent))

    def test_malformed_action_and_out_of_page_pick_are_rejected(self):
        self.connect()
        data=json.loads(self.action().data)
        for action,steps in (([],1),({},1),('target_pick',7),('target_pick',8)):
            f=Frames().feed(packet(EVENT,json.dumps(data|dict(action=action,steps=steps)).encode(),priority=1))[0]
            self.assertIsNone(self.wire.accept(f,{7:.1},{7:self.stamp},.12))
        self.assertEqual(self.wire.last_seq,0)


class TouchTests(unittest.TestCase):
    def setUp(self):
        self.d=Device();self.d.state();self.d.touch(240,410,False)

    def test_release_triggers_once_and_hold_never_repeats(self):
        self.d.touch(240,410,True)
        for _ in range(100):self.d.touch(240,410,True)
        self.assertFalse(self.d.actions)
        self.d.touch(240,410,False);self.d.touch(240,410,False)
        self.assertEqual(self.d.actions,[('record_start',1)])

    def test_slide_out_then_back_cancels(self):
        self.d.touch(240,410,True);self.d.touch(0,0,True)
        self.d.touch(240,410,True);self.d.touch(240,410,False)
        self.assertFalse(self.d.actions)

    def test_state_change_while_down_cancels(self):
        self.d.touch(240,410,True)
        self.d.ui.state(self.d.ui,self.d.lua.table_from(dict(ready=True,phase='recording')),True,False,'')
        self.d.touch(240,410,False);self.assertFalse(self.d.actions)

    def test_turn_does_not_press_or_commit(self):
        self.d.touch(0,0,False,1)
        self.assertEqual(self.d.actions,[('move_next',1)])
        self.d.actions.clear();self.d.ui.page='targets'
        self.d.touch(0,0,False,-1)
        self.assertEqual(self.d.actions,[('target_previous',1)])

    def test_turn_while_touching_cancels_both(self):
        self.d.touch(240,410,True);self.d.touch(240,410,True,1);self.d.touch(240,410,False)
        self.assertFalse(self.d.actions)

    def test_offline_no_business_actions(self):
        self.d.ui.state(self.d.ui,self.d.lua.table_from({}),False,False,'')
        self.d.touch(240,240,True);self.d.touch(240,240,False);self.d.touch(0,0,False,1)
        self.assertFalse(self.d.actions)

    def test_full_target_page_still_has_cancel(self):
        self.d.ui.s=self.d.lua.table_from(dict(ready=True,phase='idle',target_names=['A','B','C','D','E','F']),recursive=True)
        self.d.ui.page='targets'
        items=self.d.ui['items'](self.d.ui)
        self.assertEqual(items[7][1],'target_cancel')

    def test_base_button_returns_only_after_three_seconds_and_handles_wrap(self):
        hold=self.d.ui['base_button']
        self.assertFalse(hold(self.d.ui,True,100))
        self.assertFalse(hold(self.d.ui,True,3099))
        self.assertFalse(hold(self.d.ui,False,3099))
        self.assertFalse(hold(self.d.ui,True,2147483000))
        self.assertTrue(hold(self.d.ui,True,-2147481296))
        self.assertTrue(self.d.ui.exited)


class DeliveryLabelTests(unittest.TestCase):
    def test_latest_companion_fill_confirmation_labels_and_restores(self):
        from types import SimpleNamespace
        from talkman_delivery_ui import DeliveryUIMixin

        class Button:
            label = ''

        class Probe(DeliveryUIMixin):
            def set_button_label(self, button, label):
                button.label = label

        probe = Probe()
        probe.pending_delivery = dict(token='test')
        probe.sync_mode_var = SimpleNamespace(get=lambda: False)
        probe.target_button = Button()
        probe.compact_fill = Button()
        probe.refresh_delivery_button_labels()
        self.assertEqual(probe.target_button.label, '下发')
        self.assertEqual(probe.compact_fill.label, '下发')
        probe.pending_delivery = None
        probe.refresh_delivery_button_labels()
        self.assertEqual(probe.target_button.label, '填入 Agent')
        self.assertEqual(probe.compact_fill.label, '填入')


class DesktopIntegrationTests(unittest.TestCase):
    # Same isolated Tk harness as the established desktop regression suite.
    # No native desktop services, microphone, model request or USB acquisition.
    def setUp(self):
        from test_talkman_coloplay import DesktopTests
        DesktopTests.setUp(self)
        self.session=V2Session(self.device,'test-session')
        self.session.enabled=True
        self.device.local_session=self.session

    def tearDown(self):
        from test_talkman_coloplay import DesktopTests
        DesktopTests.tearDown(self)

    def act(self, action, steps=1):
        return self.session.perform(dict(action=action,steps=steps,stamp=self.session.stamp()))

    def test_actual_snapshot_and_unicode_caret_backspace_undo(self):
        a=self.app
        a.set_text('甲乙丙');a.text.mark_set('insert','end-1c')
        self.assertEqual(self.session.display_state()['phase'],'idle')
        self.assertEqual(self.act('move_previous'),'ok')
        self.assertEqual(a.text.index('insert'),'1.2')
        self.assertEqual(self.act('backspace'),'ok')
        self.assertEqual(a.current_text(),'甲丙')
        self.assertEqual(self.act('undo'),'ok')
        self.assertEqual(a.current_text(),'甲乙丙')

    def test_review_never_applies_without_confirmation_even_if_preference_off(self):
        a=self.app;a.set_text('原文');a.preview_ai_var.set(False)
        self.assertEqual(self.act('review_start'),'ok')
        event,token,_=a.run_worker.call_args.args
        a.events.put((event,token,'ok','改写'))
        a.poll_events();a.after_cancel(a.poll_job);a.poll_job=None
        self.assertEqual(a.current_text(),'原文');self.assertIsNotNone(a.ai_review)
        self.assertEqual(self.act('review_cancel'),'ok')
        self.assertIsNone(a.ai_review);self.assertEqual(a.current_text(),'原文')

    def test_real_usb_bridge_ignores_old_session_and_legacy_queued_events(self):
        from talkman_coloplay_usb import UsbBridge
        import queue,threading,time
        wire=MagicMock();wire.events=queue.Queue();wire.lock=threading.Lock()
        wire.touch=V2Wire(self.device.config)
        with patch('talkman_coloplay_usb.UsbWire',return_value=wire):
            bridge=UsbBridge(self.device,quiet=True)
        current=wire.touch.session
        now=time.monotonic()
        wire.events.put(('touch_wake',dict(session=current,event=None),now))
        bridge.poll()
        self.assertIsInstance(bridge.session,V2Session)
        a=self.app;a.set_text('保留')
        stale=dict(seq=1,action='clear',steps=1,stamp=bridge.session.stamp())
        wire.events.put(('touch_action',dict(session='old',event=stale),now))
        wire.events.put(('wake',None,now))
        wire.events.put(('buttons',dict(mask=2,stamp=None),now))
        bridge.poll()
        self.assertEqual(a.current_text(),'保留');self.assertEqual(wire.touch.ack,0)
        bridge.close()


class SemanticTests(unittest.TestCase):
    def setUp(self):
        self.c=MagicMock();self.c.paused.return_value=False
        self.c.target_candidates=[];self.c.target_preview=None
        self.c.stamp.return_value=('stable',);self.c.action_stamp.side_effect=lambda kind:(kind,1)
        self.c.device_send_pending.return_value=False;self.c.phase.return_value=('idle','')
        self.c.app.input_picker.active=False;self.c.cycling=False
        self.s=V2Session(self.c);self.s.enabled=True

    def event(self,action,stamp=None):return dict(action=action,seq=1,steps=1,stamp=self.s.stamp() if stamp is None else stamp)

    def test_no_fallback_from_stop_send_or_review_confirm_to_idle(self):
        for action in ('record_stop','send','review_accept','review_cancel'):
            self.assertEqual(self.s.perform(self.event(action)),'blocked')
        self.c.execute.assert_not_called()

    def test_stop_uses_operation_stamp_not_changing_transcript(self):
        self.c.phase.return_value=('recording','');e=self.event('record_stop')
        self.c.stamp.return_value=('new transcript',)
        self.assertEqual(self.s.perform(e),'ok');self.c.execute.assert_called_once_with('stop',steps=1)

    def test_clear_backspace_and_selection_are_explicit(self):
        for action,semantic in [('clear','clear'),('backspace','delete'),('select_toggle','select')]:
            self.assertEqual(self.s.perform(self.event(action)),'ok')
            self.c.execute.assert_called_with(semantic,steps=1)

    def test_stale_target_or_document_blocks_fill(self):
        e=self.event('fill');self.c.stamp.return_value=('changed',)
        self.assertEqual(self.s.perform(e),'stale');self.c.execute.assert_not_called()

    def test_send_requires_existing_pending_delivery(self):
        self.c.device_send_pending.return_value=True
        self.assertEqual(self.s.perform(self.event('send')),'ok')
        self.c.execute.assert_called_once_with('send',steps=1)

    def test_paused_never_executes(self):
        self.c.paused.return_value=True
        self.assertEqual(self.s.perform(self.event('record_start')),'blocked')
        self.c.execute.assert_not_called()


if __name__=='__main__':unittest.main()
