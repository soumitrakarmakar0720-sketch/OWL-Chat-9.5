import os, re, base64, io, hashlib, secrets
from sqlalchemy import Index
from datetime import datetime, timezone, timedelta
from PIL import Image, ImageOps
from flask import Response
from sqlalchemy.exc import IntegrityError
from flask import Flask, request, session, jsonify, render_template, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
app=Flask(__name__)
app.config.update(SECRET_KEY=os.environ['SECRET_KEY'],SQLALCHEMY_DATABASE_URI=os.getenv('DATABASE_URL','sqlite:///chat.db').replace('postgres://','postgresql+psycopg://',1).replace('postgresql://','postgresql+psycopg://',1),SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SECURE=os.getenv('RENDER')=='true',SESSION_COOKIE_SAMESITE='Strict',MAX_CONTENT_LENGTH=12000000)
app.config["SESSION_REFRESH_EACH_REQUEST"]=False
app.permanent_session_lifetime=timedelta(days=30)
db=SQLAlchemy(app)
class User(db.Model):
 id=db.Column(db.Integer,primary_key=True)
 name=db.Column(db.String(40),unique=True,nullable=False)
 password=db.Column(db.String(256),nullable=False)
 key=db.Column(db.Text,nullable=False)
class LoginSession(db.Model):
 token=db.Column(db.String(64),primary_key=True)
 uid=db.Column(db.Integer,nullable=False,index=True)
 expires=db.Column(db.Float,nullable=False)

def valid_login_session():
 token=session.get("login_token")
 row=db.session.get(LoginSession,token) if token else None
 return bool(row and row.uid==session.get("uid") and row.expires>datetime.now(timezone.utc).timestamp())

class Identity(db.Model):
 uid=db.Column(db.Integer,primary_key=True)
 full_name=db.Column(db.String(100),nullable=False)
 mobile=db.Column(db.String(13),unique=True,nullable=False)
def identity_values(d):
 full=str(d.get('full_name','')).strip(); mobile=str(d.get('mobile','')).strip()
 if mobile.startswith('+91'):mobile=mobile[3:]
 if not full or len(full)>100 or not re.fullmatch(r'[6-9][0-9]{9}',mobile):raise ValueError('Full name and valid Indian mobile number required')
 return full,'+91'+mobile
class Message(db.Model):
 id=db.Column(db.Integer,primary_key=True)
 sender=db.Column(db.Integer,nullable=False)
 recipient=db.Column(db.Integer,nullable=False)
 body=db.Column(db.Text,nullable=False)
Index("ix_message_pair_id", Message.sender, Message.recipient, Message.id)
class MessageMeta(db.Model):
 mid=db.Column(db.Integer,db.ForeignKey("message.id",ondelete="CASCADE"),primary_key=True)
 created=db.Column(db.String(40),nullable=False)
 read=db.Column(db.Boolean,nullable=False,default=False)
 token=db.Column(db.String(36),nullable=True)
class KeyBackup(db.Model):
 uid=db.Column(db.Integer,primary_key=True)
 envelope=db.Column(db.Text,nullable=False)
with app.app_context():
 db.create_all()
 for idx in Message.__table__.indexes: idx.create(db.engine, checkfirst=True)
def valid_backup(v):
 return isinstance(v,str) and 20<len(v)<10000
@app.post('/api/key-backup')
def backup():
 u=db.session.get(User,session.get('uid')) if session.get('uid') else None
 if not u:return jsonify(error='Login required'),401
 d=request.get_json()
 if not check_password_hash(u.password,d.get('password','')):return jsonify(error='Invalid password'),403
 if not valid_backup(d.get('backup')):return jsonify(error='Invalid backup'),400
 if db.session.get(KeyBackup,u.id):return jsonify(error='Backup already exists; sign in again'),409
 db.session.add(KeyBackup(uid=u.id,envelope=d['backup']));db.session.commit();return jsonify(ok=True)
@app.get('/')
def home():
 response=send_from_directory(app.template_folder if os.path.isabs(app.template_folder) else os.path.join(app.root_path, app.template_folder), 'index.html');response.headers['Cache-Control']='no-store, no-cache, must-revalidate';response.headers['X-OWL-Version']='12.0.6';return response
@app.post('/api/auth')
def auth():
 d=request.get_json(); name=str(d.get('name','')).strip().lower(); pw=d.get('password','')
 if not name or len(name)>40 or len(pw)<10 or len(pw)>200:return jsonify(error='Username required; password must be 10–200 characters'),400
 u=User.query.filter_by(name=name).first()
 if d.get('register'):
  if u:return jsonify(error='Username taken'),409
  try:full,mobile=identity_values(d)
  except ValueError as e:return jsonify(error=str(e)),400
  if d.get('confirm')!=pw:return jsonify(error='Passwords do not match'),400
  if not isinstance(d.get('key'),str) or not d['key']:return jsonify(error='Encryption key required'),400
  try:
   u=User(name=name,password=generate_password_hash(pw),key=d['key']);db.session.add(u);db.session.flush();db.session.add(Identity(uid=u.id,full_name=full,mobile=mobile));db.session.commit()
  except IntegrityError:db.session.rollback();return jsonify(error='Username or mobile already registered'),409
 elif not u or not check_password_hash(u.password,pw):return jsonify(error='Invalid login'),401
 # Admin-created accounts initialize encryption only on first authenticated user device.
 if not u.key:
  if not isinstance(d.get('key'),str) or not d['key']:return jsonify(error='Device initialization required'),400
  changed=User.query.filter_by(id=u.id,key='').update({'key':d['key']});db.session.commit();db.session.refresh(u)
 token=secrets.token_hex(32);db.session.add(LoginSession(token=token,uid=u.id,expires=(datetime.now(timezone.utc)+timedelta(days=30)).timestamp()));db.session.commit();session.clear();session.permanent=True;session['uid']=u.id;session['login_token']=token;b=db.session.get(KeyBackup,u.id);return jsonify(id=u.id,name=u.name,key=u.key,backup=b.envelope if b else None)
