#!/usr/bin/env python3
"""Discover official public links, never infer technical facts or publish PDFs."""
import argparse, datetime as dt, json, pathlib, re, time, urllib.parse as u, urllib.request as req, urllib.robotparser as robot
from html.parser import HTMLParser
HOSTS={'www.invt.com','invt.com'}
AGENT='DAT-Research-Source-Discovery/2.4.1'
SEEDS=['https://www.invt.com/'+p for p in ('industrial-automation','download','manual-download','catalogue-download','drawing-download','low-voltage-drives','medium-voltage-drives','dedicated-drives','elevator-control-system','plc-hmi','general-servo-system','hydraulic-servo-system','motion-controller','iots','industrial-automation-accessories')]
MAX_BYTES=4*1024*1024

def safe(url):
    try:
        p=u.urlsplit(url)
        return p.scheme=='https' and p.hostname in HOSTS and not p.username and not p.password and p.port in (None,443) and not p.query and not p.fragment and not any(ord(c)<33 for c in url)
    except ValueError:return False

class Links(HTMLParser):
    def __init__(self):super().__init__();self.links=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='a' and a.get('href'):self.links.append(a['href'])

def discover(html,base):
    if not safe(base):raise ValueError('unsafe base')
    parser=Links();parser.feed(html);found={}
    for href in parser.links:
        url=u.urljoin(base,href);url=u.urldefrag(url)[0]
        if not safe(url):continue
        path=u.urlsplit(url).path
        if re.search(r'\.pdf$',path,re.I):kind='PDF_LINK'
        elif re.match(r'^/products/[^/]+$',path):kind='PRODUCT_PAGE'
        elif re.fullmatch(r'/(?:download|manual-download|catalogue-download|drawing-download|low-voltage-drives|medium-voltage-drives|dedicated-drives|plc-hmi|general-servo-system|hydraulic-servo-system|motion-controller|elevator-control-system|iots|industrial-automation-accessories)(?:/p/\d+(?:\.html)?)?/?',path):kind='LIST_PAGE'
        else:continue
        found[url]={'url':url,'kind':kind,'discovered_from':base,'status':'DISCOVERED','technical_review':'NOT_REVIEWED'}
    return [found[k] for k in sorted(found)]

class NoRedirect(req.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def read_url(url):
    if not safe(url):raise ValueError('unsafe URL')
    opener=req.build_opener(NoRedirect())
    with opener.open(req.Request(url,headers={'User-Agent':AGENT}),timeout=15) as r:
        if not safe(r.geturl()):raise ValueError('unsafe final URL')
        if r.headers.get_content_type() not in ('text/html','text/plain'):raise ValueError('unexpected content type')
        data=r.read(MAX_BYTES+1)
        if len(data)>MAX_BYTES:raise ValueError('response too large')
        return data.decode(r.headers.get_content_charset() or 'utf-8',errors='replace')

def crawl(seeds,limit=20,delay=2):
    if not 1<=limit<=100 or delay<2:raise ValueError('limit 1..100; delay >=2 s')
    queue=list(dict.fromkeys(seeds));seen=set();links={};errors=[];robots={};pages=0
    while queue and pages<limit:
        url=queue.pop(0)
        if url in seen or not safe(url):continue
        seen.add(url);pages+=1
        try:
            origin='https://'+u.urlsplit(url).hostname
            if origin not in robots:
                rp=robot.RobotFileParser();robots_text=read_url(origin+'/robots.txt')
                if not re.search(r'^\s*User-agent\s*:',robots_text,re.I|re.M):raise ValueError('robots policy unavailable')
                rp.parse(robots_text.splitlines());robots[origin]=rp;time.sleep(delay)
            rp=robots[origin]
            if not rp.can_fetch(AGENT,url):raise ValueError('robots denied')
            wait=max(delay,rp.crawl_delay(AGENT) or 0);rate=rp.request_rate(AGENT)
            if rate:wait=max(wait,rate.seconds/rate.requests)
            for item in discover(read_url(url),url):
                links[item['url']]=item
                if item['kind']!='PDF_LINK' and item['url'] not in seen and item['url'] not in queue:queue.append(item['url'])
            time.sleep(wait)
        except Exception as e:
            errors.append({'url':url,'error':type(e).__name__,'http_status':getattr(e,'code',None)});time.sleep(delay)
            # Stop rather than retry or route around access/rate restrictions.
            if getattr(e,'code',None) in (401,403,429,503):break
    return {'schema_version':'2.4.0','observed_on':dt.date.today().isoformat(),'pages_attempted':pages,'remaining':len(queue),'links':list(links.values()),'errors':errors,'coverage':'PARTIAL','note':'Discovery only. No PDF fetched, SKU or revision verified; no writes to GitHub.'}

def main():
    p=argparse.ArgumentParser();s=p.add_subparsers(dest='cmd',required=True)
    a=s.add_parser('crawl');a.add_argument('--authorized',action='store_true',help='Confirm approved automated access and internal use');a.add_argument('--limit',type=int,default=20);a.add_argument('--delay',type=float,default=2);a.add_argument('--out',required=True)
    a=s.add_parser('parse');a.add_argument('html');a.add_argument('--base',required=True);a.add_argument('--out',required=True)
    x=p.parse_args()
    if x.cmd=='crawl' and not x.authorized:p.error('Automated access requires explicit authorization')
    r=crawl(SEEDS,x.limit,x.delay) if x.cmd=='crawl' else {'links':discover(pathlib.Path(x.html).read_text(encoding='utf-8'),x.base),'coverage':'PARTIAL'}
    pathlib.Path(x.out).write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
    return 1 if r.get('errors') else 0
if __name__=='__main__':raise SystemExit(main())
