import requests, subprocess, time, uuid, json, sys
B = open('/app/frontend/.env').read().split('REACT_APP_BACKEND_URL=')[1].split()[0] + '/api'
tok = subprocess.check_output(['python','tests/clerk_token.py'], cwd='/app/backend').decode().strip().splitlines()[-1]
H = {'Authorization': 'Bearer '+tok}
res = []
def t(name, ok, info=''):
    res.append(ok); print(('PASS' if ok else 'FAIL'), name, info if not ok else '')
def r(m, p, **kw):
    kw.setdefault('headers', H); return requests.request(m, B+p, timeout=90, **kw)
# public/unauth
t('health', requests.get(B+'/health').status_code==200)
t('clerk config public', requests.get(B+'/clerk/config').status_code==200)
for p in ['/me','/dashboard','/audit','/users','/categories','/tariffs','/bookings','/conversations','/knowledge','/settings/ai','/settings/business','/integrations/instagram','/integrations/telegram']:
    t('401 '+p, requests.get(B+p).status_code==401, requests.get(B+p).status_code)
    t('200 '+p, r('GET',p).status_code==200, r('GET',p).status_code)
print(r('GET','/me').json())
d = r('GET','/dashboard').json(); print(list(d.keys()))
# webhook
t('wh wrong token 403', requests.get(B+'/instagram/webhook', params={'hub.mode':'subscribe','hub.verify_token':'x','hub.challenge':'1'}).status_code==403)
t('wh bad sig', requests.post(B+'/instagram/webhook', data='{"object":"instagram"}', headers={'X-Hub-Signature-256':'sha256=bad'}).status_code in (401,403))
t('wh no sig', requests.post(B+'/instagram/webhook', data='{}').status_code in (401,403))
# instagram settings
r_ = r('PUT','/integrations/instagram', json={'app_id':'TEST_123','app_secret':'TEST_secret_abcdef'}); t('ig put', r_.status_code==200, r_.text[:200])
g = r('GET','/integrations/instagram'); t('ig secret masked', 'TEST_secret_abcdef' not in g.text, g.text[:300]); print(g.text[:500])
c = r('POST','/integrations/instagram/check'); t('ig check', c.status_code==200, c.text[:200]); print(c.text[:400])
r_ = r('PUT','/integrations/telegram', json={'bot_token':'123:invalid'}); t('tg invalid token err', r_.status_code>=400, f'{r_.status_code} {r_.text[:200]}')
# categories CRUD
c = r('POST','/categories', json={'name':'TEST_cat','capacity':3,'sort':99,'active':True}); t('cat create', c.status_code==200, c.text[:200]); cid = c.json().get('id') if c.ok else None
if cid:
    t('cat put', r('PUT','/categories/'+cid, json={'name':'TEST_cat2','capacity':2,'sort':99,'active':True}).status_code==200)
    # booking
    day = '2030-01-15'
    b = r('POST','/bookings', json={'category_id':cid,'quantity':2,'date':day,'start_time':'15:00','duration_minutes':60,'customer_name':'TEST_c'}); t('booking create', b.status_code==200, b.text[:300]); bid=b.json().get('id') if b.ok else None
    b2 = r('POST','/bookings', json={'category_id':cid,'quantity':1,'date':day,'start_time':'15:30','duration_minutes':60}); t('overbook 409', b2.status_code==409, f'{b2.status_code} {b2.text[:200]}'); print(b2.text[:300])
    av = r('GET','/bookings/availability', params={'category_id':cid,'date':day,'start_time':'15:00','duration_minutes':60}); t('avail', av.status_code==200 and av.json()['free']==0, av.text[:200])
    b3 = r('POST','/bookings', json={'category_id':cid,'quantity':5,'date':day,'start_time':'11:00','duration_minutes':60}); t('qty>cap 409', b3.status_code==409, b3.text[:200])
    b4 = r('POST','/bookings', json={'category_id':cid,'quantity':1,'date':'bad','start_time':'11:00','duration_minutes':60}); t('bad date 422', b4.status_code==422, b4.status_code)
    b5 = r('POST','/bookings', json={'category_id':cid,'quantity':1,'date':day,'start_time':'05:00','duration_minutes':60}); t('outside hours rejected', b5.status_code in (409,422), f'{b5.status_code} {b5.text[:200]}')
    t('day-load', r('GET','/bookings/day-load', params={'date':day}).status_code==200)
    t('list by date', any(x['id']==bid for x in r('GET','/bookings', params={'date':day}).json()) if bid else False)
    if bid:
        p = r('PATCH','/bookings/'+bid, json={'status':'cancelled'}); t('status cancel', p.status_code==200, p.text[:200])
        p = r('PATCH','/bookings/'+bid, json={'status':'bogus'}); t('status bogus 422', p.status_code==422)
        p = r('PATCH','/bookings/'+bid, json={'status':'confirmed'}); t('status reactivate', p.status_code==200, p.text[:200])
        r('PATCH','/bookings/'+bid, json={'status':'cancelled'})
    d_ = r('DELETE','/categories/'+cid); t('cat delete', d_.status_code==200, d_.text[:200])
