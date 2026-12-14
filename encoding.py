"""Raw filename -> int32 [batch, 192, 2] for the three R169 character networks."""
import numpy as np

NCHAR = 8192
LENGTH = 192

def char_features(c):
    n=ord(c)
    group=1 if '0'<=c<='9' else 2 if 'A'<=c<='Z' else 3 if 'a'<=c<='z' else 4 if 0x3400<=n<=0x9fff else 5 if 0x3040<=n<=0x30ff else 6 if c.isspace() else 7 if c.isalpha() else 8
    return (n+2 if n<128 else 130+(n*1031)%(NCHAR-130)),group

def encode(names):
    x=np.zeros((len(names),LENGTH,2),dtype=np.int32)
    x[:,0,0]=1
    for i,f in enumerate(names):
        if f:
            vals=[char_features(c) for c in f[:LENGTH-1]]
            x[i,1:len(vals)+1,:]=vals
    return x
