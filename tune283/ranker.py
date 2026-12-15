"""A span ranker and an abstention policy. Inputs are structural properties only."""
from .spans import *
import json
from functools import lru_cache
from math import log2

RELEASE = re.compile(r"(?i)^(?:limited|festiv(?:al)?|uncut|full|remastered|anaglyph[e]?|document(?:ary)?|composite|widescreen|special|bonus|sample|trailer|commentary|track|complete|collection|dubbed|dub|subbed|custom|original|bonus|remux|rip|production|productions|director|extended|feature|download|fix|proof|readnfo|soundtrack|torrent|official|subs|tele(?:gram|vision)|bbc|pbs|cbc|youtube|channel|ipod)$")
TAG = re.compile(r"(?i)(?:\b(?:web(?:rip)?|remux|bluray|x26[45]|h26[45]|h\.26[45]|hevc|aac|xvid|dvdrip|dvdscr|br[r]?ip|bd[r]?ip|hdtv|pdtv|1080p|720p|2160p|ac3|hdrip|divx)\b)")
ENCODED = re.compile(r"(?i)(?:dvdrip|xvid|divx|x26[45]|1080[pi]|720p|2160p|dts|h264|bluray|aac|hevc)")
DASH = re.compile(r"[\-–—]+")
HAN = re.compile(r"[\u3400-\u9fff]")
LATIN = re.compile("[a-z]",re.I)
ROMAN = re.compile(r"(?i)^(?:i{1,3}|iv|v|vi{1,3}|ix|x)$")


def span_features(scan,c):
    stem,words,tokens,ext,series,years,tech,old,_=scan
    _,width,start,end,name,text,role,hit,names=c
    i,j=-start,-end
    prev=stem[tokens[i-1].end() if i else 0:tokens[i].start()]
    following=stem[tokens[j].end():tokens[j+1].start() if j+1<len(words) else None]
    left=words[i-1] if i else ""
    right=words[j+1] if j+1<len(words) else ""
    return dict(
        length=min(width,40)/12, words=min(j+1-i,7)/3,
        main=role==3, original=role==2, alternate=role==1, same_year=hit,
        unambiguous=names==1, common=names>=8, multiple=names>1, frequency=min(5,log2(names))/4,
        at_start=i==0, at_end=not right, after_aka=left=="aka", after_tag=bool(RELEASE.match(left)),
        before_tag=bool(RELEASE.match(right)), inside_tag=bool(RELEASE.match(name)),
        before_tech=bool(right and tech[j+1]), after_tech=bool(i and tech[i-1]),
        after_year=bool(YEAR.match(left)), before_year=bool(YEAR.match(right)),
        after_number=left.isdigit(), before_number=right.isdigit(), number=words[j].isdigit(),
        roman=bool(ROMAN.match(words[j])), multi=j>i, long=j-i>=2,
        leading_number=words[i].isdigit(), after_dash="-" in prev, before_dash="-" in following,
        hard_left=" - " in prev, hard_right=" - " in following, after_comma="," in prev,
        before_comma="," in following, opened=bool(re.search(r"[(\[]",prev)),
        closed=bool(re.search(r"[)\]]",following)), apostrophe="'" in text,
        broken="'" in prev or "'" in following,
        alias_side=i>0 and "aka" in words[:i], caps=text.isupper(),
        in_old=bool(old and name in old), contains_old=bool(old and old in name),
        old_prefix=bool(old and old.startswith(name+" ")), old_suffix=bool(old and old.endswith(" "+name)),
        clean_start=i==0 and not tech[i], full_span=i==0 and not right,
        no_year_end=not years and not right, year_front=bool(years) and i==0,
        after_group="]" in prev, episode=series, mixed_script=bool(HAN.search(text)), leading_pair=i==2,
        previous_pair=i>0 and i+1==len(words)-1, split_phrase=i>0 and bool(DASH.search(prev)) and not right,
        continuation=i>0 and words[i-1].isdigit(), standalone=j==i and names==1,
        left_boundary=i==0 or bool(prev.strip("._ ")), right_boundary=not right or bool(following.strip("._ ")),
        interrupted=bool(BLOCK.search(text)), first_half=i*2<len(words),
        before_quality=bool(right and re.match(r"\d{3,4}[pi]$",right)),
        technical_suffix=bool(right and (tech[j+1] or YEAR.match(right) or RELEASE.match(right))),
        tag_before=bool(any(tech[:i])), leading_article=words[i] in ("the","a","an"),
        after_article=left in ("the","a","an"), internal_dot="." in text,
        short=width<=4, longer=bool(old and len(name)>len(old)), has_year=bool(years)
    )


def order(scan,weights):
    choices=scan[-1]
    if len(choices)==1:return choices[0]
    def score(c):
        return sum(weights[k]*v for k,v in span_features(scan,c).items() if v and k in weights)
    return max(choices,key=score)
