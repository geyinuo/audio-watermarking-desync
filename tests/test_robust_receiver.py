import unittest
import numpy as np
from scipy.fft import idct
from config import PARAMS
from core.embed import embed
from core.extract import extract_diagnostics
from core.robust_extract import extract_robust, temporal_candidates, recover_watermark, calibrate_features
from core.crop_recovery import recover_crop


class RobustReceiverTests(unittest.TestCase):
    def test_blind_calibration_recovers_small_gain_and_bias(self):
        from core.extract import decode_qim
        rng=np.random.default_rng(511)
        bits=rng.integers(0,2,400)
        marks=rng.integers(0,10,400)+np.where(bits==1,.25,.75)
        observed=.96*marks+.03+rng.normal(0,.002,400)
        original=dict(features=observed,gamma=1.,noise_power=0.,
                      residual=float(np.mean(abs(observed % .5-.25))),
                      bits=np.array([decode_qim(v,1) for v in observed]))
        calibrated=calibrate_features(original)
        np.testing.assert_array_equal(calibrated['bits'],bits)
        self.assertGreater(np.mean(original['bits']!=bits),.1)
        np.testing.assert_array_equal(original['features'],observed)

    def test_calibration_abstains_when_frame_blocks_disagree(self):
        rng=np.random.default_rng(617)
        marks=rng.integers(1,12,400)*.5+.25
        fold=(np.arange(400)//16)%2==0
        observed=marks*np.where(fold,.96,1.04)
        result=dict(features=observed,gamma=1.,noise_power=0.,
                    residual=float(np.mean(abs(observed % .5-.25))),bits=np.zeros(400,dtype=int))
        calibrated=calibrate_features(result,allow_offset=False)
        self.assertEqual(calibrated['calibration_gain'],1.)
        np.testing.assert_array_equal(calibrated['features'],observed)

    def test_energy_inverse_undoes_known_neighbor_mixture(self):
        rng=np.random.default_rng(183)
        energy=rng.uniform(.5,2,200)
        received=energy.copy()
        c=.15
        received[1:-1]=(1-2*c)*energy[1:-1]+c*(energy[:-2]+energy[2:])
        received[0]=(1-c)*energy[0]+c*energy[1]
        received[-1]=(1-c)*energy[-1]+c*energy[-2]
        variants=dict(temporal_candidates(np.sqrt(received)))
        np.testing.assert_allclose(variants['energy_inverse_0.15'],np.sqrt(energy),atol=1e-12)

    def test_clean_wideband_preserves_bits_without_noise_subtraction(self):
        rng=np.random.default_rng(71)
        p=dict(PARAMS,n_bits=40)
        bits=rng.integers(0,2,40)
        marked=embed(rng.normal(0,.08,44100),bits,p)
        result=extract_robust(marked,p,original_samples=len(marked))
        np.testing.assert_array_equal(result['bits'],bits)
        self.assertEqual(result['noise_power'],0)
        self.assertEqual(p,dict(PARAMS,n_bits=40))

    def test_encoded_band_edges_preserve_clean_noninteger_rate_frames(self):
        rng=np.random.default_rng(178)
        for width in (1102,1470,1471):
            p=dict(PARAMS,n_bits=32)
            bits=rng.integers(0,2,32)
            marked=embed(rng.normal(0,.05,width*32+13),bits,p)
            result=extract_robust(marked,p,original_samples=len(marked),encoded_bands=True)
            np.testing.assert_array_equal(result['bits'],bits)

    def test_noise_compensation_on_bandlimited_signal(self):
        rng=np.random.default_rng(72)
        p=dict(PARAMS,n_bits=120)
        spectrum=np.zeros((120,1470))
        spectrum[:,5:30]=rng.normal(0,1.6,(120,25))
        spectrum[:,34:166]=rng.normal(0,.22,(120,132))
        spectrum[:,200:400]=rng.normal(0,.045,(120,200))
        bits=rng.integers(0,2,120)
        marked=embed(idct(spectrum,norm='ortho',axis=1).ravel(),bits,p)
        received=marked+rng.normal(0,.045,len(marked))
        baseline=extract_diagnostics(received,p)
        improved=extract_robust(received,p)
        self.assertLess(np.mean(improved['bits']!=bits),np.mean(baseline['bits']!=bits))

    def test_crop_energetic_passage_with_unknown_step(self):
        rng=np.random.default_rng(97)
        n,width=120,1102
        host=rng.normal(0,.025,(n,width))
        host[40:60]*=5
        p=dict(PARAMS,n_bits=n)
        bits=rng.integers(0,2,n)
        marked=embed(np.r_[host.ravel(),np.zeros(60)],bits,p)
        start,size=40*width+501,12*width+350
        received=np.r_[marked[:start],marked[start+size:]]
        recovered=recover_crop(received,p,len(marked))
        self.assertGreater(recovered['valid'].sum(),100)
        np.testing.assert_array_equal(recovered['bits'][recovered['valid']],bits[recovered['valid']])
        self.assertLessEqual(recovered['gap_start'],start//width)
        self.assertGreaterEqual(recovered['gap_end'],(start+size+width-1)//width)
        automatic=recover_watermark(received,p,original_samples=len(marked))
        self.assertEqual(automatic['method'],'single_cut')
        np.testing.assert_array_equal(automatic['valid'],recovered['valid'])

    def test_known_length_does_not_imply_crop_for_uniform_scaling(self):
        from scipy.signal import resample
        rng=np.random.default_rng(103)
        p=dict(PARAMS,n_bits=40)
        host=rng.normal(0,.04,44100)
        bits=rng.integers(0,2,40)
        marked=embed(host,bits,p)
        # Exact grid factor 1.25 after shortening; no attack identity is given.
        received=resample(marked,35280)
        result=recover_watermark(received,p,original_samples=len(marked))
        self.assertEqual(result['method'],'uniform')
        self.assertTrue(result['valid'].all())

    def test_timing_refinement_on_delayed_bandlimited_watermark(self):
        rng=np.random.default_rng(418)
        p=dict(PARAMS,n_bits=80)
        spectrum=np.zeros((80,1470))
        spectrum[:,34:166]=rng.normal(0,.2,(80,132))
        spectrum[:,200:400]=rng.normal(0,.04,(80,200))
        bits=rng.integers(0,2,80)
        marked=embed(idct(spectrum,norm='ortho',axis=1).ravel(),bits,p)
        offset=round(1470/16)
        received=np.r_[np.zeros(offset),marked[:-offset]]
        result=extract_robust(received,p,noise=False,phase_search=True)
        self.assertEqual(result['phase_offset'],offset)
        np.testing.assert_array_equal(result['bits'][:-1],bits[:-1])


if __name__=='__main__':
    unittest.main()
