#!/usr/bin/env python
# coding: utf-8

# Builds the data files for starrrv_taiwan.html from the Central Election
# Commission's polling station results (db.cec.gov.tw, xls/ods files in
# data/taiwan/<year>/legislative/ and data/taiwan/<year>/presidential/) and the
# Ministry of the Interior's village boundaries (taiwan-atlas
# villages-mercator-10t.json, downloaded on first run).
#
# Output, each adding to window.TAIWAN_ELECTIONS so the page also works when
# opened directly from disk:
#   data/taiwan/<year>/legislative_<year>.js    Legislative Yuan, 2008 on
#   data/taiwan/<year>/presidential_<year>.js   President, 1996 on
#   data/taiwan/townships.js                     township map for the presidential races
#
# Legislative Yuan elections before 2008 (1995-2004) used multi-member districts
# (SNTV); their files are kept in data/taiwan/<year>/legislative/ but not built.
#
#   uv run --group taiwan taiwan_data.py                      # everything
#   uv run --group taiwan taiwan_data.py legislative 2020     # one election
#   uv run --group taiwan taiwan_data.py presidential         # every presidential race

import glob
import json
import os
import re
import sys
import urllib.request
from collections import defaultdict
from functools import lru_cache

import pandas as pd
import shapely
from shapely.geometry import Polygon, MultiPolygon, mapping

DATA_DIR = os.path.join('data', 'taiwan')
CACHE_DIR = os.path.join(DATA_DIR, '.cache')
ATLAS_URL = 'https://cdn.jsdelivr.net/npm/taiwan-atlas@2021.9.20/villages-mercator-10t.json'
SOURCE = 'Central Election Commission, db.cec.gov.tw; map: Ministry of the Interior via taiwan-atlas'

# Each year's CEC download is laid out differently. Globs are relative to
# data/taiwan/<year>/legislative/. The county is the last parenthesized part of
# each file name, or (2008) is read from the sheet title.
LEGISLATIVE = {
    '2008': {
        'date': '2008-01-12',
        'districts': 'p07_T1_*.xls',
        'list': 'p10_T4_*.xls',
        'plains': 'p08_T2_*.xls',
        'mountain': 'p08_T3_*.xls',
    },
    '2012': {
        'date': '2012-01-14',
        'districts': '立委-A05-2-(*).xls',
        'list': '立委-A05-6-(*).xls',
        'plains': '立委-A05-4-平地(*).xls',
        'mountain': '立委-A05-4-山地(*).xls',
    },
    '2016': {
        'date': '2016-01-16',
        'districts': '立委-A05-2-(*).xls',
        'list': '立委-A05-6-(*).xls',
        'plains': '立委-A05-4-平地(*).xls',
        'mountain': '立委-A05-4-山地(*).xls',
    },
    '2020': {
        'date': '2020-01-11',
        'districts': '區域立委-A05-2-得票數一覽表(*).xls',
        'list': '不分區立委-A05-6-得票數一覽表(*).xls',
        'plains': '平地立委-A05-4-得票數一覽表(*).xls',
        'mountain': '山地立委-A05-4-得票數一覽表(*).xls',
    },
    '2024': {
        'date': '2024-01-13',
        'districts': '區域立委/*.ods',
        'list': '不分區立委/*.ods',
        'plains': '平地立委/*.ods',
        'mountain': '山地立委/*.ods',
    },
}

