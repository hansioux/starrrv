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
#   data/taiwan/<year>/mayor_<year>.js          mayors and county magistrates, 2005 on
#   data/taiwan/<year>/council_<year>.js        city and county councils, 2005 on
#   data/taiwan/townships.js                     township map for the presidential and local races
#
# Legislative Yuan elections before 2008 (1995-2004) used multi-member districts
# (SNTV); their files are kept in data/taiwan/<year>/legislative/ but not built.
#
#   uv run --group taiwan taiwan_data.py                      # everything
#   uv run --group taiwan taiwan_data.py legislative 2020     # one election
#   uv run --group taiwan taiwan_data.py presidential         # every presidential race
#   uv run --group taiwan taiwan_data.py council 2022         # one year's councils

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
    # Local elections
    '社會民主黨': 'Social Democratic Party',
    '台聯黨': 'TSU',
    '人民民主陣線': "People's Democratic Front",
    '客家黨': 'Hakka Party',
    '台灣動物保護黨': 'Animal Protection Party',
    '台澎黨': 'Taiwan Peng Party',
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


# --- Local elections: mayors and councils ---
# data/taiwan/<year>/mayor/直轄市長/ and mayor/縣市長/ hold the special municipality and the
# county (city) mayor races; council/直轄市議員/ and council/縣市議員/ the councils. Before 2014
# the special municipalities voted in a different year (2006, 2010) from the counties (2005,
# 2009). Each folder has the CEC's polling station files and its candidate list
# (候選人得票*.json, from db.cec.gov.tw), which gives each candidate's party, district and
# whether they were elected: the station files of some years give names only.
LOCAL_YEARS = ['2005', '2006', '2009', '2010', '2014', '2018', '2022', '2026']
LOCAL_DATES = {'2005': '2005-12-03', '2006': '2006-12-09', '2009': '2009-12-05', '2010': '2010-11-27',
               '2014': '2014-11-29', '2018': '2018-11-24', '2022': '2022-11-26', '2026': '2026-11-28'}
LOCAL_KINDS = {'mayor': ('直轄市長', '縣市長'), 'council': ('直轄市議員', '縣市議員')}
INDIGENOUS_KINDS = {'平地原住民': 'plains', '山地原住民': 'mountain', '原住民': 'indigenous'}


def cec_name(name):
    """ The CEC lists write some rare characters as @2F97F@. """
    return re.sub(r'@([0-9A-Fa-f]{4,6})@', lambda m: chr(int(m.group(1), 16)), name)


def name_key(name):
    return re.sub('[．·‧・•]', '.', norm(cec_name(name)))


def same_name(a, b, loose=False):
    """ Rare characters are private-use code points in some station files, and match anything.
    Loosely, one other character may differ (variants such as 穎/頴 in 2005). """
    private = lambda ch: '\ue000' <= ch <= '\uf8ff' or ch == '\ufffd'
    if len(a) != len(b):
        # 2006 adds the romanized name to some indigenous candidates' names
        return loose and min(len(a), len(b)) >= 3 and (a.startswith(b) or b.startswith(a))
    differ = sum(1 for x, y in zip(a, b) if x != y and not private(x) and not private(y))
    return differ <= (1 if loose and len(a) > 1 else 0)


def local_candidates(folder):
    """ Candidate groups from the CEC lists in `folder` (and its subfolders):
    {(kind, county, district code): [candidate rows]}; kind is '' for mayors and regular
    council districts, else the indigenous district type. """
    groups = defaultdict(list)
    for path in sorted(glob.glob(os.path.join(folder, '**', '候選人得票*.json'), recursive=True)):
        match = re.search(r'候選人得票_?(.*)\.json$', os.path.basename(path))
        kind = '' if match.group(1) in ('', '區域') else match.group(1)
        with open(path, encoding='utf-8') as f:
            rows = json.load(f)['00_000_00_000_0000']
        date = None
        if '重行選舉' in path:
            date = '2022-12-18'
        seen = {}
        for r in rows:
            key = (kind, norm(r['area_name']), r.get('ori_area_code') or '', date)
            # The 2005 lists repeat some candidates, with the elected mark on only some copies
            if (key, r['cand_no']) in seen:
                if (r['is_victor'] or '').strip() == '*':
                    seen[(key, r['cand_no'])]['is_victor'] = '*'
                continue
            r = dict(r)
            seen[(key, r['cand_no'])] = r
            groups[key].append(r)
    for rows in groups.values():
        rows.sort(key=lambda r: r['cand_no'])
    return groups


