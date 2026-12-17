"""Stop the Morph: reference-guided, pose-aware cel animation restoration."""
from __future__ import annotations
import argparse
import hashlib
import json
import subprocess
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import gaussian_filter1d, sobel

ROOT = Path(__file__).resolve().parent
SIZE = (256, 336)
L = np.array([30., 100.])
R = np.array([226., 100.])
C = np.array([128., 300.])
CANON = np.array([L, R, C])
RESAMPLE = Image.Resampling.BICUBIC


def probe(path):
    data = json.loads(subprocess.check_output([
        'ffprobe','-v','error','-select_streams','v:0','-show_streams',
        '-of','json',str(path)]))['streams'][0]
    return data['width'], data['height'], data['avg_frame_rate']


def read_video(path):
    w,h,fps = probe(path)
    raw = subprocess.check_output(['ffmpeg','-v','error','-i',str(path),
                                    '-map','0:v:0','-f','rawvideo','-pix_fmt','rgb24','-'])
    frames = np.frombuffer(raw,np.uint8).reshape(-1,h,w,3)
    return frames,fps


def video_writer(path, size, fps, source=None):
    path = Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    w,h = size
    cmd = ['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24',
           '-s',f'{w}x{h}','-r',fps,'-i','-']
    if source is not None:
        cmd += ['-i',str(source),'-map','0:v:0','-map','1:a:0?','-c:a','aac','-b:a','160k']
    cmd += ['-c:v','libx264','-threads','4','-preset','fast','-crf','16',
            '-pix_fmt','yuv420p','-movflags','+faststart',str(path)]
    return subprocess.Popen(cmd,stdin=subprocess.PIPE)


def finish(writer):
    writer.stdin.close()
    if writer.wait():
        raise RuntimeError('FFmpeg encoding failed')


def affine(src, dst):
    """Return output->input coefficients for Pillow: map dst points to src."""
    a = np.column_stack([dst,np.ones(3)])
    return tuple(np.linalg.solve(a,src).T.flatten())


def warp(image, source_points, target_points=CANON, size=SIZE):
    return image.transform(size,Image.Transform.AFFINE,
                           affine(np.asarray(source_points),np.asarray(target_points)),
                           resample=RESAMPLE)


def canonical_mask():
    # Polygon follows the brow, temples, cheeks and chin, not a rectangle.
    normalized = [(0.13,-.30),(.32,-.34),(.50,-.39),(.68,-.34),(.87,-.30),
                  (.98,-.08),(.985,.15),(.94,.42),(.83,.65),(.66,.87),
                  (.50,.97),(.34,.87),(.17,.65),(.06,.42),(.015,.15),(.02,-.08)]
    mask = Image.new('L',SIZE)
    ImageDraw.Draw(mask).polygon([(L[0]+x*(R[0]-L[0]),L[1]+y*(C[1]-L[1]))
                                  for x,y in normalized],fill=255)
    return mask.filter(ImageFilter.GaussianBlur(5))


def skin_median(plate):
    """Estimate flat warm skin fills, excluding ink, irises, teeth and shadows."""
    a = np.asarray(plate,dtype=np.float32)
    y,x = np.indices(a.shape[:2])
    interior = (x>47)&(x<209)&(y>89)&(y<240)
    r,g,b = np.moveaxis(a,-1,0)
    keep = interior & (r>100)&(r-g>16)&(g-b>6)&(r-b<115)&(g>65)
    if np.sum(keep)<12:
        return np.array([204,145,106],dtype=np.float32)
    return np.median(a[keep],axis=0)


def match_skin(plate, target):
    """Shift the warm pixels strongly, dark ink and bright highlights weakly."""
    a=np.asarray(plate,dtype=np.float32)
    delta=np.clip(target-skin_median(plate),-45,45)
    r,g,b=np.moveaxis(a,-1,0)
    warm=np.clip((r-b-10)/38,0,1)*np.clip((r-35)/90,0,1)
    gain=(.12+.88*warm)[...,None]
    return Image.fromarray(np.clip(a+gain*delta,0,255).astype(np.uint8))


def plates(reference, frames, points):
    ref=Image.open(reference).convert('RGB')
    if ref.size!=(1344,756):
        raise ValueError('Expected the supplied 1344x756 Kiro character sheet.')
    # Two expressions from the provided character sheet, plus a clean,
    # pose-matched surprised expression from the original clip.
    closed = warp(ref, np.array([[1016,303],[1204,303],[1111,447]]))
    open_smile = warp(ref,np.array([[203,128],[268,128],[235.5,177]]))
    surprise = warp(Image.fromarray(frames[44]),points[44])
    calm = warp(Image.fromarray(frames[50]),points[50])
    # The final two source expressions preserve the characteristic purple eyes.
    # Retain the same open grin while changing only the eye expression.
    # The mouth plate comes from the higher-resolution close-up artwork.
    mouth_mask=Image.new('L',SIZE)
    ImageDraw.Draw(mouth_mask).ellipse((48,165,208,282),fill=255)
    mouth_mask=mouth_mask.filter(ImageFilter.GaussianBlur(8))
    open_grin=open_smile.copy()
    open_grin.paste(match_skin(closed,skin_median(open_smile)),(0,0),mouth_mask)
    mouth_mask2=Image.new('L',SIZE)
    ImageDraw.Draw(mouth_mask2).ellipse((69,178,185,280),fill=255)
    mouth_mask2=mouth_mask2.filter(ImageFilter.GaussianBlur(7))
    calm_mouth=surprise.copy()
    calm_mouth.paste(match_skin(calm,skin_median(surprise)),(0,0),mouth_mask2)
    return [closed,open_grin,surprise,calm_mouth]


