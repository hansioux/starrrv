#!/usr/bin/env python
# coding: utf-8

# Builds the data files for starrrv_taiwan.html from the Central Election
# Commission's 2024 Legislative Yuan results (db.cec.gov.tw, ods files in
# data/taiwan/2024/) and the Ministry of the Interior's village boundaries
# (taiwan-atlas villages-mercator-10t.json, downloaded on first run).
#
# Output: data/taiwan/2024/taiwan_2024.js, which sets window.TAIWAN_2024 so the
# page also works when opened directly from disk.
#
#   uv run --group taiwan taiwan_data.py

import glob
import json
import os
import re
import urllib.request
from collections import defaultdict

import pandas as pd
import shapely
from shapely.geometry import Polygon, MultiPolygon, mapping

YEAR = '2024'
DATA_DIR = os.path.join('data', 'taiwan', YEAR)
ODS_DIR = os.path.join(DATA_DIR, '立委-各投票所得票明細及概況(ods檔)')
CACHE_DIR = os.path.join('data', 'taiwan', '.cache')
ATLAS_URL = 'https://cdn.jsdelivr.net/npm/taiwan-atlas@2021.9.20/villages-mercator-10t.json'
OUT_FILE = os.path.join(DATA_DIR, f'taiwan_{YEAR}.js')

INDEPENDENT = '無黨籍'
# The CEC writes independents as 無 or 無黨籍
INDEPENDENT_LABELS = {'無', '無黨籍', ''}

PARTY_ENGLISH = {
    '民主進步黨': 'DPP',
    '中國國民黨': 'KMT',
    '台灣民眾黨': 'TPP',
    '時代力量': 'NPP',
    '台灣基進': 'TSP',
    '台灣綠黨': 'Green Party',
    '親民黨': 'PFP',
    '新黨': 'New Party',
    '台灣團結聯盟': 'TSU',
    '小民參政歐巴桑聯盟': 'Obasang Alliance',
    '臺灣雙語無法黨': 'Bilingual Party',
    '中華統一促進黨': 'CUPP',
    '制度救世島': 'Institutional Island',
    '司法改革黨': 'Judicial Reform Party',
    '台灣維新': 'Taiwan Renewal',
    '人民最大黨': "People's Party",
    '人民民主黨': "People's Democratic Party",
    INDEPENDENT: 'Independent',
}


def norm(name):
    """ Normalize place names between the CEC and the MOI map (台/臺, spaces). """
    return str(name).replace('台', '臺').replace('　', '').strip()


def cell_int(value):
    return int(value) if pd.notna(value) else 0


def parse_header(cell):
    """ '(1)\\n吳思瑤\\n民主進步黨' -> (1, '吳思瑤', '民主進步黨'); party list cells have no name. """
    parts = [p.strip() for p in str(cell).split('\n')]
    number = int(re.match(r'\((\d+)\)', parts[0]).group(1))
    rest = [p for p in parts[1:] if p]
    if len(rest) == 1:
        return number, None, rest[0]
    party = rest[-1]
    return number, rest[0], INDEPENDENT if party in INDEPENDENT_LABELS else party


def read_sheet(df):
    """ Splits a CEC A05 sheet into candidate headers, the county total and polling station rows. """
    header_row = df.iloc[2]
    columns = [c for c in range(3, df.shape[1]) if pd.notna(header_row[c]) and str(header_row[c]).startswith('(')]
    headers = [parse_header(header_row[c]) for c in columns]
    summary_start = columns[-1] + 1  # A (valid), B (invalid), C, D, E, F, G (electors), H
    total = df.iloc[5]
    stations = []
    township = None
    for _, row in df.iloc[6:].iterrows():
        if pd.notna(row[0]) and str(row[0]).strip():
            township = norm(row[0])
            continue
        if pd.isna(row[2]):
            continue
        stations.append({
            'township': township,
            'village': norm(row[1]),
            'station': int(row[2]),
            'votes': [cell_int(row[c]) for c in columns],
            'valid': cell_int(row[summary_start]),
            'invalid': cell_int(row[summary_start + 1]),
            'electors': cell_int(row[summary_start + 6]),
        })
    totals = {
        'votes': [cell_int(total[c]) for c in columns],
        'valid': cell_int(total[summary_start]),
        'invalid': cell_int(total[summary_start + 1]),
        'electors': cell_int(total[summary_start + 6]),
    }
    return headers, totals, stations


def county_of(path):
    return re.search(r'\(([^()]+)\)\.ods$', os.path.basename(path)).group(1)