def text_rows(path):
    """ 2006 files: Big5 tab-separated text saved with an .xls name. """
    with open(path, 'rb') as f:
        text = f.read().decode('big5hkscs', errors='replace')
    return [line.split('\t') for line in text.splitlines()]


def read_station_file(path):
    """ One station sheet as (candidate names, stations); a station is
    (township, village, station number, votes). Handles the A05 layout (2009 on), the flat 2005
    layout and the 2006 text files. Returns [] for summary sheets without stations. """
    with open(path, 'rb') as f:
        head = f.read(8)
    text = not head.startswith(b'\xd0\xcf\x11\xe0')
    if text:
        rows = text_rows(path)
        width = max(len(r) for r in rows)
        sheets = [(None, pd.DataFrame([r + [''] * (width - len(r)) for r in rows]))]
    else:
        sheets = read_all(path).items()
    result = []
    for sheet, df in sheets:
        df = df.astype(object).fillna('')
        cell = lambda r, c: str(df.iloc[r, c]).strip() if c < df.shape[1] else ''
        if cell(1, 0) == '縣市別':
            # 2005: county, township, village, station, then '得票數 name' / '得票率 name' pairs
            header = [cell(1, c) for c in range(df.shape[1])]
            columns = [c for c, h in enumerate(header) if h.startswith('得票數')]
            names = [header[c].split(' ', 1)[1] for c in columns]
            stations = [(norm(df.iloc[r, 1]), norm(df.iloc[r, 2]), int(float(df.iloc[r, 3])),
                         [cell_int(df.iloc[r, c]) for c in columns])
                        for r in range(2, df.shape[0]) if not blank(df.iloc[r, 3]) and str(df.iloc[r, 3]).strip().replace('.0', '').isdigit()]
            county = norm(df.iloc[2, 0]) if df.shape[0] > 2 else None
        elif text:
            # 2006 text: names in row 1 up to 有效票數
            header = [cell(1, c) for c in range(df.shape[1])]
            if header[0] != '行政區別' or '有效票數' not in header:
                continue  # a summary table
            end = header.index('有效票數')
            columns = list(range(3, end))
            names = [header[c] for c in columns]
            stations, township = [], None
            for r in range(2, df.shape[0]):
                if cell(r, 0) and '總' not in cell(r, 0):
                    township = norm(cell(r, 0))
                if cell(r, 2).isdigit():
                    stations.append((township, norm(cell(r, 1)), int(cell(r, 2)), [cell_int(cell(r, c)) for c in columns]))
            county = None
        elif cell(3, 3).isdigit() and cell(4, 3) and not cell(4, 3).isdigit():
            # 2022 Chiayi City re-run: number, name and party on rows 3-5
            columns = [c for c in range(3, df.shape[1]) if cell(3, c).isdigit()]
            names = [cell(4, c) for c in columns]
            stations, township = [], None
            for r in range(6, df.shape[0]):
                if cell(r, 0) and '總' not in cell(r, 0):
                    township = norm(cell(r, 0))
                if cell(r, 2).isdigit() and cell(r, 1):
                    stations.append((township, norm(cell(r, 1)), int(cell(r, 2)), [cell_int(df.iloc[r, c]) for c in columns]))
            county = None
        else:
            # A05: row 2 holds '1\n吳思瑤\n民主進步黨' per candidate; township rows, then stations
            # A candidate who withdrew has a numbered column with no name
            columns = [c for c in range(3, df.shape[1]) if re.match(r'\(?\d+\)?\n\s*\S', cell(2, c))]
            names = [[p.strip() for p in cell(2, c).split('\n')][1] for c in columns]
            stations, township = [], None
            for r in range(3, df.shape[0]):
                if not blank(df.iloc[r, 0]):
                    township = norm(df.iloc[r, 0])
                station = str(df.iloc[r, 2]).strip()
                if station.replace('.0', '').isdigit() and not blank(df.iloc[r, 1]):
                    stations.append((township, norm(df.iloc[r, 1]), int(float(station)),
                                     [cell_int(df.iloc[r, c]) for c in columns]))
            county = None
        if stations:
            result.append({'path': path, 'sheet': sheet, 'names': names, 'stations': stations, 'county': county,
                           'title': cell(0, 0)})
    return result


