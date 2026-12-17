"""Regenerate both challenge outputs, comparisons, metrics and ablation."""
import argparse
import subprocess
import sys
from pathlib import Path
from fix import ROOT

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('asset_dir',type=Path,help='Extracted Khayaal_Stop_the_Morph directory')
    p.add_argument('--out',type=Path,default=ROOT/'outputs')
    args=p.parse_args()
    asset=args.asset_dir.resolve();out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    first=asset/'clips'/'morph_test_1.mp4';second=asset/'clips'/'morph_test_2.mp4'
    reference=asset/'character_sheet'/'kiro_character_sheet.png'
    for path in [first,second,reference]:
        if not path.is_file(): p.error(f'Missing asset: {path}')
    def run(script,*cmd):
        subprocess.run([sys.executable,str(ROOT/script),*map(str,cmd)],check=True)
    run('fix.py',first,out/'clip1_fixed.mp4','--reference',reference,
        '--compare',out/'clip1_comparison.mp4','--report',out/'face_metrics.json')
    run('bonus.py',second,out/'clip2_fixed.mp4','--compare',out/'clip2_comparison.mp4',
        '--report',out/'limb_metrics.json')
    run('fix.py',first,out/'upscale_only.mp4','--reference',reference,
        '--strength','0','--report',out/'upscale_baseline_metrics.json')
    print('All outputs saved privately to',out)

if __name__=='__main__':main()