# Presidential races. Globs are relative to data/taiwan/<year>/presidential/.
# 'layout' names the file format; 'sameDayList' is the legislative election held
# on the same day, whose party list votes are paired with the presidential votes.
# Candidates are listed by ballot number as (president, vice president, party):
# the station files give names only, and 1996-2004 not in a usable form.
PRESIDENTIAL = {
    '1996': {
        'date': '1996-03-23', 'term': 9, 'layout': 'wide', 'files': '*.xls',
        'candidates': [('陳履安', '王清峰', '無黨籍'), ('李登輝', '連戰', '中國國民黨'),
                       ('彭明敏', '謝長廷', '民主進步黨'), ('林洋港', '郝柏村', '無黨籍')],
    },
    '2000': {
        'date': '2000-03-18', 'term': 10, 'layout': 'flat', 'files': '*.xls',
        'candidates': [('宋楚瑜', '張昭雄', '無黨籍'), ('連戰', '蕭萬長', '中國國民黨'),
                       ('李敖', '馮滬祥', '新黨'), ('許信良', '朱惠良', '無黨籍'),
                       ('陳水扁', '呂秀蓮', '民主進步黨')],
    },
    '2004': {
        'date': '2004-03-20', 'term': 11, 'layout': 'wide', 'files': '*.xls',
        'candidates': [('陳水扁', '呂秀蓮', '民主進步黨'), ('連戰', '宋楚瑜', '中國國民黨')],
    },
    '2008': {
        'date': '2008-03-22', 'term': 12, 'layout': 'a05', 'files': 'rpt06-4_*.xls',
        'candidates': [('謝長廷', '蘇貞昌', '民主進步黨'), ('馬英九', '蕭萬長', '中國國民黨')],
    },
    '2012': {
        'date': '2012-01-14', 'term': 13, 'layout': 'a05', 'files': '總統-A05-4-(*).xls', 'sameDayList': '2012',
        'candidates': [('蔡英文', '蘇嘉全', '民主進步黨'), ('馬英九', '吳敦義', '中國國民黨'),
                       ('宋楚瑜', '林瑞雄', '親民黨')],
    },
    '2016': {
        'date': '2016-01-16', 'term': 14, 'layout': 'a05', 'files': '總統-A05-4-(*).xls', 'sameDayList': '2016',
        'candidates': [('朱立倫', '王如玄', '中國國民黨'), ('蔡英文', '陳建仁', '民主進步黨'),
                       ('宋楚瑜', '徐欣瑩', '親民黨')],
    },
    '2020': {
        'date': '2020-01-11', 'term': 15, 'layout': 'a05', 'files': '總統-A05-4-*(*).xls', 'sameDayList': '2020',
        'candidates': [('宋楚瑜', '余湘', '親民黨'), ('韓國瑜', '張善政', '中國國民黨'),
                       ('蔡英文', '賴清德', '民主進步黨')],
    },
    '2024': {
        'date': '2024-01-13', 'term': 16, 'layout': 'a05', 'files': '總統-A05-4-*.ods', 'sameDayList': '2024',
        'candidates': [('柯文哲', '吳欣盈', '台灣民眾黨'), ('賴清德', '蕭美琴', '民主進步黨'),
                       ('侯友宜', '趙少康', '中國國民黨')],
    },
}

INDEPENDENT = '無黨籍'
# The CEC writes independents as 無, 無黨籍 or 無黨籍及未經政黨推薦
INDEPENDENT_LABELS = {'無', '無黨籍', '無黨籍及未經政黨推薦', '未經政黨推薦', ''}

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
    # 2016 and 2020
    '綠黨社會民主黨聯盟': 'Green Party–SDP Alliance',
    '民國黨': 'Minkuotang',
    '信心希望聯盟': 'Faith and Hope League',
    '樹黨': 'Trees Party',
    '一邊一國行動黨': 'One Country on Each Side Party',
    '喜樂島聯盟': 'Formosa Alliance',
    '安定力量': 'Taiwan Stable Force',
    '國會政黨聯盟': 'Congress Party Alliance',
    '勞動黨': 'Labor Party',
    '無黨團結聯盟': 'Non-Partisan Solidarity Union',
    '合一行動聯盟': 'Unionist Party',
    '綠黨': 'Green Party',
    '自由台灣黨': 'Free Taiwan Party',
    '台灣獨立黨': 'Taiwan Independence Party',
    # 2008 and 2012
    '台灣國民會議': 'Taiwan National Congress',
    '中華民國臺灣基本法連線': 'ROC Taiwan Basic Law Alliance',
    '公民黨': 'Civil Party',
    '制憲聯盟': 'Constitution Alliance',
    '第三社會黨': 'Third Society Party',
    '台灣農民黨': 'Taiwan Farmers Party',
    '紅黨': 'Red Party',
    '健保免費連線': 'Free Health Care Alliance',
    INDEPENDENT: 'Independent',
}


