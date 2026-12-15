"""Explicit optional assistant and review writes; read-only saved command center."""
import json,threading
from pathlib import Path
from uuid import uuid4
from flask import jsonify,g,render_template,request,send_file
from healthcare_quality.ai_studio import ExperimentStore,StudioError,now
from healthcare_quality.ai_schema import MODELS
from healthcare_quality.ollama_provider import CompactExpectationProvider
from healthcare_quality.lab_assistant import request as assist,design_review
from healthcare_quality.lab_review import signoff
ROOT=Path(__file__).resolve().parents[1]
def register(app,body):
 store=ExperimentStore(Path(app.config['DATABASE']).with_name('engineering-v90.sqlite'));app.extensions['engineering_store']=store
 def saved():
  from healthcare_quality.evidence_import import read_dashboard as read
  path=Path(app.config.get('ENGINEERING_EVIDENCE',ROOT/'artifacts/v9.3/engineering.json'))
  if not path.is_file():return dict(status='not_recorded',coverage=[],model_records=[],packets=[],reviews=[])
  try:
   data=read(path)
   from healthcare_quality.lab_review import promotion
   studies=data.get('studies',[]);primary=next((x for x in studies if x.get('name')=='bank'),studies[0] if studies else {})
   verification=ROOT/'artifacts/v9.3/hosted-verification.json'
   if not verification.exists():verification=ROOT/'artifacts/verification.json'
   from healthcare_quality.study_integrity import load_object
   engineering=load_object(verification) if verification.exists() else {}
   with store.transaction() as db:reviews=[json.loads(x[0]) for x in db.execute('SELECT record_json FROM ai_experiments') if json.loads(x[0]).get('kind')=='independent_rule_review']
   data['promotion']=promotion(primary,engineering,reviews);return data
  except (ValueError,KeyError):raise StudioError('INVALID_EVIDENCE','Saved evidence failed integrity checks',409)
 @app.get('/engineering')
 def engineering_page():return render_template('engineering.html')
 @app.get('/api/advanced/engineering')
 def engineering_data():return jsonify(saved())
 @app.get('/api/advanced/engineering/records')
 def engineering_records():
  with store.transaction() as db:records=[json.loads(r[0]) for r in db.execute('SELECT record_json FROM ai_experiments ORDER BY created_at DESC LIMIT 100')]
  return jsonify(records=records)
 @app.post('/api/advanced/engineering/design')
 def engineering_design():
  b=body()
  if not isinstance(b,dict) or set(b)!={'case_id'}:raise StudioError('INVALID_REQUEST','Select one saved case')
  data=saved();case=next((c for c in data.get('input_cases',[]) if c['id']==b.get('case_id')),None)
  if not case:raise StudioError('INVALID_REQUEST','Choose a saved input case')
  return jsonify(design_review(case))
 @app.post('/api/advanced/engineering/rule-review')
 def engineering_rule_review():
  b=body()
  if not isinstance(b,dict):raise StudioError('INVALID_REQUEST','Provide a review object')
  try:r=signoff(b,getattr(g,'identity',None),'framework-automation')
  except ValueError as e:raise StudioError('REVIEW_REQUIRED',str(e),403)
  r.update(id=uuid4().hex,created_at=now(),kind='independent_rule_review');store.create(r);return jsonify(r),201
 @app.post('/api/advanced/engineering/assist')
 def engineering_assist():
  b=body()
  if not isinstance(b,dict) or set(b)!={'mode','model','case_id','max_seconds'} or b['model'] not in MODELS or type(b['max_seconds']) is not int or not 1<=b['max_seconds']<=120:raise StudioError('INVALID_REQUEST','Choose mode, local model, saved case and explicit1–120 second budget')
  data=saved();mode=b['mode']
  if mode=='explain':ctx=next((p for p in data.get('packets',[]) if p['task']==b['case_id']),None)
  elif mode in ('gap','design'):
   case=next((c for c in data.get('input_cases',[]) if c['id']==b['case_id']),None);ctx=dict(coverage=data.get('coverage',[]),input_case=case) if case else None
  else:ctx=None
  if ctx is None:raise StudioError('INVALID_REQUEST','Select a valid saved case or packet')
  lock=app.extensions['studio'].generation_lock
  if not lock.acquire(False):raise StudioError('MODEL_BUSY','Another model request is active',429)
  try:
   with store.transaction() as db:
    if any(json.loads(x[0]).get('state') in ('request_running','unresolved') for x in db.execute('SELECT record_json FROM ai_experiments')):raise StudioError('UNRESOLVED_REQUEST','A previous uncertain request needs explicit acknowledgement',409)
   r=dict(id=uuid4().hex,created_at=now(),kind='engineering_assistant',mode=mode,state='request_running',model=b['model'],max_seconds=b['max_seconds'],case_id=b['case_id']);store.create(r)
   provider=app.config.get('ENGINEERING_PROVIDER') or CompactExpectationProvider();provider.timeout=b['max_seconds']
   try:r['result']=assist(provider,b['model'],mode,ctx);r['state']='completed'
   except Exception as e:r.update(state='unresolved',error=type(e).__name__,scope='Provider uncertainty retained; cancellation best effort, no automatic retry')
   with store.transaction() as db:store.save(db,r)
  finally:lock.release()
  return jsonify(r),201
 @app.post('/api/advanced/engineering/acknowledge/<id>')
 def engineering_acknowledge(id):
  if body()!={'acknowledge_unknown_backend':True}:raise StudioError('INVALID_REQUEST','Explicit uncertainty acknowledgement required')
  r=store.get(id)
  if r.get('state')!='unresolved':raise StudioError('INVALID_REQUEST','Only unresolved calls can be acknowledged',409)
  r['state']='acknowledged_unknown';r['acknowledged_by']=getattr(g,'identity',None) or 'local-engineering-operator'
  with store.transaction() as db:store.save(db,r)
  return jsonify(r)

 @app.get('/api/advanced/engineering/export')
 def engineering_export():
  import tempfile,io
  from tools.evidence_bundle import build
  registry={'summary':ROOT/'artifacts/v9.3/engineering.json','backlog':ROOT/'docs/V8.8_V9.3_BACKLOG.json','report':ROOT/'docs/V9.3_REPORT.html'}
  keys=request.args.getlist('selection')
  if not keys or len(keys)>3 or len(set(keys))!=len(keys) or any(k not in registry for k in keys):raise StudioError('INVALID_REQUEST','Select explicit summary/backlog/report resources')
  paths=[registry[k] for k in keys]
  if any(not p.is_file() for p in paths):raise StudioError('NOT_FOUND','Selected evidence not recorded yet',404)
  with tempfile.TemporaryDirectory(prefix='hql-export-') as tmp:
   path=Path(tmp)/'evidence.zip';build(paths,path);payload=path.read_bytes()
  return send_file(io.BytesIO(payload),mimetype='application/zip',as_attachment=True,download_name='healthcare-quality-lab-review.zip')
