-- Real 480x480 display. Ring hardware is outside this canvas.
local V2C={bg=getcolor(0,5,2),ink=getcolor(125,255,171),text=getcolor(205,239,215),
 edge=getcolor(36,75,49),dim=getcolor(8,26,14),selected=getcolor(28,77,43),muted=getcolor(120,170,135)}
local function v2text(value,cx,y,maxw,col,size)
 value=tostring(value or '')
 if TMText then TMText(value,cx,y,maxw,col,size or 16,false);return end
 local out='';local width=0
 for _,cp in utf8.codes(value) do
  local w=cp<128 and 8 or 16
  if width+w>maxw then break end
  if cp>=32 and cp~=127 then out=out..utf8.char(cp);width=width+w end
 end
 print(out,cx-width/2,y,col,0,16)
end
local function xy(r,a) return 240+math.cos(a)*r,240+math.sin(a)*r end
local function wedge(a,b,fill)
 local count=16
 for i=0,count-1 do
  local p=a+(b-a)*i/count;local q=a+(b-a)*(i+1)/count
  local x1,y1=xy(128,p);local x2,y2=xy(230,p);local x3,y3=xy(230,q);local x4,y4=xy(128,q)
  trifill(x1,y1,x2,y2,x3,y3,fill);trifill(x1,y1,x3,y3,x4,y4,fill)
  line(x2,y2,x3,y3,V2C.edge);line(x1,y1,x4,y4,V2C.edge)
 end
 local x1,y1=xy(128,a);local x2,y2=xy(230,a);line(x1,y1,x2,y2,V2C.edge)
 x1,y1=xy(128,b);x2,y2=xy(230,b);line(x1,y1,x2,y2,V2C.edge)
end
function TMV2Draw(ui,now)
 cls(V2C.bg)
 local s=ui.s;local items=ui:items();local n=#items
 for i,item in ipairs(items) do
  local a=-math.pi/2+(i-1)*2*math.pi/n
  local selected=(ui.hit==item[1] and not ui.cancelled) or
    (ui.page=='targets' and (s.target_index or 0)==(s.target_start or 0)+i) or
    (item[1]=='select_toggle' and s.selecting)
  wedge(a-math.pi/n+.045,a+math.pi/n-.045,selected and V2C.selected or V2C.dim)
  local x,y=xy(177,a)
  v2text(item[2],x,y-8,110,V2C.text,16)
 end
 circ(240,240,110,V2C.edge)
 v2text('T. M. / II',240,154,180,V2C.ink,16)
 local _,label=ui:center()
 local target=s.target or 'USB'
 if ui.page=='targets' then target=s.target_choice or '寻找 Agent' end
 v2text(target,240,190,186,V2C.muted,16)
 v2text(label,240,226,180,V2C.ink,24)
 local hint='转环移动光标'
 if not ui.ready then hint='连接二代电脑端'
 elseif ui.base_holding then hint='继续按住底座键 3 秒返回'
 elseif ui.pending then hint='正在核对操作'
 elseif ui.result=='stale' or ui.result=='blocked' then hint='状态已变，请重试'
 elseif (s.send_seconds or 0)>0 then hint=tostring(s.send_seconds)..' 秒内点击发送'
 elseif s.phase=='recording' or s.phase=='opening' then hint='再次点击结束'
 elseif s.phase=='review' then hint='转环滚动桌面对照'
 elseif ui.page=='menu' or ui.page=='edit' then hint='点触区选择操作'
 elseif ui.page=='targets' then hint=tostring(s.target_index or 0)..' / '..tostring(s.target_count or 0)
 elseif ui.page=='update' then hint='官方程序导入 V2 ROM'
 elseif ui.page=='about' then hint='V2 / USB / build 1'
 elseif s.selecting then hint='已选 '..tostring(s.selection_count or 0)..' 字'
 elseif ui.page=='clear_confirm' then hint='清空后可以撤销'
 elseif ui.page=='exit_confirm' then hint='电脑客户端继续保留' end
 v2text(hint,240,270,198,V2C.muted,16)
 v2text(ui.ready and 'USB 已连接' or 'USB 等待连接',240,305,180,V2C.muted,16)
 v2text('长按底座键 3 秒返回',240,330,190,V2C.muted,16)
 -- Bounded decorative rain; does not claim to show microphone amplitude.
 if s.phase=='recording' then
  for i=0,9 do
   local y=120+((now//90+i*13)%240)
   local x=i<5 and 50+i*10 or 380+(i-5)*10
   print(i%2==0 and '1' or '0',x,y,V2C.edge,0,8)
  end
 end
end