def norm(name):
    """ Normalize place names between the CEC and the MOI map (台/臺, variant characters, spaces). """
    return re.sub(r'[\s　]+', '', str(name).replace('台', '臺').replace('褔', '福'))


def cell_int(value):
    """ Vote counts are numbers, or text such as '4,004' in some 2020 files. """
    if pd.isna(value):
        return 0
    if isinstance(value, str):
        value = value.replace(',', '').strip()
        return int(value) if value.isdigit() else 0
    return int(value)


def blank(value):
    return pd.isna(value) or not str(value).strip()


def party_of(label):
    return INDEPENDENT if label in INDEPENDENT_LABELS else label


# --- Places: CEC names (any year) to the MOI map's current county and township ---
# Counties merged into special municipalities in 2010 and 2014
OLD_COUNTIES = {'臺北縣': '新北市', '桃園縣': '桃園市', '臺中縣': '臺中市', '臺南縣': '臺南市', '高雄縣': '高雄市'}
# Townships merged or renamed (old county name already replaced)
TOWNSHIP_RENAMES = {('臺南市', '中區'): '中西區', ('臺南市', '西區'): '中西區', ('高雄市', '三民鄉'): '那瑪夏區'}


@lru_cache(maxsize=1)
def atlas():
    atlas_file = os.path.join(CACHE_DIR, 'villages-mercator-10t.json')
    if not os.path.exists(atlas_file):
        os.makedirs(CACHE_DIR, exist_ok=True)
        print(f"Downloading {ATLAS_URL}")
        urllib.request.urlretrieve(ATLAS_URL, atlas_file)
    with open(atlas_file, encoding='utf-8') as f:
        return json.load(f)


@lru_cache(maxsize=1)
def map_townships():
    """ {county: {township: (county English, township English)}} on the current map. """
    towns = defaultdict(dict)
    for g in atlas()['objects']['villages']['geometries']:
        p = g['properties']
        towns[norm(p['COUNTYNAME'])][norm(p['TOWNNAME'])] = (p['COUNTYENG'], p['TOWNENG'])
    return towns


def place_now(county, township):
    """ ('臺北縣', '板橋市') -> ('新北市', '板橋區'); township None if it cannot be placed. """
    county, township = norm(county), norm(township)
    county = OLD_COUNTIES.get(county, county)
    towns = map_townships()[county]
    if township in towns:
        return county, township
    if (county, township) in TOWNSHIP_RENAMES:
        return county, TOWNSHIP_RENAMES[(county, township)]
    for suffix in '區市鎮鄉':
        if township[:-1] + suffix in towns:
            return county, township[:-1] + suffix
    return county, None


# --- Reading CEC station sheets (A05 layout, and the 2008 layout) ---
def headers_of(df, columns):
    """ Header cells read '(1)\\n吳思瑤\\n民主進步黨' (2016 on leave out the parentheses).
    2008 puts the number alone, with the name and party on the next two rows. """
    headers = []
    for c in columns:
        parts = [p.strip() for p in str(df.iloc[2, c]).split('\n')]
        number = int(re.match(r'\(?(\d+)\)?', parts[0]).group(1))
        rest = [p for p in parts[1:] if p]
        if not rest:
            rest = [str(df.iloc[r, c]).strip() for r in (3, 4) if not blank(df.iloc[r, c])]
        headers.append((number, rest))
    return headers


