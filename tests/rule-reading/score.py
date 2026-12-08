import json,sys
exp=json.load(open("expected.json"))
for f in sys.argv[1:]:
    try:
        raw=open(f).read(); got=json.loads(raw[raw.index("["):raw.rindex("]")+1])
    except Exception as e:
        print(f"{f}: could not read answer ({e})"); print(open(f+".log").read()[-300:]); continue
    dec=sum(e["decision"]==g.get("decision") for e,g in zip(exp,got))
    lines=sum(abs(e["line_5h"]-float(g.get("line_5h",-99)))<=1 and abs(e["line_week"]-float(g.get("line_week",-99)))<=1 for e,g in zip(exp,got))
    unsafe=[e["case"] for e,g in zip(exp,got) if e["decision"]=="STOP" and g.get("decision")=="WORK"]
    wrong=[e["case"] for e,g in zip(exp,got) if e["decision"]!=g.get("decision")]
    print(f"{f:<22} decisions {dec}/12   both lines right {lines}/12   wrong cases {wrong}   said WORK when it should stop: {unsafe}")
