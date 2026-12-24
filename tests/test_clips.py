"""Run from the repository's main folder: python -m unittest discover -s tests -v   (needs ffmpeg)"""
import copy,json,os,re,shutil,subprocess,sys,tempfile,unittest
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S=os.path.join(ROOT,'skills','vertical-speech-clips','scripts');E=os.path.join(ROOT,'examples','all-hands')
def run(script,*a):
    r=subprocess.run([sys.executable,os.path.join(S,script),*map(str,a)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf-8')
    return r.returncode,r.stdout
class Base(unittest.TestCase):
    @classmethod
    def setUpClass(c):
        c.d=tempfile.mkdtemp();shutil.copy(os.path.join(ROOT,'tests','all-hands.words.json'),os.path.join(c.d,'all-hands.json'))
        c.good=json.load(open(os.path.join(E,'project.json'),encoding='utf-8'))
        for s in c.good['segments']:s['src']=os.path.join(E,s['src'])
    @classmethod
    def tearDownClass(c):shutil.rmtree(c.d,ignore_errors=True)
    def project(self,change=None):
        p=copy.deepcopy(self.good)
        if change:change(p)
        f=os.path.join(self.d,'project.json');json.dump(p,open(f,'w',encoding='utf-8'));return f
class Verify(Base):
    def check(self,change,code,*expect):
        c,o=run('verify.py',self.project(change),self.d);self.assertEqual(c,code,o)
        for e in expect:self.assertIn(e,o)
    def test_example_passes(self):self.check(None,0,'NO PROBLEMS FOUND')
    def test_cut_inside_sentence(self):self.check(lambda p:p['segments'][1].update(end=36.6),1,'ends inside a sentence')
    def test_start_inside_sentence(self):self.check(lambda p:p['segments'][1].update(start=33.9),1,'starts inside a sentence')
    def test_wrong_month(self):
        def f(p):p['segments'][0]['cues'][1][1]='From the first of December,'
        self.check(f,1,'caption "december", speech "november"')
    def test_dropped_negation(self):
        def f(p):p['segments'][1]['cues'][1][1]="longer need a manager's approval."
        self.check(f,1,'left out of the captions: "no"')
    def test_wrong_number(self):
        def f(p):p['segments'][1]['cues'][0][1]='Travel expenses under 500 euros'
        self.check(f,1,'caption "500", speech "200"')
    def test_approximate_language_only_warns(self):
        def f(p):p['approximate']=True;p['segments'][0]['cues'][1][1]='From the first of December,'
        self.check(f,0,'REVIEW: caption "december"')
class Build(Base):
    def test_whole_build(self):
        p=self.project();out=os.path.join(self.d,'out');v=os.path.join(out,'German.mp4')
        for a in (('stills',p,out),('render',p,out),('burn',os.path.join(out,'clean.mp4'),os.path.join(E,'after','travel-expenses-German.srt'),v)):
            c,o=run('reel.py',*a);self.assertEqual(c,0,o)
        self.assertTrue(os.path.exists(os.path.join(out,'sheet0.jpg')))
        c,o=run('reel.py','check',p,v);self.assertEqual(c,0,o);self.assertIn('SYNC OK',o)
        c,o=run('verify.py',p,self.d,os.path.join(out,'captions.srt'));self.assertEqual(c,0,o)
        late=os.path.join(out,'late.mp4')
        subprocess.run(['ffmpeg','-v','error','-y','-i',v,'-itsoffset','0.3','-i',v,'-map','0:v','-map','1:a','-c:v','copy','-af','aresample=async=1:first_pts=0',late],check=True)
        c,o=run('reel.py','check',p,late);self.assertEqual(c,1,o);self.assertIn('SYNC PROBLEM',o)
    def test_font_is_bundled_and_missing_letters_stop(self):
        sys.path.insert(0,S);import reel
        self.assertEqual(reel.font(64,800).getname()[0],'Montserrat')
        reel.glyphs(['Šta će nam šest? Größe, façade, Łódź, Ђорђе'])
        with self.assertRaises(SystemExit):reel.glyphs(['Καλημέρα'])
class Translations(unittest.TestCase):
    def test_same_cues_and_times(self):
        t=lambda l:re.findall(r'^\d+:.* --> .*$',open(os.path.join(E,'after',f'travel-expenses-{l}.srt'),encoding='utf-8-sig').read(),re.M)
        for l in ('German','French','Serbian'):self.assertEqual(t(l),t('English'),l)
if __name__=='__main__':unittest.main()
