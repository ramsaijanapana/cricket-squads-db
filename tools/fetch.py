"""Step 0. Downloads Cricsheet's match files and people register into <raw>.

    python3 tools/fetch.py <raw>        about 130 MB; files already there are replaced only when the download is complete"""
import concurrent.futures, os, sys, urllib.request, zipfile

CODES = 'tests odis t20s ipl bbl psl cpl sat cch ssh ntb pks ssm sma lpl hnd ilt mlc odc rlc ctc bpl msl npl'.split()
SITE = 'https://cricsheet.org/'
JOBS = [(f'downloads/{c}_male_json.zip', c + '.zip') for c in CODES] + [('register/people.csv', 'people.csv'), ('register/names.csv', 'names.csv')]


def get(job, raw):
    url, name = job; tmp = os.path.join(raw, name + '.part')
    with urllib.request.urlopen(urllib.request.Request(SITE + url, headers={'User-Agent': 'squads-db-builder/1.0'}), timeout=120) as r, open(tmp, 'wb') as f:
        while chunk := r.read(1 << 20): f.write(chunk)
    if name.endswith('.zip') and not zipfile.is_zipfile(tmp): raise SystemExit(f'{url} is not a zip file')
    os.replace(tmp, os.path.join(raw, name)); return name, os.path.getsize(os.path.join(raw, name))


if __name__ == '__main__':
    raw = sys.argv[1]; os.makedirs(raw, exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        for name, size in ex.map(lambda j: get(j, raw), JOBS): print(f'{name}: {size / 1e6:.1f} MB')
