"""Use structural evidence and the prior result to decide when to abstain."""
from .ranker import *

SPECIAL = re.compile(r"(?i)(?:\b(?:trailer|special|ova|oad|sample|extras?|featurette|interview|behind.the.scenes|bonus|deleted.scenes|outtakes?|music.video|complete|remix|opening|ending|promo)\b)")
LABEL = re.compile(r"(?i)^(?:the|a|of|and|for|de|in|is|le|by|it|i|on|la|to|or|el)$")
SCRIPT = re.compile(r"[\u3040-\u30ff\uac00-\ud7af]")
EXPLICIT = re.compile(r"(?i)\b(?:ep(?:isode)?|part|pt|disk|cd|disc|volume|vol|chapter|season|tome|saison|session)\s*\d+")
WEBSITE = re.compile(r"(?i)(?:www[.]|[.](?:com|net|org|tv)\b)")
SEP = re.compile(r"(?i)(?:\baka\b|\s+-\s+|[\]\[()])")
DATE = re.compile(r"(?<!\d)(?:19|20)\d{2}[-.]\d\d[-.]\d\d")
FRONT = re.compile(r"^\s*[\[(]?(?:18|19|20)\d\d(?!\d)")
CAPTION = re.compile(r"(?i)(?:\b(?:ita|eng|ger|chi|spa|jpn|fra|sub|subbed|multisubs?|dub|dual|ptbr|vostfr|fansub)\b)")
DECOR = re.compile(r"[#@【】~+★|=]")
ACRONYM = re.compile(r"\b[A-Z0-9]{2,}\b")
ALTERNATE_SLOT = re.compile(r"(?i)(?:[\[(]|\baka\b|\b\d{1,3}\s*[-–—])[\s._-]*$")
EDITION = re.compile(r"(?i)(?:special|limited|extended|theatrical|original|collector'?s?|directors?'?|final|uncut|remastered|anniversary)\s+(?:edition|version|cut)$")


def shape(f,old,season,episodes):
    """Keep these cheap enough to run without opening a catalogue."""
    name=old or ""
    words=WORD.findall(name)
    stem=EXT.sub("",f)
    ext=f.rsplit(".",1)[-1].lower()
    mark=MARK.search(stem)
    k=key(name)
    literal=key(stem)
    flags=dict(empty=not old, series=bool(mark), starts_episode=bool(mark and not mark.start()),
          selected_season=season is not None, selected_episodes=episodes, numeric=bool(re.search(r"\d",name)),
          first_number=bool(re.match(r"\d",stem)), lead_year=bool(FRONT.match(stem)),
          numbered=bool(re.search(r"\d",stem)), latin=bool(LATIN.search(stem)), ascii=stem.isascii(),
          cjk=bool(HAN.search(stem)), kana=bool(SCRIPT.search(stem)), old_han=bool(HAN.search(name)),
          bracket="[" in stem, starts_group=stem.startswith("["), paren="(" in stem,
          technical=bool(ENCODED.search(stem)), inside=bool(ENCODED.search(name)),
          year=bool(re.search(r"(?<!\d)(?:18|19|20)\d{2}(?!\d)",stem)),
          year_tail=bool(re.search(r"(?:18|19|20)\d{2}\)?$",stem)), alias=bool(GAP.search(literal)),
          date=bool(DATE.search(stem)), web=bool(WEBSITE.search(stem)), separator=bool(SEP.search(literal)),
          dash="-" in stem, divider=" - " in literal, old_divider="-" in name, old_colon=":" in name,
          quote="'" in stem, comma="," in stem, dots="." in stem, blanks=" " in stem, underscores="_" in stem,
          literal=k in literal, front=literal.startswith(k), back=literal.endswith(k), whole=k==literal,
          single=len(words)==1,pair=len(words)==2,long=len(words)>=4, many=len(words)>=6,
          starts_article=bool(words and LABEL.match(words[0])), uppercase=bool(ACRONYM.search(stem)),
          special=bool(SPECIAL.search(literal)), explicit=bool(EXPLICIT.search(literal)), language=bool(CAPTION.search(literal)),
          decor=bool(DECOR.search(stem)), dash_after_year=bool(re.search(r"\d{4}\)? *-",stem)),
          group_before=bool(re.search(r"^\[[^]]+\]",stem)), mixed=" " in stem and "." in stem,
          resolution=bool(re.search(r"(?i)\d{3,4}[ip]",stem)), apostrophe="'" in name, digit_tail=bool(name and name[-1].isdigit()),
          left_article=bool(re.match(r"(?i)^(?:the|a|an)[. _]",stem)), lower=stem.islower(),
          word_join=bool(re.search("[a-z][A-Z]",stem)), old_caps=bool(ACRONYM.search(name)),
          nonascii_old=not name.isascii(), punctuation=bool(re.search(r"[,!?:&()]",name)))
    return {"input_"+k for k,v in flags.items() if v}|{"ext_"+ext}


