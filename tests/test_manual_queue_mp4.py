import subprocess, unittest
from unittest.mock import patch
from test_f14_3_final_assembly import F143FinalAssemblyTests, FakeAssemblyAdapter
from orquestador.application.manual_batch import ManualBatch
from orquestador.adapters.assembly import AssemblyError, FFmpegAssemblyAdapter
from orquestador.adapters.published_validation import PublishedValidationAdapter
from orquestador.application.published_mp4_recovery import validate_existing_mp4
from orquestador.application.assembly import FinalizeExecutionUseCase
from orquestador.domain import Lifecycle, TransitionFrame

def interrupt(code):
    try:
        raise subprocess.CalledProcessError(code, ['ffprobe'])
    except subprocess.CalledProcessError as exc:
        raise AssemblyError(f'ffprobe failed: {exc}') from exc

class ManualQueueValidationTests(unittest.TestCase):
    def fixture(self):
        case = F143FinalAssemblyTests()
        case.setUp()
        self.addCleanup(case.tearDown)
        p, e = case.complete_chunks()
        last = e.chunks[-1]
        terminal = TransitionFrame(p.id, e.id, last.id, last.attempts[-1].id, last.attempts[-1].output, 0, 1, None)
        case.repo.save(p, [e], transitions=(terminal,))
        return case, str(p.id), str(e.id)

    def test_live_fifo_reorder_stop_and_resume(self):
        c, p, e = self.fixture()
        q = ManualBatch(c.root/'manual.json')
        q.add(p, e, 'first', 'm')
        q.add('p', 'second', 'second', 'm')
        calls = []
        def dispatch(row):
            calls.append(row['e'])
            live = ManualBatch(q.path)
            live.add('p','third','third','m')
            with self.assertRaises(ValueError):
                live.add('p','third','duplicate','m')
            self.assertTrue(live.manage('third', -1))
            return True, 'fixture'
        self.assertTrue(q.run(dispatch, lambda: bool(calls))[0])
        self.assertEqual([(r['e'], r['state']) for r in q.rows],
                         [(e,'Completado'),('third','Pendiente'),('second','Pendiente')])
        self.assertTrue(ManualBatch(q.path).run(lambda r: (not calls.append(r['e']), 'fixture'), lambda: False)[0])
        self.assertEqual(calls,[e,'third','second'])

    def test_guard_and_recovery(self):
        for mode in ('transient','persistent','cancel','hash','streams','recover'):
            with self.subTest(mode=mode):
                c,p,e=self.fixture()
                final = c.root/f'assembled-{e}.mp4'
                fake = FakeAssemblyAdapter()
                adapter = PublishedValidationAdapter('ffprobe', 'ffmpeg', final, lambda: mode=='cancel', delays=(0,0))
                adapter.stage, adapter.publish = fake.stage, fake.publish
                calls=[]
                def inspect(_self,path):
                    calls.append(path)
                    if mode in ('persistent','cancel','recover') or mode=='transient' and len(calls)==1:
                        interrupt(3221225786 if len(calls)%2 else -1073741510)
                    h,sig=fake.inspect(path)
                    return ('a'*64 if mode=='hash' else h, ('bad',) if mode=='streams' else sig)
                q=ManualBatch(c.root/'queue.json')
                q.add(p,e,'first','m')
                q.add('p','next','next','m')
                seen=[]
                def dispatch(row):
                    seen.append(row['e'])
                    if row['e']!=e:return True,'fixture'
                    r=FinalizeExecutionUseCase(c.repo,adapter,c.root).execute(p,e)
                    return r.success,r.reason
                with patch.object(FFmpegAssemblyAdapter,'inspect',inspect):
                    ok,_=q.run(dispatch,lambda:False)
                self.assertEqual(ok,mode=='transient')
                self.assertEqual(seen,[e,'next'] if ok else [e])
                self.assertEqual(len(calls),dict(transient=2,persistent=3,cancel=1,hash=1,streams=1,recover=3)[mode])
                self.assertEqual([k for k,_ in fake.calls].count('publish'),1)
                self.assertEqual([k for k,_ in fake.calls].count('stage'),1)
                if ok:
                    self.assertEqual(c.repo.load(p)[1][0].state,Lifecycle.SUCCEEDED)
                    continue
                self.assertEqual([r['state'] for r in q.rows],['Revisar','Pendiente'])
                if mode=='recover':
                    before=c.repo.db.execute('select * from execution_assembly_attempts').fetchall()
                    snapshot=q.path.read_bytes()
                    original=final.read_bytes()
                    validate_existing_mp4(c.repo,fake,p,e,lambda:True)
                    after=c.repo.db.execute('select * from execution_assembly_attempts order by attempt_number').fetchall()
                    self.assertEqual(after[0],before[0])
                    self.assertEqual(len(after),2)
                    self.assertEqual(q.path.read_bytes(),snapshot)
                    self.assertEqual(final.read_bytes(),original)
                    self.assertEqual(c.repo.load(p)[1][0].state,Lifecycle.SUCCEEDED)
                    validate_existing_mp4(c.repo,fake,p,e,lambda:self.fail('unexpected second write'))
                    self.assertEqual(after,c.repo.db.execute('select * from execution_assembly_attempts order by attempt_number').fetchall())
