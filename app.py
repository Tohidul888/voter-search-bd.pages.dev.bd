import os,re,io,uuid,zipfile,hashlib,sqlite3,secrets,time
from pathlib import Path,PurePosixPath
from functools import wraps
from flask import Flask,request,redirect,url_for,render_template_string,session,flash,abort
from werkzeug.security import generate_password_hash,check_password_hash
from pypdf import PdfReader

ROOT=Path(__file__).resolve().parent
DATA=Path(os.environ.get('DATA_DIR',ROOT/'data')).resolve(); DATA.mkdir(parents=True,exist_ok=True)
DB=DATA/'archive.sqlite3'
SECRET=os.environ.get('APP_SECRET')
if not SECRET or len(SECRET)<32: raise RuntimeError('APP_SECRET সেট করুন (কমপক্ষে ৩২ অক্ষর)।')
app=Flask(__name__); app.secret_key=SECRET
app.config.update(SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Strict',SESSION_COOKIE_SECURE=os.environ.get('COOKIE_SECURE','0')=='1',PERMANENT_SESSION_LIFETIME=1800,MAX_CONTENT_LENGTH=2*1024*1024)

BASE="""<!doctype html><html lang="bn"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow,noarchive"><title>Private PDF Archive</title><style>
*{box-sizing:border-box}body{margin:0;background:#f3f6fa;color:#172b4d;font-family:"Noto Sans Bengali","Segoe UI",sans-serif}header{background:#102a43;color:#fff;padding:22px max(18px,calc((100% - 1050px)/2))}header h1{margin:0;font-size:23px}header p{margin:5px 0 0;color:#d6e5f2}main{max-width:1050px;margin:22px auto;padding:0 15px}.card{background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:19px;margin:14px 0}.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}.field label{display:block;font-weight:700;font-size:13px;margin-bottom:6px}.field input{width:100%;padding:11px;border:1px solid #cbd5e1;border-radius:7px;font:inherit}.btn,button{display:inline-block;background:#087e68;color:white;border:0;border-radius:7px;padding:11px 16px;font:inherit;font-weight:700;text-decoration:none;cursor:pointer}.secondary{background:#eaf1f7;color:#1d4563}.row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.muted{font-size:13px;color:#64748b}.notice{padding:12px;background:#fff4d6;border-radius:8px;margin:12px 0}.result{padding:13px;border:1px solid #e2e8f0;border-radius:8px;margin:10px 0}.snippet{white-space:pre-wrap;line-height:1.6;font-size:14px;overflow-wrap:anywhere}footer{text-align:center;padding:20px;color:#64748b;font-size:12px}@media(max-width:700px){.grid{grid-template-columns:1fr 1fr}}@media(max-width:460px){.grid{grid-template-columns:1fr}}
</style></head><body><header><h1>ব্যক্তিগত PDF আর্কাইভ</h1><p>প্রবেশাধিকার সীমাবদ্ধ · অনুমোদিত ব্যবহারকারীদের জন্য</p></header><main>{% with messages=get_flashed_messages() %}{% for m in messages %}<div class="notice">{{m}}</div>{% endfor %}{% endwith %}{{body|safe}}</main><footer>নথি GitHub-এ আপলোড করবেন না। শুধু অনুমোদিত ও আইনসম্মত ব্যবহারের জন্য।</footer></body></html>"""

def connect():
 c=sqlite3.connect(DB,timeout=30); c.row_factory=sqlite3.Row; c.execute('PRAGMA journal_mode=WAL')
 c.execute('CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY,v TEXT NOT NULL)')
 c.execute('CREATE TABLE IF NOT EXISTS docs(id TEXT PRIMARY KEY,zip_name TEXT NOT NULL,pdf_name TEXT NOT NULL,sha256 TEXT UNIQUE NOT NULL,page_count INTEGER NOT NULL,indexed_at TEXT DEFAULT CURRENT_TIMESTAMP)')
 c.execute("CREATE VIRTUAL TABLE IF NOT EXISTS pages USING fts5(doc_id UNINDEXED,pdf_name UNINDEXED,page_no UNINDEXED,content,tokenize='unicode61 remove_diacritics 2')"); c.commit(); return c

def admin_hash():
 c=connect(); r=c.execute("SELECT v FROM settings WHERE k='admin_hash'").fetchone(); c.close(); return r['v'] if r else None
def csrf():
 if 'csrf' not in session: session['csrf']=secrets.token_urlsafe(32)
 return session['csrf']
def valid_csrf(): return secrets.compare_digest(session.get('csrf',''),request.form.get('csrf',''))
def protected(fn):
 @wraps(fn)
 def wrapped(*a,**kw):
  if not session.get('authenticated'): return redirect(url_for('login'))
  return fn(*a,**kw)
 return wrapped
def page(body,**ctx): return render_template_string(BASE,body=render_template_string(body,csrf=csrf(),**ctx))

@app.after_request
def privacy_headers(r):
 r.headers.update({'Cache-Control':'no-store, no-cache, must-revalidate, private','Pragma':'no-cache','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"}); return r

@app.get('/setup')
def setup():
 if admin_hash(): return redirect(url_for('login'))
 return page('''<div class="card"><h2>প্রথমবার অ্যাডমিন তৈরি</h2><form method="post"><input type="hidden" name="csrf" value="{{csrf}}"><div class="field"><label>পাসওয়ার্ড (কমপক্ষে ১৪ অক্ষর)</label><input type="password" name="password" minlength="14" required></div><p><button>অ্যাডমিন তৈরি করুন</button></p></form></div>''')
@app.post('/setup')
def setup_post():
 if admin_hash(): abort(403)
 if not valid_csrf(): abort(400)
 pw=request.form.get('password','')
 if len(pw)<14: flash('পাসওয়ার্ড কমপক্ষে ১৪ অক্ষরের হতে হবে।'); return redirect(url_for('setup'))
 c=connect()
 try: c.execute("INSERT INTO settings(k,v) VALUES('admin_hash',?)",(generate_password_hash(pw),)); c.commit()
 except sqlite3.IntegrityError: abort(403)
 finally: c.close()
 session.clear(); session['authenticated']=True; session.permanent=True; return redirect(url_for('home'))

FAILS={}
@app.route('/login',methods=['GET','POST'])
def login():
 if not admin_hash(): return redirect(url_for('setup'))
 key=request.remote_addr or 'unknown'
 if FAILS.get(key,(0,0))[0]>=8 and time.time()-FAILS[key][1]<900: abort(429)
 if request.method=='POST':
  if not valid_csrf(): abort(400)
  if check_password_hash(admin_hash(),request.form.get('password','')):
   FAILS.pop(key,None); session.clear(); session['authenticated']=True; session.permanent=True; return redirect(url_for('home'))
  FAILS[key]=(FAILS.get(key,(0,0))[0]+1,time.time()); flash('পাসওয়ার্ড সঠিক নয়।')
 return page('''<div class="card" style="max-width:430px;margin:45px auto"><h2>নিরাপদ লগইন</h2><form method="post"><input type="hidden" name="csrf" value="{{csrf}}"><div class="field"><label>অ্যাডমিন পাসওয়ার্ড</label><input type="password" name="password" required autofocus></div><p><button>লগইন</button></p></form></div>''')
@app.post('/logout')
@protected
def logout():
 if not valid_csrf(): abort(400)
 session.clear(); return redirect(url_for('login'))

@app.get('/')
@protected
def home():
 c=connect(); docs=c.execute('SELECT count(*) n FROM docs').fetchone()['n']; pages=c.execute('SELECT count(*) n FROM pages').fetchone()['n']; c.close()
 return page('''<div class="row"><h2>নথি অনুসন্ধান</h2><span class="muted">{{docs}} PDF · {{pages}} পৃষ্ঠা</span><form method="post" action="/logout"><input type="hidden" name="csrf" value="{{csrf}}"><button class="secondary">লগআউট</button></form></div><div class="card"><h3>অনুসন্ধান</h3><form action="/search"><div class="field"><label>PDF-এর টেক্সটে শব্দ/শব্দগুচ্ছ</label><input name="q" maxlength="120" required></div><p><button>খুঁজুন</button></p></form><p class="muted">পূর্ণপাঠ অনুসন্ধান; আলাদা ভোটার-ফিল্ড শনাক্ত করে না।</p></div><div class="card"><h3>ZIP ফোল্ডার ইনডেক্স</h3><form method="post" action="/import"><input type="hidden" name="csrf" value="{{csrf}}"><div class="field"><label>লোকাল ZIP folder path</label><input name="folder" placeholder="D:\\VoterZIP" required></div><p><button>ইনডেক্স শুরু</button></p></form><p class="muted">প্রতি PDF সর্বোচ্চ ২৫০ MB; প্রতি ZIP সর্বোচ্চ ২,০০০ PDF entry ও ২ GB expanded size।</p></div>''',docs=docs,pages=pages)

@app.post('/import')
@protected
def import_zips():
 if not valid_csrf(): abort(400)
 folder=Path(request.form.get('folder','').strip()).expanduser()
 if not folder.is_dir(): flash('ফোল্ডার পাওয়া যায়নি; path যাচাই করুন।'); return redirect(url_for('home'))
 archives=list(folder.rglob('*.zip'))
 if len(archives)>600: flash('একবারে সর্বোচ্চ ৬০০ ZIP; ফোল্ডার ভাগ করুন।'); return redirect(url_for('home'))
 indexed=skipped=0; errors=[]; c=connect()
 for zp in archives:
  try:
   with zipfile.ZipFile(zp) as z:
    entries=[i for i in z.infolist() if not i.is_dir() and i.filename.lower().endswith('.pdf')]
    if len(entries)>2000: raise ValueError('PDF entry ২০০০টির বেশি')
    total=0
    for info in entries:
     p=PurePosixPath(info.filename.replace('\\','/'))
     if p.is_absolute() or '..' in p.parts or info.flag_bits&1: skipped+=1; continue
     total+=info.file_size
     if info.file_size>250*1024*1024 or total>2*1024*1024*1024: skipped+=1; continue
     raw=z.read(info); digest=hashlib.sha256(raw).hexdigest()
     if c.execute('SELECT 1 FROM docs WHERE sha256=?',(digest,)).fetchone(): skipped+=1; continue
     reader=PdfReader(io.BytesIO(raw),strict=False)
     if reader.is_encrypted: skipped+=1; continue
     docid=str(uuid.uuid4()); count=0
     for n,pg in enumerate(reader.pages,1):
      content=(pg.extract_text() or '').strip()
      if content: c.execute('INSERT INTO pages(doc_id,pdf_name,page_no,content) VALUES(?,?,?,?)',(docid,p.name,n,content)); count+=1
     c.execute('INSERT INTO docs(id,zip_name,pdf_name,sha256,page_count) VALUES(?,?,?,?,?)',(docid,zp.name,p.name,digest,count)); indexed+=1
    c.commit()
  except Exception as e: c.rollback(); errors.append(f'{zp.name}: {str(e)[:90]}')
 c.close(); msg=f'সম্পন্ন: {indexed} PDF ইনডেক্স; {skipped}টি বাদ।'
 if errors: msg+=' সমস্যা: '+'; '.join(errors[:3])
 flash(msg); return redirect(url_for('home'))

@app.get('/search')
@protected
def search():
 q=request.args.get('q','').strip()
 if not q or len(q)>120: flash('১–১২০ অক্ষরের শব্দ দিন।'); return redirect(url_for('home'))
 phrase=re.sub(r'["*:^{}()]',' ',q).strip()
 if not phrase: return redirect(url_for('home'))
 c=connect()
 try: rows=c.execute('SELECT pdf_name,page_no,content FROM pages WHERE pages MATCH ? ORDER BY rank LIMIT 50',('"'+phrase+'"',)).fetchall()
 except sqlite3.OperationalError: rows=[]
 c.close()
 return page('''<div class="row"><h2>ফলাফল</h2><a class="btn secondary" href="/">ফিরে যান</a></div><p class="muted">সর্বোচ্চ ৫০টি ফলাফল</p>{% for r in rows %}<div class="result"><b>{{r['pdf_name']}} · পৃষ্ঠা {{r['page_no']}}</b><div class="snippet">{{r['content'][:1600]}}</div></div>{% else %}<div class="card">কোনো মিল পাওয়া যায়নি।</div>{% endfor %}''',rows=rows)
@app.get('/health')
def health(): return {'status':'ok'}
if __name__=='__main__': app.run(host='127.0.0.1',port=int(os.environ.get('PORT','5000')),debug=False)
