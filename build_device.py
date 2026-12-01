"""
Builds oual_qroccss.amxd (Max for Live instrument) from Philip Meyer's
oual_qroccss Max patch (MIT licence, github.com/pdmeyer/philip-meyer-max-tutorials).

The original files under original/ are never modified. Run:
    python build_device.py
Output: oual_qroccss.amxd (frozen: JS files + poly~ voice are bundled inside).
"""
import copy, json, os, re, struct, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'tools'))
from maxpat import Pat, walk

SRC = os.path.join(HERE, 'original', 'oual_qroccss')
OUT = os.path.join(HERE, 'oual_qroccss.amxd')
DEVNAME = 'oual_qroccss.amxd'


def load(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


main = load(os.path.join(SRC, 'patchers', 'oual_qroccss.maxpat'))
voice_src = load(os.path.join(SRC, 'patchers', 'oual_voice_ui.maxpat'))
poly = load(os.path.join(SRC, 'patchers', 'oual_playback_poly.maxpat'))

LETTERS = 'qwertyuiop'
# default oval positions (from the original coll view_default)
DEFPOS = {1: (0.1, 0.25), 2: (0.3, 0.25), 3: (0.5, 0.25), 4: (0.7, 0.25), 5: (0.9, 0.25),
          6: (0.1, 0.75), 7: (0.3, 0.75), 8: (0.5, 0.75), 9: (0.7, 0.75), 10: (0.9, 0.75)}
BASE_NOTE = 36  # C1 in Live's note naming -> voice 1 (q)

# ------------------------------------------------------------------ helpers
UNIQUE = ['to_voice_ui', 'selected_index', 'voice_msg', 'to_panel', 'to_waveform', 'click',
          'envelope_pos', 'colors', 'view_default']
_ren = re.compile(r'^(s|r|send|receive|coll|buffer~|poke~|peek~)(\s+)(' + '|'.join(UNIQUE) + r')(?=\s|$)')


def make_unique(pj):
    """Prefix device-global names with --- so several devices don't cross-talk."""
    def fn(b, path):
        if b.get('maxclass') == 'newobj' and 'text' in b:
            t = _ren.sub(lambda m: m.group(1) + m.group(2) + '---' + m.group(3), b['text'])
            if t.startswith('r ---to_waveform'):
                t = 'r ---to_sel'
            b['text'] = t
    walk(pj, fn)


def param(box, longname, shortname=None, **extra):
    v = box.setdefault('saved_attribute_attributes', {}).setdefault('valueof', {})
    v['parameter_longname'] = longname
    v['parameter_shortname'] = shortname or longname
    v.update(extra)
    box['parameter_enable'] = 1


def pattr_param(box, longname, initial):
    """Turn a pattr into a hidden, stored-only Live parameter (blob)."""
    box['saved_attribute_attributes'] = {'valueof': {
        'parameter_initial': initial, 'parameter_initial_enable': 1, 'parameter_invisible': 1,
        'parameter_longname': longname, 'parameter_modmode': 0, 'parameter_shortname': longname,
        'parameter_type': 3}}
    soa = box.setdefault('saved_object_attributes', {})
    soa.update({'initial': initial, 'parameter_enable': 1, 'parameter_mappable': 0})


def live_drop(P, rect, prect, longname, front=True):
    kw = dict(bordercolor=[0.3, 0.3, 0.3, 0.0], focusbordercolor=[1.0, 0.71, 0.2, 1.0],
              textcolor=[0.0, 0.0, 0.0, 0.0], decodemode=0, ignoreclick=1, legend='Drop Audio File Here',
              parameter_enable=1,
              saved_attribute_attributes={'bordercolor': {'expression': ''}, 'focusbordercolor': {'expression': ''},
                                          'textcolor': {'expression': ''},
                                          'valueof': {'parameter_invisible': 1, 'parameter_longname': longname,
                                                      'parameter_modmode': 0, 'parameter_shortname': longname,
                                                      'parameter_type': 4}})
    return P.ui('live.drop', 1, 2, ['', ''], rect, prect, front=front, **kw)


# ======================================================== playback (poly~ voice)
PB = Pat(poly['patcher'])
make_unique(poly['patcher'])
# groove~ buffer switch: documented message is "set"
PB.b('obj-38')['text'] = 'set $1'
PB.b('obj-53')['text'] = 'groove~ ---oval_1 @loop 1'
# velocity (MIDI mode) + retrigger: extend the reject outlet of the big route
rv = PB.obj('route vel retrig', 1, 3)
PB.link('obj-9', 10, rv, 0)
velm = PB.msg('$1 10')
vline = PB.obj('line~', 2, 2, ['signal', 'bang'])
vinit = PB.obj('loadmess 1.', 1, 1)
vmul = PB.obj('*~', 2, 1, ['signal'])
PB.chain(rv, velm, vline)
PB.link(vinit, 0, vline, 0)
PB.link(vline, 0, vmul, 1)
# insert the velocity gain after the envelope multiply (obj-74 -> obj-15/obj-20)
PB.unlink('obj-74', 0, 'obj-15', 0)
PB.unlink('obj-74', 0, 'obj-20', 0)
PB.link('obj-74', 0, vmul, 0)
PB.link(vmul, 0, 'obj-15', 0)
PB.link(vmul, 0, 'obj-20', 0)
startloop = PB.msg('startloop')
PB.link(rv, 1, startloop, 0)
PB.link(startloop, 0, 'obj-53', 0)
# mute the poly voice 30 ms after it is switched off, so the 10 ms fade-out can play
PB.unlink('obj-33', 0, 'obj-35', 0)
msel = PB.obj('sel 1', 2, 2, ['bang', ''])
mdel = PB.obj('del 30', 2, 1, ['bang'])
mute1 = PB.msg('mute 1')
unm = PB.obj('t b b', 1, 2, ['bang', 'bang'])
stopm = PB.msg('stop')
mute0 = PB.msg('mute 0')
PB.link('obj-33', 0, msel, 0)
PB.chain(msel, mdel, mute1)
PB.link(mute1, 0, 'obj-32', 0)
PB.link(msel, 1, unm, 0)
PB.link(unm, 1, stopm, 0)
PB.link(stopm, 0, mdel, 0)
PB.link(unm, 0, mute0, 0)
PB.link(mute0, 0, 'obj-32', 0)

# ======================================================== voice UI (one embedded copy per voice)
CTRLS = [('obj-1', 'srr', 'SRR'), ('obj-2', 'drive', 'Drive'), ('obj-3', 'am', 'AM'),
         ('obj-4', 'crush', 'Crush'), ('obj-5', 'rand_pos', 'Rand Pos'), ('obj-6', 'transpose', 'Transpose'),
         ('obj-45', 'rate', 'Env Rate')]


def make_voice(N):
    v = copy.deepcopy(voice_src['patcher'])
    make_unique(v)
    V = Pat(v)
    buf = '---oval_%d' % N

    # Live parameter names, unique per voice
    for oid, key, nice in CTRLS:
        b = V.b(oid)
        param(b, '%s %d' % (nice, N), nice)
        if key in ('drive', 'am', 'crush'):
            b['saved_attribute_attributes']['valueof']['parameter_exponent'] = 2.0

    # ---- sound: fixed per-voice buffer instead of the polybuffer folder
    s = V.b('obj-9')
    for k in ('saved_object_attributes', 'varname'):
        s.pop(k, None)
    s.update(maxclass='message', text=buf, numinlets=2, numoutlets=1, outlettype=[''])
    V.unlink('obj-10', 0, 'obj-9', 0)
    V.b('obj-29')['text'] = buf
    bufobj = V.obj('buffer~ ' + buf, 1, 2, ['float', 'bang'])

    # hidden live.drop = per-voice sample reference stored with the Live set
    ld = live_drop(V, [20, 900, 120, 30], None, 'Sample %d' % N, front=False)
    ldroute = V.obj('route none', 2, 2)
    ldsym = V.obj('t s', 1, 1)
    repl = V.obj('prepend replace', 1, 1)
    V.link(ld, 0, ldroute, 0)
    V.link(ldroute, 1, ldsym, 0)
    V.chain(ldsym, repl, bufobj)

    # ---- start/end: wait for the buffer length, then re-send the stored loop
    V.b('obj-25')['text'] = 't b f'
    V.unlink('obj-25', 0, 'obj-16', 1)
    V.unlink('obj-25', 0, 'obj-34', 1)
    V.unlink('obj-25', 1, 'obj-16', 0)
    V.link('obj-25', 1, 'obj-16', 1)
    V.link('obj-25', 1, 'obj-34', 1)
    V.link('obj-25', 0, 'obj-26', 0)
    # don't divide by an empty buffer's zero length
    gz = V.obj('gate 1 0', 2, 1)
    gzc = V.obj('> 0.', 2, 1)
    V.link('obj-25', 1, gzc, 0)
    V.link(gzc, 0, gz, 0)
    V.unlink('obj-16', 0, 'obj-26', 0)
    V.unlink('obj-16', 0, 'obj-46', 1)
    V.link('obj-16', 0, gz, 1)
    V.link(gz, 0, 'obj-26', 0)
    V.link(gz, 0, 'obj-46', 1)

    # ---- persistence: loop, position and envelope become hidden Live parameters
    pattr_param(V.b('obj-26'), 'Loop %d' % N, [0.0, 0.2])
    x, y = DEFPOS[N]
    pattr_param(V.b('obj-22'), 'Pos %d' % N, [x, y])
    V.unlink('obj-46', 1, 'obj-22', 0)  # coll defaults no longer overwrite the stored position
    # panel dict should also update when the position changes (keeps two LCDs in sync)
    pd = Pat(V.b('obj-46')['patcher'])
    pd.b('obj-7')['text'] = pd.b('obj-7')['text'].replace('@triggers 2 3', '@triggers 0 2 3')
    # function initialised from its saved points, not a loadbang that would beat the restore
    V.remove('obj-43', 'obj-41')

    # ---- everything that only matters for the selected voice goes through a gate
    G = V.obj('gate 1 0', 2, 1)
    tosel = V.b('obj-249')
    tosel['text'] = 's ---to_sel'
    V.unlink('obj-31', 0, 'obj-249', 0)
    V.unlink('obj-32', 0, 'obj-249', 0)
    V.link('obj-31', 0, G, 1)
    V.link('obj-32', 0, G, 1)
    V.link(G, 0, 'obj-249', 0)

    rsel = V.obj('r ---selected_index', 0, 1)
    eq = V.obj('== %d' % N, 2, 1)
    teq = V.obj('t i i', 1, 2, ['int', 'int'])
    sel1 = V.obj('sel 1', 2, 2, ['bang', ''])
    V.chain(rsel, eq, teq)
    V.link(teq, 1, G, 0)
    V.link(teq, 0, sel1, 0)

    hf = V.obj('i', 2, 1, ['int'])
    hfp = V.obj('prepend hasfile', 1, 1)
    V.chain(hf, hfp)
    V.link(hfp, 0, G, 1)
    namem = V.msg('name ' + buf)
    V.link(namem, 0, G, 1)

    # control forwarding (voice -> popout mirror)
    for oid, key, nice in CTRLS:
        p = V.obj('prepend ' + key, 1, 1)
        V.link(oid, 0, p, 0)
        V.link(p, 0, G, 1)

    # ---- envelope: dump / store / restore machinery
    fn = 'obj-12'
    gd = V.obj('gate 2', 2, 2)            # 1 = also send to mirror, 2 = store only
    V.link(fn, 2, gd, 1)
    envpt = V.obj('prepend envpt', 1, 1)
    V.link(gd, 0, envpt, 0)
    V.link(envpt, 0, G, 1)
    norm = V.obj('append 0.', 1, 1)
    norm3 = V.obj('zl.slice 3', 2, 2)
    zg = V.obj('zl.group 4096', 2, 2)
    V.link(gd, 0, norm, 0)
    V.link(gd, 1, norm, 0)
    V.chain(norm, norm3, zg)
    store = V.obj('t 1 l 0', 1, 3, ['int', '', 'int'])
    eg = V.obj('gate 1 1', 2, 1)
    es = V.obj('pattr envstore @invisible 1', 1, 3, ['', '', ''])
    pattr_param(V.b(es), 'Env %d' % N, [0.0, 1.0, 0.0, 1.0, 1.0, 0.0])
    V.link(zg, 0, store, 0)
    V.link(store, 2, eg, 0)
    V.link(store, 1, es, 0)
    V.link(store, 0, eg, 0)
    V.link(es, 0, eg, 1)
    rst = V.obj('t b l b', 1, 3, ['bang', '', 'bang'])
    clr = V.msg('clear')
    it3 = V.obj('zl.iter 3', 2, 2)
    xyc = V.obj('prepend xyc', 1, 1)
    V.link(eg, 0, rst, 0)
    V.link(rst, 2, clr, 0)
    V.link(clr, 0, fn, 0)
    V.link(rst, 1, it3, 0)
    V.chain(it3, xyc)
    V.link(xyc, 0, fn, 0)
    V.link(rst, 0, fn, 0)

    envclear_m = V.msg('envclear')
    V.link(envclear_m, 0, G, 1)
    zlclear = V.msg('zlclear')
    V.link(zlclear, 0, zg, 0)
    one = V.msg('1')
    V.link(one, 0, gd, 0)
    two = V.msg('2')
    V.link(two, 0, gd, 0)
    dump = V.msg('dump')
    V.link(dump, 0, fn, 0)
    # A: edited with the mouse in this voice -> mirror + store
    seqA = V.seq([(envclear_m, 0), (zlclear, 0), (one, 0), (dump, 0), (zg, 0)])
    V.link(fn, 3, seqA, 0)
    # C: became selected -> mirror only (zl.group is cleared before every dump)
    seqC = V.seq([(envclear_m, 0), (zlclear, 0), (one, 0), (dump, 0)])

    # ---- report when this voice becomes selected
    ctrl_bangs = [(oid, 0) for oid, _, _ in CTRLS]
    report = V.seq([(namem, 0), (hf, 0), ('obj-26', 0)] + ctrl_bangs + [(seqC, 0)])
    V.link(sel1, 0, report, 0)

    # ---- buffer finished loading
    hf1 = V.msg('1')
    V.link(hf1, 0, hf, 1)
    loaded = V.seq([(hf1, 0), ('obj-9', 0), (hf, 0)])
    V.link(bufobj, 1, loaded, 0)

    # ---- new messages from the main patcher
    rx = V.obj('route note path ctl envclear envpt envdone vel', 1, 8)
    V.link('obj-10', 6, rx, 0)
    # note <0..1>: MIDI mode gate for playback + LCD, dial "active" untouched
    nt = V.obj('t f f', 1, 2, ['float', 'float'])
    ntv = V.obj('sel 0.', 2, 2, ['bang', ''])
    pvel = V.obj('prepend vel', 1, 1)
    ngt = V.obj('> 0.', 2, 1)
    nt2 = V.obj('t i i', 1, 2, ['int', 'int'])
    nsel = V.obj('sel 1', 2, 2, ['bang', ''])
    retrig = V.msg('retrig')
    V.link(rx, 0, nt, 0)
    V.link(nt, 1, ntv, 0)
    V.link(ntv, 1, pvel, 0)
    V.link(pvel, 0, 'obj-55', 0)
    V.link(nt, 0, ngt, 0)
    V.link(ngt, 0, nt2, 0)
    V.link(nt2, 1, nsel, 0)
    V.link(nsel, 0, retrig, 0)
    V.link(retrig, 0, 'obj-55', 0)
    V.link(nt2, 0, 'obj-40', 0)
    V.link(nt2, 0, 'obj-46', 2)
    # path <file>: store in the hidden live.drop, then load
    pth = V.obj('t b s', 1, 2, ['bang', ''])
    pset = V.obj('prepend set', 1, 1)
    V.link(rx, 1, pth, 0)
    V.link(pth, 1, pset, 0)
    V.link(pset, 0, ld, 0)
    V.link(pth, 0, ld, 0)
    # ctl <name> <value> from the popout mirror
    rc = V.obj('route ' + ' '.join(k for _, k, _ in CTRLS), 1, len(CTRLS) + 1)
    V.link(rx, 2, rc, 0)
    for k, (oid, _, _) in enumerate(CTRLS):
        V.link(rc, k, oid, 0)
    # envelope edits from the mirror
    clr2 = V.msg('clear')
    V.link(rx, 3, clr2, 0)
    V.link(clr2, 0, fn, 0)
    n2 = V.obj('append 0.', 1, 1)
    n3 = V.obj('zl.slice 3', 2, 2)
    xyc2 = V.obj('prepend xyc', 1, 1)
    V.link(rx, 4, n2, 0)
    V.chain(n2, n3, xyc2)
    V.link(xyc2, 0, fn, 0)
    seqB = V.seq([(fn, 0), (zlclear, 0), (two, 0), (dump, 0), (zg, 0)])
    V.link(rx, 5, seqB, 0)
    pvel2 = V.obj('prepend vel', 1, 1)
    V.link(rx, 6, pvel2, 0)
    V.link(pvel2, 0, 'obj-55', 0)

    # ---- dials stay active in MIDI mode
    V.unlink('obj-10', 4, 'obj-42', 0)
    ac = V.obj('pak 0 0', 2, 1)
    acx = V.obj('expr $i1 || $i2', 2, 1)
    rmm = V.obj('r ---midimode', 0, 1)
    V.link('obj-10', 4, ac, 0)
    V.link(rmm, 0, ac, 1)
    V.chain(ac, acx, 'obj-42')

    # ---- device loaded: push position + sound to the engine
    ltd = V.obj('live.thisdevice', 1, 3, ['bang', 'int', 'int'])
    V.link(ltd, 0, 'obj-53', 0)
    return v


# ======================================================== mirror of the voice controls (popout)
def make_mirror():
    v = copy.deepcopy(voice_src['patcher'])
    make_unique(v)
    V = Pat(v)
    keep = {o for o, _, _ in CTRLS} | {'obj-12', 'obj-70', 'obj-92', 'obj-87', 'obj-86', 'obj-84'}
    V.remove(*[i for i in V.boxes() if i not in keep])
    for oid, key, nice in CTRLS:
        b = V.b(oid)
        b['parameter_enable'] = 0
        b['varname'] = 'm_' + key
        b['saved_attribute_attributes']['valueof'].pop('parameter_longname', None)
        b['saved_attribute_attributes']['valueof'].pop('parameter_shortname', None)
        if key in ('drive', 'am', 'crush'):
            b['saved_attribute_attributes']['valueof']['parameter_exponent'] = 2.0
    V.b('obj-12').pop('varname', None)
    inl = V.obj('inlet', 0, 1, rect=[20, 10, 30, 30], maxclass='inlet')
    rt = V.obj('route tab', 2, 2)
    V.link(inl, 0, rt, 0)
    V.link(rt, 0, 'obj-84', 0)

    pp = V.obj('prepend 1', 1, 1)
    snd = V.obj('s ---to_voice_ui', 1, 0)
    V.link(pp, 0, snd, 0)
    rsel = V.obj('r ---selected_index', 0, 1)
    setm = V.msg('set $1')
    V.chain(rsel, setm, pp)
    V.link(rsel, 0, 'obj-92', 0)
    for oid, key, nice in CTRLS:
        p = V.obj('prepend ctl ' + key, 1, 1)
        V.link(oid, 0, p, 0)
        V.link(p, 0, pp, 0)
    fn = 'obj-12'
    envclear_m = V.msg('envclear')
    envdone_m = V.msg('envdone')
    dump = V.msg('dump')
    V.link(envclear_m, 0, pp, 0)
    V.link(envdone_m, 0, pp, 0)
    V.link(dump, 0, fn, 0)
    s = V.seq([(envclear_m, 0), (dump, 0), (envdone_m, 0)])
    V.link(fn, 3, s, 0)
    ep = V.obj('prepend envpt', 1, 1)
    V.link(fn, 2, ep, 0)
    V.link(ep, 0, pp, 0)

    rts = V.obj('r ---to_sel', 0, 1)
    ro = V.obj('route ' + ' '.join(k for _, k, _ in CTRLS) + ' envclear envpt', 1, len(CTRLS) + 3)
    V.link(rts, 0, ro, 0)
    for k, (oid, _, _) in enumerate(CTRLS):
        m = V.msg('set $1')
        V.link(ro, k, m, 0)
        V.link(m, 0, oid, 0)
    clr = V.msg('clear')
    V.link(ro, len(CTRLS), clr, 0)
    V.link(clr, 0, fn, 0)
    n2 = V.obj('append 0.', 1, 1)
    n3 = V.obj('zl.slice 3', 2, 2)
    xyc = V.obj('prepend xyc', 1, 1)
    V.link(ro, len(CTRLS) + 1, n2, 0)
    V.chain(n2, n3, xyc)
    V.link(xyc, 0, fn, 0)
    return v


# ======================================================== main patcher
M = Pat(main['patcher'])
make_unique(main['patcher'])

# --- remove stand-alone-only parts: audio on/off, dac~, audio status, folder loading, p selected
M.remove('obj-109', 'obj-128', 'obj-43', 'obj-42', 'obj-39',
         'obj-46', 'obj-106', 'obj-116', 'obj-119', 'obj-123', 'obj-121', 'obj-122', 'obj-124',
         'obj-117', 'obj-118', 'obj-105', 'obj-10', 'obj-34', 'obj-12', 'obj-131', 'obj-135', 'obj-130')
M.link('obj-127', 0, 'obj-6', 0)            # animation clock always on

# --- output: mc.dac~ -> mc.unpack~ -> plugout~
dac = M.b('obj-132')
dac.update(text='mc.unpack~ 2', numinlets=1, numoutlets=2, outlettype=['signal', 'signal'])
plug = M.obj('plugout~ 1 2', 2, 2, ['signal', 'signal'])
M.link('obj-132', 0, plug, 0)
M.link('obj-132', 1, plug, 1)

# --- presets are stored in the Live set
ps = M.b('obj-220')
ps['text'] = 'pattrstorage oual_qroccss'
ps['saved_attribute_attributes'] = {'valueof': {
    'parameter_initial': [{'pattrstorage': {'name': 'oual_qroccss', 'slots': {}}}],
    'parameter_invisible': 1, 'parameter_longname': 'Presets', 'parameter_shortname': 'Presets',
    'parameter_type': 3}}
ps['saved_object_attributes'] = {'client_rect': [534, 93, 1374, 858], 'parameter_enable': 1,
                                 'parameter_mappable': 0, 'paraminitmode': 1, 'storage_rect': [583, 69, 1034, 197]}

# --- p key: no auto "voice 1 on" at load; in MIDI mode keys only select
K = M.sub('obj-171')
K.remove('obj-1', 'obj-5', 'obj-3')
K.unlink('obj-80', 0, 'obj-109', 0)
ks0 = K.obj('sel 0', 2, 2, ['bang', ''])
# [key] sees every keystroke Live gets, focused or not. q-p only toggle in Toggle
# mode AND while the Window popout is the frontmost window (---winactive, from
# [active] inside p window). MIDI mode: keys never do anything, since Live's
# computer MIDI keyboard uses the same keys.
kg = K.obj('gate 1 0', 2, 1)
kmm = K.obj('r ---midimode', 0, 1)
kwa = K.obj('r ---winactive', 0, 1)
kpk = K.obj('pak 0 0', 2, 1)
kp1 = K.obj('expr ($i1 == 0) && $i2', 2, 1)
K.link('obj-80', 0, ks0, 0)
K.link(ks0, 1, kg, 1)
K.link(kmm, 0, kpk, 0)
K.link(kwa, 0, kpk, 1)
K.chain(kpk, kp1)
K.link(kp1, 0, kg, 0)
K.link(kg, 0, 'obj-109', 0)

# --- p overlay: in MIDI mode a click only selects
O = M.sub('obj-100')
O.remove('obj-70')
opk = O.obj('pak 0 0', 2, 1)
oex = O.obj('expr (($i1 != 0) || ($i2 != 0)) + 1', 2, 1)
omm = O.obj('r ---midimode', 0, 1)
O.link('obj-58', 0, opk, 0)
O.link(omm, 0, opk, 1)
O.chain(opk, oex)
O.link(oex, 0, 'obj-69', 0)
rov = M.obj('r ---overlay', 0, 1)
M.link(rov, 0, 'obj-100', 0)

# --- p start_end: drop the broken inner show/hide (done at top level below)
SE = M.sub('obj-94')
SE.remove('obj-278', 'obj-279')

# --- p waveform_color: in MIDI mode the waveform is always drawn "active"
WC = M.sub('obj-82')
WC.unlink('obj-48', 0, 'obj-64', 0)
wpk = WC.obj('pak 0. 0', 2, 1)
wex = WC.obj('expr ($f1 != 0) || ($i2 != 0)', 2, 1)
wmm = WC.obj('r ---midimode', 0, 1)
WC.link('obj-48', 0, wpk, 0)
WC.link(wmm, 0, wpk, 1)
WC.chain(wpk, wex, 'obj-64')
WC.b('obj-64')['text'] = 'sel 0 1'
wfc = M.obj('s ---wfcolor', 1, 0)
M.link('obj-82', 0, wfc, 0)

# --- toggles: names, layout, MIDI-mode gate, remembered state
TOG = {}
for b in list(M.boxes().values()):
    m = re.match(r'state\[(\d+)\]$', b.get('varname', ''))
    if m:
        TOG[int(m.group(1))] = b['id']
for n, oid in TOG.items():
    b = M.b(oid)
    param(b, 'Voice %d' % n, LETTERS[n - 1])
    b['saved_attribute_attributes']['valueof']['parameter_enum'] = ['off', 'on']
    b['presentation_rect'] = [4.0 + (n - 1) * 34.6 + 0.8, 3.0, 33.0, 18.0]
    b['fontsize'] = 10.0
tg = M.obj('gate 1 1', 2, 1)
M.unlink('obj-74', 0, 'obj-188', 0)
M.link('obj-74', 0, tg, 1)
M.link(tg, 0, 'obj-188', 0)
ts = M.obj('coll', 1, 4, ['', '', '', ''],
           coll_data={'count': 10, 'data': [{'key': k, 'value': [0]} for k in range(1, 11)]},
           saved_object_attributes={'embed': 1, 'precision': 6})
M.link('obj-74', 0, ts, 0)

# overlay tab: stays a click catcher, hidden from automation
ov = M.b('obj-53')
param(ov, 'Select', 'Select', parameter_invisible=2)
ov['presentation_rect'] = [4.0, 3.0, 346.0, 18.0]

# --- mode switch
mode = M.ui('live.tab', 1, 3, ['', '', 'float'], [1400, 1300, 100, 20], [356.0, 145.0, 118.0, 18.0],
            num_lines_patching=1, num_lines_presentation=1, fontsize=10.0,
            parameter_enable=1,
            saved_attribute_attributes={'valueof': {'parameter_enum': ['Toggle', 'MIDI'],
                                                    'parameter_longname': 'Mode', 'parameter_shortname': 'Mode',
                                                    'parameter_mmax': 1, 'parameter_type': 2,
                                                    'parameter_unitstyle': 9,
                                                    'parameter_info': 'Toggle: click a letter or press q-p to start/stop its loop. MIDI: notes C1-A1 play the loops; clicking a letter only selects it.'}})
rmodeset = M.obj('r ---modeset', 0, 1)
M.link(rmodeset, 0, mode, 0)
mt = M.obj('t i i i', 1, 3, ['int', 'int', 'int'])
M.link(mode, 0, mt, 0)
smm = M.obj('s ---midimode', 1, 0)
M.link(mt, 2, smm, 0)
# toggle gate: open in Toggle mode
tgc = M.obj('== 0', 2, 1)
M.link(mt, 2, tgc, 0)
M.link(tgc, 0, tg, 0)
# all voices off, then (Toggle mode) restore each letter's own state
mtb = M.obj('t i b', 1, 2, ['int', 'bang'])
M.link(mt, 1, mtb, 0)
uA = M.obj('uzi 10 1', 2, 3, ['bang', 'bang', 'int'])
offm = M.msg('$1 note 0.')
tvu = M.obj('s ---to_voice_ui', 1, 0)
M.link(mtb, 1, uA, 0)
M.link(uA, 2, offm, 0)
M.link(offm, 0, tvu, 0)
ms0 = M.obj('sel 0', 2, 2, ['bang', ''])
uB = M.obj('uzi 10 1', 2, 3, ['bang', 'bang', 'int'])
tB = M.obj('t i i i', 1, 3, ['int', 'int', 'int'])
velm = M.msg('$1 vel 1.')
pkB = M.obj('pack 0 0', 2, 1)
stm = M.msg('$1 state $2')
M.link(mtb, 0, ms0, 0)
M.link(ms0, 0, uB, 0)
M.link(uB, 2, tB, 0)
M.link(tB, 2, velm, 0)
M.link(velm, 0, tvu, 0)
M.link(tB, 1, ts, 0)
M.link(ts, 0, pkB, 1)
M.link(tB, 0, pkB, 0)
M.chain(pkB, stm)
M.link(stm, 0, tvu, 0)
# letters look inactive in MIDI mode
actm = M.msg('active $1')
M.link(tgc, 0, actm, 0)
for n, oid in TOG.items():
    M.link(actm, 0, oid, 0)
stact = M.obj('s ---togactive', 1, 0)
M.link(actm, 0, stact, 0)
smode = M.obj('s ---modeview', 1, 0)
M.link(mode, 0, smode, 0)

# --- MIDI in: C1 (36) .. A1 (45) -> voices 1..10
nin = M.obj('notein', 1, 3, ['int', 'int', 'int'])
npk = M.obj('pack 0 0', 2, 1)
ng = M.obj('gate 1 0', 2, 1)
nup = M.obj('unpack 0 0', 1, 2, ['int', 'int'])
nvel = M.obj('/ 127.', 2, 1)
noff = M.obj('- %d' % (BASE_NOTE - 1), 2, 1)
nif = M.obj('if $i1 >= 1 && $i1 <= 10 then $i1 note $f2', 2, 1)
M.link(nin, 0, npk, 0)
M.link(nin, 1, npk, 1)
M.link(npk, 0, ng, 1)
M.link(mt, 2, ng, 0)
M.chain(ng, nup)
M.link(nup, 1, nvel, 0)
M.link(nvel, 0, nif, 1)
M.link(nup, 0, noff, 0)
M.link(noff, 0, nif, 0)
M.link(nif, 0, tvu, 0)

# --- show only the selected voice's controls
rsi = M.obj('r ---selected_index', 0, 1)
shb = M.obj('t i b', 1, 2, ['int', 'bang'])
shu = M.obj('uzi 10 1', 2, 3, ['bang', 'bang', 'int'])
shh = M.obj('sprintf script hide voice_ui[%d]', 1, 1)
shs = M.obj('sprintf script show voice_ui[%d]', 1, 1)
tp = M.obj('thispatcher', 1, 2, ['', ''], save=['#N', 'thispatcher', ';', '#Q', 'end', ';'])
M.chain(rsi, shb)
M.link(shb, 1, shu, 0)
M.link(shu, 2, shh, 0)
M.link(shh, 0, tp, 0)
M.link(shb, 0, shs, 0)
M.link(shs, 0, tp, 0)
# select voice 1 once the device is up
ltd = M.obj('live.thisdevice', 1, 3, ['bang', 'int', 'int'])
dsel = M.obj('del 200', 2, 1, ['bang'])
one = M.msg('1')
ssi = M.obj('s ---selected_index', 1, 0)
M.chain(ltd, dsel, one, ssi)

# --- tab FX / Envelope
tab = M.b('obj-5')
param(tab, 'Page', 'Page', parameter_invisible=1)
tab['presentation_rect'] = [356.0, 3.0, 177.0, 18.0]
tab['fontsize'] = 10.0
stab = M.obj('s ---tabsel', 1, 0)
M.link('obj-5', 0, stab, 0)
rtab = M.obj('r ---tabset', 0, 1)
M.link(rtab, 0, 'obj-5', 0)

# --- voice bpatchers: embedded copies with their own parameters
VOICES = {}
for b in list(M.boxes().values()):
    m = re.match(r'voice_ui\[(\d+)\]$', b.get('varname', ''))
    if m:
        VOICES[int(m.group(1))] = b['id']
for n, oid in VOICES.items():
    b = M.b(oid)
    b.pop('name', None)
    b['embed'] = 1
    b['patcher'] = make_voice(n)
    b['presentation_rect'] = [356.0, 24.0, 177.0, 111.0]
    b['hidden'] = 0 if n == 1 else 1
main['patcher'].pop('parameter_overrides', None)

# --- LCD
lcd = M.b('obj-14')
lcd['patching_rect'] = [29.0, 263.0, 346.0, 141.0]   # jsui sizes itself from its patching rect
lcd['presentation_rect'] = [4.0, 24.0, 346.0, 141.0]
M.b('obj-35')['presentation_rect'] = [4.0, 24.0, 346.0, 141.0]
lcdinit = M.obj('loadmess max_element_width 204', 1, 1)
M.link(lcdinit, 0, 'obj-14', 0)
spanel = None  # popout LCD listens to ---to_panel / ---click itself

# --- waveform, label, drop zone
wf = M.b('obj-54')
WFR = [539.0, 3.0, 380.0, 138.0]
wf['presentation_rect'] = WFR
wf['buffername'] = ''
M.b('obj-254')['text'] = 'route name start_end hasfile'
M.b('obj-254').update(numoutlets=4, outlettype=['', '', '', ''])
label = M.ui('comment', 1, 0, None, [1400, 1350, 200, 20], [WFR[0], WFR[1] + WFR[3] / 2 - 10, WFR[2], 20.0],
             front=True, text='drag audio file here', textjustification=1, ignoreclick=1, fontsize=11.0,
             textcolor=[0.6, 0.6, 0.6, 1.0])
hsel = M.obj('sel 0 1', 1, 3, ['bang', 'bang', ''])
lon = M.msg('set drag audio file here')
loff = M.msg('set')
M.link('obj-254', 2, hsel, 0)
M.link(hsel, 0, lon, 0)
M.link(hsel, 1, loff, 0)
M.link(lon, 0, label, 0)
M.link(loff, 0, label, 0)
drop = live_drop(M, [1400, 1400, 120, 40], WFR, 'Drop')
M.to_front(drop)
dg = M.obj('gate 1 0', 2, 1)
dltd = M.obj('live.thisdevice', 1, 3, ['bang', 'int', 'int'])
ddel = M.obj('del 1500', 2, 1, ['bang'])
d1 = M.msg('1')
M.chain(dltd, ddel, d1)
M.link(d1, 0, dg, 0)
dnone = M.obj('route none', 2, 2)
dts = M.obj('t b s', 1, 2, ['bang', ''])
dsel = M.obj('i 1', 2, 1, ['int'])
dpk = M.obj('pack 0 s', 2, 1)
dmsg = M.msg('$1 path $2')
M.link(drop, 0, dg, 1)
rdp = M.obj('r ---droppath', 0, 1)
M.link(rdp, 0, dg, 1)
M.chain(dg, dnone)
M.link(dnone, 1, dts, 0)
M.link(dts, 1, dpk, 1)
M.link(dts, 0, dsel, 0)
M.link(rsi, 0, dsel, 1)
M.chain(dsel, dpk, dmsg)
M.link(dmsg, 0, tvu, 0)
# popout waveform selection -> same handler as the device waveform
rws = M.obj('r ---wfsel', 0, 1)
wup = M.obj('unpack 0. 0.', 1, 2, ['float', 'float'])
M.chain(rws, wup)
M.link(wup, 1, 'obj-94', 1)
M.link(wup, 0, 'obj-94', 0)


def guard_waveform(P, ro, setter, wf, outs):
    """Programmatic name/start_end input must not echo back out of waveform~ as if
    the user had edited the selection (the echo would land on the previously
    selected voice). Mute the selection outlets while setting, and re-send the
    stored selection shortly after a buffer change (waveform~ attaches lazily).
    outs: [(wf_outlet, dest, dest_inlet)] existing selection-output links."""
    gates = []
    for wo, d, di in outs:
        P.unlink(wf, wo, d, di)
        g = P.obj('gate 1 1', 2, 1)
        P.link(wf, wo, g, 1)
        P.link(g, 0, d, di)
        gates.append(g)
    tn = P.obj('t 1 l 0', 1, 3, ['int', '', 'int'])
    tse = P.obj('t 1 l 0', 1, 3, ['int', '', 'int'])
    for t in (tn, tse):
        for g in gates:
            P.link(t, 0, g, 0)
            P.link(t, 2, g, 0)
    P.unlink(ro, 0, setter, 0)
    P.link(ro, 0, tn, 0)
    P.link(tn, 1, setter, 0)
    P.unlink(ro, 1, wf, 2)
    P.link(ro, 1, tse, 0)
    P.link(tse, 1, wf, 2)
    reg = P.obj('zl.reg', 2, 2)
    P.link(ro, 1, reg, 1)
    tb = P.obj('t b', 1, 1, ['bang'])
    dl = P.obj('del 50', 2, 1, ['bang'])
    P.link(ro, 0, tb, 0)
    P.chain(tb, dl)
    P.link(dl, 0, reg, 0)
    P.link(reg, 0, tse, 0)


guard_waveform(M, 'obj-254', 'obj-56', 'obj-54', [(2, 'obj-94', 0), (3, 'obj-94', 1)])

# --- right column: presets, gain, window button, credits
M.b('obj-134')['presentation_rect'] = [925.0, 1.0, 60.0, 18.0]
pre = M.b('obj-103')
pre['presentation_rect'] = [925.0, 19.0, 115.0, 62.0]
pre['bubblesize'] = 10
gl = M.ui('live.comment', 1, 0, None, [1400, 1450, 60, 18], [925.0, 99.0, 60.0, 18.0], text='Gain',
          fontsize=12.0, textjustification=0)
M.b('obj-133')['presentation_rect'] = [925.0, 117.0, 115.0, 26.0]
param(M.b('obj-133'), 'Gain', 'Gain')
M.b('obj-133')['varname'] = 'Gain'
winb = M.ui('live.text', 1, 2, ['', ''], [1400, 1480, 60, 18], [478.0, 145.0, 55.0, 18.0],
            text='Window', texton='Window', mode=0, fontsize=10.0, parameter_enable=0)
wtb = M.obj('t b', 1, 1, ['bang'])
wopen = M.msg('open')
pc = M.obj('pcontrol', 1, 1)
M.chain(winb, wtb, wopen, pc)
for oid, r, t in (('obj-136', [539.0, 146.0, 90.0, 18.0], 'oual_qroccss'),
                  ('obj-137', [630.0, 146.0, 150.0, 18.0], 'Original: anonymous, 2007'),
                  ('obj-138', [782.0, 146.0, 160.0, 18.0], 'Update 1: Philip Meyer, 2024')):
    b = M.b(oid)
    b['presentation_rect'] = r
    b['text'] = t
    b['fontsize'] = 10.0
hint = M.ui('live.comment', 1, 0, None, [1400, 1510, 200, 18], [925.0, 146.0, 115.0, 18.0],
            text='MIDI: C1 = q ... A1 = p', fontsize=9.5, textjustification=0,
            textcolor=[0.576, 0.576, 0.576, 1.0],
            saved_attribute_attributes={'textcolor': {'expression': 'themecolor.live_control_text_zombie'}})

# ======================================================== popout window (original layout)
POP = {'fileversion': 1, 'appversion': copy.deepcopy(main['patcher']['appversion']), 'classnamespace': 'box',
       'rect': [100.0, 100.0, 694.0, 560.0], 'openinpresentation': 1, 'toolbarvisible': 0,
       'statusbarvisible': 0, 'enablehscroll': 0, 'enablevscroll': 0, 'integercoordinates': 1,
       'default_fontsize': 12.0, 'boxes': [], 'lines': [], 'title': 'oual_qroccss',
       'saved_attribute_attributes': {'locked_bgcolor': {'expression': 'themecolor.live_surface_bg'}},
       'locked_bgcolor': [0.157, 0.157, 0.157, 1.0]}
Q = Pat(POP)
qin = Q.obj('inlet', 0, 1, maxclass='inlet', rect=[20, 10, 30, 30])
# window setup when the subpatcher loads
qlb = Q.obj('loadbang', 1, 1, ['bang'])
qwin = Q.msg('window flags nogrow, window flags nozoom, window size 100 100 794 660, window title oual_qroccss, window exec')
qtp = Q.obj('thispatcher', 1, 2, ['', ''], save=['#N', 'thispatcher', ';', '#Q', 'end', ';'])
Q.chain(qlb, qwin, qtp)
# 1 while this window is frontmost: enables the q-p hotkeys (see p key)
qact = Q.obj('active', 1, 1, ['int'])
qswa = Q.obj('s ---winactive', 1, 0)
Q.link(qact, 0, qswa, 0)

orig = load(os.path.join(SRC, 'patchers', 'oual_qroccss.maxpat'))['patcher']
OB = {b['box']['id']: b['box'] for b in orig['boxes']}


def clone(oid, **over):
    b = copy.deepcopy(OB[oid])
    Pat._counter += 1
    b['id'] = 'obj-%d' % Pat._counter
    b.update(over)
    POP['boxes'].append({'box': b})
    return b['id']


# overlay (front), toggles
qov = clone('obj-53', parameter_enable=0, varname='p_select')
qov_b = Q.b(qov)
qov_b['saved_attribute_attributes']['valueof'].pop('parameter_longname', None)
qov_b['saved_attribute_attributes']['valueof'].pop('parameter_shortname', None)
qsov = Q.obj('s ---overlay', 1, 0)
Q.link(qov, 1, qsov, 0)
QT = {}
for n in range(1, 11):
    oid = [i for i, b in OB.items() if b.get('varname') == 'state[%d]' % n][0]
    QT[n] = clone(oid, parameter_enable=0, varname='p_state%d' % n)
    vb = Q.b(QT[n])['saved_attribute_attributes']['valueof']
    vb.pop('parameter_longname', None)
    vb.pop('parameter_shortname', None)
# device toggle value -> popout toggle display
for n, oid in TOG.items():
    sm = M.msg('set $1')
    M.link(oid, 0, sm, 0)
    ss = M.obj('s ---tog%d' % n, 1, 0)
    M.link(sm, 0, ss, 0)
    r = Q.obj('r ---tog%d' % n, 0, 1)
    Q.link(r, 0, QT[n], 0)
qact = Q.obj('r ---togactive', 0, 1)
for n in QT:
    Q.link(qact, 0, QT[n], 0)
# selected-letter border (same as p key)
qrs = Q.obj('r ---selected_index', 0, 1)
qtb = Q.obj('t i b', 1, 2, ['int', 'bang'])
qu = Q.obj('uzi 10 1', 2, 3, ['bang', 'bang', 'int'])
qbf = Q.msg('$1 bordercolor live_contrast_frame')
qbk = Q.msg('$1 bordercolor live_key_assignment')
qsp = Q.obj('spray 10 1 1', 1, 10)
Q.chain(qrs, qtb)
Q.link(qtb, 1, qu, 0)
Q.link(qu, 2, qbf, 0)
Q.link(qbf, 0, qsp, 0)
Q.link(qtb, 0, qbk, 0)
Q.link(qbk, 0, qsp, 0)
for n in range(1, 11):
    Q.link(qsp, n - 1, QT[n], 0)

# LCD
qlcd = clone('obj-14')
qpan = clone('obj-35')
qrp = Q.obj('r ---to_panel', 0, 1)
qrc = Q.obj('r ---click', 0, 1)
Q.link(qrp, 0, qlcd, 0)
Q.link(qrc, 0, qlcd, 0)
qlr = Q.obj('route position selected', 1, 3)
qpm = Q.msg('$1 position $2 $3')
qtv = Q.obj('s ---to_voice_ui', 1, 0)
qss = Q.obj('s ---selected_index', 1, 0)
Q.link(qlcd, 0, qlr, 0)
Q.chain(qlr, qpm, qtv)
Q.link(qlr, 1, qss, 0)

# page tab mirror
qtab = clone('obj-5', parameter_enable=0, varname='p_page')
Q.b(qtab)['saved_attribute_attributes']['valueof'].pop('parameter_longname', None)
Q.b(qtab)['saved_attribute_attributes']['valueof'].pop('parameter_shortname', None)
qrt = Q.obj('r ---tabsel', 0, 1)
qtset = Q.msg('set $1')
Q.chain(qrt, qtset, qtab)
qst = Q.obj('s ---tabset', 1, 0)
Q.link(qtab, 0, qst, 0)

# mirror controls
mir = Q.ui('bpatcher', 1, 0, None, [20, 600, 177, 111], [7.0, 345.0, 177.0, 111.0], embed=1,
           patcher=make_mirror(), bgmode=0, border=0, clickthrough=0, enablehscroll=0, enablevscroll=0,
           lockeddragscroll=0, offset=[0.0, 0.0], viewvisibility=1, varname='mirror')
qtabm = Q.msg('tab $1')
Q.link(qrt, 0, qtabm, 0)
Q.link(qtabm, 0, mir, 0)

# waveform + label + drop
QWR = [194.0, 345.0, 493.0, 111.0]
qdrop = live_drop(Q, [20, 800, 120, 40], QWR, 'Drop Window')
qlabel = Q.ui('comment', 1, 0, None, [20, 760, 200, 20], [QWR[0], QWR[1] + QWR[3] / 2 - 10, QWR[2], 20.0],
              text='drag audio file here', textjustification=1, ignoreclick=1, fontsize=12.0,
              textcolor=[0.6, 0.6, 0.6, 1.0])
qwf = clone('obj-54', buffername='')
qsdp = Q.obj('s ---droppath', 1, 0)
Q.link(qdrop, 0, qsdp, 0)
qrs2 = Q.obj('r ---to_sel', 0, 1)
qro = Q.obj('route name start_end hasfile', 1, 4)
qset = Q.obj('prepend set', 1, 1)
Q.link(qrs2, 0, qro, 0)
Q.chain(qro, qset, qwf)
Q.link(qro, 1, qwf, 2)
qhs = Q.obj('sel 0 1', 1, 3, ['bang', 'bang', ''])
qlon = Q.msg('set drag audio file here')
qloff = Q.msg('set')
Q.link(qro, 2, qhs, 0)
Q.link(qhs, 0, qlon, 0)
Q.link(qhs, 1, qloff, 0)
Q.link(qlon, 0, qlabel, 0)
Q.link(qloff, 0, qlabel, 0)
qrwc = Q.obj('r ---wfcolor', 0, 1)
Q.link(qrwc, 0, qwf, 0)
qj = Q.obj('join', 2, 1)
qpre = Q.obj('s ---wfsel', 1, 0)
Q.link(qwf, 2, qj, 0)
Q.link(qwf, 3, qj, 1)
Q.link(qj, 0, qpre, 0)
guard_waveform(Q, qro, qset, qwf, [(2, qj, 0), (3, qj, 1)])

# mode mirror where the gain used to be, presets, labels
qmode = Q.ui('live.tab', 1, 3, ['', '', 'float'], [20, 900, 100, 20], [7.0, 465.0, 177.0, 20.0],
             num_lines_patching=1, num_lines_presentation=1, parameter_enable=0, varname='p_mode',
             saved_attribute_attributes={'valueof': {'parameter_enum': ['Toggle', 'MIDI'], 'parameter_mmax': 1,
                                                     'parameter_type': 2, 'parameter_unitstyle': 9}})
qrm = Q.obj('r ---modeview', 0, 1)
qmset = Q.msg('set $1')
Q.chain(qrm, qmset, qmode)
qsm = Q.obj('s ---modeset', 1, 0)
Q.link(qmode, 0, qsm, 0)
clone('obj-134')                        # "Presets"
clone('obj-103')                        # preset (bound to the same pattrstorage by name)
for oid in ('obj-136', 'obj-137', 'obj-138'):
    clone(oid)
Q.ui('live.comment', 1, 0, None, [20, 960, 300, 20], [194.0, 318.0, 493.0, 21.0],
     text='drag a file onto the waveform for the selected letter   ·   MIDI mode: C1 = q ... A1 = p',
     fontsize=11.0, textjustification=0, textcolor=[0.576, 0.576, 0.576, 1.0],
     saved_attribute_attributes={'textcolor': {'expression': 'themecolor.live_control_text_zombie'}})
Q.ui('live.comment', 1, 0, None, [20, 990, 60, 20], [7.0, 445.0, 60.0, 18.0], text='Mode', fontsize=12.0)

popbox = M.obj('p window', 1, 0, rect=[1400, 1560, 80, 22], patcher=POP)
M.link(pc, 0, popbox, 0)

# ======================================================== top-level device settings
P = main['patcher']
P['openinpresentation'] = 1
P['devicewidth'] = 1046.0
P['rect'] = [33.0, 95.0, 1400.0, 900.0]
P['openrect'] = [0.0, 0.0, 1046.0, 169.0]
P['description'] = 'oual_qroccss for Live - after Philip Meyer (2024) / anonymous (2007)'
P['project'] = {'version': 1, 'creationdate': 3590052838, 'modificationdate': 3590052838,
                'viewrect': [0.0, 0.0, 300.0, 500.0], 'autoorganize': 1, 'hideprojectwindow': 1,
                'showdependencies': 1, 'autolocalize': 0, 'contents': {'patchers': {}}, 'layout': {},
                'searchpath': {}, 'detailsvisible': 0, 'amxdtype': 1768515945, 'readonly': 0,
                'devpathtype': 0, 'devpath': '.', 'sortmode': 0, 'viewmode': 0}
P['latency'] = 0
P['is_mpe'] = 0
P['minimum_live_version'] = '12.0'
P['minimum_max_version'] = '9.1'
P['autosave'] = 0

JS = ['oual_lcd.js', 'pdm.baseobject.js', 'pdm.dynamiccolor.js', 'pdm.jsui.multi.js',
      'pdm.jsuielement.js', 'pdm.jsuiinteraction.js', 'pdm.jsuiparam.js']
P['dependency_cache'] = ([{'name': 'oual_playback_poly.maxpat', 'bootpath': '.', 'type': 'JSON', 'implicit': 1}] +
                         [{'name': j, 'bootpath': '.', 'type': 'TEXT', 'implicit': 1} for j in JS])

# parameter table (Max rebuilds it, but keep it consistent)
params = {}


# ---- Info View text (Live's info pane): annotation_name = title, annotation = text,
# parameter_info too for parameter objects.
LETTER_INFO = ('Toggle mode: click a letter to start or stop its loop; shift-click to just select it '
               '(q-p on the computer keyboard also toggle while the Window popout is in front). '
               'MIDI mode: notes C1-A1 play q-p; clicking a letter only selects it to show its waveform and controls.')
INFO = {
    'srr': ('SRR', 'Sample-rate reduction for the selected letter. Higher values give a grittier, aliased sound.'),
    'drive': ('Drive', 'Overdrive for the selected letter. Higher values give more distortion.'),
    'am': ('AM', 'Amplitude modulation with a very fast sine wave. Higher values add metallic, ring-mod fizz.'),
    'crush': ('Crush', 'Bit crusher for the selected letter: reduces the bit depth from 16 bits down to 1.'),
    'rand_pos': ('Rand Pos', 'Randomly shifts the loop start and end every time the loop repeats. '
                             '0 = the exact loop; higher = bigger jumps.'),
    'transpose': ('Transpose', 'Pitch of the selected letter in semitones (-12 to +12). '
                               'Like a tape speed change, so the loop also gets faster or slower.'),
    'rate': ('Env Rate', 'How fast the volume envelope cycles relative to the loop.'),
    'envelope': ('Envelope', 'Volume envelope drawn over the loop for the selected letter. '
                             'Click to add a point, drag to move it, shift-click to delete it.'),
    'follower': ('Envelope', 'Shows where playback is in the envelope.'),
    'select': ('Letters', LETTER_INFO),
    'page': ('Page', 'Switches the selected letter\'s controls between FX (dials) and Envelope.'),
    'mode': ('Mode', 'Toggle: click a letter (or press q-p with the Window popout in front) to start/stop its loop, like the original. '
                     'MIDI: notes C1-A1 play q-p while held; note-on restarts the loop and velocity sets the level. '
                     'Clicks only select, and the q-p keys are off so Live\'s computer MIDI keyboard can use them.'),
    'lcd': ('Oval', 'Every letter is a point in the oval. Drag a point left/right to pan it and up/down to change '
                    'its level. Click a point to select that letter.'),
    'waveform': ('Waveform', 'Waveform of the selected letter. Drag across it to set the loop region. '
                             'Drop an audio file here (from the browser, a clip or Explorer) to load it into the '
                             'selected letter.'),
    'preset': ('Presets', 'Click a slot to recall it. Shift-click to store the current settings in a slot; '
                          'shift-alt-click to delete one. Presets store each letter\'s on/off state, FX, loop region, '
                          'position and envelope, but not the audio files or the Mode. They are saved with the Live '
                          'set and with a saved device preset.'),
    'gain': ('Gain', 'Output level of the device.'),
    'window': ('Window', 'Opens the original large layout in its own window. It stays in sync with this view.'),
    'credits': ('Credits', 'oual_qroccss by Philip Meyer (Update 1, 2024), based on an anonymous original from 2007. '
                           'MIT licence. Max for Live port with Toggle/MIDI modes and drag-and-drop.'),
    'hint': ('MIDI', 'In MIDI mode, notes C1 to A1 play the letters q to p.'),
}
CTRL_KEY = {'srr': 'srr', 'drive': 'drive', 'am': 'am', 'crush': 'crush', 'rand_pos': 'rand_pos',
            'transpose': 'transpose', 'envelope_rate': 'rate', 'envelope': 'envelope'}


def info_key(b):
    mc = b['maxclass']
    vn = b.get('varname', '')
    ln = b.get('saved_attribute_attributes', {}).get('valueof', {}).get('parameter_longname', '')
    txt = b.get('text', '')
    if vn.startswith('m_'):
        vn = vn[2:]
    if vn in CTRL_KEY:
        return CTRL_KEY[vn]
    if mc in ('live.dial', 'live.slider') and vn in INFO:
        return vn
    if mc == 'function':
        return 'envelope'
    if mc == 'pictslider':
        return 'follower'
    if mc == 'live.text':
        if re.match(r'(p_)?state\[?\d+\]?$', vn) or ln.startswith('Voice '):
            return 'select'
        if txt == 'Window':
            return 'window'
    if mc == 'live.tab':
        if ln == 'Select' or vn == 'p_select':
            return 'select'
        if ln == 'Page' or vn == 'p_page':
            return 'page'
        if ln == 'Mode' or vn == 'p_mode':
            return 'mode'
    if mc in ('jsui', 'panel'):
        return 'lcd'
    if mc == 'waveform~':
        return 'waveform'
    if mc == 'live.drop' and ln in ('Drop', 'Drop Window'):
        return 'waveform'
    if mc == 'comment' and 'drag audio file' in txt:
        return 'waveform'
    if mc == 'preset' or (mc == 'live.comment' and txt == 'Presets'):
        return 'preset'
    if 'gain~' in mc or (mc == 'live.comment' and txt == 'Gain'):
        return 'gain'
    if mc == 'live.comment':
        if txt.startswith(('oual_qroccss', 'Original:', 'Update 1:')):
            return 'credits'
        if txt.startswith('MIDI:'):
            return 'hint'
        if txt.startswith('drag a file'):
            return 'waveform'
        if txt == 'Mode':
            return 'mode'
    return None


info_missing = []


def add_info(b, path):
    if b['maxclass'] in ('newobj', 'message', 'inlet', 'outlet', 'bpatcher'):
        return
    k = info_key(b)
    if k is None:
        if b.get('presentation') and b['maxclass'] != 'live.drop':
            info_missing.append((path, b['id'], b['maxclass'], b.get('text', '')))
        return
    title, text = INFO[k]
    b['annotation_name'] = title
    b['annotation'] = text
    v = b.get('saved_attribute_attributes', {}).get('valueof')
    if v is not None and b.get('parameter_enable') == 1:
        v['parameter_info'] = text


walk(P, add_info)
if info_missing:
    print('no info text for:', info_missing)


def collect(b, path):
    if b.get('parameter_enable') == 1 or b.get('saved_object_attributes', {}).get('parameter_enable') == 1:
        v = b.get('saved_attribute_attributes', {}).get('valueof', {})
        if 'parameter_longname' in v:
            params['::'.join(path + (b['id'],))] = [v['parameter_longname'], v.get('parameter_shortname', ''), 0]


walk(P, collect)
params['parameterbanks'] = {'0': {'index': 0, 'name': '', 'parameters': ['-'] * 8, 'buttons': ['-'] * 8}}
params['inherited_shortname'] = 1
P['parameters'] = params

# ======================================================== write frozen .amxd
def enc_json(d):
    return json.dumps(d, indent='\t', ensure_ascii=False).replace('\n', '\r\n').encode('utf-8') + b'\0'


files = [(DEVNAME, 'JSON', 0x11, enc_json(main)),
         ('oual_playback_poly.maxpat', 'JSON', 0, enc_json(poly))]
JS_PATCHES = {
    # The LCD bars read the oldest end of a 50-step history, so a letter switching on/off
    # took ~44 frames (~4 s at qmetro 100) to show. Read the newest end instead: same
    # right-to-left scroll, no lag.
    'oual_lcd.js': [(b'randoms[i - 1][randoms[i - 1].length - 1 - j]',
                     b'randoms[i - 1][Math.min(lines - 1 - j, randoms[i - 1].length - 1)]')],
}
for j in JS:
    with open(os.path.join(SRC, 'code', j), 'rb') as f:
        data = f.read()
    for old, new in JS_PATCHES.get(j, []):
        nl = data.replace(b'\r\n', b'\n')
        assert nl.count(old) == 1, (j, old)
        data = data.replace(old, new)
    files.append((j, 'TEXT', 0, data))


def field(tag, payload):
    return tag + struct.pack('>I', len(payload) + 8) + payload


mdat = int(time.time()) + 2082844800  # Mac epoch
body = b''
dires = b''
off = 0x10
for name, typ, flag, data in files:
    fn = name.encode('utf-8') + b'\0'
    fn += b'\0' * ((4 - len(fn) % 4) % 4)
    d = (field(b'type', typ.encode().ljust(4, b' ')) + field(b'fnam', fn) +
         field(b'sz32', struct.pack('>I', len(data))) + field(b'of32', struct.pack('>I', off)) +
         field(b'vers', struct.pack('>I', 0)) + field(b'flag', struct.pack('>I', flag)) +
         field(b'mdat', struct.pack('>I', mdat & 0xffffffff)))
    dires += field(b'dire', d)
    body += data
    off += len(data)
dlst = field(b'dlst', dires)
payload = b'mx@c' + struct.pack('>III', 0x10, 0, 0x10 + len(body)) + body + dlst
header = b'ampf' + struct.pack('<I', 4) + b'iiii' + b'meta' + struct.pack('<I', 4) + b'\x07\x00\x00\x00'
out = header + b'ptch' + struct.pack('<I', len(payload)) + payload
with open(OUT, 'wb') as f:
    f.write(out)
print('wrote', OUT, len(out), 'bytes;', len(params) - 2, 'parameters')