def expression(index, source_plates):
    """Select an expression state, never average displaced eyes or mouths."""
    if index<=33: return source_plates[0]
    if index<=40: return source_plates[1]
    if index<=47: return source_plates[2]
    return source_plates[3]


def paste_plate(base, plate, mask, points, scale, strength, visible_polygon=None):
    """Inverse warp into a small destination ROI; feather at skin boundaries."""
    target = np.asarray(points)*scale
    x0=max(0,int(np.floor(target[:,0].min()-40*scale)))
    x1=min(base.width,int(np.ceil(target[:,0].max()+40*scale)))
    y0=max(0,int(np.floor(target[:,1].min()-55*scale)))
    y1=min(base.height,int(np.ceil(target[:,1].max()+25*scale)))
    if x1<=x0 or y1<=y0: return base
    local=target-np.array([x0,y0])
    # Prefilter before shrinking the high-resolution source. Bicubic affine
    # sampling alone aliases small, distant eyes into broken black pixels.
    face_width=np.linalg.norm(target[1]-target[0])
    prefilter=max(0.,.60*(196/max(face_width,1)-1))
    if prefilter>0:
        plate=plate.filter(ImageFilter.GaussianBlur(float(prefilter)))
    p=warp(plate,CANON,local,(x1-x0,y1-y0))
    m=warp(mask,CANON,local,(x1-x0,y1-y0))
    if visible_polygon is not None:
        # Manually rotoscoped matte clips the repair behind covering gloves.
        from PIL import ImageChops
        visibility=Image.new('L',m.size)
        ImageDraw.Draw(visibility).polygon(
            [(x*scale-x0,y*scale-y0) for x,y in visible_polygon],fill=255)
        m=ImageChops.multiply(m,visibility.filter(ImageFilter.GaussianBlur(float(scale))))
    if strength!=1: m=m.point(lambda v: int(v*strength))
    base.paste(p,(x0,y0),m)
    return base


def upscale(frame, scale):
    # Interpolative super-resolution baseline: no synthesized photographic detail.
    image=Image.fromarray(frame).resize((frame.shape[1]*scale,frame.shape[0]*scale),
                                       Image.Resampling.LANCZOS)
    return image.filter(ImageFilter.UnsharpMask(radius=.85,percent=65,threshold=4))


def profile_palette(base, region, scale, strength):
    """Gently restore violet irises in the sparse visible profile frames."""
    cx,cy=np.array(region['center'])*scale
    rx,ry=np.array(region['radius'])*scale
    x0,y0=int(cx-rx),int(cy-ry)
    x1,y1=int(cx+rx+1),int(cy+ry+1)
    rgb=np.asarray(base.crop((x0,y0,x1,y1)),dtype=np.float32).copy()
    yy,xx=np.indices(rgb.shape[:2])
    r,g,b=np.moveaxis(rgb,-1,0)
    # Limit the edit to blue iris pixels; skin, black ink and whites are untouched.
    weight=np.clip((b-g-8)/22,0,1)*np.clip(1-((xx+x0-cx)/rx)**2-((yy+y0-cy)/ry)**2,0,1)*strength
    diff=np.maximum(b-g,0)*weight
    rgb[...,0]+=0.85*diff
    rgb[...,1]-=0.15*diff
    base.paste(Image.fromarray(np.clip(rgb,0,255).astype(np.uint8)),(x0,y0))
    return base


def validate_track(path,frames,track):
    if frames.shape[:3]!=(track['frames'],track['height'],track['width']):
        raise ValueError('Clip geometry differs from annotation. Supply a matching track.')
    expected=track.get('input_sha256')
    if expected and hashlib.sha256(Path(path).read_bytes()).hexdigest()!=expected:
        raise ValueError('Input differs from the supplied clip; use its own annotation.')

def face_pipeline(frames, track, reference, scale, strength):
    pts={int(a['frame']):np.array(a['points'],dtype=float) for a in track['face']}
    annotations={a['frame']:a for a in track['face']}
    profiles={a['frame']:a for a in track.get('profile_eye_regions',[])}
    keys=sorted(pts)
    skin = np.stack([skin_median(warp(Image.fromarray(frames[i]),pts[i])) for i in keys])
    skin = gaussian_filter1d(skin,1.3,axis=0,mode='nearest')
    sources=plates(reference,frames,pts)
    mask=canonical_mask()
    for i,frame in enumerate(frames):
        out=upscale(frame,scale)
        if i in pts and strength>0:
            plate=match_skin(expression(i,sources),skin[keys.index(i)])
            a=annotations[i]
            paste_plate(out,plate,mask,pts[i],scale,strength*a['strength'],a.get('visible_polygon'))
        if i in profiles:
            profile_palette(out,profiles[i],scale,strength)
        yield np.asarray(out)


