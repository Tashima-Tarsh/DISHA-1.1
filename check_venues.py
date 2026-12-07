import json, glob
for f in sorted(glob.glob('data/cricsheet/ilt20/*.json')):
    with open(f) as fh:
        m = json.load(fh)
    print(f'{f}: venue={m["info"]["venue"]}, city={m["info"]["city"]}')
