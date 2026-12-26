"""Decides which military tagged a region.

Signature lists extend esfalsa/puree main.py (AGPL-3.0, https://github.com/esfalsa/puree).
"""
import html
import re

# key: (label, home region slugs, tag-embassy names, office regex, WFE phrase regex)
ORGS = {
 "lily": ("Lily", ["lily"], ["plum island","versailles isle"], r".*\blily\b.*|liliarchy", r"raided by .{0,12}lily|here at lily|we are lily|lily raid|for \W*lily\W|lilystates\.proboards\.com"),
 "tbh": ("The Black Hawks", ["the_black_hawks","the_black_hawk"], ["the black hawks"], r"(join )?tbh", r"forum\.the-black-hawks\.org"),
 "tbr": ("The Black Riders", ["the_black_riders","black_riders"], [], r"", r"huzzah! huzzah! huzzah! this region proved no match"),
 "den": ("DEN", ["den"], [], r"", r"forward for den\b"),
 "tre": ("The Roman Empire", ["the_roman_empire"], [], r"", r"unwavering legions of the|hail emperor plagentine"),
 "hydra": ("Hydra Command", ["hydra_command","h_y_d_r_a"], [], r"", r"champions of hydra"),
 "firehelm": ("Firehelm", ["firehelm"], [], r"", r"chaos legions of fireh"),
 "invaders": ("The Invaders", ["the_invaders"], [], r"", r"(elite forces|dream team) of the in"),
 "bom": ("The Brotherhood of Malice", ["the_brotherhood_of_malice","brotherhood_of_malice"], ["the brotherhood of malice"], r"", r""),
 "bos": ("Brotherhood of Shadows", ["brotherhood_of_shadows"], [], r"", r""),
 "sicarius": ("Sicarius", ["sicarius"], [], r"", r"claimed by sicarius"),
 "lwu": ("Lone Wolves United", ["lone_wolves_united"], [], r"", r""),
 "osiris": ("Osiris", ["osiris"], ["valle de arena","nineveh","kezia"], r"", r"sekhmet legion|osiris\.valthost\.com"),
 "tep": ("The East Pacific", ["the_east_pacific","arrakis"], ["frozen circle","pasridi confederacy"], r"epsa|epsuh|aga gang", r"eastern pacific sovereign army|executive-application-thread|apply-to-join-the-eastern-pacific"),
 "twp": ("The West Pacific", ["the_west_pacific"], ["doll guldur"], r"twpirates?|twpaf", r"west pacific armed forces|sword of the west pacific|page=dispatch/id=1344417"),
 "tsp": ("The South Pacific", ["the_south_pacific"], [], r"spsf", r"south pacific special forces"),
 "tnp": ("The North Pacific", ["the_north_pacific"], [], r"npa|np@", r"north pacific army|thenorthpacific\.org/topic/9145375"),
 "europeia": ("Europeia", ["europeia"], [], r"ern", r"europeian republican navy|office-of-naval-recruitment"),
 "tcb": ("The Communist Bloc", ["the_communist_bloc"], ["red front","leningrad airfield"], r"praf", r"people's revolutionary air force|seized by praf"),
 "eogb": ("Empire of Great Britain", ["empire_of_great_britain"], ["kingdom of australia"], r"", r"sailors of the empire of great britain"),
 "ijaka": ("Ijaka", ["ijaka"], ["ijaka"], r"", r"navy of ijaka|discord\.gg/8qwbxfumar"),
 "sparkalia": ("Sparkalia", ["sparkalia"], ["agheasma"], r"", r""),
 "thaecia": ("Thaecia", ["thaecia"], ["islarabia"], r"thaempirial army", r""),
 "bfl": ("Blanket Fort Legion", ["blanket_fort_legion"], ["the northern reach"], r"blanket stealer|blanket fort|bfl|tbf", r""),
 "kantrias": ("Kantrias", ["kantrias"], [], r"kantrian overseer", r""),
 "junta": ("JUNTA", ["junta"], ["junta"], r"", r"page=dispatch/id=1881670|discord\.gg/z7qwg9snzb"),
 "teo": ("The Eternal Order", ["the_eternal_order","the_brothers_of_auralia","the_auralian_knights"], [], r"the eo", r"by the (eternal order|brothers of auralia)|long live (the eternal order|king nephmir)"),
 "lotd": ("Lair of the Dragon", ["lair_of_the_dragon"], ["lair of the dragon"], r"the silver dragon", r""),
 "wzt": ("Warzone Trinidad", ["warzone_trinidad"], ["warzone trinidad corporate office"], r"", r""),
 "astoria": ("Astoria", ["astoria"], ["astra","castle infinity"], r"", r""),
 "tra": ("Trans Republican Army", ["trans_republican_army"], ["trans republican army"], r"tra", r""),
 "hana": ("Hana Macchia", ["hana_macchia"], ["hana macchia"], r"glass|crystal|love live!", r""),
 "ppc": ("Purple Pony Club", ["purple_pony_club"], [], r"", r""),
 "galactic": ("The Galactic Order", ["the_galactic_order"], [], r"", r"troopers of the (galactic|imperial)"),
 "ragerian": ("The Ragerian Imperium", ["the_ragerian_imperium"], [], r"", r"ragerian (imperium|armada)"),
 "cimmeria": ("Cimmeria", ["cimmeria"], [], r"", r"crom! this region proved no match"),
 "tkgb": ("The Kingdom of Great Britain", ["the_kingdom_of_great_britain"], [], r"", r"corps of royal marines of the"),
 "canterlot": ("Canterlot", ["canterlot"], [], r"", r"why is my regional wfe so beautiful"),
 "rome21": ("21st Century Rome", ["21st_century_rome"], [], r"", r"under the control of 21st"),
 "outback": ("The Outback", ["the_outback","the_outbacl"], [], r"", r"outback bushrangers"),
 "carcassonne": ("Carcassonne", ["carcassonne"], [], r"", r""),
 "caersidi": ("Caer Sidi", ["caer_sidi"], ["the autumnal court"], r"", r"autumnal court of"),
 "aoi": ("Association of Imperialism", ["the_association_of_imperialism"], ["the cult of aoi"], r"", r""),
 "draka": ("Domination of the Draka", ["the_domination_of_the_draka"], [], r"", r"slaver hordes of the draka"),
 "mtarmy": ("The MT Army", ["the_mt_army"], [], r"", r"territory of the mt army|captured by the mt army"),
 "redfleet": ("The Red Fleet", ["the_red_fleet"], [], r"", r"refounded for the red fleet|the red fleet · "),
 "kpa": ("Korean Peoples Army", ["korean_peoples_army"], ["the revolutionary front"], r"", r""),
}
WEAK={'lily': r'\blily\b', 'tbh': 'the black hawks|black hawks', 'tbr': 'the black riders', 'hydra': 'hydra command', 'bom': 'brotherhood of malice', 'bos': 'brotherhood of shadows', 'lwu': 'lone wolves united', 'bfl': 'blanket fort legion', 'hana': 'hana macchia'}
GENERIC_OFFICES={"raider unity","thorn1000","the funny","empress wasc","kanye omari west","hellfire hawk","moxxie cultist","not atlae","chimera","brony","ebil raider!!!","ebil raider!"}
ROMAN="m{0,4}(cm|cd|d?c{0,3})(xc|xl|l?x{0,3})(ix|iv|v?i{0,3})"
APPOINTERS=[r"guy_\d+",r"rc_cola_\d+",r"ijaka\d+",r"taiko_no_tatsujin_\d+",r"bobberino\d+",r"\d+(rd|th|nd|st)_catgirl_division",r"switz_got_lazy_\d+",r"switz_\d+",r"sweeze_\d+",r"tls_\d+",r"flap_flap_boom_\d+",r"liliarchy_ancillary_\d+",r"lucklife_\d+",r"lurklife_\d+",r"wednesday_\d+",r"thursday_\d+",r"thorn\d+",r"wascoitan_?\d+",r"pineapple_on_pizza_is_good_\d+",r"foxes_\d+",r"oversized_operativez_\d+",r"cretanja_garrison_\d+",r"legionnaries_"+ROMAN,r"legionnary_"+ROMAN,r"souls\d+",r"rb\d+",r"remus_\d+",r"remus_"+ROMAN,r"yor_\d+",r"punch_from_mark_lee_\d+",r"upc_is_not_fast_\d+",r"beans_on_toast_\d+",r"bigred\d+",r"terberrinse_\d+",r"flame_of_chaos_\d+",r"narioni_\d+",r"jyezet_fighter_\d+",ROMAN+r"_proleterska_vazduhoplovna_brigada",r"fedaykin_\d+",r"blanket_stealer_\d+",r"brutal_honesty_\d+",r"meep\d+",r"dragoe_\d+(rd|th|nd|st)_army_division",r"kaf-\d+",r"notas_\d+(rd|th|nd|st)_puppet",r"ruby_"+ROMAN,r"aurum_riders_\d+(rd|th|nd|st)_treasury",r"a_crazy_person_\d+",r"bcc_\d+",r"chimoreian_imperial_legion_"+ROMAN]
APP=re.compile("|".join("(?:%s)"%a for a in APPOINTERS))
GENERIC_WFE=re.compile(r"\btag run\b")
HOLD=re.compile(r"\brefounded\b|\bcolony of\b|\bprotectorate\b|territory of the|under the (?:occupation|protection) of|\bguarded by\b")
VERB=re.compile(r"\b(raided|raiders|invaded|seized|tagged|conquered|captured|annihilated|assassinated|stormed|plundered|vanquished|struck|stolen|stole|no match for|been visited|volunteered itself|terrorized|swooped|trampled|stomped|steal|hit by|taken by|tag raid|raids)\b")
BY=re.compile(r"\b(?:raided|invaded|seized|tagged|conquered|captured|annihilated|assassinated|stormed|plundered|vanquished|struck|visited|taken|claimed)\b[^.!?<]{0,40}\bby\b[^.!?<]{0,80}<([a-z0-9_\-]+)>")
LINK=re.compile(r"\[region\]\s*([^\[\]]+?)\s*\[/region\]|\[url=[^\]]*?region=([a-z0-9_\-]+)[^\]]*\]|https?://(?:www\.)?nationstates\.net/[^\s\[\]]*?region=([a-z0-9_\-]+)")
TAGS=re.compile(r"\[/?[a-z*]+(?:=[^\]]*)?\]")
def canon(raw):
    t=html.unescape(html.unescape(raw)).lower().replace("’","'")
    u=" ".join(re.findall(r"(?:proboards\.com|forum\.the-black-hawks\.org|osiris\.valthost\.com|discord\.gg/\w+|page=dispatch/id=\d+|office-of-naval-recruitment|executive-application-thread|apply-to-join-the-eastern-pacific|lilystates\.proboards\.com|thenorthpacific\.org/topic/\d+)",t))
    t=LINK.sub(lambda m:" <%s> "%(m[1] or m[2] or m[3]).replace(" ","_"),t)
    return re.sub(r"\s+"," ",TAGS.sub("",t)).strip()+" \n"+u

