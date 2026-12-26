"""Build a LIMMIT news release offline. python3 publish_news.py current.json story.json next.json
story is a UTF-8 JSON object with slug, date (YYYY-MM-DD MSK), operator, topic,
title, lead, sections (2–5 pairs [heading, paragraph]), advice, source (HTTPS),
source_date, related (existing relative path with both slashes), link (label).
The input release is never overwritten. No external calls or remote HTML.
"""
import json,hashlib,gzip,base64,re,sys
from pathlib import Path
from html import escape as esc
from urllib.parse import urlsplit
from datetime import datetime,date,timedelta,timezone
from xml.etree import ElementTree as ET
ROOT='https://limmit.pro'
HUB='novosti/index.html'
HOME='index.html'
MONTH='января февраля марта апреля мая июня июля августа сентября октября ноября декабря'.split()
def stamp(v):
 d=date.fromisoformat(v)
 return f'{d.day} {MONTH[d.month-1]} {d.year}'
def compact(x):
 return json.dumps(x,ensure_ascii=False,separators=(',',':'))
def check(test,reason):
 if not test: raise ValueError(reason)
def add(src,item,dst):
 check(Path(src).resolve()!=Path(dst).resolve(),'separate output required')
 a=json.loads(Path(src).read_text())
 raw=gzip.decompress(base64.b64decode(a['gzip']))
 check(a['target']=='limmit.pro' and a['publish'] is True and hashlib.sha256(raw).hexdigest()==a['sha256'],'invalid release')
 o=json.loads(raw)
 def get(k):return base64.b64decode(o[k]).decode()
 def put(k,v):o[k]=base64.b64encode(v.encode()).decode()
 now=datetime.now(timezone(timedelta(hours=3)))
 slug=item['slug']
 check(re.fullmatch('[a-z0-9]+(?:-[a-z0-9]+)*',slug) and len(slug)<90,'slug')
 url='/novosti/'+slug+'/'
 key=url[1:]+'index.html'
 check(key not in o,'duplicate slug')
 source=item['source']
 u=urlsplit(source)
 check(u.scheme=='https' and u.hostname and not u.username and not u.fragment and any(u.hostname==i or u.hostname.endswith('.'+i) for i in ('mts.ru','beeline.ru','t2.ru','megafon.ru','yota.ru','digital.gov.ru','rkn.gov.ru','gosuslugi.ru')),'source')
 check(item['related'].startswith('/') and item['related'][1:]+'index.html' in o and item['related'].endswith('/'),'invalid link')
 check(date.fromisoformat(item['source_date'])<=date.fromisoformat(item['date'])==now.date(),'date')
 check(2<=len(item['sections'])<=5 and all(len(p)==2 for p in item['sections']),'sections')
 for k in ('title','topic','operator','lead','advice','link'):
  check(item[k].strip() and '<' not in item[k],k)
 def x(k):return esc(item[k])
 hub=get(HUB)
 check(esc(source) not in hub and ('>'+x('title')+'<') not in hub,'duplicate')
 home=get(HOME)
 consent=re.search(r'<script\b[^>]*\bsrc="(/assets/consent\.js\?v=[a-zA-Z0-9._-]+)"',home)
 check(consent is not None,'missing consent script')
 h=home[home.index('<body>'):home.index('<main')]
 f=home[home.index('<footer'):home.index('</nav><script',home.index('<nav class="mobile-nav"'))+6]
 head=home[home.index('<link rel="stylesheet"'):home.index('<script type="application/ld+json">')]
 css=re.search(r'<style id="wire">.*?</style>',hub,re.S).group()
 org={'@type':'Organization','name':'LIMMIT','url':ROOT+'/'}
 ld={'@context':'https://schema.org','@type':'NewsArticle','headline':item['title'],'description':item['lead'],'datePublished':now.isoformat(timespec='seconds'),'mainEntityOfPage':ROOT+url,'inLanguage':'ru','publisher':org,'author':org,'citation':source}
 meta=f'<time datetime="{x("date")}">{stamp(item["date"])}</time> · {x("operator")} · {x("topic")}'
 body=''.join('<h2>'+esc(title)+'</h2><p>'+esc(text)+'</p>' for title,text in item['sections'])
 article=f'''<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer">
<title>{x("title")} | LIMMIT</title><meta name="description" content="{x("lead")}"><link rel="canonical" href="{ROOT+url}"><meta property="og:title" content="{x("title")}"><meta property="og:description" content="{x("lead")}"><meta property="og:type" content="article"><meta property="og:url" content="{ROOT+url}">{head}{css}
<script type="application/ld+json">{compact(ld).replace('<','&lt;')}</script></head>{h}<main id="main" class="wrap wire story">
<a class="back" href="/novosti/">← Все новости связи</a><article><div class="when">{meta}</div><h1>{x("title")}</h1><p class="intro">{x("lead")}</p>{body}
<aside><h2>Совет LIMMIT</h2><p>{x("advice")}</p><a href="{x("related")}">{x("link")} →</a></aside>
<div class="ref">Редакция LIMMIT · <a href="{esc(source)}" rel="noopener noreferrer">Источник — {x("operator")}, {stamp(item["source_date"])}</a></div></article></main>{f}<script defer src="{consent.group(1)}"></script></body></html>'''
 put(key,article)
 row=f'<a class="storylink" href="{url}" data-source="{esc(source)}"><div><div class="when">{meta}</div><h2>{x("title")}</h2><p>{x("lead")}</p></div><span aria-hidden="true">↗</span></a>'
 mark='<!--news-list-->'
 check(hub.count(mark)==1,'missing archive marker')
 hub=hub.replace(mark,mark+row+'\n')
 put(HUB,hub)
 recent=re.findall(r'<a class="storylink" href="([^"]+)"[^>]*><div><div class="when">(.*?)</div><h2>(.*?)</h2>',hub)[:3]
 check(recent and recent[0][0]==url,'missing new card')
 block=''.join(f'<a href="{link}"><span>{label}</span><strong>{title}</strong></a>' for link,label,title in recent)
 before,sep,tail=home.partition('<!--news-home-->')
 check(sep and '<!--/news-home-->' in tail,'missing homepage marker')
 put(HOME,before+sep+block+tail[tail.index('<!--/news-home-->'):])
 sm=get('sitemap.xml')
 for path in ('/','/novosti/',url):
  loc='<loc>'+ROOT+path+'</loc>'
  entry='<url>'+loc+'<lastmod>'+x('date')+'</lastmod></url>'
  if loc in sm:
   sm,n=re.subn('<url>'+re.escape(loc)+'(?:<lastmod>[^<]*</lastmod>)?</url>',entry,sm)
   check(n==1,'unexpected sitemap format')
  else:sm=sm.replace('</urlset>',entry+'</urlset>')
 locations=[e.text for e in ET.fromstring(sm).iterfind('.//{*}loc')]
 check(len(locations)==len(set(locations)) and ROOT+url in locations,'sitemap')
 put('sitemap.xml',sm)
 old=json.loads(raw)
 check(set(o)-set(old)=={key} and {k for k in old if old[k]!=o[k]}<={HUB,HOME,'sitemap.xml'},'unexpected edits')
 payload=compact(o).encode()
 a.update(version=max(a['version']+1,int(now.timestamp())),sha256=hashlib.sha256(payload).hexdigest(),gzip=base64.b64encode(gzip.compress(payload,mtime=0)).decode())
 Path(dst).write_text(compact(a))
 print(ROOT+url,len(o),len(locations))
if __name__=='__main__':
 add(sys.argv[1],json.loads(Path(sys.argv[2]).read_text()),sys.argv[3])
