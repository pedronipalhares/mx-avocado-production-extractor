"""SIAP annual municipal avocado area, output and producer prices."""
from __future__ import annotations

from io import StringIO
import re
from pathlib import Path
import pandas as pd

from import_utils import _ensure_utils_import
from produce_sources.common import ROOT, get, publish

PORTAL = 'https://nube.agricultura.gob.mx/datosAbiertos/Agricola.php'
URL = 'https://nube.agricultura.gob.mx/index.php?view=10AE434F-A2158368-A120BC5A-EDF4AFAA'


def parse_siap(text, year=None):
    raw = pd.read_csv(StringIO(text))
    raw=raw.rename(columns={'Nomcultivo Sin Um':'Nomcultivo','Precio':'Preciomediorural'})
    if 'Nomcultivo' not in raw:
        raise RuntimeError('SIAP response is not a crop CSV')
    d = raw[raw.Nomcultivo.astype(str).str.strip().eq('Aguacate')].copy()
    if d.empty:
        raise RuntimeError('SIAP year file contains no avocado records')
    years = pd.to_numeric(d.Anio, errors='raise').astype(int)
    if year is not None and not years.eq(year).all():
        raise RuntimeError('SIAP returned a different year than requested')
    units = d.Nomunidad.astype(str).str.lower()
    if not units.str.contains('tonelada').all():
        raise RuntimeError('SIAP avocado production units are not tonnes')
    out = pd.DataFrame({'DATE': years.astype(str) + '-12-31', 'CROP': 'Aguacate',
                        'STATE_ID': d.Idestado, 'STATE': d.Nomestado,
                        'DISTRICT_ID': d.Idddr, 'CADER_ID': d.Idcader,
                        'MUNICIPALITY_ID': d.Idmunicipio, 'MUNICIPALITY': d.Nommunicipio,
                        'CROP_ID': d.Idcultivo, 'CYCLE': d.Nomcicloproductivo,
                        'IRRIGATION': d.Nommodalidad, 'PRODUCTION_TONNES': d.Volumenproduccion,
                        'PLANTED_HA': d.Sembrada, 'HARVESTED_HA': d.Cosechada,
                        'YIELD_T_HA': d.Rendimiento, 'PRODUCER_PRICE_MXN_TONNE': d.Preciomediorural,
                        'VALUE_MXN_NATIVE': d.Valorproduccion,
                        'VALUE_UNIT': 'SIAP_SOURCE_NATIVE_UNCONFIRMED', 'SOURCE': 'SIAP annual agricultural close'})
    return out


def fetch(years=None):
    if years is None:
        html = get(PORTAL).text
        published = [int(y) for y in re.findall(r'ANIO=(\d{4})', html)]
        if not published:
            raise RuntimeError('SIAP latest published annual file could not be discovered')
        latest = max(published)
        years = range(2020, latest + 1)
    else:
        latest = max(years)
    cache = ROOT / 'cache' / 'produce' / 'siap'
    cache.mkdir(parents=True, exist_ok=True)
    frames = []
    for year in years:
        path = cache / f'{year}.csv'
        if path.exists() and year < latest - 1:
            text = path.read_text(encoding='utf-8')
        else:
            response = get(URL, params={'ANIO': year}, timeout=120)
            try:
                text = response.content.decode('utf-8-sig')
            except UnicodeDecodeError:
                text = response.content.decode('latin1')
            parse_siap(text, year)
            path.write_text(text, encoding='utf-8')
        frames.append(parse_siap(text, year))
    return pd.concat(frames, ignore_index=True)


def run(years=None):
    return publish(fetch(years), 'MX_AVOCADO_PRODUCTION_ANNUAL',
                   keys=['DATE', 'STATE_ID', 'DISTRICT_ID', 'CADER_ID', 'MUNICIPALITY_ID', 'CROP_ID', 'CYCLE', 'IRRIGATION'],
                   numeric=['PRODUCTION_TONNES', 'PLANTED_HA', 'HARVESTED_HA', 'YIELD_T_HA', 'PRODUCER_PRICE_MXN_TONNE', 'VALUE_MXN_NATIVE'],
                   source=PORTAL, note='Municipal/cycle/irrigation records. Annual closed crops; source-native production value is not displayed as pesos until its scaling is confirmed.')

if __name__ == '__main__':
    run()
