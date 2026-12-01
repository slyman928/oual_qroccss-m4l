import sys, json, re, collections
sys.path.insert(0, 'tools')
import amxd
files, hdr = amxd.read(sys.argv[1])
print('header', hdr, 'files', [(k, len(v)) for k, v in files.items()])
errs = []
sends = collections.Counter(); recvs = collections.Counter(); names = collections.Counter()
def check(p, where):
    ids = [b['box']['id'] for b in p['boxes']]
    dup = [i for i, c in collections.Counter(ids).items() if c > 1]
    if dup: errs.append((where, 'dup ids', dup))
    bx = {b['box']['id']: b['box'] for b in p['boxes']}
    for l in p['lines']:
        l = l['patchline']; (a, ao), (b, bi) = l['source'], l['destination']
        if a not in bx or b not in bx: errs.append((where, 'dangling', l)); continue
        if ao >= bx[a].get('numoutlets', 0): errs.append((where, 'outlet', bx[a].get('text', bx[a]['maxclass']), ao, bx[a].get('numoutlets')))
        if bi >= bx[b].get('numinlets', 0): errs.append((where, 'inlet', bx[b].get('text', bx[b]['maxclass']), bi, bx[b].get('numinlets')))
    for b in bx.values():
        t = b.get('text', '')
        m = re.match(r'^(s|send|r|receive) (\S+)', t) if b['maxclass'] == 'newobj' else None
        if m:
            (sends if m.group(1) in ('s', 'send') else recvs)[m.group(2)] += 1
        if b['maxclass'] in ('newobj', 'message') and re.search(r'(?<!-)\b(to_voice_ui|selected_index|voice_msg|to_panel|to_waveform|envelope_pos|snd_oual)\b', t) and '---' not in t:
            errs.append((where, 'unprefixed', t))
        v = b.get('saved_attribute_attributes', {}).get('valueof', {})
        if (b.get('parameter_enable') == 1 or b.get('saved_object_attributes', {}).get('parameter_enable') == 1):
            if 'parameter_longname' not in v: errs.append((where, 'param without name', b['id'], b['maxclass']))
            else: names[v['parameter_longname']] += 1
        if 'patcher' in b: check(b['patcher'], where + '/' + b['id'] + '(' + (b.get('text') or b.get('varname') or b['maxclass']) + ')')
for name, data in files.items():
    if name.endswith('.amxd') or name.endswith('.maxpat'):
        check(json.loads(data.rstrip(b'\0'))['patcher'], name)
print('errors:', len(errs))
for e in errs[:60]: print(' ', e)
print('dup param names:', [n for n, c in names.items() if c > 1])
print('sends without receive:', sorted(set(sends) - set(recvs)))
print('receives without send:', sorted(set(recvs) - set(sends)))