# tariffs
tr = r('POST','/tariffs', json={'name':'TEST_tariff','price':100,'duration_minutes':60,'active':True}); t('tariff create', tr.status_code==200, tr.text[:300])
if tr.ok:
    tid = tr.json()['id']; t('tariff put', r('PUT','/tariffs/'+tid, json={**tr.json(),'price':150}).status_code==200); t('tariff del', r('DELETE','/tariffs/'+tid).status_code==200)
# knowledge
k = r('POST','/knowledge', json={'title':'TEST_kb','content':'TEST_ содержимое про жёлтые бананы','category':'faq','active':True}); t('kb create', k.status_code==200, k.text[:300])
if k.ok:
    kid = k.json()['id']
    t('kb put', r('PUT','/knowledge/'+kid, json={**k.json(),'content':'TEST_ жёлтые бананы обновлено'}).status_code==200)
    s = r('POST','/knowledge/search', json={'query':'жёлтые бананы'}); t('kb search', s.status_code==200, s.text[:200]); print(s.text[:300])
    t('kb del', r('DELETE','/knowledge/'+kid).status_code==200)
up = r('POST','/knowledge/upload', files={'file':('TEST_upload.txt','TEST_ Тестовый файл. Клуб работает круглосуточно.'.encode(),'text/plain')}); t('kb upload', up.status_code==200, up.text[:300]); print(up.text[:300])
# settings
for key in ['business','templates','booking','risk','booking_rules']:
    g = r('GET','/settings/'+key); print(key, g.status_code)
bz = r('GET','/settings/business').json(); p = r('PUT','/settings/business', json=bz); t('business put idempotent', p.status_code==200, p.text[:200])
t('ai get', r('GET','/settings/ai').status_code==200)
ai = r('POST','/settings/ai/test'); t('ai test', ai.status_code==200 and ai.json().get('ok') is True, ai.text[:300]); print(ai.text[:300])
# users role
us = r('GET','/users').json(); print([ (u.get('email'),u.get('role')) for u in us] if isinstance(us,list) else us)
me = r('GET','/me').json()
mid = me.get('id') or me.get('user',{}).get('id')
if mid:
    p = r('PATCH',f'/users/{mid}/role', json={'role':'manager'}); t('demote last admin blocked', p.status_code in (400,409,422), f'{p.status_code} {p.text[:200]}')
t('audit', r('GET','/audit').status_code==200); print(r('GET','/audit', params={'group':'booking'}).status_code)
# simulator
sid = 'TEST_'+uuid.uuid4().hex[:8]
m = r('POST','/simulator/messages', json={'session_id':sid,'text':'Хочу забронировать два компьютера на 19:00','external_id':'TEST_ext_'+sid}); t('sim send', m.status_code==200, m.text[:200])
m2 = r('POST','/simulator/messages', json={'session_id':sid,'text':'Хочу забронировать два компьютера на 19:00','external_id':'TEST_ext_'+sid}); t('sim duplicate', m2.status_code==200 and m2.json().get('duplicate') is True, m2.text[:200])
for i in range(30):
    time.sleep(3); st = r('GET','/simulator/'+sid).json()
    if not st['processing'] and any(x['direction']=='out' for x in st['messages']): break
print('processing', st['processing'], [ (x['direction'], x.get('text','')[:200]) for x in st['messages']])
t('sim ai reply', any(x['direction']=='out' for x in st['messages']))
if st['ai_runs']: print(json.dumps(st['ai_runs'][0], ensure_ascii=False)[:600])
cid_ = st['conversation']['id']
m = r('POST','/simulator/messages', json={'session_id':sid,'text':'Позовите администратора, у меня жалоба'}); 
for i in range(30):
    time.sleep(3); st = r('GET','/simulator/'+sid).json()
    if not st['processing']: break
print('status after handoff', st['conversation'].get('status'), st['conversation'].get('mode'))
n_out = len([x for x in st['messages'] if x['direction']=='out'])
r('POST','/simulator/messages', json={'session_id':sid,'text':'Ещё вопрос про цены'}); time.sleep(12)
st = r('GET','/simulator/'+sid).json(); n_out2 = len([x for x in st['messages'] if x['direction']=='out'])
t('AI silent during handoff', n_out2==n_out, f'{n_out}->{n_out2}')
print(r('GET','/conversations/'+cid_).text[:400])
for a in ['pause','resume','take']:
    p = r('POST',f'/conversations/{cid_}/{a}'); t('conv '+a, p.status_code==200, p.text[:200])
t('conv list', r('GET','/conversations', params={'q':'Тестовый'}).status_code==200)
print(f'{sum(res)}/{len(res)}')
