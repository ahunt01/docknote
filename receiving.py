"""An evidence-constrained receiving agent. No network or supplier integration."""
from pathlib import Path
import json
import re
import time

LOADS=json.loads(Path(__file__).with_name("loads.json").read_text('utf8'))
GUIDE={
    "R1":"When fewer cartons arrive than the dispatch docket shows, ask the supplier to check the missing cartons.",
    "R2":"If cartons are damaged, isolate the affected cartons and ask the supplier for handling instructions.",
    "R3":"When the order is larger than this dispatch but all dispatched cartons arrived, check the balance separately.",
    "R4":"If quantities conflict or the damage note is unclear, hold the delivery for a human recount.",
    "R5":"If dispatch matches the count and all cartons are intact, file the receiving record without a claim."
}
QUERIES={
    "R1":"How do I report missing cartons from this dispatch?",
    "R2":"What do I do with damaged cartons?",
    "R3":"What if only part of my order was dispatched?",
    "R4":"What if the delivery count is uncertain?",
    "R5":"What if everything arrived intact?"
}
PROMPTS={
    "Water": "Wet cartons or water stains. Has moisture reached the paper inside the packaging?",
    "Crush": "Crushed or dented corners. Are any of the inner sheets bent?",
    "Tear": "Torn cartons or ripped wrapping. Is any paper exposed?",
    "Recount": "Missing cartons or an uncertain count. Can a second receiver count this load again?",
    "Condition": "Damaged cartons. Which cartons need an inspection before they can be used?"
}
EXACT={'no visible damage','cartons intact','no damage','no damaged cartons','all intact',
       'intact','all cartons intact','no cartons damaged','no damage observed'}
PATTERNS=[
    r'(\d{1,3}) cartons? (?:is |are |were |was )?(?:damaged|wet|crushed|torn)',
    r'(\d{1,3}) (?:damaged|wet|crushed|torn) cartons?',
    r'(?:damaged|wet|crushed|torn) cartons? *: *(\d{1,3})',
]


def damage_count(note):
    """Accept an entire observation or abstain. Never combine partial matches."""
    line=' '.join(note.lower().split()).removesuffix('.')
    if line in EXACT:
        return 0
    for pattern in PATTERNS:
        match=re.fullmatch(pattern,line,flags=re.ASCII)
        if match:
            return int(match[1])
    return None


def qty(n):
    return f"{n} carton"+('' if n==1 else 's')