@app.route('/api/identity',methods=['GET','POST'])
def identity():
 uid=session.get('uid')
 if not uid:return jsonify(error='Login required'),401
 row=db.session.get(Identity,uid)
 if request.method=='POST':
  d=request.get_json();u=db.session.get(User,uid)
  if not check_password_hash(u.password,d.get('password','')):return jsonify(error='Incorrect password'),403
  try:full,mobile=identity_values(d)
  except ValueError as e:return jsonify(error=str(e)),400
  if not row:row=Identity(uid=uid);db.session.add(row)
  row.full_name=full;row.mobile=mobile
  try:db.session.commit()
  except IntegrityError:db.session.rollback();return jsonify(error='Mobile already registered'),409
 return jsonify(full_name=row.full_name if row else '',mobile=row.mobile if row else '')
@app.post('/api/logout')
def logout():
 token=session.get("login_token")
 if token:LoginSession.query.filter_by(token=token).delete();db.session.commit()
 session.clear();return jsonify(ok=True)
@app.get('/api/users')
def users():
 if not session.get('uid'):return jsonify(error='Login required'),401
 uid=session['uid']
 q=request.args.get('q','').strip().lower()
 if q:
  mobile=re.sub(r'[\s()-]', '', q)
  if mobile.startswith('+91'):mobile=mobile[3:]
  elif len(mobile)==12 and mobile.startswith('91'):mobile=mobile[2:]
  if re.fullmatch(r'[6-9][0-9]{9}',mobile):
   matches=db.session.query(Identity.uid).filter(Identity.mobile=='+91'+mobile)
   rows=User.query.filter(User.id!=uid,db.or_(User.name==q,User.id.in_(matches))).all()
  else:
   rows=User.query.filter(User.id!=uid,User.name==q).all()
 else:
  sent=db.session.query(Message.recipient).filter(Message.sender==uid)
  received=db.session.query(Message.sender).filter(Message.recipient==uid)
  rows=User.query.filter(User.id!=uid,db.or_(User.id.in_(sent),User.id.in_(received))).all()
 outgoing=db.session.query(Message.recipient.label('peer_id'),Message.id.label('message_id')).filter(Message.sender==uid)
 incoming=db.session.query(Message.sender.label('peer_id'),Message.id.label('message_id')).filter(Message.recipient==uid)
 activity=outgoing.union_all(incoming).subquery()
 latest=dict(db.session.query(activity.c.peer_id,db.func.max(activity.c.message_id)).group_by(activity.c.peer_id).all())
 unread=dict(db.session.query(Message.sender,db.func.count(Message.id)).join(MessageMeta,Message.id==MessageMeta.mid).filter(Message.recipient==uid,MessageMeta.read==False).group_by(Message.sender).all())
 return jsonify([dict(public_profile(u),last_id=latest.get(u.id,0),unread=unread.get(u.id,0),pref=json.loads(pref.data) if (pref:=db.session.get(ChatPreference,(uid,u.id))) else {}) for u in rows if u.key and not db.session.get(SuspendedUser,u.id) and (q or visible122(uid,u.id,latest.get(u.id,0)))])
@app.route('/api/chat/<int:peer>',methods=['GET','POST'])
def chat(peer):
 uid=session.get('uid')
 if not uid:return jsonify(error='Login required'),401
 if not db.session.get(User,peer) or not db.session.get(User,peer).key:return jsonify(error='Unknown contact'),404
 if request.method=='POST':
  for a,b in ((uid,peer),(peer,uid)):
   pref=db.session.get(ChatPreference,(a,b))
   if pref and json.loads(pref.data).get('blocked'):return jsonify(error='Messaging blocked'),403
  body=request.get_json().get('body');
  if not isinstance(body,str) or len(body)>11000000:return jsonify(error='Invalid message'),400
  token=request.get_json().get('token')
  if token and (not isinstance(token,str) or not re.fullmatch(r'[a-f0-9-]{36}',token)):return jsonify(error='Invalid token'),400
  if token:
   old=Message.query.join(MessageMeta,Message.id==MessageMeta.mid).filter(Message.sender==uid,Message.recipient==peer,MessageMeta.token==token).first()
   if old:return jsonify(ok=True,id=old.id)
  m=Message(sender=uid,recipient=peer,body=body);db.session.add(m);db.session.flush();db.session.add(MessageMeta(mid=m.id,created=datetime.now(timezone.utc).isoformat(),token=token));db.session.commit();notify(uid,peer);return jsonify(ok=True,id=m.id)
 try:limit=max(20,min(200,int(request.args.get("limit",40))))
 except ValueError:limit=40
 clear=db.session.get(ChatClear122,(uid,peer))
 rows=pair122(uid,peer).filter(Message.id>(clear.cutoff if clear else 0)).order_by(Message.id.desc()).limit(limit).all()
 states={s.mid:json.loads(s.data) for s in MessageState.query.filter_by(uid=uid).filter(MessageState.mid.in_([m.id for m in rows])).all()}
 meta={x.mid:x for x in MessageMeta.query.filter(MessageMeta.mid.in_([m.id for m in rows])).all()}
 if request.args.get('read')=='1':
  for m in rows:
   if m.recipient==uid and m.id in meta and not meta[m.id].read:meta[m.id].read=True
  if db.session.dirty:db.session.commit();notify(peer)
 reactions={}
 for r in Reaction.query.filter(Reaction.mid.in_([m.id for m in rows])).all():reactions.setdefault(r.mid,[]).append(dict(uid=r.uid,emoji=r.emoji))
 result=[dict(reactions=reactions.get(m.id,[]),id=m.id,sender=m.sender,body=m.body,pinned=states.get(m.id,{}).get("pin",False),star=states.get(m.id,{}).get("star",False),created=meta[m.id].created if m.id in meta else None,read=meta[m.id].read if m.id in meta else False,token=meta[m.id].token if m.id in meta and m.sender==uid else None) for m in reversed(rows) if not states.get(m.id,{}).get("hide")]
 revision=hashlib.sha256(json.dumps(result,sort_keys=True).encode()).hexdigest()
 if request.args.get("rev")==revision:return jsonify(unchanged=True,revision=revision)
 return jsonify(rows=result,revision=revision,more=len(rows)==limit)