def match_local(sheets, groups, label):
    """ Pairs station sheets with CEC candidate groups by candidate names. Sheets with the
    same candidates (one file per township in 2006) are merged. """
    by_names = defaultdict(list)
    for key, rows in groups.items():
        by_names[frozenset(name_key(r['cand_name']) for r in rows)].append(key)
    merged = {}
    for s in sheets:
        names = [name_key(n) for n in s['names']]
        for loose in (False, True):
            candidates = [g for g in by_names if len(g) == len(names) and
                          all(any(same_name(n, m, loose) for m in g) for n in names)]
            if candidates:
                break
        if not candidates:
            print(f"Warning: no candidates match {s['path']} {s['sheet'] or ''}: {names}")
            continue
        keys = [k for g in candidates for k in by_names[g]]
        if len(keys) > 1:
            keys = [k for k in keys if s['county'] is None or k[1] == s['county']] or keys
        key = keys[0]
        if key not in merged:
            merged[key] = {'key': key, 'stations': [], 'order': [name_key(r['cand_name']) for r in groups[key]]}
        order = merged[key]['order']
        index = [next((i for i, m in enumerate(order) if same_name(n, m)), None) for n in names]
        if None in index:
            index = [next(i for i, m in enumerate(order) if same_name(n, m, True)) for n in names]
        for township, village, station, votes in s['stations']:
            row = [0] * len(order)
            for i, v in zip(index, votes):
                row[i] = v
            merged[key]['stations'].append((township, village, station, row))
    missing = [k for k in groups if k not in merged]
    if missing:
        print(f"Warning ({label}): no station files for {missing}")
    return merged


def local_race(key, rows, stations, label):
    kind, county, code, date = key
    candidates = [{'no': r['cand_no'], 'name': cec_name(r['cand_name']).strip(), 'party': party_of(r['party_name'].strip()),
                   'votes': r['ticket_num'], 'elected': (r['is_victor'] or '').strip() == '*'} for r in rows]
    station_totals = [sum(s[3][i] for s in stations) for i in range(len(candidates))]
    if station_totals != [c['votes'] for c in candidates]:
        off = sum(abs(a - c['votes']) for a, c in zip(station_totals, candidates))
        print(f"Note ({label} {county}{code}): station votes differ from the CEC totals by {off}; using station votes")
        for c, v in zip(candidates, station_totals):
            c['votes'] = v
    if not any(c['elected'] for c in candidates):
        # Some 2005 lists mark no winner, even in uncontested districts
        winner = max(candidates, key=lambda c: c['votes'])
        winner['elected'] = True
        print(f"Note ({label} {county}{code}): no winner marked; taking {winner['name']}, the top vote-getter")
    return candidates


def load_local(year, kind):
    folder = os.path.join(DATA_DIR, year, kind)
    groups = local_candidates(folder)
    sheets = []
    for path in sorted(glob.glob(os.path.join(folder, '**', '*.xls'), recursive=True)):
        sheets += read_station_file(path)
    return groups, match_local(sheets, groups, f'{kind} {year}')


def township_units(county, stations, n):
    units = {}
    unplaced = defaultdict(int)
    for township, village, station, votes in stations:
        key = place_now(county, township)
        if key[1] is None:
            unplaced[township] += sum(votes)
            continue
        u = units.setdefault(key, {'county': key[0], 'township': key[1], 'votes': [0] * n, 'valid': 0})
        u['votes'] = [a + b for a, b in zip(u['votes'], votes)]
        u['valid'] += sum(votes)
    assert not unplaced, f"Townships not on the map in {county}: {dict(unplaced)}"
    return sorted(units.values(), key=lambda u: u['township'])


def build_mayor(year):
    out_file = os.path.join(DATA_DIR, year, f'mayor_{year}.js')
    print(f"== Mayors {year}")
    groups, merged = load_local(year, 'mayor')
    races = []
    for key, m in sorted(merged.items(), key=lambda kv: (kv[0][3] or '', kv[0][1])):
        _, county, _, date = key
        candidates = local_race(key, groups[key], m['stations'], f'mayor {year}')
        units = township_units(county, m['stations'], len(candidates))
        races.append({
            'name': f'{county}長',
            'county': county,
            'countyNow': OLD_COUNTIES.get(county, county),
            'municipal': county in ('臺北市', '新北市', '桃園市', '臺中市', '臺南市', '高雄市') and
                         (county != '桃園市' or int(year) >= 2014) and (county in ('臺北市', '高雄市') or int(year) >= 2010),
            'date': date or LOCAL_DATES[year],
            'candidates': candidates,
            'valid': sum(u['valid'] for u in units),
            'units': units,
        })
    # Race outlines: the townships each race covers
    shapes = township_shapes()
    geometries = [shapely.union_all([shapes[(u['county'], u['township'])] for u in r['units']]) for r in races]
    features = [{'district': i, 'label': label, 'geometry': geometry}
                for i, (label, geometry) in enumerate(features_of(geometries))]
    data = {
        'type': 'mayor', 'year': year, 'date': LOCAL_DATES[year], 'source': SOURCE,
        'partyEnglish': PARTY_ENGLISH, 'listParties': [],
        'races': races,
        'map': {'features': features, 'insetBorders': inset_borders()},
    }
    write_js(out_file, election_prefix('mayor', year), data)
    print(f"{len(races)} races. Saved to '{out_file}' ({os.path.getsize(out_file) / 1024:.0f} KB)")


