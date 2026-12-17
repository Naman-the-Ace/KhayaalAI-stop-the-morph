import unittest
import numpy as np
from PIL import Image
from fix import CANON, SIZE, affine, warp, canonical_mask, match_skin, upscale
from bonus import region_points, limb_mask

class PipelineTests(unittest.TestCase):
    def test_affine_identity(self):
        np.testing.assert_allclose(affine(CANON,CANON),[1,0,0,0,1,0],atol=1e-10)

    def test_affine_translation(self):
        src=CANON+[19,-4]
        np.testing.assert_allclose(affine(src,CANON),[1,0,19,0,1,-4],atol=1e-10)

    def test_warp_preserves_constant(self):
        image=Image.new('RGB',SIZE,(190,130,90))
        result=warp(image,CANON)
        self.assertEqual(result.getpixel((100,130)),(190,130,90))

    def test_mask_boundary(self):
        mask=canonical_mask()
        self.assertEqual(mask.getpixel((0,0)),0)
        self.assertGreater(mask.getpixel((128,145)),250)

    def test_upscale_resolution(self):
        a=np.zeros((12,16,3),dtype=np.uint8)
        self.assertEqual(upscale(a,2).size,(32,24))

    def test_match_skin_clips(self):
        image=Image.new('RGB',SIZE,(255,190,130))
        result=np.asarray(match_skin(image,np.array([255,255,255])))
        self.assertEqual(result.dtype,np.uint8)

    def test_rotated_limb(self):
        p=region_points({'center':[100,100],'half_size':[20,10],'angle_deg':90})
        np.testing.assert_allclose(p,[[100,100],[100,120],[90,100]],atol=1e-7)

    def test_limb_mask_excludes_cold_background(self):
        a=Image.new('RGB',(96,96),(30,80,180))
        self.assertEqual(np.asarray(limb_mask(a,a,1)).max(),0)

if __name__=='__main__':
    unittest.main()
