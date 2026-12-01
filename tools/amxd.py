import struct, json
def read(path):
    raw=open(path,'rb').read()
    base=raw.find(b'ptch')+8
    if raw[base:base+4]!=b'mx@c':
        return {'main': raw[base:]}, raw[:raw.find(b'ptch')]
    off=struct.unpack('>I',raw[base+12:base+16])[0]
    dl=raw[base+off:]; i=8; files={}
    while i<len(dl):
        sz=struct.unpack('>I',dl[i+4:i+8])[0]; j=i+8; e={}
        while j<i+sz:
            t=dl[j:j+4].decode(); fs=struct.unpack('>I',dl[j+4:j+8])[0]; v=dl[j+8:j+fs]
            e[t]=v.rstrip(b'\0').decode() if t in('type','fnam') else struct.unpack('>I',v)[0]; j+=fs
        files[e['fnam']]=raw[base+e['of32']:base+e['of32']+e['sz32']]; i+=sz
    return files, raw[:raw.find(b'ptch')]
