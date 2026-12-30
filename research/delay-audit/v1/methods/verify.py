"""Standard-library reanalysis of all published aggregate operands. Python 3.10+."""
from pathlib import Path
from fractions import Fraction as Q
import csv, json, hashlib, sys, io
root=Path(__file__).resolve().parent
def check(ok, label):
    if not ok: raise ValueError(label)
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p): return json.loads((root/p).read_bytes())
def index(file,key):
    with (root/'data'/file).open(newline='',encoding='utf-8') as f: rows=list(csv.DictReader(f))
    out={key(r):r for r in rows}
    check(len(out)==len(rows),'duplicate key in '+file)
    return out
codes=dict(zip('AS G4 AA DL 9E MQ F9 HA B6 OH YX OO WN NK UA'.split(),
  'ALASKA AIRLINES|ALLEGIANT AIR|AMERICAN AIRLINES|DELTA AIR LINES|ENDEAVOR AIR|ENVOY AIR|FRONTIER AIRLINES|HAWAIIAN AIRLINES|JETBLUE AIRWAYS|PSA AIRLINES|REPUBLIC AIRWAYS|SKYWEST AIRLINES|SOUTHWEST AIRLINES|SPIRIT AIRLINES|UNITED AIRLINES'.split('|'),strict=True))
def unit(month,name):return month+'-'+name.lower().replace(' ','-')
def fits(values,delta,target):
    return sum(max(0,v-delta) for v in values)<=target<=sum(values)+len(values)*delta
causes='carrier_delay weather nas security late_aircraft'.split()
labels=['counts','wide','percentages']

