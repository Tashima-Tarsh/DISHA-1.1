"""Read owner-scoped GL tail research, never promote reference rules to DREM rules."""
import json
from .conditional_report import fingerprint
from .match_workspace import workspace_key
from botocore.exceptions import ClientError

def read(s3,bucket,owner,slot,draft):
    if not draft:return None
    key=workspace_key(owner,slot).replace('/workspaces/','/gl-tail/')
    try:r=s3.get_object(Bucket=bucket,Key=key)
    except ClientError as exc:
        if exc.response.get('Error',{}).get('Code') in ('NoSuchKey','404'):return None
        raise
    if r.get('ContentLength',0)>1_000_000:raise RuntimeError('Tail report too large')
    v=json.loads(r['Body'].read(1_000_001))
    if v.get('draft_sha256')!=fingerprint(draft):return None
    report=v.get('report',{})
    if (report.get('status') not in ('CONDITIONAL_SYNTHETIC_FIELD_TAIL_RESEARCH','CONDITIONAL_CONTEST_TAIL_RESEARCH') or report.get('match_id')!=draft['id']
        or report.get('contest_rules_verified') is not False or report.get('rank_probability_calibrated') is not False):
        raise RuntimeError('Tail report identity or scope mismatch')
    return report
