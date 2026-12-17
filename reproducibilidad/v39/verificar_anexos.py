from pathlib import Path
import hashlib,json,csv
from decimal import Decimal as D
P=Path(__file__).resolve().parent
for line in (P/'SHA256SUMS').read_text(encoding='utf8').splitlines():
 h,name=line.split('  ',1)
 assert hashlib.sha256((P/name).read_bytes()).hexdigest()==h,name
forms=list((P/'instrumentos').glob('*.json'));assert len(forms)==7
for file in forms:
 x=json.loads(file.read_text(encoding='utf8'));assert x['codigo'] and x['campos']
 assert all(field['valor'] is None for field in x['campos'])
def rows(name):return list(csv.reader((P/'datos_derivados'/name).open(encoding='utf8',newline='')))
def num(s):return D(s.replace(' ','').replace(',','.'))
for file,total in [('piloto_tco_actual.csv',D(174000)),('piloto_tco_propuesto.csv',D(142714))]:
 r=rows(file);assert sum(num(x[1]) for x in r[1:-1])==total==num(r[-1][1])
values=[D(0),D('.5'),D(0),D('.5'),D(0)]
assert len(rows('piloto_checklist.csv'))-1==len(values)
for r,v in zip(rows('piloto_checklist.csv')[1:],values):
 assert num(r[1].split('(')[1].split(')')[0])==v
assert sum(values)/len(values)==D('.20')
assert len(rows('potencia_diagnostica.csv'))==9
assert len(rows('tco_institucional.csv'))==9
print('OK: integridad, siete formatos, TCO 174000/142714, promedio piloto 0.20 y ocho filas institucionales.')
print('QC agregado transcrito; denominadores históricos no disponibles. Plantillas reconstruidas, sin fichas originales inventadas.')
