import json,sys,re,collections,os,unicodedata
E=sys.argv[1]; out=sys.argv[2]
idx=json.load(open(f'{E}/index.json'))
def norm(s):
    s=unicodedata.normalize('NFC',s or '')
    s=re.sub(r'[„“”"«»]','"',s); s=re.sub(r'[–—−-]','-',s); s=re.sub(r'\s+',' ',s)
    s=s.replace('ѝ','и')
    return s.strip().lower()
def nohy(s): return re.sub(r'(\w)- (\w)',r'\1\2',s)
rows=[]
slugs=[f[:-5] for f in os.listdir(f'{E}/acts')]
for slug in slugs:
    a=json.load(open(f'{E}/acts/{slug}.json'))
    if a['summary'].get('curation')!='automatic': continue
    c=json.load(open(f'{E}/consolidation/{slug}.json'))
    units={u['slug']:u for u in a['units']}
    def at(s,d):
        u=units.get(s)
        if not u: return None
        vs=[v for v in u['versions'] if v['span']['from']<d]
        return vs[-1] if vs else None
    for st in c['steps']:
        if st['ok']: continue
        op=st['op']; d=st.get('inForce') or '9999'; r=st.get('reason') or ''
        tg=[t['slug'] for t in op.get('targets',[])]
        row={'act':slug,'dv':st['dv'],'instr':st['instruction'],'kind':op['kind'],'targets':tg,'reason':r,'scope':st['scope'],'raw':op.get('raw','')[:600],'old':op.get('old'),'new':op.get('new')}
        sub='other'
        if 'text not found' in r and tg:
            old=op.get('old') or ''
            texts=[(t,(at(t,d) or {}).get('text') or '') for t in tg]
            kids=[(k,(at(k,d) or {}).get('text') or '') for t in tg for k in units if k.startswith(t+'/')]
            allu=[(k,(at(k,d) or {}).get('text') or '') for k in units]
            if any(old in x for _,x in texts): sub='exact in target (engine)'
            elif any(norm(old) in norm(x) for _,x in texts): sub='normalised in target'
            elif any(norm(old) in norm(x) for _,x in kids): sub='in a child unit'
            elif any(norm(old) in norm(x) for _,x in allu): sub='elsewhere in act at that date'
            elif any(norm(old) in norm(v.get('text') or '') for t in tg if t in units for v in units[t]['versions']): sub='in target at another date (order/date)'
            elif any(norm(old) in norm(v.get('text') or '') for u in units.values() for v in u['versions']): sub='elsewhere in act at another date'
            else:
                # fuzzy: 80% of words present in target
                w=[x for x in re.findall(r'\w+',norm(old)) if len(x)>2]
                best=max((sum(1 for x in w if x in norm(t))/len(w) if w else 0) for _,t in texts) if texts else 0
                sub='fuzzy >=0.8 in target' if best>=0.8 else 'not in act at all'
            row['target_text']=texts[0][1][:500] if texts else ''
        elif 'does not exist' in r or 'no parent unit' in r:
            m=re.search(r'(?:target |parent )?(\S+) does not exist',r); t=m.group(1) if m else (tg[0] if tg else '')
            u=units.get(t)
            if u:
                f=u['versions'][0]['span']['from']; l=u['versions'][-1]['span'].get('to')
                sub='exists later (created after the step)' if f>=d else 'existed before (repealed/renumbered away)'
            else:
                last=t.split('/')[-1] if t else ''
                if t.startswith('pril') or '/pril' in t: sub='annex unit never in act'
                elif any(k.endswith('/'+last) and k.split('/')[0]==t.split('/')[0] for k in units): sub='same number under another parent (path)'
                elif t.split('/')[0] in units: sub='article exists, sub-unit never did'
                else: sub='article never in act'
        elif 'unparsed' in r: sub='unparsed'
        row['sub']=sub; rows.append(row)
json.dump(rows,open(out,'w'),ensure_ascii=False)
c=collections.Counter((('annex ' if r['scope']=='annex' else '')+re.sub(r'\d+','#',r['reason'])[:28],r['sub']) for r in rows)
print(len(rows))
for k,v in c.most_common(40): print(v,k)
