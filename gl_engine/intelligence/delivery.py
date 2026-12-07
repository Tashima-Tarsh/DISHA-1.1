"""Train a nine-event T20 delivery model from explicitly supplied Cricsheet JSON.
Only representable events are fitted. No network, synthetic fallback, or pickle.
"""
import hashlib
import json
import re
import os
import tempfile
import zipfile
from datetime import date
from pathlib import Path

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import softmax
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression

OUTCOMES = ['0', '1', '2', '3', '4', '6', 'WICKET', 'WIDE', 'NO_BALL']
PHASES = ('POWERPLAY', 'MIDDLE', 'DEATH')
FORMAT_OVERS = {'T20':20,'ODI':50,'T10':10}
FORMAT_PHASES = {'T20':(6,15),'ODI':(10,40),'T10':(3,8)}

def format_phase(over, match_format):
    first,last=FORMAT_PHASES[match_format]
    return PHASES[0 if over<first else 1 if over<last else 2]
WICKET = OUTCOMES.index('WICKET')
CREDITED = {'bowled', 'caught', 'caught and bowled', 'lbw', 'stumped', 'hit wicket'}
VERSION = 'strike-delivery-v1'
STATUS = 'DELIVERY_MODEL_EVALUATED_NOT_CERTIFIED'
MODEL_FIELDS = ("version", "status", "gender", "as_of", "train_end", "calibration_end",
                "archive_sha256", "counts", "match_counts", "excluded_deliveries", "excluded_boundary_matches",
                "temperature", "metrics", "scope")
MAX_FIT_ITERATIONS = 2000
METRIC_FIELDS = ('log_loss', 'brier_multiclass', 'uncalibrated_log_loss', 'frequency_baseline_log_loss')


def classify(row):
    """Do not turn compound extras, run-outs, or byes into incorrect labels."""
    runs = row['runs']; r, e, total = (runs[k] for k in ('batter', 'extras', 'total'))
    if any(type(x) is not int or x < 0 for x in (r, e, total)) or r+e != total:
        raise ValueError('Invalid delivery runs')
    extra, wickets = row.get('extras', {}), row.get('wickets', [])
    if wickets:
        if (len(wickets) == 1 and total == 0 and not extra and
                wickets[0]['kind'] in CREDITED and wickets[0]['player_out'] == row['batter']):
            return 'WICKET'
        return None
    if r == 0 and e == 1:
        if extra == {'wides': 1}: return 'WIDE'
        if extra == {'noballs': 1}: return 'NO_BALL'
    if not extra and not e and str(r) in OUTCOMES[:6] and not runs.get('non_boundary', False):
        return str(r)
    return None


def _documents(source):
    path = Path(source)
    if path.is_dir():
        for file in sorted(path.rglob('*.json')): yield file.stem, file.read_bytes()
    elif path.suffix.lower() == '.zip':
        with zipfile.ZipFile(path) as z:
            for name in sorted(z.namelist()):
                if name.endswith('.json'): yield Path(name).stem, z.read(name)
    elif path.suffix.lower() == '.json' and path.is_file():
        yield path.stem, path.read_bytes()
    else: raise FileNotFoundError('Supply a Cricsheet JSON directory, file or ZIP')


def venue_key(value):
    return ' '.join(str(value or '').casefold().split())

def _features(batter, bowler, phase, free_hit, *, venue=None, innings=None, contextual=False):
    features={'batter':batter,'bowler':bowler,'phase':phase,'free_hit':str(int(free_hit))}
    if contextual:
        key=venue_key(venue)
        if key:
            features['venue']=key
            features['venue_phase']=key+'|'+phase
        if innings in (1,2):
            features['innings']=str(innings)
            features['innings_phase']=str(innings)+'|'+phase
        features['matchup']=batter+'|'+bowler
    return features


def _probabilities(logits, free_hits, temperature):
    z = np.array(logits, dtype=float, copy=True) / temperature
    z[np.asarray(free_hits, bool), WICKET] = -np.inf
    return softmax(z, axis=1)


def _metrics(p, y):
    return {'log_loss': float(-np.log(np.clip(p[np.arange(len(y)), y], 1e-15, 1)).mean()),
            'brier_multiclass': float(np.square(p-np.eye(len(OUTCOMES))[y]).sum(axis=1).mean())}


