"""Source priority is semantic intent, never licence-free guessing or padding."""
import re
EMOTIONS={'crying face','loudly crying face','smiling face','angry face','fearful face','sad face','happy face','grinning face','face with tears of joy'}

def ranked(matches,has_icon=False):
 def rank(pair):
  source,e=pair
  if source=='bioicons':priority=0 # exact science/organism illustration
  elif source=='fluent':priority=0 if e['subject'].lower() in EMOTIONS or 'face' in e['subject'].lower() else 1
  else:priority=3 # OpenMoji literal-subject fallback
  return (priority,-len(e['subject'].split()),e['subject'].lower())
 return sorted(matches,key=rank)

def choose(matches,has_icon=False):
 ordered=ranked(matches,has_icon)
 # Existing reviewed useAnimations action/concept beats OpenMoji fallback.
 if not ordered:return None
 if ordered[0][0]=='openmoji' and has_icon:return None
 return ordered[0]