@app.post('/api/account')
def account():
 u=db.session.get(User,session.get('uid')) if session.get('uid') else None
 if not u:return jsonify(error='Login required'),401
 d=request.get_json(); old=d.get('current',''); name=str(d.get('name','')).strip().lower(); pw=d.get('password','')
 if not check_password_hash(u.password,old):return jsonify(error='Incorrect current password'),403
 if not name or len(name)>40 or (pw and not 10<=len(pw)<=200):return jsonify(error='Invalid username or password'),400
 other=User.query.filter_by(name=name).first()
 if other and other.id!=u.id:return jsonify(error='Username taken'),409
 u.name=name
 if pw:
  if not valid_backup(d.get('backup')):return jsonify(error='Encrypted backup required'),400
  b=db.session.get(KeyBackup,u.id)
  if b:b.envelope=d['backup']
  else:db.session.add(KeyBackup(uid=u.id,envelope=d['backup']))
  u.password=generate_password_hash(pw)
 try:db.session.commit()
 except Exception:
  db.session.rollback();return jsonify(error='Account update failed'),409
 return jsonify(name=u.name)

class ChatPreference(db.Model):
 uid=db.Column(db.Integer,primary_key=True)
 peer=db.Column(db.Integer,primary_key=True)
 data=db.Column(db.Text,nullable=False,default='{}')
class MessageState(db.Model):
 uid=db.Column(db.Integer,primary_key=True)
 mid=db.Column(db.Integer,primary_key=True)
 data=db.Column(db.Text,nullable=False,default='{}')
class Profile(db.Model):
 uid=db.Column(db.Integer,primary_key=True)
 about=db.Column(db.String(160),default='')
 display=db.Column(db.String(60),default='')
with app.app_context(): db.create_all()
import json
@app.route('/api/preferences/<int:peer>',methods=['GET','POST'])
def preferences(peer):
 uid=session.get('uid')
 if not uid:return jsonify(error='Login required'),401
 p=db.session.get(ChatPreference,(uid,peer))
 if request.method=='POST':
  d=request.get_json(); allowed={k:bool(d.get(k)) for k in ('pinned','archived','muted','blocked')}
  if not p:p=ChatPreference(uid=uid,peer=peer);db.session.add(p)
  old=json.loads(p.data or '{}');allowed['nickname']=old.get('nickname','');allowed['theme']=d.get('theme',old.get('theme','aurora'));allowed['theme']=allowed['theme'] if allowed['theme'] in ('emerald','blue','lavender','rose','champagne','aurora','ocean','midnight') else 'aurora';p.data=json.dumps(allowed);db.session.commit()
 return jsonify(json.loads(p.data) if p else {})
@app.post('/api/nickname/<int:peer>')
def nickname(peer):
 uid=session.get('uid')
 if not uid:return jsonify(error='Login required'),401
 if uid==peer or not db.session.get(User,peer):return jsonify(error='Invalid contact'),404
 d=request.get_json(silent=True)
 if not isinstance(d,dict) or not isinstance(d.get('nickname'),str):return jsonify(error='Invalid nickname'),400
 value=d['nickname'].strip()
 if len(value)>60 or any(ord(c)<32 for c in value):return jsonify(error='Use up to 60 characters'),400
 p=db.session.get(ChatPreference,(uid,peer))
 if not p:p=ChatPreference(uid=uid,peer=peer,data='{}');db.session.add(p)
 data=json.loads(p.data);data['nickname']=value;p.data=json.dumps(data);db.session.commit()
 return jsonify(nickname=value)
@app.route('/api/profile',methods=['GET','POST'])
def profile():
 uid=session.get('uid')
 if not uid:return jsonify(error='Login required'),401
 p=db.session.get(Profile,uid)
 if request.method=='POST':
  d=request.get_json()
  if not p:p=Profile(uid=uid);db.session.add(p)
  p.display=str(d.get('display',''))[:60];p.about=str(d.get('about',''))[:160];db.session.commit()
 return jsonify(display=p.display if p else '',about=p.about if p else '')
