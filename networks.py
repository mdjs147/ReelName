"""Restore the R283 neural components without executing a pickled checkpoint."""
from pathlib import Path
from safetensors.torch import load_file
import torch
from torch import nn
from torch.nn import functional as F
from encoding import NCHAR, LENGTH

WIDTH = 96

class Block(nn.Module):
    def __init__(self,d):
        super().__init__()
        self.block=nn.Sequential(nn.BatchNorm1d(WIDTH),nn.Conv1d(WIDTH,WIDTH,5,padding=2*d,dilation=d),
                                 nn.GELU(),nn.Dropout(.10),nn.Conv1d(WIDTH,WIDTH,1))
    def forward(self,x):
        return x+self.block(x)

class Extract(nn.Module):
    def __init__(self,kind):
        super().__init__()
        self.kind=kind
        self.char=nn.Embedding(NCHAR,64,padding_idx=0)
        self.shape=nn.Embedding(9,16,padding_idx=0)
        self.position=nn.Embedding(LENGTH,16)
        if kind=='gru':
            self.net=nn.GRU(WIDTH,96,2,bidirectional=True,batch_first=True,dropout=.15)
        else:
            self.net=nn.Sequential(*(Block(d) for d in [1,2,4,8,16,8,2,1]))
        self.final=nn.Sequential(nn.LayerNorm(192 if kind=='gru' else WIDTH),nn.Linear(192 if kind=='gru' else WIDTH,4))

    def forward(self,x):
        pad=x[...,0]==0
        pos=self.position(torch.arange(x.size(1),device=x.device)).unsqueeze(0).expand(len(x),-1,-1)
        y=torch.cat([self.char(x[...,0]),self.shape(x[...,1]),pos],dim=-1)
        y=y.masked_fill(pad.unsqueeze(-1),0)
        h=self.net(y)[0] if self.kind=='gru' else self.net(y.transpose(1,2)).transpose(1,2)
        score=self.final(h).float()
        return score.masked_fill(pad.unsqueeze(-1),-10000.)

class Layer(nn.Module):
    def __init__(self,d=160,h=5):
        super().__init__()
        self.h=h
        self.inp=nn.Sequential(nn.LayerNorm(d),nn.Linear(d,3*d))
        self.out=nn.Sequential(nn.Linear(d,d),nn.Dropout(.12))
        self.mlp=nn.Sequential(nn.LayerNorm(d),nn.Linear(d,3*d),nn.GELU(),nn.Dropout(.12),nn.Linear(3*d,d),nn.Dropout(.12))

    def forward(self,x,keep):
        b,n,d=x.shape
        q,k,v=self.inp(x).view(b,n,3,self.h,d//self.h).permute(2,0,3,1,4).unbind()
        y=F.scaled_dot_product_attention(q,k,v,attn_mask=keep[:,None,None,:])
        x=x+self.out(y.transpose(1,2).reshape(b,n,d))
        return x+self.mlp(x)

class Transformer(nn.Module):
    def __init__(self,kind):
        super().__init__()
        self.embedding=nn.Embedding(NCHAR,96,padding_idx=0)
        self.shape=nn.Embedding(9,32,padding_idx=0)
        self.position=nn.Embedding(LENGTH,32)
        self.mix=nn.Sequential(nn.Conv1d(160,160,5,padding=2),nn.GELU(),nn.Dropout(.1))
        self.body=nn.ModuleList([Layer() for _ in range(4)])
        self.head=nn.Sequential(nn.LayerNorm(160),nn.Linear(160,4))
    def forward(self,x):
        keep=x[...,0]!=0
        pos=self.position(torch.arange(x.shape[1],device=x.device))[None,:,:].expand(x.shape[0],-1,-1)
        y=torch.cat([self.embedding(x[...,0]),self.shape(x[...,1]),pos],-1).masked_fill(~keep[...,None],0)
        y=y+self.mix(y.transpose(1,2)).transpose(1,2)
        for layer in self.body:y=layer(y,keep)
        return self.head(y).float().masked_fill(~keep[...,None],-10000.)


class Joiner(nn.Module):
    """One learned embedding per position and symbol in a boundary context."""
    def __init__(self):
        super().__init__()
        self.embed = nn.Parameter(torch.empty(20,37,6))
        self.hidden = nn.Linear(120,40)
        self.output = nn.Linear(40,4)

    def forward(self,x):
        indices = x + 37*torch.arange(20,device=x.device)
        features = F.embedding(indices,self.embed.reshape(740,6))
        return self.output(torch.tanh(self.hidden(features.flatten(1))))


def load_models(path):
    state = load_file(str(Path(path)), device="cpu")
    models = {
        "joiner": Joiner(),
        "R111": Extract("gru"),
        "R122": Transformer("self_attention"),
        "R123": Transformer("self_attention"),
        "span": nn.Sequential(nn.Linear(159,48), nn.Tanh(), nn.Linear(48,16), nn.Tanh(), nn.Linear(16,1)),
    }
    if {k.split(".",1)[0] for k in state} != set(models):
        raise ValueError("Unexpected model groups")
    for group, net in models.items():
        prefix = group + "."
        names = {k[len(prefix):]: v for k,v in state.items() if k.startswith(prefix)}
        net.load_state_dict(names, strict=True)
        net.eval()
    return models
