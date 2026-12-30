"""Isolated profile tests. No model download, no user recordings."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import numpy as np
import speech as s
import app


def sample(raw):
    if raw == b'x':
        raise ValueError('bad')
    n = raw[0]
    return dict(cond=np.full((1, 2), n), prompt=np.arange(n+1)[None, :],
                speaker=np.array([[3, n / 100]], np.float32), features=np.ones((1, n+1, 3)))


def ok(*args):
    pass


class Profiles(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(patch.object(s, 'VOICES', self.root))
        self.enterContext(patch.object(s, 'extract', side_effect=sample))

    def test_single_and_append(self):
        uid = s.analyze(b'a','테스트',ok)
        path = s.voice_path(uid)
        original = s.reference(path, None)
        self.assertTrue(np.array_equal(original[2], sample(b'a')['speaker']))
        result = s.register([b'a', b'b', b'c', b'c'], None, ok, uid)
        self.assertEqual((result['added'],result['skipped'],result['count']), (2,2,3))
        self.assertEqual(len(s.profiles()), 1)
        self.assertTrue(all(np.array_equal(a,b) for a,b in zip(original,s.reference(path,0))))
        self.assertFalse(np.array_equal(original[2], s.reference(path,None)[2]))
        with self.assertRaises(ValueError):
            s.reference(path,-1)
        with self.assertRaises(ValueError):
            s.register([b'a'],None,ok,uid)

    def test_legacy(self):
        uid = '7'*32
        p = s.voice_path(uid)
        np.savez(p, name='기존', seconds=6, **sample(b'a'))
        self.assertEqual(s.profiles()[0]['durations'],[6])
        self.assertEqual(s.register([b'a',b'b'],None,ok,uid)['count'],2)
        self.assertEqual(s.profiles()[0]['name'],'기존')
        self.assertTrue(np.array_equal(s.reference(p,0)[2],sample(b'a')['speaker']))

    def test_cancel_or_error_preserves_file(self):
        uid = s.analyze(b'a','테스트',ok)
        p = s.voice_path(uid)
        original = p.read_bytes()
        def cancelled(n, msg):
            if n == 99:
                raise InterruptedError()
        for fn, clips, error in [(cancelled,[b'b'],InterruptedError),(ok,[b'b',b'x'],ValueError)]:
            with self.assertRaises(error):
                s.register(clips,None,fn,uid)
            self.assertEqual(p.read_bytes(), original)
            self.assertEqual(list(self.root.iterdir()), [p])

    def test_limits(self):
        batches = [[bytes([n]) for n in range(i,i+12)] for i in (1,13,25)]
        with self.assertRaises(ValueError):
            s.register(batches[0]+[b'a'],'테스트',ok)
        uid=s.register(batches[0],'테스트',ok)['voice']
        s.register(batches[1],None,ok,uid)
        s.register(batches[2][:8],None,ok,uid)
        with self.assertRaises(ValueError):
            s.register([b'z'],None,ok,uid)
        self.assertEqual(len(s.profiles()[0]['durations']),32)
        with self.assertRaises(ValueError):
            s.register([b'a'],'테스트',ok)
        with self.assertRaises(ValueError):
            s.register([b'a'],None,ok,'../../tmp')

    def test_order_independent_and_aligned(self):
        r = [sample(bytes([n])) for n in (1,2,3,80)]
        a,k = s.fit_speaker(r)
        b,j = s.fit_speaker(r[::-1])
        np.testing.assert_allclose(a,b)
        self.assertEqual(k,3-j)
        # A distant observation must shift the estimate less than the arithmetic mean.
        naive = np.mean([item['speaker'] for item in r], axis=0)
        center = r[1]['speaker']
        self.assertLess(np.linalg.norm(a - center), np.linalg.norm(naive - center))

    def test_no_consent(self):
        job=app.Job()
        with patch.object(app, 'ready', return_value=True), patch.object(app.traceback,'print_exc'):
            job.run('register', {'clips':['YQ=='], 'name':'테스트'})
            self.assertEqual(job.status['state'],'error')
            self.assertIn('권한',job.status['message'])
            self.assertFalse(s.profiles())


if __name__=='__main__':
    unittest.main()
