# Builds clan-paws-standalone.html: the game with the Blender cat
# (models/clanCat.glb) and plushes (models/clanPlushes.glb) packed inside it as base64, so the published
# page needs no other files.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools\build_clan_paws_page.ps1
#
# Edit clan-paws.html, never the -standalone copy: it is rebuilt each time.
# To change the plushes, edit tools/build_clan_plushes.py and run it in Blender first.

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$src  = Join-Path $root 'clan-paws.html'
$glb  = Join-Path $root 'models\clanPlushes.glb'
$catGlb = Join-Path $root 'models\clanCat.glb'
$out  = Join-Path $root 'clan-paws-standalone.html'

$html = [IO.File]::ReadAllText($src)
$anchor = '<script type="importmap">'
if (-not $html.Contains($anchor)) { throw "Could not find the importmap in clan-paws.html" }
$b64 = [Convert]::ToBase64String([IO.File]::ReadAllBytes($glb))
$cat64 = [Convert]::ToBase64String([IO.File]::ReadAllBytes($catGlb))
$inject = '<script>window.__PLUSH_B64="' + $b64 + '";window.__CAT_B64="' + $cat64 + '";</script>'
$html = $html.Replace($anchor, $inject + [Environment]::NewLine + $anchor)
[IO.File]::WriteAllText($out, $html)
Write-Output ("Built clan-paws-standalone.html - plushes {0} KB, page {1} KB" -f [int]((Get-Item $glb).Length / 1kb), [int]((Get-Item $out).Length / 1kb))