@app.route('/api/message/<int:mid>',methods=['POST'])
def message_action(mid):
 uid=session.get('uid');m=db.session.get(Message,mid)
 if not uid or not m or uid not in (m.sender,m.recipient):return jsonify(error='Not allowed'),403
 d=request.get_json();action=d.get('action')
 if action=='delete_all':
  if m.sender!=uid:return jsonify(error='Not allowed'),403
  meta=db.session.get(MessageMeta,m.id)
  if meta:db.session.delete(meta);db.session.flush()
  Reaction.query.filter_by(mid=mid).delete();db.session.delete(m)
 elif action=='edit':
  if m.sender!=uid or not isinstance(d.get('body'),str) or len(d['body'])>11000000:return jsonify(error='Not allowed'),403
  m.body=d['body']
 elif action=='react':
  emoji=d.get('emoji','');allowed=('❤️','👍','😂','😮','😢','🔥','')
  if emoji not in allowed:return jsonify(error='Invalid reaction'),400
  r=db.session.get(Reaction,(mid,uid))
  if r and (not emoji or r.emoji==emoji):db.session.delete(r)
  elif r:r.emoji=emoji
  elif emoji:db.session.add(Reaction(mid=mid,uid=uid,emoji=emoji))
 elif action in ('star','hide','pin'):
  s=db.session.get(MessageState,(uid,mid))
  if not s:s=MessageState(uid=uid,mid=mid,data='{}');db.session.add(s)
  v=json.loads(s.data);v[action]=not v.get(action,False);s.data=json.dumps(v)
 else:return jsonify(error='Unknown action'),400
 db.session.commit();notify(m.sender,m.recipient);return jsonify(ok=True)

# Separate administrator portal; no public navigation link.
import hmac, secrets, time
from flask import redirect, abort
class AdminSetting(db.Model):
 name=db.Column(db.String(40),primary_key=True)
 value=db.Column(db.Boolean,nullable=False,default=False)
class SuspendedUser(db.Model):
 uid=db.Column(db.Integer,primary_key=True)
with app.app_context(): db.create_all()
admin_password=os.getenv('ADMIN_PASSWORD','')
admin_hash=generate_password_hash(admin_password) if len(admin_password)>=12 else None
admin_version=hmac.new(app.secret_key.encode(),admin_password.encode(),'sha256').hexdigest()
def setting(name):
 row=db.session.get(AdminSetting,name);return bool(row and row.value)
def admin_ok():
 return bool(admin_hash and session.get('admin_version')==admin_version and session.get('admin_until',0)>time.time())
@app.before_request
def enforce_controls():
 if not request.path.startswith('/api/'):return
 if request.path=='/api/logout':return
 if session.get('uid') and not valid_login_session():
  session.clear()
  if request.path!='/api/auth':return jsonify(error='Login required'),401
 uid=session.get('uid')
 if uid and db.session.get(SuspendedUser,uid):
  session.pop('uid',None);return jsonify(error='Account suspended'),403
 if request.path=='/api/auth' and request.method=='POST':
  d=request.get_json(silent=True) or {}
  if d.get('register') and setting('registration_closed'):return jsonify(error='Registration closed'),403
  u=User.query.filter_by(name=str(d.get('name','')).strip().lower()).first()
  if u and db.session.get(SuspendedUser,u.id):return jsonify(error='Account unavailable'),403
 if setting('maintenance') and request.path!='/api/logout':return jsonify(error='Maintenance in progress'),503
@app.route('/admin',methods=['GET','POST'])
def admin():
 if not admin_hash:return 'Admin unavailable: configure ADMIN_PASSWORD (at least 12 characters).',503
 if 'admin_csrf' not in session:session['admin_csrf']=secrets.token_urlsafe(32)
 error=''
 if request.method=='POST':
  if not hmac.compare_digest(session['admin_csrf'],request.form.get('csrf','')):abort(403)
  action=request.form.get('action')
  if action=='login':
   if request.form.get('username')=='admin' and check_password_hash(admin_hash,request.form.get('password','')):
    session['admin_version']=admin_version;session['admin_until']=time.time()+3600;session['admin_csrf']=secrets.token_urlsafe(32);return redirect('/admin')
   error='Invalid credentials'
  elif not admin_ok():abort(403)
  elif action=='logout':
   for k in ('admin_version','admin_until','admin_csrf'):session.pop(k,None)
   return redirect('/admin')
  elif action in ('registration_closed','maintenance'):
   row=db.session.get(AdminSetting,action)
   if not row:row=AdminSetting(name=action,value=False);db.session.add(row)
   row.value=not row.value;db.session.commit();return redirect('/admin')
  elif action in ('create_user','edit_user'):
   try:
    full,mobile=identity_values(request.form);name=request.form.get('name','').strip().lower();pw=request.form.get('password','')
    if not name or len(name)>40:raise ValueError('Invalid username')
    if action=='create_user':
     if not 10<=len(pw)<=200:raise ValueError('Password must be 10–200 characters')
     u=User(name=name,password=generate_password_hash(pw),key='');db.session.add(u);db.session.flush()
    else:
     u=db.session.get(User,request.form.get('uid',type=int))
     if not u:abort(404)
     u.name=name
    row=db.session.get(Identity,u.id)
    if not row:row=Identity(uid=u.id);db.session.add(row)
    row.full_name=full;row.mobile=mobile;db.session.commit();return redirect('/admin')
   except ValueError as e:db.session.rollback();error=str(e)
   except IntegrityError:db.session.rollback();error='Username or mobile already registered'
  elif action=='reset_password':
   u=db.session.get(User,request.form.get('uid',type=int))
   pw=request.form.get('password','')
   if not u:abort(404)
   if u.key or db.session.get(KeyBackup,u.id):error='This account has encryption keys. The user must change their password in Account & security to preserve encrypted chats.'
   elif not 10<=len(pw)<=200:error='Password must be 10–200 characters.'
   else:
    u.password=generate_password_hash(pw);db.session.commit();return redirect('/admin')
  elif action in ('suspend','reactivate'):
   uid=request.form.get('uid',type=int)
   if not uid or not db.session.get(User,uid):abort(404)
   row=db.session.get(SuspendedUser,uid)
   if action=='suspend' and not row:db.session.add(SuspendedUser(uid=uid))
   if action=='reactivate' and row:db.session.delete(row)
   db.session.commit();return redirect('/admin')
  else:abort(400)
 logged=admin_ok()
 response=app.make_response(render_template('admin.html',logged=logged,error=error,identities={r.uid:r for r in Identity.query.all()} if logged else {},csrf=session['admin_csrf'],users=User.query.with_entities(User.id,User.name).order_by(User.id).all() if logged else [],suspended={r.uid for r in SuspendedUser.query.all()} if logged else set(),messages=Message.query.count() if logged else 0,online=Presence.query.filter(Presence.seen>datetime.now(timezone.utc)-timedelta(seconds=25)).count() if logged else 0,closed=setting('registration_closed') if logged else False,maintenance=setting('maintenance') if logged else False));response.headers['Cache-Control']='no-store';return response

