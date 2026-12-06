import json,sys
rd=sys.argv[1]
T={}
Z={}
for l in open(rd+'/winner/events.jsonl'.replace('//','/')) if False else open(rd+'/events.jsonl'):
    e=json.loads(l)
    if e.get('event')=='tick':
        p=json.loads(e['raw']); T[p['tick']]={x['teamName']:x for x in p['leaderboard']}
    if e.get('event')=='zone-stats':
        Z=e.get('parsed') or json.loads(e['raw'])
print(max(T), len(T))
print(json.dumps(Z)[:1500])
