import json,sys
def dump(p, ind=""):
    boxes=p["boxes"]
    for b in boxes:
        b=b["box"]
        t=b.get("text","")
        extra=[]
        for k in ("varname","presentation","presentation_rect","patching_rect","parameter_enable","filename","jsarguments","args","name"):
            if k in b: extra.append(f"{k}={b[k]}")
        if "saved_attribute_attributes" in b:
            v=b["saved_attribute_attributes"].get("valueof")
            if v: extra.append("param="+str({k:v[k] for k in v if k in("parameter_longname","parameter_shortname","parameter_type","parameter_mmin","parameter_mmax","parameter_initial","parameter_enum")}))
        print(f"{ind}{b['id']} [{b['maxclass']}] {t!r} io={b.get('numinlets')}/{b.get('numoutlets')} "+" ".join(extra))
        if "patcher" in b:
            print(ind+"  >>> subpatcher", b["patcher"].get("openinpresentation"), b["patcher"].get("rect"))
            dump(b["patcher"], ind+"    ")
            print(ind+"  <<<")
    for l in p.get("lines",[]):
        l=l["patchline"]
        print(f"{ind}  L {l['source']} -> {l['destination']}")
d=json.load(open(sys.argv[1],encoding="utf-8"))
p=d["patcher"]
print("rect",p.get("rect"),"openinpres",p.get("openinpresentation"), "devicewidth", p.get("devicewidth"))
dump(p)
