"""Private conditional reports, bound to the exact saved fixture inputs."""
import hashlib,json
def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

FIELDS=('id','date','format','gender','teamA','teamB','venue','pitch','source','pool','xi','batFirst','attested','budget','maxSide','captain','vice','rulesSource','roleBounds','ownershipWeight','evidenceText','weather','pitchType','paceWickets','spinWickets','venueMatches','firstAverage','secondAverage','venueAverage','teamAForm','teamBForm')
def fingerprint(draft):
    return hashlib.sha256(canonical({k:draft.get(k,'') for k in FIELDS})).hexdigest()

def read(s3,bucket,owner,slot,draft):
    if not draft:return None
    from botocore.exceptions import ClientError
    from .match_workspace import workspace_key
    key=workspace_key(owner,slot).replace('/workspaces/','/pre-toss/')
    try:r=s3.get_object(Bucket=bucket,Key=key)
    except ClientError as exc:
        if exc.response.get('Error',{}).get('Code') in ('NoSuchKey','404'):return None
        raise
    if r.get('ContentLength',0)>1_000_000:raise RuntimeError('Conditional report too large')
    v=json.loads(r['Body'].read(1_000_001))
    if v.get('draft_sha256')!=fingerprint(draft):return None
    report=v.get('report',{})
    if report.get('status')!='CONDITIONAL_PRE_TOSS_MODEL_RESEARCH' or report.get('match_id')!=draft['id'] or report.get('match_date')!=draft['date'] or report.get('format')!=draft['format'] or report.get('gender')!=draft['gender']:
        raise RuntimeError('Conditional report identity mismatch')
    return report
