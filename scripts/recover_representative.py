"""Recover representative rows from successful SSM stdout without rerunning research."""
import hashlib
import json
import math
from pathlib import Path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def recover(outputs, matrix):
    records = {}
    ids = {}
    for kind in ('baseline', 'conditional'):
        raw = outputs[kind]
        groups = [json.loads(line) for line in raw.splitlines() if line.startswith(b'{"competition"')]
        if sorted(x['competition'] for x in groups) != ['bbl', 'ilt', 'wbb', 'wpl']:
            raise ValueError('Incomplete competition list')
        for group in groups:
            name = group['competition']
            rows = group['rows']
            if len(rows) != 10 or group['matches'] != 10 or len({r['match_id'] for r in rows}) != 10:
                raise ValueError('Missing or duplicate fixture')
            errors = []
            for row in rows:
                if len(row['actual']) not in (2, 4) or len(row['predicted_mean']) != 2 or row['count'] != 500:
                    raise ValueError('Incomplete pair')
                if len(row['actual']) == 4:
                    if row['actual'][0] != row['actual'][1]:
                        raise ValueError('Unexplained extra innings')
                    row['audit_warning'] = 'Tied regulation innings. Original zip ignored super over. Exclude from certification.'
                key = name, row['match_id']
                if kind == 'baseline':
                    ids[key] = row['actual']
                elif ids.get(key) != row['actual']:
                    raise ValueError('Unpaired comparison')
                error = sum(abs(a-b) for a,b in zip(row['actual'],row['predicted_mean']))
                if not math.isfinite(error) or not math.isclose(error,row['absolute_error']):
                    raise ValueError('Mismatch in raw row')
                errors.append(error)
            ref = matrix['representative_evaluation'][kind]['ilt20' if name == 'ilt' else name]
            mae = sum(errors)/len(errors)
            rmse = math.sqrt(sum(e*e for e in errors)/len(errors))
            if not (math.isclose(mae,ref['mae']) and math.isclose(rmse,ref['rmse'])
                    and math.isclose(mae,group['mean_absolute_team_total_error']) and math.isclose(rmse,group['rmse'])):
                raise ValueError('Published result cannot be reproduced')
            group['mae_per_innings'] = mae/2
        records[kind] = dict(stdout_sha256=digest(raw), groups=groups, promotion=False,
                             metric='Sum of absolute innings errors per fixture. Historical audit only.')
    return records


if __name__ == '__main__':
    import sys
    data = recover({k:Path(p).read_bytes() for k,p in zip(('baseline','conditional'),sys.argv[1:3])},
                   json.loads(Path(sys.argv[3]).read_bytes()))
    out = Path(sys.argv[4])
    out.mkdir(parents=True, exist_ok=True)
    for k,record in data.items():
        with (out/(k+'.json')).open('x') as handle:
            json.dump(record,handle,allow_nan=False,sort_keys=True)