class CallSignal(db.Model):
 id=db.Column(db.Integer,primary_key=True)
 sender=db.Column(db.Integer,nullable=False)
 recipient=db.Column(db.Integer,nullable=False,index=True)
 payload=db.Column(db.Text,nullable=False)
 created=db.Column(db.Float,nullable=False)
with app.app_context():db.create_all()
@app.route('/api/signals',methods=['GET','POST'])
def signals():
 uid=session.get('uid')
 if not uid:return jsonify(error='Login required'),401
 if request.method=='POST':
  d=request.get_json(); peer=d.get('peer'); payload=d.get('payload')
  if not isinstance(peer,int) or peer==uid or not db.session.get(User,peer) or db.session.get(SuspendedUser,peer):return jsonify(error='Invalid contact'),400
  for a,b in ((uid,peer),(peer,uid)):
   p=db.session.get(ChatPreference,(a,b))
   if p and json.loads(p.data).get('blocked'):return jsonify(error='Contact blocked'),403
  if not isinstance(payload,str) or len(payload)>100000:return jsonify(error='Invalid signal'),400
  if CallSignal.query.filter_by(sender=uid).filter(CallSignal.created>time.time()-60).count()>150:return jsonify(error='Too many signals'),429
  db.session.add(CallSignal(sender=uid,recipient=peer,payload=payload,created=time.time()));db.session.commit();notify(peer);return jsonify(ok=True)
 CallSignal.query.filter(CallSignal.created<time.time()-90).delete();db.session.commit()
 after=request.args.get('after',0,type=int)
 rows=CallSignal.query.filter_by(recipient=uid).filter(CallSignal.id>after).order_by(CallSignal.id).limit(100).all()
 return jsonify([dict(id=r.id,sender=r.sender,payload=r.payload) for r in rows])
@app.get('/api/call-config')
def call_config():
 if not session.get('uid'):return jsonify(error='Login required'),401
 servers=[{'urls':'stun:stun.l.google.com:19302'}]
 if os.getenv('TURN_URL') and os.getenv('TURN_USERNAME') and os.getenv('TURN_PASSWORD'):servers.append({'urls':os.environ['TURN_URL'],'username':os.environ['TURN_USERNAME'],'credential':os.environ['TURN_PASSWORD']})
 return jsonify(servers=servers)

class Avatar(db.Model):
 uid=db.Column(db.Integer,primary_key=True)
 data=db.Column(db.LargeBinary,nullable=False)
 version=db.Column(db.String(40),nullable=False)
with app.app_context(): db.create_all()
def public_profile(u):
 i=db.session.get(Identity,u.id); p=db.session.get(Profile,u.id); a=db.session.get(Avatar,u.id)
 return dict(id=u.id,name=u.name,key=u.key,full_name=(i.full_name if i else (p.display if p and p.display else u.name)),about=p.about if p else '',avatar=f'/api/avatar/{u.id}?v={a.version}' if a else '')
@app.get('/api/me')
def my_profile():
 u=db.session.get(User,session.get('uid')) if session.get('uid') else None
 return jsonify(public_profile(u)) if u else (jsonify(error='Login required'),401)
