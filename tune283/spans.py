"""Score visible contiguous name spans against independent, non-literal title evidence."""
from bisect import bisect_left
from hashlib import blake2b
from pathlib import Path
import mmap
import re
import struct

EXT = re.compile(r"(?i)\.(mkv|avi|mov|mp4|m4v|flv|ts|mpg|mpeg|webm|rmvb|wmv|ogv|m2ts)$")
MARK = re.compile(r"(?i)(?<![a-z0-9])(?:s(?:eason)?[._ -]*\d{1,2}[._ -]*e(?:p(?:isode)?)?[._ -]*\d{1,3}|\d{1,2}x\d{1,3})(?!\d)")
WORD = re.compile(r"[^\W_]+")
SPACES = re.compile(r"[._\s]+")
YEAR = re.compile(r"(?:18|19|20)\d{2}$")
TECH = re.compile(r"(?i)(?:\d{3,4}[pi]|\d+x\d+|dvd(?:rip|scr)?|divx\d*|xvid|x26[45]|h26[45]|aac\d*|flac|hevc|avc|web(?:rip|dl)?|blu[- ]?ray|hddvd|b[rd]rip|hd(?:rip|tv)|pdtv|ac3|cd\d|webrip|dts|mpeg\d?|s\d+e\d+|remux|www|com|dual|audio|esp[aá]nol|ptbr|vostfr|english|italian|spanish|german|french|eng|ita|multi|season|episode|proper|limited|[0-9]+fps|cam|s[0-9]{2}|tv(?:rip)?)$")
BLOCK = re.compile(r"[\[\](){}]")
GAP = re.compile(r"(?i)\baka\b")
DIRECTORY = 65537*4


def key(s):
    return " ".join(s.lower().replace(".", " ").replace("_", " ").split()).strip("- ")


class Catalogue:
    def __init__(self,path):
        with path.open("rb") as fp:
            self.raw=mmap.mmap(fp.fileno(),0,access=mmap.ACCESS_READ)
        self.offsets=memoryview(self.raw)[:DIRECTORY].cast("I")
        self.values=memoryview(self.raw)[DIRECTORY:].cast("Q")

    def lookup(self,category,name):
        digest=blake2b(category+name.encode(),digest_size=8).digest()
        bucket=int.from_bytes(digest[:2],"big")
        code=int.from_bytes(digest[2:],"big")<<16
        end=self.offsets[bucket+1]
        vals=self.values
        i=bisect_left(vals,code,self.offsets[bucket],end)
        if i==end or vals[i]>>16!=code>>16:
            return ()
        hits=[vals[i]&65535]
        i+=1
        while i<end and vals[i]>>16==code>>16:
            hits.append(vals[i]&65535)
            i+=1
        return tuple(hits)


def scan(f,p,old,season,episodes,lookup):
    if p or len(f)>260 or not (ext:=EXT.search(f)):
        return
    stem=f[:ext.start()]
    if '/' in stem or '\\' in stem:
        return
    mark=MARK.search(stem)
    if mark:
        stem=stem[:mark.start()] if mark.start() else stem[mark.end():]
    tokens=list(WORD.finditer(stem))
    n=len(tokens)
    if not 1<=n<=42:
        return
    kind=b"S" if mark else b"F"
    words=[t[0].lower() for t in tokens]
    years={int(w)-1800 for w in words if YEAR.fullmatch(w)}
    prior=key(old or "")
    if not years and prior and prior==key(stem):
        # A complete visible catalogue name needs no correction.
        if lookup(kind,prior):return
    tech=[bool(TECH.fullmatch(w)) for w in words]
    choices=[]
    for i,token in enumerate(tokens):
        if i and tech[i] and not (words[i] in ("tv","web","cam","english","italian","german","french","spanish")):
            continue
        a=token.start()
        for j in range(i,min(i+16,n)):
            if j>i and tech[j] and j+1<n and words[j] not in ("web","cam","tv","english","italian","german","french","spanish"):
                break
            b=tokens[j].end()
            if b-a<2 or b-a>140:continue
            if j==i and (tech[i] or token[0].isdecimal()):continue
            if stem[b:b+1]==")" and "(" in stem[a:b]:
                b+=1
            text=stem[a:b]
            value=key(text)
            meta=lookup(kind,value)
            if not meta:continue
            years_hit=any(x>>2 in years for x in meta)
            role=max(x&3 for x in meta if not years_hit or x>>2 in years)
            width=sum(map(len,words[i:j+1]))
            score=width+14*years_hit+int(role>1)*2
            choices.append((score,width,-i,-j,value,text,role,years_hit,len(meta)))
    if not choices:return
    choices.sort(reverse=True)
    return (stem,words,tokens,ext[1].lower(),bool(mark),years,tech,prior,choices)
