import json,re,time,io,urllib.parse,urllib.request,os
from PIL import Image,ImageOps,ImageDraw
UA={'User-Agent':'javis.no-bildearkiv/1.0 (https://javis.no; nettside for artikler)'}
def g(u):
    for i in range(6):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40).read()
        except Exception as e: err=e; time.sleep(3*(i+1))
    print('feil',u[:120],err); return b''
OK=re.compile(r'^(public domain|pd|cc0|cc by(-sa)? \d)',re.I)
def sok(q,n):
    p=dict(action='query',format='json',generator='search',gsrnamespace=6,gsrlimit=n,gsrsearch=q+' filetype:bitmap',prop='imageinfo',iiprop='url|extmetadata|size|mime',iiurlwidth=330,iiextmetadatafilter='LicenseShortName|Artist')
    for f in range(10):
        j=json.loads(g('https://commons.wikimedia.org/w/api.php?'+urllib.parse.urlencode(p)) or b'{}')
        if 'error' not in j: break
        print('venter',q[:40],j['error'].get('code'),flush=True); time.sleep(4+4*f)
    d=j.get('query',{}).get('pages',{})
    r=[]
    for x in sorted(d.values(),key=lambda x:x['index']):
        i=x['imageinfo'][0];m=i.get('extmetadata',{});l=m.get('LicenseShortName',{}).get('value','')
        if i['mime'] not in('image/jpeg','image/png','image/webp') or i['width']<900 or not 1.1<=i['width']/i['height']<=2.4 or not OK.match(l): continue
        r.append(dict(t=x['title'],l=l,a=re.sub('<[^>]+>','',m.get('Artist',{}).get('value','')).strip()[:80],u=i['thumburl']))
    return r
gml=json.load(open('kandidater.json')) if os.path.exists('kandidater.json') else {}
ut={};rader=[]
for lin in open('temaer.txt'):
    k,q=lin.strip().split('|'); s=[]; time.sleep(1)
    for r in (gml[k] if len(gml.get(k,[]))>4 else sok(q,45)):
        if len(s)<7 and r['t'] not in [x['t'] for x in s]: s.append(r)
    ut[k]=s; im=[]
    for r in s:
        try: im.append(ImageOps.fit(Image.open(io.BytesIO(g(r['u']))).convert('RGB'),(200,140)))
        except Exception as e: im.append(None)
        time.sleep(.15)
    rader.append((k,im)); print(k,len(s),flush=True)
json.dump(ut,open('kandidater.json','w'),ensure_ascii=False,indent=0)
for n in range(0,len(rader),9):
    o=Image.new('RGB',(1420,9*162),'white');d=ImageDraw.Draw(o)
    for j,(k,im) in enumerate(rader[n:n+9]):
        d.text((4,j*162+2),k,fill='black',font_size=16)
        for c,x in enumerate(im):
            if x: o.paste(x,(c*203,j*162+20)); d.rectangle((c*203,j*162+20,c*203+18,j*162+38),fill='yellow'); d.text((c*203+5,j*162+21),str(c),fill='black',font_size=15)
    o.save(f'ark-{n//9:02d}.jpg',quality=80)
