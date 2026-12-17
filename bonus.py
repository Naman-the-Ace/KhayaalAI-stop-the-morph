"""Experimental local limb stabilization, with motion-aligned temporal medians."""
import argparse
import json
import time
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
from fix import ROOT, read_video, video_writer, finish, upscale, compare, warp, validate_track

PATCH=(96,96)
CANON=np.array([[48.,48.],[92.,48.],[48.,92.]])


def region_points(region):
    x,y=region['center']
    rx,ry=region['half_size']
    theta=np.deg2rad(region['angle_deg'])
    center=np.array([x,y])
    # Direction-based normalized coordinates: preserve wrist/ankle motion.
    return np.array([center,
                     center+[rx*np.cos(theta),rx*np.sin(theta)],
                     center+[-ry*np.sin(theta),ry*np.cos(theta)]])


def normalized(frame,region):
    return warp(Image.fromarray(frame),region_points(region),CANON,PATCH)


def limb_mask(current, median, amount):
    """Conservative foreground gate, never a rectangular patch."""
    a=np.asarray(current,dtype=float)
    b=np.asarray(median,dtype=float)
    yy,xx=np.indices(PATCH)
    ellipse=((xx-48)/44)**2+((yy-48)/44)**2
    feather=np.clip((1-ellipse)/.35,0,1)
    def brown(v):
        r,g,b=np.moveaxis(v,-1,0)
        return (r-g>5)&(g-b>4)&(r>40)&(b<145)&(r<220)
    # Reject excessive changes, background and newly uncovered regions.
    disagreement=np.mean(np.abs(a-b),axis=-1)
    confidence=np.clip((68-disagreement)/45,0,1)
    weight=feather*confidence*brown(a)*brown(b)*amount
    return Image.fromarray((weight*255).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(1.5))


def paste(base,plate,mask,region,scale):
    p=region_points(region)*scale
    x,y=p[0]
    radius=1.5*max(np.linalg.norm(p[1]-p[0]),np.linalg.norm(p[2]-p[0]))
    x0,y0=max(0,int(x-radius)),max(0,int(y-radius))
    x1,y1=min(base.width,int(x+radius)),min(base.height,int(y+radius))
    local=p-[x0,y0]
    base.paste(warp(plate,CANON,local,(x1-x0,y1-y0)),(x0,y0),
               warp(mask,CANON,local,(x1-x0,y1-y0)))


def run(frames,track,scale,strength):
    # Noncausal window: offline animation pipeline may use future frames.
    cached={}
    for name,items in track['regions'].items():
        crops=[normalized(frames[r['frame']],r) for r in items]
        for j,region in enumerate(items):
            window=crops[max(0,j-1):min(len(crops),j+2)]
            median=Image.fromarray(np.median(np.stack(window),axis=0).astype(np.uint8))
            # Lower weight at boundaries so the correction fades out.
            weight=strength*(.45 if j==0 or j==len(items)-1 else 1)
            mask=limb_mask(crops[j],median,weight)
            cached.setdefault(region['frame'],[]).append((median,mask,region))
    for i,frame in enumerate(frames):
        base=upscale(frame,scale)
        for plate,mask,region in cached.get(i,[]):
            paste(base,plate,mask,region,scale)
        yield np.asarray(base)


def metric(frames,track):
    result={}
    yy,xx=np.indices(PATCH)
    inside=((xx-48)/38)**2+((yy-48)/38)**2<1
    for name,items in track['regions'].items():
        patches=[]
        for region in items:
            frame=Image.fromarray(frames[region['frame']]).resize((854,480),Image.Resampling.LANCZOS)
            rgb=np.asarray(warp(frame,region_points(region),CANON,PATCH),dtype=float)/255
            gray=rgb@np.array([.299,.587,.114])
            patches.append(gray)
        result[name]={'pairs':len(patches)-1,'aligned_luma_mae':float(np.mean([
            np.mean(np.abs(a-b)[inside]) for a,b in zip(patches[:-1],patches[1:])]))}
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--track',type=Path,default=ROOT/'tracks'/'limbs2.json')
    p.add_argument('--strength',type=float,default=.80)
    p.add_argument('--scale',type=int,default=2)
    p.add_argument('--compare',type=Path);p.add_argument('--report',type=Path)
    a=p.parse_args()
    if a.scale<2 or not 0<=a.strength<=1: p.error('scale >= 2; strength in [0,1]')
    t=time.perf_counter()
    frames,fps=read_video(a.input); h,w=frames.shape[1:3]
    track=json.loads(a.track.read_text())
    validate_track(a.input,frames,track)
    writer=video_writer(a.output,(w*a.scale,h*a.scale),fps,a.input)
    for i,out in enumerate(run(frames,track,a.scale,a.strength)):
        writer.stdin.write(out.tobytes())
    finish(writer);elapsed=time.perf_counter()-t
    print(f'Bonus: {len(frames)} frames, {elapsed:.1f}s')
    if a.compare:
        a.compare.parent.mkdir(parents=True,exist_ok=True)
        compare(a.input,a.output,a.compare)
    if a.report:
        fixed,_=read_video(a.output)
        before,after=metric(frames,track),metric(fixed,track)
        result={'frames':len(frames),'processing_seconds':elapsed,'regions':{}}
        for name in before:
            x,y=before[name]['aligned_luma_mae'],after[name]['aligned_luma_mae']
            result['regions'][name]={'before':before[name],'after':after[name],
                                     'reduction_pct':100*(x-y)/x}
        a.report.parent.mkdir(parents=True,exist_ok=True)
        a.report.write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
if __name__=='__main__': main()