@app.route('/api/avatar/<int:uid>',methods=['GET','POST','DELETE'])
def avatar(uid):
 current=session.get('uid')
 if not current:return jsonify(error='Login required'),401
 a=db.session.get(Avatar,uid)
 if request.method=='GET':
  if not a or db.session.get(SuspendedUser,uid):return '',404
  return Response(a.data,mimetype='image/jpeg',headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'})
 if current!=uid:return jsonify(error='Not allowed'),403
 if request.method=='DELETE':
  if a:db.session.delete(a);db.session.commit()
  return jsonify(ok=True)
 try:
  raw=request.files['photo'].read(5*1024*1024+1)
  if len(raw)>5*1024*1024:raise ValueError()
  with Image.open(io.BytesIO(raw)) as im:
   if im.width*im.height>20000000:raise ValueError()
   im=ImageOps.fit(ImageOps.exif_transpose(im).convert('RGB'),(384,384));out=io.BytesIO();im.save(out,'JPEG',quality=88)
 except Exception:return jsonify(error='Choose a valid image under 5 MB'),400
 import secrets
 if not a:a=Avatar(uid=uid);db.session.add(a)
 a.data=out.getvalue();a.version=secrets.token_hex(12);db.session.commit();return jsonify(ok=True)


class Presence(db.Model):
 uid=db.Column(db.Integer,primary_key=True)
 seen=db.Column(db.DateTime(timezone=True),nullable=False)
 typing_to=db.Column(db.Integer,nullable=True)
 typing_until=db.Column(db.DateTime(timezone=True),nullable=True)
with app.app_context(): db.create_all()

@app.post('/api/presence')
def presence():
 uid=session.get('uid')
 if not uid:return jsonify(error='Login required'),401
 d=request.get_json(silent=True) or {}; peer=d.get('peer'); now=datetime.now(timezone.utc)
 if not isinstance(peer,int) or peer==uid:peer=None
 row=db.session.get(Presence,uid)
 if not row:row=Presence(uid=uid,seen=now);db.session.add(row)
 row.seen=now;row.typing_to=peer if d.get('typing') else None;row.typing_until=now+timedelta(seconds=5)
 db.session.commit()
 other=db.session.get(Presence,peer) if peer else None
 def aware(t):return t.replace(tzinfo=timezone.utc) if t and t.tzinfo is None else t
 blocked=any((pref:=db.session.get(ChatPreference,(a,b))) and json.loads(pref.data).get('blocked') for a,b in ((uid,peer),(peer,uid))) if peer else False
 known=peer and Message.query.filter(db.or_(db.and_(Message.sender==uid,Message.recipient==peer),db.and_(Message.sender==peer,Message.recipient==uid))).first()
 if not other or blocked or not known or db.session.get(SuspendedUser,peer):return jsonify(online=False,typing=False)
 return jsonify(online=aware(other.seen)>now-timedelta(seconds=25),typing=other.typing_to==uid and aware(other.typing_until)>now if other.typing_until else False)

# Realtime invalidation: encrypted payloads continue to use authenticated HTTP.
from flask_sock import Sock
from threading import Lock
from queue import Queue, Empty, Full
sock=Sock(app)
class Reaction(db.Model):
 mid=db.Column(db.Integer,primary_key=True)
 uid=db.Column(db.Integer,primary_key=True)
 emoji=db.Column(db.String(16),nullable=False)
with app.app_context():db.create_all()
listeners={}
listener_lock=Lock()
def notify(*uids):
 with listener_lock:
  for uid in set(uids):
   for q in listeners.get(uid,()):
    try:q.put_nowait('update')
    except Full:pass
@sock.route('/ws/chat')
def realtime(ws):
 uid=session.get('uid')
 if not uid or not valid_login_session() or not db.session.get(User,uid) or db.session.get(SuspendedUser,uid) or setting('maintenance') or request.headers.get('Origin')!=request.host_url.rstrip('/'):
  ws.close();return
 db.session.remove();q=Queue(maxsize=1)
 with listener_lock:listeners.setdefault(uid,set()).add(q)
 try:
  while ws.connected:
   try:event=q.get(timeout=15)
   except Empty:event='ping'
   if not valid_login_session() or db.session.get(SuspendedUser,uid) or setting('maintenance'):break
   db.session.remove();ws.send(event)
 except Exception:pass
 finally:
  with listener_lock:
   listeners.get(uid,set()).discard(q)
   if not listeners.get(uid):listeners.pop(uid,None)

@app.get('/api/contacts/presence')
def contact_presence():
 uid=session.get('uid')
 if not uid:return jsonify(error='Login required'),401
 sent=db.session.query(Message.recipient.label('peer')).filter(Message.sender==uid)
 received=db.session.query(Message.sender.label('peer')).filter(Message.recipient==uid)
 peers=sent.union(received).subquery()
 rows=Presence.query.filter(Presence.uid.in_(db.session.query(peers.c.peer))).all()
 blocked={p.peer if p.uid==uid else p.uid for p in ChatPreference.query.filter(db.or_(ChatPreference.uid==uid,ChatPreference.peer==uid)).all() if json.loads(p.data).get('blocked')}
 suspended={r.uid for r in SuspendedUser.query.all()}
 now=datetime.now(timezone.utc)
 return jsonify({str(r.uid):r.seen.replace(tzinfo=timezone.utc) > now-timedelta(seconds=25) for r in rows if r.uid not in blocked and r.uid not in suspended})

@app.after_request
def no_cache_api(response):
 if request.path.startswith("/api/"):response.headers["Cache-Control"]="no-store"
 if request.path.startswith("/static/") and request.path.endswith((".js",".css")):response.headers["Cache-Control"]="no-cache, must-revalidate"
 response.headers["X-OWL-Version"]="12.0.6"
 return response

class InfinityStory(db.Model):
 id=db.Column(db.Integer,primary_key=True)
 uid=db.Column(db.Integer,index=True,nullable=False)
 recipient=db.Column(db.Integer,index=True,nullable=False)
 body=db.Column(db.Text,nullable=False)
 expires=db.Column(db.Float,nullable=False)
class InfinityCall(db.Model):
 id=db.Column(db.Integer,primary_key=True)
 uid=db.Column(db.Integer,index=True,nullable=False)
 peer=db.Column(db.Integer,nullable=False)
 kind=db.Column(db.String(12),nullable=False)
 seconds=db.Column(db.Integer,nullable=False)
 created=db.Column(db.Float,nullable=False)
with app.app_context(): db.create_all()
@app.route('/api/infinity/stories',methods=['GET','POST'])
def infinity_stories():
 uid=session.get('uid')
 if not uid:return jsonify(error='Login required'),401
 now=time.time()
 if request.method=='POST':
  d=request.get_json(); p=d.get('peer'); body=d.get('body')
  if not isinstance(p,int) or p==uid or not db.session.get(User,p) or db.session.get(SuspendedUser,p) or not isinstance(body,str) or not 1<=len(body)<=16000:return jsonify(error='Invalid story'),400
  for a,b in ((uid,p),(p,uid)):
   pref=db.session.get(ChatPreference,(a,b))
   if pref and json.loads(pref.data).get('blocked'):return jsonify(error='Contact blocked'),403
  db.session.add(InfinityStory(uid=uid,recipient=p,body=body,expires=now+86400));db.session.commit();notify(p);return jsonify(ok=True)
 rows=InfinityStory.query.filter_by(recipient=uid).filter(InfinityStory.expires>now).order_by(InfinityStory.id.desc()).limit(100).all()
 return jsonify([dict(sender=r.uid,body=r.body,expires=r.expires) for r in rows if not db.session.get(SuspendedUser,r.uid) and not any((pref:=db.session.get(ChatPreference,(a,b))) and json.loads(pref.data).get('blocked') for a,b in ((uid,r.uid),(r.uid,uid)))])
@app.route('/api/infinity/calls',methods=['GET','POST'])
def infinity_calls():
 uid=session.get('uid')
 if not uid:return jsonify(error='Login required'),401
 if request.method=='POST':
  d=request.get_json();p=d.get('peer');kind=d.get('kind');seconds=d.get('seconds')
  if not isinstance(p,int) or not db.session.get(User,p) or kind not in ('voice','video') or not isinstance(seconds,int) or not 0<=seconds<=86400:return jsonify(error='Invalid call'),400
  db.session.add(InfinityCall(uid=uid,peer=p,kind=kind,seconds=seconds,created=time.time()));db.session.commit();return jsonify(ok=True)
 return jsonify([dict(peer=r.peer,kind=r.kind,seconds=r.seconds,created=r.created) for r in InfinityCall.query.filter_by(uid=uid).order_by(InfinityCall.id.desc()).limit(100).all()])

# Group envelopes are encrypted separately for each member by the sender.
class OwlGroup(db.Model):
 id=db.Column(db.Integer,primary_key=True)
 title=db.Column(db.String(80),nullable=False)
 owner=db.Column(db.Integer,nullable=False)
class OwlGroupMember(db.Model):
 gid=db.Column(db.Integer,db.ForeignKey('owl_group.id'),primary_key=True)
 uid=db.Column(db.Integer,primary_key=True)
class OwlGroupEnvelope(db.Model):
 id=db.Column(db.Integer,primary_key=True)
 gid=db.Column(db.Integer,index=True,nullable=False)
 sender=db.Column(db.Integer,nullable=False)
 recipient=db.Column(db.Integer,index=True,nullable=False)
 body=db.Column(db.Text,nullable=False)
 created=db.Column(db.Float,nullable=False)
with app.app_context(): db.create_all()
@app.route('/api/groups',methods=['GET','POST'])
def owl_groups():
 uid=session.get('uid')
 if not uid:return jsonify(error='Login required'),401
 if request.method=='POST':
  d=request.get_json(silent=True) or {}; title=d.get('title'); ids=d.get('members')
  if not isinstance(title,str) or not 1<=len(title.strip())<=80 or not isinstance(ids,list) or not 1<=len(ids)<=20 or any(type(i)!=int for i in ids):return jsonify(error='Invalid group'),400
  ids=set(ids)|{uid}
  for i in ids:
   u=db.session.get(User,i)
   if not u or not u.key or db.session.get(SuspendedUser,i):return jsonify(error='Member unavailable'),400
   if i!=uid and any((p:=db.session.get(ChatPreference,(a,b))) and json.loads(p.data).get('blocked') for a,b in ((uid,i),(i,uid))):return jsonify(error='Contact blocked'),403
  g=OwlGroup(title=title.strip(),owner=uid);db.session.add(g);db.session.flush()
  for i in ids:db.session.add(OwlGroupMember(gid=g.id,uid=i))
  db.session.commit();return jsonify(id=g.id)
 rows=OwlGroup.query.join(OwlGroupMember,OwlGroup.id==OwlGroupMember.gid).filter(OwlGroupMember.uid==uid).all()
 return jsonify([dict(id=g.id,title=g.title,owner=g.owner) for g in rows])
@app.route('/api/groups/<int:gid>',methods=['GET','POST'])
def owl_group(gid):
 uid=session.get('uid')
 if not uid or not db.session.get(OwlGroupMember,(gid,uid)):return jsonify(error='Not a member'),403
 members=[m.uid for m in OwlGroupMember.query.filter_by(gid=gid).all()]
 if request.method=='POST':
  d=request.get_json(silent=True) or {}; envelopes=d.get('envelopes')
  if not isinstance(envelopes,dict) or set(envelopes)!=set(map(str,members)) or any(not isinstance(v,str) or not 1<=len(v)<=32000 for v in envelopes.values()):return jsonify(error='Invalid envelopes'),400
  for i in members:
   if db.session.get(SuspendedUser,i) or (i!=uid and any((p:=db.session.get(ChatPreference,(a,b))) and json.loads(p.data).get('blocked') for a,b in ((uid,i),(i,uid)))):return jsonify(error='Member unavailable or blocked'),403
  now=time.time()
  for i in members:db.session.add(OwlGroupEnvelope(gid=gid,sender=uid,recipient=i,body=envelopes[str(i)],created=now))
  db.session.commit()
  for i in members:notify(i)
  return jsonify(ok=True)
 rows=OwlGroupEnvelope.query.filter_by(gid=gid,recipient=uid).order_by(OwlGroupEnvelope.id.desc()).limit(100).all()
 return jsonify(members=[public_profile(db.session.get(User,i)) for i in members],messages=[dict(sender=r.sender,body=r.body,created=r.created) for r in reversed(rows)])

# Searchable stories are server-readable, unlike encrypted private messages.
class Story122(db.Model):
 id=db.Column(db.Integer,primary_key=True)
 uid=db.Column(db.Integer,index=True,nullable=False)
 kind=db.Column(db.String(10),nullable=False)
 caption=db.Column(db.String(1000),nullable=False)
 media=db.Column(db.LargeBinary,nullable=True)
 mime=db.Column(db.String(40),nullable=True)
 expires=db.Column(db.Float,index=True,nullable=False)
class StoryView122(db.Model):
 sid=db.Column(db.Integer,primary_key=True)
 uid=db.Column(db.Integer,primary_key=True)
class ChatClear122(db.Model):
 uid=db.Column(db.Integer,primary_key=True)
 peer=db.Column(db.Integer,primary_key=True)
 cutoff=db.Column(db.Integer,nullable=False,default=0)
 removed=db.Column(db.Integer,nullable=False,default=0)
with app.app_context(): db.create_all()
def pair122(uid,peer):
 return Message.query.filter(db.or_(db.and_(Message.sender==uid,Message.recipient==peer),db.and_(Message.sender==peer,Message.recipient==uid)))
def visible122(uid,peer,last):
 c=db.session.get(ChatClear122,(uid,peer));return not c or last>c.removed
@app.post('/api/chat-management/<int:peer>')
def manage122(peer):
 uid=session.get('uid');d=request.get_json(silent=True) or {};action=d.get('action')
 if not uid:return jsonify(error='Login required'),401
 if peer==uid or not db.session.get(User,peer) or action not in ('clear','remove'):return jsonify(error='Invalid action'),400
 last=pair122(uid,peer).with_entities(db.func.max(Message.id)).scalar() or 0
 c=db.session.get(ChatClear122,(uid,peer))
 if not c:c=ChatClear122(uid=uid,peer=peer,cutoff=0,removed=0);db.session.add(c)
 if action=='clear':c.cutoff=max(c.cutoff,last)
 else:c.removed=max(c.removed,last)
 db.session.commit();return jsonify(ok=True)
def allowed122(uid,owner):
 return not db.session.get(SuspendedUser,owner) and not any((p:=db.session.get(ChatPreference,(a,b))) and json.loads(p.data).get('blocked') for a,b in ((uid,owner),(owner,uid)))
@app.route('/api/stories122',methods=['GET','POST'])
def stories122_api():
 uid=session.get('uid')
 if not uid:return jsonify(error='Login required'),401
 now=time.time()
 if request.method=='POST':
  d=request.get_json(silent=True) or {};kind=d.get('kind');caption=d.get('caption','');mime=d.get('mime');media=None
  if kind not in ('text','photo','video') or not isinstance(caption,str) or len(caption)>1000:return jsonify(error='Invalid story'),400
  if kind=='text' and not caption.strip():return jsonify(error='Enter text'),400
  if kind!='text':
   if mime not in (('image/jpeg','image/png','image/webp','image/gif') if kind=='photo' else ('video/mp4','video/webm','video/quicktime')):return jsonify(error='Unsupported media format'),400
   try:media=base64.b64decode(d.get('media',''),validate=True)
   except Exception:return jsonify(error='Invalid media'),400
   if not media or len(media)>5*1024*1024:return jsonify(error='Maximum 5 MB'),400
  db.session.add(Story122(uid=uid,kind=kind,caption=caption,media=media,mime=mime,expires=now+86400));db.session.commit();return jsonify(ok=True)
 q=request.args.get('q','').strip().lower();owners={uid}
 if q:
  mobile=re.sub(r'[\s()-]','',q);mobile=mobile if mobile.startswith('+91') else '+91'+mobile
  owners={u.id for u in User.query.filter(db.or_(User.name==q,User.id.in_(db.session.query(Identity.uid).filter(Identity.mobile==mobile)))).all()}
 else:
  for p,last in db.session.query(Message.recipient,db.func.max(Message.id)).filter(Message.sender==uid).group_by(Message.recipient).all()+db.session.query(Message.sender,db.func.max(Message.id)).filter(Message.recipient==uid).group_by(Message.sender).all():
   if visible122(uid,p,last):owners.add(p)
 rows=Story122.query.filter(Story122.uid.in_(owners),Story122.expires>now).order_by(Story122.id.desc()).limit(100).all()
 return jsonify([dict(id=s.id,owner=s.uid,name=db.session.get(User,s.uid).name,kind=s.kind,caption=s.caption,expires=s.expires) for s in rows if allowed122(uid,s.uid)])
@app.route('/api/stories122/<int:sid>',methods=['GET','POST'])
def story122_item(sid):
 uid=session.get('uid');s=db.session.get(Story122,sid)
 if not uid:return jsonify(error='Login required'),401
 if not s or s.expires<=time.time() or not allowed122(uid,s.uid):return jsonify(error='Story unavailable'),404
 if request.method=='POST':
  action=(request.get_json(silent=True) or {}).get('action')
  if action=='delete' and uid==s.uid:
   StoryView122.query.filter_by(sid=sid).delete();db.session.delete(s);db.session.commit();return jsonify(ok=True)
  if action=='view' and uid!=s.uid:
   if not db.session.get(StoryView122,(sid,uid)):
    db.session.add(StoryView122(sid=sid,uid=uid))
    try:db.session.commit()
    except IntegrityError:db.session.rollback()
   return jsonify(ok=True)
  return jsonify(error='Not allowed'),403
 if request.args.get('media')=='1':
  if not s.media:return jsonify(error='No media'),404
  return Response(s.media,mimetype=s.mime,headers={'X-Content-Type-Options':'nosniff'})
 return jsonify(viewers=[db.session.get(User,v.uid).name for v in StoryView122.query.filter_by(sid=sid).all() if db.session.get(User,v.uid)] if uid==s.uid else [])
