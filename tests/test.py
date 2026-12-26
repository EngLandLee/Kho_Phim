import sys,os,json,time,threading,urllib.request as U,urllib.error,http.client,tempfile,pathlib
os.environ.update(KHO_PORT='8799',KHO_CLIP_PORT='8798',KHO_CLAUDE=os.path.dirname(os.path.abspath(__file__))+'/claude',CLAUDECODE='1')
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))));import kho
real=kho.FILMS; real.mkdir(exist_ok=True); tmp=pathlib.Path(tempfile.mkdtemp(prefix='_thu-',dir=real)); kho.FILMS=tmp
s=kho.ThreadingHTTPServer(('127.0.0.1',8799),kho.H);threading.Thread(target=s.serve_forever,daemon=True).start()
def q(m,p,b=None,**h):
    c=http.client.HTTPConnection('127.0.0.1',8799);h={k.replace('_','-'):v for k,v in h.items()}
    if m=='POST':h.setdefault('Origin','http://127.0.0.1:8799')
    c.request(m,p,json.dumps(b) if b is not None else None,h);r=c.getresponse();d=r.read();return r.status,d,r
J=lambda r:json.loads(r[1]);ok=dict(topic='Biển xanh Đà Nẵng',secs='30',lang='en',voice='en-GB-OliverNeural',rate='cham',ratio='doc',tpl='',mood='bian',subs=True)
fs=lambda:{f['id']:f for f in J(q('GET','/api/films'))}
try:
    assert q('GET','/')[0]==200
    assert q('GET','/',Host='evil.com:8799')[0]==403
    assert q('POST','/api/create',ok,Origin='http://evil.com')[0]==403
    assert q('GET','/CLAUDE.md')[0]==404 and q('GET','/../../.claude/settings.json')[0]==404 and q('GET','/%00.mp4')[0]==404
    for bad in (dict(topic=''),dict(secs='x'),dict(secs=999),dict(voice='z'),dict(voice='fr-FR-YvesNeural'),dict(lang='xx'),dict(rate='9'),dict(tpl='../../.bashrc'),dict(mood='x')): assert q('POST','/api/create',{**ok,**bad})[0]==400,bad
    r=q('POST','/api/create',{**ok,'tpl':next(k for k in kho.TPL if k.startswith('lemo-opuscar-paper'))});assert r[0]==200,r;i=J(r)['id'];assert i=='bien-xanh-da-nang',i
    r2=q('POST','/api/create',ok);assert r2[0]==200;i2=J(r2)['id'];assert fs()[i2]['status']=='queued'   # phim thứ hai xếp hàng
    assert q('POST','/api/stop',{'id':i2})[0]==200 and fs()[i2]['status']=='stopped'
    time.sleep(1.5);f=fs()[i];assert f['status']=='running' and f['steps'][-1]=='· Render the film',f
    kho.procs.clear();assert fs()[i]['status']=='running'   # server khởi động lại vẫn nhận ra
    time.sleep(6);f=fs()[i];assert f['status']=='done' and f['note']=='Phim thử đã xong.',f
    v=q('GET',f['video'],Range='bytes=10-19');assert v[0]==206 and len(v[1])==10
    e=(tmp/i/'env.txt').read_text();assert 'CLAUDECODE=' not in e and 'CLAUDE_CODE_SESSION_ID' not in e and 'HOME=' in e
    assert 'dọc 9:16' in (tmp/i/'prompt.txt').read_text()
    pr=(tmp/i/'prompt.txt').read_text();assert 'en-GB-OliverNeural' in pr and '-12%' in pr and 'mã `en`' in pr
    assert q('POST','/api/preview',dict(voice='../x',rate='vua'))[0]==400 and len(J(q('GET','/voices.json')))>100
    assert 'bí ẩn' in pr and 'có phụ đề chạy' in pr
    assert q('POST','/api/edit',{'id':i,'note':''})[0]==400 and q('POST','/api/edit',{'id':'_thu','note':'abc'})[0]==404
    a0=(tmp/i/'phim.mp4').stat().st_mtime;assert q('POST','/api/edit',{'id':i,'note':'Đổi nhạc'})[0]==200;time.sleep(.6);assert fs()[i]['status']=='running'
    assert q('POST','/api/trash',{'id':i})[0]==409;time.sleep(6);f=fs()[i];assert f['status']=='done' and f['job']['edit']=='Đổi nhạc' and (tmp/i/'ban-truoc.mp4').exists(),f
    assert q('POST','/api/undo',{'id':i})[0]==200 and fs()[i]['status']=='done'
    assert q('POST','/api/trash',{'id':i})[0]==200 and i not in fs() and any((tmp/'_thung-rac').iterdir())
    j=J(q('POST','/api/create',{**ok,'topic':'FAIL'}))['id'];time.sleep(1);f=fs()[j];assert f['status']=='error' and 'hết hạn mức' in f['note'],f
    j=J(q('POST','/api/create',{**ok,'topic':'LAU'}))['id'];time.sleep(1);assert q('POST','/api/stop',{'id':j})[0]==200;time.sleep(.5);assert fs()[j]['status']=='stopped'
    assert q('POST','/api/stop',{'id':'../..'})[0]==404
    # —— duyệt kịch bản và nhiều ngôn ngữ ——
    def wait(i,st):
        for _ in range(80):
            f=fs()[i]
            if f['status']==st:return f
            time.sleep(.15)
        raise AssertionError((st,f))
    P=lambda i:(tmp/i/'prompt.txt').read_text()
    j=J(q('POST','/api/create',{**ok,'topic':'Duyệt trước','ratio':'cahai','review':True}))['id'];f=wait(j,'review');k=f['script']
    assert P(j).startswith('BƯỚC 1') and 'Bắt buộc giao' not in P(j) and k['title']=='Blue Sea' and '.jpg?' in k['scenes'][0]['img'] and k['scenes'][1]['img']=='' and not f['warn'] and not f['video'],f
    assert q('GET',k['scenes'][0]['img'])[0]==200
    assert q('POST','/api/rewrite',{'id':j,'note':''})[0]==400 and q('POST','/api/rewrite',{'id':j,'note':'NGẮN HƠN đi'})[0]==200
    time.sleep(.2);f=wait(j,'review');assert f['script']['title']=='Short' and 'NGẮN HƠN đi' in P(j)
    for bad in (dict(says=['a']),dict(says='ab'),dict(says=['','']),dict(says=[1,2]),dict(title='')):assert q('POST','/api/approve',{'id':j,'title':'T','says':['a','b'],**bad})[0]==400,bad
    assert q('POST','/api/approve',{'id':j,'title':'Biển','says':['The sea is blue.','HONG']})[0]==200;time.sleep(.3)
    kb=json.loads((tmp/j/'kich-ban.json').read_text());assert kb['title']=='Biển' and kb['scenes'][1]['say']=='HONG' and 'vi' not in kb['scenes'][1] and kb['scenes'][0]['vi']
    assert q('POST','/api/approve',{'id':j,'title':'T','says':['a','b']})[0]==409   # bấm hai lần
    f=wait(j,'done');assert 'ĐÃ DUYỆT' in P(j) and 'phim-doc.mp4' in P(j) and f['took']==0 and f['script'] is None,f
    j2=J(q('POST','/api/create',{**ok,'topic':'HONG','review':True}))['id'];wait(j2,'review');assert q('POST','/api/approve',{'id':j2,'title':'T','says':['a','b']})[0]==200;time.sleep(.5);f=wait(j2,'review');assert 'mất mạng' in f['warn'],f   # dựng hỏng: còn kịch bản
    L=lambda *a,i=j:q('POST','/api/langs',{'id':i,'langs':[dict(lang=l,voice=v) for l,v in a]})
    es=('es','es-MX-DaliaNeural');ja=('ja','ja-JP-NanamiNeural');assert es[1] in kho.VOICES and ja[1] in kho.VOICES
    assert L()[0]==400 and L(es,es)[0]==400 and L(('es','ja-JP-NanamiNeural'))[0]==400 and L(('../x','khong'))[0]==400 and L(('en','en-GB-OliverNeural'))[0]==400 and L(es,i=j2)[0]==409
    (tmp/j/'phim-doc.mp4').write_bytes(b'x'*60);about=f0=fs()[j]['about'];b0=(tmp/j/'phim.mp4').read_bytes()
    assert L(es,ja)[0]==200;time.sleep(.3);f=wait(j,'done');fl={x['name']:x for x in f['files']}
    assert f['lost']==['ja'] and f['about']==about and (tmp/j/'phim.mp4').read_bytes()==b0 and 'phim-es-doc.mp4' in P(j) and '-12%' in P(j),f
    assert f'{j}-es.mp4' in fl and f'{j}-es-doc.mp4' in fl and fl[f'{j}-es.mp4']['lang']=='es' and fl[f'{j}-es-doc.mp4']['label']=='Bản dọc' and not fl[f'{j}-es.mp4']['old'],fl
    os.utime(tmp/j/'phim.mp4',(time.time()+9,)*2);assert {x['name']:x for x in fs()[j]['files']}[f'{j}-es.mp4']['old']
    # —— cắt clip, với máy ClipForge giả ——
    g=lambda p,b={}:q('POST','/api/clip/'+p,b)
    c0=dict(src='https://youtu.be/abc',clips=6,length='30to60',style='auto',cap='en',start=60)
    r=q('GET','/api/clip');assert r[0]==200 and J(r)['up'] is False and 'talk' in J(r)['styles'] and g('create',c0)[0]==503
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    got=[];db={};jid='job_0123456789ab';kho.CLIPS=tmp/'clips';cdir=kho.CLIPS/'jobs'/jid/'clips';cdir.mkdir(parents=True);(cdir/'01.mp4').write_bytes(b'x'*50)
    class CF(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def do(self):
            n=int(self.headers.get('Content-Length') or 0);b=json.loads(self.rfile.read(n) or b'null');got.append((self.command,self.path,b));o={}
            if self.path=='/api/jobs' and b:db[jid]=dict(id=jid,url=b['url'],title='T',status='done',clips=[dict(id='c1',title='Clip',score=91,status='ready',file=str(cdir/'01.mp4'),start=1,end=9),dict(id='c2',title='x',status='failed',file=None)]);o=db[jid]
            elif self.command=='DELETE':db.clear()
            elif self.path.startswith('/api/jobs?'):o=dict(items=list(db.values()))
            elif self.path.startswith('/api/jobs/') and self.command=='GET':o=db[jid]
            d=json.dumps(o).encode();self.send_response(200);self.send_header('Content-Length',str(len(d)));self.end_headers();self.wfile.write(d)
        do_GET=do_POST=do_DELETE=do
    f2=ThreadingHTTPServer(('127.0.0.1',8798),CF);threading.Thread(target=f2.serve_forever,daemon=True).start()
    assert J(g('start',{'x':1}))['up'] is True
    for bad in (dict(src='--exec=touch /tmp/x'),dict(src='-J'),dict(src='/etc/passwd'),dict(src=str(tmp/'khong-co.mp4')),dict(src='file:///etc/passwd'),dict(clips=99),dict(clips='a'),dict(style='../x'),dict(length='x'),dict(cap='zz'),dict(start=-5),dict(start='nan')): assert g('create',{**c0,**bad})[0]==400,bad
    got.clear();assert g('create',c0)[0]==200;b=got[-1][2];assert b['drive'] is False and b['voiceover'] is False and b['cap_lang']=='en' and b['start']==60,b
    db[jid].update(status='running',start=60);assert g('create',{**c0,'src':'https://www.youtube.com/watch?v=abc'})[0]==200;db[jid].update(status='running',start=60,url='https://youtu.be/EXiQ-q8K1sw?t=3');assert g('create',{**c0,'src':'https://www.youtube.com/watch?v=EXiQ-q8K1sw'})[0]==409;db.clear()
    def up(name,data,origin='http://127.0.0.1:8799'):
        c=http.client.HTTPConnection('127.0.0.1',8799);c.request('POST','/api/clip/upload?name='+name,data,{'Origin':origin});r=c.getresponse();return r.status,json.loads(r.read())
    big=os.urandom(300_000);assert up('a.mp4',big,'http://evil.com')[0]==403 and up('a.sh',big)[0]==400
    r=up('..%2F..%2FB%C3%A0i%20h%C3%A1t.MP4',big);p=pathlib.Path(r[1]['src']);assert r[0]==200 and p.parent==kho.CLIPS/'uploads' and p.read_bytes()==big and p.name.endswith('-bai-hat.mp4'),r
    assert g('create',{**c0,'src':str(p)})[0]==200;k=J(q('GET','/api/clip'))['jobs'][0]['clips'];assert q('GET',k[0]['video'])[0]==200 and k[1]['video']==''
    assert g('delete',{'id':'../x'})[0]==404 and g('delete',{'id':jid})[0]==200 and not p.exists()
    mine=tmp/'goc.mp4';mine.write_bytes(b'x');assert g('create',{**c0,'src':str(mine)})[0]==200 and g('delete',{'id':jid})[0]==200 and mine.exists()   # không xoá file gốc của người dùng
    print('TẤT CẢ ĐẠT')
finally:
    import shutil;shutil.rmtree(tmp)
