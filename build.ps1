# Needs Python 3 and NSIS. Keep this file next to the src folder.
Set-Location $PSScriptRoot
$SetupName = "Tillamook-Lighthouse-Setup.exe"    # <- your installer's name

python -m pip install -r src\requirements-build.txt
python new_area_spot.py
if ($LASTEXITCODE) { exit 1 }
python new_fish.py
if ($LASTEXITCODE) { exit 1 }
python setup_editor.py
if ($LASTEXITCODE) { exit 1 }

Set-Location src
python -c "import tides; tides.manager(tides.default_root()).switch(tides.STOCK); print('Expansion removed')"
if ($LASTEXITCODE) { exit 1 }
python package.py
if ($LASTEXITCODE) { exit 1 }
& "${env:ProgramFiles(x86)}\NSIS\makensis.exe" setup.nsi
if ($LASTEXITCODE) { exit 1 }

Move-Item -Force Tides-of-the-Halifax-Setup.exe $SetupName
& ".\$SetupName"
Set-Location ..