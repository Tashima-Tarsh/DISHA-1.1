import json
with open('data/cricsheet/ilt20/ilt20_2026_11_24_giants_vs_emirates.json') as f:
    m = json.load(f)
print('Innings count:', len(m.get('innings', [])))
for i, inn in enumerate(m.get('innings', [])):
    print(f'Innings {i}: team={inn.get("team")}, overs={len(inn.get("overs", []))}')
    if inn.get('overs'):
        first_over = inn['overs'][0]
        print(f'  First over: {first_over.get("over")}, deliveries={len(first_over.get("deliveries", []))}')
        if first_over.get('deliveries'):
            print(f'  First delivery: {first_over["deliveries"][0]}')
