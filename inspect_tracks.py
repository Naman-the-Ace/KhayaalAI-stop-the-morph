"""Optional local inspection: annotated sample contact sheet (private image)."""
import argparse
import json
from pathlib import Path
from PIL import Image,ImageDraw
from fix import read_video, ROOT

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('input',type=Path);ap.add_argument('output',type=Path)
    ap.add_argument('--track',type=Path,default=ROOT/'tracks'/'face1.json')
    ap.add_argument('--stride',type=int,default=6)
    args=ap.parse_args()
    if args.stride<1: ap.error('stride must be positive')
    frames,_=read_video(args.input)
    annotations=json.loads(args.track.read_text())['face']
    rows=annotations[::args.stride]
    sheet=Image.new('RGB',(3*300,((len(rows)+2)//3)*320),'white')
    for j,a in enumerate(rows):
        i=a['frame'];p=a['points']
        x0,y0,x1,y1=min(x for x,y in p),min(y for x,y in p),max(x for x,y in p),max(y for x,y in p)
        side=max(x1-x0,y1-y0)*1.7
        cx,cy=(x0+x1)/2,(y0+y1)/2
        x,y=round(cx-side/2),round(cy-side/2);side=max(1,round(side))
        crop=Image.fromarray(frames[i]).crop((x,y,x+side,y+side)).resize((300,300))
        d=ImageDraw.Draw(crop)
        points=[((u-x)*300/side,(v-y)*300/side) for u,v in p]
        d.line(points+[points[0]],fill='cyan',width=2)
        for u,v in points: d.ellipse((u-4,v-4,u+4,v+4),fill='cyan')
        if 'visible_polygon' in a:
            d.polygon([((u-x)*300/side,(v-y)*300/side) for u,v in a['visible_polygon']],outline='yellow',width=2)
        X,Y=j%3*300,j//3*320
        sheet.paste(crop,(X,Y))
        ImageDraw.Draw(sheet).text((X+5,Y+302),f'Frame {i}',fill='black')
    args.output.parent.mkdir(parents=True,exist_ok=True)
    sheet.save(args.output)

if __name__=='__main__':main()