def load_districts():
    districts = []
    station_district = {}   # (county, station) -> district index
    village_district = {}   # (county, township, village) -> district index
    for path in sorted(glob.glob(os.path.join(ODS_DIR, '區域立委', '*.ods'))):
        county = county_of(path)
        for sheet, df in pd.read_excel(path, sheet_name=None, header=None).items():
            match = re.search(r'第(\d+)選舉區', sheet)
            number = int(match.group(1)) if match else 1  # single-district counties
            headers, totals, stations = read_sheet(df)
            index = len(districts)
            districts.append({
                'county': county,
                'number': number,
                'name': sheet,
                'candidates': [{'no': n, 'name': name, 'party': party, 'votes': v}
                               for (n, name, party), v in zip(headers, totals['votes'])],
                'valid': totals['valid'],
                'invalid': totals['invalid'],
                'electors': totals['electors'],
                'townships': sorted({s['township'] for s in stations}),
            })
            for s in stations:
                station_district[(county, s['station'])] = index
                village_district[(norm(county), s['township'], s['village'])] = index
    return districts, station_district, village_district


def load_party_list(districts, station_district):
    parties = None
    national = None
    unmatched = 0
    for path in sorted(glob.glob(os.path.join(ODS_DIR, '不分區立委', '*.ods'))):
        county = county_of(path)
        df = next(iter(pd.read_excel(path, sheet_name=None, header=None).values()))
        headers, totals, stations = read_sheet(df)
        names = [party for _, _, party in headers]
        if parties is None:
            parties = names
            national = {'votes': [0] * len(names), 'valid': 0, 'invalid': 0, 'electors': 0}
        assert names == parties, f"Party order differs in {path}"
        for k in ('valid', 'invalid', 'electors'):
            national[k] += totals[k]
        national['votes'] = [a + b for a, b in zip(national['votes'], totals['votes'])]
        for s in stations:
            index = station_district.get((county, s['station']))
            if index is None:
                unmatched += s['valid']
                continue
            d = districts[index]
            d.setdefault('list_votes', [0] * len(parties))
            d['list_votes'] = [a + b for a, b in zip(d['list_votes'], s['votes'])]
            d['list_valid'] = d.get('list_valid', 0) + s['valid']
    if unmatched:
        print(f"Warning: {unmatched} party list votes at stations not found in district files")
    return parties, national


def load_indigenous(folder):
    candidates = None
    totals_all = None
    for path in sorted(glob.glob(os.path.join(ODS_DIR, folder, '*.ods'))):
        df = next(iter(pd.read_excel(path, sheet_name=None, header=None).values()))
        headers, totals, _ = read_sheet(df)
        if candidates is None:
            candidates = [{'no': n, 'name': name, 'party': party, 'votes': 0} for n, name, party in headers]
            totals_all = {'valid': 0, 'electors': 0}
        for c, v in zip(candidates, totals['votes']):
            c['votes'] += v
        totals_all['valid'] += totals['valid']
        totals_all['electors'] += totals['electors']
    winners = sorted(range(len(candidates)), key=lambda i: -candidates[i]['votes'])[:3]
    for i, c in enumerate(candidates):
        c['elected'] = i in winners
    return {'candidates': candidates, 'seats': 3, **totals_all}


# --- Map ---
def decode_arcs(topology):
    sx, sy = topology['transform']['scale']
    tx, ty = topology['transform']['translate']
    arcs = []
    for arc in topology['arcs']:
        x = y = 0
        points = []
        for dx, dy in arc:
            x += dx
            y += dy
            points.append((x * sx + tx, y * sy + ty))
        arcs.append(points)
    return arcs


def ring_points(arcs, ring):
    points = []
    for index in ring:
        arc = arcs[index] if index >= 0 else arcs[~index][::-1]
        points.extend(arc if not points else arc[1:])
    return points


def to_shape(arcs, geometry):
    if geometry['type'] == 'Polygon':
        polygons = [geometry['arcs']]
    elif geometry['type'] == 'MultiPolygon':
        polygons = geometry['arcs']
    else:
        return None
    shapes = []
    for rings in polygons:
        outer = ring_points(arcs, rings[0])
        holes = [ring_points(arcs, r) for r in rings[1:]]
        shapes.append(Polygon(outer, holes).buffer(0))
    return shapely.union_all(shapes)


def round_coords(geometry, digits=1):
    def rnd(coords):
        if isinstance(coords[0], (int, float)):
            return [round(coords[0], digits), round(coords[1], digits)]
        return [rnd(c) for c in coords]
    return {'type': geometry['type'], 'coordinates': rnd(geometry['coordinates'])}


