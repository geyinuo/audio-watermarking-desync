import unittest
import numpy as np
from attacks import apply_attack


class AttackWindowTests(unittest.TestCase):
    def test_explicit_default_matches_existing_attack(self):
        x=np.random.default_rng(519).normal(0,.1,8192)
        for name in ('TSM','PSM'):
            kwargs={'fs':44100} if name=='PSM' else {}
            a=apply_attack(x,name,factor=1.2,**kwargs)
            b=apply_attack(x,name,factor=1.2,n_fft=2048,hop_length=512,window='hann',**kwargs)
            np.testing.assert_array_equal(a,b)

    def test_short_windows_preserve_pitch_duration_definitions(self):
        fs=44100
        x=.4*np.sin(2*np.pi*440*np.arange(fs)/fs)
        for n_fft,window in ((512,'hann'),(1024,'sqrt_hann')):
            for name in ('TSM','PSM'):
                kw={'fs':fs} if name=='PSM' else {}
                y=apply_attack(x,name,factor=1.2,n_fft=n_fft,window=window,**kw)
                self.assertEqual(len(y),round(len(x)/1.2) if name=='TSM' else len(x))
                peak=np.abs(np.fft.rfft(y*np.hanning(len(y)))).argmax()*fs/len(y)
                self.assertAlmostEqual(peak,440 if name=='TSM' else 528,delta=3)

    def test_invalid_window_configuration(self):
        for kwargs in ({'n_fft':1},{'hop_length':0},{'window':'unknown'}):
            with self.assertRaises(ValueError):
                apply_attack(np.zeros(4096),'TSM',factor=1.2,**kwargs)


if __name__=='__main__':
    unittest.main()