def compare(input_path,output_path,comparison_path):
    w,h,_=probe(output_path)
    cmd=['ffmpeg','-y','-v','error','-i',str(input_path),'-i',str(output_path),
         '-filter_complex',
         f'[0:v]scale={w}:{h}:flags=lanczos,setsar=1[a];'
         '[1:v]setsar=1[b];[a][b]hstack=inputs=2[v]',
         '-map','[v]','-map','0:a:0?','-c:v','libx264','-threads','4',
         '-crf','18','-preset','fast','-pix_fmt','yuv420p','-c:a','aac',
         '-movflags','+faststart',str(comparison_path)]

    subprocess.run(cmd,check=True)


def evaluate_face(before,after,track):
    """Evaluate both at the same original resolution and landmark transforms."""
    points={a['frame']:np.array(a['points']) for a in track['face']}
    # Identical fixed validity mask; never compare hands/background.
    mask=np.asarray(canonical_mask())>245
    yy,xx=np.indices(mask.shape)
    mask &= (yy>=65)&(yy<=282)&(xx>=45)&(xx<=211)
    groups=[(0,33),(34,40),(41,47),(48,52)]
    pairs=[(i-1,i) for a,b in groups for i in range(a+1,b+1)]
    def aligned(frames):
        crops={}
        for i in points:
            im=Image.fromarray(frames[i]).resize((854,480),Image.Resampling.LANCZOS)
            a=np.asarray(warp(im,points[i]),dtype=np.float32)/255
            # Remove global exposure shifts, not spatial variations.
            gray = np.sum(a*np.array([.299,.587,.114]),axis=-1)
            gray=gray-np.median(gray[mask])
            crops[i]=gray
        return crops
    def score(crops,selection):
        luma=[]; edge=[]
        for a,b in selection:
            d1,d2=crops[a],crops[b]
            luma.append(float(np.mean(np.abs(d1-d2)[mask])))
            g=lambda d: np.hypot(sobel(d,axis=0),sobel(d,axis=1))/8
            edge.append(float(np.mean(np.abs(g(d1)-g(d2))[mask])))
        return {'pairs':len(selection),'aligned_luma_mae':float(np.mean(luma)),
                'aligned_edge_mae':float(np.mean(edge))}
    ba,af=aligned(before),aligned(after)
    all_pairs=[(i-1,i) for i in range(1,53)]
    result={}
    for label,selection in [('same_expression',pairs),('all_frontal',all_pairs)]:
        a,b=score(ba,selection),score(af,selection)
        result[label]={'before':a,'after':b,
                       'luma_reduction_pct':100*(a['aligned_luma_mae']-b['aligned_luma_mae'])/a['aligned_luma_mae'],
                       'edge_reduction_pct':100*(a['aligned_edge_mae']-b['aligned_edge_mae'])/a['aligned_edge_mae']}
    return result


def cli():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--reference',type=Path)
    parser.add_argument('--track',type=Path,default=ROOT/'tracks'/'face1.json')
    parser.add_argument('--scale',type=int,default=2)
    parser.add_argument('--strength',type=float,default=1.0)
    parser.add_argument('--compare',type=Path)
    parser.add_argument('--report',type=Path)
    args=parser.parse_args()
    if args.scale<2 or not 0<=args.strength<=1: parser.error('scale >= 2; strength in [0,1]')
    reference=args.reference
    if reference is None:
        candidates=[Path('character_sheet/kiro_character_sheet.png'),
                    args.input.parent.parent/'character_sheet'/'kiro_character_sheet.png',
                    Path('kiro_character_sheet.png')]
        reference=next((p for p in candidates if p.exists()),None)
    if reference is None: parser.error('Provide --reference path/to/kiro_character_sheet.png')
    t=time.perf_counter()
    frames,fps=read_video(args.input)
    track=json.loads(args.track.read_text())
    validate_track(args.input,frames,track)
    h,w=frames.shape[1:3]
    writer=video_writer(args.output,(w*args.scale,h*args.scale),fps,args.input)
    for i,out in enumerate(face_pipeline(frames,track,reference,args.scale,args.strength)):
        writer.stdin.write(out.tobytes())
        if i%24==0: print(f'Frame {i+1}/{len(frames)}',flush=True)
    finish(writer)
    elapsed=time.perf_counter()-t
    print(f'Fixed video: {args.output} ({w*args.scale}x{h*args.scale}, {elapsed:.1f}s)')
    if args.compare:
        args.compare.parent.mkdir(parents=True,exist_ok=True)
        compare(args.input,args.output,args.compare)
    if args.report:
        after,_=read_video(args.output)
        result={'frames':len(frames),'input_size':[w,h],'output_size':[w*args.scale,h*args.scale],
                'fps':fps,'processing_seconds':elapsed,'face':evaluate_face(frames,after,track)}
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(json.dumps(result,indent=2))
        print(json.dumps(result,indent=2))

if __name__=='__main__':
    cli()
