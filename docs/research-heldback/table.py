import json,re
H=json.load(open('/private/tmp/claude-501/s/108980718582/scratchpad/heldback.json'))
dup_html={'ЗМСФТРОМУ':'ЗМСФТ','ЗАРПОДМ':'ЗАРПТОДМДНСОАПСМП','ЗНАООС':'ЗАИБСА','ЗТРРЮЛНЦ':'ЗТР','ЗУСЕФСУ':'ЗУСЕСИФ','ЗНФОИСУ':'ЗНФО','ЗОНПИ':'ЗПКОНПИ','ЗМДВИПОРНСМГПП':'ЗМДВИПОРНСМГ','ЗСОМСААМСЗПФ':'ЗСОМСААМС'}
dup_old={'ЗМТА':'ЗА (Закон за арбитража), the same law renamed','ЗОДВПГ':'ЗОДОВ (its title since 1993)','ЗЧИ':'ЗНИ (its title since 1997)','ЗТТИ':'ЗТТСТИ (its current title)','ЗБДС':'ЗБЛД (its title since 2009)'}
renamed_base={'ЗЗД','ЗЗДН','ЗПИПАОИ','ЗПИИАКОРНФС'}
hb1={'zski':'0 of 17 (0 %)','zez':'2 of 131 (1.5 %)','zsolldm':'1 of 89 (1.1 %)','zi':'2 of 100 (2 %)','zvv1998':'1 of 24 (4.2 %)','zzki':'18 of 199 (9.0 %)','zzvvhvs':'52 of 526 (9.9 %)','zpgrrl':'2 of 52 (3.8 %)','zv':'74 of 1267 (5.8 %)','zpsk':'134 of 389 (34.4 %)','zdpnzrb':'3 of 7 (42.9 %)','zuzso':'70 of 171 (40.9 %)','zpk':'13 of 94 (13.8 %)'}
fcause={'zuzso':'annex table (62 of 70 from ДВ бр. 31/2018, § 21: the zones table)','zpk':'annex tables (columns, rows of прил. 2, 3)','zpgrrl':'§§ outside any zone in the PDF cut','zmsma':'pre-2003 amending issues unread (бр. 130/1998, 154/1998, 67/1999) → units missing; „unparsed“ in бр. 65/1995','znnd':'quoted text not found (ministry renamed by a general rule; бр. 18/2003), pre-2003 issue unread','zosoi':'4 history issues unread (1998–2001) → units missing','zvsvgzgf':'4 history issues unread → units missing; бр. 49/1999 § 13 not parsed','zdpnzrb':'annex list (3 of 7 steps)','zez':'renumbering, annex','zsolldm':'annex (раздели) not in the cut','zbld':'renamed law: 2003–2009 amendments (as ЗБДС) not applied → units missing','zi':'units missing (chapters renumbered)','zpsk':'annex list of companies not in the cut (113 of 136)','zzvvhvs':'units missing (renumbered chapters; §§ trading numbers)','zzki':'annex units missing; quoted text','zski':'units missing (§ единствен)','zvv1998':'sentence not found','zv':'one § outside any zone'}
rows=[]
for x in H:
    s=x['short'];slug=x.get('slug','');d=x['detail']
    m=re.search(r'promulgated in ДВ бр\. (\d+)/(\d+)',d)
    yr=int(m[2]) if m else None
    if x['reason'] in('failed-steps','build-error'):
        base='HTML' if slug in('zpk','zuzso') else 'pre-2003 PDF'
        share=f"{x['failedSteps']} of {x['steps']} ({100*x['failedSteps']/x['steps']:.1f} %)"
        if s in dup_old: cls='A census duplicate'; why=f'same law as {dup_old[s]}'
        else:
            cls='F engine (failed steps)' if x['reason']=='failed-steps' else 'F engine (build error)'
            why=fcause.get(slug,'')
            if slug in hb1: why+=f'; on scale-heldback-1: {hb1[slug]}'
            else: why+='; scale-heldback-1: not yet measured'
    elif x['reason']=='no-base':
        base='none'; share='—'
        if s=='ЗМДВИПОРНСМГПП': cls='A census duplicate'; why='same law as ЗМДВИПОРНСМГ (published), renamed by ДВ бр. 44/2020'
        elif s=='ЗИОНК': cls='C census (no promulgation)'; why='cited as „(ДВ, бр. 95 от 1997 г.)“ in published acts: base is the PDF of бр. 95/1997'
        elif s=='ЗЗППТ': cls='C census (no promulgation)'; why='probably repealed by the ЗЗП (ДВ бр. 99/2005); census „unconfirmed“; verify against ДВ'
        else: cls='C census (no promulgation)'; why='1990 law, census „unconfirmed“; find its 1990 issue (PDF) or its repeal'
    else:
        if yr and yr<1989:
            base='pre-1989'; share='—'
            if s in dup_old: cls='A census duplicate'; why=f'same law as {dup_old[s]}'
            elif s=='ЗМВРУБДХ': cls='D pre-1989'; why='census artifact: Указ № 904 (1963), a decree, not a law'
            else: cls='D pre-1989'; why='no official text online: dv.parliament.bg lists issues from 1989'
        elif 'not found among the HTML' in d:
            base='HTML (exists)'; share='—'
            if s in dup_html: cls='A census duplicate'; why=f'renamed; published as {dup_html[s]}'
            else: cls='B renamed, base not matched'; why='base material carries the former title'
        else:
            base='pre-2003 PDF'; share='—'
            r=d.split(': ',1)[1] if ': ' in d else d
            r=re.sub(r'^promulgated in .*?before ДВ HTML: ','',d)
            if s in dup_old: cls='A census duplicate'; why=f'same law as {dup_old[s]}'
            elif s=='ЗСПЗЗ' and '34/1991' in d: cls='A census duplicate'; why='same law as ЗСПЗЗ (бр. 17/1991); бр. 34/1991 has no УКАЗ for it'
            elif 'amending issues' in d: cls='E1 pre-2003: amending issues unread'; why=r[:110]
            elif 'cut not reliable' in d: cls='E2 pre-2003: base cut fails order checks'; why=r[:110]
            elif 'УКАЗ' in d: cls='E3 pre-2003: УКАЗ not found'; why=r[:110]
            elif 'text layer' in d: cls='E4 pre-2003: scan, OCR'; why=r[:110]
            else: cls='E5 pre-2003: no PDF listed'; why=r[:110]
    if s=='ЗЗД' and base.startswith('HTML'): s='ЗЗДискр (ЗЗД)'
    if s=='ЗА' and base=='pre-1989': s='ЗА (арбитраж)'
    if s=='ЗЗ' : s='ЗЗ (занаятите)'
    if s=='ЗС': s='ЗС (статистиката)'
    rows.append((cls,s,base,share,why.replace('|','/'),x['title']))
rows.sort(key=lambda r:(r[0],r[1]))
import collections
print(collections.Counter(r[0] for r in rows))
with open('/private/tmp/claude-501/s/108980718582/scratchpad/table.md','w') as f:
    f.write('| # | law | title | base | failed steps | class | blocking cause |\n|---:|---|---|---|---|---|---|\n')
    for i,r in enumerate(rows,1):
        f.write(f'| {i} | {r[1]} | {r[5][:70]}{"…" if len(r[5])>70 else ""} | {r[2]} | {r[3]} | {r[0]} | {r[4]} |\n')
