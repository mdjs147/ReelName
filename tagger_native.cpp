// Linear-chain CRF with paths O*, O* T+ O*. The empty chain has score zero.
// A span score is start[l] + sum(inside[l:r]) + end[r-1].
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <string>
#include <string_view>
#include <vector>

#if defined(_WIN32)
#define TAG_API extern "C" __declspec(dllexport)
#else
#define TAG_API extern "C" __attribute__((visibility("default")))
#endif

namespace {
constexpr int bins = 32768;
constexpr int width = 3;
constexpr double impossible = -std::numeric_limits<double>::infinity();
enum Field { inside, start, finish };
struct Range { int left, right; };  // inclusive endpoints
struct Point {
    uint16_t features[64];
    int count = 0;
    bool endpoint = false;
};
using Sequence = std::vector<Point>;

uint32_t mix(uint32_t x) {
    x ^= x >> 16;
    x *= 0x7feb352du;
    x ^= x >> 15;
    x *= 0x846ca68bu;
    return x ^ (x >> 16);
}
uint32_t pair_id(uint32_t a, uint32_t b) { return (a * 16777619u) ^ b; }
void add(Point& p, int slot, uint32_t v = 1) {
    p.features[p.count++] = static_cast<uint16_t>(mix(pair_id(slot, v)) % bins);
}
uint32_t lower_cp(uint32_t c) { return (c >= 'A' && c <= 'Z') ? c + 32 : c; }
bool white(uint32_t c) { return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == 0x3000 || c == 0xa0; }
bool open_bracket(uint32_t c) {
    return c == '(' || c == '[' || c == '{' || c == 0xff08 || c == 0x3010 || c == 0x300c || c == 0xff3b;
}
bool close_bracket(uint32_t c) {
    return c == ')' || c == ']' || c == '}' || c == 0xff09 || c == 0x3011 || c == 0x300d || c == 0xff3d;
}
int shape(uint32_t c) {
    if (c >= 'a' && c <= 'z') return 1;
    if (c >= 'A' && c <= 'Z') return 2;
    if ((c >= '0' && c <= '9') || (c >= 0xff10 && c <= 0xff19)) return 3;
    if ((c >= 0x3400 && c <= 0x9fff) || (c >= 0x20000 && c <= 0x3134f)) return 4;
    if (c >= 0x3040 && c <= 0x30ff) return 5;
    if (c >= 0xac00 && c <= 0xd7af) return 6;
    if (white(c)) return 7;
    if (c == '.') return 8;
    if (c == '_') return 9;
    if (c == '-' || c == 0x2013 || c == 0x2014) return 10;
    if (open_bracket(c)) return 11;
    if (close_bracket(c)) return 12;
    if (c == 0) return 0;
    return c > 127 ? 13 : 14;
}
int bucket(int x) {
    return x < 4 ? x : x < 8 ? 4 : x < 16 ? 5 : x < 32 ? 6 : x < 64 ? 7 : 8;
}
enum TokenKind {
    gap, word, all_caps, east_asian, digits_only, year, mixed, checksum, episode,
    season, resolution, video, audio, release_source, language, edition, version
};
struct Token {
    int a, b; // raw half-open character offsets
    TokenKind kind;
    uint32_t id;
};
template <size_t N>
bool contains(const std::string& s, const std::string_view (&choices)[N]) {
    return std::find(choices, choices+N, std::string_view(s)) != choices+N;
}
bool is_digit(char c) { return c >= '0' && c <= '9'; }
int digit_run(const std::string& s, int i) {
    while (i < static_cast<int>(s.size()) && is_digit(s[i])) ++i;
    return i;
}
TokenKind lexical_kind(const std::string& s, int digit_count, int upper_count, int script) {
    if (script == 2) return east_asian;
    const int n = static_cast<int>(s.size());
    if (digit_count == n) {
        if (n == 4 && (s.substr(0,2) == "19" || s.substr(0,2) == "20")) return year;
        return digits_only;
    }
    const int initial_number = digit_run(s, 0);
    if (initial_number > 0 && initial_number < n && s[initial_number] == 'x' &&
        initial_number + 1 < n && digit_run(s, initial_number+1) == n) {
        return initial_number <= 2 ? episode : resolution;
    }
    if (s[0] == 's' && n > 1 && is_digit(s[1])) {
        const int end = digit_run(s, 1);
        if (end == n) return season;
        if ((s[end] == 'e' || s[end] == 'x') && end+1 < n && is_digit(s[end+1])) return episode;
    }
    if (s[0] == 'e' && n > 1 && (is_digit(s[1]) || (s[1]=='p' && n>2 && is_digit(s[2])))) return episode;
    if (s == "season" || s == "saison" || s == "staffel" || s == "seasons") return season;
    if (s == "episode" || s == "ep" || s == "episodes" || s == "eps") return episode;
    if (initial_number >= 3 && initial_number == n-1 && (s.back()=='p' || s.back()=='i')) return resolution;
    if ((s[0] == 'v' && n > 1 && digit_run(s,1) == n) || s == "repack" || s == "proper") return version;
    static constexpr std::string_view resolutions[] = {"4k","8k","uhd","hd","sd","fhd","hdr","hdr10","hdr10plus"};
    static constexpr std::string_view codecs[] = {"h264","h265","x264","x265","hevc","avc","av1","xvid","divx",
        "mpeg","mpeg2","mpeg4","vc1","hi10p","10bit","8bit","12bit","yuv420p","xvidhd"};
    static constexpr std::string_view audios[] = {"aac","ac3","eac3","flac","flac2","flac5","dts","dtshd","truehd",
        "dd","ddp","ddp5","dtsma","mp3","opus","atmos","dual","dualaudio","multiaudio"};
    static constexpr std::string_view sources[] = {"bluray","blu","bdrip","bdmux","bdremux","brrip","bdr","bd",
        "dvdrip","dvd","hdtv","hdrip","webrip","webdl","webmux","web","remux","vhsrip","tvrip","hddvd",
        "amzn","nf","dsnp","atvp","itunes","crunchyroll","uhdbluray","dvdscr"};
    static constexpr std::string_view langs[] = {"multi","multisub","multisubs","subbed","dubbed","vostfr",
        "engsub","chs","cht","jpn","ita","ger","fre","rus","eng","korean","english","german","french","japanese"};
    static constexpr std::string_view editions[] = {"unrated","uncut","extended","directors","remastered",
        "limited","complete","collectors","retail","theatrical"};
    if (contains(s,resolutions)) return resolution;
    if (contains(s,codecs)) return video;
    if (contains(s,audios)) return audio;
    if (contains(s,sources)) return release_source;
    if (contains(s,langs)) return language;
    if (contains(s,editions)) return edition;
    if (n >= 8 && digit_count > 0 && std::all_of(s.begin(),s.end(),[](char c){
        return is_digit(c) || (c>='a' && c<='f'); })) return checksum;
    if (digit_count) return mixed;
    return upper_count == n ? all_caps : word;
}
int script_for(int kind) { return kind>=1 && kind<=3 ? 1 : kind>=4 && kind<=6 ? 2 : 0; }
bool anchor(TokenKind kind) {
    return kind==episode || kind==season || kind==resolution || kind==video ||
           kind==audio || kind==release_source || kind==checksum;
}
int signed_distance(int x) { return x < 0 ? 9 + bucket(-x) : bucket(x); }
void lexical_features(Sequence& seq, const uint32_t* s, const std::vector<int>& shapes) {
    const int n = static_cast<int>(seq.size());
    std::vector<int> owner(n, -1);
    std::vector<Token> tokens;
    int first_anchor = -1;
    for (int i=0; i<n;) {
        const int script = script_for(shapes[i+2]);
        if (!script) { ++i; continue; }
        const int a=i, index=static_cast<int>(tokens.size());
        int digits=0, upper=0;
        uint32_t hash=2166136261u;
        std::string spelling;
        do {
            const uint32_t c = lower_cp(s[i]);
            hash = pair_id(hash,c);
            digits += shapes[i+2]==3;
            upper += shapes[i+2]==2;
            spelling += c<128 ? static_cast<char>(c) : '?';
            owner[i++]=index;
        } while (i<n && script_for(shapes[i+2])==script);
        const auto kind = lexical_kind(spelling,digits,upper,script);
        // Bound vocabulary memorisation; dictionary-free identities only for short nonnumeric tokens.
        const uint32_t id = i-a<=12 && digits<i-a ? hash : 0;
        tokens.push_back({a,i,kind,id});
        if (first_anchor<0 && anchor(kind)) first_anchor=index;
    }
    int previous=-1;
    const int count=static_cast<int>(tokens.size());
    for (int i=0; i<n; ++i) {
        Point& p=seq[i];
        const int index=owner[i];
        const Token* own=index<0 ? nullptr : &tokens[index];
        const int prev=own ? index-1 : previous;
        const int next=own ? index+1 : previous+1;
        const Token* before=prev<0 ? nullptr : &tokens[prev];
        const Token* after=next>=count ? nullptr : &tokens[next];
        const TokenKind here=own ? own->kind : gap, left=before ? before->kind : gap, right=after ? after->kind : gap;
        const int edge = own ? (i==own->a) + 2*(i+1==own->b) : 4;
        add(p,30,here); add(p,31,left); add(p,32,right);
        add(p,33,pair_id(here,edge));
        add(p,34,pair_id(left,edge)); add(p,35,pair_id(right,edge));
        add(p,36,pair_id(left,here)); add(p,37,pair_id(here,right));
        add(p,38,pair_id(left,right));
        if (own && own->id) { add(p,39,own->id); add(p,40,pair_id(own->id,edge)); }
        if (before && before->id) add(p,41,before->id);
        if (after && after->id) add(p,42,after->id);
        const int position=own ? index : next;
        add(p,43,pair_id(bucket(position),here));
        add(p,44,pair_id(bucket(std::max(0,count-position-1)),here));
        if (first_anchor>=0) {
            const int d=signed_distance(position-first_anchor);
            const int relation=position<first_anchor ? 0 : position==first_anchor ? 1 : 2;
            add(p,45,d); add(p,46,pair_id(d,edge));
            add(p,47,pair_id(relation,here));
            add(p,48,pair_id(relation,tokens[first_anchor].kind));
        } else {
            add(p,49,here);
        }
        if (own) previous=index;
    }
}
Sequence* features(const uint32_t* s, int n, int variant) {
    auto* seq = new Sequence(n);
    std::vector<int> shapes(n + 4);
    int letters = 0, digits = 0, words = 0;
    for (int i = 0; i < n; ++i) {
        const int t = shapes[i+2] = shape(s[i]);
        letters += t == 1 || t == 2;
        digits += t == 3;
        words += t <= 6 && (i == 0 || shapes[i+1] > 6);
    }
    int depth = 0, token_start = 0, token_end = 0;
    for (int i = 0; i < n; ++i) {
        Point& p = (*seq)[i];
        const int t = shapes[i+2], prev = shapes[i+1], next = shapes[i+3];
        if (token_end <= i) {
            token_start = i;
            token_end = i+1;
            while (token_end < n && t <= 6 && shapes[token_end+2] <= 6) ++token_end;
        }
        if (close_bracket(s[i])) depth = std::max(0, depth-1);
        p.endpoint = !white(s[i]) && s[i] != '.' && s[i] != '_' && s[i] != '-';
        add(p, 1);
        add(p, 2, lower_cp(s[i]));
        for (int j = -2; j <= 2; ++j) add(p, 6+j, shapes[i+j+2]);
        add(p, 9, pair_id(prev, t));
        add(p, 10, pair_id(t, next));
        add(p, 11, pair_id(pair_id(prev,t),next));
        add(p, 12, i ? lower_cp(s[i-1]) : 0);
        add(p, 13, i+1<n ? lower_cp(s[i+1]) : 0);
        add(p, 14, bucket(i));
        add(p, 15, bucket(n-i-1));
        add(p, 16, i*5/std::max(n,1));
        add(p, 17, pair_id(bucket(i),t));
        add(p, 18, pair_id(bucket(n-i-1),t));
        add(p, 19, std::min(2,depth));
        add(p, 20, pair_id(std::min(2,depth),t));
        add(p, 21, bucket(i-token_start));
        add(p, 22, bucket(token_end-i-1));
        add(p, 23, pair_id(bucket(token_end-token_start), t));
        add(p, 24, pair_id(bucket(words), digits >= letters && digits>0));
        add(p, 25, pair_id(bucket(words), t));
        if (open_bracket(s[i])) ++depth;
    }
    if (variant == 1) lexical_features(*seq,s,shapes);
    return seq;
}

double logadd(double a, double b) {
    if (a < b) std::swap(a,b);
    if (b == impossible || a-b>35.0) return a;
    return a + std::log1p(std::exp(b-a));
}
struct Optimizer {
    std::vector<float> gradient = std::vector<float>(bins*width);
    std::vector<unsigned char> seen = std::vector<unsigned char>(bins);
    std::vector<int> touched;
};
struct Stats {
    int left = -1, right = -1;
    double score = impossible, nll = 0;
};
Stats compute(const Sequence& seq, float* weights, const Range* gold, int num_gold,
              Optimizer* opt, float* accumulator, double rate, bool with_loss, bool posterior) {
    const int n = static_cast<int>(seq.size());
    Stats out;
    if (n == 0) return out;
    std::vector<double> e(n), l(n), r(n);
    for (int i=0; i<n; ++i) {
        const Point& p = seq[i];
        double ie=0, le=0, re=0;
        for (int k=0; k<p.count; ++k) {
            const float* f = weights + width*p.features[k];
            ie += f[inside]; le += f[start]; re += f[finish];
        }
        e[i]=ie;
        l[i]=p.endpoint ? le : impossible;
        r[i]=p.endpoint ? re : impossible;
    }
    int left=0;
    double active=impossible;
    for (int i=0; i<n; ++i) {
        if (l[i]>=active) { active=l[i]; left=i; }
        active += e[i];
        const double score = active + r[i];
        if (score>out.score) { out.score=score; out.left=left; out.right=i; }
    }
    if (!with_loss && !posterior) return out;
    std::vector<double> alpha(n);
    double logz=0, last=impossible;
    for (int i=0; i<n; ++i) {
        last = alpha[i] = e[i]+logadd(l[i],last);
        logz = logadd(logz, last+r[i]);
    }
    if (posterior) out.score -= logz;
    if (!with_loss) return out;
    std::vector<double> scores(num_gold);
    double loggold = num_gold ? impossible : 0;
    for (int k=0; k<num_gold; ++k) {
        const Range& g=gold[k];
        double score=l[g.left]+r[g.right];
        for (int i=g.left; i<=g.right; ++i) score += e[i];
        scores[k]=score;
        loggold=logadd(loggold,score);
    }
    out.nll = std::max(0.0,logz-loggold);
    if (!opt) return out;
    std::vector<double> gold_in(n+1), gold_l(n), gold_r(n);
    for (int k=0; k<num_gold; ++k) {
        const Range& g=gold[k];
        const double mass = std::exp(scores[k]-loggold);
        gold_l[g.left]+=mass; gold_r[g.right]+=mass;
        gold_in[g.left]+=mass; gold_in[g.right+1]-=mass;
    }
    for (int i=1; i<n; ++i) gold_in[i]+=gold_in[i-1];
    double suffix=impossible;
    for (int i=n-1; i>=0; --i) {
        const double beta=logadd(r[i],suffix);
        const double gi=gold_in[i]-std::exp(alpha[i]+beta-logz);
        const double gl=gold_l[i]-std::exp(l[i]+e[i]+beta-logz);
        const double gr=gold_r[i]-std::exp(alpha[i]+r[i]-logz);
        const Point& p=seq[i];
        for (int k=0; k<p.count; ++k) {
            const int fid=p.features[k];
            if (!opt->seen[fid]) { opt->seen[fid]=1; opt->touched.push_back(fid); }
            float* grad=opt->gradient.data()+width*fid;
            grad[inside]+=static_cast<float>(gi);
            grad[start]+=static_cast<float>(gl);
            grad[finish]+=static_cast<float>(gr);
        }
        suffix=e[i]+beta;
    }
    for (const int fid: opt->touched) {
        opt->seen[fid]=0;
        for (int j=0; j<width; ++j) {
            const int k=fid*width+j;
            const float g=opt->gradient[k];
            accumulator[k]+=g*g;
            weights[k]+=static_cast<float>(rate*g/std::sqrt(1.0+accumulator[k]));
            opt->gradient[k]=0;
        }
    }
    opt->touched.clear();
    return out;
}
}

TAG_API int tag_dimensions() { return bins*width; }
TAG_API void* tag_features(const uint32_t* s, int n, int variant) { return features(s,n,variant); }
TAG_API void tag_drop_features(Sequence* seq) { delete seq; }
TAG_API void* tag_optimizer() { return new Optimizer(); }
TAG_API void tag_drop_optimizer(Optimizer* opt) { delete opt; }
TAG_API void tag_step(Sequence* seq, float* weights, const Range* gold, int num_gold,
                      Optimizer* opt, float* accumulator, double rate, int with_loss, int posterior,
                      int* bounds, double* output) {
    const Stats s=compute(*seq,weights,gold,num_gold,opt,accumulator,rate,with_loss!=0,posterior!=0);
    bounds[0]=s.left; bounds[1]=s.right;
    output[0]=s.score; output[1]=s.nll;
}
