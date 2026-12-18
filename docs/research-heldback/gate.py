"""Deterministic gate for AI-proposed edits (prototype). A proposal is a list of
(old_span, new_span) on one unit's text, applied simultaneously. Accepted only if every check holds."""
import json,re,difflib,sys
Q=re.compile(r'„(.*?)“(?!\S*“)')
def quotes(instr):
    # quoted strings of the instruction, outermost
    out=[];depth=0;cur=''
    for ch in instr:
        if ch=='„':
            if depth: cur+=ch
            depth+=1
        elif ch=='“' and depth:
            depth-=1
            if depth==0: out.append(cur);cur=''
            else: cur+=ch
        elif depth: cur+=ch
    return out
def norm(s): return re.sub(r'\s+',' ',re.sub(r'[–—-]','-',s)).strip().lower()
def nums(s): return re.findall(r'\d+(?:[ .,]\d{3})*(?:[.,]\d+)?[а-я]?',s.replace(',', '.'))
def gate(p):
    text=p['text']; instr=p['instruction']; edits=p['edits']; checks=[]
    qs=quotes(instr)
    spans=[]
    for e in edits:
        n=text.count(e['old']) if e['old'] else 0
        ok_once = n==1 or (p.get('everywhere') and n>=1)
        checks.append((f"span occurs {'≥1 (навсякъде)' if p.get('everywhere') else 'once'}: {e['old'][:40]!r}",ok_once))
        i=text.find(e['old']); spans.append((i,i+len(e['old'])))
        # the span must be anchored on a quote of the instruction: either it contains a quote's words (fuzzy) or the quote is its anchor
        best=max([difflib.SequenceMatcher(None,norm(q),norm(e['old'])).ratio() for q in qs]+[0])
        anch=any(norm(q) in norm(e['old']) or norm(e['old']).strip(' ,') in norm(q) for q in qs)
        checks.append((f"span matches a quote (ratio {best:.2f} ≥ 0.80 or contains it)",best>=0.80 or anch))
        # numbers in the span must be numbers the instruction quotes
        qn=set(nums(' '.join(qs))); sn=set(nums(e['old']))
        checks.append(("numbers in span all quoted",sn<=qn))
        # new words come verbatim from the instruction's quotes (or are empty / kept context)
        added=e['new']
        for piece in re.split(r'\s{2,}',added):
            pass
        ctx_ok = all(norm(w) in norm(e['old']) or any(norm(w) in norm(q) for q in qs) for w in re.findall(r'[^\s,.;:]+',added))
        checks.append(("new words all from the quotes or the span",ctx_ok))
    spans.sort(); checks.append(("spans do not overlap",all(a[1]<=b[0] for a,b in zip(spans,spans[1:]))))
    # apply simultaneously
    res=text
    for e in sorted(edits,key=lambda e:-text.find(e['old'])):
        if p.get('everywhere'): res=res.replace(e['old'],e['new'])
        else:
            i=res.find(e['old']); res=res[:i]+e['new']+res[i+len(e['old']):]
    tidy=not re.search(r' [,.;]|,,|  |, \.',res) and res.count('„')==res.count('“')
    checks.append(("result keeps the unit's closing punctuation",res.rstrip()[-1:]==text.rstrip()[-1:]))
    checks.append(("result tidy (no ' ,', ', .', double space; quotes balanced)",tidy))
    # every quoted new text of the instruction appears in the result
    if p.get('new_quotes'):
        checks.append(("each new quote appears in the result",all(q in res for q in p['new_quotes'])))
    return all(c for _,c in checks),checks,res
if __name__=='__main__':
    P=json.load(open(sys.argv[1]))
    for p in P:
        ok,ch,res=gate(p)
        print(f"\n## {p['id']}: {'ACCEPT' if ok else 'REJECT'}")
        for name,c in ch:
            if not c: print('   fails:',name)
        print('   result:',res[:260])