_C={k:(re.compile("<(?:%s)>"%"|".join(map(re.escape,v[1]))+("|"+WEAK[k] if k in WEAK else "")),re.compile(v[4]) if v[4] else None,{s.replace("_"," ") for s in v[1]},set(v[2]),re.compile(v[3]) if v[3] else None) for k,v in ORGS.items()}
HOME={s for v in ORGS.values() for s in v[1]}|{"suspicious","antifa"}
def classify(name,wfe,embassies,offices,appointers):
    slug=name.lower().replace(" ","_")
    if slug in HOME: return None
    t=canon(wfe) if wfe else ""; emb={e.lower() for e in embassies}
    off=[html.unescape(html.unescape(o)).lower().strip() for o in offices]
    verb=bool(VERB.search(t))
    gen=bool(GENERIC_WFE.search(t)) or any(o in GENERIC_OFFICES for o in off) or any(APP.fullmatch(a.lower()) for a in appointers)
    wf={}; ment={}; ro=[]; be=[]; he=[]
    for k,(weak,strong,homes,beacons,of) in _C.items():
        s=strong.search(t) if strong else None; w=weak.search(t)
        b=bool(beacons&emb); h=bool(homes&emb); o=bool(of) and any(of.fullmatch(x) for x in off)
        pos=[m.start() for m in (s,w) if m]
        if pos:
            ment[k]=min(pos)
            if s or verb or gen or b or h or o: wf[k]=(3*b+2*o+bool(s),-min(pos))
        if o: ro.append(k)
        if b: be.append(k)
        if h: he.append(k)
    if wf:
        first=max(wf,key=lambda k:wf[k][1])
        lead=max(wf,key=lambda k:(wf[k][0]+(k==first),wf[k][1])); ev="wfe"
    elif (m:=BY.search(t[:400])) and m[1]!=slug and m[1] not in HOME: lead="~"+m[1]; ev="wfe-generic"
    elif ro: lead=ro[0]; ev="officer"
    elif be: lead=be[0]; ev="embassy"
    elif (sw:=next((k for k,rx in SWITCH.items() for a in appointers if rx.fullmatch(a.lower())),None)): lead=sw; ev="switcher"
    elif gen and he: lead=he[0]; ev="officer+embassy"
    elif gen: lead="unattributed"; ev="generic"
    else: return None
    parts={lead,*ro,*be}|(set(ment) if ev.startswith("wfe") else set())
    colony=lead in HOLDERS or "antifa" in emb or bool(HOLD.search(t))
    return lead,sorted(parts),ev,colony
