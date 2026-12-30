import sys,json
for f in sys.argv[1:]:
    t=open(f,encoding='utf8',errors='replace').read()
    try: j=json.loads(t[:t.rindex('}')+1])
    except Exception: print(f,'FAILED',t[-700:]);continue
    print(j['mode'],j['veh'],j['side'],j['circuit'],j['t']+'s',j['res'][:150].replace('| MAIN LAGI | Tukar mod atau kenderaan',''),'| hits',j['hits'],j['avg'],'stop',j['longestStop'],'off',j['off'],'nan',j['nan'],'resets',j['resets'],'stuckTr',j['stuckTraffic']);print('    '+' / '.join(l.split('  Kereta')[0].split('  Kenderaan')[0] for l in j['log'][:10])); e=t[t.rindex('}')+1:].strip(); e and print('   ERR',e[:300])