def build_map(districts, village_district):
    atlas_file = os.path.join(CACHE_DIR, 'villages-mercator-10t.json')
    if not os.path.exists(atlas_file):
        os.makedirs(CACHE_DIR, exist_ok=True)
        print(f"Downloading {ATLAS_URL}")
        urllib.request.urlretrieve(ATLAS_URL, atlas_file)
    with open(atlas_file, encoding='utf-8') as f:
        topology = json.load(f)
    arcs = decode_arcs(topology)

    # Townships that lie entirely in one district: villages renamed or merged since
    # the map was drawn can still be placed by their township.
    township_districts = defaultdict(set)
    for (county, township, _), index in village_district.items():
        township_districts[(county, township)].add(index)

    parts = defaultdict(list)
    unmatched = []
    for geometry in topology['objects']['villages']['geometries']:
        p = geometry['properties']
        county, township, village = norm(p['COUNTYNAME']), norm(p['TOWNNAME']), norm(p.get('VILLNAME') or '')
        index = village_district.get((county, township, village))
        if index is None and len(township_districts.get((county, township), ())) == 1:
            index = next(iter(township_districts[(county, township)]))
        shape = to_shape(arcs, geometry)
        if shape is None or shape.is_empty:
            continue
        if index is None:
            unmatched.append((county, township, village, shape))
        else:
            parts[index].append(shape)

    # Unmatched villages in split townships join the neighboring district they share
    # the longest border with.
    merged = {i: shapely.union_all(s) for i, s in parts.items()}
    for county, township, village, shape in unmatched:
        candidates = township_districts.get((county, township)) or {
            i for i, d in enumerate(districts) if norm(d['county']) == county}
        best = max(candidates, key=lambda i: shape.buffer(0.5).intersection(merged[i]).area if i in merged else -1)
        print(f"  {county}{township}{village or '(no village)'} -> {districts[best]['name']}")
        parts[best].append(shape)

    geometries = []
    for i in range(len(districts)):
        shape = shapely.union_all(parts[i])
        geometries.append(shape)
    # Simplify all districts together so shared borders stay shared
    simplified = shapely.coverage_simplify(geometries, tolerance=0.4)
    features = []
    for i, shape in enumerate(simplified):
        shape = shape if isinstance(shape, (Polygon, MultiPolygon)) else shapely.make_valid(shape)
        cx, cy = shapes_label_point(geometries[i])
        features.append({'district': i, 'label': [round(cx, 1), round(cy, 1)],
                         'geometry': round_coords(mapping(shape))})

    # Frames around the Penghu, Kinmen, Matsu and Wuqiu insets of the mercatorTw projection
    borders = [{'name': g['properties']['NAME'],
                'geometry': round_coords(mapping(shapely.LineString(ring_points(arcs, g['arcs'][0]))))}
               for g in topology['objects']['compBorders']['geometries']]
    print(f"Map: {len(features)} districts, {len(unmatched)} villages placed by neighbor")
    return {'features': features, 'insetBorders': borders}


def shapes_label_point(shape):
    point = shape.representative_point() if not isinstance(shape, MultiPolygon) else \
        max(shape.geoms, key=lambda g: g.area).representative_point()
    return point.x, point.y


def main():
    districts, station_district, village_district = load_districts()
    parties, national = load_party_list(districts, station_district)
    indigenous = {
        'plains': load_indigenous('平地立委'),
        'mountain': load_indigenous('山地立委'),
    }
    geo = build_map(districts, village_district)

    # Check that district party list totals add up to the national total
    assert sum(d['list_valid'] for d in districts) == national['valid'], 'party list votes do not add up'

    data = {
        'year': YEAR,
        'source': 'Central Election Commission, db.cec.gov.tw; map: Ministry of the Interior via taiwan-atlas',
        'seats': {'districts': len(districts), 'list': 34, 'indigenous': 6, 'threshold': 0.05},
        'partyEnglish': PARTY_ENGLISH,
        'listParties': parties,
        'national': national,
        'districts': districts,
        'indigenous': indigenous,
        'map': geo,
    }
    with open(OUT_FILE, 'w', encoding='utf-8') as f:
        f.write('// Generated by taiwan_data.py. Do not edit.\n')
        f.write('window.TAIWAN_2024 = ')
        json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
        f.write(';\n')
    print(f"{len(districts)} districts, {len(parties)} party lists. Saved to '{OUT_FILE}' "
          f"({os.path.getsize(OUT_FILE) / 1024:.0f} KB)")


if __name__ == '__main__':
    main()
