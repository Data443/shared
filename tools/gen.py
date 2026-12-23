"""Public suffix list -> the JSON in publicSuffixList.json.
Usage: python gen.py public_suffix_list.dat out.json
The output format and every rule here are what consumers already rely on; see README.md."""
import json,re,sys
WHOIS='ae.org br.com cn.com com.de com.se de.com eu.com gb.net hu.net jp.net jpn.com mex.com ru.com sa.com se.net uk.com uk.net us.com za.bz za.com'.split()
import pathlib
CUSTOM=(pathlib.Path(__file__).parent/'custom-suffixes.txt').read_text().split()
AWS=re.compile(r'(^|\.)amazonaws\.com(\.cn)?$')
def pun(d): return '.'.join(l if l.isascii() else 'xn--'+l.lower().encode('punycode').decode() for l in d.split('.'))
def gen(text):
    o=[];sec=None
    for l in text.splitlines():
        l=l.strip()
        if 'BEGIN ICANN' in l: sec=1
        elif 'BEGIN PRIVATE' in l: sec=0
        elif l and not l.startswith('//'):
            d=l.split()[0]; t=0
            if d[:2]=='*.': t,d=1,d[2:]
            elif d[0]=='!': t,d=2,d[1:]
            d=pun(d)
            if AWS.search(d): continue
            o.append({"entryType":t,"isIcann":sec,"supportsWhois":int(sec or d in WHOIS),"supportsHostnameHierarchy":1,"punycodePs":d})
    return o+[{"entryType":0,"isIcann":0,"supportsWhois":0,"supportsHostnameHierarchy":0,"punycodePs":c} for c in CUSTOM]

if __name__=='__main__':
    out=gen(open(sys.argv[1],encoding='utf8').read())
    open(sys.argv[2],'w',newline='\n').write(json.dumps(out)+'\n')
    print(len(out),'entries')