SWITCH={"lily":re.compile(r"\d+(st|nd|rd|th)_catgirl_division|liliarchy_ancillary_\d+|bobberino\d+|switz_got_lazy_\d+|rc_cola_\d+|wascoitan_?\d+|foxes_\d+")}
HOLDERS={"mtarmy","redfleet","kpa"}

_RG=re.compile(rb"<REGION>(.*?)</REGION>",re.S)
_EM=re.compile(rb'<EMBASSY(?: type="([a-z]+)")?>(.*?)</EMBASSY>',re.S)
_OF=re.compile(rb"<OFFICE>(.*?)</OFFICE>",re.S); _BY=re.compile(rb"<BY>(.*?)</BY>",re.S)
def _f(b,k):
    i=b.find(b"<"+k+b">")
    if i<0: return None
    i+=len(k)+2; return b[i:b.find(b"</"+k+b">",i)]
def _s(b):
    s=html.unescape(b.decode("utf-8","replace")); return s[9:-3] if s.startswith("<![CDATA[") else s
class Scanner:
    """scan(xml) -> (first LASTUPDATE or 0, region count, {name: (lead, participants, evidence, colony)}).
    Reuses yesterday's verdicts: most regions do not change between dumps."""
    def __init__(s): s.memo={}
    def scan(s,xml):
        new={}; out={}; lu=None; n=0
        for m in _RG.finditer(xml):
            b=m[1]; n+=1
            if lu is None: lu=int(_f(b,b"LASTUPDATE") or 0)
            a=_f(b,b"DELEGATEAUTH")
            if a is not None and b"X" not in a: continue
            if _f(b,b"DELEGATE")!=b"0": continue
            key=(_f(b,b"NAME"),_f(b,b"FACTBOOK"),_f(b,b"OFFICERS"),_f(b,b"EMBASSIES"))
            v=s.memo.get(key,0)
            if v==0:
                em=[_s(x[2]) for x in _EM.finditer(key[3] or b"") if x[1] not in (b"closing",b"rejected",b"denied")]
                v=classify(_s(key[0]),_s(key[1] or b""),em,[_s(x) for x in _OF.findall(key[2] or b"")],[_s(x) for x in _BY.findall(key[2] or b"")])
            new[key]=v
            if v: out[_s(key[0])]=v
        s.memo=new; return lu,n,out
