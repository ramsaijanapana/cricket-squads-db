"""Small readers for Wikipedia article text and Wikidata queries."""
import concurrent.futures, json, time, urllib.parse, urllib.request
def pages(titles,section=None):
    out={}
    def batch(i):
        q={'action':'query','prop':'revisions','rvprop':'content|timestamp','rvslots':'main','format':'json','formatversion':'2','redirects':'1','titles':'|'.join(titles[i:i+50]),'maxlag':'5'}
        if section is not None:q['rvsection']=section
        for t in range(5):
            try:
                d=json.load(urllib.request.urlopen(urllib.request.Request('https://en.wikipedia.org/w/api.php',data=urllib.parse.urlencode(q).encode(),headers={'User-Agent':'squads-db-builder/1.0'}),timeout=60))
                if 'query' not in d: raise RuntimeError(str(d.get('error',d))[:200])
                break
            except Exception as e: err=e; time.sleep(3*(t+1))
        else: raise err
        return d
    with concurrent.futures.ThreadPoolExecutor(3) as ex: got=list(ex.map(batch,range(0,len(titles),50)))
    for d in got:
        m={}
        for r in d['query'].get('normalized',[])+d['query'].get('redirects',[]): m[r['to']]=r['from']
        for p in d['query']['pages']:
            if 'revisions' not in p: continue
            t=p['title']; names=[t]
            while t in m: t=m[t]; names.append(t)
            for n in names: out[n]={'title':p['title'],'text':p['revisions'][0]['slots']['main']['content'],'rev':p['revisions'][0]['timestamp']}
    return out

def sparql(q):
    r=urllib.request.Request('https://query.wikidata.org/sparql?format=json',data=urllib.parse.urlencode({'query':q}).encode(),headers={'User-Agent':'squads-db-builder/1.0'})
    return json.load(urllib.request.urlopen(r,timeout=120))['results']['bindings']