def assess(case,counted,notes,ranker,call=None,old=False):
    if type(counted) is not int or not 0<=counted<=999:
        raise ValueError("Use a physical count from 0 to 999, including any damaged cartons.")
    if not isinstance(notes,str) or len(notes)>400:
        raise ValueError("Use a receiving note up to 400 characters.")
    steps=[]
    def tool(name,fn,desc):
        before=time.perf_counter_ns()
        result=fn() if call is None else call(name,fn)
        elapsed=round((time.perf_counter_ns()-before)/1e6,3)
        steps.append({'tool':name,'summary':desc(result),'duration_ms':elapsed})
        return result
    order=tool("Read order",lambda:case['order'],
               lambda o:f"{o['reference']} orders {qty(o['ordered'])} of {o['product']}.")
    docket=tool("Match dispatch",lambda:case['docket'],
                lambda d:f"{d['reference']} lists {qty(d['boxes'])} on this load.")
    requested=order['ordered']
    shipped=docket['boxes']
    damage=tool("Check condition",lambda:damage_count(notes),
                lambda n:"No single confirmed damage count." if n is None else f"{qty(n)} marked damaged out of {counted} counted.")
    gap=(requested if old else shipped)-counted
    balance=requested-shipped
    bad=None
    if shipped>requested:
        bad="The docket exceeds this order. Check for a second order before accepting stock."
    elif counted>shipped:
        bad="More cartons were counted than dispatched. Verify the docket and recount the load."
    elif damage is None:
        bad="The receiving note does not establish one exact damage count. Request a fresh inspection."
    elif damage>counted:
        bad="The damaged count exceeds the physical count. Recount before making a claim."
    needs=['R4'] if bad else (['R1'] if gap else [])+(['R2'] if damage else [])
    if not needs:
        needs=['R3' if balance else 'R5']
    # Rank possible handbook entries, then test each candidate against observed facts.
    # A high model score can never establish damage or change a quantity.
    chosen=[]
    rankings=[]
    for target in needs:
        def lookup(target=target):
            ranked=ranker.rank(QUERIES[target],GUIDE)
            rankings.append(ranked)
            return next((k,pos+1) for pos,(k,_) in enumerate(ranked) if k==target)
        key,pos=tool("Find procedure",lookup,lambda pair:
                     f"MiniLM ranked {pair[0]} at {pair[1]} of {len(GUIDE)}. Evidence permits {pair[0]}.")
        chosen.append(key)
    followup=None
    if bad or damage:
        # The model can choose a useful question from a closed library.
        # Even a poor match is never accepted as evidence about the load.
        def inspect():
            text=re.sub('[^a-zA-Z0-9 ]',' ',notes).strip()[:175] or 'Check the count'
            ranked=ranker.rank(text,PROMPTS)
            rankings.append(ranked)
            name=ranked[0][0]
            return name,PROMPTS[name].split('. ',1)[1]
        _,followup=tool("Choose inspection",inspect,
                        lambda result:f"MiniLM selected the {result[0].lower()} question. No claim added.")
    citations=[
        {'source':order['reference'],'detail':f"{qty(requested)} ordered at {order['per_box']} sheets per carton."},
        {'source':docket['reference'],'detail':f"{qty(shipped)} dispatched on this load."},
        {'source':'Receiving log','detail':f"{qty(counted)} received. "+(notes.strip() or '[No note]')}
    ]+[{'source':k,'detail':GUIDE[k]} for k in chosen]
    status='REVIEW' if bad else ('BOTH' if len(chosen)==2 else
        {'R1':'SHORT','R2':'DAMAGE','R3':'PENDING','R5':'CLEAR'}[chosen[0]])
    plans={
      'SHORT':(f'{gap} short on arrival','Ask the supplier to trace the missing cartons.'),
      'DAMAGE':(f'{damage} damaged on arrival','Isolate affected stock and ask for handling advice.'),
      'BOTH':(f'{gap} short, {damage} damaged','Set the damaged stock aside. Ask the supplier to check both issues.'),
      'REVIEW':('A recount is needed','Resolve the conflicting evidence and run the check again.'),
      'PENDING':(f'{balance} still on order','Check the remaining order with purchasing. No shortage on this load.'),
      'CLEAR':('Delivery checks out','File the receipt. No supplier note is needed.')
    }
    headline,action=plans[status]
    reason=bad or f'{counted} of {shipped} dispatched cartons arrived.'
    if not bad and damage:
        reason+=f' The {damage} damaged '+('carton is' if damage==1 else 'cartons are')+' included in that count.'
    if not bad and balance:
        reason+=f' Order balance outside this dispatch is {qty(balance)}.'
    def compose():
        if status in ('REVIEW','PENDING','CLEAR'):
            return None
        lines=[f"Re {docket['reference']} / {order['reference']} | {order['product']}",
               f"We counted {qty(counted)} against {qty(shipped)} on your dispatch docket."]
        if gap:
            lines.append(f"Please trace the {gap} missing "+('carton.' if gap==1 else 'cartons.'))
        if damage:
            lines.append(f"Of the cartons received, {damage} "+('was' if damage==1 else 'were')+
                         " damaged. Please advise how to handle this stock.")
        return '\n\n'.join(lines)
    draft=tool("Prepare note" if status in ('SHORT','DAMAGE','BOTH') else "Hold draft",compose,
               lambda s:"Local draft only. Approval required." if s else action)
    return dict(disposition=status,headline=headline,reason=reason,short=None if bad else gap,
                damaged=None if bad else damage,action=action,steps=steps,citations=citations,
                draft=draft,ranking=rankings,followup=followup)
