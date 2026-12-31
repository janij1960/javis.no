import json,re,time,io,urllib.parse,urllib.request
from PIL import Image,ImageOps,ImageDraw
UA={'User-Agent':'javis.no-bildearkiv/1.0 (https://javis.no; nettside for artikler)'}
def g(u):
    for i in range(6):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40).read()
        except Exception as e: err=e; time.sleep(3*(i+1))
    print('feil',u[:120],err); return b''
def api(h,**p):
    for f in range(8):
        j=json.loads(g(f'https://{h}/w/api.php?'+urllib.parse.urlencode(dict(p,action='query',format='json',formatversion=2))) or b'{}')
        if 'error' not in j: return j
        print(j['error']); time.sleep(5+5*f)
OK=re.compile(r'^(public domain|pd|cc0|cc by(-sa)? \d)',re.I)
T=[l.rstrip('\n').split('|') for l in open('w.txt') if l.strip()]
L=lambda x:x[0].upper()+x[1:]
sett={}
# hovedbildet + inntil 14 andre bilder fra artikkelen
for n in range(0,len(T),20):
    b=T[n:n+20]; j=api('en.wikipedia.org',titles='|'.join(x[1] for x in b),redirects=1,prop='pageimages',piprop='name',pilimit=50)
    q=j['query']; vei={x['from']:x['to'] for k in('normalized','redirects') for x in q.get(k,[])}; pg={x['title']:x.get('pageimage') for x in q['pages']}
    for x in b:
        t=x[1]
        while t in vei: t=vei[t]
        sett[x[0]]=[pg[t]] if pg.get(t) else []
        x.append(t)
for x in T:
    j=api('en.wikipedia.org',titles=x[-1],prop='images',imlimit=60)
    p=j['query']['pages'][0].get('images',[])
    fl=[i['title'].split(':',1)[1].replace(' ','_') for i in p if re.search(r'\.jpe?g$',i['title'],re.I)]
    sett[x[0]]+=[f for f in fl if f not in sett[x[0]]][:22]
alle=sorted({f for v in sett.values() for f in v}); info={}
for n in range(0,len(alle),40):
    j=api('commons.wikimedia.org',titles='|'.join('File:'+f for f in alle[n:n+40]),prop='imageinfo',iiprop='url|extmetadata|size|mime',iiurlwidth=330,iiextmetadatafilter='LicenseShortName|Artist')
    q=j['query'];nm={x['to']:x['from'] for x in q.get('normalized',[])}
    for p in q['pages']:
        if 'imageinfo' not in p: continue
        i=p['imageinfo'][0];l=i.get('extmetadata',{}).get('LicenseShortName',{}).get('value','')
        if i['width']<700 or not .95<=i['width']/i['height']<=2.8 or not OK.match(l): continue
        info[nm.get(p['title'],p['title'])[5:]]=dict(t=p['title'],l=l,u=i['thumburl'])
from concurrent.futures import ThreadPoolExecutor
def th(r):
    try: return ImageOps.fit(Image.open(io.BytesIO(g(r['u']))).convert('RGB'),(160,120))
    except Exception: return None
ut={};rad=[]
with ThreadPoolExecutor(4) as ex:
    for x in T:
        s=[info[f] for f in sett[x[0]] if f in info][:8]; ut[x[0]]=s; rad.append((x[0],list(ex.map(th,s))))
json.dump(ut,open('kandidater.json','w'),ensure_ascii=False,indent=0)
R=10
for n in range(0,len(rad),2*R):
    o=Image.new('RGB',(2*8*162+20,R*140),'white');d=ImageDraw.Draw(o)
    for j,(k,im) in enumerate(rad[n:n+2*R]):
        X=(j//R)*(8*162+20);Y=(j%R)*140
        d.text((X+4,Y),k,fill='black',font_size=16)
        for c,i in enumerate(im):
            if i: o.paste(i,(X+c*162,Y+19)); d.rectangle((X+c*162,Y+19,X+c*162+15,Y+36),fill='yellow'); d.text((X+c*162+3,Y+19),str(c),fill='black',font_size=15)
    o.resize((1960,int(o.height*1960/o.width))).save(f'ark-{n//(2*R):02d}.jpg',quality=84)
