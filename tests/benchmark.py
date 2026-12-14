"""Replay public JSON Lines fixtures. Uses the Python 3 standard library only."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
FIELDS = {"title","titles","season","episodes","part","airDate","special","absolute","seasons","aliases","seasonEpisodes"}


def read_cases(folder):
    ids=set()
    for source in sorted(folder.glob("*.jsonl")):
        for i,line in enumerate(source.read_bytes().splitlines(),1):
            row=json.loads(line)
            name=row["filename"]
            if (row["id"] in ids or not isinstance(name,str) or not name or len(name)>4096 or
                    re.search(r"[/\\\x00-\x1f]",name) or not row["expected"] or not set(row["expected"]) <= FIELDS):
                raise ValueError(f"Invalid case in {source.name} at line {i}")
            ids.add(row["id"])
            yield row
    if not ids:
        raise ValueError("No test cases found")


def normalize(value):
    return " ".join((value or "").casefold().replace("."," ").replace("_"," ").split()).strip(" -")


def matches(actual, expected):
    for k, v in expected.items():
        if k=="title":
            if normalize(actual["title"])!=normalize(v):return False
        elif k=="titles":
            if normalize(actual["title"]) not in {normalize(t) for t in v}:return False
        elif actual[k]!=v:
            return False
    return True


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--data",type=Path,default=ROOT/"data")
    mode=ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--exe",type=Path)
    mode.add_argument("--url")
    mode.add_argument("--check",action="store_true")
    ap.add_argument("--failures",type=Path)
    args=ap.parse_args()
    rows=list(read_cases(args.data))
    if args.check:
        print("valid",len(rows))
        return
    requests=[]
    for i in range(0,len(rows),96):
        items=[{"filename":r["filename"]} for r in rows[i:i+96]]
        requests.append(json.dumps({"items":items},ensure_ascii=False).encode("utf8"))
    if args.exe:
        output=subprocess.check_output([str(args.exe.resolve()),"--jsonl"],input=b"\n".join(requests)+b"\n",timeout=900)
        replies=output.splitlines()
    else:
        replies=[]
        for req in requests:
            with urlopen(Request(args.url.rstrip("/")+"/parse",req,{"Content-Type":"application/json"}), timeout=120) as res:
                replies.append(res.read())
    predictions=[]
    for reply,req in zip(replies,requests,strict=True):
        batch=json.loads(reply)["results"]
        if len(batch)!=len(json.loads(req)["items"]):
            raise RuntimeError("Wrong result count")
        predictions.extend(batch)
    failed=[]
    for row,result in zip(rows,predictions,strict=True):
        if not matches(result,row["expected"]):
            failed.append(dict(id=row["id"],actual=result,expected=row["expected"]))
    if args.failures:
        with args.failures.open("x",encoding="utf8") as f:
            for row in failed:
                f.write(json.dumps(row,ensure_ascii=False)+"\n")
    print(json.dumps(dict(total=len(rows),matched=len(rows)-len(failed),unmatched=len(failed))))


if __name__=="__main__":
    main()