def proposal(f,p,old,season,episodes,lookup,weights):
    s=scan(f,p,old,season,episodes,lookup)
    if not s:return
    stem,words,tokens,ext,series,years,tech,prior,choices=s
    c=order(s,weights)
    _,width,start,end,name,text,role,hit,count=c
    if prior==name:return
    known=bool(prior and lookup(b"S" if series else b"F",prior))
    if known and len(name)<=len(prior):return
    i,j=-start,-end
    lead = stem[:tokens[i].start()]
    # Do not replace a known title with an unrelated string in a release tail.
    # A different work name needs year support or an explicit alternative slot.
    if known and prior not in name:
        if EDITION.fullmatch(name) or not (hit or (ALTERNATE_SLOT.search(lead) and not any(tech[:i]))):
            return
    before=key(lead)
    after=key(stem[tokens[j].end():])
    rest=prior.replace(name," ",1).strip(" -")
    attrs=span_features(s,c)
    signals={k for k,v in attrs.items() if v and type(v) is bool}
    flags=dict(known=known,extend=bool(prior and name.startswith(prior+" ")),nested=prior in name,
               prefix=prior.startswith(name),suffix=prior.endswith(name), short_old=len(prior)<5,
               distinct=bool(prior and name not in prior and prior not in name),
               one_candidate=len(choices)==1, many_candidates=len(choices)>5, clear_longest=all(width>x[1] for x in choices if x!=c),
               largest_year=all(width>x[1] for x in choices if x!=c and x[7]), other_year=any(x[7] for x in choices if x!=c),
               one_year=len(years)==1, has_punctuation=bool(re.search(r"[,&'()!-]",name)),
               has_digit=bool(re.search(r"\d",text)), upper_name=bool(ACRONYM.search(text)),
               begins_article=bool(LABEL.match(words[i])), last_one=bool(LABEL.match(words[j])),
               dropped_digit=bool(re.search(r"\d",rest)),dropped_label=bool(LABEL.match(rest)),
               dropped_tag=bool(RELEASE.match(rest)),drop_one=len(WORD.findall(rest))==1,
               drop_two=len(WORD.findall(rest))==2,drop_long=len(WORD.findall(rest))>=3,
               dropped_language=bool(CAPTION.search(rest)),dropped_title=bool(rest and lookup(b"S" if series else b"F",rest)),
               dropped_year=bool(re.search(r"(?:19|20)\d\d",rest)),drop_dash="-" in rest, 
               punctuation_loss=bool(prior and not WORD.search(rest)),title_spaces=" " in text,
               before_digits=bool(re.search(r"\d",before)), before_dash_sep=" - " in before,
               after_tech_tag=bool(ENCODED.search(before)), before_tech_tag=bool(ENCODED.search(after)),
               after_dash_sep=" - " in after,long_context=len(words)>8,short_context=len(words)<=3,
               plain=bool(re.fullmatch("[a-z ]+",name)), old_alnum=bool(re.fullmatch("[a-z0-9 ]+",prior)),
               surname_order=bool(re.match(r"^[A-Z][a-z]+[. _][A-Z][a-z]+",stem)),leading_code=bool(re.match("[a-z]{2,6}-",stem)))
    signals.update(k for k,v in flags.items() if v)
    # Preserve decimal points. No title text can be taken from the catalogue.
    title=" ".join(re.sub(r"(?<!\d)\.|\.(?!\d)|_", " ",text).split())
    return title,signals
