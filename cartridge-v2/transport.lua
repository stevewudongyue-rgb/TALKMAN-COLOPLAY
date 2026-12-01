-- Separate semantic protocol. No HID, CDC, JPEG, microphone, persistent pairing,
-- queue clearing or device reset. State lease bounds traffic after desktop exit.
function TMV2Transport()
 local json=require('cjson_safe')
 local u={active=false,state={},pending=nil,result='',seq=0,frame=-1,
  token='',config='',session='',received=nil,keep_at=nil,hello_at=nil,now=0,ack=0}
 local function elapsed(now,then_) return then_==nil and 2147483647 or ((now-then_)&0x7fffffff) end
 local function valid(s,n) return type(s)=='string' and #s==n and s:match('^[0-9a-f]+$') end
 function u:reset()
  self.active=false;self.state={};self.pending=nil;self.seq=0;self.ack=0;self.frame=-1
  self.token='';self.config='';self.session='';self.received=nil;self.keep_at=nil;self.hello_at=nil
 end
 function u:send(kind,extra)
  if not airdata_ready or not airdata_ready() or self.session=='' then return false end
  if airdata_depth then local n=airdata_depth('tx',1);if n and n>=4 then return false end end
  local m={protocol='TM_TOUCH_2',v=2,kind=kind,token=self.token,config=self.config,session=self.session}
  for k,v in pairs(extra or {}) do m[k]=v end
  local data=json.encode(m)
  return type(data)=='string' and #data<=768 and airdata_send(22,data,1,0,0)
 end
 function u:action(action,steps)
  if not self.active or self.pending or self.state.ready~=true then return false end
  self.seq=self.seq+1
  self.pending={seq=self.seq,frame=self.frame,action=action,steps=steps or 1,started=self.now,last=nil,tries=0}
  self.result=''
  return true
 end
 function u:step(now)
  self.now=now
  if not airdata_get or not airdata_send or not airdata_ready or not airdata_ready() then self:reset();return end
  if self.session~='' and elapsed(now,self.received)>=1500 then self:reset() end
  for _=1,8 do
   local d,ty=airdata_get(0)
   if d==nil then break end
   if type(d)=='string' and #d<=4096 and (ty==21 or ty==23) then
    local m=json.decode(d)
    if type(m)=='table' then
     if ty==21 and m.protocol=='TM_USB_HELLO_1' and m.v==1 and m.touch_protocol=='TM_TOUCH_2' and
        valid(m.touch_session,32) and valid(m.token,48) and valid(m.config,16) then
      if self.session=='' or self.session==m.touch_session then
       if self.session=='' then self.received=now end
       self.session=m.touch_session;self.token=m.token;self.config=m.config
       if elapsed(now,self.hello_at)>=250 then
        self:send('hello',{model='coloplay-v2',screen={480,480},input='touch+ring',build=2});self.hello_at=now
       end
      end
     elseif ty==23 and m.protocol=='TM_TOUCH_2' and m.v==2 and m.model=='coloplay-v2' and self.session~='' and
       m.session==self.session and m.token==self.token and m.config==self.config and type(m.state)=='table' and
       type(m.frame)=='number' and m.frame%1==0 and m.frame>=0 and m.frame<65536 and
       type(m.ack)=='number' and m.ack%1==0 and m.ack>=self.ack and m.ack<=self.seq then
      local distance=(m.frame-self.frame)&65535
      if self.frame<0 or (distance>0 and distance<32768) then
       self.frame=m.frame;self.state=m.state;self.received=now;self.active=true;self.ack=m.ack
       if self.pending and m.ack==self.pending.seq then self.pending=nil;self.result=m.result or '' end
      end
     end
    end
   end
  end
  if not self.active then return end
  if self.pending then
   local p=self.pending
   if elapsed(now,p.started)>1200 then self:reset();self.result='timeout';return end
   if p.tries<4 and elapsed(now,p.last)>=250 then
    if self:send('action',{seq=p.seq,frame=p.frame,action=p.action,steps=p.steps}) then
     p.last=now;p.tries=p.tries+1;self.keep_at=now
    end
   end
  elseif elapsed(now,self.keep_at)>=300 then
   if self:send('keep') then self.keep_at=now end
  end
 end
 return u
end