def _eligible(info, gender, match_format='T20'):
    types={'T20':('T20','IT20'),'ODI':('ODI',),'T10':('T10','T20','IT20')}[match_format]
    return (info.get('match_type') in types and info.get('gender') == gender and
            info.get('overs') == FORMAT_OVERS[match_format] and info.get('balls_per_over') == 6 and
            not info.get('outcome', {}).get('method'))


def chronological_cutoffs(source, gender, match_format='T20'):
    dates = sorted({max(date.fromisoformat(d) for d in doc['info']['dates']) for _, raw in _documents(source)
                    if _eligible((doc := json.loads(raw)).get('info', {}), gender, match_format)})
    if len(dates) < 3: raise ValueError('At least three distinct match dates required')
    a = max(1, min(len(dates)-2, int(.6*len(dates))))
    b = max(a+1, min(len(dates)-1, int(.8*len(dates))))
    return dates[a].isoformat(), dates[b].isoformat()


def train(source, *, gender, train_end=None, calibration_end=None, min_rows=100, match_format='T20', refit_all=False, contextual=False):
    """Evaluate disjoint chronological splits, optionally refit all past matches for a candidate."""
    if match_format not in FORMAT_OVERS:raise ValueError('Unknown match format')
    if (train_end is None) != (calibration_end is None): raise ValueError('Provide both cutoffs or neither')
    if train_end is None: train_end, calibration_end = chronological_cutoffs(source, gender, match_format)
    a,b = date.fromisoformat(train_end), date.fromisoformat(calibration_end)
    if gender not in ('male', 'female') or a >= b or min_rows < len(OUTCOMES):
        raise ValueError('Invalid gender, chronological cutoffs or minimum sample')
    names = ('train', 'calibration', 'test')
    X = {k: [] for k in names}; y = {k: [] for k in names}; hits = {k: [] for k in names}
    matches = {k: set() for k in names}; skipped = dict.fromkeys(names, 0)
    seen = set(); digest = hashlib.sha256(); as_of = None; excluded_boundary_matches = 0
    for mid, raw in _documents(source):
        doc = json.loads(raw); info = doc.get('info', {})
        if not _eligible(info, gender, match_format): continue
        if mid in seen: raise ValueError('Duplicate match ID: '+mid)
        seen.add(mid); dates = [date.fromisoformat(d) for d in info['dates']]
        if not dates: raise ValueError('T20 match requires dates')
        first, d = min(dates), max(dates)
        if first < a <= d or first < b <= d:
            excluded_boundary_matches += 1
            continue
        as_of = d if as_of is None else max(d, as_of)
        split = 'train' if d < a else 'calibration' if d < b else 'test'
        matches[split].add(mid); digest.update(mid.encode()+b'\0'+hashlib.sha256(raw).digest())
        people = info['registry']['people']
        for innings_number, innings in enumerate(doc['innings'],1):
            if innings.get('super_over'): continue
            free_hit = False
            for over in innings['overs']:
                o = over['over']
                if type(o) is not int or not 0 <= o < FORMAT_OVERS[match_format]: raise ValueError('Invalid over')
                phase = format_phase(o,match_format)
                for row in over['deliveries']:
                    outcome = classify(row)
                    extra = row.get('extras', {})
                    if outcome is None or (free_hit and outcome == 'WICKET'):
                        skipped[split] += 1
                    else:
                        bat, bowl = people[row['batter']], people[row['bowler']]
                        if not isinstance(bat, str) or not bat or not isinstance(bowl, str) or not bowl:
                            raise ValueError('Missing registry identity')
                        X[split].append(_features(bat,bowl,phase,free_hit,venue=info.get('venue'),innings=innings_number,contextual=contextual))
                        y[split].append(OUTCOMES.index(outcome)); hits[split].append(free_hit)
                    free_hit = 'noballs' in extra or (free_hit and 'wides' in extra)
    if not seen: raise ValueError('No eligible matches for selected format in supplied archive')
    if any(len(y[k]) < min_rows for k in names) or set(y['train']) != set(range(len(OUTCOMES))):
        raise ValueError('Insufficient chronological rows or missing training event classes')
    if set(row['phase'] for row in X['train']) != set(PHASES): raise ValueError('Missing training phases')
    encoder = DictVectorizer(); tr = encoder.fit_transform(X['train'])
    fit = LogisticRegression(C=1., max_iter=MAX_FIT_ITERATIONS, solver='lbfgs').fit(tr, y['train'])
    if int(fit.n_iter_.max()) >= MAX_FIT_ITERATIONS: raise RuntimeError('Delivery fit did not converge')
    ys = {k: np.array(y[k], int) for k in names}
    logits = {k: fit.decision_function(encoder.transform(X[k])) for k in ('calibration','test')}
    def loss(log_t):
        return _metrics(_probabilities(logits['calibration'],hits['calibration'],np.exp(log_t)),ys['calibration'])['log_loss']
    opt = minimize_scalar(loss, bounds=(-3.,3.), method='bounded')
    if not opt.success: raise RuntimeError('Temperature fit failed')
    T = float(np.exp(opt.x)) if opt.fun < loss(0.) else 1.
    baseline = np.bincount(ys['train'], minlength=len(OUTCOMES))
    metrics = {}
    for k in ('calibration','test'):
        metrics[k] = _metrics(_probabilities(logits[k],hits[k],T),ys[k])
        metrics[k]['uncalibrated_log_loss'] = _metrics(_probabilities(logits[k],hits[k],1.),ys[k])['log_loss']
        metrics[k]['frequency_baseline_log_loss'] = _metrics(_probabilities(np.tile(np.log(baseline),(len(ys[k]),1)),hits[k],1.),ys[k])['log_loss']
    evaluation_features=encoder.get_feature_names_out().tolist()
    evaluation_iterations=int(fit.n_iter_.max())
    if refit_all:
        all_x=[row for k in names for row in X[k]]
        all_y=np.concatenate([ys[k] for k in names])
        encoder=DictVectorizer()
        fit=LogisticRegression(C=1.,max_iter=MAX_FIT_ITERATIONS,solver='lbfgs').fit(encoder.fit_transform(all_x),all_y)
        if int(fit.n_iter_.max())>=MAX_FIT_ITERATIONS:raise RuntimeError('All-history candidate fit did not converge')
        # The holdout temperature belongs to the evaluated pre-cutoff model, not the refit.
        T=1.
    return {'version': VERSION, 'status': STATUS, 'gender': gender, 'format':match_format,
            'fit_scope':'ALL_PRIOR_ARCHIVE_REFIT_NOT_INDEPENDENTLY_EVALUATED' if refit_all else 'TRAIN_PARTITION_ONLY',
            'evaluation_scope':'CHRONOLOGICAL_PRE_REFIT_MODEL' if refit_all else 'EXACT_FITTED_MODEL',
            'contextual_features':bool(contextual),
            'evaluation_feature_count':len(evaluation_features),'evaluation_fit_iterations':evaluation_iterations, 'as_of': as_of.isoformat(),
            'train_end': train_end, 'calibration_end': calibration_end, 'archive_sha256': digest.hexdigest(),
            'counts': {k:len(y[k]) for k in names}, 'match_counts': {k:len(matches[k]) for k in names},
            'excluded_deliveries': skipped, 'excluded_boundary_matches': excluded_boundary_matches, 'outcomes': OUTCOMES, 'features': encoder.get_feature_names_out().tolist(),
            'coef': fit.coef_.tolist(), 'intercept': fit.intercept_.tolist(), 'temperature': T, 'metrics': metrics,
            'fit_iterations': int(fit.n_iter_.max()), 'fit_iteration_limit': MAX_FIT_ITERATIONS,
            'scope': ('Conditional nine-event model including learned venue, innings and batter-bowler matchup features; compound outcomes, fielding, weather and live context not calibrated' if contextual else 'Conditional nine-event model; compound outcomes, fielding, venue and live context not calibrated')}


