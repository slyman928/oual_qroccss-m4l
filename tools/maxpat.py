"""Small helpers for editing Max patcher JSON (boxes + lines)."""
import copy, re

class Pat:
    _counter = 5000

    def __init__(self, pj):
        self.p = pj
        self.p.setdefault('boxes', [])
        self.p.setdefault('lines', [])
        self._y = 0

    # ---------- lookup ----------
    def boxes(self):
        return {b['box']['id']: b['box'] for b in self.p['boxes']}

    def b(self, i):
        for x in self.p['boxes']:
            if x['box']['id'] == i:
                return x['box']
        raise KeyError(i)

    def find(self, text):
        r = [x['box']['id'] for x in self.p['boxes'] if x['box'].get('text') == text]
        if len(r) != 1:
            raise KeyError((text, r))
        return r[0]

    def sub(self, i):
        return Pat(self.b(i)['patcher'])

    # ---------- create ----------
    def _rect(self, text, rect):
        if rect is not None:
            return rect
        Pat._counter += 1
        self._y += 1
        col, row = divmod(self._y, 40)
        return [1400.0 + col * 230.0, 20.0 + row * 26.0, float(max(40, 7 * len(text) + 14)), 22.0]

    def add(self, text, nin, nout, otypes=None, maxclass='newobj', rect=None, front=False, **kw):
        Pat._counter += 1
        i = 'obj-%d' % Pat._counter
        box = {'id': i, 'maxclass': maxclass, 'numinlets': nin, 'numoutlets': nout,
               'patching_rect': self._rect(text, rect)}
        if nout:
            box['outlettype'] = list(otypes) if otypes is not None else [''] * nout
        if maxclass in ('newobj', 'message', 'comment'):
            box['text'] = text
        box.update(kw)
        if front:
            self.p['boxes'].insert(0, {'box': box})
        else:
            self.p['boxes'].append({'box': box})
        return i

    def obj(self, text, nin, nout, otypes=None, **kw):
        return self.add(text, nin, nout, otypes, **kw)

    def msg(self, text, **kw):
        return self.add(text, 2, 1, maxclass='message', **kw)

    def ui(self, maxclass, nin, nout, otypes, rect, prect=None, front=False, **kw):
        if prect is not None:
            kw['presentation'] = 1
            kw['presentation_rect'] = prect
        text = kw.pop('text', '')
        i = self.add(text, nin, nout, otypes, maxclass=maxclass, rect=rect, front=front, **kw)
        if text:
            self.b(i)['text'] = text
        return i

    # ---------- lines ----------
    def link(self, a, ao, b, bi):
        self.p['lines'].append({'patchline': {'source': [a, ao], 'destination': [b, bi]}})

    def unlink(self, a, ao, b, bi):
        n = len(self.p['lines'])
        self.p['lines'] = [l for l in self.p['lines']
                           if not (l['patchline']['source'] == [a, ao] and l['patchline']['destination'] == [b, bi])]
        if len(self.p['lines']) != n - 1:
            raise ValueError('unlink: no such line %s:%d -> %s:%d' % (a, ao, b, bi))

    def unlink_from(self, a, ao=None):
        self.p['lines'] = [l for l in self.p['lines']
                           if not (l['patchline']['source'][0] == a and (ao is None or l['patchline']['source'][1] == ao))]

    def unlink_to(self, b, bi=None):
        self.p['lines'] = [l for l in self.p['lines']
                           if not (l['patchline']['destination'][0] == b and (bi is None or l['patchline']['destination'][1] == bi))]

    def remove(self, *ids):
        ids = set(ids)
        before = {x['box']['id'] for x in self.p['boxes']}
        missing = ids - before
        if missing:
            raise KeyError(missing)
        self.p['boxes'] = [x for x in self.p['boxes'] if x['box']['id'] not in ids]
        self.p['lines'] = [l for l in self.p['lines']
                           if l['patchline']['source'][0] not in ids and l['patchline']['destination'][0] not in ids]

    def chain(self, *ids):
        for a, b in zip(ids, ids[1:]):
            self.link(a, 0, b, 0)

    def seq(self, targets, rect=None):
        """[t b b ...] that bangs targets in the given execution order.
        targets: list of (id, inlet)."""
        n = len(targets)
        t = self.obj('t ' + ' '.join(['b'] * n), 1, n, ['bang'] * n, rect=rect)
        for k, (i, inl) in enumerate(targets):
            self.link(t, n - 1 - k, i, inl)
        return t

    def to_front(self, i):
        bx = [x for x in self.p['boxes'] if x['box']['id'] == i][0]
        self.p['boxes'].remove(bx)
        self.p['boxes'].insert(0, bx)


def walk(pj, fn, path=()):
    """Call fn(box, path) for every box, recursing into embedded patchers."""
    for x in pj['boxes']:
        b = x['box']
        fn(b, path)
        if 'patcher' in b:
            walk(b['patcher'], fn, path + (b['id'],))


def rename_tokens(pj, mapping):
    """Replace whole-word names in object/message text (recursive)."""
    pat = re.compile(r'(?<![\w\-\.])(' + '|'.join(re.escape(k) for k in mapping) + r')(?![\w\.\[])')

    def fn(b, path):
        if b.get('maxclass') in ('newobj', 'message') and 'text' in b:
            b['text'] = pat.sub(lambda m: mapping[m.group(1)], b['text'])
    walk(pj, fn)
