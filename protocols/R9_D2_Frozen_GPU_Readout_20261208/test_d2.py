#!/usr/bin/env python3
"""Synthetic tests of exact ranking, seal, tamper rejection and frozen math; no real model."""
import tempfile, unittest, ast
from common import *
from cpu_readout import load_original,sealed

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.ro,_=load_original(False)
    def test_exact_tie(self):
        z=np.zeros((3,2,101),np.float32);z[...,1:]=-1;z[0,0,1]=1e-7;z[1,1,1]=0
        r=exact_ranks(z);self.assertEqual(r[0,0],2);self.assertEqual(r[1,1],1.5)
        np.testing.assert_array_equal(r,self.ro.score_metrics(z)[0]);self.assertTrue(parity(z,r)['passed'])
    def test_gate_boundary(self):
        z=np.full((1345,2,101),-1.,np.float32);z[...,0]=0
        r=exact_ranks(z);r[0,0]=2;r[:2,1]=2;report=parity(z,r)
        self.assertFalse(report['passed']);self.assertGreaterEqual(report['exact_rank_fraction'][0],.999);self.assertLess(report['exact_rank_fraction'][1],.999)
        # MRR can fail despite sufficient exact agreement.
        r=exact_ranks(z);r[0,0]=101;self.assertGreaterEqual(parity(z,r)['exact_rank_fraction'][0],.999);self.assertFalse(parity(z,r)['passed'])
    def create_export(self,root,d,s):
        p=export_paths(root,d,s);p.mkdir(parents=True)
        bind={'old_lock_sha256':LOCKS[d],'event_sha256':PINS[d][0],'candidate_sha256':PINS[d][1]}
        save(p/'parity.json',{'queries':1345 if d=='Wikipedia' else 19648,'bindings':bind,'test_scores_read':False,'neural_fit':False,'passed':True,'exact_rank_fraction':[1.,1.],'mrr_absolute_error':[0.,0.]})
        save(p/'environment.json',{'image_pin':IMAGE,'torch':'2.6.0+cu124','numpy':'1.26.4','visible_devices':1,'gpu':'NVIDIA GeForce RTX 3090'})
        # Tiny placeholder bytes: this is a seal unit test, NOT a real export.
        (p/'validation_logits_PRIVATE.npz').write_bytes(b'synthetic placeholder only')
        save(p/'export_receipt.json',{'status':'VALIDATION_LOGITS_SEALED','dataset':d,'seed':s,'r9_gate_sha256':GATE_PINS['summary.json'],'gpu_inference_only':True,'neural_fit':False,'test_scores_read':False,'bindings':bind,'parity_sha256':sha(p/'parity.json'),'environment_sha256':sha(p/'environment.json'),'logits_sha256':sha(p/'validation_logits_PRIVATE.npz')})
    def test_complete_seal_only(self):
        gh=GATE_PINS['summary.json']
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            for d,s in ORDER[:-1]:self.create_export(root,d,s)
            with self.assertRaises(FileNotFoundError):all_exports(root,gh)
            self.create_export(root,*ORDER[-1]);save(root/'gpu_release.json',{'status':'ALL_SIX_VALIDATION_EXPORTS_VERIFIED','r9_gate_sha256':gh,'exports':all_exports(root,gh)})
            self.assertEqual(sealed(root,gh),sha(root/'gpu_release.json'))
            p=export_paths(root,*ORDER[-1]);(p/'validation_logits_PRIVATE.npz').write_bytes(b'tamper')
            with self.assertRaises(RuntimeError):sealed(root,gh)
    def test_failed_parity_rejected_even_with_valid_hash(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);d,s=ORDER[0];self.create_export(root,d,s);p=export_paths(root,d,s)
            r=read(p/'parity.json');r['exact_rank_fraction'][0]=.998; (p/'parity.json').write_text(json.dumps(r))
            r=read(p/'export_receipt.json');r['parity_sha256']=sha(p/'parity.json');(p/'export_receipt.json').write_text(json.dumps(r))
            with self.assertRaises(RuntimeError):validate_export(root,d,s,GATE_PINS['summary.json'])
    def test_original_sources_and_split(self):
        verify_pins(ROOT/'source',SOURCE_PINS)
        # Loader is copied verbatim from frozen source (AST equality).
        def fun(p,name):return next(n for n in ast.parse(p.read_text()).body if isinstance(n,ast.FunctionDef) and n.name==name)
        self.assertEqual(ast.dump(fun(ROOT/'common.py','load_data')),ast.dump(fun(ROOT/'source/readout.py','load_data')))
        g=(ROOT/'gpu_extract.py').read_text();c=(ROOT/'cpu_readout.py').read_text();b=(ROOT/'run_r9d2.sh').read_text()
        self.assertNotIn('fit_readout(',g);self.assertNotIn('torch.optim',g);self.assertNotIn('backward(',g);self.assertNotIn('torch.load(',c);self.assertNotIn('eng.logits(',c)
        self.assertNotIn('test_candidates.npz',b);self.assertNotIn('test_ranks.npz',b);self.assertNotIn('test_receipt.json',b)
        self.assertLess(b.index('/kit/gpu_extract.py'),b.index('/kit/cpu_readout.py seal'));self.assertLess(b.index('/kit/cpu_readout.py seal'),b.index('/kit/cpu_readout.py fit'))
        self.assertEqual(b.count('--gpus'),1);self.assertIn('set -Eeuo pipefail',b)
    def test_frozen_readout(self):self.ro.selftest()
if __name__=='__main__':unittest.main(verbosity=2)