def verify():
    check(digest(root/'STUDY.sha256')=='a360ceeacf67ec31618f1520eae2b8b19eddf6d07f91a10088d9b499f2e4a394','study pin')
    for listing in ('STUDY.sha256','SHA256SUMS'):
        p=root/listing
        check(p.is_file(),listing)
        for line in p.read_text().splitlines():
            h,n=line.split('  ',1)
            f=root/n
            check(f.resolve().is_relative_to(root) and not f.is_symlink() and digest(f)==h,n)
    dot=index('table7a.csv',lambda r:r.pop('unit_ref'))
    checkref=index('source-check.csv',lambda r:r['unit_ref'])
    bts=index('carrier_month.csv',lambda r:unit(r['month'],codes[r['carrier']]))
    manifest=load('data/sources.json')['sources']
    summary=index('sources.csv',lambda r:r['month'])
    contract=load('study/contracts/delay-audit-contract-v1.json')
    check(len(dot)==503 and dot.keys()==bts.keys()==checkref.keys()==set(contract['extensions']['x_units']),'unit universe')
    check(len(manifest)==36 and manifest.keys()==summary.keys()=={k[:7] for k in dot},'window')
    for month,s in summary.items():
        check(s['sha256']==manifest[month]['flights']['sha256'] and s['url']==manifest[month]['flights']['url'],'archive')
        check(int(s['rows'])==sum(int(x['rows']) for x in bts.values() if x['month']==month),'monthly population')
    evidence={}
    for pack in (root/'decisions').glob('*.jsonl'):
        check(digest(pack)==pack.stem,'decision pack digest')
        for line in pack.read_text().splitlines():
            e=json.loads(line)
            k=e['subject']['ref']; policy=e['subject']['grain']['claim_id']
            check((k,policy) not in evidence and e['contract']['content_sha256']==contract['content_sha256'],'claim binding')
            check(e['rows']['dot'][0]['values']==dot[k] and e['source']['sha256']==digest(root/'data/table7a.csv'),'operands')
            evidence[k,policy]=e['verdict']
    check(len(evidence)==1509,'decision count')
    report=[]
    for k,r in sorted(dot.items()):
        s=int(r['scheduled'])
        late=s-sum(int(r[x]) for x in ['on_time','cancelled','diverted'])
        vals=[int(r[x]) for x in causes]
        pct=[Q(r[x+'_pct'])*s/100 for x in causes]
        check(min(vals+pct+[late])>=0 and s>0,'nonnegative inputs')
        b=bts[k]
        check(all(int(b[n])==int(r[n]) for n in ('cancelled','diverted')), 'outcome alignment')
        zeros=int(b['late_five_zero'])
        check(unit(k[:7],checkref[k]['carrier'])==k and checkref[k]['carrier']==codes[b['carrier']],'carrier alignment')
        check(int(b['late_arrivals'])==sum(int(b[n]) for n in ('late_missing_any_cause','late_negative_cause','late_cause_conserving','late_cause_nonconserving')),'cause partition')
        check(zeros==int(b['late_five_zero_code_9'])==int(b['late_cause_nonconserving']),'zero pattern')
        result=dict(unit=k,code=b['carrier'],scheduled=s,bts_rows=int(b['rows']),late=late,bts_late=int(b['late_arrivals']),cause_sum=sum(vals),gap=late-sum(vals),zeros=zeros,missing=int(b['late_missing_any_cause']),zero_minutes=int(Q(b['five_zero_arrival_delay_minutes'])))
        for p,(centers,delta) in zip(labels,[(vals,Q(1,2)),(vals,1),(pct,Q(s,20000))],strict=True):
            answer='SAT' if fits(centers,delta,late) else 'UNSAT'
            check(answer==evidence[k,p]==checkref[k][p],k+p)
            result[p]=answer
        result['excess_over_pct_max']=str(late-sum(pct)-Q(5*s,20000))
        result['counts_net_zeros']='SAT' if fits(vals,Q(1,2),late-zeros) else 'UNSAT'
        report.append(result)
    totals={key:sum(r[key] for r in report) for key in ('scheduled','bts_rows','late','bts_late','cause_sum','zeros','missing','zero_minutes')}
    excluded={p:sum(r[p]=='UNSAT' for r in report) for p in labels+['counts_net_zeros']}
    out=io.StringIO(newline='')
    writer=csv.DictWriter(out,fieldnames=report[0])
    writer.writeheader()
    writer.writerows(report)
    check(out.getvalue().encode()==(root/'data/comparisons.csv').read_bytes(),'comparison table')
    check(list(excluded.values())==[10,10,1,1],'headline counts')
    check(sum(r['gap']==0 for r in report)==288,'exact total')
    check({(x['unit'],x['claim']) for x in load('challenges.json') if x['finding']=='rule-holds'}=={k for k,v in evidence.items() if v=='UNSAT'},'challenge coverage')
    audit=load('run.json')
    check(audit['contract_content_sha256']==contract['content_sha256'] and audit['study_manifest_sha256']==digest(root/'STUDY.sha256'),'summary pins')
    check({f.stem for f in (root/'decisions').glob('*.jsonl')}=={x['sha256'] for x in audit['packs']},'pack list')
    check([r['unit'] for r in report if r['scheduled']!=r['bts_rows'] or r['late']!=r['bts_late']]==['2024-04-delta-air-lines'],'archive differences')
    check([r['unit'] for r in report if r['counts_net_zeros']=='UNSAT']==['2025-11-jetblue-airways'],'adjusted target')
    check(sum(int(b['late_code_9']) for b in bts.values())==180 and sum(int(b['ambiguous_outcome']) for b in bts.values())==1,'status totals')
    check(totals==dict(scheduled=21136906,bts_rows=21136886,late=4488582,bts_late=4488576,cause_sum=4488352,zeros=179,missing=4,zero_minutes=37375),'study totals')
    for wn,expected in [(True,(268927,165)),(False,(862818,0))]:
        window=[r for r in report if r['unit'][:7]>='2026-03' and (r['code']=='WN')==wn]
        check(tuple(sum(r[k] for r in window) for k in ('bts_late','zeros'))==expected,'March–October analysis')
    check(all(r['code']=='WN' for r in report if r['zeros']) and all(r['code']=='F9' for r in report if r['missing']),'cause patterns')
    check(all(Q(r['excess_over_pct_max'])==Q(5317,1250) for r in report if r['percentages']=='UNSAT'),'percentage margin')
    print(totals,excluded)
    print('503 paired units, 1509 matching decisions. This checks derived data, not raw extraction or provenance.')
    return report
if __name__=='__main__':
    report=verify()
    if len(sys.argv)==2:
        with open(sys.argv[1],'x',newline='') as f:
            w=csv.DictWriter(f,fieldnames=report[0]);w.writeheader();w.writerows(report)