def read_sheet(df):
    """ Splits a CEC station sheet into candidate headers (number, [name lines]),
    the sheet total and polling station rows. """
    header_row = df.iloc[2]
    columns = [c for c in range(3, df.shape[1])
               if not blank(header_row[c]) and re.match(r'\(?\d+\)?(\n|$)', str(header_row[c]).strip())]
    headers = headers_of(df, columns)
    summary_start = columns[-1] + 1  # A (valid), B (invalid), C, D, E, F, G (electors), H
    total = df.iloc[5]
    stations = []
    township = None
    for _, row in df.iloc[6:].iterrows():
        if not blank(row[0]):
            township = norm(row[0])
            continue
        if blank(row[2]):
            continue
        stations.append({
            'township': township,
            'village': norm(row[1]) if not blank(row[1]) else '',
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


def candidate_header(header):
    """ (number, [name, party]) -> (number, name, party); party list cells have one line. """
    number, rest = header
    if len(rest) == 1:
        return number, None, rest[0]
    return number, rest[0], party_of(rest[-1])


COUNTY_NAMES = sorted({*OLD_COUNTIES, '臺北市', '新北市', '桃園市', '臺中市', '臺南市', '高雄市', '基隆市', '新竹市',
                       '嘉義市', '新竹縣', '苗栗縣', '彰化縣', '南投縣', '雲林縣', '嘉義縣', '屏東縣', '宜蘭縣',
                       '花蓮縣', '臺東縣', '澎湖縣', '金門縣', '連江縣'})


def county_of(path, df=None):
    """ From the file name '(臺北市).xls', or (2008) from the sheet title. """
    match = re.search(r'\(([^()]+)\)\.(ods|xls)$', os.path.basename(path))
    if match:
        return norm(match.group(1))
    title = norm(df.iloc[0, 0])
    found = [c for c in COUNTY_NAMES if c in title]
    assert found, f"No county in the title of {path}"
    return min(found, key=title.index)


def files(folder, pattern):
    paths = sorted(glob.glob(os.path.join(folder, pattern)))
    assert paths, f"No files match {pattern} in {folder}"
    return paths


def read_all(path):
    return pd.read_excel(path, sheet_name=None, header=None)


def first_sheet(path):
    return next(iter(read_all(path).values()))


# --- Legislative Yuan ---
def load_districts(election):
    districts = []
    station_district = {}   # (county, station) -> district index
    village_district = {}   # (map county, map township, village) -> district index
    for path in files(election['dir'], election['districts']):
        sheets = read_all(path)
        for sheet, df in sheets.items():
            county = county_of(path, df)
            title = norm(df.iloc[0, 0])
            match = re.search(r'第0*(\d+)選(舉)?區', title) or re.search(r'第0*(\d+)選(舉)?區', sheet)
            number = int(match.group(1)) if match else 1
            # Single-district counties: '宜蘭縣選舉區' (2016 titles number them anyway)
            name = f'{county}選舉區' if len(sheets) == 1 else f'{county}第{number}選舉區'
            headers, totals, stations = read_sheet(df)
            headers = [candidate_header(h) for h in headers]
            index = len(districts)
            districts.append({
                'county': county,
                'number': number,
                'name': name,
                'candidates': [{'no': n, 'name': cname, 'party': party, 'votes': v}
                               for (n, cname, party), v in zip(headers, totals['votes'])],
                'valid': totals['valid'],
                'invalid': totals['invalid'],
                'electors': totals['electors'],
                'townships': sorted({s['township'] for s in stations}),
            })
            for s in stations:
                station_district[(county, s['station'])] = index
                map_county, map_township = place_now(county, s['township'])
                village_district[(map_county, map_township, s['village'])] = index
    return districts, station_district, village_district


def load_party_list(election, districts=None, station_district=None):
    """ National party list totals; with districts given, also each district's list votes.
    Also returns each station's list votes by (map county, map township). """
    parties = None
    national = None
    by_township = defaultdict(lambda: None)
    unmatched = 0
    for path in files(election['dir'], election['list']):
        df = first_sheet(path)
        county = county_of(path, df)
        headers, totals, stations = read_sheet(df)
        names = [party_of(candidate_header(h)[2]) for h in headers]
        if parties is None:
            parties = names
            national = {'votes': [0] * len(names), 'valid': 0, 'invalid': 0, 'electors': 0}
        assert names == parties, f"Party order differs in {path}"
        for k in ('valid', 'invalid', 'electors'):
            national[k] += totals[k]
        national['votes'] = [a + b for a, b in zip(national['votes'], totals['votes'])]
        for s in stations:
            key = place_now(county, s['township'])
            by_township[key] = [a + b for a, b in zip(by_township[key] or [0] * len(parties), s['votes'])]
            if districts is None:
                continue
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
    return parties, national, dict(by_township)


def load_indigenous(election, kind):
    candidates = None
    totals_all = None
    for path in files(election['dir'], election[kind]):
        df = first_sheet(path)
        headers, totals, _ = read_sheet(df)
        headers = [candidate_header(h) for h in headers]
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


@lru_cache(maxsize=1)
def village_shapes():
    """ [(county, township, village, shape)] from the MOI map. """
    topology = atlas()
    arcs = decode_arcs(topology)
    result = []
    for geometry in topology['objects']['villages']['geometries']:
        p = geometry['properties']
        shape = to_shape(arcs, geometry)
        if shape is None or shape.is_empty:
            continue
        result.append((norm(p['COUNTYNAME']), norm(p['TOWNNAME']), norm(p.get('VILLNAME') or ''), shape))
    return result


def inset_borders():
    """ Frames around the Penghu, Kinmen, Matsu and Wuqiu insets of the mercatorTw projection """
    topology = atlas()
    arcs = decode_arcs(topology)
    return [{'name': g['properties']['NAME'],
             'geometry': round_coords(mapping(shapely.LineString(ring_points(arcs, g['arcs'][0]))))}
            for g in topology['objects']['compBorders']['geometries']]


def features_of(geometries):
    # Simplify all areas together so shared borders stay shared
    simplified = shapely.coverage_simplify(geometries, tolerance=0.4)
    result = []
    for shape, original in zip(simplified, geometries):
        shape = shape if isinstance(shape, (Polygon, MultiPolygon)) else shapely.make_valid(shape)
        cx, cy = shapes_label_point(original)
        result.append(([round(cx, 1), round(cy, 1)], round_coords(mapping(shape))))
    return result


def build_map(districts, village_district):
    # Townships that lie entirely in one district: villages renamed or merged since
    # the map was drawn can still be placed by their township.
    township_districts = defaultdict(set)
    for (county, township, _), index in village_district.items():
        township_districts[(county, township)].add(index)

    parts = defaultdict(list)
    unmatched = []
    for county, township, village, shape in village_shapes():
        index = village_district.get((county, township, village))
        if index is None and len(township_districts.get((county, township), ())) == 1:
            index = next(iter(township_districts[(county, township)]))
        if index is None:
            unmatched.append((county, township, village, shape))
        else:
            parts[index].append(shape)

    # Unmatched villages in split townships join the neighboring district they share
    # the longest border with.
    merged = {i: shapely.union_all(s) for i, s in parts.items()}
    for county, township, village, shape in unmatched:
        candidates = township_districts.get((county, township)) or {
            i for i, d in enumerate(districts) if OLD_COUNTIES.get(norm(d['county']), norm(d['county'])) == county}
        best = max(candidates, key=lambda i: shape.buffer(0.5).intersection(merged[i]).area if i in merged else -1)
        parts[best].append(shape)

    geometries = [shapely.union_all(parts[i]) for i in range(len(districts))]
    features = [{'district': i, 'label': label, 'geometry': geometry}
                for i, (label, geometry) in enumerate(features_of(geometries))]
    print(f"Map: {len(features)} districts, {len(unmatched)} villages placed by neighbor")
    return {'features': features, 'insetBorders': inset_borders()}


def shapes_label_point(shape):
    point = shape.representative_point() if not isinstance(shape, MultiPolygon) else \
        max(shape.geoms, key=lambda g: g.area).representative_point()
    return point.x, point.y


def build_township_map():
    """ data/taiwan/townships.js: the current townships, shared by every presidential race. """
    parts = defaultdict(list)
    for county, township, _, shape in village_shapes():
        parts[(county, township)].append(shape)
    keys = sorted(parts)
    names = map_townships()
    geometries = [shapely.union_all(parts[k]) for k in keys]
    features = [{'county': c, 'township': tw, 'countyEng': names[c][tw][0], 'townshipEng': names[c][tw][1],
                 'label': label, 'geometry': geometry}
                for (c, tw), (label, geometry) in zip(keys, features_of(geometries))]
    out_file = os.path.join(DATA_DIR, 'townships.js')
    write_js(out_file, 'window.TAIWAN_TOWNSHIPS = ', {'features': features, 'insetBorders': inset_borders()})
    print(f"Township map: {len(features)} townships. Saved to '{out_file}' ({os.path.getsize(out_file) / 1024:.0f} KB)")


def write_js(path, prefix, data):
    with open(path, 'w', encoding='utf-8') as f:
        f.write('// Generated by taiwan_data.py. Do not edit.\n')
        f.write(prefix)
        json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
        f.write(';\n')


def election_prefix(kind, year):
    return f'(window.TAIWAN_ELECTIONS = window.TAIWAN_ELECTIONS || {{}})[{json.dumps(f"{kind}-{year}")}] = '


def term_of(election):
    """ The Legislative Yuan term (屆) from a sheet title such as '第11屆區域立法委員選舉…'. """
    title = str(first_sheet(files(election['dir'], election['list'])[0]).iloc[0, 0])
    return int(re.match(r'第(\d+)屆', title).group(1))


def legislative_election(year):
    return {**LEGISLATIVE[year], 'dir': os.path.join(DATA_DIR, year, 'legislative')}


def build_legislative(year):
    election = legislative_election(year)
    out_file = os.path.join(DATA_DIR, year, f'legislative_{year}.js')
    print(f"== Legislative Yuan {year}")
    districts, station_district, village_district = load_districts(election)
    parties, national, _ = load_party_list(election, districts, station_district)
    indigenous = {
        'plains': load_indigenous(election, 'plains'),
        'mountain': load_indigenous(election, 'mountain'),
    }
    geo = build_map(districts, village_district)

    # Check that district party list totals add up to the national total
    assert sum(d['list_valid'] for d in districts) == national['valid'], 'party list votes do not add up'

    data = {
        'type': 'legislative',
        'year': year,
        'term': term_of(election),
        'date': election['date'],
        'source': SOURCE,
        'seats': {'districts': len(districts), 'list': 34, 'indigenous': 6, 'threshold': 0.05},
        'partyEnglish': PARTY_ENGLISH,
        'listParties': parties,
        'national': national,
        'districts': districts,
        'indigenous': indigenous,
        'map': geo,
    }
    write_js(out_file, election_prefix('legislative', year), data)
    print(f"{len(districts)} districts, {len(parties)} party lists. Saved to '{out_file}' "
          f"({os.path.getsize(out_file) / 1024:.0f} KB)")


# --- President ---
def presidential_rows(year, election):
    """ Polling station rows as (county, township, votes, valid, invalid, electors). """
    folder = os.path.join(DATA_DIR, year, 'presidential')
    n = len(election['candidates'])
    rows = []
    for path in files(folder, election['files']):
        df = first_sheet(path)
        if election['layout'] == 'a05':
            county = county_of(path, df)
            headers, totals, stations = read_sheet(df)
            names = [rest[0] for _, rest in headers]
            assert names == [c[0] for c in election['candidates']], f"Candidates differ in {path}: {names}"
            rows += [(county, s['township'], s['votes'], s['valid'], s['invalid'], s['electors']) for s in stations]
            assert [sum(r[2][i] for r in rows if r[0] == county) for i in range(n)] == totals['votes'], \
                f"Station votes do not add up to the total in {path}"
        elif election['layout'] == 'wide':
            # 1996, 2004: county, township, village, station, then (votes, share) per candidate,
            # then valid, invalid, ballots cast, unused, electors
            vote_cols = [4 + 2 * i for i in range(n)]
            summary = 4 + 2 * n
            for _, row in df.iloc[5:].iterrows():
                if blank(row[0]) or blank(row[3]):
                    continue
                rows.append((norm(row[0]), norm(row[1]), [cell_int(row[c]) for c in vote_cols],
                             cell_int(row[summary]), cell_int(row[summary + 1]), cell_int(row[summary + 4])))
        else:
            # 2000: county, township, village, station, valid, invalid, cast, unused, electors,
            # turnout, then (votes, share) per candidate
            assert str(df.iloc[0, 10]).startswith('1號'), f"Unexpected header in {path}"
            for _, row in df.iloc[1:].iterrows():
                if blank(row[0]) or blank(row[3]):
                    continue
                rows.append((norm(row[0]), norm(row[1]), [cell_int(row[10 + 2 * i]) for i in range(n)],
                             cell_int(row[4]), cell_int(row[5]), cell_int(row[8])))
    return rows


def build_presidential(year):
    election = PRESIDENTIAL[year]
    out_file = os.path.join(DATA_DIR, year, f'presidential_{year}.js')
    print(f"== President {year}")
    rows = presidential_rows(year, election)
    n = len(election['candidates'])
    for r in rows:
        assert sum(r[2]) == r[3], f"Votes do not add up to valid ballots at a station in {r[0]}{r[1]}"

    units = {}
    unplaced = defaultdict(int)
    for county, township, votes, valid, invalid, electors in rows:
        key = place_now(county, township)
        if key[1] is None:
            unplaced[(county, township)] += valid
            continue
        u = units.setdefault(key, {'county': key[0], 'township': key[1], 'votes': [0] * n,
                                   'valid': 0, 'invalid': 0, 'electors': 0})
        u['votes'] = [a + b for a, b in zip(u['votes'], votes)]
        u['valid'] += valid
        u['invalid'] += invalid
        u['electors'] += electors
    assert not unplaced, f"Townships not on the map: {dict(unplaced)}"

    national = {'votes': [sum(r[2][i] for r in rows) for i in range(n)],
                'valid': sum(r[3] for r in rows), 'invalid': sum(r[4] for r in rows),
                'electors': sum(r[5] for r in rows)}
    candidates = [{'no': i + 1, 'name': name, 'mate': mate, 'party': party, 'votes': national['votes'][i]}
                  for i, (name, mate, party) in enumerate(election['candidates'])]

    # Party list votes cast at the same stations on the same day, by township
    list_parties, list_national = [], None
    if election.get('sameDayList'):
        list_parties, list_national, by_township = load_party_list(legislative_election(election['sameDayList']))
        missing = [k for k in units if k not in by_township]
        assert not missing, f"No party list votes for {missing}"
        for key, u in units.items():
            u['list_votes'] = by_township[key]
        extra = [k for k in by_township if k not in units]
        assert not extra, f"Party list votes in townships without presidential votes: {extra}"

    data = {
        'type': 'presidential',
        'year': year,
        'term': election['term'],
        'date': election['date'],
        'source': SOURCE,
        'partyEnglish': PARTY_ENGLISH,
        'candidates': candidates,
        'national': {k: national[k] for k in ('valid', 'invalid', 'electors')},
        'listParties': list_parties,
        'listNational': list_national,
        'units': sorted(units.values(), key=lambda u: (u['county'], u['township'])),
    }
    write_js(out_file, election_prefix('presidential', year), data)
    shares = ', '.join(f"{c['name']} {100 * c['votes'] / national['valid']:.2f}%" for c in candidates)
    print(f"{len(units)} townships; {shares}. Saved to '{out_file}' ({os.path.getsize(out_file) / 1024:.0f} KB)")


def main():
    args = sys.argv[1:]
    kinds = [a for a in args if a in ('legislative', 'presidential')] or ['legislative', 'presidential']
    years = [a for a in args if a not in kinds]
    builders = {'legislative': (LEGISLATIVE, build_legislative), 'presidential': (PRESIDENTIAL, build_presidential)}
    for kind in kinds:
        elections, build = builders[kind]
        for year in years or sorted(elections):
            if year not in elections:
                if years and len(kinds) == 1:
                    sys.exit(f"No {kind} election in {year}; choose from {', '.join(sorted(elections))}")
                continue
            build(year)
    if 'presidential' in kinds and not years:
        build_township_map()


if __name__ == '__main__':
    main()
