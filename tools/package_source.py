"""Export only public source, tests and built assets. Exclude databases, Git identity and secrets."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
target = ROOT.parent / 'PromptShield.zip'
allowed = ['README.md','.gitignore','.dockerignore','Dockerfile','requirements.txt',
           'requirements-test.txt','requirements-postgres.txt','compose.yaml','cli.cjs']
for pattern in ('dist/*.html','dist/*.js','dist/*.css','dist/promptshield-extension.zip',
                'dist/assets/*.txt','dist/assets/*.svg','dist/assets/*.ttf','tests/*.py','tests/*.cjs',
                'backend/*.py','tools/*.py','extension/*.json','extension/*.js','extension/*.png',
                'examples/*.example','examples/client.py'):
    allowed += [p.relative_to(ROOT).as_posix() for p in ROOT.glob(pattern)]
with ZipFile(target,'w',compression=ZIP_DEFLATED) as archive:
    for name in sorted(allowed):
        archive.write(ROOT / name,'PromptShield/' + name)
with ZipFile(target) as archive:
    assert archive.testzip() is None
    assert 'PromptShield/dist/index.html' in archive.namelist()
    print(target.name,len(archive.namelist()),'files')