class DeliveryModel:
    def __init__(self, artifact):
        try:
            if artifact['version'] != VERSION or artifact['status'] != STATUS or artifact['outcomes'] != OUTCOMES:
                raise ValueError('Incompatible model artifact')
            features = artifact['features']; coef = np.asarray(artifact['coef'], float)
            intercept = np.asarray(artifact['intercept'], float); temperature = float(artifact['temperature'])
            if (not isinstance(features,list) or len(set(features)) != len(features) or
                    any(not isinstance(f,str) or '=' not in f for f in features) or
                    coef.shape != (len(OUTCOMES),len(features)) or intercept.shape != (len(OUTCOMES),) or
                    not np.isfinite(coef).all() or not np.isfinite(intercept).all() or
                    not np.isfinite(temperature) or not 0 < temperature <= np.exp(3) or
                    artifact['gender'] not in ('male','female')): raise ValueError('Invalid model parameters')
            if any(k not in artifact for k in MODEL_FIELDS):
                raise ValueError('Missing model metadata')
            as_of, train_end, cal_end = (date.fromisoformat(artifact[k]) for k in
                                         ('as_of', 'train_end', 'calibration_end'))
            if not train_end < cal_end <= as_of:
                raise ValueError('Invalid chronological metadata')
            if not re.fullmatch(r'[0-9a-f]{64}', artifact['archive_sha256']):
                raise ValueError('Invalid archive digest')
            if not isinstance(artifact['scope'], str) or not artifact['scope'].strip():
                raise ValueError('Missing model scope')
            for field in ('counts', 'match_counts', 'excluded_deliveries'):
                for k in ('train', 'calibration', 'test'):
                    value = artifact[field][k]
                    if type(value) is not int or value < (0 if field == 'excluded_deliveries' else 1):
                        raise ValueError('Invalid sample counts')
            if type(artifact['excluded_boundary_matches']) is not int or artifact['excluded_boundary_matches'] < 0:
                raise ValueError('Invalid boundary exclusion count')
            for k in ('calibration', 'test'):
                for key in METRIC_FIELDS:
                    value = artifact['metrics'][k][key]
                    if isinstance(value, bool) or not isinstance(value, (float, int)) or not np.isfinite(value) or value < 0:
                        raise ValueError('Invalid metrics')
        except (KeyError,TypeError,ValueError,OverflowError,AttributeError) as exc:
            raise ValueError('Invalid delivery model artifact') from exc
        self.match_format=artifact.get('format','T20')
        if self.match_format not in FORMAT_OVERS:raise ValueError('Invalid model format')
        self.artifact=artifact; self.index={f:i for i,f in enumerate(features)}
        self.coef=coef; self.intercept=intercept; self.temperature=temperature
        self.contextual=artifact.get('contextual_features',False)
        self._cache = {}

    def require_coverage(self, batters, bowlers):
        missing=sorted({f'batter={p}' for p in batters if f'batter={p}' not in self.index} |
                       {f'bowler={p}' for p in bowlers if f'bowler={p}' not in self.index})
        if missing: raise ValueError('Missing historical player coverage: '+', '.join(missing))

    def __call__(self, *, batter_id, bowler_id, phase, free_hit=False, **context):
        if phase not in PHASES: raise ValueError('Unknown phase')
        self.require_coverage([batter_id],[bowler_id])
        venue=venue_key(context.get('venue')) if self.contextual else ''
        innings=context.get('innings') if self.contextual else None
        cache_key=(batter_id,bowler_id,phase,bool(free_hit),venue,innings)
        if cache_key in self._cache: return self._cache[cache_key]
        z=self.intercept.copy()
        for key,value in _features(batter_id,bowler_id,phase,free_hit,venue=venue,innings=innings,contextual=self.contextual).items():
            j=self.index.get(f'{key}={value}')
            if j is not None: z+=self.coef[:,j]
        p = _probabilities(z[None,:],[free_hit],self.temperature)[0]
        p.setflags(write=False)
        if len(self._cache) >= 8192: self._cache.clear()
        self._cache[cache_key]=p
        return p


def load_model(path):
    return DeliveryModel(json.loads(Path(path).read_text(encoding='utf-8')))


def save_json(path, payload):
    """Atomic JSON persistence. Never load executable serialized objects."""
    path=Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=path.parent, prefix='.strike-', suffix='.tmp')
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(payload,f,allow_nan=False,indent=2); f.write('\n')
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
