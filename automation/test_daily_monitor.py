import gzip,json,tempfile,unittest
from pathlib import Path
from daily_monitor import monitor, classify
class Test(unittest.TestCase):
    def test_monitor(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'pack.gz'
            with gzip.open(p,'wt') as f: json.dump(dict(pack_version=20,partial=False,time_control='600+0',white={},black={}),f)
            dirs=[]
            def runner(script,*args):
                dirs.append(script.parent)
                if script.name.startswith('personal'):
                    (script.parent/'personal-game-report-v022.json').write_text(json.dumps(dict(complete=True,username='test',time_control='600+0')))
                    return ''
                return json.dumps(dict(provisional_blitz_mapping=1400,change=False))
            self.assertEqual(monitor(p,'test',runner),'unchanged')
            self.assertFalse(dirs[0].exists())
            self.assertTrue(p.exists())
    def test_gate(self):
        self.assertEqual(classify(dict(provisional_blitz_mapping=1650,change=True)),'pending')
        self.assertEqual(classify(dict(provisional_blitz_mapping=None,change=False)),'insufficient_rating_data')
        with self.assertRaises(ValueError): classify(dict(provisional_blitz_mapping=1400))
if __name__=='__main__': unittest.main()