@lru_cache(maxsize=1)
def township_shapes():
    parts = defaultdict(list)
    for county, township, _, shape in village_shapes():
        parts[(county, township)].append(shape)
    return {k: shapely.union_all(v) for k, v in parts.items()}


def build_council(year):
    out_file = os.path.join(DATA_DIR, year, f'council_{year}.js')
    print(f"== Councils {year}")
    groups, merged = load_local(year, 'council')
    districts = []
    village_district = {}
    for key, m in sorted(merged.items(), key=lambda kv: (kv[0][1], kv[0][0] != '', kv[0][0], kv[0][2])):
        kind, county, code, _ = key
        candidates = local_race(key, groups[key], m['stations'], f'council {year}')
        number = int(code) if code.isdigit() else 1
        indigenous = INDIGENOUS_KINDS.get(kind)
        index = len(districts)
        townships = sorted({place_now(county, s[0]) for s in m['stations']})
        assert all(t[1] for t in townships), f"Townships not on the map in {county}: {townships}"
        districts.append({
            'name': f'{county}第{number}選舉區' if code else f'{county}{kind}',
            'county': county,
            'countyNow': OLD_COUNTIES.get(county, county),
            'number': number,
            'indigenous': indigenous,
            'seats': sum(c['elected'] for c in candidates),
            'candidates': candidates,
            'valid': sum(sum(s[3]) for s in m['stations']),
            'townships': [list(t) for t in townships],
        })
        if not indigenous:
            for township, village, station, votes in m['stations']:
                map_county, map_township = place_now(county, township)
                village_district[(map_county, map_township, village)] = index
    geo = build_local_map(districts, village_district)
    data = {
        'type': 'council', 'year': year, 'date': LOCAL_DATES[year], 'source': SOURCE,
        'partyEnglish': PARTY_ENGLISH, 'listParties': [],
        'districts': districts,
        'map': geo,
    }
    write_js(out_file, election_prefix('council', year), data)
    seats = sum(d['seats'] for d in districts)
    print(f"{len(districts)} districts ({sum(1 for d in districts if d['indigenous'])} indigenous), {seats} seats. "
          f"Saved to '{out_file}' ({os.path.getsize(out_file) / 1024:.0f} KB)")


def build_local_map(districts, village_district):
    """ Like build_map, for councils: villages are grouped into regular districts by their
    polling stations; areas without a council election that year are left out. """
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
            if township_districts.get((county, township)):
                unmatched.append((county, township, shape))
            continue
        parts[index].append(shape)
    merged = {i: shapely.union_all(s) for i, s in parts.items()}
    for county, township, shape in unmatched:
        best = max(township_districts[(county, township)],
                   key=lambda i: shape.buffer(0.5).intersection(merged[i]).area if i in merged else -1)
        parts[best].append(shape)
    indexes = sorted(parts)
    geometries = [shapely.union_all(parts[i]) for i in indexes]
    features = [{'district': i, 'label': label, 'geometry': geometry}
                for i, (label, geometry) in zip(indexes, features_of(geometries))]
    print(f"Map: {len(features)} districts, {len(unmatched)} villages placed by neighbor")
    return {'features': features, 'insetBorders': inset_borders()}


def main():
    args = sys.argv[1:]
    all_kinds = ('legislative', 'presidential', 'mayor', 'council')
    kinds = [a for a in args if a in all_kinds] or list(all_kinds)
    years = [a for a in args if a not in kinds]
    local_years = {y: True for y in LOCAL_YEARS}
    builders = {'legislative': (LEGISLATIVE, build_legislative), 'presidential': (PRESIDENTIAL, build_presidential),
                'mayor': (local_years, build_mayor), 'council': (local_years, build_council)}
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
