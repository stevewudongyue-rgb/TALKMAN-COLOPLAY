-- Single pointer; semantic actions only. Rotary button 4 is intentionally unused.
function TMV2UI(send)
 local u={page='home',s={},ready=false,pending=false,down=true,hit=nil,cancelled=true,exited=false,result='',base_started=nil,base_holding=false,base_progress=0}
 local home={{'menu','工具'},{'targets','目标'},{'command_start','指令'},{'record_start','录音'},
             {'review_start','AI改写'},{'select_toggle','选区'}}
 local menu={{'edit','编辑'},{'toggle','收起'},{'clear_confirm','清空'},{'about','连接'},
             {'update','更新'},{'undo','撤销'},{'exit_confirm','退出'},{'home','返回'}}
 local function phase(s)
  if (s.send_seconds or 0)>0 then return 'send' end
  if s.input_selecting then return 'input' end
  if s.phase=='opening' or s.phase=='recording' then return 'record' end
  if s.phase=='review' then return 'review' end
  if s.phase=='processing' or s.phase=='filling' or s.phase=='permission' or s.phase=='blocked' then return 'busy' end
  return 'idle'
 end
 function u:reset() self.down=true;self.hit=nil;self.cancelled=true;self.page='home';self.exited=false end
 function u:base_button(pressed,now)
  if not pressed then
   self.base_started=nil;self.base_holding=false;self.base_progress=0
   return false
  end
  if not self.base_holding then
   self.base_started=now;self.base_holding=true
   self.hit=nil;self.cancelled=true;self.down=true
  end
  local elapsed=(now-self.base_started)&0x7fffffff
  self.base_progress=math.min(1,elapsed/3000)
  if elapsed>=3000 then self.exited=true;return true end
  return false
 end
 function u:state(s,ready,pending,result)
  local signature=tostring(ready)..':'..phase(s)..':'..tostring(s.selecting)..':'..tostring(s.page)..':'..tostring(s.target_choice)..':'..tostring(pending)
  if self.signature~=signature then self.cancelled=true;self.hit=nil end
  self.signature=signature;self.s=s;self.ready=ready;self.pending=pending;self.result=result
  if not ready then self.page='home' end
  if s.page=='targets' then self.page='targets' end
  if s.page=='home' and self.page=='targets' then self.page='home' end
 end
 function u:items()
  local p=phase(self.s)
  if not self.ready then return {{'about','连接说明'}} end
  if p=='record' then return {{'record_stop','结束录音'},{'cancel','取消'}} end
  if p=='review' then return {{'review_accept','采用改写'},{'review_cancel','保留原文'}} end
  if p=='send' then return {{'send','确认发送'},{'send_cancel','取消发送'},{'record_start','新录音'},{'command_start','新指令'}} end
  if p=='input' then return {{'input_confirm','确认位置'},{'cancel','取消'}} end
  if p=='busy' then return {{'cancel','取消'}} end
  if self.page=='menu' then return menu end
  if self.page=='edit' then return {{'select_toggle',self.s.selecting and '结束选区' or '开始选区'},
   {'backspace','退格'},{'undo','撤销'},{'clear_confirm','清空'},{'home','返回'}} end
  if self.page=='clear_confirm' then return {{'clear','确认清空'},{'home','取消'}} end
  if self.page=='exit_confirm' then return {{'exit','退出模式'},{'home','取消'}} end
  if self.page=='about' or self.page=='update' then return {{'home','返回'}} end
  if self.page=='targets' then
   local out={}
   for i,name in ipairs(self.s.target_names or {}) do out[#out+1]={'pick:'..i,name} end
   out[#out+1]={'target_cancel','返回'}
   return out
  end
  local items={}
  for i,item in ipairs(home) do items[i]={item[1],item[2]} end
  if self.s.selecting then items[6][2]='结束选区' end
  return items
 end
 function u:center()
  local p=phase(self.s)
  if not self.ready then return nil,'等待电脑' end
  if p=='record' then return 'record_stop','结束录音' end
  if p=='review' then return 'review_accept','确认改写' end
  if p=='send' then return 'send','确认发送' end
  if p=='input' then return 'input_confirm','确认位置' end
  if p=='busy' then return nil,'请稍候' end
  if self.page=='targets' then return 'target_commit','确认目标' end
  if self.page=='home' then return self.s.can_fill and 'fill' or nil,self.s.can_fill and '填入目标' or '准备录入' end
  return 'home','返回首页'
 end
 function u:hit_test(x,y)
  local dx,dy=x-240,y-240
  local r=math.sqrt(dx*dx+dy*dy)
  if r<102 then return self:center() end
  if r<128 or r>230 then return nil end
  local items=self:items();local n=#items
  local a=(math.atan(dy,dx)+math.pi/2)%(2*math.pi)
  local index=math.floor((a+math.pi/n)/(2*math.pi/n))%n+1
  local relative=(a-(index-1)*2*math.pi/n+math.pi)%(2*math.pi)-math.pi
  if math.abs(relative)>math.pi/n-.045 then return nil end
  return items[index][1]
 end
 function u:activate(action)
  if action=='home' then
   if self.page=='targets' then send('target_cancel',1) end
   self.page='home';return
  end
  if action=='menu' or action=='edit' or action=='clear_confirm' or action=='about' or action=='update' or action=='exit_confirm' then
   self.page=action;return
  end
  if not self.ready or self.pending or self.s.ready~=true then return end
  if action=='targets' then send('target_open',1);return end
  if action:sub(1,5)=='pick:' then send('target_pick',tonumber(action:sub(6)));return end
  if action=='exit' then
   -- Exit locally. Desktop loses the short lease; do not queue an action that
   -- would be discarded immediately when _update returns to the BIOS.
   self.exited=true;return
  end
  if send(action,1) and action=='clear' then self.page='home' end
 end
 function u:step(x,y,down,turn)
  if self.base_holding then return end
  local action=self:hit_test(x,y)
  if down and not self.down then self.hit=action;self.cancelled=false end
  if down and action~=self.hit then self.cancelled=true end
  if turn~=0 then
   self.cancelled=true
   if self.ready and not self.pending and self.s.ready==true and not down then
    local p=phase(self.s);local a=nil
    if p=='input' then a=turn>0 and 'input_next' or 'input_previous'
    elseif p=='review' then a=turn>0 and 'move_next' or 'move_previous'
    elseif p=='idle' and self.page=='targets' then a=turn>0 and 'target_next' or 'target_previous'
    elseif p=='idle' and (self.page=='home' or self.page=='edit') then a=turn>0 and 'move_next' or 'move_previous' end
    if a then send(a,1) end
   end
  end
  if not down and self.down and not self.cancelled and self.hit and self.hit==action then self:activate(action) end
  if not down then self.hit=nil;self.cancelled=true end
  self.down=down
 end
 return u
end
