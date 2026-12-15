"""Identity-bound rule review and conservative release decisions."""
from healthcare_quality.ai_schema import digest
from healthcare_quality.rule_review import VECTORS,review
from healthcare_quality.benefits import FACTS
from tools.fingerprints import source_hash

def rule_hash():return digest(dict(facts=FACTS,vectors=VECTORS))
def signoff(body,identity,author):
 if not identity or not set(identity['roles'])&{'reviewer','admin'}:raise ValueError('Authenticated shared-mode reviewer required')
 if identity['username']==author:raise ValueError('Independent reviewer must differ from author')
 if set(body)!={'rule_hash','vector_ids','decision','notes'} or body['rule_hash']!=rule_hash() or set(body['vector_ids'])!={v['id'] for v in VECTORS} or len(body['vector_ids'])!=len(VECTORS):raise ValueError('Review every fixed vector under current rules')
 if body['decision'] not in ('accept','request_changes') or type(body['notes']) is not str or not 10<=len(body['notes'])<=4000:raise ValueError('Decision and substantive review notes required')
 return dict(**body,reviewer=identity['username'],author=author,source_hash=source_hash(),independent_human_attestation=True,scope='Recorded reviewer attestation; software cannot verify the person independently performed each calculation.')

def promotion(study,engineering,signoffs):
 from healthcare_quality.lab_metrics import interval
 blockers=[];fresh=study.get('assessment',{});n=fresh.get('planned',0);passed=fresh.get('passed',0);ci=interval(passed,n) if fresh.get('assessed')==n else interval(0,0)
 if study.get('source_hash')!=source_hash():blockers.append('Current-source model study required')
 if engineering.get('source_hash')!=source_hash() or engineering.get('status')!='passed':blockers.append('Current-source engineering acceptance required')
 if not engineering.get('ci_executed'):blockers.append('Hosted acceptance receipt required')
 if n<12 or fresh.get('unique_new_inputs',0)<12 or fresh.get('assessed')!=n:blockers.append('At least12 completely assessed new inputs required')
 if not n or passed/n<.8 or (ci['lower'] or 0)<.6:blockers.append('Declared accuracy and uncertainty thresholds not met')
 if study.get('timeouts',0) or study.get('repaired',0):blockers.append('Unresolved timeouts or repaired-answer credit')
 if not review()['passed']:blockers.append('Fixed rule vectors failed')
 accepted=[r for r in signoffs if r.get('decision')=='accept' and r.get('rule_hash')==rule_hash() and r.get('source_hash')==source_hash() and r.get('independent_human_attestation')]
 if not accepted:blockers.append('Current independent human rule review pending')
 return dict(ready_for_review=not blockers,blockers=blockers,accuracy_interval=ci,automatic_release=False,criteria=dict(minimum_fresh=12,minimum_accuracy=.8,minimum_wilson_lower=.6),scope='Explicit lab promotion criteria, not healthcare certification. This function never merges, tags or publishes.')
