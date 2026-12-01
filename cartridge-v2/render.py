"""Render the actual Lua drawing code with Pillow; not a hardware emulator."""
import argparse
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from lupa.lua54 import LuaRuntime


def render(state, page, font_path):
    image = Image.new('RGB', (480, 480))
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(str(font_path), 16)
    lua = LuaRuntime(unpack_returned_tuples=False)
    g = lua.globals()
    g.getcolor = lambda r,g,b: (r,g,b)
    g.cls = lambda c: draw.rectangle((0,0,479,479),fill=c)
    g.line = lambda x,y,x2,y2,c: draw.line((x,y,x2,y2),fill=c)
    g.trifill = lambda x,y,x2,y2,x3,y3,c: draw.polygon(((x,y),(x2,y2),(x3,y3)),fill=c)
    g.circ = lambda x,y,r,c: draw.ellipse((x-r,y-r,x+r,y+r),outline=c)
    g.print = lambda t,x,y,c,*_: draw.text((x,y),str(t),font=font,fill=c)
    def text(value,cx,y,width,color,*_):
        # Firmware uses 8px Latin / 16px CJK. Preview intentionally stays 16px.
        out='';used=0
        for ch in str(value):
            size=8 if ord(ch)<128 else 16
            if used+size>width:break
            out+=ch;used+=size
        draw.text((cx-draw.textlength(out,font=font)/2,y-3),out,font=font,fill=color)
    g.TMText=text
    root=Path(__file__).parent
    lua.execute((root/'interaction.lua').read_text('utf-8'))
    lua.execute((root/'screen.lua').read_text('utf-8'))
    ui=g.TMV2UI(lambda *_: True)
    s=dict(ready=True,phase='idle',page='home',target='Codex',can_fill=True)
    s.update(state)
    ui.state(ui,lua.table_from(s,recursive=True),s['ready'],False,'')
    ui.page=page
    g.TMV2Draw(ui,1234)
    mask=Image.new('L',(480,480));ImageDraw.Draw(mask).ellipse((0,0,479,479),fill=255)
    result=Image.new('RGB',(480,480),(12,16,14));result.paste(image,mask=mask)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--font',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    scenes=[('Home',{},'home'),('Targets',dict(page='targets',target_names=['Codex','豆包','ZCode','ChatGPT','Claude','Perplexity'],target_index=3,target_start=0,target_count=9,target_choice='ZCode'),'targets'),
            ('Recording',dict(phase='recording'),'home'),('Review',dict(phase='review'),'home'),
            ('Send',dict(send_seconds=4),'home'),('Tools',{},'menu')]
    sheet=Image.new('RGB',(1440,1020),(12,16,14));draw=ImageDraw.Draw(sheet)
    for i,(name,state,page) in enumerate(scenes):
        im=render(state,page,args.font);im.save(args.output/(name.lower()+'.png'))
        x,y=(i%3)*480,(i//3)*510
        sheet.paste(im,(x,y+30));draw.text((x+20,y+8),name,fill=(205,239,215))
    sheet.save(args.output/'v2-contact-sheet.png')


if __name__=='__main__':main()
